"""Generate one part and render it with MuseScore, with its systems and pages planned beforehand.

First a trial rendering on one very wide system tells how wide every measure is by itself, how
wide every text is, and (rendered once more with every measure stretched) how much a measure
gains when it is stretched. plan_layout.py then decides where every system and page starts:
even systems, 7 to a page (5 in a part on two staves, which is also drawn with its own
distances: style_for), page turns where the player has time (house style 8), and rests made
wider where the text over them needs the room. The part is rendered with these breaks and
stretches, its text is placed (place_text.py), and the page is checked. What MuseScore did
differently goes back into the plan, and the part is rendered again until nothing changes:

  - a planned system that MuseScore did not keep whole
  - a page that holds fewer systems than planned (looked at after the text is placed, which
    changes how tall the systems are)
  - text that still runs past the right margin, or a tempo mark that reaches the next one
  - a rehearsal letter that found no room on its line nor under the tempo mark before it

The breaks and stretches are saved back into the plan ("system_breaks", "page_breaks",
"stretch"), and layout.json says what was planned ("planned": pages, turns, systems, widened
rests) and what came back from the page ("breaks_added").

With --layout greedy nothing is planned: MuseScore fills systems and pages as far as they go,
and each round adds one forced system break where a house-style rule is broken (the earlier way of
working; no page turns). Each round: build the part MusicXML (make_part.py),
import it into MuseScore, repair what the import gets wrong (polish_mscx), let MuseScore lay it
out, read back where the systems and pages break, and look for:

  - a cue passage must not be split between two systems
  - text must not run past the right margin (a long tempo mark or cue label near the end of
    a system): the measure it belongs to starts a new system instead
  - the last system must not hold a single measure

A break that is needed anyway is moved back to a rehearsal letter, tempo mark or key change if
one stands just before it in the same system. One break is added per round, because a break
moves everything after it. The loop stops when a round adds none. If that leaves a system of one
or two measures in the middle of the part, the layout is tried again without the break before or
after it, and kept if it comes out better. The breaks are saved back into the plan.

Placing the text (place_text.py) means: cue labels at their house distance from the staff, and
each kind of mark on one line within a system. Skip with --no-placement.

Usage:
    python3 render_part.py SCORE.musicxml PLAN.json OUT_DIR --style STYLE.mss --mscore "COMMAND"

COMMAND is how MuseScore 4 is started on this machine, for example
    "xvfb-run -a /path/to/squashfs-root/AppRun"        (Linux without a display)
    "C:/Program Files/MuseScore 4/bin/MuseScore4.exe"   (Windows)
It can also be given in the environment variable MSCORE.

Writes into OUT_DIR:  NAME.musicxml  NAME.pdf  NAME.mscz  layout.json
Reads next to STYLE.mss, if present:  STYLE.placement.json  (distances for place_text.py)
Requires: MuseScore 4, pdfplumber
"""
import argparse
import heapq
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hairpin_room
import import_repairs
import nested_tuplets
import page_check
import make_part
import paper
import pdf_pages
import place_text
import plan_layout
import score_shape
import run_musescore
import stand
import tuplet_numbers

UNITS_PER_PT = 200.0        # MuseScore's measure-position file counts 200 units to a point
RIGHT_TOLERANCE_PT = 6.0    # text may stick out this far before a system break is spent on it
TITLE_MIN_PT = 16.0         # regular text of at least this size is the composer's name or the part name
TEMPO_MIN_PT = 15.0         # bold text of at least this size is a tempo mark (rehearsal letters are smaller)
MARK_GAP_PT = 6.0           # a tempo mark must end this far before the next tempo mark
LETTER_PASSES = 3           # how often a rehearsal letter without room may ask for a new system
ODD_PAGES = ("odd-pages", "both-sides")      # `page_turns` of the piece file: the turns come after pages 1, 3, 5 ("both-sides": the name it had first)
PAGE_PASSES = 4             # how often a page that holds fewer systems than planned may ask for a new plan
REST_PASSES = 3             # how often a multi-measure rest that MuseScore ends by itself may be printed in two
HAIRPIN_PASSES = 3          # how often the finished page may ask for more room for a hairpin
COLLISION_PASSES = 3        # and for a word that runs into the hairpin after it, or a rest into an accidental
TEXT_ROOM_PASSES = 3        # and for a text: one past the margin, a tempo mark that runs into the next one
WORDS_APART = 1.5            # staff spaces between two words of two notes on one line, where room is made for them (as between two texts over a rest)
TEXT_ROOM_MAX = 60.0        # points; what needs more than this is not a matter of a little room
SECTION_PAGE_PASSES = 10    # the same for a part made of several staves of a section, whose pages are counted by a guess
SUBTITLE_MM = 13.5          # the subtitle under the top of the title frame (subTitleOffset of the house style)
TITLE_LINE = 1.06           # from one line of a title to the next, in sizes of its letters
MOVEMENT_GAP_PT = 14        # the heading of a movement ("I") stands this far under the subtitle (an empty line of this size)
REST_FIXED_PT = 7.3         # the part of a rest's width that measure stretch does not multiply (barline and margins)
MAX_STRETCH = 12.0          # no measure is stretched further than this
REST_ROOM = 2.5             # stretch tried on the first measure of a system whose rest under a cue stands outside the staff
WHOLE_RESTS = ("\ue4e3", "\ue4f4")   # SMuFL restWhole, restWholeLegerLine: how a measure rest is drawn
PULL_BACK_PT = 40.0         # text in the last measure of a system that sticks out less than this is moved left, not broken off


NAME_LIST_SIZE = 14         # the instruments of a percussion player under the part name (pt), the size of a cue label
# The title frame of page 1, when MuseScore's import does not size it (see title_frame): staff
# spaces for every text in it, for every point of its first line, and for every point of a further line
TITLE_FRAME = dict(per_text=0.99, per_pt=0.1464, per_line_pt=0.2313)


def title_styles(s, part_xml):
    """Every text of the title block in the style of what it is. MuseScore's import reads the words as well as
    the type of a credit: a subtitle with "by" in it ("after a poem by ...") gets the style of the composer's
    name and is printed over it. Returns (text, how many texts were given another style)."""
    plain = lambda t: " ".join(html.unescape(re.sub(r"<[^>]*>", " ", t)).split())
    kinds, credits = {}, ET.parse(part_xml).getroot().findall("credit")
    names = {" ".join("".join(w.text or "" for w in c.findall("credit-words")).split()) for c in credits if c.findtext("credit-type") == "part name"}
    sizes = {c.findtext("credit-type"): c.find("credit-words").get("font-size") for c in credits if c.find("credit-words") is not None}
    for c in credits:
        style = {"title": "title", "subtitle": "subtitle", "composer": "composer"}.get(c.findtext("credit-type"))
        if style:
            kinds.setdefault(" ".join("".join(w.text or "" for w in c.findall("credit-words")).split()), style)
    box, k = re.search(r"<VBox>.*?</VBox>", s, re.S), 0
    if box is None:
        return s, 0

    def styled(m):
        nonlocal k
        want = kinds.get(plain(m.group(4)))
        if want is None or want == m.group(2) or m.group(2) == "poet" and plain(m.group(4)) in names:
            return m.group(0)
        k += 1
        size = '<font size="%s"/>' % sizes[want] if want in sizes and "<font size=" not in m.group(4) else ""
        return m.group(1) + want + re.sub(r"\s*<(size|align|offset)\b[^>]*(/>|>[^<]*</\1>)", "", m.group(3)) + size + m.group(4) + m.group(5)
    new = re.sub(r"(<Text>(?:(?!</Text>).)*?<style>)(\w+)(</style>(?:(?!</Text>).)*?<text>)(.*?)(</text>)", styled, box.group(0), flags=re.S)
    # a title in two lines: the subtitle has its place under a title of one, and goes down with the second
    title = re.search(r"<style>title</style>(?:(?!</Text>).)*?<text>(.*?)</text>", new, re.S)
    more = len(re.findall(r"<br\s*/>|\n", title.group(1))) if title else 0
    if more:
        new = re.sub(r"(<style>subtitle</style>)", lambda m: '%s\n<offset x="0" y="%.3f"/>' % (
            m.group(1), SUBTITLE_MM + more * TITLE_LINE * float(sizes.get("title") or 36) * 25.4 / 72), new, count=1)
    return s.replace(box.group(0), new, 1), k


def title_frame(s):
    """The height of the title frame of page 1, set where MuseScore left it unsized.

    Started the usual way, MuseScore's MusicXML import makes the frame as tall as the texts in
    it need (about 18 staff spaces for title, subtitle, composer and part name in the house
    sizes), and the composer's name and the first system stand under it. Started in test mode
    (-t, which some sandboxes use) the import leaves the frame at 10 staff spaces: the composer's
    name then stands on the line of the subtitle and the music begins 40 pt higher. Such a file
    is recognized (no program version in it, a frame of exactly 10) and its frame is given the
    height the usual import gives, by a rule of thumb measured on that import: so much for every
    text, for every point of its size, and for every further line. It lands within a point or
    two of the usual import, which also counts ascenders and descenders. A file that the usual
    import made is not touched. Returns (text, note or None)."""
    box = re.search(r"<VBox>\s*<height>10</height>.*?</VBox>", s, re.S)
    if box is None or "<programVersion>" in s:
        return s, None
    height = 0.0
    for text in re.findall(r"<Text>.*?<text>(.*?)</text>", box.group(0), re.S):
        size, first = None, True
        for line in re.split(r"<br\s*/>|\n", text):
            sizes = re.findall(r'<font size="([\d.]+)"', line)
            size = float(sizes[0]) if sizes else size
            if size is None:
                return s, "TITLE FRAME NOT SIZED: a text in it has no size, and MuseScore runs in test mode (-t)"
            if not re.sub(r"<[^>]*>", "", line).strip() and not first:
                continue
            height += TITLE_FRAME["per_text"] + TITLE_FRAME["per_pt"] * size if first else TITLE_FRAME["per_line_pt"] * size
            first = False
    if not height:
        return s, None
    fixed = box.group(0).replace("<height>10</height>", "<height>%.4f</height>" % height, 1)
    return s.replace(box.group(0), fixed, 1), ("title frame set to %.2f staff spaces: MuseScore runs in test mode (-t) and left it unsized; "
                                                "without -t its import sizes the frame itself" % height)


def real_measure(parts, i):
    """In an .mscx text split at its <Measure ...> tags: is the element that begins at parts[i] a
    measure of the music? The other kind is the element of a multi-measure rest, which follows
    the first measure it covers and has <multiMeasureRest> before its voices. (Both it and a measure of
    irregular length have a len attribute, so the attribute does not tell them apart. And a distance
    written into the element may stand before it: a system that begins with a rest, on a page that was spread.)"""
    return "<multiMeasureRest>" not in parts[i + 1].partition("<voice>")[0]


def set_stretch(s, stretch):
    """Write <stretch> into the measures of an .mscx text: {measure: stretch}. A stretch already
    there is replaced. The stretch of a multi-measure rest is read from its own element, the
    <Measure len=...> that follows the first measure of the rest; on the measures under it, it does
    nothing. Returns the text and the measures written."""
    parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
    num, put = 0, []
    for i in range(1, len(parts), 2):
        plain = real_measure(parts, i)
        num += plain
        rest_follows = plain and i + 2 < len(parts) and not real_measure(parts, i + 2)
        if num in stretch and not rest_follows and num not in put:
            if re.search(r"<stretch>[^<]*</stretch>", parts[i + 1].split("<voice>")[0]):
                parts[i + 1] = re.sub(r"<stretch>[^<]*</stretch>", "<stretch>%s</stretch>" % stretch[num], parts[i + 1], count=1)
            else:
                parts[i + 1] = re.sub(r"(</eid>\n)(\s*)", lambda m: "%s%s<stretch>%s</stretch>\n%s" % (m.group(1), m.group(2), stretch[num], m.group(2)),
                                      parts[i + 1], count=1)
            put.append(num)
    return "".join(parts), put


def rests_off_staff(pdf_path, systems, measures):
    """{measure: staff spaces} for those of `measures` that begin a system and whose whole rest
    stands more than 1.5 staff spaces outside the staff (measured at the line it hangs from).
    In the first measure of a system that is narrow, MuseScore puts the player's own measure rest
    under a cue past the clef, outside the staff: below it with a ledger line when the cue is high.
    The same measure in the middle of a system is right."""
    out = {}
    firsts = [s[0] for s in systems if s[0]["first"] in measures]
    if not firsts:
        return out
    with pdf_pages.open(pdf_path) as doc:
        for b in firsts:
            page = doc.pages[b["page"] - 1]
            sp = (b["y1"] - b["y"]) / 4.0
            if sp <= 0:
                continue                        # a staff of one line
            for c in page.chars:
                if c["text"] not in WHOLE_RESTS or not b["x0"] <= c["x0"] <= b["x1"]:
                    continue
                at = page.height - c["matrix"][5]
                if not b["y"] - 8 * sp < at < b["y1"] + 8 * sp:
                    continue
                off = (at - b["y1"]) / sp if at > b["y1"] else (b["y"] - at) / sp if at < b["y"] else 0.0
                if off > 1.5:
                    out[b["first"]] = max(out.get(b["first"], 0.0), round(off, 1))
    return out


CRESC_WORDS = re.compile(r"^\s*(cresc|crescendo|cres)\.?\s*$", re.I)
DIM_WORDS = re.compile(r"^\s*(dim|dimin|diminuendo|decresc|decrescendo|decr)\.?\s*$", re.I)


STYLE_IN_USE = {"path": None}          # the house style of this run (set in main), for what is read from it after the import


def tempo_lines(s):
    """A tempo change with a line after it ("rit." and its dashes, text for everyone) arrives from
    the MusicXML as a plain text line: small upright type and a solid line. It is drawn as the
    score has it and as the other words of the tempo are printed: in dashes, in the type the
    style sets for tempo marks. Returns (text, lines changed)."""
    font = ""
    if STYLE_IN_USE["path"] and os.path.exists(STYLE_IN_USE["path"]):
        style = open(STYLE_IN_USE["path"], encoding="utf-8").read()
        for key, tag in (("tempoFontFace", "beginFontFace"), ("tempoFontSize", "beginFontSize"), ("tempoFontStyle", "beginFontStyle")):
            m = re.search(r"<%s>([^<]*)</%s>" % (key, key), style)
            if m:
                font += "<%s>%s</%s>" % (tag, m.group(1), tag)
    changed = [0]

    def one(m):
        words = " ".join(re.sub(r"<[^>]+>", "", m.group(2)).replace("&amp;", "&").split())
        if not make_part.TEMPO_CHANGE.match(words):
            return m.group(0)
        changed[0] += 1
        return m.group(1) + "<lineStyle>dashed</lineStyle>" + font + m.group(0)[len(m.group(1)):]
    s = re.sub(r"(<TextLine>)(?!\s*<lineStyle>)\s*<beginText>(.*?)</beginText>", one, s, flags=re.S)
    return s, changed[0]


def word_lines_to_hairpins(s):
    """A "cresc." or "dim." with a line after it arrives from the MusicXML as a plain text line,
    which MuseScore draws solid and places as other text lines. It becomes what MuseScore has for
    it, a crescendo or diminuendo line (a hairpin of the kind that is written as a word and
    dashes): drawn in dashes, it stands on the line of the dynamics and starts after a dynamic on
    the same note. A line the score has below the staff is told to stay below: on the staff of a
    singer MuseScore would put it above with the dynamics, into the words that stand there. Its start and its end are found in order on each staff; where two text lines
    of one staff overlap, the staff is left as it is. Returns (text, lines changed)."""
    out, changed = [], 0
    blocks = re.split(r'(<Staff id="\d+">)', s)
    for b in range(len(blocks)):
        block = blocks[b]
        if b == 0 or "<Spanner" not in block:
            out.append(block)
            continue
        spans = list(re.finditer(r'<Spanner type="TextLine">(.*?)</Spanner>', block, re.S))
        pairs, open_, clash = [], None, False
        for m in spans:
            if "<TextLine>" in m.group(1):
                if open_ is not None:
                    clash = True
                open_ = m
            elif open_ is not None:
                pairs.append((open_, m))
                open_ = None
        if clash:
            out.append(block)
            continue
        edits = []
        for start, end in pairs:
            word = re.search(r"<beginText>(.*?)</beginText>", start.group(1), re.S)
            word = re.sub(r"<[^>]+>", "", word.group(1)) if word else ""
            kind = 2 if CRESC_WORDS.match(word) else 3 if DIM_WORDS.match(word) else None
            if kind is None:
                continue
            body = start.group(1)
            line = re.search(r"<TextLine>(.*?)</TextLine>", body, re.S)
            eid = re.search(r"<eid>.*?</eid>", line.group(1))
            side = re.search(r"<placement>(\w+)</placement>", line.group(1))
            inner = "<HairPin>\n<subtype>%d</subtype>\n%s<beginText>%s</beginText>\n<continueText></continueText>\n%s</HairPin>" % (
                kind, "<direction>up</direction>\n" if side and side.group(1) == "above" else
                "<placement>below</placement>\n" if side and side.group(1) == "below" else "", word.strip(), (eid.group(0) + "\n") if eid else "")
            edits.append((start.start(), start.end(), '<Spanner type="HairPin">' + body[:line.start()] + inner + body[line.end():] + "</Spanner>"))
            edits.append((end.start(), end.end(), end.group(0).replace('<Spanner type="TextLine">', '<Spanner type="HairPin">', 1)))
            changed += 1
        for a, z, new in sorted(edits, reverse=True):
            block = block[:a] + new + block[z:]
        out.append(block)
    return "".join(out), changed


def plain_tab(s):
    """A TAB staff that stands under a five-line staff of the same part shows the fret numbers only:
    the rhythm is read from the five-line staff, so the TAB has no stems, no beams and no rests
    (house style, section 7.4; the way published guitar music is set). MuseScore's import gives every
    TAB staff its "common" type, with stems below the staff and rests. A part that has a TAB staff
    alone keeps them: its rhythm stands nowhere else. Returns the text and how many staves changed."""
    tabs = list(re.finditer(r'<StaffType group="tablature">.*?</StaffType>', s, flags=re.S))
    if not tabs or '<StaffType group="pitched">' not in s:
        return s, 0

    def plain(m):
        t = m.group(0)
        t = re.sub(r"<name>(tab\w*?)Common</name>", r"<name>\1Simple</name>", t)
        for tag, value in (("stemless", "1"), ("showRests", "0"), ("minimStyle", "0"), ("durations", "0")):
            if "<%s>" % tag in t:
                t = re.sub(r"<%s>[^<]*</%s>" % (tag, tag), "<%s>%s</%s>" % (tag, value, tag), t)
            elif tag == "stemless":
                t = re.sub(r"(</name>\n)(\s*)", r"\1\2<stemless>1</stemless>\n\2", t, count=1)
        return t

    out = re.sub(r'<StaffType group="tablature">.*?</StaffType>', plain, s, flags=re.S)
    return out, len(tabs) if out != s else 0


def section_staves(s, section):
    """A part made of several staves of a section: every staff but the section's own is hidden
    in the systems where it has no notes (MuseScore: "hide when empty" of the staff), and the
    staves are joined by a bracket, not by the brace the import gives a part on several staves
    (they are lines of one section, not the hands of one player). Returns (text, note)."""
    head_end = s.find("<trackName>")
    if head_end < 0 or not section:
        return s, None
    head, rest = s[:head_end], s[head_end:]
    pieces = re.split(r"(?=<Staff>)", head)
    if len(pieces) - 1 != len(section):
        return s, "the file has %d staves, the part %d: no staff is hidden where it is empty" % (len(pieces) - 1, len(section))
    hidden = 0
    for k, st in enumerate(section, 1):
        piece = pieces[k].replace('<bracket type="1"', '<bracket type="0"')
        if not st["main"] and "<hideWhenEmpty>" not in piece:
            piece = re.sub(r"(</StaffType>\n)(\s*)", r"\1\2<hideWhenEmpty>on</hideWhenEmpty>\n\2", piece, count=1)
            hidden += 1
        pieces[k] = piece
    return "".join(pieces) + rest, "%d of the %d staves are shown only in the systems where they have notes" % (hidden, len(section))


# The names of the staves at the start of a system that shows more than one staff of a section
# ("Solo Vln." over "Vln. I"). Measured on the composer's hand-made first violin part, in points:
# such a system stands 40 in from the margin; the names are 11.8 pt, each centred on a line 28 to
# the left of the staves, in the middle of its staff; the longer name ends 6.3 before the staves
# and begins 11.5 to the left of the margin of the other systems. A longer name than his moves
# the line and the system further in by these last two numbers.
STAFF_NAME = dict(size=11.8, axis_pt=28.0, gap_pt=6.3, indent_pt=40.0, overhang_pt=11.5, char=0.43)
NAME_TEXT = ('<StaffText>\n<autoplace>0</autoplace>\n<offset x="%.3f" y="%.3f"/>\n<sizeIsSpatiumDependent>0</sizeIsSpatiumDependent>\n'
             '<text><font size="%s"/>%s</text>\n</StaffText>\n')
NAME_START = (-12.0, 5.0)                   # where a name is first written, in staff spaces from its first note: then it is measured


def staff_names(plan, section):
    """The names of the staves of a part made of several staves of a section, and the room they
    take: dict(labels={staff: name}, axis_pt, indent_pt), or None for any other part and for a
    part whose plan names no staff."""
    labels = plan.get("staff_labels") or []
    if not section or len(labels) != len(section) or not any(labels):
        return None
    widest = max(STAFF_NAME["char"] * STAFF_NAME["size"] * len(x) for x in labels)
    axis = max(STAFF_NAME["axis_pt"], widest / 2 + STAFF_NAME["gap_pt"])
    return dict(labels={st["staff"]: labels[k] for k, st in enumerate(section) if labels[k]}, axis_pt=round(axis, 1),
                indent_pt=round(max(STAFF_NAME["indent_pt"], axis + widest / 2 - STAFF_NAME["overhang_pt"]), 1))


def named_systems(part, report, plan=None, systems=None):
    """{first measure of a system: [staves it shows]} for the systems that show more than one
    staff (plan_layout.build_units says which staves a measure shows): the systems of the page
    where it has been laid out (`systems`, from read_layout), those of the plan before that."""
    units = plan_layout.build_units(part, report)
    if systems:
        starts = sorted(sy[0]["first"] for sy in systems)
    else:
        starts = sorted({units[0]["first"]} | {int(m) for m in plan.get("system_breaks", [])} | {int(m) for m in plan.get("page_breaks", [])})
    out = {}
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) else float("inf")
        shown = sorted(set().union(*([set(u.get("staves", ())) for u in units if a <= u["first"] < b] or [set()])))
        if len(shown) > 1:
            out[a] = shown
    return out


def name_staves(s, names, named, sp_pt, first_indent_pt=0.0, first_measure=1, offsets=None):
    """Write the names of the staves into an .mscx text: before the first measure of every system
    in `named` a horizontal frame that moves the system in by the room of the names, and on each
    staff the system shows its name, a staff text that takes no room and moves nothing
    (autoplace off). offsets: {(measure, staff): (x, y)} in staff spaces from the first note of
    the staff, as set_staff_names measured them; NAME_START where none is given yet.
    Returns (text, names written)."""
    offsets = offsets or {}
    blocks = re.split(r'(<Staff id="\d+">)', s)
    written = 0
    for b in range(1, len(blocks), 2):
        staff = int(re.search(r"\d+", blocks[b]).group(0))
        parts = re.split(r"(<Measure(?: [^>]*)?>)", blocks[b + 1])
        num = first_measure - 1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1
            if num not in named:
                continue
            if staff == 1:
                width = names["indent_pt"] - (first_indent_pt if num == first_measure else 0.0)
                if width > 0.5:
                    parts[i] = "<HBox>\n<width>%.3f</width>\n</HBox>\n" % (width / sp_pt) + parts[i]
            if staff in named[num] and staff in names["labels"]:
                x, y = offsets.get((num, staff), NAME_START)
                text = NAME_TEXT % (x, y, STAFF_NAME["size"], names["labels"][staff].replace("&", "&amp;").replace("<", "&lt;"))
                parts[i + 1], k = re.subn(r"(<(?:Chord|Rest)>)", lambda m: text + m.group(1), parts[i + 1], count=1)
                written += k
        blocks[b + 1] = "".join(parts)
    return "".join(blocks), written


def measure_staff_names(pdf_path, systems, names, named, sp_pt):
    """Where the names of the staves stand on the page: {(measure, staff): (centre x, centre y,
    left of the staves, top line of the system)} in points, read from the PDF by the size of
    their type and their words, system by system from the top staff down; and the names that
    were not found."""
    found, missing = {}, []
    with pdf_pages.open(pdf_path) as pdf:
        for num, shown in sorted(named.items()):
            system = next((sy for sy in systems if sy[0]["first"] == num), None)
            if system is None:
                missing.append("m. %d does not begin a system on the page" % num)
                continue
            box = system[0]
            pg = pdf.pages[box["page"] - 1]
            words = [w for w in pg.extract_words(x_tolerance=1.5, y_tolerance=2, extra_attrs=["size"])
                     if abs(w["size"] - STAFF_NAME["size"]) < 0.2 and box["y"] - 8 * sp_pt < (w["top"] + w["bottom"]) / 2 < system[-1]["y1"] + 4 * sp_pt]
            rows = []                               # the words of one line, from the left
            for w in sorted(words, key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"])):
                if rows and abs((rows[-1][0]["top"] + rows[-1][0]["bottom"]) / 2 - (w["top"] + w["bottom"]) / 2) < 2.5:
                    rows[-1].append(w)
                else:
                    rows.append([w])
            rows = [sorted(r, key=lambda w: w["x0"]) for r in rows]
            for staff in [st for st in shown if st in names["labels"]]:
                want = "".join(names["labels"][staff].split())
                row = next((r for r in rows if "".join(w["text"] for w in r).replace(" ", "") == want), None)
                if row is None:
                    missing.append('"%s" at m. %d' % (names["labels"][staff], num))
                    continue
                rows.remove(row)
                found[(num, staff)] = ((row[0]["x0"] + row[-1]["x1"]) / 2, (min(w["top"] for w in row) + max(w["bottom"] for w in row)) / 2,
                                       box["x0"], box["y"])
    return found, missing


def set_staff_names(text, render, systems, names, named, sp_pt, first_indent_pt, first_measure, pdf_path):
    """Put the names of the staves where the hand-made part has them: each centred on a line
    names["axis_pt"] to the left of the staves, in the middle of its staff. A name is a text of its
    staff, so MuseScore sets it from the first note of the staff: where that is on the page is
    measured (the names as first written), the offsets are set, and the page is rendered and
    measured once more. How high a name stands over the top line of its staff is the same for
    every staff, and is read from the top staff of each system, whose top line the layout gives.
    Returns (text, systems, dict(written, off_by_pt, not_found))."""
    start = {key: NAME_START for key in ((num, st) for num, shown in named.items() for st in shown if st in names["labels"])}
    found, missing = measure_staff_names(pdf_path, systems, names, named, sp_pt)
    tops = sorted(found[(num, st)][1] - found[(num, st)][3] for (num, st) in found if st == min(named[num]))
    if not tops:
        return text, systems, dict(written=0, off_by_pt=None, not_found=missing or ["no name was found on the page"])
    above = tops[len(tops) // 2]                    # the centre of a name as first written, from the top line of its staff
    offsets = {}
    for key, (cx, cy, left, top) in found.items():
        offsets[key] = (start[key][0] + (left - names["axis_pt"] - cx) / sp_pt, start[key][1] + (2.0 * sp_pt - above) / sp_pt)
    plain = re.sub(r"<HBox>\n<width>[^<]*</width>\n</HBox>\n", "", re.sub(
        r'<StaffText>\n<autoplace>0</autoplace>\n<offset x="[^"]*" y="[^"]*"/>\n<sizeIsSpatiumDependent>0</sizeIsSpatiumDependent>\n<text><font size="%s"/>[^<]*</text>\n</StaffText>\n'
        % STAFF_NAME["size"], "", text))
    text, written = name_staves(plain, names, named, sp_pt, first_indent_pt, first_measure, offsets)
    pdf_now, systems = render(text)
    again, missing = measure_staff_names(pdf_now, systems, names, named, sp_pt)
    off = max([abs(left - names["axis_pt"] - cx) for (cx, cy, left, top) in again.values()] or [0.0])
    return text, systems, dict(written=written, off_by_pt=round(off, 1), not_found=missing)


def staff_tops_on_page(pg, sp_pt):
    """The top lines of the five-line staves of a PDF page, from the top down, in points.
    MuseScore draws a staff line measure by measure as a horizontal line; five of them one staff
    space apart are a staff (a ledger line is shorter than any measure and is not counted)."""
    ys = sorted({round(l["top"], 1) for l in pg.lines if abs(l["top"] - l["bottom"]) < 0.3 and l["x1"] - l["x0"] > 20})
    has = lambda y: any(abs(v - y) <= 0.45 for v in ys)
    tops = []
    for y in ys:
        if all(has(y + k * sp_pt) for k in range(1, 5)) and not has(y - sp_pt) and not (tops and y - tops[-1] < 1.0):
            tops.append(y)
    return tops


def section_view(part, report, own_staff, sp_pt):
    """A part made of several staves of a section, for place_text.py, which reads a part on one
    staff: every staff a system shows becomes a system of its own, and the measures of staff k
    (from 0) are numbered apart by k x place_text.VIEW_STEP. Returns (view_of, to_view):
    view_of(systems) is the `view` for place_text.place (the top staff each measure's system
    shows), to_view(pdf, systems) turns the systems of a rendering into those of the staves, read
    from the staff lines of the page; it raises ValueError when the page does not show the staves
    the part expects."""
    units = plan_layout.build_units(part, report)
    step = place_text.VIEW_STEP

    def shown_in(systems):
        starts = sorted(sy[0]["first"] for sy in systems)
        out = {}
        for k, a in enumerate(starts):
            b = starts[k + 1] if k + 1 < len(starts) else float("inf")
            out[a] = sorted(set().union(*([set(u.get("staves", ())) for u in units if a <= u["first"] < b] or [set()]))) or [own_staff]
        return out

    def view_of(systems):
        shown, top = shown_in(systems), {}
        for sy in systems:
            for box in sy:
                for m in range(box["first"], box["last"] + 1):
                    top[m] = min(shown[sy[0]["first"]]) - 1
        return dict(top=top)

    def to_view(pdf_path, systems):
        shown, out, tops_of = shown_in(systems), [], {}
        with pdf_pages.open(pdf_path) as pdf:
            for sy in systems:
                page = sy[0]["page"]
                if page not in tops_of:
                    tops_of[page] = staff_tops_on_page(pdf.pages[page - 1], sp_pt)
                tops = [t for t in tops_of[page] if sy[0]["y"] - 0.8 <= t <= sy[0]["y1"] - 4 * sp_pt + 0.8]
                staves = shown[sy[0]["first"]]
                if len(tops) != len(staves):
                    raise ValueError("the system at m. %d shows %d staves on the page, and the part expects %d there"
                                     % (sy[0]["first"], len(tops), len(staves)))
                for top, st in zip(tops, staves):
                    out.append([dict(box, y=top, y1=top + 4 * sp_pt, first=box["first"] + step * (st - 1), last=box["last"] + step * (st - 1))
                                for box in sy])
        return sorted(out, key=lambda s: (s[0]["page"], s[0]["y"]))

    return view_of, to_view


def out_of_view(x, staves=()):
    """The report of place_text.place for a part read through section_view, in the part's own
    terms: "m. 20066" is m. 66 of the third staff, and "system 27" is the 27th staff of the
    part from the top of page 1 (staves: for each of them, (first measure, staff, page))."""
    step = place_text.VIEW_STEP
    if isinstance(x, str):
        x = re.sub(r"\bm\. (\d{5,})", lambda m: "m. %d (staff %d)" % (int(m.group(1)) % step, int(m.group(1)) // step + 1), x)
        return re.sub(r"\bsystem (\d+)\b", lambda m: ("staff %d of the system at m. %d (page %d)" % (staves[int(m.group(1)) - 1][1], staves[int(m.group(1)) - 1][0],
                                                                                                   staves[int(m.group(1)) - 1][2])
                                                     if 0 < int(m.group(1)) <= len(staves) else m.group(0)), x)
    if isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x % step if x >= step else x
    if isinstance(x, dict):
        return {out_of_view(k, staves) if isinstance(k, str) else k: out_of_view(v, staves) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(out_of_view(v, staves) for v in x)
    return x


def polish_mscx(path, hide_numbers=(), stretch=None, movement_gap=0, sections=None, name_list=(), part_xml=None, section=None, staff_naming=None, apart=(), numbers=None):
    """Repairs to MuseScore's own file after the MusicXML import. Returns the list of repairs.

    section: the staves of a part made of several staves of a section (make_part.join_section):
    all but the section's own staff are shown only where they have notes (section_staves).

    sections: the staff of a percussion part, [dict(measure, lines, pitched)] from make_part.py:
    where it begins and where it changes between one line and five.
    name_list: lines to print under the part name on page 1, in the size of a cue label (the
    instruments of a percussion player).

    apart: [first measure of the part, measures of rest that do not join the measure of rest before them].
    numbers: {measure as the scripts count: XML for it}, where the score's own numbers are another sequence (score_shape.number_marks).
    hide_numbers: measures whose number is not printed (a system that starts with a rehearsal letter).
    movement_gap: points between the subtitle and the heading of the movement ("I"), which
    make_part.py writes as a second line of the subtitle. The gap is an empty line of that size.
    stretch: {measure: factor}: MuseScore's layout stretch for that measure, or for the
    multi-measure rest that begins there (what "Format > Stretch" sets by hand). A rest with
    stretch v is 7.3 pt + v x (its own width - 7.3 pt) wide before the system is justified.
    """
    s = open(path, encoding="utf-8").read()
    done = []
    # a silent note of the score printed at full size (make_part.FULL_SIZE_MARK): the import made its
    # chord small like a cue; make it full size again and take the marking colour off. It stays silent.
    mark = '<color r="0" g="0" b="1" a="255"/>'
    k = sum(1 for c in re.findall(r"<Chord>.*?</Chord>", s, flags=re.S) if mark in c)
    if k:
        s = re.sub(r"<Chord>.*?</Chord>", lambda m: m.group(0).replace("<small>1</small>", "") if mark in m.group(0) else m.group(0), s, flags=re.S)
        s = s.replace(mark, "")
        done.append("%d silent note(s) of the score printed at full size" % k)
    s, k = word_lines_to_hairpins(s)
    if k:
        done.append("%d \"cresc.\" or \"dim.\" line(s) made crescendo or diminuendo lines" % k)
    s, k = tempo_lines(s)
    if k:
        done.append("%d line(s) of a tempo change drawn in dashes, in the type of the tempo marks" % k)
    if apart and apart[1] or numbers:
        parts, num = re.split(r"(<Measure(?: [^>]*)?>)", s), apart[0] - 1
        for i in range(1, len(parts), 2):
            if "<Staff id=" in parts[i - 1] and i > 1 and num >= apart[0]:
                break                       # (these belong to the measure: written once, in the first staff)
            if real_measure(parts, i):
                num += 1
                own = "\n<breakMultiMeasureRest>1</breakMultiMeasureRest>" if num in apart[1] and "<breakMultiMeasureRest>" not in parts[i + 1] else ""
                if numbers:
                    parts[i + 1] = re.sub(r"\s*<(irregular|noOffset)>[^<]*</\1>", "", parts[i + 1])
                    own += "\n" + numbers[num] if num in numbers else ""
                parts[i + 1] = re.sub(r"^(\s*<eid>[^<]*</eid>)?", lambda m: m.group(0) + own, parts[i + 1], count=1) if own else parts[i + 1]
        s = "".join(parts)
    if part_xml:
        s, k = title_styles(s, part_xml)
        if k:
            done.append("%d line(s) of the title block put back in place: the import took them for the composer's or another's name" % k)
    s, note = title_frame(s)                # before anything is added to the texts of the frame
    if note:
        done.append(note)
    if section and staff_naming:                # (names, named systems, staff space, indent of the first system, first measure)
        s, k = name_staves(s, *staff_naming)
        if k:
            done.append("%d name(s) of staves written at the start of the systems that show more than one staff" % k)
    if section:
        s, note = section_staves(s, section)
        if note:
            done.append(note)
    # "L'istesso tempo (Tempo I " + metronome + ")" arrives as "(Tempo I ) [note] = 138":
    # put the note back inside the parentheses
    pat = re.compile(r"\(([^()<]*?)\s*(?:</b>\s*<b>)?\)</b>\s*<sym>(met\w+)</sym>((?:<font [^>]*/>)*)( = [\d.]+)")
    s, n = pat.subn(lambda m: "(%s </b><sym>%s</sym>%s%s<b>)</b>" % (m.group(1).rstrip(), m.group(2), m.group(3), m.group(4)), s)
    if n:
        done.append("metronome mark moved back inside its parentheses in %d tempo text(s)" % n)
    if hide_numbers:
        # the measures of the music come in order; the element of a multi-measure rest follows the
        # first measure it covers and carries its own number (real_measure tells them apart)
        parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
        num = hidden = 0
        for i in range(1, len(parts), 2):
            if real_measure(parts, i):
                num += 1
            if num in hide_numbers and "<measureNumberMode>" not in parts[i + 1][:400]:
                parts[i + 1] = re.sub(r"(</eid>\n)(\s*)", r"\1\2<measureNumberMode>2</measureNumberMode>\n\2", parts[i + 1], count=1)
                hidden += 1
        s = "".join(parts)
        done.append("measure number hidden at m. %s" % ", ".join(str(x) for x in sorted(hide_numbers)))
    if movement_gap:
        # an empty line takes the height of the line before it, whatever size it is given; a line
        # that holds one space takes its own
        def spaced(m):
            size = re.search(r'<font size="([^"]+)"/>', m.group(2))
            return '%s%s<br/><font size="%s"/>\u00a0<br/>%s%s' % (m.group(1), m.group(2), movement_gap,
                                                              '<font size="%s"/>' % size.group(1) if size else "", m.group(3))
        s, k = re.subn(r"(<style>subtitle</style>(?:(?!</Text>|<text>).)*<text>)((?:(?!</text>).)*)<br/>((?:(?!<br/>|</text>).)*</text>)", spaced, s, count=1, flags=re.S)
        if k:
            done.append("movement heading set %s pt below the subtitle" % movement_gap)
    if sections:
        # A percussion part. The MusicXML import gives the whole part the staff it begins with;
        # the changes between one line and five are added here as staff type changes, which
        # MuseScore keeps at the level of the measure, before its first voice. A one-line staff
        # is drawn as the middle line of a five-line staff (yoffset 2): the line then runs on
        # into the middle line of a pitched section, as in the hand-made parts, and every
        # distance above and below the staff is that of a five-line staff. No key signature and
        # no ledger lines on one line (a note three steps above the line stands free).
        def staff_type(sec):
            if sec["lines"] == 1:
                inner = "<lines>1</lines><yoffset>2</yoffset><keysig>0</keysig><ledgerlines>0</ledgerlines>"
            else:
                inner = "" if sec["pitched"] else "<keysig>0</keysig>"
            return '<StaffType group="pitched"><name>stdNormal</name>%s</StaffType>' % inner
        s, k = re.subn(r'<StaffType group="pitched">.*?</StaffType>', lambda m: staff_type(sections[0]), s, count=1, flags=re.S)
        want = {sec["measure"]: sec for sec in sections[1:]}
        parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
        num, put = 0, []
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1
            if num in want and "<StaffTypeChange>" not in parts[i + 1][:400]:
                parts[i + 1] = re.sub(r"(</eid>\n)(\s*)", lambda m: "%s%s<StaffTypeChange>%s</StaffTypeChange>\n%s" % (
                    m.group(1), m.group(2), staff_type(want[num]), m.group(2)), parts[i + 1], count=1)
                put.append(num)
        s = "".join(parts)
        # a line the score draws in dashes (a vibraphone's pedal: "Ped. - - - *") arrives as a plain text line
        s, dashed = re.subn(r"(<TextLine>)(?!\s*<lineStyle>)", r"\1<lineStyle>dashed</lineStyle>", s)
        if dashed:
            done.append("%d line(s) drawn in dashes" % dashed)
        s, joined = pedals_with_their_dashes(s)
        if joined:
            done.append("%d pedal mark(s) and the dashes after them made one line" % joined)
        if len({sec["pitched"] for sec in sections}) > 1:
            # A part that goes between unpitched percussion and a pitched instrument (a vibraphone).
            # MuseScore draws a clef change only when the clef suits the instrument at that
            # moment: a percussion clef for an instrument that has a drum set, any other clef for
            # one that has none. So each section gets an instrument of its kind, through an
            # instrument change without text at its first measure. The drum set says only where a
            # written note stands: the note on the line (F5) on line 0, each step above it one
            # line number less. Note heads and stems are those of the notes themselves.
            natural = lambda k: 12 * (k // 7 + 1) + (0, 2, 4, 5, 7, 9, 11)[k % 7]      # MIDI number of diatonic number k
            lines = {natural(5 * 7 + 3 + k): -k for k in range(-7, 8)}                # pitch: line number in the drum set
            # The drum set also says which head a note has: on such a staff MuseScore gives every
            # note the head of its pitch in the drum set, whatever head the note came with (the x
            # of crash cymbals came out as an ordinary head). A note with another head is
            # therefore moved to a pitch of its own, which the drum set draws at the same place
            # with that head. A pitch means nothing here but a place and a head.
            free = (p for p in range(127, 0, -1) if p not in lines)
            heads, lost = {}, []                    # (pitch, head): the pitch that stands for the two; measures where it failed
            parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
            num, pitched = 0, sections[0]["pitched"]
            for i in range(1, len(parts), 2):
                if not real_measure(parts, i):
                    continue
                num += 1
                if num in want:
                    pitched = want[num]["pitched"]
                if pitched or "<head>" not in parts[i + 1]:
                    continue

                def own_pitch(m, num=num):
                    head, pitch = re.search(r"<head>([\w-]+)</head>", m.group(0)), re.search(r"<pitch>(\d+)</pitch>", m.group(0))
                    if head is None or head.group(1) == "normal" or pitch is None:
                        return m.group(0)
                    key = (int(pitch.group(1)), head.group(1))
                    if key[0] not in lines:
                        lost.append(num)
                        return m.group(0)
                    if key not in heads:
                        heads[key] = next(free)
                    return m.group(0).replace(pitch.group(0), "<pitch>%d</pitch>" % heads[key], 1)
                parts[i + 1] = re.sub(r"<Note>.*?</Note>", own_pitch, parts[i + 1], flags=re.S)
            s = "".join(parts)
            if heads:
                done.append("note heads kept through the drum set: %s" % ", ".join(
                    "%s on line %+d" % (h, -lines[p]) for (p, h) in sorted(heads)))
            if lost:
                done.append("NOTE HEADS NOT KEPT at m. %s (a note off the places of the drum set)" % ", ".join(map(str, sorted(set(lost)))))
            drums = "".join('<Drum pitch="%d"><head>%s</head><line>%d</line><voice>0</voice><name>line %+d%s</name><stem>2</stem></Drum>'
                            % (p, h, line, -line, "" if h == "normal" else ", " + h)
                            for p, h, line in [(p, "normal", line) for p, line in sorted(lines.items())]
                            + [(q, h, lines[p]) for (p, h), q in sorted(heads.items())])
            kinds = {False: '<Instrument id="percussion"><trackName>Percussion</trackName><useDrumset>1</useDrumset>%s<clef>PERC</clef></Instrument>' % drums,
                     True: '<Instrument id="vibraphone"><trackName>Pitched percussion</trackName><clef>G</clef></Instrument>'}
            if not sections[0]["pitched"]:
                s, k2 = re.subn(r"(<Instrument id=[^>]*>)(.*?)(</Instrument>)", lambda m: "%s%s<useDrumset>1</useDrumset>%s%s" % (
                    m.group(1), re.sub(r"<useDrumset>.*?</useDrumset>|<Drum .*?</Drum>", "", m.group(2), flags=re.S), drums, m.group(3)), s, count=1, flags=re.S)
            parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
            num, changed = 0, []
            for i in range(1, len(parts), 2):
                if not real_measure(parts, i):
                    continue
                num += 1
                if num in want and "<InstrumentChange>" not in parts[i + 1]:
                    parts[i + 1] = parts[i + 1].replace("<voice>", "<voice><InstrumentChange>%s<init>1</init><visible>0</visible><text></text></InstrumentChange>"
                                                        % kinds[want[num]["pitched"]], 1)
                    changed.append(num)
            s = "".join(parts)
            done.append("instrument of the staff changed with its sections at m. %s (so that every clef change is drawn)" % ", ".join(map(str, changed)))
        done.append("percussion staff: begins on %d line%s%s" % (sections[0]["lines"], "" if sections[0]["lines"] == 1 else "s",
                    "; changes at m. %s" % ", ".join("%d (%d)" % (m, want[m]["lines"]) for m in put) if put else ""))
        if k != 1 or len(put) != len(want):
            done.append("PERCUSSION STAFF NOT SET AS PLANNED (%d staff found, %d of %d changes)" % (k, len(put), len(want)))
    # A word before a dynamic ("subito mp", "sempre f": Finale writes the two as one direction,
    # the word first) comes in as an expression followed by a dynamic, and MuseScore puts the
    # expression after the dynamic: "mp subito". Written into the dynamic's own text, the two
    # read in the file's order. MuseScore keeps the dynamic itself at its note (centerOnNotehead,
    # on by default), the word before it; place_text.py keeps the word clear of the barline.
    letters = {"p": "dynamicPiano", "m": "dynamicMezzo", "f": "dynamicForte", "r": "dynamicRinforzando",
               "s": "dynamicSforzando", "z": "dynamicZ", "n": "dynamicNiente"}
    # the dot of a dotted note in a metronome mark: the import sets a space of the music font before it, which is
    # as wide as a letter; a hair space of the text font leaves it as near as notation programs print it
    s, k = re.subn(r"(<sym>metNote\w+</sym>)<sym>(?:space|noSym)</sym>(<sym>metAugmentationDot</sym>)", "\\1\u200a\\2", s)
    if k:
        done.append("%d dot(s) of a metronome mark moved to their note" % k)
    # a dynamic made of the letters of dynamics that has no name in MusicXML ("fpp") comes in as text:
    # written with the signs of the music font it looks like the others
    spelled = []

    def with_signs(m):
        text = re.sub(r"<[^>]*>", "", m.group(2)).strip()
        if not re.fullmatch(r"[pmfrszn]+", text):
            return m.group(0)
        spelled.append(text)
        return "%s<text>%s</text>" % (m.group(1), "".join("<sym>%s</sym>" % letters[c] for c in text))
    s = re.sub(r"(<Dynamic>\s*<subtype>other-dynamics</subtype>(?:(?!</Dynamic>|<text>).)*)<text>((?:(?!</text>).)*)</text>", with_signs, s, flags=re.S)
    if spelled:
        done.append("%d dynamic(s) without a name in MusicXML set in the signs of the music font: %s" % (len(spelled), ", ".join(sorted(set(spelled)))))
    joined, bracketed = [], []
    # The other order ("p sub.": the dynamic, then the word, in one direction of the part) comes in
    # the same way, and there MuseScore's own order is the file's: such a pair is left alone.
    dynamic_first, left_alone = set(), []
    if part_xml:
        for d in ET.parse(part_xml).getroot().iter("direction"):
            kinds = [x for dt in d.findall("direction-type") for x in dt]
            tags = [x.tag for x in kinds]
            if "dynamics" in tags and "words" in tags and tags.index("dynamics") < tags.index("words"):
                sub = "".join(c.tag for x in kinds if x.tag == "dynamics" for c in x)
                dynamic_first |= {(" ".join((x.text or "").split()), sub) for x in kinds if x.tag == "words"}

    side = lambda block: (re.findall(r"<direction>(\w+)</direction>", block) or [None])[0]

    def join(m):
        word, dyn, sub = re.sub(r"</?i>", "", m.group(2)).strip(), m.group(3), m.group(4)     # the import writes the word in <i>
        if re.sub(r"\s", "", word) in ("[]", "()") and all(c in letters for c in sub) and side(m.group(1)) == side(dyn):
            # a dynamic in brackets (an editor's): the two brackets come as one word before the
            # dynamic; they are written around it, upright, as the score has them
            pair = re.sub(r"\s", "", word)
            bracketed.append(pair[0] + sub + pair[1])
            # (a thin space before the closing bracket: the italic f leans into it)
            return dyn.replace("</subtype>", "</subtype>\n<text>%s%s\u2009%s</text>" % (pair[0], "".join("<sym>%s</sym>" % letters[c] for c in sub), pair[1]), 1)
        if not word or "<" in word or len(word.split()) > 2 or any(c not in letters for c in sub) or side(m.group(1)) != side(dyn):
            return m.group(0)
        if (" ".join(word.split()), sub) in dynamic_first:
            left_alone.append("%s %s" % (sub, word))
            return m.group(0)
        joined.append("%s %s" % (word, sub))
        syms = "".join("<sym>%s</sym>" % letters[c] for c in sub)
        return dyn.replace("</subtype>", "</subtype>\n<text><i>%s </i>%s</text>" % (word, syms), 1)
    s = re.sub(r"(<Expression>(?:(?!</Expression>).)*?<text>((?:(?!</text>).)*)</text>\s*</Expression>\s*)(<Dynamic>\s*<subtype>(\w+)</subtype>(?:(?!</Dynamic>).)*</Dynamic>)",
               join, s, flags=re.S)
    if joined:
        done.append("word written before its dynamic, as the file has the two: %s" % ", ".join("'%s'" % j for j in joined))
    if left_alone:
        done.append("word after its dynamic, as the file has the two: %s" % ", ".join("'%s'" % j for j in left_alone))
    if bracketed:
        done.append("dynamic in brackets, the brackets around it as in the score: %s" % ", ".join(bracketed))
    # A word under the staff next to a dynamic ("p senza Ped."), with a hairpin that begins in the
    # same measure: MuseScore sets the word on the line of the dynamic and draws the hairpin
    # through it. Taken off that line (snapToDynamics), the word stands under the staff and the
    # hairpin under the word, as in the hand-made parts.
    def unsnap(block):
        out, pos, k = [], 0, 0
        for m in re.finditer(r"<Expression>.*?</Expression>", block, re.S):
            rest = block[m.end():]
            if ("<direction>down</direction>" in m.group(0) and "<snapToDynamics>" not in m.group(0)
                    and re.search(r'<Spanner type="HairPin">\s*<HairPin>', rest)):
                out.append(block[pos:m.start()] + m.group(0).replace("<text>", "<snapToDynamics>0</snapToDynamics><text>", 1))
                pos, k = m.end(), k + 1
        return "".join(out) + block[pos:], k
    parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
    freed = 0
    for i in range(2, len(parts), 2):
        if "<Expression>" in parts[i]:
            parts[i], k = unsnap(parts[i])
            freed += k
    s = "".join(parts)
    if freed:
        done.append("%d word(s) under the staff taken off the line of the dynamics, where a hairpin would run through them" % freed)
    if name_list:
        esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        more = '<br/><font size="%s"/>%s' % (NAME_LIST_SIZE, "<br/>".join(esc(t) for t in name_list))
        s, k = re.subn(r"(<style>poet</style>(?:(?!</Text>).)*?<text>(?:(?!</text>).)*)", lambda m: m.group(1) + more, s, count=1, flags=re.S)
        done.append("instruments listed under the part name" if k else "PART NAME NOT FOUND: the list of instruments is missing")
    if "<HarpPedalDiagram>" in s:
        # A harp pedal diagram at the start of a multi-measure rest is not drawn: MuseScore does not
        # carry it over into the rest. The same diagram as staff text made of the pedal symbols is
        # carried over like any text, so every diagram is written that way, and copied into the
        # rest that begins in its measure. How large the symbols are is a value of the style
        # (staffTextMusicalSymbolSize); a size given in the text itself is not applied to them.
        sign = {"0": "harpPedalRaised", "1": "harpPedalCentered", "2": "harpPedalLowered"}

        def as_text(m):
            ind, states = m.group(1), re.findall(r'<string name="\d">(\d)</string>', m.group(0))
            syms = "".join("<sym>%s</sym>" % (sign[x]) + ("<sym>harpPedalDivider</sym>" if i == 2 else "") for i, x in enumerate(states))
            side = re.search(r"<placement>(\w+)</placement>", m.group(0))
            return ("%s<StaffText>\n%s  <placement>%s</placement>\n%s  <text>%s</text>\n%s  </StaffText>\n"
                    % (ind, ind, side.group(1) if side else "below", ind, syms, ind))
        parts = re.split(r"(<Measure(?: [^>]*)?>)", s)
        made = 0
        for i in range(1, len(parts), 2):
            body = parts[i + 1]
            found = re.search(r"([ \t]*)<HarpPedalDiagram>.*?</HarpPedalDiagram>\n", body, re.S)
            if not found:
                continue
            text = as_text(found)
            parts[i + 1] = body[:found.start()] + text + body[found.end():]
            made += 1
            if real_measure(parts, i) and i + 2 < len(parts) and not real_measure(parts, i + 2):     # a rest begins here
                rest = parts[i + 3]
                at = re.search(r"\n[ \t]*<(Tempo|StaffText|SystemText|RehearsalMark|Rest)>", rest)
                if at:
                    parts[i + 3] = rest[:at.start() + 1] + text + rest[at.start() + 1:]
        s = "".join(parts)
        if made:
            done.append("pedal diagram written as text (%d)" % made)
    s, k = plain_tab(s)
    if k:
        done.append("TAB staff under a five-line staff drawn without stems and rests (%d)" % k)
    if stretch:
        s, put = set_stretch(s, stretch)
        done.append("widened: %s" % ", ".join("m. %d x %s" % (m, stretch[m]) for m in put))
    if part_xml:                            # what the import lost or draws otherwise than the score (import_repairs.py)
        s, _, _ = nested_tuplets.put_back(s, part_xml)
        s, more = import_repairs.repair(s, part_xml, real_measure, one_line=bool(sections))
        s, plain = import_repairs.tuplets_without_bracket(s, part_xml, real_measure)
        s, numberless = import_repairs.tuplets_without_number(s)
        if numberless:
            more = list(more) + ["tuplets without their number, as the score has them (%d)" % numberless]
        if plain:
            more = list(more) + ["tuplets without a bracket, as the score has them: %s" % ", ".join("m. %d" % m for m in plain)]
        s, over = import_repairs.beams_as_written(s, part_xml, real_measure)
        if over:
            more = list(more) + ["beams put back that the import lost (over a barline, or from the middle of one): %s" % ", ".join("m. %d" % m for m in over)]
        s, tidied = import_repairs.marks_to_their_notes(s, real_measure)
        if tidied:
            first = min(int(m.get("number")) for m in ET.parse(part_xml).getroot().find("part").findall("measure"))
            more = list(more) + ["marks set exactly at their notes inside tuplets (MuseScore would have filled the gap with rests): %s"
                                 % ", ".join("m. %d" % (m + first - 1) for m in tidied)]
        done += more
    open(path, "w", encoding="utf-8").write(s)
    return done


BALANCE = 0.8               # how far the room between systems is evened out (1: the same clear height everywhere)
MIN_CLEAR_PT = 8.0          # no two systems are brought closer than this, measured where they come closest
FOOTNOTE_SIZE = 14          # pt, the size of a cue label
FOOTNOTE_LINE_PT = 16.5     # height of one line of a footnote


def clear_height(pdf_path, upper, lower, dpi=50):
    """How much room there is between two systems that follow each other on a page: (the smallest
    clear height, the mean clear height) in points, measured on the printed page. The page is
    read as a picture; the emptiest row between the two staves is taken as the line that divides
    what belongs to the upper system from what belongs to the lower, and in every column the
    white run through that row is measured."""
    page = upper[0]["page"]
    out = subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", pdf_path], capture_output=True).stdout
    m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", out)
    w, h, data = int(m.group(1)), int(m.group(2)), out[m.end():]
    k = dpi / 72.0
    ra, rb = int(upper[0]["y1"] * k) + 2, int(lower[0]["y"] * k) - 2
    c0, c1 = max(0, int(min(upper[0]["x0"], lower[0]["x0"]) * k)), min(w, int(max(upper[-1]["x1"], lower[-1]["x1"]) * k))
    if rb - ra < 3 or c1 <= c0:
        return 0.0, 0.0
    ink = lambda r, c: data[r * w + c] < 160
    counts = [sum(1 for c in range(c0, c1) if ink(r, c)) for r in range(ra, rb)]
    row = ra + min(range(len(counts)), key=lambda i: (counts[i], abs(i - len(counts) / 2)))
    runs = []
    for c in range(c0, c1):
        if ink(row, c):
            runs.append(0)
            continue
        up = down = 0
        while row - up - 1 >= ra and not ink(row - up - 1, c):
            up += 1
        while row + down + 1 < rb and not ink(row + down + 1, c):
            down += 1
        runs.append(up + down + 1)
    return min(runs) / k, sum(runs) / len(runs) / k


INK_TABLE = bytes(1 if v < 160 else 0 for v in range(256))
INK_RUN = re.compile(b"\x01+")
_page_bits = {}


def page_bits(pdf_path, page, dpi=100):
    """A page as a picture, one byte for each pixel, 1 where something is printed: (width, height,
    bytes). Kept while the file stays the same."""
    key = (pdf_path, os.stat(pdf_path).st_mtime_ns, page, dpi)
    if key not in _page_bits:
        if any(k[:2] != key[:2] for k in _page_bits):
            _page_bits.clear()              # one rendering of the part at a time
        out = subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", pdf_path], capture_output=True).stdout
        m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", out)
        _page_bits[key] = (int(m.group(1)), int(m.group(2)), out[m.end():].translate(INK_TABLE))
    return _page_bits[key]


def room_between(pdf_path, upper, lower, sp_pt, above=(), below=(), dpi=100, parts=False):
    """The room between two systems that follow each other on a page: (the smallest white between
    anything that belongs to the upper system and anything that belongs to the lower one, in
    points, counted column by column; the place: (x, bottom of the upper, top of the lower) in
    points, or None).

    The page is read as a picture, and every connected piece of ink between the last staff of
    the upper system and the first staff of the lower one is given to one of the two:

    - what touches a staff belongs to its system (notes, stems, beams, barlines);
    - a mark the file knows belongs to the system the file has it in. below: the marks under the
      last staff of the upper system, above: those over the first staff of the lower one, each
      (x0, x1, top, bottom) in points as place_text.marks_by_system gives them. A piece of ink
      whose middle lies in such a band belongs to that mark;
    - everything else (slurs, notes on ledger lines, numbers, the frame of a rehearsal letter)
      goes with whatever it stands nearest to, straight above or below it, nearest first.

    Who owns a piece cannot be read from where it stands: a tempo mark over a line of italic
    text is nearer to the staff above than to its own, and the widest white line across the
    page may run between those two lines of text, inside one system. That is why the marks are
    asked for. Without them a mark goes with what it stands nearest to, and a system whose text
    stands high is measured too generously, never too tightly: a piece given to the wrong
    system is nearer to that one than to its own, and then its own distance is what is counted.

    parts: return what was found as well (a dict with the grid of pieces and their owners), for
    a picture of it (analysis/tools/room_between_systems.py)."""
    page = upper[0]["page"]
    w, h, bits = page_bits(pdf_path, page, dpi)
    k = dpi / 72.0
    r0 = max(0, int(round((upper[0]["y1"] - 4 * sp_pt) * k)) - 1)
    r1 = min(h, int(round((lower[0]["y"] + 4 * sp_pt) * k)) + 2)
    c0 = max(0, int((min(upper[0]["x0"], lower[0]["x0"]) - 4 * sp_pt) * k))
    c1 = min(w, int((max(upper[-1]["x1"], lower[-1]["x1"]) + 4 * sp_pt) * k) + 1)
    staff_a = int(round(upper[0]["y1"] * k)) + 1 - r0          # rows before this one lie in the upper staff
    staff_b = int(round(lower[0]["y"] * k)) - 1 - r0           # rows from this one on lie in the lower staff
    if c1 <= c0 or staff_b - staff_a < 2:
        return (0.0, None, None) if parts else (0.0, None)
    width, height = c1 - c0, r1 - r0
    # the connected pieces of ink, row by row
    parent = []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    rows, prev = [], []
    for r in range(r0, r1):
        cur, j = [], 0
        for m in INK_RUN.finditer(bits[r * w + c0:r * w + c1]):
            x0, x1 = m.span()
            piece = None
            while j < len(prev) and prev[j][1] < x0:            # ends before this run begins, not even corner to corner
                j += 1
            i = j
            while i < len(prev) and prev[i][0] <= x1:
                root = find(prev[i][2])
                if piece is None:
                    piece = root
                elif root != piece:
                    parent[root] = piece
                i += 1
            if piece is None:
                piece = len(parent)
                parent.append(piece)
            cur.append((x0, x1, piece))
        rows.append(cur)
        prev = cur
    grid = [[-1] * width for _ in range(height)]
    box = {}                                                    # piece: [first row, last row, first column, last column]
    for r, cur in enumerate(rows):
        for x0, x1, piece in cur:
            g = find(piece)
            grid[r][x0:x1] = [g] * (x1 - x0)
            q = box.get(g)
            if q is None:
                box[g] = [r, r, x0, x1 - 1]
            else:
                q[1], q[2], q[3] = r, min(q[2], x0), max(q[3], x1 - 1)
    owner = {}
    for g, (ra, rb, ca, cb) in box.items():
        if ra < staff_a and rb >= staff_b:                      # one piece of ink from staff to staff
            place = ((c0 + (ca + cb) / 2.0) / k, (r0 + staff_a) / k, (r0 + staff_b) / k)
            return (0.0, place, None) if parts else (0.0, place)
        if ra < staff_a or rb >= staff_b:
            owner[g] = "upper" if ra < staff_a else "lower"
    for g, (ra, rb, ca, cb) in box.items():
        if g not in owner:
            x, y = (c0 + (ca + cb + 1) / 2.0) / k, (r0 + (ra + rb + 1) / 2.0) / k
            up = any(m[0] - 1 <= x <= m[1] + 1 and m[2] <= y <= m[3] for m in below)
            low = any(m[0] - 1 <= x <= m[1] + 1 and m[2] <= y <= m[3] for m in above)
            if up != low:
                owner[g] = "upper" if up else "lower"
    known = set(owner)
    # the rest: nearest first, by the white between two pieces in a column
    columns, near = [], {}
    for c in range(width):
        runs = [(m.start(), m.end(), grid[m.start()][c]) for m in INK_RUN.finditer(bits[r0 * w + c0 + c:r1 * w + c0 + c:w])]
        columns.append(runs)
        for (_, end, g1), (start, _, g2) in zip(runs, runs[1:]):
            if g1 != g2:
                pair = (g1, g2) if g1 < g2 else (g2, g1)
                if start - end < near.get(pair, 1 << 30):
                    near[pair] = start - end
    beside = {}
    for (g1, g2), gap in near.items():
        beside.setdefault(g1, []).append((gap, g2))
        beside.setdefault(g2, []).append((gap, g1))
    heap = [(gap, other, owner[g]) for g in sorted(owner) for gap, other in beside.get(g, ()) if other not in owner]
    heapq.heapify(heap)
    while heap:
        gap, g, who = heapq.heappop(heap)
        if g not in owner:
            owner[g] = who
            for gap2, other in beside.get(g, ()):
                if other not in owner:
                    heapq.heappush(heap, (gap2, other, who))
    best = None
    for c, runs in enumerate(columns):
        low = next((i for i, run in enumerate(runs) if owner.get(run[2]) == "lower"), None)
        up = None if low is None else next((i for i in range(low - 1, -1, -1) if owner.get(runs[i][2]) == "upper"), None)
        if up is not None and (best is None or runs[low][0] - runs[up][1] < best[0]):
            best = (runs[low][0] - runs[up][1], c, runs[up][1], runs[low][0])
    if best is None:
        return ((staff_b - staff_a) / k, None, None) if parts else ((staff_b - staff_a) / k, None)
    place = ((c0 + best[1]) / k, (r0 + best[2]) / k, (r0 + best[3]) / k)
    if parts:
        return best[0] / k, place, dict(grid=grid, owner=owner, known=known, first_row=r0, first_column=c0, staff_a=staff_a, staff_b=staff_b,
                                         column=best[1], rows=(best[2], best[3]), dpi=dpi)
    return best[0] / k, place


CROWDED_SP = 3.25           # a page is crowded when two of its systems come nearer than this (staff spaces) where they are closest
CROWD_PASSES = 3            # pages of one part that are planned again because they came out crowded


def crowded_pages(pdf_path, systems, per_page, sp_pt, marks=()):
    """The pages that hold the full number of systems and are crowded: two systems stand too close.
    {page: [first measure of the upper system, first measure of the lower, the room between them
    in points]} for the pair of the page that comes closest, where that is less than CROWDED_SP
    staff spaces. Measured on the printed page (room_between). marks: what
    place_text.marks_by_system says of this rendering, so that every mark is counted with its
    own system.

    The limit is the composer's. He was shown the two nearest systems of seven first pages in
    order, from 0.6 to 3.9 staff spaces apart, and drew the line between a pair 3.0 apart
    (crowded) and a pair 3.5 apart ("only from here on not too crowded"); CROWDED_SP stands in
    the middle. His own hand-made pages with seven systems keep 4 or more. MuseScore sets the
    systems of a page at equal distances, so the room is what the content leaves, and from page
    to page it takes every value: a page a hair under the limit is planned again and one a
    hair over is not (the page is read at 100 dots per inch, so a hair is 0.14 staff spaces)."""
    pages = {}
    for i, s in enumerate(systems):
        pages.setdefault(s[0]["page"], []).append(i)
    staves = max([m["of"] for m in marks] or [1])
    out = {}
    for page, group in sorted(pages.items()):
        if len(group) < per_page:
            continue
        rooms = []
        for i in group[:-1]:
            below = [(m["x0"], m["x1"], m["top"], m["bottom"]) for m in marks if m["system"] == i and m["side"] == "below" and m["staff"] == staves - 1]
            above = [(m["x0"], m["x1"], m["top"], m["bottom"]) for m in marks if m["system"] == i + 1 and m["side"] == "above" and m["staff"] == 0]
            rooms.append((room_between(pdf_path, systems[i], systems[i + 1], sp_pt, above, below)[0], systems[i][0]["first"], systems[i + 1][0]["first"]))
        lo, first, second = min(rooms)
        if lo < CROWDED_SP * sp_pt:
            out[page] = [first, second, round(lo, 1)]
    return out


def ink_below(pdf_path, system, dpi=50):
    """How far below its staff the last system of a page prints (points): the lowest ink of the
    page under that staff, within the width of the system."""
    page = system[0]["page"]
    out = subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", pdf_path], capture_output=True).stdout
    m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", out)
    w, h, data = int(m.group(1)), int(m.group(2)), out[m.end():]
    k = dpi / 72.0
    r0, c0, c1 = int(system[0]["y1"] * k) + 1, max(0, int(system[0]["x0"] * k)), min(w, int(system[-1]["x1"] * k))
    last = r0
    for r in range(r0, h):
        row = data[r * w + c0:r * w + c1]
        if row and min(row) < 160:
            last = r
    return (last + 1) / k - system[0]["y1"]


def set_spacers(text, gaps, first_measure=1, lowest=None):
    """Write a fixed distance to the next system (staff spaces, from the last staff of a system to
    the first staff of the next) for the systems that begin at the measures of `gaps`. MuseScore
    reads it from the first measure of the system, and from the multi-measure rest that stands
    for that measure. lowest: {first measure of a system: its lowest staff}, in a part made of several
    staves of a section, whose systems do not all show the last one; otherwise it is the last."""
    if lowest:
        for staff in sorted(set(lowest.values())):
            a = text.index('<Staff id="%d">' % staff, text.rindex("</Part>"))
            z = text.index('<Staff id="%d">' % (staff + 1), a) if '<Staff id="%d">' % (staff + 1) in text[a:] else len(text)
            text = text[:a] + set_spacers(text[a:z], {m: g for m, g in gaps.items() if lowest.get(m) == staff}, first_measure) + text[z:]
        return text
    head, sep, body = text.rpartition('<Staff id="')
    parts = re.split(r"(<Measure(?: [^>]*)?>)", body)
    num = first_measure - 1
    for i in range(1, len(parts), 2):
        if real_measure(parts, i):
            num += 1
        if num in gaps:
            b = re.sub(r"[ \t]*<vspacerFixed>[^<]*</vspacerFixed>\n", "", parts[i + 1])
            # (after the measure's own <eid>, which only the measures of the first staff have)
            parts[i + 1] = re.sub(r"^(\s*)(<eid>[^<]*</eid>\s*)?", lambda m: "%s%s<vspacerFixed>%.3f</vspacerFixed>%s" % (m.group(1), m.group(2) or "", gaps[num], m.group(1)), b, count=1)
    return head + sep + "".join(parts)


def set_footnote(text, measure, lines, x, y, first_measure=1):
    """A footnote as staff text of `measure` (the first measure of the last system of its page),
    taken out of MuseScore's automatic placement and moved by (x, y) staff spaces."""
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    note = ('<StaffText><placement>below</placement><autoplace>0</autoplace><offset x="%.3f" y="%.3f"/><size>%s</size>'
            '<text><font size="%s"/>%s</text></StaffText>' % (x, y, FOOTNOTE_SIZE, FOOTNOTE_SIZE, "<br/>".join(esc(t) for t in lines)))
    mark = "<!--footnote %d-->" % measure
    text = re.sub(re.escape(mark) + r"<StaffText>.*?</StaffText>", "", text, flags=re.S)
    head, sep, body = text.partition('<Staff id="')
    parts = re.split(r"(<Measure(?: [^>]*)?>)", body)
    num = first_measure - 1
    for i in range(1, len(parts), 2):
        if real_measure(parts, i):
            num += 1
        if num == measure:
            parts[i + 1] = parts[i + 1].replace("<voice>", "<voice>" + mark + note, 1)
    return head + sep + "".join(parts)


def wrap_text(text, width_pt, size=None):
    """Break a footnote into lines that fit the width of the systems (0.43 em to a character)."""
    size = size or FOOTNOTE_SIZE
    limit = max(20, int(width_pt / (0.43 * size)))
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > limit:
            lines.append(word)
        else:
            lines[-1] = (lines[-1] + " " + word).strip()
    return lines


def move_in_measure(text, measure, tag, wanted, dx, dy):
    """Move the <tag> element of `measure` whose text is `wanted` by (dx, dy) staff spaces, in the
    measure and in the multi-measure rest that stands for it. Returns (text, how many were moved)."""
    def moved(body):
        for m in re.finditer(r"<%s>.*?</%s>" % (tag, tag), body, re.S):
            t = re.search(r"<text>(.*?)</text>", m.group(0), re.S)
            plain = re.sub(r"<[^>]+>", "", t.group(1)) if t else ""
            if " ".join(plain.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").split()) != wanted:
                continue
            block = m.group(0)
            o = re.search(r'<offset x="([-\d.]+)" y="([-\d.]+)"/>', block)
            if o:
                block = block.replace(o.group(0), '<offset x="%.3f" y="%.3f"/>' % (float(o.group(1)) + dx, float(o.group(2)) + dy))
            else:
                block = block.replace("<text>", '<offset x="%.3f" y="%.3f"/><text>' % (dx, dy), 1)
            return body[:m.start()] + block + body[m.end():], 1
        return body, 0
    head, sep, body = text.partition('<Staff id="')
    parts = re.split(r"(<Measure(?: [^>]*)?>)", body)
    num = hits = 0
    for i in range(1, len(parts), 2):
        if real_measure(parts, i):
            num += 1
        if num == measure:
            parts[i + 1], k = moved(parts[i + 1])
            hits += k
    return head + sep + "".join(parts), hits


def tempo_words_with_lines(text, first_measure=1):
    """The words of the tempo that have a line behind them ("rit. - - -") in an .mscx text:
    [dict(at: where its <TextLine> stands in the text, words, measure, to: the last measure under the line)]."""
    out = []
    parts = re.split(r"(<Measure(?: [^>]*)?>)", text)
    pos, num = len(parts[0]), first_measure - 1
    for i in range(1, len(parts), 2):
        if '<Staff id="' in parts[i - 1] and i > 1:     # the next staff: counted from the beginning again
            num = first_measure - 1
        if real_measure(parts, i):
            num += 1
            for m in re.finditer(r'<Spanner type="TextLine">\s*(<TextLine>)(.*?)</Spanner>', parts[i + 1], re.S):
                words = re.search(r"<beginText>(.*?)</beginText>", m.group(2), re.S)
                words = " ".join(re.sub(r"<[^>]+>", "", words.group(1)).replace("&amp;", "&").split()) if words else ""
                over = re.search(r"<next>\s*<location>(.*?)</location>", m.group(2), re.S)
                n = re.search(r"<measures>(\d+)</measures>", over.group(1)) if over else None
                more = bool(over and re.search(r"<fractions>", over.group(1)))
                if make_part.TEMPO_CHANGE.match(words):
                    out.append(dict(at=pos + len(parts[i]) + m.start(1), words=words, measure=num,
                                    to=max(num, num + (int(n.group(1)) if n else 0) - (0 if more else 1))))
        pos += len(parts[i]) + len(parts[i + 1])
    return out


def tempo_phrases(pg, system, size, sp):
    """The words of the tempo over a system of a PDF page, read by their type: [(baseline, x0, x1, text)].
    (With the size of the rehearsal letters: the letters.)"""
    rows = {}
    for c in pg.chars:
        base = pg.height - c["matrix"][5]
        if abs(c["size"] - size) < 0.3 and "bold" in c["fontname"].lower() and system[0]["y"] - 14 * sp < base < system[0]["y"] + sp:
            rows.setdefault(round(base, 1), []).append(c)
    out = []
    for base, cs in rows.items():
        cs.sort(key=lambda c: c["x0"])
        run = [cs[0]]
        for c in cs[1:] + [None]:
            if c is None or c["x0"] - run[-1]["x1"] > 1.5 * sp:
                words = " ".join("".join(k["text"] for k in run).split())
                if words:
                    out.append((base, run[0]["x0"], run[-1]["x1"], words))
                run = []
            if c is not None:
                run.append(c)
    return out


def lines_with_the_tempo(text, render, systems, pdf, sp, first_measure, height, over_rests=(), rounds=4):
    """A word of the tempo with a line behind it ("rit. - - -") stands on the line of the tempo
    marks of its system, or, in a system that has none, as far from the staff as they do (height,
    in staff spaces). MuseScore places a text line as low as the notes allow, on a line of its own, and
    place_text.py does not know this kind of mark. The mark is raised, never lowered, and left where it
    is when a tempo mark reaches over it.
    over_rests: the texts of a multi-measure rest that belong to a later measure of it (make_part.py attaches
    them to its first). Such a "rit." stands as far into the rest as its measure is, after a tempo mark that
    stands before it over the same rest, and with its dashes where they have room before the next measure.
    Returns (text, systems, [what was done], [(first measure of a rest, points its texts lack)])."""
    look_of = open(STYLE_IN_USE["path"], encoding="utf-8").read() if STYLE_IN_USE["path"] else ""
    number_in = lambda key: float((re.search(r"<%s>([\d.]+)</%s>" % (key, key), look_of) or [0, 0])[1])
    size, staff = number_in("tempoFontSize"), number_in("Spatium")
    lines = tempo_words_with_lines(text, first_measure)
    if not lines or not size:
        return text, systems, [], []
    # The words of a line grow with the staff, whatever the style says (1.75 mm is their measure): they are
    # written smaller by as much. Only now: while place_text.py is at work, the other size is what tells
    # this "rit." from one that is a tempo mark, in the same system.
    if staff:
        for ln in reversed(lines):
            end = text.index("</TextLine>", ln["at"])
            text = text[:ln["at"]] + re.sub(r"<beginFontSize>[\d.]+</beginFontSize>", "<beginFontSize>%.3f</beginFontSize>" % (size * 1.75 / staff), text[ln["at"]:end]) + text[end:]
        lines = tempo_words_with_lines(text, first_measure)
        pdf, systems = render(text)
    before, done = text, {}
    starts = [s[0]["first"] for s in systems]
    letter_size = number_in("rehearsalMarkFontSize")
    late, left_over = {}, list(over_rests)          # {n: the text over a rest that this line is}
    for n, ln in enumerate(lines):
        o = next((o for o in left_over if o["rest_start"] == ln["measure"] < o["measure"] and " ".join(o["text"].split()) == ln["words"]), None)
        if o is not None:
            late[n] = o
            left_over.remove(o)
    across, pressed = {}, {}                        # {n: (staff spaces to the right, whether the dashes have room)}

    def look(pdf, systems):
        """{n: (own baseline, target baseline)} for the lines that can be found; the target is None where a tempo
        mark is in the way. The first time also: how far to the right a line over a rest has to go."""
        out = {}
        with pdf_pages.open(pdf) as doc:
            for n, ln in enumerate(lines):
                system = next((s for s in systems if s[0]["first"] <= ln["measure"] <= s[-1]["last"]), None)
                box = next((b for b in system or [] if b["first"] <= ln["measure"] <= b["last"]), None)
                if box is None:
                    continue
                pg = doc.pages[system[0]["page"] - 1]
                found = tempo_phrases(pg, system, size, sp)
                own = [f for f in found if f[3] == ln["words"] and box["x0"] - 4 * sp <= f[1] <= box["x1"]]
                if len(own) != 1:
                    continue
                own = own[0]
                others = [f for f in found if f is not own and not any(f[3] == q["words"] for q in lines)]
                target = min([f[0] for f in others] or [system[0]["y"] - height * sp])
                end = next((b["x1"] for b in reversed(system) if b["first"] <= ln["to"]), box["x1"])
                start, wide = own[1], own[2] - own[1]
                if n in late and n not in across:
                    o = late[n]
                    last = box["x1"] - 0.5 * sp - wide              # the farthest it can begin: before the barline, and clear of a letter there
                    for _, x0, _, _ in tempo_phrases(pg, system, letter_size, sp) if letter_size else []:
                        if box["x1"] - 5 * sp < x0 < box["x1"] + 3 * sp:
                            last = min(last, x0 - 1.45 * sp - wide)
                    want = own[1] + (o["measure"] - o["rest_start"]) / o["rest_length"] * (box["x1"] - own[1])
                    ahead = [f[2] + 2.0 * sp for f in others if box["x0"] - 4 * sp <= f[1] <= own[1] + sp]
                    if ahead and max(ahead) > last + 0.1 * sp:      # the tempo mark before it leaves no room: the rest has to be longer
                        pressed[o["rest_start"]] = max(pressed.get(o["rest_start"], 0.0), max(ahead) - last)
                    elif ahead:
                        want = max(want, max(ahead))
                    start = max(own[1], min(want, last))
                    across[n] = ((start - own[1]) / sp, last - start > 2.0 * sp or ln["to"] > box["last"])     # (a line that goes on after the rest keeps its dashes)
                out[n] = (own[0], None if any(f[1] < end and f[2] + 1.0 * sp > start for f in others) else target)
        return out
    letter_y = float((re.search(r'<rehearsalMarkPosAbove[^>]*y="(-?[\d.]+)"', look_of) or [0, -3.8])[1])     # where a letter with no offset of its own stands

    def letters_over_tempo(pdf, systems):
        """{measure: how far the baseline of its letter stands under that of its tempo mark, in points}"""
        out = {}
        with pdf_pages.open(pdf) as doc:
            for system in systems:
                pg = doc.pages[system[0]["page"] - 1]
                tempi = tempo_phrases(pg, system, size, sp)
                for base, x0, x1, words in tempo_phrases(pg, system, letter_size, sp) if letter_size else []:
                    own = [t for t in tempi if x1 - sp < t[1] < x1 + 5 * sp]
                    box = min(system, key=lambda b: abs(b["x0"] - x0))
                    if own:
                        out[box["first"]] = base - own[0][0]
        return out

    def tempo_heights(pdf, systems):
        """{(first measure of the system, the words, which of them): how far a tempo mark that is no line stands over its staff, in points}"""
        out = {}
        with pdf_pages.open(pdf) as doc:
            for system in systems:
                for base, x0, x1, words in sorted(tempo_phrases(doc.pages[system[0]["page"] - 1], system, size, sp), key=lambda t: t[1]):
                    if not any(words == q["words"] for q in lines):
                        k = (system[0]["first"], words)
                        out[k + (sum(1 for q in out if q[:2] == k),)] = system[0]["y"] - base
        return out
    held = tempo_heights(pdf, systems)
    beside = letters_over_tempo(pdf, systems)
    seen = look(pdf, systems)
    offset = {n: -((own - target) / sp + 2.0) if target is not None else -2.0 for n, (own, target) in seen.items()
              if n in across or target is not None and own - target > 0.5}
    lacking = sorted(pressed.items())
    if not offset:
        return text, systems, [], lacking
    first = dict(seen)

    def written():
        """The part with the offsets, the dashes ending a little before the next measure: its letter stands there."""
        t = before
        for n in sorted(offset, key=lambda n: -lines[n]["at"]):
            at = lines[n]["at"] + len("<TextLine>")
            still = "\n<autoplace>0</autoplace>" if n in fixed else ""     # (the line and its segment are asked separately)
            right, dashes = across.get(n, (0, True))
            t = t[:at] + '%s%s\n<Segment>\n<subtype>0</subtype>\n<offset x="%s" y="%.3f"/>\n<off2 x="%s" y="0"/>%s\n</Segment>' % (
                still, "" if dashes else "\n<lineVisible>0</lineVisible>", place_text.number(right), offset[n], place_text.number(-1.2 - right), still) + t[at:]
        for m, dy in moved.items():             # a letter that no longer stands beside its tempo mark as place_text.py had put it
            parts = re.split(r"(<Measure(?: [^>]*)?>)", t)
            num = first_measure - 1
            for i in range(1, len(parts), 2):
                if i > 1 and '<Staff id="' in parts[i - 1]:
                    break
                num += real_measure(parts, i)
                if num == m:                    # (its own element, and that of the multi-measure rest that begins there)
                    mark = re.search(r"<RehearsalMark>.*?</RehearsalMark>", parts[i + 1], re.S)
                    if mark:
                        own = re.search(r'<offset x="([^"]*)" y="(-?[\d.]+)"/>', mark.group(0))
                        new = '<offset x="%s" y="%.3f"/>' % (own.group(1) if own else "0", (float(own.group(2)) if own else letter_y) + dy)
                        inner = mark.group(0).replace(own.group(0), new, 1) if own else mark.group(0).replace("<text>", new + "\n<text>", 1)
                        parts[i + 1] = parts[i + 1][:mark.start()] + inner + parts[i + 1][mark.end():]
            t = "".join(parts)
        for (start, words, which), dy in lifted.items():        # a tempo mark that a line under it had held up
            parts = re.split(r"(<Measure(?: [^>]*)?>)", t)
            num, stop = first_measure - 1, next((x for x in starts if x > start), 10 ** 9)
            for i in range(1, len(parts), 2):
                if i > 1 and '<Staff id="' in parts[i - 1]:
                    break
                num += real_measure(parts, i)
                if not start <= num < stop:
                    continue

                def higher(m):
                    if " ".join(html.unescape(re.sub(r"<sym>.*?</sym>|<[^>]+>", "", re.search(r"<text>(.*?)</text>", m.group(0), re.S).group(1))).split())[:12] != words[:12]:
                        return m.group(0)
                    own = re.search(r'<offset x="([^"]*)" y="(-?[\d.]+)"/>', m.group(0))
                    new = '<offset x="%s" y="%.3f"/>' % (own.group(1) if own else "0", (float(own.group(2)) if own else -height) - dy)
                    return m.group(0).replace(own.group(0), new, 1) if own else m.group(0).replace("<text>", new + "\n<text>", 1)
                parts[i + 1] = re.sub(r"<Tempo>(?:(?!</Tempo>).)*?<text>(?:(?!</Tempo>).)*?</Tempo>", higher, parts[i + 1], flags=re.S)
            t = "".join(parts)
        return t
    moved, lifted = {}, {}
    fixed = set()                               # where MuseScore gives the place to another line (8va), this one is told to stay put
    for turn in range(2 * rounds + 1):
        text = written()
        pdf, systems = render(text)
        if [s[0]["first"] for s in systems] != starts:
            _, systems = render(before)
            return before, systems, [], lacking
        seen = look(pdf, systems)
        off = {n: (seen[n][0] - seen[n][1] if seen[n][1] is not None else 0.0) if n in seen else 99.0 for n in offset}
        if all(abs(x) < 0.3 for x in off.values()):
            now = letters_over_tempo(pdf, systems)
            away = {m: (beside[m] - now[m]) / sp for m in beside if m in now and abs(beside[m] - now[m]) > 0.3}
            high = tempo_heights(pdf, systems)
            fell = {k: (held[k] - high[k]) / sp for k in held if k in high and held[k] - high[k] > 0.3}
            if fell and turn < 2 * rounds - 2 and len(lifted) <= 8:
                for k, dy in fell.items():
                    lifted[k] = lifted.get(k, 0.0) + dy
                continue
            if not away or turn >= 2 * rounds - 1 or len(moved) > 8:
                break
            for m, dy in away.items():
                moved[m] = moved.get(m, 0.0) + dy
            continue
        if turn == rounds - 1:
            for n in [n for n, x in off.items() if abs(x) >= 0.3]:
                fixed.add(n)
                offset[n] = -height
        elif turn >= 2 * rounds - 1:            # left where it was
            for n in [n for n, x in off.items() if abs(x) >= 0.3]:
                del offset[n]
            if not offset:
                _, systems = render(before)
                return before, systems, [], lacking
        else:
            for n, x in off.items():
                if n in seen:
                    offset[n] -= x / sp
    for n in offset:
        if n in seen:
            done[n] = dict(measure=late[n]["measure"] if n in late else lines[n]["measure"], text=lines[n]["words"], raised=round((first[n][0] - seen[n][0]) / sp, 1),
                           off_by_pt=round(seen[n][0] - seen[n][1], 1) if seen[n][1] is not None else 0.0)
            if n in across:
                done[n].update(into_the_rest=round(across[n][0], 1), dashes=across[n][1])
    return text, systems, [done[n] for n in sorted(done)], lacking


NAME_GAP_PT = 18.0           # between the part name and the title on the first page; a longer name moves up and to the left
NAME_TOUCH_PT = 6.0          # still nearer than this after that: the title goes down, under the name
NAME_ABOVE_PT = 5.0          # and then stands so far under it
NAME_LEFT_PT, NAME_UP_PT = 14.0, 8.0        # as far as this: 0.3 in from the left edge of the paper and 0.2 in from the top stay free


def name_clear_of_the_title(text, render, systems, pdf, sp):
    """A long part name ends close to the title, which stands in the middle of the page. It moves
    towards the upper left corner until the two are NAME_GAP_PT apart. The frame of the title has a
    height of its own, so nothing under it moves. Where the title is so long that the two would still
    touch (less than NAME_TOUCH_PT apart), the name goes into the corner and the title, with all that
    stands under it, moves down until it is clear of the name; not where page 1 would hold fewer systems
    for it. Returns (text, systems, what was done or None)."""
    poet = re.search(r"<Text>(?:(?!</Text>).)*?<style>poet</style>.*?</Text>", text, re.S)
    if not poet or not systems:
        return text, systems, None
    name_size = max([float(x) for x in re.findall(r'<font size="([\d.]+)"|<size>([\d.]+)', poet.group(0)) for x in x if x] or [18.0])

    def look(pdf):
        """(points between the name and the title, where the name begins, its foot, how far the title stands under what is beside it)"""
        with pdf_pages.open(pdf) as doc:
            top = [c for c in doc.pages[0].chars if c["bottom"] < systems[0][0]["y"] - 2 * sp and c["text"].strip()]
            if not top:
                return None
            size = max(c["size"] for c in top)
            title = [c for c in top if abs(c["size"] - size) < 0.1]
            left, foot = min(c["x0"] for c in title), max(c["bottom"] for c in title)
            beside = [c for c in top if c["size"] < name_size + 0.3 and c["x0"] < left + 2 * size and c["top"] < foot]
            # the name itself: the list of a percussionist's instruments under it stands lower than the
            # title, and in the composer's own part its longest line ends as close to it as it likes
            name = [c for c in beside if c["size"] > name_size - 0.3]
            if not name or min(c["x0"] for c in name) >= left:
                return None
            first = min(name, key=lambda c: c["x0"])
            name = [c for c in name if abs(c["bottom"] - first["bottom"]) < 2]
            return (left - max(c["x1"] for c in name), min(c["x0"] for c in name), min(c["bottom"] for c in name),
                    min(c["top"] for c in title) - max(c["bottom"] for c in beside))

    def set_at(plain, left, up, lower=0.0):
        """(text, systems, what look() finds) with the name so far to the left and up, and the title so much lower."""
        if lower:                               # (an inner margin of the frame: every text in it goes down, the name too)
            plain = re.sub(r"(<VBox>\s*<height>)([\d.]+)(</height>)", lambda m: "%s%.4f%s\n<topMargin>%.3f</topMargin>" % (
                m.group(1), float(m.group(2)) + lower / sp, m.group(3), lower * 25.4 / 72), plain, count=1)
        x, y = -left / sp, -(up + lower) / sp
        for _ in range(3):                      # (an offset replaces one the style gives this text, so it is measured and corrected)
            new = plain.replace(poet.group(0), re.sub(r"(<style>poet</style>)", lambda m: '%s\n<offset x="%.3f" y="%.3f"/>' % (m.group(1), x, y), poet.group(0), count=1), 1)
            pdf, now_systems = render(new)
            now = look(pdf)
            if now is None:
                return plain, systems, None
            off = (before[1] - left - now[1], before[2] - up - now[2])
            if max(abs(off[0]), abs(off[1])) < 0.3:
                break
            x, y = x + off[0] / sp, y + off[1] / sp
        return new, now_systems, now
    before = look(pdf)
    if before is None or before[0] >= NAME_GAP_PT:
        return text, systems, None
    left = min(NAME_GAP_PT - before[0], NAME_LEFT_PT)
    new, now_systems, now = set_at(text, left, min(left, NAME_UP_PT))
    lower = 0.0
    if now is not None and now[0] < NAME_TOUCH_PT:
        corner = set_at(text, NAME_LEFT_PT, NAME_LEFT_PT)
        if corner[2] is not None:
            lower = max(0.0, NAME_ABOVE_PT - corner[2][3])
            under = set_at(text, NAME_LEFT_PT, NAME_LEFT_PT, lower)
            if under[2] is not None and [[b["first"] for b in s] + [s[0]["page"]] for s in under[1]] == [[b["first"] for b in s] + [s[0]["page"]] for s in systems]:
                new, now_systems, now = under
            else:
                lower = 0.0
    if now is None:
        return text, render(text)[1], None
    if not lower and now[0] < NAME_TOUCH_PT:
        render(new)                             # (the files are those of the last rendering)
    return new, now_systems, dict(gap_before=round(before[0], 1), gap=round(now[0], 1), left=round(before[1] - now[1], 1), up=round(before[2] - now[2], 1),
                                  **({"title_lower": round(lower, 1)} if lower else {}))


CLEF_LINES = {0xE050: 3, 0xE07A: 3, 0xE062: 1, 0xE07C: 1}      # a clef and the staff line it stands on, counted from the top line


def clefs_beside_their_staff(text, render, systems, pdf, sp, sections, first_measure=1):
    """A percussion staff that goes from one line to five for a pitched passage: the clef of the passage stands before
    the barline, still on the one line, and MuseScore 4.7 sets it two staff spaces lower than the five lines it is for
    (not where the key changes with it). It is measured on the page and moved. Returns (text, systems, measures)."""
    before = {k["measure"]: s["lines"] for s, k in zip(sections, sections[1:])}
    starts = [k["measure"] for k in sections[1:] if k["lines"] == 5 and before[k["measure"]] == 1]
    off = {}
    with pdf_pages.open(pdf) as doc:
        for m in starts:
            system = next((s for s in systems if any(b["first"] == m for b in s[1:])), None)
            if system is None:                      # (at the start of a system the clef stands on its own staff)
                continue
            box, pg = next(b for b in system if b["first"] == m), doc.pages[system[0]["page"] - 1]
            clefs = [(pg.height - c["matrix"][5], CLEF_LINES[ord(c["text"][0])]) for c in pg.chars
                     if c["text"] and ord(c["text"][0]) in CLEF_LINES and box["x0"] - 6 * sp < c["x0"] < box["x0"] + sp and abs(c["top"] + c["bottom"] - 2 * box["y"]) / 2 < 12 * sp]
            for y, line in clefs[:1]:
                tops = [t for t in staff_tops_on_page(pg, sp) if abs(t + line * sp - y) < 5 * sp]
                lower = (y - (min(tops, key=lambda t: abs(t + line * sp - y)) + line * sp)) / sp if tops else 0.0
                if abs(lower) > 0.3:
                    off[m] = round(lower, 2)
    if not off:
        return text, systems, []
    parts = re.split(r"(<Measure(?: [^>]*)?>)", text)
    num, last = first_measure - 1, {}
    for i in range(1, len(parts), 2):
        num += real_measure(parts, i)           # (the element of a multi-measure rest follows the first measure it covers)
        rest = re.search(r"<multiMeasureRest>(\d+)", parts[i + 1].partition("<voice>")[0])
        last.setdefault(num + (int(rest.group(1)) - 1 if rest else 0), []).append(i)
    for m, lower in off.items():
        for i in last.get(m - 1, []):               # (the measure before, and the element of the multi-measure rest that ends there)
            at = parts[i + 1].rfind("<Clef>")
            if at >= 0:
                parts[i + 1] = parts[i + 1][:at] + '<Clef>\n<offset x="0" y="%g"/>' % -lower + parts[i + 1][at + len("<Clef>"):]
    new = "".join(parts)
    _, now = render(new)
    if [s[0]["first"] for s in now] != [s[0]["first"] for s in systems]:
        return text, render(text)[1], []
    return new, now, sorted(off)


def names_after_letters(text, render, systems, pdf, sp, names, letters, frame=0.45, gap=1.0):
    """An instrument name (or "to ...") of a percussion part in a measure that begins with a
    rehearsal letter stands right after the letter, on its line: "[J] * Snare Drum with Brushes",
    "[B] Slapstick". (MuseScore sets the two one over the other, the name over the first note.)
    The two hand-made percussion parts have it so at 9 of 9 such letters (the tops of letter and
    name within 4 pt; the name begins up to 23 pt after the letter). At letter J the asterisk of
    "* Snare Drum with Brushes" touches the frame of the letter, which reads as "J*".

    names: [(measure, text)], only measures that have a letter and no tempo mark; letters:
    {measure: letter}. The name is moved to `gap` staff spaces after the frame of the letter, and
    whichever of the two stands lower is raised to the other. Measured on the page and corrected,
    a few rounds."""
    todo = [(m, t) for m, t in names if m in letters]
    if not todo:
        return text, systems, None
    off, worst = {}, 0.0
    for rnd in range(8):
        worst, moves = 0.0, []
        with pdf_pages.open(pdf) as doc:
            for m, t in todo:
                home = next((s for s in systems if s[0]["first"] <= m <= s[-1]["last"]), None)
                if home is None:
                    continue
                chars = [c for c in doc.pages[home[0]["page"] - 1].chars if c["text"].strip() and abs(c["size"] - FOOTNOTE_SIZE) < 0.6]
                def runs(key, bold):
                    out = []
                    for i in range(len(chars) - len(key) + 1):
                        seq = chars[i:i + len(key)]
                        if "".join(c["text"] for c in seq) == key and all(("Bold" in c["fontname"]) == bold for c in seq):
                            out.append(seq)
                    return out
                near = lambda seq: abs(seq[0]["bottom"] - home[0]["y"])
                marks = sorted(runs(letters[m], True), key=near)
                if not marks:
                    continue
                mark = marks[0]
                found = sorted(runs("".join(t.split()), False), key=lambda seq: abs(seq[0]["x0"] - mark[-1]["x1"]) + abs(seq[0]["bottom"] - mark[0]["bottom"]))
                if not found:
                    continue
                name = found[0]
                ex = mark[-1]["x1"] + (frame + gap) * sp - name[0]["x0"]
                ey = mark[0]["bottom"] - name[0]["bottom"]          # more than 0: the letter stands lower on the page
                # A letter that stands above its name has been lifted over it by MuseScore, and it comes
                # down again once the name stands beside it. Its height on this page says nothing: the
                # name goes sideways first, and the two heights are compared on the next page. (A name
                # that was raised to such a letter stayed up there after the letter had come down, and
                # the letter was then raised to the name: both stood a line too high.)
                if abs(ex) > 0.7:
                    moves.append((m, "StaffText", t, ex / sp, 0.0))
                if ey > 0.7:
                    moves.append((m, "RehearsalMark", letters[m], 0.0, -ey / sp))
                elif ey < -0.7 and abs(ex) <= 0.7:
                    moves.append((m, "StaffText", t, 0.0, ey / sp))
                off[m] = (round(ex, 1), round(ey, 1))
                worst = max(worst, abs(ex), abs(ey))
        if worst <= 0.7 or rnd == 7:        # in place, or measured one last time
            break
        for m, tag, wanted, dx, dy in moves:
            text, _ = move_in_measure(text, m, tag, wanted, dx, dy)
        pdf, systems = render(text)
    return text, systems, dict(names=["m. %d: %s %s" % (m, letters[m], t) for m, t in todo], rounds=rnd + 1, settled=worst <= 0.7,
                               not_in_place={str(m): v for m, v in off.items() if max(abs(v[0]), abs(v[1])) > 0.7})


def pedals_with_their_dashes(s):
    """"Ped. - - - *" that the score draws as a pedal mark without a line and a line of dashes over the same notes: MuseScore
    sets the two at heights of their own, the dashes above the mark. One pedal mark with a dashed line has them in one row.
    Done only where every such line has its pedal mark at both ends. Returns (the text, how many)."""
    flat = lambda x: re.sub(r"\s+", "", x)
    line = r"\s*<Spanner type=\"TextLine\">\s*<TextLine>(?:(?!</TextLine>).)*</TextLine>\s*<next>(?P<a>(?:(?!</next>).)*)</next>\s*</Spanner>"
    mark = r"(?P<mark>\s*<Spanner type=\"Pedal\">\s*<Pedal>(?:(?!</Pedal>).)*<lineVisible>0</lineVisible>(?:(?!</Pedal>).)*</Pedal>\s*<next>(?P<b>(?:(?!</next>).)*)</next>\s*</Spanner>)"
    ends = [r"\s*<Spanner type=\"TextLine\">\s*<prev>(?P<a>(?:(?!</prev>).)*)</prev>\s*</Spanner>",
            r"(?P<mark>\s*<Spanner type=\"Pedal\">\s*<prev>(?P<b>(?:(?!</prev>).)*)</prev>\s*</Spanner>)"]
    count = [0, 0]

    def one(k):
        def put(m):
            if flat(m.group("a")) != flat(m.group("b")):
                return m.group(0)
            count[k] += 1
            return m.group("mark").replace("<lineVisible>0</lineVisible>", "<lineVisible>1</lineVisible><lineStyle>dashed</lineStyle>"
                                           "<endText>&lt;sym&gt;keyboardPedalUp&lt;/sym&gt;</endText>")       # (with a line, MuseScore leaves the sign at the end out)
        return put
    out = s
    for k, (x, y) in enumerate(((line, mark), ends)):
        out = re.sub(x + y, one(k), out, flags=re.S)
        out = re.sub(y + x, one(k), out, flags=re.S)
    return (out, count[0]) if count[0] and count[0] == count[1] else (s, 0)


def finish_pages(text, render, systems, pdf, sp, lower_border, footnotes=(), balance=False, first_measure=1, foot=0.0):
    """The last step: the room between the systems of each page, and footnotes.

    balance: the distances between systems are changed so that the clear height between them is
    more even: more room where much is printed between two staves, less where there is little
    (a composer spaces a page by hand in this way; MuseScore makes the distances between the
    staves equal). The first and the last system of a page stay where they are.
    footnotes: [[measure, text]]: the text goes to the foot of the page that holds the measure;
    the systems of that page move together to make room for it. foot: where the staves of a full
    page end (stand.foot_of); on a last page with room left, a footnote goes down to it.

    Both are done with fixed distances between systems (MuseScore's fixed spacers), set from a
    measurement of the printed page and corrected once after the page is printed again."""
    pages = {}
    for s in systems:
        pages.setdefault(s[0]["page"], []).append(s)
    width = max(s[-1]["x1"] for s in systems) - min(s[0]["x0"] for s in systems)
    notes = {}                                              # page -> [(measure, lines)]
    for measure, words in footnotes:
        page = next((s[0]["page"] for s in systems if s[0]["first"] <= measure <= s[-1]["last"]), None)
        if page is not None:
            notes.setdefault(page, []).append((measure, wrap_text(words, width)))
    report = dict(pages=[], footnotes=[])
    target, home = {}, {}                                   # first measure of a system -> distance to the next system (pt); page -> its last system
    for page, group in sorted(pages.items()):
        reserve = sum(len(lines) for _, lines in notes.get(page, [])) * FOOTNOTE_LINE_PT
        room = max(0.0, foot - group[-1][0]["y1"]) if page == max(pages) else 0.0       # (the other pages are spread to the foot afterwards)
        if reserve:
            # the last system moves up until what it prints under its staff stands 1.5 staff
            # spaces clear of the note, which ends where the page ends
            reserve = max(0.0, reserve + 1.5 * sp + ink_below(pdf, group[-1]) - lower_border * sp - room)
        home[page] = group[-1]
        if len(group) < 2 or not (balance or reserve):
            continue
        dist = [b[0]["y"] - a[0]["y"] for a, b in zip(group, group[1:])]
        clear = [clear_height(pdf, a, b) for a, b in zip(group, group[1:])]
        seen = [(lo + mean) / 2 for lo, mean in clear]
        avg = sum(seen) / len(seen)
        delta = [(BALANCE * (avg - c) if balance else 0.0) - reserve / len(dist) for c in seen]
        delta = [max(d, min(0.0, MIN_CLEAR_PT - lo)) for d, (lo, _) in zip(delta, clear)]
        over = sum(delta) + reserve                         # what the limits gave back: taken from the systems that gained
        gain = sum(d for d in delta if d > 0)
        if over > 0 and gain > 0:
            delta = [d - min(over, gain) * d / gain if d > 0 else d for d in delta]
        for a, d, x in zip(group, dist, delta):
            target[a[0]["first"]] = d + x
        report["pages"].append(dict(page=page, clear_before=[round(lo, 1) for lo, _ in clear], moved=[round(x, 1) for x in delta]))
    if not target and not notes:
        return text, systems, None
    # distances as MuseScore counts them: from the bottom of one staff to the top of the next. The
    # box of a one-line staff is four staff spaces high though MuseScore gives the staff no
    # height, so the first values can be too small; the next rounds correct them.
    box = {s[0]["first"]: s[0]["y1"] - s[0]["y"] for s in systems}
    gaps = {first: (d - box[first]) / sp for first, d in target.items()}
    placed = {}                                             # measure of a footnote -> [x, y] in staff spaces
    limit = {page: max(home[page][0]["y1"], foot if page == max(pages) else 0.0) + lower_border * sp for page in notes}     # the foot of the page
    for page, items in notes.items():
        for measure, lines in items:
            placed[measure] = [0.0, 3.0]
    for rnd in range(4):
        out = set_spacers(text, gaps, first_measure) if gaps else text
        for page, items in notes.items():
            for measure, lines in items:
                out = set_footnote(out, home[page][0]["first"], lines, *placed[measure], first_measure=first_measure)
        pdf, now = render(out)
        by_first = {s[0]["first"]: s for s in now}
        if [s[0]["first"] for s in now] != [s[0]["first"] for s in systems] or [s[0]["page"] for s in now] != [s[0]["page"] for s in systems]:
            render(text)                                    # the systems or pages changed: leave the page as MuseScore made it
            return text, systems, dict(given_up="the systems or pages changed when the distances were set")
        worst = 0.0
        order = [s[0]["first"] for s in now]
        for first, want in target.items():
            nxt = by_first[order[order.index(first) + 1]]
            err = want - (nxt[0]["y"] - by_first[first][0]["y"])
            gaps[first] += err / sp
            worst = max(worst, abs(err))
        with pdf_pages.open(pdf) as doc:
            for page, items in notes.items():
                below = 0.0
                for measure, lines in reversed(items):      # the last note stands lowest
                    chars = [c for c in doc.pages[page - 1].chars if c["text"].strip()]
                    key = "".join(lines[0].split())[:10]
                    hit = None
                    for i in range(len(chars) - len(key) + 1):
                        if "".join(c["text"] for c in chars[i:i + len(key)]) == key and abs(chars[i]["size"] - FOOTNOTE_SIZE) < 0.6:
                            hit = chars[i]
                    if hit is None:
                        report["footnotes"].append(dict(measure=measure, problem="not found on the page"))
                        continue
                    height = len(lines) * FOOTNOTE_LINE_PT
                    want_top = limit[page] - below - height
                    want_x = min(s[0]["x0"] for s in pages[page])
                    ex, ey = want_x - hit["x0"], want_top - hit["top"]
                    placed[measure][0] += ex / sp
                    placed[measure][1] += ey / sp
                    worst = max(worst, abs(ex), abs(ey))
                    below += height
        if worst < 0.8:
            break
    systems = now
    for page, items in notes.items():
        for measure, lines in items:
            report["footnotes"].append(dict(measure=measure, page=page, lines=lines))
        # (how far the last system of the page stays above the foot, so that the note has its place: stand.spread)
        last = max((s for s in systems if s[0]["page"] == page), key=lambda s: s[0]["y1"])
        report.setdefault("held", {})[page] = round(max(0.0, limit[page] - lower_border * sp - last[0]["y1"]), 2)
    for p in report["pages"]:
        group = [s for s in systems if s[0]["page"] == p["page"]]
        p["clear_after"] = [round(clear_height(pdf, a, b)[0], 1) for a, b in zip(group, group[1:])]
    report["rounds"] = rnd + 1
    report["settled"] = worst < 0.8
    return out, systems, report


def style_for(style, staves, work_dir, one_line=False, section=False):
    """The style file MuseScore is given. A part on two staves gets the house style with the few
    values changed that the placement file lists under "two_staves" (distance between the staves,
    between systems, a number over each staff of a multi-measure rest); a percussion part on one
    line those under "one_line" (more room between systems: to MuseScore a staff of one line has
    no height); a part made of several staves of a section those under "section" (the distance
    between its staves; its systems stand as those of a part on one staff). Written into work_dir."""
    if staves < 2 and not one_line:
        return style
    changes = place_text.load_placement(style).get("section" if section else "two_staves" if staves > 1 else "one_line", {}).get("style", {})
    if not changes:
        return style
    mss = open(style, encoding="utf-8").read()
    for tag, value in changes.items():
        if "<%s>" % tag in mss:
            mss = re.sub(r"<%s>[^<]*</%s>" % (tag, tag), "<%s>%s</%s>" % (tag, value, tag), mss)
        else:
            mss = mss.replace("<Style>", "<Style>\n    <%s>%s</%s>" % (tag, value, tag), 1)
    os.makedirs(work_dir, exist_ok=True)
    path = os.path.join(work_dir, os.path.splitext(os.path.basename(style))[0] + (".section.mss" if section else ".two-staves.mss" if staves > 1 else ".one-line.mss"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(mss)
    return path


READ_BACK_TIME = 0.125        # quarter notes: a hairpin begins or ends "at the same moment" within this


def same_numbers(part_xml, back_xml):
    """MuseScore writes the numbers it prints into its export; the part is counted 1, 2, 3 ... Where the two differ
    (score_shape.count_measures) the export gets the part's numbers, measure by measure."""
    mine = [m.get("number") for m in ET.parse(part_xml).getroot().find("part").findall("measure")]
    tree = ET.parse(back_xml)
    parts, changed = tree.getroot().findall("part"), False
    for p in parts:
        measures = p.findall("measure")
        if len(measures) == len(mine) and [m.get("number") for m in measures] != mine:
            changed = True
            for m, x in zip(measures, mine):
                m.set("number", x)
    if changed:
        tree.write(back_xml, encoding="UTF-8", xml_declaration=True)


def read_back(part_xml, back_xml):
    """What the page lost: the part's MusicXML against the MusicXML MuseScore writes of the finished
    part (an export of the .mscz, which writes what it shows). {what: [measure, ...]}, empty when
    nothing is lost. check_part.py reads the MusicXML only: this is how the page itself is checked.

    Every played note found in both, by measure, moment, pitch and staff: a printed accidental of
    the file that is not shown (the import drops a courtesy accidental now and then), an
    accidental over a trill that is not shown. The glissando lines, wavy or straight.

    The hairpins: each one of the part is on the page, of its kind, beginning and ending at its
    moment (a hairpin the import does not take, or one it ends elsewhere, is a dynamic the
    player does not read).

    The grace notes, cue notes too: each stands on its side of its note, before it or after it,
    in its order (the import draws a slashed grace note that ends its voice in a measure before
    the note it follows, and one that is followed by the notes of another voice before those).

    The beams, cue notes too: a note or chord that the part beams is under a beam on the page.

    The trills, counted by the measure: the page has as many "tr" as the part; and the wavy
    lines of trills, counted by the measure they begin in, both ways (a line the part does not have is a fault as well:
    MuseScore draws a line that has no end from the beginning of the part).

    The slurs and the ties, counted by the measure they begin in: the page has as many as the
    part, less the slurs over grace notes alone that stand under a longer slur and are not
    printed (the import drops a slur whose two ends carry different numbers, as one program writes
    a slur that crosses staves, and it draws a tie between two notes of different pitch, or of
    different voices, as a tie that ends in the air)."""
    step = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)

    def read(path):
        part = ET.parse(path).getroot().find("part")
        out, div, gliss = {}, 1, []
        wedges, lengths, numbers, beams, graces = [], [], [], {}, {}
        lines, slurs, ties, trills = Counter(), Counter(), Counter(), Counter()
        for i, m in enumerate(part.findall("measure")):
            d = m.find("attributes/divisions")
            div = int(d.text) if d is not None else div
            num = m.get("number")
            t = last = reach = 0.0
            voices = {}                         # voice: its notes and chords as written, [grace?, moment, [pitch, ...], beam?, staff]
            for el in m:
                if el.tag == "note":
                    dur = int(el.findtext("duration") or 0) / div
                    grace = el.find("grace") is not None
                    in_chord = el.find("chord") is not None
                    on = t if grace else last if in_chord else t
                    if not grace and not in_chord:
                        last, t = t, t + dur
                        reach = max(reach, t)
                    if el.get("print-object") != "no":          # (a percussion part's notes are unpitched in MuseScore's file)
                        lines[num] += sum(1 for w in el.iter("wavy-line") if w.get("type") == "start")
                        marks = [(x.get("type"), x.get("number") or "1") for x in el.findall("notations/slur")]
                        # (a slur that begins and ends on one note is how one program writes a tie that
                        # rings on, and MuseScore draws that: not a slur)
                        slurs[num] += sum(1 for k, (kind, n) in enumerate(marks) if kind == "start" and ("stop", n) not in marks[k + 1:])
                        ties[num] += sum(1 for x in el.findall("notations/tied") if x.get("type") == "start")
                        trills[num] += len(el.findall("notations/ornaments/trill-mark"))
                    p = el.find("pitch")
                    if p is None:
                        continue
                    midi = 12 * (int(p.findtext("octave")) + 1) + step[p.findtext("step")] + int(float(p.findtext("alter") or 0))
                    if el.get("print-object") != "no":
                        seq = voices.setdefault(el.findtext("voice") or "1", [])
                        if in_chord and seq:
                            seq[-1][2].append(midi)
                            seq[-1][3] = seq[-1][3] or el.find("beam") is not None
                        else:
                            seq.append([grace, on, [midi], el.find("beam") is not None, el.findtext("staff") or "1"])
                    if el.find("cue") is not None:
                        continue
                    mark = el.find("notations/ornaments/accidental-mark")
                    if mark is None:
                        mark = el.find("notations/accidental-mark")
                    out.setdefault((num, round(on, 4), midi, el.findtext("staff") or "1", grace), []).append(
                        (el.find("accidental") is not None, mark is not None and el.find("notations/ornaments/trill-mark") is not None))
                    gliss += [(num, g.get("line-type") or "solid") for g in el.findall("notations/glissando") if g.get("type") == "start"]
                elif el.tag == "backup":
                    t -= int(el.findtext("duration")) / div
                elif el.tag == "forward":
                    t += int(el.findtext("duration")) / div
                    reach = max(reach, t)
                elif el.tag == "direction":
                    at = t + int(el.findtext("offset") or 0) / div
                    # ("continue" is the same hairpin said again where a system of the source began)
                    wedges += [(i, at, w.get("type") != "stop", w.get("type"), w.get("number", "1"), el.findtext("staff") or "1")
                               for w in el.iter("wedge") if w.get("type") != "continue"]
            lengths.append(reach)
            numbers.append(num)
            for seq in voices.values():
                side = tuple((tuple(sorted(c[2])), "before" if any(not x[0] for x in seq[k + 1:]) else "after")
                             for k, c in enumerate(seq) if c[0])
                if side:
                    graces.setdefault(num, []).append(side)
                for grace, on, midis, beam, staff in seq:
                    beams.setdefault((num, staff, grace, tuple(sorted(midis))), []).append((on, beam))
        for num, _, _, _, _, under, _ in grace_slurs(part):
            if under:                           # not printed on purpose (for_import): under a longer slur
                slurs[num] -= 1
        return dict(notes=out, gliss=gliss, wedges=wedges, lengths=lengths, numbers=numbers, beams=beams, graces=graces,
                    lines=lines, slurs=slurs, ties=ties, trills=trills)

    same_numbers(part_xml, back_xml)
    want, got = read(part_xml), read(back_xml)
    lost = dict(accidentals=[], trill_accidentals=[], glissando_lines=[], hairpins=[], hairpins_with_another_end=[],
                grace_notes_on_their_side_of_the_note=[], beams=[], trills=[], wavy_lines_of_trills_as_the_part_has_them=[],
                slurs=[], ties=[])
    for key, marks in want["notes"].items():
        shown = got["notes"].get(key)
        if not shown:
            continue
        # two voices on one pitch at one moment need the accidental once (one head, or two heads side by side)
        if any(m[0] for m in marks) and not any(m[0] for m in shown):
            lost["accidentals"].append(int(key[0]))
        if any(m[1] for m in marks) and not any(m[1] for m in shown):
            lost["trill_accidentals"].append(int(key[0]))
    lost["wavy_lines_of_trills_as_the_part_has_them"] = [int(n) for n in set(want["lines"]) | set(got["lines"]) if want["lines"][n] != got["lines"][n]]
    lost["trills"] = [int(n) for n in want["trills"] if want["trills"][n] > got["trills"][n]]
    lost["slurs"] = [int(n) for n in want["slurs"] if want["slurs"][n] > got["slurs"][n]]
    lost["ties"] = [int(n) for n in want["ties"] if want["ties"][n] > got["ties"][n]]
    if sorted(want["gliss"]) != sorted(got["gliss"]):
        lost["glissando_lines"] = sorted({int(n) for n, _ in set(want["gliss"]) ^ set(got["gliss"])})

    # The hairpins, in time counted along the measures of the part (a measure that MuseScore
    # writes a little longer or shorter, its tuplets rounded another way, is scaled to the part's).
    def hairpins(of):
        starts, total = [], 0.0
        for length in want["lengths"]:
            starts.append(total)
            total += length
        # Paired by staff and number: MuseScore numbers the hairpins of every staff from 1, and in a
        # part of several staves two staves have a hairpin 1 at one moment (paired by number alone,
        # one of them was reported as not on the page). An end that names another staff than its
        # beginning, or none, takes the open hairpin of its number.
        open_, pairs = {}, []
        for i, at, begins, kind, number, staff in sorted(of["wedges"], key=lambda w: (w[0], w[1], w[2])):
            own = of["lengths"][i]
            time = starts[i] + (at * want["lengths"][i] / own if own else at)
            if not begins:
                key = (staff, number) if (staff, number) in open_ else next((k for k in open_ if k[1] == number), None)
                if key is not None:
                    pairs.append(open_.pop(key) + (time,))
            else:
                open_[(staff, number)] = (kind, want["numbers"][i], time)
        return pairs + [v + (None,) for v in open_.values()]
    if len(want["lengths"]) != len(got["lengths"]):
        lost["measure_count"] = [len(want["lengths"]), len(got["lengths"])]
    else:
        on_page = hairpins(got)
        for kind, num, start, end in hairpins(want):
            same = [h for h in on_page if h[0] == kind and abs(h[2] - start) <= READ_BACK_TIME]
            if not same:
                lost["hairpins"].append(int(num))
                continue
            h = min(same, key=lambda h: abs((h[3] if h[3] is not None else h[2]) - (end if end is not None else start)))
            on_page.remove(h)
            if h[3] is not None and h[3] - h[2] <= 0 and (end is None or end - start > 0):
                lost["hairpins"].append(int(num))                   # there, with no length
            elif end is not None and (h[3] is None or abs(h[3] - end) > READ_BACK_TIME):
                lost["hairpins_with_another_end"].append(int(num))

    for num, sides in want["graces"].items():
        if sorted(sides) != sorted(got["graces"].get(num, [])):
            lost["grace_notes_on_their_side_of_the_note"].append(int(num))
    for key, chords in want["beams"].items():
        shown = got["beams"].get(key, [])
        for on, beam in chords:
            there = [b for o, b in shown if abs(o - on) <= 0.03]
            if beam and there and not any(there):
                lost["beams"].append(int(key[0]))
    return {k: sorted(set(v)) if k != "measure_count" else v for k, v in lost.items() if v}


MID_BARLINE = "@@barline inside the measure: %s@@"


RAMP = 3                            # this many tempo values for playback in one measure are a gradual change


def grace_slurs(part):
    """The slurs of a part that lie over grace notes alone: they begin on a grace note and end on
    another one before the note the grace notes lead to. MuseScore's import drops a slur written
    so. [(measure number, the grace note it ends on, its <notations>, its <slur> end, the note
    the grace notes lead to or None, under a longer slur?, (the note it begins on, its
    <notations>, its <slur>))]. "Under a longer slur": another slur of the same voice and staff
    is open where it begins and reaches past its end (the house style leaves the small slur out
    there, and draws it on to the note elsewhere)."""
    notes = [(m, n) for m in part.findall("measure") for n in m.findall("note")]
    line = lambda n: (n.findtext("voice") or "1", n.findtext("staff") or "1")
    open_, spans = {}, []                         # the slurs as (index of first note, index of last note, voice and staff), paired by number
    for i, (m, n) in enumerate(notes):
        for nt in n.findall("notations"):
            for q in nt.findall("slur"):
                k = q.get("number") or "1"
                if q.get("type") == "start":
                    open_[k] = (i, nt, q)
                elif q.get("type") == "stop" and k in open_:
                    a, nt0, q0 = open_.pop(k)
                    spans.append((a, i, nt0, q0, nt, q))
    out = []
    for a, b, nt0, q0, nt1, q1 in spans:
        (m, first), (m1, last) = notes[a], notes[b]
        if a == b or m is not m1 or first.find("grace") is None or last.find("grace") is None or line(first) != line(last):
            continue
        between = [n for _, n in notes[a:b + 1] if line(n) == line(first)]
        if any(n.find("grace") is None for n in between):
            continue
        after = [n for mm, n in notes[b + 1:] if mm is m and line(n) == line(first) and n.find("chord") is None]
        to = after[0] if after and after[0].find("grace") is None and after[0].find("pitch") is not None else None
        under = any(c <= a and d > b and (c, d) != (a, b) and line(notes[c][1]) == line(first) for c, d, *_ in spans)
        out.append((m.get("number"), last, nt1, q1, to, under, (first, nt0, q0)))
    return out


def for_import(xml):
    """The file MuseScore imports, and what was left out of it: (path, notes).

    A barline inside a measure (a repeat sign before an upbeat: <barline location="middle">)
    is read by the import as a repeat at the two ends of the measure. So the import gets a
    copy in which a word stands where the barline is, and import_repairs.py puts MuseScore's
    own barline in its place.

    A tempo for playback that stands alone in a measure (<sound tempo> outside a direction:
    Dorico 6 writes them so) becomes a hidden metronome mark in MuseScore's file. One of
    them where a tempo word stands is how a file says how fast that word is. But a
    ritardando is written as a row of them in one measure, and a tempo mark with a
    metronome mark is followed by its own number once more: these stay in the part's
    MusicXML and are left out of the copy, so that MuseScore's file has no marks in it
    that nobody wrote.

    A grace note after its note (the small notes that end a trill, a single one before the
    barline). The import makes a grace note that nothing follows in its measure a grace
    note after the note before it only when it has no slash; one with a slash it draws
    before that note, on the wrong side. MuseScore has no slashed grace note after a note,
    so the copy has such a grace note without its slash: it stands where it is written,
    and the layout report names the measure. (Where notes of another voice follow in the
    measure the import puts the grace note before those; nothing is done about that here,
    and the page read back at the end names it.)

    A slur over grace notes alone (it begins on one grace note and ends on another before
    their note) is dropped by the import; one from a grace note to the note it leads to is
    kept. Where the grace notes stand under a longer slur the small one is not printed (the
    house style; the copy has it taken out, so that no half of it is left). Elsewhere the
    copy has it end on the note the grace notes lead to, which is how a slur on grace notes
    is drawn. The layout report names the measures of both."""
    root = ET.parse(xml).getroot()
    found, notes = False, []
    led, under = [], []
    for part in root.findall("part"):
        for num, last, nt, q, to, covered, (first, nt0, q0) in grace_slurs(part):
            if covered:
                nt.remove(q)
                nt0.remove(q0)
                for n, x in ((last, nt), (first, nt0)):
                    if not len(x) and x in list(n):
                        n.remove(x)
                under += [num] if num not in under else []
            elif to is not None:
                nt.remove(q)
                if not len(nt):
                    last.remove(nt)
                there = to.find("notations")
                if there is None:
                    there = ET.SubElement(to, "notations")
                there.append(q)
                led += [num] if num not in led else []
    if under:
        found = True
        notes.append("slur over grace notes alone not printed in mm. %s: the grace notes stand under a longer slur" % ", ".join(under))
    if led:
        found = True
        notes.append("slur over grace notes alone drawn to the note they lead to in mm. %s (MuseScore's import drops a slur "
                     "that begins and ends on grace notes)" % ", ".join(led))
    found = bool(score_shape.tempo_inside(root)) or found
    inner = nested_tuplets.for_import(root)
    if inner:
        found = True
        notes.append("tuplets inside a tuplet in mm. %s: put in after the import, which cannot read them" % ", ".join(inner))
    after = []
    for m in root.iter("measure"):
        kids = [x for x in m if x.tag in ("note", "backup", "forward")]
        for i, x in enumerate(kids):
            g = x.find("grace") if x.tag == "note" else None
            if g is None or g.get("slash") != "yes":
                continue
            if any(y.tag == "note" and y.find("grace") is None and y.find("rest") is None for y in kids[i + 1:]):
                continue                        # a note follows in the measure: the grace note is before it, or for the read-back
            before = next((y for y in reversed(kids[:i]) if y.tag != "note" or y.find("grace") is None), None)
            if before is not None and before.tag == "note" and before.find("rest") is None \
                    and before.findtext("voice") == x.findtext("voice"):
                del g.attrib["slash"]
                if m.get("number") not in after:
                    after.append(m.get("number"))
    if after:
        found = True
        notes.append("grace note(s) after their note in mm. %s: drawn after the note, without the slash (MuseScore draws a slashed "
                     "one before the note, and has no slashed grace note after a note)" % ", ".join(after))
    ramps = doubles = 0
    for m in root.iter("measure"):
        bare = [x for x in m.findall("sound") if x.get("tempo")]
        if len(bare) >= RAMP:
            for x in bare:
                m.remove(x)
            ramps += 1
        else:
            kids = list(m)
            for x in bare:
                # the tempo of a metronome mark at the same place (no note between the two), said once more
                at = kids.index(x)
                beside = None
                for side in (reversed(kids[:at]), kids[at + 1:]):
                    for y in side:
                        if y.tag in ("note", "backup", "forward"):
                            break
                        if y.tag == "direction" and y.find(".//metronome") is not None:
                            beside = y
                            break
                if beside is not None:
                    m.remove(x)
                    doubles += 1
    if ramps or doubles:
        found = True
        if ramps:
            notes.append("tempo values for playback left out of MuseScore's file in %d measure(s) with a gradual change "
                         "of tempo (the part's MusicXML keeps them)" % ramps)
        if doubles:
            notes.append("%d tempo value(s) for playback that repeat a metronome mark left out of MuseScore's file" % doubles)
    for m in root.iter("measure"):
        group = []
        for x in list(m) + [None]:
            if x is not None and x.tag == "barline" and x.get("location") == "middle":
                group.append(x)
                continue
            if group:
                back = any(r.get("direction") == "backward" for b in group for r in b.findall("repeat"))
                fwd = any(r.get("direction") == "forward" for b in group for r in b.findall("repeat"))
                styles = [b.findtext("bar-style") for b in group]
                kind = ("end-start-repeat" if back and fwd else "end-repeat" if back else "start-repeat" if fwd
                        else "double" if "light-light" in styles else "dashed" if "dashed" in styles else "normal")
                d = ET.Element("direction", placement="above")
                ET.SubElement(ET.SubElement(d, "direction-type"), "words").text = MID_BARLINE % kind
                m.insert(list(m).index(group[0]), d)
                for b in group:
                    m.remove(b)
                group, found = [], True
    if not found:
        return xml, notes
    out = xml[:-len(".musicxml")] + ".import.musicxml" if xml.endswith(".musicxml") else xml + ".import"
    with open(out, "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" '
                b'"http://www.musicxml.org/dtds/partwise.dtd">\n')
        f.write(ET.tostring(root, encoding="utf-8"))
    return out, notes


def import_part(cmd, style, xml, mscx):
    """Have MuseScore import the part (through for_import). Returns what for_import left out."""
    src, notes = for_import(xml)
    try:
        run_mscore(cmd, style, src, [mscx])
    finally:
        if src != xml and os.path.exists(src):
            os.remove(src)
    return notes


def run_mscore(cmd, style, src, outs, force=True):
    if run_musescore.convert(cmd, style, src, outs, force):
        return True
    if not force:
        return False
    done, said = run_musescore.alone(cmd, style, src, outs, force)      # once more, for what it says
    if not done:
        raise SystemExit("MuseScore failed (%s)" % said)
    return True


# Slurs in a part on two staves. MuseScore keeps a slur clear of the notes of its own staff, not of
# notes that its voice puts on the other staff (a run beamed across the staves): the slur of such a
# run went through their stems. The page is exported as SVG, where every element says what it is,
# each slur drawn in a color of its own so that it is known; a slur that runs into notes, stems,
# beams or marks between its ends is raised (its two control points, `<o2>` and `<o3>` of its
# segment) until it clears them, and the page is looked at again.
SLUR_CLEAR = 0.5            # staff spaces between a raised slur and what it passes over
SLUR_REACH = 0.75           # what stands this near an end of the slur belongs to that end's note
SLUR_END = 1.5              # raising the slur does not try to clear what stands this near its ends
SLUR_MAX = 20.0             # staff spaces: no slur is raised farther
OBSTACLES = ("Note", "Stem", "Beam", "Accidental", "Articulation", "LedgerLine", "Rest", "NoteDot", "Hook", "Tremolo", "Arpeggio", "Tuplet")
# Besides stems, a slur is raised where it runs through a rest or a tuplet's bracket or number between
# its ends (the rest of another voice, a triplet over the notes): MuseScore does not keep slurs clear
# of those either. Only where they touch: what MuseScore has placed near a slur it leaves alone.
SLUR_TOUCHES = ("Rest", "Tuplet")
SLUR_ARCH = 2.5             # where such a slur would have to arch by more than this, its ends may rise instead
SLUR_TOUCH_MAX = 5.0        # staff spaces: such a slur goes no higher (a slur over a rest at the top of the staff
                            # needs about 4.5, as the score draws it), and never into what stands above it


TIE_TOUCH = 0.15            # a tie that is this deep in a note head of another voice runs through it
TIE_MAX = 4.0               # staff spaces: no tie is moved farther


def svg_shapes(path):
    """The elements of a MuseScore SVG page: [dict(cls, color, box=(x0, y0, x1, y1), curve)] in its
    units; curve (for a slur segment) is its two edges as cubic Bezier points, each from the start
    to the end."""
    out = []
    for m in re.finditer(r'<(path|polyline|polygon)\s([^>]*?)/?>', open(path, encoding="utf-8").read()):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(2)))
        cls = attrs.get("class", "")
        if not cls:
            continue
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", attrs.get("d") or attrs.get("points") or "")]
        pts = list(zip(nums[0::2], nums[1::2]))
        t = re.match(r"matrix\(([^)]*)\)", attrs.get("transform", ""))
        if t:
            a, b, c, d, e, f = (float(v) for v in t.group(1).split(","))
            pts = [(a * x + c * y + e, b * x + d * y + f) for x, y in pts]
        if not pts:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        shape = dict(cls=cls, color=attrs.get("stroke") or attrs.get("fill"), box=(min(xs), min(ys), max(xs), max(ys)), pts=pts)
        if cls in ("SlurSegment", "TieSegment") and len(pts) >= 7:
            shape["curve"] = (pts[0:4], [pts[0], pts[5], pts[4], pts[3]] if len(pts) >= 6 else pts[0:4])
        out.append(shape)
    return out


def bezier(p, t):
    u = 1 - t
    return tuple(u ** 3 * p[0][i] + 3 * u * u * t * p[1][i] + 3 * u * t * t * p[2][i] + t ** 3 * p[3][i] for i in (0, 1))


def span_at(shape, x, sp):
    """The top and bottom of an element in the column x, or None. A beam is a slanted band: its
    own outline counts, not the box around it."""
    x0, y0, x1, y1 = shape["box"]
    if not x0 - 0.1 * sp <= x <= x1 + 0.1 * sp:
        return None
    if shape["cls"] != "Beam" or len(shape["pts"]) < 3:
        return y0, y1
    pts = shape["pts"]
    ys = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        if min(ax, bx) <= x <= max(ax, bx) and ax != bx:
            ys.append(ay + (by - ay) * (x - ax) / (bx - ax))
    return (min(ys), max(ys)) if ys else None


def slur_shape(curve, shapes, sp, pull=True, stems=True):
    """How a slur segment must change to clear the notes it runs into: None if no stem runs
    through it and it touches no rest or tuplet (what else is near a slur, MuseScore has placed it
    so; SLUR_TOUCHES), else (dx1, dx2, lift) in
    staff spaces: its first control point moves dx1 to the right, its second dx2, and both move
    lift away from the notes (up for a slur over them). pull: the control points may also come
    nearer to the ends, which lets the slur rise steeply over tall notes near its ends instead of
    arching high in the middle (as the score draws it); the lowest arc that clears everything is
    taken. stems: False for a part on one staff, where MuseScore keeps the slur clear of the stems."""
    a, b = curve
    up = min(a[1][1], a[2][1]) < min(a[0][1], a[3][1])
    sign = -1 if up else 1
    x_start, x_end = a[0][0], a[3][0]
    ends = (a[0][1], a[3][1])
    reach = (min(ends) - 14 * sp, max(ends) + 2 * sp) if up else (min(ends) - 2 * sp, max(ends) + 14 * sp)    # its own system
    middle = lambda s: (s["box"][0] + s["box"][2]) / 2
    inside = [s for s in shapes if s["cls"] in OBSTACLES and x_start + SLUR_REACH * sp < middle(s) < x_end - SLUR_REACH * sp
              and s["box"][3] > reach[0] and s["box"][1] < reach[1]]
    ts = [i / 200 for i in range(1, 200)]
    c = 0.2 * sp

    def moved(e, dx1, dx2, lift, e1=0.0, e2=0.0):
        return [(e[0][0], e[0][1] + sign * e1), (e[1][0] + dx1, e[1][1] + sign * (lift + e1)),
                (e[2][0] + dx2, e[2][1] + sign * (lift + e2)), (e[3][0], e[3][1] + sign * e2)]

    def runs_into(dx1, dx2, lift, among, clear, e1=0.0, e2=0.0):
        ea, eb = moved(a, dx1, dx2, lift, e1, e2), moved(b, dx1, dx2, lift, e1, e2)
        for t in ts:
            (xa, ya), (xb, yb) = bezier(ea, t), bezier(eb, t)
            x, top, bottom = (xa + xb) / 2, min(ya, yb), max(ya, yb)
            for s in among:
                span = span_at(s, x, sp)
                if span and span[0] < bottom + clear and span[1] > top - clear:
                    return True
        return False
    if not stems or not runs_into(0, 0, 0, [s for s in inside if s["cls"] == "Stem"], c):
        if not runs_into(0, 0, 0, [s for s in inside if s["cls"] in SLUR_TOUCHES], 0):
            return None
        return touch_shape(a, b, inside, sp, sign, x_start, x_end, moved, runs_into, middle, ts, pull)
    w = x_end - x_start
    best = None
    for f in ((0.15, 0.1, 0.06, 0.03) if pull else (None,)):
        dx1 = 0 if f is None else x_start + f * w - a[1][0]
        dx2 = 0 if f is None else x_end - f * w - a[2][0]
        lift = 0.0
        far = [s for s in inside if x_start + SLUR_END * sp < middle(s) < x_end - SLUR_END * sp]
        while lift <= SLUR_MAX * sp and runs_into(dx1, dx2, lift, far, SLUR_CLEAR * sp):
            lift += 0.25 * sp
        if lift > SLUR_MAX * sp:
            continue
        e = moved(a, dx1, dx2, lift)
        height = max(abs(bezier(e, t)[1] - (e[0][1] + (e[3][1] - e[0][1]) * t)) for t in ts)
        if best is None or height < best[0] - 0.01 * sp:
            best = (height, dx1 / sp, dx2 / sp, lift / sp)
    return None if best is None else best[1:]


def touch_shape(a, b, inside, sp, sign, x_start, x_end, moved, runs_into, middle, ts, pull):
    """The shape of a slur that touches a rest or a tuplet (and no stem): what lies under the slur
    (on the side of its notes, or reaching across it) is cleared, by SLUR_CLEAR staff spaces or, where
    that is not possible, by a quarter of one; what lies wholly beyond it (the notes of the other
    staff over a slur in the lower one) is not run into: the slur stops rising before it. Raising
    such a slur over everything, as for a stem, sent slurs of the lower staff up into the upper one.
    Returns (dx1, dx2, lift) as slur_shape does, with how far each end rises, or "stuck" when no
    shape up to SLUR_TOUCH_MAX does."""
    def band(x):
        pts = [bezier(a, t) for t in ts] + [bezier(b, t) for t in ts]
        near = [y for px, y in pts if abs(px - x) <= 0.3 * sp]
        return (min(near), max(near)) if near else None
    far = [s for s in inside if x_start + SLUR_END * sp < middle(s) < x_end - SLUR_END * sp or s["cls"] in SLUR_TOUCHES]
    under, beyond = [], []
    for s in far:
        here = band(middle(s))
        if here is None:
            continue
        # sign -1: a slur over its notes (up on the page); +1: under them
        (under if (s["box"][3] > here[0] if sign < 0 else s["box"][1] < here[1]) else beyond).append(s)
    w = x_end - x_start
    # the ends stay at their notes where the slur gets clear of everything without a high arch; a
    # number that stands close to an end ("3" over the first three notes) lets that end rise as well
    close = lambda x: any(s["cls"] in SLUR_TOUCHES and abs(middle(s) - x) < 4 * sp for s in under)
    rises = [(e1, e2) for e1 in ((0.0, 0.5, 1.0, 1.5) if close(x_start) else (0.0,)) for e2 in ((0.0, 0.5, 1.0, 1.5) if close(x_end) else (0.0,)) if e1 or e2]

    def lowest(ends, clear):
        """(cost, dx1, dx2, lift, rise of the beginning, rise of the end) of the lowest shape that clears everything, or None"""
        best = None
        for e1, e2 in ends:
            for f in ((0.15, 0.1, 0.06, 0.03) if pull else (None,)):
                dx1 = 0 if f is None else x_start + f * w - a[1][0]
                dx2 = 0 if f is None else x_end - f * w - a[2][0]
                lift = 0.0
                while lift <= SLUR_TOUCH_MAX * sp:
                    if runs_into(dx1, dx2, lift, beyond, 0.15 * sp, e1 * sp, e2 * sp):
                        break
                    if not runs_into(dx1, dx2, lift, under, clear * sp, e1 * sp, e2 * sp):
                        e = moved(a, dx1, dx2, lift, e1 * sp, e2 * sp)
                        height = max(abs(bezier(e, t)[1] - (e[0][1] + (e[3][1] - e[0][1]) * t)) for t in ts) / sp + 0.8 * (e1 + e2)
                        if best is None or height < best[0] - 0.01:
                            best = (height, dx1 / sp, dx2 / sp, lift / sp, e1, e2)
                        break
                    lift += 0.25 * sp
        return best
    still = [lowest([(0.0, 0.0)], clear) for clear in (SLUR_CLEAR, 0.25)]
    best = next((x for x in still if x and x[3] <= SLUR_ARCH), None)
    if best is None:
        best = min((x for x in (lowest(rises, SLUR_CLEAR), still[0]) if x), default=None) or lowest(rises, 0.25) or still[1]
    if best:
        return best[1:]
    return "stuck"


def raise_slurs(text, cmd, style, folder, first_measure=1, staves=2):
    """Raise the slurs that run into notes between their ends (see SLUR_CLEAR). Returns (text,
    [(measure, staff spaces)], far edges): the far edge of each raised slur as the last look at
    the pages showed it, [(page, top, [(x, height), ...])]: x in points, height in staff spaces
    above the top line of the system's upper staff, which then stood at `top` (points). The text
    placement moves systems up and down; the height of a slur over its own staff stays."""
    starts = [m for m in re.finditer(r"<Slur>", text)]
    if not starts:                          # (a part on two staves without slurs)
        return text, [], [], []
    if staves < 2 and "<Tuplet>" not in text and not any(m.count("<voice>") > 1 for m in re.findall(r"<Measure[ >].*?</Measure>", text, re.S)):
        return text, [], [], []             # nothing there that MuseScore does not keep a slur clear of
    colored = text
    for i, m in reversed(list(enumerate(starts, 1))):
        colored = colored[:m.end()] + '\n<color r="200" g="%d" b="%d" a="255"/>' % (i // 256, i % 256) + colored[m.end():]
    os.makedirs(folder, exist_ok=True)
    src = os.path.join(folder, "slurs.mscx")
    measures = [m + first_measure - 1 for m in slur_measures(text, starts)]     # by number (0 for a pickup)
    shapes_of = {}                                      # (slur, segment) -> [dx1, dx2, lift, direction, rise of its two ends]
    edges, more = [], False
    stuck = set()                                       # slurs that touch a rest or tuplet and cannot rise clear of it
    for attempt in range(6):
        with open(src, "w", encoding="utf-8") as f:
            f.write(with_lifts(colored, shapes_of))
        for old in os.listdir(folder):
            if old.endswith(".svg"):
                os.remove(os.path.join(folder, old))
        made = run_musescore.convert(cmd, style, src, [os.path.join(folder, "page.svg")])
        pages = sorted((f for f in os.listdir(folder) if f.endswith(".svg")), key=lambda f: int(re.findall(r"\d+", f)[-1]))
        if not made or not pages:
            break
        head = open(os.path.join(folder, pages[0]), encoding="utf-8").read(600)
        size = re.search(r'width="([\d.]+)mm"[^>]*viewBox="0 0 ([\d.]+)', head)
        to_pt = float(size.group(1)) / 25.4 * 72 / float(size.group(2)) if size else 0.06
        segments = {}
        for page_no, page in enumerate(pages):
            shapes = svg_shapes(os.path.join(folder, page))
            lines = sorted({s["box"][1] for s in shapes if s["cls"] == "StaffLines"})
            sp = min((y2 - y1 for y1, y2 in zip(lines, lines[1:]) if y2 - y1 > 1), default=None)
            if sp is None:
                continue
            for s in shapes:
                col = re.match(r"#c8([0-9a-f]{2})([0-9a-f]{2})", (s["color"] or "").lower())
                if s["cls"] == "SlurSegment" and col and "curve" in s:
                    segments.setdefault(int(col.group(1), 16) * 256 + int(col.group(2), 16), []).append((page_no, s["box"][1], s["box"][0], s, shapes, sp))
        more = False
        edges = []
        # every slur that arches up, raised or not: text above the staff is kept clear of it, also
        # of its own staff's slurs, which MuseScore avoids by their box only (the descender of the p
        # of "l'istesso tempo" touched one)
        for i, all_of in segments.items():
            for n, (page_no, _, _, s, shapes, sp) in enumerate(sorted(all_of, key=lambda g: g[:3])):
                if staves < 2:              # (text over the slurs of its own staff is MuseScore's business)
                    continue
                raised = (i, n) in shapes_of and shapes_of[(i, n)][3] < 0
                c = s["curve"][0]
                if min(c[1][1], c[2][1]) >= min(c[0][1], c[3][1]):
                    continue
                lines = sorted({round(x["box"][1], 1) for x in shapes if x["cls"] == "StaffLines"})
                tops = [y for k, y in enumerate(lines) if k == 0 or y - lines[k - 1] > 1.5 * sp][0::2]      # upper staff of each system
                end = s["curve"][0][0][1]
                above = [y for y in tops if y < end + 2 * sp]
                if not above:
                    continue
                top = max(above)
                far = [min(bezier(e, t)[1] for e in s["curve"]) for t in (k / 40 for k in range(41))]
                xs = [bezier(s["curve"][0], k / 40)[0] for k in range(41)]
                edges.append((page_no + 1, top * to_pt, [(x * to_pt, (top - y) / sp) for x, y in zip(xs, far)], raised))
        for i, segs in segments.items():
            for n, (_, _, _, s, shapes, sp) in enumerate(sorted(segs, key=lambda g: g[:3])):
                have = shapes_of.get((i, n))
                change = slur_shape(s["curve"], shapes, sp, pull=have is None, stems=staves > 1)
                if change == "stuck":
                    stuck.add(i)
                    continue
                if change is None:
                    continue
                up = min(s["curve"][0][1][1], s["curve"][0][2][1]) < min(s["curve"][0][0][1], s["curve"][0][3][1])
                if have is None:
                    shapes_of[(i, n)] = [round(change[0], 2), round(change[1], 2), round(change[2], 2), -1 if up else 1, *(change[3:] or (0.0, 0.0))]
                else:                                   # MuseScore did not move it quite as far as asked
                    have[2] = round(have[2] + change[2] / 0.8 + 0.1, 2)
                more = True
        if not more:
            break
    done = sorted({(measures[i - 1], v[2]) for (i, n), v in shapes_of.items()})
    left = sorted({measures[i - 1] for i in stuck if not any(j == i for j, n in shapes_of)})
    return with_lifts(text, shapes_of), done, edges, left


def tie_lift(curve, notes, sp):
    """How far (staff spaces) a tie has to go away from its notes so that it no longer runs through the
    head of another voice between its ends: None if it runs through none, "stuck" if no lift up to
    TIE_MAX clears them all."""
    a, b = curve
    up = min(a[1][1], a[2][1]) < min(a[0][1], a[3][1])
    x0, x1 = a[0][0] + SLUR_REACH * sp, a[3][0] - SLUR_REACH * sp
    pts = [((p[0] + q[0]) / 2, min(p[1], q[1]), max(p[1], q[1])) for p, q in ((bezier(a, k / 200), bezier(b, k / 200)) for k in range(1, 200))]
    near = [n["box"] for n in notes if n["box"][2] > x0 and n["box"][0] < x1 and n["box"][3] > min(a[0][1], a[3][1]) - 8 * sp and n["box"][1] < max(a[0][1], a[3][1]) + 8 * sp]

    def through(lift, clear):
        """The heads the tie runs into when it is `lift` farther out: by more than -clear."""
        d = -lift * sp if up else lift * sp
        return [n for n in near if any(max(n[0], x0) <= x <= min(n[2], x1) and min(bottom + d - n[1], n[3] - top - d) > -clear * sp for x, top, bottom in pts)]
    hit = through(0, -TIE_TOUCH)
    if not hit:
        return None
    lift = 0.0
    while lift < TIE_MAX:
        lift += 0.25
        if not through(lift, SLUR_CLEAR):
            return lift
    return "stuck"


def raise_ties(text, cmd, style, folder, first_measure=1):
    """Move the ties that run through a note head of another voice of their staff (two desks of a
    section, one holding a note, the other playing over it): MuseScore keeps a tie clear of the
    notes of its own chord only. The whole tie goes farther out, as it does in the score that
    showed the case (its three ties of this kind, and no other of its kind, were moved by hand).
    Returns (text, [(measure, staff spaces)], measures of the ties that could not be cleared)."""
    starts = list(re.finditer(r"<Tie>", text))
    two = any(len([v for v in re.findall(r"<voice>.*?</voice>", m, re.S) if "<Chord>" in v]) > 1 for m in re.findall(r"<Measure[ >].*?</Measure>", text, re.S))
    if not starts or not two:
        return text, [], []

    def written(source, lifts):
        for i, m in reversed(list(enumerate(re.finditer(r"<Tie>", source), 1))):
            segs = "".join('<TieSegment no="%d">\n<offset x="0" y="%g"/>\n</TieSegment>\n' % (n, v) for (j, n), v in sorted(lifts.items()) if j == i)
            if segs:
                end = source.find("</Tie>", m.start())
                source = source[:end] + segs + source[end:]
        return source
    colored = text
    for i, m in reversed(list(enumerate(starts, 1))):
        colored = colored[:m.end()] + '\n<color r="200" g="%d" b="%d" a="255"/>' % (i // 256, i % 256) + colored[m.end():]
    os.makedirs(folder, exist_ok=True)
    src, lifts, stuck = os.path.join(folder, "ties.mscx"), {}, set()
    for attempt in range(3):
        with open(src, "w", encoding="utf-8") as f:
            f.write(written(colored, lifts))
        for old in os.listdir(folder):
            if old.endswith(".svg"):
                os.remove(os.path.join(folder, old))
        made = run_musescore.convert(cmd, style, src, [os.path.join(folder, "page.svg")])
        pages = sorted((f for f in os.listdir(folder) if f.endswith(".svg")), key=lambda f: int(re.findall(r"\d+", f)[-1]))
        if not made or not pages:
            break
        segments = {}
        for page_no, page in enumerate(pages):
            shapes = svg_shapes(os.path.join(folder, page))
            lines = sorted({s["box"][1] for s in shapes if s["cls"] == "StaffLines"})
            sp = min((y2 - y1 for y1, y2 in zip(lines, lines[1:]) if y2 - y1 > 1), default=None)
            if sp is None:
                continue
            notes = [s for s in shapes if s["cls"] == "Note"]
            for s in shapes:
                col = re.match(r"#c8([0-9a-f]{2})([0-9a-f]{2})", (s["color"] or "").lower())
                if s["cls"] == "TieSegment" and col and "curve" in s:
                    segments.setdefault(int(col.group(1), 16) * 256 + int(col.group(2), 16), []).append((page_no, s["box"][1], s["box"][0], s, notes, sp))
        more = False
        for i, segs in segments.items():
            for n, (_, _, _, s, notes, sp) in enumerate(sorted(segs, key=lambda g: g[:3])):
                lift = tie_lift(s["curve"], notes, sp)
                if lift == "stuck":
                    stuck.add(i)
                elif lift:
                    c = s["curve"][0]
                    lifts[(i, n)] = lifts.get((i, n), 0) + (-lift if min(c[1][1], c[2][1]) < min(c[0][1], c[3][1]) else lift)
                    more = True
        if not more:
            break
    measures = [m + first_measure - 1 for m in slur_measures(text, starts)]
    return (written(text, lifts), sorted({(measures[i - 1], abs(v)) for (i, n), v in lifts.items()}),
            sorted({measures[i - 1] for i in stuck if not any(j == i for j, n in lifts)}))


def with_lifts(text, lifts):
    """The file text with the new shapes written into the slurs: {(slur number from 1, segment):
    [dx1, dx2, lift, direction, rise of its beginning, rise of its end]} in staff spaces (see slur_shape)."""
    out = text
    for i, m in reversed(list(enumerate(re.finditer(r"<Slur>", text), 1))):
        segs = sorted((n, v) for (j, n), v in lifts.items() if j == i)
        if not segs:
            continue
        end = out.find("</Slur>", m.start())
        block = "".join('<SlurSegment no="%d">\n<o1 x="0" y="%g"/>\n<o2 x="%g" y="%g"/>\n<o3 x="%g" y="%g"/>\n<o4 x="0" y="%g"/>\n</SlurSegment>\n'
                        % (n, sign * e1, dx1, sign * (lift + e1), dx2, sign * (lift + e2), sign * e2) for n, (dx1, dx2, lift, sign, e1, e2) in segs)
        out = out[:end] + block + out[end:]
    return out


def slur_measures(text, starts):
    """The measure in which each slur begins (counted in its staff, multi-measure rests not counted)."""
    out = []
    staff_at = [(m.start(), m.group(1)) for m in re.finditer(r'<Staff id="(\d+)">', text) if m.start() > text.rfind("</Part>")]
    for m in starts:
        begin = max([p for p, _ in staff_at if p < m.start()] or [0])
        block = text[begin:m.start()]
        heads = [h.start() for h in re.finditer(r"<Measure[ >]", block)]
        clones = sum(1 for k, h in enumerate(heads) if "<multiMeasureRest>" in block[h:heads[k + 1] if k + 1 < len(heads) else len(block)])
        out.append(len(heads) - clones)
    return out


class RestsDiffer(SystemExit):
    """MuseScore ends a multi-measure rest where the plan does not; `at`: the measures a rest begins with in only one of the two."""

    def __init__(self, text, at):
        super().__init__(text)
        self.at = at


def rests_apart(mscx, planned, first_measure=1):
    """The measures at which MuseScore begins a rest of two measures or more, or goes on after one, and the
    plan ({first measure: length}) has nothing of the kind, in the file MuseScore's import made."""
    text = open(mscx, encoding="utf-8").read()
    parts = re.split(r"(<Measure(?: [^>]*)?>)", text[text.rfind("</Part>"):].split('<Staff id="2"')[0])
    num, made = first_measure - 1, {}
    for i in range(1, len(parts), 2):
        if real_measure(parts, i):
            num += 1
        else:
            made[num] = int(re.search(r"<multiMeasureRest>(\d+)", parts[i + 1]).group(1))
    edges = lambda rests: {x for a, n in rests.items() for x in (a, a + n)}
    return sorted(x for x in edges(made) - edges(planned) if any(a < x < a + n for a, n in planned.items()))


def read_layout(mpos, n_measures, multirests, first_measure=1, mscx=None):
    """Systems as lists of layout measures: dict(first, last, x0, x1, y, y1, page). Coordinates in
    points; y and y1 are the top and bottom staff line. Measures are counted from the first
    measure's number (0 for a pickup)."""
    els = [dict((k, float(e.get(k))) for k in ("x", "y", "sx", "sy", "page")) for e in ET.parse(mpos).getroot().iter("element")]
    starts = dict(multirests)
    spans, m = [], first_measure
    while m <= n_measures:
        length = starts.get(m, 1)
        spans.append((m, m + length - 1))
        m += length
    if len(spans) != len(els):
        at = rests_apart(mscx, starts, first_measure) if mscx else []
        raise RestsDiffer("MuseScore laid out %d measures and multi-measure rests, the plan expects %d: its multi-measure rests differ from the planned ones%s"
                          % (len(els), len(spans), " (m. %s)" % ", ".join(map(str, at)) if at else ""), at)
    systems = []
    for (first, last), e in zip(spans, els):
        box = dict(first=first, last=last, x0=e["x"] / UNITS_PER_PT, x1=(e["x"] + e["sx"]) / UNITS_PER_PT,
                   y=e["y"] / UNITS_PER_PT, y1=(e["y"] + e["sy"]) / UNITS_PER_PT, page=int(e["page"]) + 1)
        if systems and systems[-1][-1]["page"] == box["page"] and abs(systems[-1][-1]["y"] - box["y"]) < 1:
            systems[-1].append(box)
        else:
            systems.append([box])
    return systems


def wiggles_only(text):
    """True for the wiggle glyphs of a wavy line (a wavy glissando or a trill line, SMuFL's
    multi-segment lines, U+EAA0 to U+EB0F). MuseScore clips them to the length of the line, so the
    box of the last glyph may reach past the barline although nothing is drawn there."""
    return bool(text) and all(0xEAA0 <= ord(c) <= 0xEB0F for c in text)


def overflowing_text(pdf_path, right_edge, tolerance=None):
    """[(page, x0, x1, y, text)] for text that runs past the right margin by more than the tolerance
    (RIGHT_TOLERANCE_PT unless given; the wiggles of a wavy line are not text, and their boxes
    are wider than what is drawn: left out)."""
    tolerance = RIGHT_TOLERANCE_PT if tolerance is None else tolerance
    out = []
    with pdf_pages.open(pdf_path) as pdf:
        for pi, pg in enumerate(pdf.pages, 1):
            pg = pg.filter(lambda o: o.get("object_type") != "char" or not wiggles_only(o.get("text", "")))
            for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3):
                if w["x1"] > right_edge + tolerance and w["text"].strip():
                    out.append((pi, w["x0"], w["x1"], (w["top"] + w["bottom"]) / 2, " ".join(w["text"].split())))
    return out


def crowded_marks(pdf_path, systems):
    """Tempo marks that reach the next tempo mark of their system, so that MuseScore has to stack
    the two: [(system, x of the later mark, text, text of the later mark)]. (A tempo mark that
    reaches a rehearsal letter is the business of place_text.py: the letter goes under it.)"""
    out = []
    with pdf_pages.open(pdf_path) as pdf:
        for pi, pg in enumerate(pdf.pages, 1):
            on_page = [s for s in systems if s[0]["page"] == pi]
            words = [w for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3, extra_attrs=["fontname", "size"]) if w["text"].strip()]
            marks, part_of_another = [], set()
            for w in sorted(words, key=lambda w: w["x0"]):
                if "Bold" not in w["fontname"] or "Italic" in w["fontname"] or not on_page or id(w) in part_of_another:
                    continue
                text = " ".join(w["text"].split())
                if w["size"] < TEMPO_MIN_PT:
                    continue
                below = [s for s in on_page if s[0]["y"] > w["top"]]      # the system it stands over
                if not below or min(s[0]["y"] for s in below) - w["bottom"] > 90:
                    continue                                              # title lines, not a mark over a staff
                x1, grown = w["x1"], True
                while grown:                        # the metronome mark that follows belongs to the tempo mark
                    grown = False
                    for v in words:
                        if v is not w and abs(v["bottom"] - w["bottom"]) < 6 and x1 - 1 <= v["x0"] < x1 + 14 and v["x1"] > x1:
                            x1, grown = v["x1"], True
                            part_of_another.add(id(v))      # "= 138" and the closing parenthesis
                marks.append(dict(system=min(below, key=lambda s: s[0]["y"]), x0=w["x0"], x1=x1, text=text))
            for a in marks:
                for b in marks:
                    if b is not a and b["system"] is a["system"] and a["x0"] + 20 < b["x0"] < a["x1"] + MARK_GAP_PT:
                        out.append((a["system"], b["x0"], a["text"], b["text"]))
    return out


def at_mark(system, measure, marks, reach=2):
    """Move a needed break back to a structural mark standing just before it in the same system."""
    i = next(k for k, b in enumerate(system) if b["first"] == measure)
    for j in range(i - 1, max(i - reach, 0) - 1, -1):
        if j > 0 and system[j]["first"] in marks:
            return system[j]["first"], " (moved back to the mark at m. %d)" % system[j]["first"]
    return measure, ""


def rebalance(systems, forced, marks):
    """A forced break can leave the system before it nearly empty (and the last system can be a
    measure or two). Move the start of such a short system back into the one before it: to the
    rehearsal letter, tempo mark or key change that divides the two most evenly, or, for a last
    system of one or two measures, to the even split."""
    for i in range(1, len(systems)):
        a, b = systems[i - 1], systems[i]
        last = i == len(systems) - 1
        cut_short = last or systems[i + 1][0]["first"] in forced
        if not cut_short or len(b) >= len(a) - 2 or b[0]["first"] in forced and not last:
            continue
        both = a + b
        even = lambda k: abs(k - (len(both) - k))
        at_marks = [k for k in range(max(2, len(a) // 2), len(a)) if both[k]["first"] in marks]
        k = min(at_marks, key=even) if at_marks else (len(both) + 1) // 2 if last and len(b) <= 2 else None
        if k is not None and even(k) < even(len(a)):
            return {both[k]["first"]: "system %d-%d was left with %d measures; evened out with the one before"
                                      % (b[0]["first"], b[-1]["last"], len(b))}
    return {}


def text_measures(part_root):
    """{text: [measures]} for the words of the part as built: where each text stands."""
    out = {}
    for m in part_root.find("part").findall("measure"):
        for d in m.findall("direction"):
            t = make_part.words_text(d)
            if t:
                out.setdefault(t, []).append(int(m.get("number")))
    return out


def natural_widths(score, plan, style, mscore, work_dir, page_width_pt, margin_pt):
    """A trial rendering of the part on a single system that is as wide as it needs and is not
    stretched: every measure and multi-measure rest at the width it takes by itself.

    Returns dict(natural={first measure of a unit: points}, grow={first measure of a unit: points
    it gains per unit of measure stretch}, texts=[dict(measure, width, offset, tempo, line, text)],
    indent=points, report, part) or None when MuseScore does not give one system.
    """
    trial = {k: v for k, v in plan.items() if k not in ("system_breaks", "page_breaks")}
    tree, report = make_part.make_part(score, trial)
    shutil.rmtree(work_dir, ignore_errors=True)
    os.makedirs(work_dir)
    xml, mscx = os.path.join(work_dir, "trial.musicxml"), os.path.join(work_dir, "trial.mscx")
    mpos, pdf, wide = os.path.join(work_dir, "trial.mpos"), os.path.join(work_dir, "trial.pdf"), os.path.join(work_dir, "wide.mss")
    with open(xml, "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(tree, encoding="utf-8"))
    mss = open(style, encoding="utf-8").read()
    inches = max(400, 4 * report["measures"])   # room for the part twice: the second rendering below doubles every measure
    for tag, value in (("pageWidth", inches), ("pagePrintableWidth", inches - 1), ("lastSystemFillLimit", 1)):
        if "<%s>" % tag in mss:
            mss = re.sub(r"<%s>[^<]*</%s>" % (tag, tag), "<%s>%s</%s>" % (tag, value, tag), mss)
        else:
            mss = mss.replace("<Style>", "<Style>\n    <%s>%s</%s>" % (tag, value, tag), 1)
    with open(wide, "w", encoding="utf-8") as f:
        f.write(mss)
    import_part(mscore, wide, xml, mscx)
    polish_mscx(mscx, apart=(report.get("first_measure", 1), report.get("rests_set_apart", ())), sections=(report.get("percussion") or {}).get("sections"), name_list=(report.get("percussion") or {}).get("header_lines", ()),
                part_xml=xml, section=report.get("section"))
    run_mscore(mscore, wide, mscx, [mpos, pdf])
    systems = read_layout(mpos, report["measures"], report["multirests"], report.get("first_measure", 1), mscx)
    if len(systems) != 1:
        return None
    boxes = systems[0]
    texts = []
    with pdf_pages.open(pdf) as doc:
        pg = doc.pages[0]
        words = [w for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3, extra_attrs=["fontname", "size"])
                 if w["text"].strip() and boxes[0]["y"] - 90 <= w["bottom"] and w["top"] <= boxes[0]["y1"] + 70]
        taken = set()
        measure_at = lambda x: ([b for b in boxes if b["x0"] <= x + 15] or [boxes[0]])[-1]["first"]
        for w in sorted(words, key=lambda w: w["x0"]):
            bold = "Bold" in w["fontname"] and "Italic" not in w["fontname"]
            if id(w) in taken or not any(c.isalpha() for c in w["text"]) or (w["size"] >= TITLE_MIN_PT and not bold):
                continue                        # music glyphs; the composer's name and the part name
            tempo = bold and w["size"] >= TEMPO_MIN_PT
            x1, grown = w["x1"], tempo
            while grown:                        # the metronome mark belongs to its tempo mark
                grown = False
                for v in words:
                    if v is not w and abs(v["bottom"] - w["bottom"]) < 6 and x1 - 1 <= v["x0"] < x1 + 14 and v["x1"] > x1:
                        # (but not the tempo mark of a later measure: "Cédez" and then "Un peu à l'aise")
                        if v["text"].strip()[0].isalpha() and "Bold" in v["fontname"] and v["size"] >= TEMPO_MIN_PT and measure_at(v["x0"]) != measure_at(w["x0"]):
                            continue
                        x1, grown = v["x1"], True
                        taken.add(id(v))
            under = [b for b in boxes if b["x0"] <= w["x0"] + 15] or [boxes[0]]
            texts.append(dict(measure=under[-1]["first"], width=round(x1 - w["x0"], 1), offset=round(w["x0"] - under[-1]["x0"], 1),
                              tempo=tempo, text=" ".join(w["text"].split())[:40],
                              # italic text above the staff ("rit.", "a tempo"): these share one line by the staff
                              line="Italic" in w["fontname"] and w["bottom"] <= boxes[0]["y"] + 2))
    part = tree.find("part") if tree.find("part") is not None else tree.getroot().find("part")
    sp_pt = float((re.search(r"<Spatium>([\d.]+)</Spatium>", mss) or [0, "1.75"])[1]) / 25.4 * 72
    hairpins = hairpin_room.lengths(pdf, systems, part, sp_pt, staves_of_system(sp_pt) if report.get("section") else None)
    natural = {b["first"]: b["x1"] - b["x0"] for b in boxes}
    # How much a measure gains when it is stretched: the same rendering with stretch 2 everywhere.
    # (For rests the gain is exact and the same for every further unit of stretch; for measures
    # with notes it is close.) Without it, the figure for a plain rest is used.
    polish_mscx(mscx, apart=(report.get("first_measure", 1), report.get("rests_set_apart", ())), stretch={b["first"]: 2 for b in boxes}, sections=(report.get("percussion") or {}).get("sections"),
                name_list=(report.get("percussion") or {}).get("header_lines", ()), part_xml=xml, section=report.get("section"))
    os.remove(mpos)
    grow = {m: max(0.0, w - REST_FIXED_PT) for m, w in natural.items()}
    try:
        run_mscore(mscore, wide, mscx, [mpos])
        doubled = read_layout(mpos, report["measures"], report["multirests"], report.get("first_measure", 1))
        if len(doubled) == 1:
            grow = {b["first"]: max(0.0, b["x1"] - b["x0"] - natural[b["first"]]) for b in doubled[0]}
    except SystemExit:
        pass
    # (height: from the top line of the first staff to the bottom line of the last, of everything
    # the part ever shows at once: the staves of a section stand as far apart there as the marks
    # between them ever push them)
    return dict(natural=natural, grow=grow, texts=texts, indent=boxes[0]["x0"] - margin_pt, report=report, part=part,
                height=boxes[0]["y1"] - boxes[0]["y"], hairpins=hairpins)


def staves_of_system(sp_pt, shown=None):
    """For hairpin_room.lengths: a function that gives {staff: its top line} for a system of a part
    made of several staves of a section. shown: {first measure of a system: the staves it
    shows}; without it the system shows every staff of the part (the trial rendering)."""
    def tops(pg, system):
        found = [t for t in staff_tops_on_page(pg, sp_pt) if system[0]["y"] - 0.8 <= t <= system[0]["y1"] - 4 * sp_pt + 0.8]
        staves = (shown or {}).get(system[0]["first"]) if shown is not None else range(1, len(found) + 1)
        return dict(zip(staves or [1], found)) or {1: system[0]["y"]}
    return tops


def new_breaks(systems, plan, pdf_path, page_width_pt, margin_pt, marks, where=None, pull_back=False, planned=False, overflow=None):
    """Measures that should start a new system, with the reason for each. `where` says in which
    measures each text of the part stands (text_measures); with pull_back, text that sticks out
    a little in the last measure of a system is left to place_text.py, which moves it left.
    planned: the systems come from plan_layout.py, which has already seen to it that no cue
    passage is split (except at a mark) and that no short system is left behind; those two
    rules are then not applied here. overflow: a list that receives, for every text that sticks
    out, dict(measure, over, text, starts_system)."""
    found = {}
    start_of = {s[0]["first"] for s in systems}
    home = {b["first"]: s for s in systems for b in s}
    bare = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    for cue in ([] if planned else plan.get("cues", [])):
        ms = cue["measures"]
        homes = {i for i, s in enumerate(systems) for b in s if b["first"] in ms}
        if len(homes) > 1 and ms[0] not in start_of:
            m, note = at_mark(home[ms[0]], ms[0], marks)
            found[m] = "cue at mm. %d-%d was split between two systems%s" % (ms[0], ms[-1], note)
    for page, x0, x1, y, text in overflowing_text(pdf_path, page_width_pt - margin_pt):
        on_page = [s for s in systems if s[0]["page"] == page]
        if not on_page:
            continue
        # Which measure is it? First by what the text says: the part knows where its words stand.
        # A tempo mark lifted over other text can be nearer to the staff above than to its own.
        frag, known = bare(text), []
        for words, measures in (where or {}).items():
            w = bare(words)
            if len(w) >= 3 and len(frag) >= 3 and (frag.startswith(w) or w.startswith(frag)):
                for m in measures:
                    for s in on_page:
                        for b in s:
                            if b["first"] <= m <= b["last"] and b["x0"] - 30 <= x0 <= b["x1"] + 5:
                                known.append(((s[0]["y"] - y) if y <= s[0]["y"] else 3 * (y - s[0]["y"]), id(b), s, b))
        if known:
            _, _, s, b = min(known, key=lambda k: k[:2])
        else:                                   # then by where it is printed
            s = min(on_page, key=lambda s: abs(s[0]["y"] - y))
            under = [b for b in s if b["x0"] <= x0 + 1] or [s[0]]
            b = under[-1]
        over = x1 - (page_width_pt - margin_pt)
        if pull_back and b is s[-1] and b["first"] not in marks and over <= PULL_BACK_PT:
            continue                            # place_text.py moves it left
        if overflow is not None:
            overflow.append(dict(measure=b["first"], over=over, text=text[:40], starts_system=b["first"] in start_of))
        if b["first"] not in start_of:
            m, note = at_mark(s, b["first"], marks)
            found.setdefault(m, "'%s' ran %.0f pt past the right margin%s" % (text[:40], x1 - (page_width_pt - margin_pt), note))
        else:
            found.setdefault(-b["first"], "'%s' runs past the right margin although m. %d already starts its system" % (text[:40], b["first"]))
    for s, x, text, later in crowded_marks(pdf_path, systems):
        # the later mark starts a new system; the one that was too long gets the room of a shorter system
        boxes = [b for b in s if b["x0"] <= x + 12] or [s[0]]
        b = boxes[-1]
        if b["first"] in marks and b["first"] not in start_of:
            found.setdefault(b["first"], "'%s' reached the tempo mark '%s' at m. %d" % (text[:40], later[:20], b["first"]))
    if not found and not planned:
        found.update(rebalance(systems, set(plan.get("system_breaks", [])), marks))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("plan")
    ap.add_argument("out_dir")
    ap.add_argument("--style", required=True)
    ap.add_argument("--mscore", default=os.environ.get("MSCORE"))
    ap.add_argument("--rounds", type=int, default=20)
    ap.add_argument("--no-placement", action="store_true", help="leave all text where MuseScore puts it")
    ap.add_argument("--layout", choices=("planned", "greedy"), default="planned",
                    help="planned: systems and pages are planned beforehand, with page turns (default); "
                         "greedy: MuseScore fills them and single breaks are added where a rule is broken")
    a = ap.parse_args()
    STYLE_IN_USE["path"] = a.style
    if not a.mscore:
        raise SystemExit("say how to start MuseScore with --mscore or the MSCORE environment variable")
    plan = json.load(open(a.plan, encoding="utf-8"))
    os.makedirs(a.out_dir, exist_ok=True)
    paper.use(plan.get("paper"), make_part, sys.modules[__name__], plan_layout)
    a.style = STYLE_IN_USE["path"] = paper.style_file(a.style, plan.get("paper"), os.path.join(os.path.abspath(a.out_dir), "style"))
    base = os.path.join(os.path.abspath(a.out_dir), make_part.file_name(plan["name"]))
    xml, pdf, mpos, mscz = base + ".musicxml", base + ".pdf", base + ".mpos", base + ".mscz"
    build = os.path.join(os.path.abspath(a.out_dir), "build")
    mscx = os.path.join(build, os.path.basename(base) + ".mscx")
    page_w = make_part.PAGE_W / make_part.TENTHS_PER_INCH * 72
    margin = make_part.MARGIN_LR / make_part.TENTHS_PER_INCH * 72
    style = os.path.abspath(a.style)
    spatium = re.search(r"<Spatium>([\d.]+)</Spatium>", open(style, encoding="utf-8").read())
    sp_pt = float(spatium.group(1) if spatium else 1.75) / 25.4 * 72
    # a part on two staves: its own distances (the placement file says which), five systems to a page
    # (a part made of several staves of a section: its staves come and go, and a page is counted
    # by the staves each system shows, from the 7 systems of a part on one staff: plan_layout.py)
    score_root = make_part.read_score(a.score)
    section = make_part.own_section(score_root, plan)
    make_part.add_marks(score_root, plan)
    source_part = score_root.find("part[@id='%s']" % plan["part_id"])
    staves = make_part.staff_count(source_part)
    one_line = make_part.is_percussion(source_part) and any(st["lines"] == 1 for st in make_part.percussion_states(source_part).values())
    drawn = style_for(style, staves, os.path.join(os.path.abspath(a.out_dir), "style"), one_line, bool(section))
    per_page = plan_layout.SYSTEMS if staves < 2 or section else plan_layout.SYSTEMS_TWO_STAVES

    def lay_out(plan, hide):
        """Build the part with the breaks of this plan and let MuseScore lay it out."""
        if section and trial:                   # the top staff each system shows, for the words of the tempo (make_part.home_section_marks)
            own_staff = next(st["staff"] for st in section if st["main"])
            starts = sorted({int(m) for m in plan.get("system_breaks", [])} | {int(m) for m in plan.get("page_breaks", [])})
            tops = {}
            for first, shown in named_systems(trial["part"], trial["report"], plan).items():
                if min(shown) != own_staff:
                    last = next((s - 1 for s in starts if s > first), trial["report"]["measures"])
                    tops.update({m: min(shown) for m in range(first, last + 1)})
            plan = dict(plan, top_staff=tops)
        tree, report = make_part.make_part(a.score, plan)
        ET.indent(tree)
        with open(xml, "wb") as f:
            f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" '
                    b'"http://www.musicxml.org/dtds/partwise.dtd">\n')
            f.write(ET.tostring(tree, encoding="utf-8"))
        for o in (pdf, mpos, mscz):
            if os.path.exists(o):
                os.remove(o)
        shutil.rmtree(build, ignore_errors=True)
        os.makedirs(build)
        left_out = import_part(a.mscore, drawn, xml, mscx)     # import
        repairs = polish_mscx(mscx, hide, {int(m): v for m, v in (plan.get("stretch") or {}).items()}, numbers=score_shape.number_marks(score_shape.labels(score_root)), apart=(report.get("first_measure", 1), report.get("rests_set_apart", ())),
                              movement_gap=MOVEMENT_GAP_PT if report.get("movement_heading") else 0,
                              sections=(report.get("percussion") or {}).get("sections"),
                              name_list=(report.get("percussion") or {}).get("header_lines", ()), part_xml=xml,
                              section=report.get("section"),
                              staff_naming=(names, named_systems(tree.find("part"), report, plan), sp_pt, trial["indent"] if trial else 0.0,
                                            report.get("first_measure", 1)) if names else None)
        repairs = left_out + list(repairs)
        if hairpins_wider or room_for_text:     # room for the hairpins that came out too short, and for text
            every = {w: round(hairpins_wider.get(w, 0.0) + room_for_text.get(w, 0.0), 2) for w in {**hairpins_wider, **room_for_text}}
            wider, k = hairpin_room.widen(open(mscx, encoding="utf-8").read(), every, real_measure, report.get("first_measure", 1))
            with open(mscx, "w", encoding="utf-8") as f:
                f.write(wider)
            repairs.append("room made in %d place(s) for hairpins shorter than %g staff spaces and for text: %s" % (
                k, hairpin_room.MIN_LENGTH, ", ".join("m. %d" % m for m in sorted({m for m, _, _ in every}))))
        run_mscore(a.mscore, drawn, mscx, [pdf, mpos, mscz])    # lay out, with the house style applied again
        return tree, report, repairs, read_layout(mpos, report["measures"], report["multirests"], report.get("first_measure", 1))

    # breaks that were asked for (piece file, or found by a rule); the planner works around them
    forced = dict(systems=set(plan.get("system_breaks", [])), pages=set(plan.get("page_breaks", [])))
    limits = dict(too_wide={}, page_cap={}, crowded={}, crowded_under=CROWDED_SP * sp_pt)
    names = staff_names(plan, section)          # a section on several staves: the names of its staves, and the room they take
    if names:
        limits["names_pt"] = names["indent_pt"]
    asked = set()                               # measures whose text already asked the plan for more room
    collision_passes, collided = 0, []          # what runs into what on the finished page (page_check.py)
    room_for_text, text_passes = {}, 0          # the same for a text that needs a little more room: {(measure, 1, -1): staff spaces}
    text_passes_of, times_asked = {}, {}        # {the first measures of all systems: passes}, {measure: how often its text asked}
    hairpins_wider, hairpin_passes = {}, 0      # hairpin_room.place_of(a hairpin that came out too short): the room it gets, in staff spaces

    def give_hairpins_room(found, slack=0.0):
        """Room for the hairpins in `found` (hairpin_room.lengths) shorter than they should be (by more
        than `slack`), and the planner told that their measures are wider. Returns the measures."""
        cols, given = hairpin_room.columns(trial["part"]), {}
        for h in found:
            if h["length"] < hairpin_room.least(h) - slack:
                where = hairpin_room.place_of(h, cols)
                given[where] = max(given.get(where, 0.0), (hairpin_room.least(h) + hairpin_room.AIM - h["length"]) / hairpin_room.share_of(h, cols))
        for where, spaces in given.items():
            hairpins_wider[where] = round(hairpins_wider.get(where, 0.0) + spaces, 2)
            if where[0] in trial["natural"]:
                trial["natural"][where[0]] += spaces * sp_pt
        return sorted({m for m, _, _ in given})

    def give_text_room(systems, measure, points):
        """Room before the barline of a measure that stands by itself (not inside a multi-measure
        rest, whose width is another matter). True when it was given."""
        if not any(b["first"] == b["last"] == measure for s in systems for b in s) or not 0 < points <= TEXT_ROOM_MAX:
            return False
        room_for_text[(measure, 1, -1)] = round(room_for_text.get((measure, 1, -1), 0.0) + points / sp_pt, 2)
        trial["natural"][measure] = trial["natural"].get(measure, 0.0) + points
        return True
    asked_for = {}                              # measure -> the text that asked, while the room is still held for it
    trial, rests_divided = None, []
    if a.layout == "planned":
        for again in range(REST_PASSES, -1, -1):
            try:
                trial = natural_widths(a.score, plan, drawn, a.mscore, os.path.join(os.path.abspath(a.out_dir), "trial"), page_w, margin)
                break
            except RestsDiffer as e:
                # something in the score ends the rest there that no rule here knows of. A part with one rest
                # printed as two can be played from; a part that is not made cannot.
                if not (again and e.at):
                    raise
                plan["rest_breaks"] = sorted(set(plan.get("rest_breaks", [])) | set(e.at))
                rests_divided += e.at
                print("MuseScore ends a multi-measure rest before m. %s, the plan does not: the rest is printed in two" % ", ".join(map(str, e.at)))
        shutil.rmtree(os.path.join(os.path.abspath(a.out_dir), "trial"), ignore_errors=True)
        if trial is None:
            print("the trial rendering did not come out as one system: laying out without a plan (--layout greedy)")
        else:
            short = give_hairpins_room(trial["hairpins"])
            if short:
                print("hairpins shorter than %g staff spaces at their natural width: room made in mm. %s" % (hairpin_room.MIN_LENGTH, ", ".join(map(str, short))))
        if trial is not None and section:
            # What a further staff of a system counts on a page, in systems on one staff: measured
            # on the trial rendering, where every staff of the section stands in one system, as
            # far from its neighbour as the marks between them ever push it. Never less than the
            # bare distances give (plan_layout.STAFF_EXTRA).
            shown = len({st for u in plan_layout.build_units(trial["part"], trial["report"]) for st in u.get("staves", ())})
            if shown > 1:
                per_staff = (trial["height"] / sp_pt - 4.0) / (shown - 1)
                limits["staff_extra"] = round(min(1.2, max(plan_layout.STAFF_EXTRA, per_staff / plan_layout.SYSTEM_SP)), 2)
                print("a further staff of a system counts %.2f of a system (the staves stand %.1f staff spaces from line to line at their widest)"
                      % (limits["staff_extra"], per_staff - 4.0))

    def plan_now():
        """The cheapest plan under the breaks asked for and what the renderings have taught so far."""
        return plan_layout.plan(plan_layout.build_units(trial["part"], trial["report"]), trial["natural"], page_w - 2 * margin, sp_pt,
                                trial["indent"], set(trial["report"]["marks"]), [c["measures"] for c in plan.get("cues", [])], trial["texts"],
                                forced["systems"], forced["pages"], limits, systems_per_page=per_page, letters=trial["report"]["letters"],
                                grow=trial["grow"],
                                # full_pages: a page one system short only where nothing else is possible
                                weights=dict(six_first=1e5, six_later=1e5, six_even=1e5, turn_page=1e5) if plan.get("full_pages") else None,
                                odd_only=plan.get("page_turns") in ODD_PAGES)

    def rest_room_helps(off, report, starts):
        """Of the first measures in `off` (measure: staff spaces outside the staff), those whose rest
        comes back by a staff space or more when the measure is widened by REST_ROOM, tried in a
        copy of the laid-out part; none if the copy's systems are not the same."""
        work_dir = os.path.join(build, "rest_room")
        os.makedirs(work_dir, exist_ok=True)
        text, put = set_stretch(open(mscx, encoding="utf-8").read(), {m: REST_ROOM for m in off})
        copy = os.path.join(work_dir, "copy.mscx")
        open(copy, "w", encoding="utf-8").write(text)
        cpdf, cmpos = os.path.join(work_dir, "copy.pdf"), os.path.join(work_dir, "copy.mpos")
        run_mscore(a.mscore, drawn, copy, [cpdf, cmpos])
        systems = read_layout(cmpos, report["measures"], report["multirests"], report.get("first_measure", 1))
        if [s[0]["first"] for s in systems] != starts:
            shutil.rmtree(work_dir, ignore_errors=True)
            return []
        now = rests_off_staff(cpdf, systems, set(off))
        shutil.rmtree(work_dir, ignore_errors=True)
        return sorted(m for m in put if now.get(m, 0.0) <= off[m] - 1.0)

    same_plan = lambda a, b: a is not None and b is not None and all(a[k] == b[k] for k in ("system_starts", "page_starts", "widen"))

    def settle_planned(plan, log):
        """Plan all breaks, render, and plan again with what the page shows, until nothing changes."""
        units = plan_layout.build_units(trial["part"], trial["report"])
        marks = set(trial["report"]["marks"])
        cues = [c["measures"] for c in plan.get("cues", [])]
        # a break asked for inside a cue passage goes to where the cue begins, unless a mark stands there
        whole_cue = lambda m: m if m in marks else next((ms[0] for ms in cues if m in ms[1:]), m)
        for m in sorted(forced["systems"]):
            forced["systems"].discard(m)
            forced["systems"].add(whole_cue(m))
        unresolved, hide, lay = [], set(), None
        for_text, given_back, again = {}, set(), {}     # breaks made for a text alone; those taken back; how often a text may ask for more room
        rest_room, rest_tried = {}, set()       # first measures widened so that the rest under the cue stays on the staff
        cue_measures = {m for c in plan.get("cues", []) for m in c["measures"]}
        for rnd in range(1, a.rounds + 1):
            lay = plan_now()
            if lay is None:
                raise SystemExit("no layout satisfies the breaks that were asked for: %s" % sorted(forced["systems"] | forced["pages"]))
            # rests that have to be wider so that the text over them has room, as MuseScore's measure stretch
            stretch = {m: round(min(MAX_STRETCH, 1.0 + e / trial["grow"][m]), 2) for m, e in lay["widen"].items() if trial["grow"].get(m, 0.0) > 1.0}
            for m, v in rest_room.items():
                if m in lay["system_starts"] or m == 1:
                    stretch[m] = max(stretch.get(m, 1.0), v)
            work = dict(plan, system_breaks=sorted(lay["system_starts"]), page_breaks=sorted(lay["page_starts"]), stretch=stretch)
            want = [x["first"] for x in lay["systems"]]
            print("round %d: plan %s  %s" % (rnd, lay["pages"], " ".join("%d-%d" % (x["first"], x["last"]) for x in lay["systems"])))
            hide = {m for m in want if m in trial["report"]["letters"]}     # no measure number where a letter starts the system
            tree, report, repairs, systems = lay_out(work, hide)
            got = [s[0]["first"] for s in systems]
            if got != want:                     # MuseScore did not keep a planned system whole
                split = next(((x, [g for g in got if x["first"] < g <= x["last"]]) for x in lay["systems"]
                              if any(x["first"] < g <= x["last"] for g in got)), None)
                if split is None or rnd == a.rounds:
                    unresolved.append("the systems on the page are not the planned ones: %s" % got)
                    break
                x, moved = split
                limits["too_wide"][x["first"]] = max(u["first"] for u in units if u["first"] < moved[0])
                log.append(dict(round=rnd, measure=moved[0], reason="mm. %d-%d did not fit on one system (MuseScore moved m. %d on): planned again"
                                                                     % (x["first"], x["last"], moved[0])))
                print("round %d: mm. %d-%d did not fit on one system; planned again" % (rnd, x["first"], x["last"]))
                continue
            # a rest under a cue that MuseScore put outside the staff at the start of a system: try the
            # measure wider in a copy, and keep the width where the rest comes back to the staff
            off = {m: v for m, v in rests_off_staff(pdf, systems, cue_measures).items() if m not in rest_tried}
            if off:
                rest_tried.update(off)
                better = rest_room_helps(off, report, got)
                if better:
                    rest_room.update({m: REST_ROOM for m in better})
                    entry = dict(round=rnd, measure=min(better), reason="the rest under the cue stood outside the staff at the start of a system in %s: "
                                                                        "that measure widened (x %s)" % (", ".join("m. %d" % m for m in better), REST_ROOM))
                    if entry not in log:            # the part can be settled again from the start (a page that held fewer systems)
                        log.append(entry)
                    print("round %d: rest under the cue outside the staff in %s; measure widened" % (rnd, ", ".join("m. %d" % m for m in better)))
                    continue
            # (whether each page holds its systems is looked at after the text is placed: that changes their height)
            sticking = []
            found = new_breaks(systems, work, pdf, page_w, margin, set(report["marks"]), text_measures(tree), not a.no_placement,
                               planned=True, overflow=sticking)
            # Text that runs past the margin: first ask the plan for more room behind it (more music
            # after it in its system, or a system that starts there); a break only if that did not help.
            more = [d for d in sticking if not d["starts_system"] and (d["measure"] not in asked or again.get(d["measure"], 0) > 0)]
            if more and rnd < a.rounds:
                for d in more:
                    asked.add(d["measure"])
                    again[d["measure"]] = again.get(d["measure"], 1) - 1
                    asked_for[d["measure"]] = d["text"]
                    limits.setdefault("text_wider", {})[d["measure"]] = limits.get("text_wider", {}).get(d["measure"], 0.0) + d["over"] + 12.0
                    log.append(dict(round=rnd, measure=d["measure"], reason="'%s' ran %.0f pt past the right margin: planned again with more room for it"
                                                                             % (d["text"], d["over"])))
                    print("round %d: '%s' (m. %d) ran %.0f pt past the right margin; planned again" % (rnd, d["text"], d["measure"], d["over"]))
                continue
            want_hidden = {s[0]["first"] for s in systems if s[0]["first"] in report["letters"]}
            if not found and want_hidden != hide:
                hide = want_hidden
                log.append(dict(round=rnd, measure=None, reason="measure numbers hidden at rehearsal letters: %s" % sorted(hide)))
                continue
            hide = want_hidden if not found else hide
            unresolved = [why for m, why in found.items() if m < 0 or m in given_back]
            add = {}
            for m, reason in found.items():
                if m in given_back:
                    continue
                m = whole_cue(m) if m > 0 else m
                if m > 0 and m not in forced["systems"] and m not in forced["pages"]:
                    add.setdefault(m, reason)
            if not add:
                break
            first = min(add)                    # one at a time: the plan changes around it
            forced["systems"].add(first)
            # the text gets a system that starts near it: the room asked for it before is not needed
            # any more (it would stay as one very wide measure at the end of the system before)
            for m, text in list(asked_for.items()):
                if add[first].startswith("'%s' ran" % text[:40]):
                    for_text[first] = (m, text, limits.get("text_wider", {}).get(m, 0.0))
                    limits.get("text_wider", {}).pop(m, None)
                    del asked_for[m]
            log.append(dict(round=rnd, measure=first, reason=add[first]))
            print("round %d: new system at m. %d (%s); planned again" % (rnd, first, add[first]))
            # Two breaks close together, the first of them only there for a text (a "Cedez" in the last
            # measure before a long tempo mark), leave a system of one or two measures between them.
            # The first is given back, and its text gets the room it asked for, and more if that is
            # not enough, at the end of the system before.
            index = {u["first"]: i for i, u in enumerate(units)}
            before = max((m for m in forced["systems"] if m < first), default=None)
            if before in for_text and first in index and before in index and index[first] - index[before] <= 2 \
                    and not any(u["kind"] == "rest" and u["last"] - u["first"] > 1 for u in units[index[before]:index[first]]):
                m, text, points = for_text.pop(before)
                forced["systems"].discard(before)
                given_back.add(before)
                asked_for[m], again[m] = text, 3
                limits.setdefault("text_wider", {})[m] = points + 12.0
                log.append(dict(round=rnd, measure=before, reason="break given back: with the one at m. %d it left a system of %d measure(s); '%s' gets room at the end "
                                                                  "of the system before" % (first, index[first] - index[before], text)))
                print("round %d: break at m. %d given back (it left a system of %d measure(s))" % (rnd, before, index[first] - index[before]))
        else:
            print("stopped after %d rounds with the plan still changing" % a.rounds)
        plan["system_breaks"], plan["page_breaks"], plan["stretch"] = work["system_breaks"], work["page_breaks"], work["stretch"]
        return dict(systems=systems, report=report, repairs=repairs, unresolved=unresolved, rounds=rnd, planned=lay)

    def settle(plan, log):
        """Render, add one break where a rule is broken, and repeat until a round adds none."""
        if trial is not None:
            return settle_planned(plan, log)
        unresolved, hide = [], set()
        for rnd in range(1, a.rounds + 1):
            tree, report, repairs, systems = lay_out(plan, hide)
            found = new_breaks(systems, plan, pdf, page_w, margin, set(report["marks"]), text_measures(tree), not a.no_placement)
            # no measure number on a system that starts with a rehearsal letter (applied next round)
            want_hidden = {s[0]["first"] for s in systems if s[0]["first"] in report["letters"]}
            if not found and want_hidden != hide:
                hide = want_hidden
                log.append(dict(round=rnd, measure=None, reason="measure numbers hidden at rehearsal letters: %s" % sorted(hide)))
                continue
            hide = want_hidden if not found else hide
            unresolved = [why for m, why in found.items() if m < 0]
            add = {m: why for m, why in found.items() if m > 0 and m not in plan.get("system_breaks", [])}
            if add:                                 # one break moves everything after it: fix the earliest, then look again
                first = min(add)
                add = {first: add[first]}
            for m, why in sorted(add.items()):
                log.append(dict(round=rnd, measure=m, reason=why))
                print("round %d: new system at m. %d (%s)" % (rnd, m, why))
            if not add:
                break
            plan["system_breaks"] = sorted(set(plan.get("system_breaks", [])) | set(add))
        else:
            print("stopped after %d rounds with breaks still being added" % a.rounds)
        return dict(systems=systems, report=report, repairs=repairs, unresolved=unresolved, rounds=rnd)

    log, passes, page_passes, crowd_passes = [], 0, 0, 0
    crowded_kept = {}                           # pages that stayed crowded: the plan found nothing cheaper
    while True:
        state = settle(plan, log)
        # A break added early can be made pointless by a later one and leave a system of one or two
        # measures in the middle of the part. Try the layout without the break on either side of it.
        thin = lambda st: [] if trial is not None else [i for i, s in enumerate(st["systems"][:-1]) if len(s) <= 2]
        rejected, stale = set(), False
        while thin(state):
            i = thin(state)[0]
            around = [m for m in (state["systems"][i + 1][0]["first"], state["systems"][i][0]["first"])
                      if m in plan.get("system_breaks", []) and m not in rejected]
            if not around:
                break
            without, trial_log = dict(plan, system_breaks=[m for m in plan["system_breaks"] if m != around[0]]), []
            attempt = settle(without, trial_log)
            if len(thin(attempt)) < len(thin(state)) and not attempt["unresolved"]:
                was = "%d-%d" % (state["systems"][i][0]["first"], state["systems"][i][-1]["last"])
                log.append(dict(round=None, measure=around[0], reason="break removed again: it left system %s with %d measure(s)" % (was, len(state["systems"][i]))))
                log.extend(trial_log)
                print("break at m. %d removed again (system %s was left with %d measure(s))" % (around[0], was, len(state["systems"][i])))
                plan["system_breaks"], state, stale = without["system_breaks"], attempt, False
            else:
                rejected.add(around[0])
                stale = True
        if stale:                                   # the files on disk are those of a rejected attempt
            state = settle(plan, [])
        systems, report, repairs, unresolved, rnd = (state[k] for k in ("systems", "report", "repairs", "unresolved", "rounds"))
        placed, names_set, line_texts = None, None, []
        slurs_raised, slur_edges, slurs_touching, numbers = [], [], [], 0
        ties_moved, ties_touching = [], []
        if not a.no_placement:
            imported = open(mscx, encoding="utf-8").read()
            # texts over a rest that have a line behind them ("rit. - - -") are placed by lines_with_the_tempo, not by place_text.py
            with_line = [(ln["measure"], ln["words"]) for ln in tempo_words_with_lines(imported, report.get("first_measure", 1))]
            for o in report["text_over_rests"]:
                if (o["rest_start"], " ".join(o["text"].split())) in with_line:
                    with_line.remove((o["rest_start"], " ".join(o["text"].split())))
                    line_texts.append(o)
            was = [(s[0]["page"], s[0]["first"]) for s in systems]
            if staves > 1 and not section:          # the number of a tuplet beamed across the staves: by its beam (tuplet_numbers.py)
                imported, numbers, numbers_left = tuplet_numbers.by_the_beam(imported, a.mscore, drawn, os.path.join(build, "numbers"), svg_shapes, span_at)
                if numbers:
                    print("tuplet numbers set under the beam between the staves: %d" % numbers)
                unresolved.extend(numbers_left)
            # slurs over notes beamed across the staves (SLUR_CLEAR); in every part, slurs through the number of a tuplet or a rest
            imported, slurs_raised, slur_edges, slurs_touching = raise_slurs(imported, a.mscore, drawn, os.path.join(build, "slurs"),
                                                                             report.get("first_measure", 1), staves=1 if section else staves)
            if slurs_raised:
                print("slurs raised over what they ran into: %s" % ", ".join("m. %d" % m for m, _ in slurs_raised))
            imported, ties_moved, ties_touching = raise_ties(imported, a.mscore, drawn, os.path.join(build, "ties"), report.get("first_measure", 1))
            if ties_moved:
                print("ties moved off the notes of another voice: %s" % ", ".join("m. %d (%g)" % t for t in ties_moved))

            def render(text):
                with open(mscx, "w", encoding="utf-8") as f:
                    f.write(text)
                for o in (pdf, mpos, mscz):
                    os.remove(o)
                run_mscore(a.mscore, drawn, mscx, [pdf, mpos, mscz])
                return pdf, read_layout(mpos, report["measures"], report["multirests"], report.get("first_measure", 1))

            try:
                if section:                         # (place_text.py reads a page whose systems all show the same staves)
                    if names and trial:
                        named = named_systems(trial["part"], trial["report"], systems=systems)
                        if named:
                            imported, systems, names_set = set_staff_names(imported, render, systems, names, named, sp_pt, trial["indent"] if trial else 0.0,
                                                                         report.get("first_measure", 1), pdf)
                            print("names of staves: %d written, the furthest %s pt from its place%s" % (
                                names_set["written"], names_set["off_by_pt"], "; not found: " + "; ".join(names_set["not_found"]) if names_set["not_found"] else ""))
                            if names_set["not_found"] or (names_set["off_by_pt"] or 0) > 1.5:
                                unresolved.append("names of staves at the start of a system: %s" % (
                                    "not found on the page: " + "; ".join(names_set["not_found"]) if names_set["not_found"]
                                    else "one stands %.1f pt from its place" % names_set["off_by_pt"]))
                    # its staves come and go from system to system: place_text.py reads it as a part
                    # on one staff, every staff a system shows being a system of its own
                    if not trial:
                        raise ValueError("a part made of several staves of a section, laid out without a plan: its text stands where MuseScore puts it")
                    view_of, to_view = section_view(trial["part"], trial["report"], next(st["staff"] for st in section if st["main"]), sp_pt)
                    view = view_of(systems)
                    to_view(pdf, systems)               # (raises ValueError here, before anything is changed, if the page cannot be read so)
                    in_view = []                        # the staves of the last rendering, in the order place_text.py counts them

                    def render_view(t):
                        made, real = render(t)
                        seen = to_view(made, real)
                        in_view[:] = [(s[0]["first"] % place_text.VIEW_STEP, s[0]["first"] // place_text.VIEW_STEP + 1, s[0]["page"]) for s in seen]
                        return made, seen
                    text, _, placed = place_text.place(imported, render_view, style, make_part.CUE_LABEL_SIZE, over_rests=[], right_edge=page_w - margin,
                                                       edge_tolerance=RIGHT_TOLERANCE_PT, slurs=(), first_measure=report.get("first_measure", 1), view=view)
                    placed = out_of_view(placed, in_view)
                    systems = read_layout(mpos, report["measures"], report["multirests"], report.get("first_measure", 1))
                else:
                    text, systems, placed = place_text.place(imported, render, style, make_part.CUE_LABEL_SIZE,
                                                             over_rests=[o for o in report["text_over_rests"] if o not in line_texts],
                                                             right_edge=page_w - margin, edge_tolerance=RIGHT_TOLERANCE_PT, slurs=slur_edges,
                                                             inside=hairpin_room.inside_a_note(trial["part"]) if trial is not None and staves < 2 else (),
                                                             first_measure=report.get("first_measure", 1))
            except ValueError as e:                 # nothing was changed: the files are those of the last round
                placed = dict(skipped=str(e))
                print("text placement skipped:", e)
                if slurs_raised or ties_moved or numbers:
                    systems = render(imported)[1]
            else:
                now = [(s[0]["page"], s[0]["first"]) for s in systems]
                if [m for _, m in now] != [m for _, m in was]:
                    placed["warning"] = "the systems changed while the text was placed"
                elif now != was:
                    placed["pages_changed"] = "moving the text changed how many systems fit on a page"
                print("text placement: %d round(s), %s" % (placed["rounds"], "settled" if placed["settled"] else "NOT settled"))
                for line in placed["left_alone"]:
                    print("  left alone:", line)
        page_layout = names_note = None
        if placed and "skipped" not in placed:
            high = re.search(r'<tempoPosAbove[^>]*y="(-?[\d.]+)"', open(style, encoding="utf-8").read())
            text, systems, raised, lacking = lines_with_the_tempo(text, render, systems, pdf, sp_pt, report.get("first_measure", 1), abs(float(high.group(1))) if high else 4.5,
                                                                  over_rests=line_texts)
            placed["texts_pressed_over_a_rest"] = list(placed.get("texts_pressed_over_a_rest", [])) + lacking
            for o in line_texts:
                if not any(x["text"] == " ".join(o["text"].split()) and x["measure"] == o["measure"] and "into_the_rest" in x for x in raised):
                    placed["left_alone"].append("'%s' of m. %d stands at the beginning of the rest that starts at m. %d" % (o["text"], o["measure"], o["rest_start"]))
            if raised:
                placed["words_with_lines_raised"] = raised
                print("words of the tempo with a line behind them, on the line of the tempo marks: %s" % ", ".join(
                    "'%s' (m. %d) by %.1f staff spaces" % (x["text"], x["measure"], x["raised"]) for x in raised))
        base = None if a.no_placement else text if placed and "skipped" not in placed else imported
        if base is not None:
            base, systems, name_moved = name_clear_of_the_title(base, render, systems, pdf, sp_pt)
            if name_moved:
                text = base
                if placed is not None:
                    placed["name_moved"] = name_moved
                print("part name in the upper left corner, and the title %.0f points lower, clear of it" % name_moved["title_lower"] if "title_lower" in name_moved else
                      "part name moved up and to the left, %.0f points from the title (it was %.0f)" % (name_moved["gap"], name_moved["gap_before"]))
        pcr = report.get("percussion")
        if base is not None and pcr and len({k["lines"] for k in pcr.get("sections") or []}) > 1:
            base, systems, clefs_moved = clefs_beside_their_staff(base, render, systems, pdf, sp_pt, pcr["sections"], report.get("first_measure", 1))
            if clefs_moved:
                text = base
                print("clefs set beside the five lines they are for: m. %s" % ", ".join(map(str, clefs_moved)))
        if base is not None and pcr and (pcr["names"] or pcr["changes"]):
            ev = make_part.structure_of(score_root)
            wanted = [(m, t) for m, t in pcr["names"] + pcr["changes"] if m in ev["rehearsal"] and m not in ev["tempo"]]
            base, systems, names_note = names_after_letters(base, render, systems, pdf, sp_pt, wanted, ev["rehearsal"])
            if names_note:
                print("names after their letters: %d, %d round(s), %s" % (len(names_note["names"]), names_note["rounds"], "settled" if names_note["settled"] else "NOT settled"))
        if base is not None and (plan.get("balance") or plan.get("footnotes")):
            border = re.search(r"<staffLowerBorder>([\d.]+)</staffLowerBorder>", open(style, encoding="utf-8").read())
            _, systems, page_layout = finish_pages(base, render, systems, pdf, sp_pt, float(border.group(1)) if border else 7.0,
                                                   plan.get("footnotes", []), bool(plan.get("balance")), report.get("first_measure", 1),
                                                   stand.foot_of(systems, open(style, encoding="utf-8").read(), per_page))
            if page_layout:
                print("pages:", "given up: " + page_layout["given_up"] if "given_up" in page_layout else
                      "%d round(s)%s%s" % (page_layout["rounds"], ", room between systems evened out" if plan.get("balance") else "",
                                           ", %d footnote(s)" % len(plan.get("footnotes", [])) if plan.get("footnotes") else ""))
        if placed and "skipped" not in placed:  # what still sticks out after the text was placed
            still = ["'%s' still ends %.0f pt past the right margin" % (t[:40], x1 - (page_w - margin))
                     for _, x0, x1, y, t in overflowing_text(pdf, page_w - margin)]
            unresolved = [u for u in unresolved if "runs past the right margin" not in u] + still
            # A little room helps where a text ends past the margin (the column it stands on moves
            # left when its measure is wider), and where a tempo mark runs into the letter and the
            # tempo mark of the next measure, so that the two read as one.
            arrangement = tuple(s[0]["first"] for s in systems)     # counted anew when the systems have become others
            if trial is not None and text_passes < 3 * TEXT_ROOM_PASSES and text_passes_of.get(arrangement, 0) < TEXT_ROOM_PASSES:
                asks = []
                for pg_, x0, x1, y, t in overflowing_text(pdf, page_w - margin):
                    near = [s for s in systems if s[0]["page"] == pg_]
                    s = min(near, key=lambda s: max(s[0]["y"] - y, y - s[0]["y1"], 0)) if near else None
                    if s:
                        b = ([b for b in s if b["x0"] <= x0 + 2] or [s[0]])[-1]
                        asks.append((b["first"], x1 - (page_w - margin) + 3, "'%s' ends past the right margin" % t[:40]))
                for m, points in placed.get("letters_pressed_by_the_tempo_mark_before", []):
                    asks.append((m - 1, points + 1, "the tempo mark before it runs into the letter and the tempo mark of m. %d" % m))
                # a tempo mark that still runs into the one after it ("Fast" with its metronome mark over
                # a whole note, "molto rit." over the next measure): the plan's room was not enough
                for s in systems:
                    here = [(b["x0"] + t["offset"], t, b) for b in s for t in trial["texts"] if t["tempo"] and b["first"] == t["measure"]]
                    for (xa, ta, ba), (xb, tb, _) in zip(sorted(here, key=lambda h: h[0]), sorted(here, key=lambda h: h[0])[1:]):
                        lack = xa + ta["width"] + 4 - xb
                        if ta["measure"] != tb["measure"] and 1 < lack <= TEXT_ROOM_MAX:
                            asks.append((ba["first"], lack + 2, "the tempo mark '%s' runs into '%s'" % (ta["text"], tb["text"])))
                # a system is as wide as the page: of the room one measure is given, its neighbours
                # take a share away again; so what asks a second time asks for more than it lacks
                asks = [(m, points * (1 + 0.75 * times_asked.get(m, 0)), why) for m, points, why in asks]
                asks = [ask for ask in asks if give_text_room(systems, ask[0], ask[1])]
                for m, _, _ in asks:
                    times_asked[m] = times_asked.get(m, 0) + 1
                # a long tempo mark over a multi-measure rest, a line higher because the next one is
                # too near: the rest gets longer (the planner knows how)
                for m, points in placed.get("tempo_marks_over_the_next", []):
                    first = next((b["first"] for s in systems for b in s if b["first"] <= m <= b["last"]), None)
                    if first is not None and 0 < points <= TEXT_ROOM_MAX:
                        limits.setdefault("text_wider", {})[first] = limits.get("text_wider", {}).get(first, 0.0) + points + 6
                        asks.append((first, points, "the tempo mark of m. %d stands over the next one" % m))
                # two texts over one rest ("Un peu à l'aise ..." and "rit.") that have no gap between them
                for m, points in placed.get("texts_pressed_over_a_rest", []):
                    if 0 < points <= TEXT_ROOM_MAX and trial is not None:
                        limits.setdefault("text_wider", {})[m] = limits.get("text_wider", {}).get(m, 0.0) + points + 6
                        asks.append((m, points, "two texts over the rest of m. %d stand right against each other" % m))
                if asks:
                    text_passes += 1
                    text_passes_of[arrangement] = text_passes_of.get(arrangement, 0) + 1
                    for m, points, why in asks:
                        log.append(dict(round=None, measure=m, reason="%s: %.0f pt more room in that measure" % (why, points)))
                        print("m. %d: %s; %.0f pt more room" % (m, why, points))
                    continue
        # A rehearsal letter that found no room at its own height nor under the tempo mark that
        # reaches it starts a new system; then everything is laid out again.
        starts = {s[0]["first"] for s in systems}
        homeless = [m for m in (placed or {}).get("letters_left_above_tempo_marks", [])
                    if m not in starts and m not in plan.get("system_breaks", [])]
        if homeless and passes < LETTER_PASSES:
            passes += 1
            m = homeless[0]
            if trial is not None and m not in limits.setdefault("letter_clear", set()):
                # planned systems: first ask the plan to keep the letter clear of the tempo mark
                # (wider rests under the mark, or a system that starts at the letter); a break only
                # if that changes nothing (the letter was lifted by notes, not by a tempo mark) or fails
                limits["letter_clear"].add(m)
                if not same_plan(plan_now(), state.get("planned")):
                    log.append(dict(round=None, measure=m, reason="the rehearsal letter found no room beside or under the tempo mark before it: planned again with the letter clear of it"))
                    print("m. %d: the rehearsal letter found no room beside or under the tempo mark before it; planned again" % m)
                    continue
            forced["systems"].add(m)
            plan["system_breaks"] = sorted(set(plan.get("system_breaks", [])) | {m})
            log.append(dict(round=None, measure=m, reason="the rehearsal letter found no room beside or under the tempo mark before it"))
            print("new system at m. %d (the rehearsal letter found no room beside or under the tempo mark before it)" % m)
            continue
        # A page that does not hold the systems planned for it (seen only now: placing the text
        # changes how tall the systems are): the plan is made again with that page smaller.
        lay = state.get("planned")
        if lay is not None and [s[0]["first"] for s in systems] == [x["first"] for x in lay["systems"]]:
            got_pages, want_pages = [s[0]["page"] for s in systems], [x["page"] for x in lay["systems"]]
            if got_pages != want_pages and page_passes < (SECTION_PAGE_PASSES if section else PAGE_PASSES):
                k = next(k for k in range(len(want_pages)) if got_pages[k] != want_pages[k])
                page = want_pages[k]
                # (what the systems that stayed count: one each, or more for a system that shows several staves of a section)
                held = [x for x, g, wp in zip(lay["systems"], got_pages, want_pages) if wp == page and g == page]
                # A part made of several staves of a section: the page was counted with a guess of
                # what a further staff takes. Where the page that came out too full shows such
                # staves, the guess is raised until the system MuseScore moved on no longer fits
                # (for every page: the staves stand alike everywhere); page 1, which also holds
                # the title, and a page of systems on one staff are counted as before.
                more = sum(len(x.get("staves") or [1]) - 1 for x in held + [lay["systems"][k]])
                full = per_page + plan_layout.PAGE_SLACK
                was = limits.get("staff_extra", plan_layout.STAFF_EXTRA)
                if section and page > 1 and more and (full - len(held) - 1) / more + 0.02 > was:
                    limits["staff_extra"] = round((full - len(held) - 1) / more + 0.02, 2)
                    print("page %d: a further staff of a system counts %.2f of a system, not %.2f" % (page, limits["staff_extra"], was))
                else:
                    limits["page_cap"][page] = sum(x.get("counts", 1) for x in held)
                page_passes += 1
                log.append(dict(round=None, measure=lay["systems"][k]["first"], reason="page %d holds %d systems, not %d: planned again"
                                                                                       % (page, len(held), want_pages.count(page))))
                print("page %d holds %d systems, not %d; planned again" % (page, len(held), want_pages.count(page)))
                continue
            if got_pages != want_pages:
                unresolved.append("the pages do not hold the systems that were planned for them: %s, planned %s"
                                  % ([got_pages.count(q) for q in sorted(set(got_pages))], lay["pages"]))
        # Hairpins that are still too short on the finished page (one that begins later than in the
        # trial rendering, clear of the dynamic or word before it): a little more room for them.
        if trial is not None:
            shown = named_systems(trial["part"], trial["report"], systems=systems) if section else None
            own_staff = next((st["staff"] for st in section if st["main"]), 1) if section else 1
            if section:
                shown = {s[0]["first"]: shown.get(s[0]["first"], [own_staff]) for s in systems}
            hairpins_now = hairpin_room.lengths(pdf, systems, trial["part"], sp_pt, staves_of_system(sp_pt, shown) if section else None)
            if hairpin_passes < HAIRPIN_PASSES and any(h["length"] < hairpin_room.least(h) - 0.1 for h in hairpins_now):
                hairpin_passes += 1
                short = give_hairpins_room(hairpins_now, 0.1)
                log.append(dict(round=None, measure=short[0], reason="hairpins shorter than %g staff spaces on the page in mm. %s: more room for them"
                                                                     % (hairpin_room.MIN_LENGTH, ", ".join(map(str, short)))))
                print("hairpins still too short in mm. %s; more room for them" % ", ".join(map(str, short)))
                continue
        # What still runs into something on the finished page. Two of the cases need only a little
        # room: a word (or a dynamic) that reaches into the hairpin after it, which then begins
        # later, and a rest with the accidental of the next note on it.
        if not a.no_placement:
            svg = page_check.pages(a.mscore, mscz, os.path.join(build, "svg"))
            collided = page_check.collisions(svg, systems, sp_pt)
            asks = {}
            if trial is not None and collision_passes < COLLISION_PASSES:
                cols = hairpin_room.columns(trial["part"])
                for c in collided:
                    where = points = None
                    if "HairpinSegment" in c["kinds"] and set(c["kinds"]) & {"Expression", "StaffText", "Dynamic"}:
                        pin = next(b for k, b in c["boxes"] if k == "HairpinSegment")
                        word = next((b for k, b in c["boxes"] if k != "HairpinSegment"))
                        h = next((h for h in hairpins_now if h["page"] == c["page"] and abs(h["x0"] - pin[0]) < 1 and pin[1] - 2 < h["y"] < pin[3] + 2), None)
                        if h is None:           # one that the end of the system cuts in two: the only one its measure begins and does not end
                            first, last = next(((b["first"], s[-1]["last"]) for s in systems for b in s if s[0]["page"] == c["page"]
                                                and b["x0"] - 1 <= pin[0] < b["x1"] and s[0]["y"] - 9 * sp_pt < pin[1] < s[0]["y1"] + 12 * sp_pt), (None, None))
                            cut = [x for x in hairpin_room.in_part(trial["part"]) if x["measure"] == first and x["end_measure"] > last]
                            h = cut[0] if len(cut) == 1 and not section else None
                        if h and word[0] < pin[0] < word[2]:
                            where, points = hairpin_room.start_of(h, cols), word[2] - pin[0] + 0.5 * sp_pt
                    elif c["kinds"] == ["Accidental", "Rest"]:
                        system, box = next(((s, b) for s in systems for b in s if b["first"] == b["last"] == c["measure"]), (None, None))
                        own = shown[system[0]["first"]] if section and system else [1]
                        if len(own) > 1:                # (several staves: which of them it is on is not read)
                            box = None
                        sign = next(b for k, b in c["boxes"] if k == "Accidental")
                        if box:
                            n, count = page_check.column_of(svg[c["page"] - 1], box, sign[2] - 0.2 * sp_pt, sign[1], sp_pt)
                            if n is not None and count == len(cols.get((c["measure"], own[0]), [])):
                                where, points = (c["measure"], own[0], n), (c["deep"] + 0.3) * sp_pt
                    elif set(c["kinds"]) <= {"Dynamic", "Expression"}:
                        # two marks of notes that stand close to each other: the later note moves on
                        first, later = sorted((b for _, b in c["boxes"]), key=lambda b: b[0])
                        system, box = next(((s, b) for s in systems for b in s if b["first"] == b["last"] == c["measure"]), (None, None))
                        own = shown[system[0]["first"]] if section and system else [1]
                        if box and len(own) == 1 and later[0] - first[0] > 0.8 * sp_pt:
                            centred = c["kinds"] == ["Dynamic", "Dynamic"]
                            n, count = page_check.column_of(svg[c["page"] - 1], box, (later[0] + later[2]) / 2 - 0.6 * sp_pt if centred else later[0],
                                                            later[1], sp_pt, nearest=True)
                            if count == len(cols.get((c["measure"], own[0]), [])):
                                need = first[2] - later[0] + 0.5 * sp_pt
                                # (both on one note, the second inside it: the note itself gets longer)
                                where, points = ((c["measure"], own[0], n), need) if n else ((c["measure"], own[0], -1), 3 * need)
                    if where and 0 < points <= TEXT_ROOM_MAX and any(b["first"] == b["last"] == where[0] for s in systems for b in s):
                        if points > asks.get(where, (0, ""))[0]:
                            asks[where] = (points, page_check.told([c])[0])
                # a word that ends where the hairpin after it begins: a little more room before the hairpin
                for c in page_check.words_against_hairpins(svg, systems, sp_pt):
                    h = next((h for h in hairpins_now if h["page"] == c["page"] and abs(h["x0"] - c["pin"][0]) < 1 and c["pin"][1] - 2 < h["y"] < c["pin"][3] + 2), None)
                    where, points = hairpin_room.start_of(h, cols) if h else None, (page_check.TOUCH + 0.5 - c["gap"]) * sp_pt
                    if where and where not in asks and any(b["first"] == b["last"] == where[0] for s in systems for b in s):
                        asks[where] = (points, "m. %d: a word ends %.1f staff spaces before the hairpin after it" % (c["measure"], max(0.0, c["gap"])))
                # the label of a cue right against the bar rest beside it: the measure gets wider, and the
                # rest, which stands in the middle of it, moves half of that
                if staves < 2 and not section:
                    for c in page_check.words_against_rests(svg, systems, sp_pt):
                        where, points = (c["measure"], 1, 1), 2 * (page_check.BESIDE + 0.3 - c["gap"]) * sp_pt
                        if where not in asks and len(cols.get((c["measure"], 1), [])) > 1 and 0 < points <= TEXT_ROOM_MAX:
                            asks[where] = (points, "m. %d: the label of the cue ends %.1f staff spaces before the bar rest" % (c["measure"], max(0.0, c["gap"])))
                    # two words of two notes with nothing between them ("Tous" and "arco"): the later note moves on
                    for c in page_check.words_against_words(svg, systems, sp_pt):
                        box = next((b for s in systems for b in s if b["first"] == b["last"] == c["measure"]), None)
                        if box is None:
                            continue
                        n, count = page_check.column_of(svg[c["page"] - 1], box, c["x"], c["y"], sp_pt, nearest=True)
                        if c["before"] >= box["x0"] and page_check.column_of(svg[c["page"] - 1], box, c["before"], c["y"], sp_pt, nearest=True)[0] == n:
                            continue                    # both on one note: pieces of one text
                        where, points = (c["measure"], 1, n) if n else (c["measure"] - 1, 1, -1), (WORDS_APART - c["gap"]) * sp_pt
                        if (n is not None and count == len(cols.get((c["measure"], 1), [])) and where not in asks and 0 < points <= TEXT_ROOM_MAX
                                and any(b["first"] == b["last"] == where[0] for s in systems for b in s)):
                            asks[where] = (points, "m. %d: a word begins %.1f staff spaces after the word before it" % (c["measure"], max(0.0, c["gap"])))
            if asks:
                collision_passes += 1
                for where, (points, why) in sorted(asks.items()):
                    room_for_text[where] = round(room_for_text.get(where, 0.0) + points / sp_pt, 2)
                    trial["natural"][where[0]] = trial["natural"].get(where[0], 0.0) + points
                    log.append(dict(round=None, measure=where[0], reason="%s: %.0f pt more room" % (why, points)))
                    print("%s; %.0f pt more room" % (why, points))
                continue
        # A page with the full number of systems that came out crowded (two systems stand too close).
        # The composer: a crowded page gets one system fewer. The plan is made again with the full
        # number costing something on that page and one fewer nothing; it keeps the page as it is
        # where every other plan is worse (a last page with a single system, a turn without rest).
        # Only for a part on one staff: that is what he spoke of. A part on two staves has its
        # own number of systems (five, and the soloist's pages full), and one system fewer on a
        # page would add pages and turns. Its crowded pages are named in the review all the same,
        # and so are those of a part whose pages are asked to be full (`full_pages`).
        if lay is not None:
            try:
                marks = place_text.marks_by_system(base if base is not None else imported, pdf, systems, style, make_part.CUE_LABEL_SIZE,
                                                   report.get("first_measure", 1))
            except ValueError:
                marks = []                              # the measure then goes by what stands nearest to what
            tight = crowded_pages(pdf, systems, per_page, sp_pt, marks)
            new = {p: t for p, t in tight.items() if str(p) not in limits["crowded"]}
            if new and crowd_passes < CROWD_PASSES and staves < 2 and not plan.get("full_pages"):
                limits["crowded"].update({str(p): t for p, t in new.items()})
                crowd_passes += 1
                again = plan_now()
                if again is not None and not same_plan(again, lay):
                    for page, t in sorted(new.items()):
                        log.append(dict(round=None, measure=t[1], reason="page %d is crowded with %d systems (the systems at mm. %d and %d come "
                                        "within %.0f pt of each other): planned again, one system fewer there costs nothing" % (page, per_page, t[0], t[1], t[2])))
                        print("page %d is crowded with %d systems (mm. %d and %d within %.0f pt); planned again" % (page, per_page, t[0], t[1], t[2]))
                    continue
            crowded_kept = tight
        break
    # Every break and every mark has its place. A page that ends early goes to the foot of the page, and
    # a part that turns after its even pages gets a cover page (stand.py).
    lay, spread_out, cover_lines, cover_pdf = state.get("planned"), [], [], os.path.join(os.path.abspath(a.out_dir), "cover.pdf")
    if os.path.exists(cover_pdf):
        os.remove(cover_pdf)
    if lay is not None and not a.no_placement:
        text, mss = open(mscx, encoding="utf-8").read(), open(drawn, encoding="utf-8").read()
        covered = lay["pairing"] == "turns after the even pages" and plan.get("cover_page") is not False
        if covered:
            drawn = stand.turned_corners(drawn, os.path.join(os.path.abspath(a.out_dir), "style"))
        lowest = None
        if section and trial is not None:
            shown = named_systems(trial["part"], trial["report"], systems=systems)
            own_staff = next((st["staff"] for st in section if st["main"]), 1)
            lowest = {s[0]["first"]: max(shown.get(s[0]["first"], [own_staff])) for s in systems}
        text, systems, spread_out = stand.spread(text, render, lambda t, gaps: set_spacers(t, gaps, report.get("first_measure", 1), lowest), systems, mss, sp_pt, per_page,
                                                    (page_layout or {}).get("held"))
        if spread_out:
            print("spread to the foot of the page: page %s" % ", ".join(map(str, spread_out)))
        elif covered:
            _, systems = render(text)
        if covered:
            cover_lines = stand.cover(text, drawn, lambda st, src, outs: run_mscore(a.mscore, st, src, outs), os.path.join(build, "cover"), cover_pdf)
            paper.print_smaller(cover_pdf, plan.get("paper"))
            print("cover page: %s" % ", ".join(cover_lines))
    # The heads of the notes. A note that has another head than the ordinary one in the part (an x,
    # a diamond) must still have it in MuseScore's file after the last layout: a drum set gives
    # every note the head of its pitch, and check_part.py reads the MusicXML, not the page.
    # A note without a head ("none": the unseen end of a fall) has no head to find: MuseScore
    # keeps it as a note that is not drawn, and it is counted among those.
    kinds = [(n.text or "normal").strip() for n in ET.parse(xml).getroot().iter("notehead")]
    heads_in_part = sum(1 for k in kinds if k not in ("normal", "none"))
    headless_in_part = sum(1 for k in kinds if k == "none")
    with zipfile.ZipFile(mscz) as z:
        final = z.read(next(n for n in z.namelist() if n.endswith(".mscx"))).decode("utf-8")
    drawn_notes = re.findall(r"<Note>.*?</Note>", final, re.S)
    heads_on_page = sum(1 for n in drawn_notes if re.search(r"<head>(?!normal<)[\w-]+</head>", n))
    unseen_on_page = sum(1 for n in drawn_notes if "<visible>0</visible>" in n)
    if heads_in_part != heads_on_page:
        unresolved.append("note heads: %d note(s) of the part have a head of their own (x, diamond, ...), %d after MuseScore's layout"
                          % (heads_in_part, heads_on_page))
    if headless_in_part > unseen_on_page:
        unresolved.append("note heads: %d note(s) of the part have no head, and MuseScore's file has %d note(s) that are not drawn"
                          % (headless_in_part, unseen_on_page))
    # the notes and rests of MuseScore's own file, measure by measure, against the part
    for m, less, more in import_repairs.other_notes(final, ET.parse(xml).getroot().find("part"), real_measure, report.get("first_measure", 1)):
        say = lambda d: ", ".join("%d %s" % (n, k) for k, n in d.items()) or "nothing"
        unresolved.append("NOTES ON THE PAGE in m. %d are not those of the part: missing %s; besides, %s" % (m, say(less), say(more)))
    # the page read back: what MuseScore shows of the accidentals, glissandi, hairpins, grace notes, beams, trills, slurs and ties of the part
    back = os.path.join(build, "read_back.musicxml")
    # (opened the way a person opens it: a file that MuseScore calls damaged would be delivered with a warning)
    if not run_mscore(a.mscore, drawn, mscz, [back], force=False):
        unresolved.append("MUSESCORE CALLS THE .mscz DAMAGED when it is opened the ordinary way")
        run_mscore(a.mscore, drawn, mscz, [back])
    lost = read_back(xml, back)
    for what, where in lost.items():
        if what == "measure_count":
            unresolved.append("the page read back from MuseScore has %d measures, the part %d: the hairpins were not compared" % (where[1], where[0]))
            continue
        unresolved.append("not on the page (read back from MuseScore): %s in mm. %s" % (what.replace("_", " "), ", ".join(map(str, sorted(set(where))))))
    os.remove(mpos)
    shutil.rmtree(build, ignore_errors=True)
    shutil.rmtree(os.path.join(os.path.abspath(a.out_dir), "style"), ignore_errors=True)
    pages = {}
    for s in systems:
        pages.setdefault(s[0]["page"], []).append("%d-%d" % (s[0]["first"], s[-1]["last"]))
    # Text that ends past the right margin by less than what a system break is spent on: let
    # stand, and named (a test run found two such places by eye that nothing had told it of).
    just_past = ["'%s' on page %d, by %.1f pt" % (t[:40], pg, x1 - (page_w - margin))
                 for pg, x0, x1, y, t in overflowing_text(pdf, page_w - margin, 1.0) if x1 - (page_w - margin) <= RIGHT_TOLERANCE_PT]
    # The flat or sharp of the part name ("Clarinet in B\u266d") is drawn in the text font, or in
    # whatever font the machine has for it; where it has none, the sign is missing from page 1.
    signs = [c for c in "\u266d\u266f" if c in plan["name"]]
    if signs:
        with pdf_pages.open(pdf) as doc:
            first = "".join(ch.get("text", "") for ch in doc.pages[0].chars)
        gone = [c for c in signs if c not in first]
        if gone:
            unresolved.append("the %s of the part name is not on page 1: the text font of this machine has no such sign (install a font that has it, "
                              "or name the part with \"b\")" % " and ".join("flat sign" if c == "\u266d" else "sharp sign" for c in gone))
    short_left = [[h["measure"], round(h["length"], 1)] for h in hairpins_now if h["length"] < hairpin_room.least(h) - 0.1] if trial is not None else []
    layout = dict(part=plan["name"], rounds=rnd, breaks_added=log, unresolved=unresolved, repairs_after_import=repairs,
                  text_just_past_the_margin=just_past, right_tolerance_pt=RIGHT_TOLERANCE_PT,
                  systems_per_page=[len(pages[p]) for p in sorted(pages)],
                  systems={("page %d" % p): pages[p] for p in sorted(pages)},
                  multirests=report["multirests"], bar_rests=report["bar_rests"], cue_measures=report["cue_measures"],
                  system_text_added=report["system_text_added"],
                  # (lines that came with text for everyone, [first measure, last measure, the words]: only when there are any)
                  **({"lines_of_text_for_all": report["lines_of_text_for_all"]} if report.get("lines_of_text_for_all") else {}),
                  # (marks of a staff that a file took apart from a shared one, and played notes of a percussion line whose stems were turned: likewise)
                  **({k: report[k] for k in ("players_marks", "words_of_a_resting_instrument", "footnote_signs_left_out", "hairpins_from_the_middle", "doubled_slurs_removed", "stems_turned", "dynamics_in_brackets_left_out", "filling_rests_not_printed") if report.get(k)}),
                  **({"dynamics_over_rests": report["dynamics_over_rests"]} if report.get("dynamics_over_rests") else {}),
                  **({"rests_divided": rests_divided} if rests_divided else {}),
                  doubled_dynamics_removed=report["doubled_dynamics_removed"],
                  rests_joined_into_bar_rests=report["rests_joined_into_bar_rests"], text_removed=report["text_removed"], words_added=report.get("words_added", []), dynamics_added=report.get("dynamics_added", []),
                  marks_after_last_note_moved=report.get("marks_after_last_note_moved", []),
                  playback_notes_left_out=report.get("playback_notes_left_out", []),
                  hairpins_shifted=report.get("hairpins_shifted", []), hairpins_not_shifted=report.get("hairpins_not_shifted", []),
                  arpeggios_through=report.get("arpeggios_through", []), arpeggios_not_through=report.get("arpeggios_not_through", []),
                  clefs_moved_to_entrance=report.get("clefs_moved_to_entrance", []), slurs_raised=slurs_raised,
                  slurs_left_touching=slurs_touching, ties_moved=ties_moved, ties_left_touching=ties_touching, tuplet_numbers_by_the_beam=numbers,
                  clefs_timed=report.get("clefs_timed", []), clefs_not_timed=report.get("clefs_not_timed", []),
                  tuplets_joined=report.get("tuplets_joined", []), clefs_added=report.get("clefs_added", []), clefs_not_added=report.get("clefs_not_added", []),
                  grace_notes_after_left_out=report.get("grace_notes_after_left_out", []),
                  grace_notes_after_not_found=report.get("grace_notes_after_not_found", []),
                  player=report["player"],
                  text_over_rests=report["text_over_rests"], rests_split_for_text=report["rests_split_for_text"],
                  keys_moved=report.get("keys_moved", []), text_for_all=report.get("text_for_all", []),
                  staves=report.get("staves", 1), section=report.get("section"), section_marks=report.get("section_marks"), percussion=report.get("percussion"), page_layout=page_layout, names_after_letters=names_note,
                  two_staves=None if report.get("staves", 1) < 2 or report.get("section") else {k: report.get(k) for k in (
                      "brackets_from_lines", "chords_split_between_staves", "chords_across_staves_left", "dynamics_moved_between_staves",
                      "tacet_from", "harp_pedals")},
                  planned=None if state.get("planned") is None else dict({k: state["planned"][k] for k in ("pairing", "cost", "other", "pages", "turns", "systems", "widen")},
                                                                         systems_per_page=per_page, full_pages=bool(plan.get("full_pages")), odd_only=plan.get("page_turns") in ODD_PAGES),
                  # (pages that end early and were spread to the foot, and the lines of the cover page: only when there are any)
                  **({"pages_spread": spread_out} if spread_out else {}), **({"cover": cover_lines} if cover_lines else {}),
                  # pages that were planned again because they came out crowded, and pages that are crowded as they stand
                  crowded_pages=dict(planned_again={p: v for p, v in limits["crowded"].items() if int(p) not in crowded_kept},
                                     left={str(p): v for p, v in crowded_kept.items()}, nearer_than_pt=round(CROWDED_SP * sp_pt, 1)),
                  note_heads=dict(in_the_part=heads_in_part, after_layout=heads_on_page, without_head=headless_in_part, not_drawn=unseen_on_page), read_back=lost, text_placement=placed,
                  # (room made for short hairpins: {measure: staff spaces}; and those that are short all the same)
                  **({"hairpins_given_room": {str(m): v for (m, _, _), v in sorted(hairpins_wider.items())}} if hairpins_wider else {}),
                  **({"hairpins_short": short_left} if short_left else {}),
                  **({"text_given_room": {"%d" % m if n < 0 else "%d, note %d" % (m, n + 1): v for (m, _, n), v in sorted(room_for_text.items())}} if room_for_text else {}),
                  collisions=page_check.told(collided),
                  # (a section on several staves: the names of the staves at the start of a system that shows more than one)
                  **({"staff_names": dict(names_set, labels=[names["labels"].get(st["staff"], "") for st in section], indent_pt=names["indent_pt"])}
                     if names_set else {}))
    if plan.get("paper"):
        layout["paper"] = plan["paper"]
        paper.print_smaller(pdf, plan["paper"])     # last of all: everything above was measured on the page as laid out
    with open(os.path.join(a.out_dir, "layout.json"), "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=1)
    with open(a.plan, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print("systems per page:", layout["systems_per_page"])
    for u in unresolved:
        print("NOT FIXED:", u)


if __name__ == "__main__":
    main()
