"""Where the text sits: cue labels at their house distance from the staff, and every kind of
mark on one line within a system.

MuseScore places each mark on its own, as close to the staff as the notes around it allow, so
three dynamics in one system can end up at three heights. This step runs after the system breaks
are settled. It reads the rendered page back, system by system, and moves every mark that sits
nearer to the staff than the farthest mark of its kind out to that mark's line. Marks are only
ever moved away from the staff, so nothing is pushed into the notes.

Kinds that are lined up, each one separately above and below the staff:

  dynamics and hairpins   one line: the hairpin opens around the middle of the dynamic letters
  text                    told apart by how it is set (weight, slant, size). With the house style:
                          cue labels (regular 14), tempo marks (bold 15.4), expression and
                          tempo changes (italic 12.8), rehearsal letters (bold 14), other staff
                          text (regular 12.8)

Cue labels also get their own distance from the staff and from the cue notes, which the
MuseScore style cannot give them because they share a text style with all other staff text.

A tempo mark that runs over a rehearsal letter: MuseScore keeps the tempo mark by the staff and
pushes the letter up over it. The hand-made parts have it the other way round, the letter by
the staff at its barline and the tempo mark above. MuseScore cannot be told to tuck the letter
under: whatever it lays out later goes above everything already there. So such a letter is
pinned at its place by the staff (taken out of collision avoidance), and the tempo mark is kept
at least tempo_above_letter above it, baseline to baseline. The same is done for a letter at the
barline where a tempo mark starts, when MuseScore has put it a line above the tempo mark; one
that stands beside the tempo mark on its line is left there. A pinned letter is checked on the
rendered page, and given back to MuseScore if anything is printed in its place (notes, stems,
other text).

A rehearsal letter and the tempo mark beside it stand on one baseline, the letter first and the
tempo mark after a gap ("E Meno mosso"): the letter at the barline of a tempo mark, and the
first letter after a tempo mark in its system. Whichever of the two would stand lower goes up
to the other, and the other letters of the system are lined up with that letter. Both places
are set here; MuseScore's own way of putting a tempo mark to the right of a rehearsal mark is
turned off in the house style (tempoAlignRightOfRehearsalMark), because it moves the tempo
mark or not depending on where the letter stands, and the two then push each other back and
forth. At the start of a system the letter stands at the left end of the staff, over the clef,
and the tempo mark of that measure after a wider gap; MuseScore has both over the first note.
A tempo mark that begins a system with no letter in its measure (the first one of a part)
also stands over the clef, tempo_at_system_start from the left end of the staff.

A part on two staves: a dynamic between the staves that a bracket or an arpeggio line through
both staves runs into is moved to the left of that line; so is one whose letters touch the
accidental of a note that hangs under the upper staff, and one (also with its word, "sempre f")
that a raised slur runs through on its way from the lower staff up.

A hairpin right after a dynamic on its line starts at least HAIRPIN_GAP_MIN of white after the
letters (measured as pixels on the page: an italic letter reaches past its advance width), or is
made to start later, its end staying where it is.

Two texts of one kind that run into each other (a long "poco a poco accelerando" over a short
measure, and "sempre più mosso" at the next barline): MuseScore puts the second on a line of its
own above the first. The hand-made parts keep them on one line and start the second one after
the end of the first. That is done here as long as the second text still starts inside its own
measure and does not run past the end of the system; otherwise it stays on its second line and
is reported, and the plan can drop it (text_remove).

Text right beside a rehearsal letter: a letter stands at its barline and "arco" over the first
note after it, so in the middle of a system the two can end up with almost nothing between them.
MuseScore sees no collision and leaves them. Such a text is moved to the right until
gap_after_letter lies between the letter's frame and the text, as long as it then still starts
inside its own measure.

Text over a multi-measure rest: text that belongs to a later measure of the rest ("rit." in the
last of 13 measures) is attached to the first measure by make_part.py, since anything later
would break the rest. Here it is moved to the right, to the place of its own measure within the
rest: a "rit." in measure k of n starts (k - 1) / n of the way across, and never runs past the
end of the rest.

The numbers come from a placement file next to the style file (STYLE.placement.json), in staff
spaces:

  cue_label.below / .above     baseline of the label, measured from the bottom / top staff line
  cue_label.min_distance       clearance between the label and the cue notes
  tempo_above_letter           baseline of a tempo mark above the baseline of a rehearsal letter
                               that stands under it
  tempo_above_text             baseline of bold text set like a tempo mark ("Cadenza ...") above
                               the line of italic text of the same measure (3.1 if not given:
                               what MuseScore leaves between a tempo mark and italic text)
  gap_between_texts            space left between two texts of one kind that follow each other
                               on one line
  gap_after_letter             space left between the frame of a rehearsal letter and a text
                               that starts right after it at the same height, or the tempo
                               mark of its barline (1.0 if not given)
  letter_at_system_start       where the frame of a rehearsal letter begins at the start of a
                               system, from the left end of the staff (-0.5 if not given)
  gap_after_letter_at_system_start   space between that frame and the tempo mark of the measure
                               (3.0 if not given)
  tempo_at_system_start        where a tempo mark begins that opens a system and has no letter
                               in its measure, from the left end of the staff (3.25 if not given)
  hairpin_under_dynamics       a hairpin that a dynamic inside it would cut into too short pieces stands this far under the baseline
                               of that dynamic (in place of on its line)
  hairpin_above_dynamic_baseline   how far the middle of a hairpin sits above the dynamics baseline.
                               0.46 is where MuseScore 4.7 itself puts a hairpin attached to a
                               dynamic; with another value the two keep pushing each other.
                               Above a staff the hairpin is this much farther from the staff than
                               the baseline, below one this much nearer
  line_below_dynamic_baseline  how far the baseline of the word of a crescendo or diminuendo
                               line ("cresc. - - -") sits below the dynamics baseline: 0.116 is
                               where MuseScore 4.7 puts it after a dynamic on the same note, which
                               it then moves with the dynamic
  align.limit                  a mark that would have to move farther than this is left alone,
                               so one mark under a very low note does not drag the whole system down
  align.tolerance, align.rounds

How it works on MuseScore's file: a mark's <offset y> is its distance from the staff (the
baseline for text and dynamics, the middle line for a hairpin, the line of a crescendo line), and MuseScore still moves a mark
farther out if it would touch something. So after writing the distances the page is rendered and
read again, until every kind sits on its line or the rounds run out.

A part on two staves (harp, piano): every mark belongs to one of the staves and to one side of
it, and each staff has its own lines: the dynamics under the upper staff (between the staves)
are lined up with each other, the cue labels under the upper staff with each other, and those
over the lower staff with each other. Distances are counted from the staff the mark belongs to.
MuseScore 4 writes the side of a dynamic or hairpin that stands above a piano's upper staff as
<direction>up</direction>, not as a placement; both are read. A dynamic between the staves at
the start of a measure that a stem of notes beamed across the staves runs into gets room made
before the notes (MuseScore's leading space of that column) and then stands left of the stem.

Not handled: hairpins that run across a system break (their two pieces are left out when the
hairpins of the two systems are paired), marks that already carry an offset in the
file, two marks of one kind in one measure that belong to different voices. These are left where
MuseScore put them and listed in the report.

Used by render_part.py. Requires: pdfplumber
"""
import json
import math
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import pdf_pages

TAGS = ("Dynamic", "HairPin", "StaffText", "SystemText", "Expression", "Tempo", "RehearsalMark")
# the style keys that give each text element its size and weight, and MuseScore's own defaults
TEXT_STYLE = {"StaffText": ("staff", 10, 0), "SystemText": ("system", 10, 0), "Expression": ("expression", 10, 2),
              "Tempo": ("tempo", 12, 1), "RehearsalMark": ("rehearsalMark", 14, 1)}
BELOW_BY_DEFAULT = ("Dynamic", "HairPin", "Expression")
# A part made of several staves of a section, which come and go from system to system, is read as
# a part on one staff whose "systems" are the staves the page shows, one after the other: every
# staff of a system is a system of its own (render_part.section_view makes them from the page),
# and the measures of staff k (counted from 0) go by their number plus k times VIEW_STEP, so that
# a measure number still says which "system" a mark is in. What MuseScore draws once for a whole
# system (tempo marks, rehearsal marks, system text) belongs to the top staff the system shows.
VIEW_STEP = 10000
SYSTEM_TAGS = ("Tempo", "RehearsalMark", "SystemText")
ABOVE_REACH = 18      # staff spaces: text farther above a staff than this is not a mark of that staff (the title block of page 1)
DEFAULTS = {"cue_label": {"below": 4.5, "above": 2.0, "min_distance": 1.0},
            "hairpin_above_dynamic_baseline": 0.46,
            "hairpin_under_dynamics": 2.2,
            "line_below_dynamic_baseline": 0.116,
            "tempo_above_letter": 4.2,
            "gap_between_texts": 1.5,
            "align": {"limit": 4.0, "tolerance": 0.03, "rounds": 8}}


DYNAMICS_APART = 0.8            # staff spaces between two dynamics of one measure, so that they are not read as one
# A dynamic inside a hairpin stands on its line and cuts it: white behind the letters, drawn over the hairpin.
WHITE_BEHIND = ("<z>9900</z>", "<frameType>1</frameType>", "<framePadding>0.4</framePadding>", "<frameWidth>0</frameWidth>",
                '<frameFgColor r="255" g="255" b="255" a="255"/>', '<frameBgColor r="255" g="255" b="255" a="255"/>')
CUT_PIECE = 2.0       # staff spaces: where a piece of the hairpin would be shorter, the hairpin goes under the dynamic instead


def load_placement(style_path):
    """The placement file that belongs to a style file, on top of the defaults."""
    cfg = json.loads(json.dumps(DEFAULTS))
    path = os.path.splitext(style_path)[0] + ".placement.json"
    if os.path.exists(path):
        for key, value in json.load(open(path, encoding="utf-8")).items():
            if isinstance(value, dict) and key in cfg:
                cfg[key].update(value)
            elif not key.startswith("_"):
                cfg[key] = value
    return cfg


def read_style(style_path):
    """Staff space in points, and the look (bold, italic, size) each text element has by default."""
    root = ET.parse(style_path).getroot()
    get = lambda key, default: root.findtext(".//" + key) or default
    sp = float(get("Spatium", 1.75)) / 25.4 * 72
    looks = {}
    for tag, (key, size, style) in TEXT_STYLE.items():
        style = int(get(key + "FontStyle", style))
        looks[tag] = (bool(style & 1), bool(style & 2), round(float(get(key + "FontSize", size)), 1))
    style = int(get("hairpinFontStyle", 2))        # the word of a crescendo or diminuendo line ("cresc. - - -")
    looks["line"] = (bool(style & 1), bool(style & 2), round(float(get("hairpinFontSize", 12)), 1))
    return sp, looks


def squeeze(text):
    return "".join((text or "").split())


def pieces(node):
    """The text of a text element piece by piece, in reading order, music symbols left out."""
    if node.tag != "sym" and node.text:
        yield node.text
    for ch in node:
        yield from pieces(ch)
        if ch.tail:
            yield ch.tail


def first_look(el, look):
    """((bold, italic, size), text) of the first piece of a text element: what it looks like on
    the page, and the characters that are printed in that look."""
    bold, italic, size = look
    if el.findtext("size"):
        size = round(float(el.findtext("size")), 1)
    if el.findtext("bold") is not None:
        bold = el.findtext("bold") == "1"
    if el.findtext("italic") is not None:
        italic = el.findtext("italic") == "1"

    def walk(node, look):
        if node.tag != "sym" and (node.text or "").strip():
            return look, node.text
        for ch in node:
            inner = look
            if ch.tag == "b":
                inner = (True, look[1], look[2])
            elif ch.tag == "i":
                inner = (look[0], True, look[2])
            elif ch.tag == "font" and ch.get("size"):       # a switch: holds for what follows
                look = inner = (look[0], look[1], round(float(ch.get("size")), 1))
            got, hit = walk(ch, inner)
            if hit:
                return got, hit
            if (ch.tail or "").strip():
                return look, ch.tail
        return look, None

    text = el.find("text")
    return walk(text, (bold, italic, size)) if text is not None else ((bold, italic, size), None)


def mscx_items(mscx_text, looks, cue_size, first_measure=1, view=None):
    """The marks in MuseScore's file, in reading order.

    view: for a part made of several staves of a section (see VIEW_STEP): dict(top={measure: the
    top staff, counted from 0, that the system of that measure shows}). Every mark is then a mark
    of a part on one staff, in the measure number + VIEW_STEP x its staff; "own" keeps its staff.
    The names of the staves at the start of a system (staff texts with autoplace off, set by
    render_part.set_staff_names) are no marks to place and are left out.

    dict(kind, side, staff, slot, measure, begins, refs, text, full, head, fixed, cue_label). staff counts
    from 0; slot names the side of the staff the mark stands on ("below", or "above the lower
    staff" in a part on two staves): marks are lined up slot by slot. refs are (tag, n): the
    n-th element with that tag in the file. begins: the mark stands at the start of its measure,
    before the first note or rest. A mark at the start of a multi-measure rest is in the
    file twice (in the measure and in the rest that stands for it); both copies are kept in refs.
    full is the text without spaces and music symbols, head its first piece in one look: what to
    search for on the page.
    """
    root = ET.fromstring(mscx_text.encode("utf-8"))
    order, count = {}, Counter()
    for el in root.iter():
        if el.tag in TAGS:
            order[id(el)] = (el.tag, count[el.tag])
            count[el.tag] += 1
    for tag in TAGS:
        if len(re.findall("<%s>" % tag, mscx_text)) != count[tag]:
            raise ValueError("cannot find the <%s> elements in the file text one by one" % tag)
    staves = root.findall("Score/Staff")
    if not 1 <= len(staves) <= 2 and view is None:
        raise ValueError("the part has %d staves; text placement handles one or two" % len(staves))
    cue_look = (False, False, round(float(cue_size), 1))
    items = []
    for staff, block in enumerate(staves):
        num = first_measure - 1                         # measures go by their numbers (0 for a pickup)
        for measure in block:
            if measure.tag != "Measure":
                continue
            # the element of a multi-measure rest, which starts at the measure before it (a measure of
            # irregular length has a len attribute too, so <multiMeasureRest> is what tells them apart)
            clone = measure.find("multiMeasureRest") is not None
            num += not clone
            opening = set()                             # what stands before the first note or rest of a voice
            for voice in measure.iter("voice"):
                for child in voice:
                    if child.tag in ("Chord", "Rest", "location", "Tuplet", "MeasureRepeat"):
                        break
                    opening.update(id(e) for e in child.iter())
            for el in measure.iter():
                if el.tag not in TAGS or el.findtext("visible") == "0":
                    continue                            # (not on the page: a tempo for the playback alone)
                if view is not None and el.tag == "StaffText" and el.findtext("autoplace") == "0" and el.findtext("sizeIsSpatiumDependent") == "0":
                    continue                            # the name of a staff at the start of a system
                # MuseScore 4 writes the side of a dynamic or hairpin as its direction (up: above the staff)
                side = el.findtext("placement") or (el.tag in ("Dynamic", "HairPin") and {"up": "above", "down": "below"}.get(el.findtext("direction"))) \
                    or ("below" if el.tag in BELOW_BY_DEFAULT else "above")
                t = el.find("text")
                kind, head = (first_look(el, looks[el.tag]) if el.tag in looks else (None, None))
                kind = {"Dynamic": "dynamic", "HairPin": "hairpin"}.get(el.tag) or kind
                text = " ".join("".join(pieces(t)).split()) if t is not None else el.findtext("subtype") or ""
                # a crescendo or diminuendo line ("cresc. - - -"): found on the page by its word, and
                # lined up with the dynamics by the baseline of that word
                line = el.tag == "HairPin" and el.findtext("subtype") in ("2", "3") and bool((el.findtext("beginText") or "").strip())
                if line:
                    kind, text = looks["line"], " ".join(el.findtext("beginText").split())
                words = None
                if el.tag == "Dynamic" and t is not None:      # a word before the dynamic, in its own text ("subito mp")
                    words, text = text or None, " ".join(x for x in (text, el.findtext("subtype") or "") if x)
                if el.tag in looks and not text:
                    continue                            # symbols only (a harp's pedal diagram): nothing to read on the page
                if clone:
                    twin = next((it for it in items if it["number"] == num and it["own"] == staff and it["refs"][0][0] == el.tag
                                 and it["text"] == text and len(it["refs"]) == 1), None)
                    if twin:
                        twin["refs"].append(order[id(el)])
                        continue
                if view is not None:                    # one staff of several: a part on one staff, its measures numbered apart
                    drawn = view["top"].get(num, staff) if el.tag in SYSTEM_TAGS else staff
                    seen = dict(staff=0, of=1, slot=slot_name(side, 0), measure=num + VIEW_STEP * drawn)
                else:
                    seen = dict(staff=staff, of=len(staves), slot=slot_name(side, staff), measure=num)
                items.append(dict(seen, kind=kind, side=side, number=num, own=staff, begins=id(el) in opening, words=words,
                                  refs=[order[id(el)]], text=text, line=line,
                                  full=squeeze(text) if t is not None or line else "", head=squeeze(text) if line else squeeze(head),
                                  fixed=el.find("Segment" if el.tag == "HairPin" else "offset") is not None,
                                  cue_label=el.tag == "StaffText" and kind == cue_look))
    return items


def slot_name(side, staff):
    """The side of a staff, as a name: "above", "below", "above the lower staff", "below the lower staff"."""
    return side if staff == 0 else side + " the lower staff"


def staff_lines(system, staff, of, sp):
    """(top line, bottom line) of a staff of a system, in points; of: how many staves the part
    has. A system box runs from the top line of its first staff to the bottom line of its last."""
    box = system[0]
    if of == 1:
        return box["y"], box["y1"]
    if staff == 0:
        return box["y"], box["y"] + 4 * sp
    return box["y1"] - 4 * sp, box["y1"]


def rows_of(marks, tol=0.6):
    """Marks grouped by baseline, each row from left to right."""
    rows = []
    for m in sorted(marks, key=lambda m: m["y"]):
        if rows and m["y"] - rows[-1][-1]["y"] < tol:
            rows[-1].append(m)
        else:
            rows.append([m])
    return [sorted(r, key=lambda m: m["x0"]) for r in rows]


class _Page:
    """What the steps below read of a page: its size, characters and strokes."""
    def __init__(self, pg):
        self.height, self.width = float(pg.height), float(pg.width)
        self.chars = pg.chars
        self.objects = {k: pg.objects.get(k, []) for k in ("line", "curve", "rect")}


class _Pages:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


_pages_read = {}


def read_pages(pdf_path):
    """The pages of a rendering, read once: each round asks about many marks on the same pages,
    and reading a page of a piano part takes a second or two."""
    key = (pdf_path, os.stat(pdf_path).st_mtime_ns)
    if key not in _pages_read:
        _pages_read.clear()
        with pdf_pages.open(pdf_path) as pdf:
            _pages_read[key] = _Pages([_Page(pg) for pg in pdf.pages])
    return _pages_read[key]


_marks_read = {}


def pdf_marks(pdf_path, sp):
    """pdf_marks_of, read once for each rendering (several steps of one round look at the same
    page). The lists returned are shared: read them, do not change them."""
    key = (pdf_path, os.stat(pdf_path).st_mtime_ns, sp)
    if key not in _marks_read:
        _marks_read.clear()
        _marks_read[key] = pdf_marks_of(pdf_path, sp)
    return _marks_read[key]


# the signs of the dynamics in a music font (SMuFL): single letters, and the ones that are one sign
LETTERS = dict(zip(range(0xE520, 0xE53E), "p m f r s z n pppppp ppppp pppp ppp pp mp mf pf ff fff ffff fffff ffffff fp fz sf sfp sfpp sfz sfzp sffz rf rfz".split()))


def told_apart(names, there):
    """Dynamics that stand so close that the page shows them as one ("sf p" on two notes in a row
    looks like "sfp"), told apart by what the file has there, in its order: names, the dynamics of
    the file; there: [(left end, distance, right end, letters)]. None when the letters are others."""
    signs = [(text, a, b, d) for x, d, x1, letters in there for text, a, b in letters]
    out, at = [], 0
    for name in names:
        have, first = "", at
        while at < len(signs) and have != name and name.startswith(have):
            have += signs[at][0]
            at += 1
        if have != name or not name:
            return None
        out.append((signs[first][1], signs[first][3], signs[at - 1][2], signs[first:at]))
    return out if at == len(signs) else None


def pdf_marks_of(pdf_path, sp):
    """What is on the rendered pages: (marks, rows).

    marks: dynamics and hairpins, dict(kind, page, x, x1, y), with x and x1 the left and right
    end and y the baseline of a dynamic or the middle line of a hairpin.
    rows: text, dict(page, look, y, chars): the characters that share one look (weight, slant,
    size) and one baseline, as (character, left, right) from left to right. Spaces and music
    symbols are left out. One row can hold several pieces of text.
    """
    marks, rows = [], []
    with pdf_pages.open(pdf_path) as pdf:
        for page, pg in enumerate(pdf.pages, 1):
            height = float(pg.height)
            text, dynamics = defaultdict(list), []
            for c in pg.chars:
                if not c["text"].strip():
                    continue
                code = ord(c["text"][0])
                mark = dict(y=height - c["matrix"][5], x0=c["x0"], x1=c["x1"], text=c["text"])
                if 0xE000 <= code <= 0xF8FF:                # a music symbol
                    if 0xE520 <= code <= 0xE54F:            # the dynamics letters
                        dynamics.append(mark)
                    continue
                font = c["fontname"].split("+")[-1]
                text[("Bold" in font, "Italic" in font or "Oblique" in font, round(c["size"], 1))].append(mark)
            for row in rows_of(dynamics):
                for i, m in enumerate(row):
                    if i == 0 or m["x0"] - row[i - 1]["x1"] > sp:
                        marks.append(dict(kind="dynamic", page=page, x=m["x0"], x1=m["x1"], y=m["y"], letters=[]))
                    else:
                        marks[-1]["x1"] = m["x1"]
                    marks[-1]["letters"].append((LETTERS.get(ord(m["text"][0]), "?"), m["x0"], m["x1"]))
            for look, chars in text.items():
                for row in rows_of(chars):
                    rows.append(dict(page=page, look=look, y=row[0]["y"], chars=[(m["text"], m["x0"], m["x1"]) for m in row]))
            for o in pg.objects.get("curve", []):
                pts = o.get("pts") or []
                if (len(pts) == 3 and o.get("stroke") and not o.get("fill") and abs(pts[0][0] - pts[2][0]) < 0.5
                        and o["x1"] - o["x0"] > sp and 0.3 * sp < o["bottom"] - o["top"] < 2.5 * sp):
                    marks.append(dict(kind="hairpin", page=page, x=o["x0"], x1=o["x1"], y=(o["top"] + o["bottom"]) / 2))
    return marks, rows


def match_text(wanted, rows):
    """Find each wanted piece of text among the rows of one system. wanted: items in reading
    order; rows: (row, distance from the staff). Returns [(left, right, distance)] in the order
    of wanted, or None when a text is not there or is there a different number of times.

    The whole text is looked for first and then only its first piece (a tempo mark continues in
    another look after its metronome note). Longer texts are claimed first, so that the "rit."
    inside "molto rit." is not taken for a "rit." of its own. The same text several times is
    paired from left to right.
    """
    strings = ["".join(c[0] for c in row["chars"]) for row, _ in rows]
    taken = [[False] * len(x) for x in strings]
    result = [None] * len(wanted)
    for use in ("full", "head"):
        needles = sorted({it[use] for n, it in enumerate(wanted) if result[n] is None and it[use]}, key=len, reverse=True)
        for needle in needles:
            asking = [n for n, it in enumerate(wanted) if result[n] is None and it[use] == needle]
            there = []
            for i, string in enumerate(strings):
                at = string.find(needle)
                while at >= 0:
                    if not any(taken[i][at:at + len(needle)]):
                        chars = rows[i][0]["chars"]
                        there.append((chars[at][1], chars[at + len(needle) - 1][2], rows[i][1], i, at))
                    at = string.find(needle, at + len(needle))
            if len(there) != len(asking):
                continue
            for n, (x, x1, d, i, at) in zip(asking, sorted(there)):
                result[n] = (x, x1, d)
                taken[i][at:at + len(needle)] = [True] * len(needle)
    return result if all(r is not None for r in result) else None


def printed_in(pdf_path, page, x0, x1, top, bottom, own, sp):
    """What is printed inside a rectangle of a page (points, top above bottom), apart from the mark
    that owns the rectangle: characters whose ink reaches into it, and strokes that cross its
    edge. own = (left, right, baseline) of the mark itself; its frame lies inside or just around
    the rectangle and is not counted (nor is any other stroke that small: a ledger line there
    comes with a note, which is found as a character). Returns a short description of the first
    thing found, or None."""
    with read_pages(pdf_path) as pdf:
        pg = pdf.pages[page - 1]
        height = float(pg.height)
        for c in pg.chars:
            if not c["text"].strip():
                continue
            y, mid = height - c["matrix"][5], (c["x0"] + c["x1"]) / 2
            if own[0] - 1 <= mid <= own[1] + 1 and abs(y - own[2]) < 1:
                continue
            music = 0xE000 <= ord(c["text"][0]) <= 0xF8FF
            up, down = (sp, sp) if music else (0.7 * c["size"], 0.2 * c["size"])
            if x0 < c["x1"] and c["x0"] < x1 and top < y + down and y - up < bottom:
                return "a note or sign" if music else "the text with '%s'" % c["text"]
        for kind in ("line", "curve", "rect"):
            for o in pg.objects.get(kind, []):
                inside = x0 - 1.5 * sp <= o["x0"] and o["x1"] <= x1 + 1.5 * sp and top - sp / 2 <= o["top"] and o["bottom"] <= bottom + sp / 2
                if inside or not (o["x0"] < x1 and x0 < o["x1"] and o["top"] < bottom and top < o["bottom"]):
                    continue
                pts = list(o.get("pts") or [(o["x0"], o["top"]), (o["x1"], o["bottom"])])
                if kind == "rect":
                    pts.append(pts[0])                      # the outline, not the area (the page has a background)
                if any(segment_in(a, b, x0, x1, top, bottom) for a, b in zip(pts, pts[1:])):
                    return "a line (stem, beam, slur or ledger line)"
    return None


def music_starts(pdf_path, page, x0, x1, top, bottom, sp):
    """Where the music of the first measure of a system begins, within a rectangle of a page
    (points): the right edge of its clefs, key signature and time signature, or None. An
    accidental belongs to a note, not to the key signature, when a notehead stands on its height
    less than five staff spaces to its right."""
    code = lambda c: ord(c["text"][0]) if c["text"].strip() else 0
    with read_pages(pdf_path) as pdf:
        pg = pdf.pages[page - 1]
        height = float(pg.height)
        glyphs = [dict(code=code(c), x0=c["x0"], x1=c["x1"], y=height - c["matrix"][5]) for c in pg.chars
                  if 0xE000 <= code(c) <= 0xF8FF and x0 <= c["x0"] <= x1 and top <= height - c["matrix"][5] <= bottom]
    heads = [g for g in glyphs if 0xE0A0 <= g["code"] <= 0xE0FF or 0xE4E0 <= g["code"] <= 0xE4FF]
    if not heads:
        return None
    first = min(g["x0"] for g in heads)
    signs = [g for g in glyphs if g["x1"] <= first and (0xE050 <= g["code"] <= 0xE09F                  # clefs, time signatures
             or (0xE260 <= g["code"] <= 0xE26F and not any(abs(h["y"] - g["y"]) < 0.3 * sp and 0 < h["x0"] - g["x1"] < 5 * sp for h in heads)))]
    return max(g["x1"] for g in signs) if signs else None


def upright_in(pdf_path, page, x0, x1, top, bottom, sp):
    """The left edge of the first thing that runs from top to bottom through a rectangle of a page
    (points): a bracket or an arpeggio line through both staves of a harp or piano part, or a
    long stem. Strokes count when they are steeper than they are flat and five staff spaces tall
    or more; of the music symbols, those of an arpeggio line. None when there is nothing."""
    hits = []
    with read_pages(pdf_path) as pdf:
        pg = pdf.pages[page - 1]
        height = float(pg.height)
        for c in pg.chars:
            if c["text"].strip() and 0xEAA0 <= ord(c["text"][0]) <= 0xEAAF:     # the pieces of a wavy line
                y = height - c["matrix"][5]
                if x0 < c["x1"] and c["x0"] < x1 and top < y + sp and y - sp < bottom:
                    hits.append(c["x0"])
        for kind in ("line", "curve", "rect"):
            for o in pg.objects.get(kind, []):
                if o["bottom"] - o["top"] < 5 * sp or o["x1"] - o["x0"] > o["bottom"] - o["top"]:
                    continue
                if not (o["x0"] < x1 and x0 < o["x1"] and o["top"] < bottom and top < o["bottom"]):
                    continue
                pts = list(o.get("pts") or [(o["x0"], o["top"]), (o["x1"], o["bottom"])])
                for a, b in zip(pts, pts[1:]):
                    if abs(b[1] - a[1]) > abs(b[0] - a[0]) and segment_in(a, b, x0, x1, top, bottom):
                        hits.append(min(a[0], b[0]))
    return min(hits) if hits else None


# How far an accidental of the music font reaches above and below the line or space it stands on, in
# staff spaces (flat, natural, sharp, double sharp, double flat), and the dynamics letters above and
# below their baseline. Used to tell whether a dynamic runs into an accidental: the boxes that
# pdfplumber gives for music symbols come from the font's ascent and descent, not from the glyph.
ACCIDENTAL_REACH = {0xE260: (1.75, 0.7), 0xE261: (1.35, 1.35), 0xE262: (1.4, 1.4), 0xE263: (0.5, 0.5), 0xE264: (1.75, 0.7)}
DYNAMIC_REACH = (1.4, 0.5)


def accidental_in(pdf_path, page, x0, x1, baseline, sp):
    """The left edge of the first accidental that a dynamic between x0 and x1 on this baseline
    runs into (points), or None. In a part on two staves the first note of a measure can hang
    under the upper staff on ledger lines with its accidental where MuseScore centers the
    dynamic (it sees no collision there), and the letters touch the accidental."""
    top, bottom = baseline - DYNAMIC_REACH[0] * sp, baseline + DYNAMIC_REACH[1] * sp
    hits = []
    with read_pages(pdf_path) as pdf:
        pg = pdf.pages[page - 1]
        height = float(pg.height)
        for c in pg.chars:
            reach = ACCIDENTAL_REACH.get(ord(c["text"][0])) if c["text"].strip() else None
            if not reach:
                continue
            y = height - c["matrix"][5]
            if c["x0"] < x1 + 0.1 * sp and x0 - 0.1 * sp < c["x1"] and y - reach[0] * sp < bottom and top < y + reach[1] * sp:
                hits.append(c["x0"])
    return min(hits) if hits else None


DESCENDER = 0.22           # how far g, p, y and the like reach below the baseline, in parts of the font size
HAIRPIN_GAP_MIN = 0.3       # staff spaces of white between a dynamic and the hairpin after it, below which it is moved
HAIRPIN_GAP = 0.5           # and the white it is given then (what MuseScore leaves when nothing presses on it)


INK_DPI = 200
_page_images = {}


def page_image(pdf_path, page):
    """The page rendered in grey at INK_DPI, kept while the file stays the same."""
    key = (pdf_path, os.stat(pdf_path).st_mtime_ns, page)
    if key not in _page_images:
        _page_images.clear()                # one rendering of the part at a time
        with pdf_pages.open(pdf_path) as pdf:
            for n, pg in enumerate(pdf.pages, 1):
                _page_images[(pdf_path, key[1], n)] = pg.to_image(resolution=INK_DPI).original.convert("L")
    return _page_images[key]


def ink_gap(pdf_path, page, x_from, x_to, y, sp):
    """The white between the last ink of a dynamic and the first ink of the hairpin after it, in
    points: the columns of the page between x_from (inside the dynamic) and x_to (inside the
    hairpin), in a band of a staff space around y. The boxes pdfplumber gives for the dynamics
    letters are their advance widths, and an italic f reaches past its own."""
    s = INK_DPI / 72
    full = page_image(pdf_path, page)
    im = full.crop((int(x_from * s), int((y - sp) * s), int(x_to * s), int((y + sp) * s)))
    w, h = im.size
    px = im.load()
    inked = [any(px[x, k] < 128 for k in range(h)) for x in range(w)]
    x = w - 1
    while x > 0 and not inked[x]:           # from inside the hairpin: back over its ink to the white
        x -= 1
    while x > 0 and inked[x]:
        x -= 1
    end = x
    while x > 0 and not inked[x]:
        x -= 1
    return (end - x) / s


def segment_in(a, b, x0, x1, top, bottom):
    """Does the straight line from a to b pass through the rectangle?"""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - top), (dy, bottom - a[1])):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 <= t1


def nearest_staff(mark, sides, systems, sp):
    """(system index, slot, distance from the staff in staff spaces) for a mark on the page of a
    part on one staff. sides: the (side, staff) pairs on which marks of this kind stand in the file."""
    found = []
    for i, s in enumerate(systems):
        if s[0]["page"] != mark["page"]:
            continue
        for side, staff in sorted(sides):
            top, bottom = staff_lines(s, staff, 1, sp)
            if side == "below" and mark["y"] > bottom - sp / 2:
                found.append((mark["y"] - bottom, i, slot_name(side, staff)))
            # Text far above a staff is not its mark. On page 1 that is the title block: the list
            # of instruments under a percussion part's name says "Crash Cymbals" like the name over
            # the first entrance, and two of them on the page could not be paired with the one in
            # the file, so that the names of the first system were not lined up.
            if side == "above" and top + sp / 2 > mark["y"] > top - ABOVE_REACH * sp:
                found.append((top - mark["y"], i, slot_name(side, staff)))
    if not found:
        return None
    d, i, slot = min(found)
    return i, slot, d / sp


def places_of(mark, sides, systems, sp, of=1):
    """Where a mark on the page can belong: [(system index, slot, distance from that staff)].
    One staff: the nearest staff side, as nearest_staff says. Two staves: a mark between the two
    staves of a system can stand under the upper staff or over the lower one, and which it is
    cannot be told from its height (a cue label under the upper staff is nearer to the lower
    one); it is offered to both, and what the mark says decides. A mark outside the systems
    belongs to the nearest one."""
    if of == 1:
        one = nearest_staff(mark, sides, systems, sp)
        return [one] if one else []
    inner, outer = [], []
    for i, s in enumerate(systems):
        if s[0]["page"] != mark["page"]:
            continue
        (top0, bottom0), (top1, bottom1) = staff_lines(s, 0, of, sp), staff_lines(s, 1, of, sp)
        y = mark["y"]
        between = bottom0 - sp / 2 < y < top1 + sp / 2
        for side, staff in sorted(sides):
            if (side, staff) == ("below", 0) and between:
                inner.append((i, slot_name(side, staff), (y - bottom0) / sp))
            elif (side, staff) == ("above", 1) and between:
                inner.append((i, slot_name(side, staff), (top1 - y) / sp))
            elif (side, staff) == ("above", 0) and y < top0 + sp / 2:
                outer.append(((top0 - y) / sp, i, slot_name(side, staff)))
            elif (side, staff) == ("below", 1) and y > bottom1 - sp / 2:
                outer.append(((y - bottom1) / sp, i, slot_name(side, staff)))
    if inner:
        return inner
    if outer:
        d, i, slot = min(outer)
        return [(i, slot, d)]
    return []


def measure(items, pdf_path, systems, sp):
    """Pair the marks in the file with the marks on the page, system by system.

    Returns (found, unmatched): found[item index] = (system index, distance from the staff,
    left end, right end); unmatched lists the groups that could not be paired: (kind, side,
    system), how many the file has, how many the page shows (None for text that was not found).
    Dynamics and hairpins are paired by their order within the system, text by what it says.
    """
    home = {m: i for i, s in enumerate(systems) for b in s for m in range(b["first"], b["last"] + 1)}
    wanted, sides = defaultdict(list), defaultdict(set)
    for k, it in enumerate(items):
        wanted[(it["kind"], it["slot"], home[it["measure"]])].append(k)
        sides[it["kind"]].add((it["side"], it["staff"]))
    marks, rows = pdf_marks(pdf_path, sp)
    of = items[0]["of"] if items else 1
    seen, lines = defaultdict(list), defaultdict(list)
    for mark in marks:
        if mark["kind"] in sides:
            for system, slot, d in places_of(mark, sides[mark["kind"]], systems, sp, of):
                seen[(mark["kind"], slot, system)].append((mark["x"], d, mark["x1"], mark.get("letters", [])))
    for row in rows:
        if row["look"] in sides:
            for system, slot, d in places_of(row, sides[row["look"]], systems, sp, of):
                lines[(row["look"], slot, system)].append((row, d))
    # A hairpin that runs across a system break is drawn twice: its end at the start of the next
    # system shows there as one hairpin more than the file has, and its first piece may be too
    # short to be found, one fewer in its own system. Neither is placed (see "Not handled"); the
    # other hairpins of both systems are paired without them.
    for key in [k for k in wanted if k[0] == "hairpin"]:
        before = (key[0], key[1], key[2] - 1)
        there = sorted(seen.get(key, []))
        if (before in wanted and len(there) == len(wanted[key]) + 1 and len(seen.get(before, [])) == len(wanted[before]) - 1
                and there[0][0] < systems[key[2]][0]["x0"] + 8 * sp):
            seen[key] = there[1:]
            wanted[before] = wanted[before][:-1]
    found, unmatched = {}, []
    for key, ks in wanted.items():
        if key[0] in ("dynamic", "hairpin"):
            there = sorted(seen.get(key, []))
            if len(there) != len(ks) and key[0] == "dynamic":
                there = told_apart([items[k]["text"].split()[-1] if items[k]["text"].split() else "" for k in ks], there) or there
            if len(there) != len(ks):
                unmatched.append((key, len(ks), len(there)))
                continue
            for k, (x, d, x1, _) in zip(ks, there):
                found[k] = (key[2], d, x, x1)
        else:
            there = match_text([items[k] for k in ks], lines.get(key, []))
            if there is None:
                unmatched.append((key, len(ks), None))
                continue
            for k, (x, x1, d) in zip(ks, there):
                found[k] = (key[2], d, x, x1)
    return found, unmatched


def marks_by_system(mscx_text, pdf_path, systems, style_path, cue_size, first_measure=1):
    """The marks of the file that are found on the page, each with the system it belongs to and
    the place it has there: [dict(system, side, staff, of, page, x0, x1, top, bottom)], in points.

    system is an index into systems; side and staff say on which side of which staff of that
    system the file has the mark. top and bottom are a band around the line of the mark that
    holds the middle of every letter or stroke the mark prints (not its outline). A text or a
    dynamic takes along what stands right beside it on its baseline: the metronome note and the
    number of a tempo mark are set in other fonts and are not part of what is searched for, and
    the word before a dynamic ("subito mp") is found by the dynamic's letters alone.

    render_part.room_between asks for this to tell what belongs to which of two systems. Its
    height on the page does not tell: a tempo mark that stands over a line of italic text is
    nearer to the staff above it than to its own. Marks that could not be paired with the page
    (see measure) are not listed.
    """
    sp, looks = read_style(style_path)
    items = mscx_items(mscx_text, looks, cue_size, first_measure)
    found, _ = measure(items, pdf_path, systems, sp)
    of = items[0]["of"] if items else 1
    pages = read_pages(pdf_path).pages
    out = []
    for k, (system, d, x, x1) in sorted(found.items()):
        it = items[k]
        page = systems[system][0]["page"]
        top, bottom = staff_lines(systems[system], it["staff"], of, sp)
        y = top - d * sp if it["side"] == "above" else bottom + d * sp
        if it["kind"] == "hairpin":
            up = down = 0.6 * sp
        else:
            up, down = (1.2 * sp, 0.7 * sp) if it["kind"] == "dynamic" else (0.80 * it["kind"][2], 0.25 * it["kind"][2])
            row = sorted((c["x0"], c["x1"]) for c in pages[page - 1].chars
                         if c["text"].strip() and abs(pages[page - 1].height - c["matrix"][5] - y) < 0.8)
            for a, b in row:                            # on to the right
                if x1 - 1 < a <= x1 + 1.5 * sp:
                    x1 = max(x1, b)
            for a, b in reversed(row):                  # and back to the left
                if x - 1.5 * sp <= b < x + 1:
                    x = min(x, a)
        out.append(dict(system=system, side=it["side"], staff=it["staff"], of=of, page=page, x0=x, x1=x1, top=y - up, bottom=y + down))
    return out


def number(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def first_chord_end(mscx_text, at):
    """Where the first chord or rest after position `at` ends in the file text (grace notes are
    passed over), or None if the measure ends first."""
    stop = mscx_text.find("</Measure>", at)
    for m in re.finditer(r"<(Chord|Rest)>", mscx_text[at:stop]):
        end = mscx_text.find("</%s>" % m.group(1), at + m.end())
        block = mscx_text[at + m.start():end]
        if m.group(1) == "Chord" and re.search(r"<(acciaccatura|appoggiatura|grace\d+(after)?)/>", block):
            continue
        return end + len("</%s>" % m.group(1)) if end >= 0 else None
    return None


def apply(mscx_text, items, settings, placement, sideways=None, pinned=(), room=None, starts_later=None, cutting=()):
    """Write the distances into the file. settings[item index] = distance of the mark's line from
    the staff (for a hairpin: of the dynamics baseline it belongs to), in staff spaces.
    sideways[item index] = how far the mark is moved to the right, in staff spaces.
    pinned: item indexes that stay exactly where they are put (no collision avoidance).
    room[item index] = staff spaces of room made before the first note of the mark's measure
    (MuseScore's leading space of that column: a <Segment> after the first chord or rest, which
    MuseScore gives to the column of the element read just before it).
    starts_later[item index] = staff spaces by which a hairpin starts later, its end staying where
    it is (the segment's offset, and the opposite offset of its end).
    cutting: dynamics inside a hairpin, on its line: they stand on white, which cuts the hairpin
    (a frame of white; the way the composer's score has it), and nothing is moved out of their way."""
    sideways, starts_later = sideways or {}, starts_later or {}
    starts = {tag: list(re.finditer(r"<%s>(?:\n([ \t]*))?" % tag, mscx_text)) for tag in TAGS}
    inserts = []
    for k, dist in settings.items():
        it = items[k]
        # a hairpin opens around the middle of the dynamic letters: nearer the staff than their baseline
        # below a staff, farther from it above one
        lift = placement["hairpin_above_dynamic_baseline"] * (1 if it["side"] == "below" else -1)
        drop = placement["line_below_dynamic_baseline"] * (1 if it["side"] == "below" else -1)
        y = dist - lift if it["kind"] == "hairpin" else dist + drop if it["line"] else dist
        y = number(y if it["side"] == "below" else -y)
        for tag, n in it["refs"]:
            m = starts[tag][n]
            ind = m.group(1) or ""
            if tag == "HairPin":
                later = number(starts_later.get(k, 0))
                block = '<Segment>\n%s  <subtype>0</subtype>\n%s  <offset x="%s" y="%s"/>\n%s' % (ind, ind, later, y, ind)
                if starts_later.get(k):
                    block += '  <off2 x="%s" y="0"/>\n%s' % (number(-starts_later[k]), ind)
                block += '  </Segment>\n%s' % ind
            else:
                block = '<offset x="%s" y="%s"/>\n%s' % (number(sideways.get(k, 0)), y, ind)
                if it["cue_label"]:
                    block += "<minDistance>%s</minDistance>\n%s" % (number(placement["cue_label"]["min_distance"]), ind)
                if k in pinned or k in cutting:
                    block += "<autoplace>0</autoplace>\n%s" % ind
                if k in cutting:
                    block += "".join(x + "\n" + ind for x in WHITE_BEHIND)
            inserts.append((m.end(), block))
    for k, spaces in (room or {}).items():
        tag, n = items[k]["refs"][0]
        at = first_chord_end(mscx_text, starts[tag][n].end())
        if at is not None:
            inserts.append((at, "\n<Segment>\n<leadingSpace>%s</leadingSpace>\n</Segment>" % number(spaces)))
    for pos, block in sorted(inserts, reverse=True):
        mscx_text = mscx_text[:pos] + block + mscx_text[pos:]
    return mscx_text


def letter_height_of(style):
    pos = style.find(".//rehearsalMarkPosAbove")
    return abs(float(pos.get("y"))) if pos is not None else 2.0


def where(slot):
    """'below' -> 'below the staff'; 'above the lower staff' stays."""
    return slot if "staff" in slot else slot + " the staff"


def kind_name(family, cue_look):
    if family == "dynamics":
        return "dynamics and hairpins"
    if family == cue_look:
        return "cue labels"
    return "%s%s%g pt text" % ("bold " if family[0] else "", "italic " if family[1] else "", family[2])


def place(mscx_text, render, style_path, cue_size, placement=None, over_rests=(), right_edge=None, edge_tolerance=6.0, slurs=(),
          first_measure=1, view=None, inside=()):
    """Set the cue labels at their distance and line up every kind of mark within each system.

    render(text) writes the file, renders it and returns (pdf path, systems), with systems as
    read by render_part.read_layout. over_rests is the list make_part.py reports as
    text_over_rests. right_edge is the right margin in points: text that ends more than
    edge_tolerance past it is moved left until it ends on the margin (tempo marks and rehearsal
    letters are left to the system breaks). slurs: [(page, top, [(x, height), ...], raised)], the
    far edge of each slur that arches up (x in points, height in staff spaces over the top line of
    its system, which then stood at top; raised: render_part.py raised it over notes beamed across
    the staves). Text above the upper staff that a slur would run into goes over it (its line goes
    up with it): MuseScore keeps text clear of a staff's own slurs by their box only, and of a
    raised slur not at all. inside: [(measure, dynamic, how far into its note: 0 to 1)], the dynamics
    that come while a note is held: MuseScore sets them beside the head whatever the width of the
    measure, and they go to their moment. A dynamic between the staves that a raised slur runs through goes left
    of it (see the dodge below).
    Returns (file text, systems, report).
    """
    placement = placement or load_placement(style_path)
    sp, looks = read_style(style_path)
    items = mscx_items(mscx_text, looks, cue_size, first_measure, view)     # (view: a part of several staves of a section, see VIEW_STEP)
    cue_look = (False, False, round(float(cue_size), 1))
    limit, tol, rounds = (placement["align"][k] for k in ("limit", "tolerance", "rounds"))
    lift = placement["hairpin_above_dynamic_baseline"]
    family = lambda kind: "dynamics" if kind in ("dynamic", "hairpin") else kind
    settings = {k: placement["cue_label"][it["side"]] for k, it in enumerate(items) if it["cue_label"] and not it["fixed"]}
    # text that is set like a tempo mark but is no tempo mark to MuseScore ("Cadenza ...", which arrives
    # as staff text) starts at the height of the tempo marks
    style = ET.parse(style_path).getroot()
    height = lambda key, default: abs(float(style.find(".//" + key).get("y"))) if style.find(".//" + key) is not None else default
    for k, it in enumerate(items):
        if it["kind"] == looks["Tempo"] and it["refs"][0][0] != "Tempo" and it["slot"] == "above" and not it["fixed"]:
            settings[k] = height("tempoPosAbove", 2.0)
    before, text, rnd = {}, mscx_text, 0
    sideways, waiting, over_report = {}, list(over_rests), []
    pressed_over_rest = {}                      # {first measure of a rest: points its later text lacks after the text before it}
    later_in_rest = {}                          # item index -> the entry of over_rests it is the text of
    first_line, given_up, stacked, moved_right, pulled, beside = {}, set(), set(), {}, {}, {}
    frame = lambda key, default: float(style.findtext(".//" + key) or default)
    letter_frame = frame("rehearsalMarkFramePadding", 0.35) + frame("rehearsalMarkFrameWidth", 0.1)
    letter_gap = placement.get("gap_after_letter", 1.0)
    pinned, pinned_at, unpinned, floors, tempo_look = {}, {}, {}, {}, looks["Tempo"]
    tucked, tucked_at, untucked = {}, {}, {}
    beside_tempo, high_pairs, at_start, dodged, not_dodged, room = {}, set(), {}, {}, {}, {}
    after_barline = {}                  # a dynamic with a word before it, moved right so that the word starts after the barline
    carried, moves_first = {}, 0                  # dynamics that come inside a held note, taken to their moment
    under_dynamics, under_tries = {}, Counter()   # hairpins with dynamics inside them that have no room on one line: a line lower than those
    before_dynamic = {}                         # words moved left, off the dynamic after them: how far
    cut_by, cutting = {}, set()                 # hairpins cut by the dynamics inside them: {hairpin: [dynamics]}, and those dynamics
    with_dynamic, with_tries = {}, Counter()      # {a word: the dynamic right before it, on whose line it stands}
    starts_later, start_tries = {}, Counter()     # hairpins that start later, clear of the dynamic before them
    letter_look = looks.get("RehearsalMark")
    lifted = {}
    raised = letter_height_of(style) + placement["tempo_above_letter"]      # the line of a tempo mark that stands over a letter
    start_edge = placement.get("letter_at_system_start", -0.5)             # frame of a letter from the left end of the staff
    start_gap = placement.get("gap_after_letter_at_system_start", 3.0)     # and the tempo mark this far after the frame
    tempo_start = placement.get("tempo_at_system_start", 3.25)             # a tempo mark with no letter, from the left end of the staff
    tempo_at_start = {}
    of = items[0]["of"] if items else 1
    letter_height = height("rehearsalMarkPosAbove", 2.0)                    # MuseScore's own default is 2
    applied, shown, lag = {}, {}, defaultdict(float)
    loose, followers = {}, set()            # where marks with no distance of their own stood; those that followed the others
    over_slurs = {}                         # text above the upper staff held over a raised slur: its least distance

    def word_left(k, at, systems):
        """Where the word before a dynamic ("sempre f") begins on the page, or None."""
        system, d, x, x1 = at
        page = systems[system][0]["page"]
        marks_now, rows_now = pdf_marks(pdf, sp)
        mark = min((m for m in marks_now if m["kind"] == "dynamic" and m["page"] == page), key=lambda m: abs(m["x"] - x) + abs(m["x1"] - x1), default=None)
        want = squeeze(items[k]["words"])
        for row in rows_now:
            if mark is None or row["page"] != page or abs(row["y"] - mark["y"]) > 0.5 * sp:
                continue
            chars = [c for c in row["chars"] if c[2] <= x + 0.2 * sp and c[2] >= x - 2 * sp - len(want) * sp]
            if "".join(c[0] for c in chars).endswith(want):
                return chars[-len(want)][1]
        return None

    def slur_in(system, x, x1, base):
        """Where a raised slur first runs through a dynamic between the staves (its letters from
        1.3 staff spaces above its baseline to 0.5 below), or None. A slur from a note of the
        lower staff up to the upper one crosses that room; the mark goes left of it, or the notes
        of its measure start later (the score has "sempre f" before the slur)."""
        page, top = system[0]["page"], staff_lines(system, 0, of, sp)[0]
        tops = sorted({s_[1] for s_ in slurs if s_[0] == page}, key=lambda t: abs(t - top))
        if not tops or abs(tops[0] - top) >= 10 * sp:
            return None
        # a slur MuseScore drew keeps clear of the dynamics by itself; one that render_part.py raised does not
        mine = [s_[2] for s_ in slurs if s_[0] == page and s_[1] == tops[0] and (len(s_) < 4 or s_[3])]
        lo, hi = (top - (base + 0.5 * sp)) / sp, (top - (base - 1.3 * sp)) / sp
        hits = [px for pts in mine for px, h in pts if x - 0.1 * sp <= px <= x1 + 0.1 * sp and lo <= h <= hi]
        return min(hits) if hits else None

    def aim(k, at, target):
        """The distance to write for a mark that the page shows at `at`, so that it comes to `target`.
        A mark that stands beyond its own distance is held there by the notes: adding the
        difference to what is written would leave it where it is, round after round.

        What is written and what the page shows can differ by a fixed amount (`lag`): over a
        one-line staff a mark stands two staff spaces lower on the page than its distance says,
        because the box of such a staff in the layout begins two spaces above the line. Adding
        the difference takes care of that as long as the mark follows. A mark that is held up
        by something under it does not follow: its distance was raised and the page shows it
        where it was. Each further round would then add the same small difference and nothing
        would move until the distance had crept past the place where the mark is held. For such
        a mark the target itself is written, with the lag that the other marks of its side have
        shown."""
        have = settings.get(k, at)
        if have <= at + tol:
            return target
        step = have + target - at
        was = shown.get(k)                      # (distance written, place on the page) one round earlier
        if (was is not None and have > was[0] + tol and abs(at - was[1]) <= tol and target > at + tol
                and items[k]["kind"] != "hairpin"):
            step = max(step, target + lag[items[k]["slot"]])
        return step

    def shift(k, by):
        """Move a mark sideways by so many points from where the page shows it. A sideways move is
        only written for a mark that has a distance set; one that lost its distance since stands
        where MuseScore puts it, and starts from there."""
        sideways[k] = (sideways.get(k, 0) if k in settings else 0) + by / sp

    while True:
        rnd += 1
        text = apply(mscx_text, items, settings, placement, sideways, set(pinned) | set(tucked) | set(before_dynamic), room, starts_later, cutting)
        shown = {k: (v, found[k][1]) for k, v in applied.items() if k in found} if rnd > 1 else {}
        applied = dict(settings)
        pdf, systems = render(text)
        found, unmatched = measure(items, pdf, systems, sp)
        for k, v in applied.items():            # how far the page stays behind what is written, side by side
            if k in found and items[k]["kind"] != "hairpin" and not items[k]["line"]:
                lag[items[k]["slot"]] = max(lag[items[k]["slot"]], v - found[k][1])
        for k, (system, d, x, x1) in found.items():
            if not slurs or items[k]["slot"] != "above" or items[k]["kind"] in ("dynamic", "hairpin"):
                continue
            page, top = systems[system][0]["page"], staff_lines(systems[system], 0, of, sp)[0]
            # the slurs of this system: on its page, with the top line it had then nearest to where it is now
            tops = sorted({s_[1] for s_ in slurs if s_[0] == page}, key=lambda t: abs(t - top))
            mine = [s_ for s_ in slurs if s_[0] == page and tops and s_[1] == tops[0] and abs(tops[0] - top) < 10 * sp]
            under = [h for s_ in mine for px, h in s_[2] if x - 0.3 * sp <= px <= x1 + 0.3 * sp and h > 0]
            if under:
                need = max(under) + 0.6                     # the baseline 0.6 staff spaces over the slur
                look = items[k]["kind"]
                if isinstance(look, tuple) and len(look) == 3 and re.search("[gjpqy,(]", items[k]["text"]):
                    need = max(need, max(under) + DESCENDER * look[2] / sp + 0.3)     # letters that reach below the baseline clear it by 0.3
                if need > over_slurs.get(k, 0) + tol:
                    over_slurs[k] = need
        # A dynamic inside a hairpin ("sf < sf < ff" with one hairpin from the first sf to the ff): the
        # dynamic stands on the line of the hairpin and cuts it, with white behind its letters, as the
        # composer's score has it. MuseScore by itself puts the hairpin under such a dynamic, and
        # takes the dynamics at the two ends of the hairpin down with it. How low the dynamic has to
        # stand for its note is read now, while MuseScore still keeps it clear of that note. Where a
        # piece of the hairpin would come out too short to be read, the hairpin goes under.
        just_cut = set()                        # the systems in which that was found now: their marks go back to their places first
        for k, (system, d, x, x1) in found.items():
            if items[k]["kind"] == "hairpin" and not items[k]["line"] and not items[k]["fixed"] and k not in under_dynamics and k not in cut_by:
                within = [j for j, (s2, d2, a, b) in found.items() if items[j]["kind"] == "dynamic" and s2 == system
                          and items[j]["slot"] == items[k]["slot"] and a > x + 0.5 * sp and b < x1 + 0.2 * sp]
                if not within:
                    continue
                at = sorted(found[j][2:4] for j in within)
                edges = [x] + [e for pair in at for e in pair] + [x1]
                if min(q - p for p, q in zip(edges[0::2], edges[1::2])) < CUT_PIECE * sp or any(items[j]["fixed"] for j in within):
                    under_dynamics[k] = within
                    continue
                cut_by[k] = within
                just_cut.add(system)
                for j in within:
                    cutting.add(j)
                    settings[j] = floors[j] = found[j][1]
        if rnd == 1:
            # two dynamics of one moment ("mf" and "sf"): the second follows the first
            for k in sorted(found):
                j = k + 1
                if (j in found and all(items[i]["kind"] == "dynamic" and not items[i]["fixed"] for i in (k, j)) and items[j]["measure"] == items[k]["measure"]
                        and items[j]["slot"] == items[k]["slot"] and found[j][2] < found[k][3] - 0.5 * sp and abs(sum(found[j][2:]) - sum(found[k][2:])) < sp):
                    move = found[k][3] - found[j][2] + 0.8 * sp
                    shift(j, move)
                    settings.setdefault(j, found[j][1])
                    carried[j] = move / sp
                    moves_first += 1
            for num, name, share in inside:
                k = next((k for k in sorted(found) if items[k]["kind"] == "dynamic" and items[k]["measure"] == num and items[k]["text"].split()[-1:] == [name]
                          and k not in sideways and not items[k]["fixed"]), None)
                box = next((b for s_ in systems for b in s_ if b["first"] <= num <= b["last"]), None)
                if k is not None and box:
                    system, d, x, x1 = found[k]
                    move = share * (box["x1"] - x) - 0.5 * (x1 - x)
                    if move > sp:
                        shift(k, move)
                        settings.setdefault(k, d)
                        carried[k] = move / sp
                        moves_first += 1
            # two dynamics of one measure so near to each other that they read as one mark ("p" on the
            # first beat of a held note and "mf" on its second: "pmf"): the later one moves on
            place = lambda k: tuple(v + carried.get(k, 0) * sp for v in found[k][2:4])
            for k in sorted(found, key=lambda k: found[k][2]):
                if items[k]["kind"] != "dynamic" or items[k]["fixed"]:
                    continue
                ahead = [place(j)[1] for j in found if j != k and items[j]["kind"] == "dynamic" and items[j]["measure"] == items[k]["measure"]
                         and items[j]["slot"] == items[k]["slot"] and found[j][0] == found[k][0] and abs(found[j][1] - found[k][1]) < 1.5
                         and place(j)[0] < place(k)[0]]
                move = max(ahead, default=-1e9) + DYNAMICS_APART * sp - place(k)[0]
                if 0.05 * sp < move < 6 * sp:
                    shift(k, move)
                    settings.setdefault(k, found[k][1])
                    carried[k] = carried.get(k, 0) + move / sp
                    moves_first += 1
        groups = defaultdict(list)
        for k, (system, d, x, x1) in found.items():
            if k in under_dynamics:
                continue
            up = lift if items[k]["side"] == "below" else -lift     # the dynamics baseline the hairpin belongs to
            # the word of a crescendo line stands a little lower than the dynamic it follows: MuseScore
            # puts it so after a dynamic on the same note ("p cresc. - - -")
            drop = placement["line_below_dynamic_baseline"] * (1 if items[k]["side"] == "below" else -1)
            groups[("dynamics" if items[k]["line"] else family(items[k]["kind"]), items[k]["slot"], system)].append(
                (d + up if items[k]["kind"] == "hairpin" else d - drop if items[k]["line"] else d, k))
        moves, lines, fresh = moves_first + len(just_cut), {}, set(carried) if moves_first else set()
        moves_first = 0
        stacked.clear()                     # what the report says about stacked text is what the last round found
        for o in sorted(waiting, key=lambda o: (o["rest_start"], o["measure"])):
            # the text of a later measure of a rest is attached to the rest's first measure, and goes to
            # its own place below: it is no mark of the beginning of the system ("rit." two measures early)
            k = next((k for k, it in enumerate(items) if it["measure"] == o["rest_start"] and it["text"] == o["text"]
                      and k in found and k not in sideways and not it["fixed"] and k not in later_in_rest), None)
            if k is not None:
                later_in_rest[k] = o
        # A rehearsal letter and the tempo mark of its measure: the letter first, then the tempo
        # mark after a gap. (MuseScore can do this by itself, tempoAlignRightOfRehearsalMark, but
        # it then moves the tempo mark or not depending on where the letter stands, and the two
        # start to push each other when the letter is set on the tempo mark's line; the house
        # style turns it off.) At the start of a system the letter stands at the left end of the
        # staff, over the clef (MuseScore puts it over the first note, right of clef and key
        # signature), and the tempo mark follows after a wider gap. This is where the hand-made
        # parts have them; it also gives a long tempo mark the whole width of its measure.
        moved_now = set()
        for r, (rs, rd, rx, rx1) in sorted(found.items()):
            if items[r]["refs"][0][0] != "RehearsalMark" or items[r]["slot"] != "above" or items[r]["fixed"] or r in pinned:
                continue
            first = items[r]["measure"] == systems[rs][0]["first"] and items[r]["begins"]       # (not one over a beat inside the measure)
            target = rx
            if first:
                target = systems[rs][0]["x0"] + (start_edge + letter_frame) * sp
                if abs(rx - target) > 0.1 * sp:
                    shift(r, target - rx)
                    settings.setdefault(r, letter_height)
                    moved_now.add(r)
                    moves += 1
                at_start[r] = rs
            for t, (ts, td, tx, tx1) in sorted(found.items()):
                if (items[t]["kind"] != tempo_look or items[t]["slot"] != "above" or items[t]["fixed"] or ts != rs
                        or items[t]["measure"] != items[r]["measure"] or items[t]["begins"] != items[r]["begins"] or t in later_in_rest):
                    continue
                want = target + (rx1 - rx) + (letter_frame + (start_gap if first else letter_gap)) * sp
                if abs(tx - want) > 0.1 * sp:
                    shift(t, want - tx)
                    settings.setdefault(t, height("tempoPosAbove", 2.0))
                    moved_now.add(t)
                    moves += 1
        # A tempo mark that begins a system and has no letter beside it stands over the clef, as in
        # the hand-made parts. (MuseScore puts it over the first note or rest, right of clef, key
        # signature and time signature.)
        lettered = {items[r]["measure"] for r in range(len(items)) if items[r]["refs"][0][0] == "RehearsalMark" and items[r]["slot"] == "above" and items[r]["begins"]}
        opened = set()
        for t, (ts, td, tx, tx1) in sorted(found.items(), key=lambda kv: (kv[1][0], kv[1][2])):
            if t in later_in_rest:
                continue
            it = items[t]
            if (it["kind"] != tempo_look or it["slot"] != "above" or it["fixed"] or not it["begins"] or t in pinned or t in tucked
                    or it["measure"] != systems[ts][0]["first"] or it["measure"] in lettered or ts in opened):
                continue
            opened.add(ts)                              # one mark to a system: a second one at the same place stays where it is
            want = systems[ts][0]["x0"] + tempo_start * sp
            if abs(tx - want) > 0.1 * sp:
                shift(t, want - tx)
                settings.setdefault(t, height("tempoPosAbove", 2.0))
                moved_now.add(t)
                moves += 1
            tempo_at_start[t] = ts
        # text over a multi-measure rest: to the place of its own measure
        moved_here, ends = [], {}
        for o in sorted(waiting, key=lambda o: (o["rest_start"], o["measure"])):
            k = next((k for k in sorted(later_in_rest) if later_in_rest[k] is o and k in found and k not in sideways), None)
            if k is None:
                over_report.append("'%s' of m. %d not found over the rest that starts at m. %d" % (o["text"], o["measure"], o["rest_start"]))
                continue
            moved_here.append((k, o))
        for k, o in moved_here:
            box = next(b for s in systems for b in s if b["first"] == o["rest_start"])
            system, d, x, x1 = found[k]
            # from where the rest begins (the text stands there now, right of clef and key at a
            # system start) to the end of its measure
            target = x + (o["measure"] - o["rest_start"]) / o["rest_length"] * (box["x1"] - x)
            # after the text of its kind that stands before it over the same rest (the text of the
            # rest's own first measure, or one that was just placed): two texts over a short rest
            # follow each other on one line, they do not sit on top of each other
            key = (o["rest_start"], items[k]["kind"], items[k]["slot"])
            if key not in ends:
                first = [found[k2][3] for k2, it in enumerate(items) if k2 in found and k2 not in [m for m, _ in moved_here]
                         and found[k2][0] == system and it["measure"] == o["rest_start"] and it["kind"] == items[k]["kind"]
                         and it["slot"] == items[k]["slot"]]
                ends[key] = max(first) if first else None
            if ends[key] is not None:
                target = max(target, ends[key] + placement["gap_between_texts"] * sp)
            limit_x = box["x1"] - (x1 - x) - sp / 2
            # a rehearsal letter at the barline after the rest: the text ends clear of its frame, or
            # MuseScore lifts the letter over the text and off its line
            for r, (rs, rd, rx, rx1) in found.items():
                if items[r]["refs"][0][0] == "RehearsalMark" and rs == system and items[r]["measure"] == box["last"] + 1:
                    limit_x = min(limit_x, rx - (letter_frame + letter_gap) * sp - (x1 - x))
            # no room for the gap before it: the rest has to be longer (render_part.py sees to it)
            if ends[key] is not None and ends[key] + placement["gap_between_texts"] * sp > max(limit_x, x) + 0.1 * sp:
                pressed_over_rest[o["rest_start"]] = max(pressed_over_rest.get(o["rest_start"], 0.0),
                                                         ends[key] + placement["gap_between_texts"] * sp - max(limit_x, x))
            target = max(min(target, limit_x), x)
            ends[key] = target + (x1 - x)
            sideways[k] = (target - x) / sp
            settings.setdefault(k, d)           # one offset carries both directions: keep the height it has
            moves += 1
        if right_edge is not None:          # text that sticks out past the right margin: back onto the page
            for k, (system, d, x, x1) in sorted(found.items()):
                it = items[k]
                if (it["kind"] in ("dynamic", "hairpin") or it["line"] or it["kind"] == tempo_look or it["refs"][0][0] == "RehearsalMark"
                        or it["fixed"] or k in pinned or k in pulled):
                    continue
                past, allowed = x1 - right_edge, edge_tolerance
                if it["cue_label"] and it.get("of") == 2:       # between two staves the last barline goes through: a label ends before it
                    own = next((b for b in systems[system] if b["first"] <= it["measure"] <= b["last"]), None)
                    if own and own is systems[system][-1]:
                        past, allowed = min(x1 - own["x1"] + 0.6 * sp, x - own["x0"] - 0.5 * sp), 0.2 * sp
                if past > allowed:
                    pulled[k] = past / sp
                    sideways[k] = sideways.get(k, 0) - pulled[k]
                    settings.setdefault(k, d)
                    moves += 1
        waiting = []
        # text that starts right beside the frame of a rehearsal letter, at its height: a little to the right
        for r, (rs, rd, rx, rx1) in sorted(found.items()):
            if items[r]["refs"][0][0] != "RehearsalMark":
                continue
            edge = rx1 + letter_frame * sp
            for k, (system, d, x, x1) in sorted(found.items()):
                it = items[k]
                if (system != rs or it["slot"] != items[r]["slot"] or it["kind"] in ("dynamic", "hairpin") or it["line"] or it["kind"] == tempo_look
                        or it["refs"][0][0] == "RehearsalMark" or it["fixed"] or k in sideways or k in beside):
                    continue
                # "at its height": the baselines less than two staff spaces apart, so that the text and the
                # frame overlap in height (a text one line under the letter is not beside it)
                if rx1 <= x < edge + letter_gap * sp - 0.1 and abs(d - rd) < 2.0:
                    own = next(b for s in systems for b in s if b["first"] <= it["measure"] <= b["last"])
                    move = edge + letter_gap * sp - x
                    if x + move < own["x1"] - sp and x1 + move <= systems[system][-1]["x1"]:
                        sideways[k] = move / sp
                        beside[k] = r
                        settings.setdefault(k, d)
                        moves += 1
        # Italic text that MuseScore has put on top of bold text set like a tempo mark ("Tacet al
        # fine" over "Cadenza ...": two staff texts, and the one laid out later goes over
        # everything that is already there). The italic text is put on its own line by the staff
        # and held there, and the bold text goes over it, as a real tempo mark does.
        for t, (ts, td, tx, tx1) in list(found.items()):
            if (items[t]["kind"] != tempo_look or items[t]["refs"][0][0] == "Tempo" or items[t]["slot"] != "above"
                    or items[t]["fixed"] or t in tucked.values()):
                continue
            for i, (us, ud, ux, ux1) in list(found.items()):
                o = items[i]
                if (us != ts or o["slot"] != "above" or o["fixed"] or o["line"] or not isinstance(o["kind"], tuple) or not o["kind"][1] or o["kind"][0]
                        or ux > tx1 + sp or tx > ux1 + sp or ud < td + 1 or i in sideways or i in tucked or i in untucked):
                    continue
                base = height("staffTextPosAbove", 2.0)
                tucked[i], tucked_at[i] = t, rnd
                settings[i] = base
                floors[t] = base + placement.get("tempo_above_text", 3.1)
                settings[t] = max(settings.get(t, td), floors[t])
                fresh |= {t, i}
                moves += 1
        for i, t in list(tucked.items()):               # held text no longer keeps clear of things by itself: check
            if i not in found or rnd == tucked_at[i]:
                continue
            us, ud, ux, ux1 = found[i]
            em = items[i]["kind"][2] / sp
            staff = systems[us][0]["y"]
            hit = printed_in(pdf, systems[us][0]["page"], ux - sp / 2, ux1 + sp / 2, staff - (ud + 0.75 * em) * sp,
                             staff - (ud - 0.2 * em) * sp, (ux, ux1, staff - ud * sp), sp)
            if hit:
                del tucked[i]                           # something runs into it: back to MuseScore, above the bold text
                untucked[i] = hit
                settings.pop(i, None)
                floors.pop(t, None)
                settings[t] = height("tempoPosAbove", 2.0)
                moves += 1
        # a rehearsal letter that MuseScore has put above a tempo mark comes down to the staff
        # (not where a text of a later measure of the rest leaves for its own place only now: it
        # stood under them both, and what it held up comes down by itself)
        leaving = {found[k][0] for k, _ in moved_here}
        for t, (ts, td, tx, tx1) in list(found.items()):
            if ts in leaving and items[t]["measure"] in {o["rest_start"] for _, o in moved_here}:
                continue
            if items[t]["kind"] != tempo_look or items[t]["slot"] != "above" or items[t]["fixed"] or t in moved_now:
                continue
            end = tx1 + (5 * tempo_look[2] if items[t]["full"] != items[t]["head"] else 0)     # the metronome mark after the words
            for r, (rs, rd, rx, rx1) in list(found.items()):
                # a letter under the words of the tempo mark or at its barline, standing a line above it;
                # one that stands beside the tempo mark, on its line, is left there
                # (a letter that was raised to the line of its own tempo mark is not such a letter: when
                # that tempo mark comes down again, the letter comes down with it, further on)
                if (items[r]["refs"][0][0] != "RehearsalMark" or items[r]["slot"] != "above" or rs != ts or rx1 < tx - 2 * sp or rx > end + sp
                        or items[r]["fixed"] or r in pinned or r in unpinned or rd < td + 2 or r in floors):
                    continue
                pinned[r], pinned_at[r] = t, rnd        # the letter at its place by the staff, whatever is over it
                settings[r] = letter_height
                floors[t] = letter_height + placement["tempo_above_letter"]     # and the tempo mark no nearer than this
                settings[t] = max(settings.get(t, td), td, floors[t])
                fresh |= {r, t}
                moves += 1
                # the other letters of the system were lined up with this one while it stood above
                # the tempo mark: they go back to where MuseScore puts them, by the staff
                for k2, (s2, d2, x2, x12) in found.items():
                    if (k2 != r and s2 == rs and items[k2]["refs"][0][0] == "RehearsalMark" and items[k2]["slot"] == items[r]["slot"]
                            and k2 not in pinned and not items[k2]["fixed"] and k2 in settings):
                        if k2 in sideways:
                            settings[k2] = letter_height    # it keeps its place sideways, which is written with its height
                        else:
                            del settings[k2]
                        floors.pop(k2, None)
                        fresh.add(k2)
                for key in [key for key in first_line if key[2] == rs and key[0] == items[r]["kind"] and key[1] == items[r]["slot"]]:
                    first_line.pop(key, None)
        # A letter and the tempo mark beside it have one baseline ("E Meno mosso"): the letter at the
        # barline of a tempo mark, which stands to the left of it, and the first letter after a
        # tempo mark in its system ("Allegro vivace ... A"). Whichever of the two stands lower
        # goes up to the other. A letter that stands a whole line above the tempo mark is the
        # case above; a letter after a tempo mark that stands up on the line of a mark over a
        # letter stays by the staff.
        beside_tempo.clear()
        high_pairs.clear()
        for t, was in list(lifted.items()):             # what held a tempo mark up to its letter last round is asked again
            if floors.get(t) == was:
                del floors[t]
            del lifted[t]
        letters = sorted((found[r][2], r) for r in found if items[r]["refs"][0][0] == "RehearsalMark" and items[r]["slot"] == "above"
                         and r not in pinned and not items[r]["fixed"])
        tempos = sorted((found[t][2], t) for t in found if items[t]["kind"] == tempo_look and items[t]["slot"] == "above")
        pairs = []
        for tx, t in tempos:                                    # at its barline
            for rx, r in letters:
                if (found[r][0] == found[t][0] and items[r]["measure"] == items[t]["measure"] and rx <= tx and r not in beside_tempo
                        and (found[r][1] <= found[t][1] + 2 or r in floors)):
                    beside_tempo[r] = t
                    pairs.append((r, t))
                    if max(found[t][1], floors.get(t, 0)) >= raised - tol:
                        high_pairs.add(r)       # up on the line of a tempo mark over a letter: not the line of the other letters
        for tx, t in tempos:                                    # the first letter after it
            later = [x for x, t2 in tempos if found[t2][0] == found[t][0] and x > tx]
            after = [(rx, r) for rx, r in letters if found[r][0] == found[t][0] and rx > tx and items[r]["measure"] > items[t]["measure"]
                     and (not later or rx < min(later))]
            if not after:
                continue
            r = min(after)[1]
            if (r in beside_tempo or max(found[t][1], floors.get(t, 0)) >= raised - tol or abs(found[r][1] - found[t][1]) > 2
                    or any(r2 in found and items[r2]["measure"] > items[t]["measure"] and found[r2][0] == found[t][0]
                           and found[r2][2] < found[r][2] for r2 in pinned)):
                continue
            beside_tempo[r] = t
            pairs.append((r, t))
        for r, t in pairs:
            rd, td = found[r][1], found[t][1]
            if r in fresh or t in fresh or r in moved_now or t in moved_now or abs(rd - td) <= tol:
                continue
            held = rd > td and r in settings and settings[r] <= td + tol    # asked down to the tempo mark, and the notes keep it up
            if (td > rd or r in floors) and not held:
                # up to the tempo mark; or, raised before, down again with a tempo mark that came down
                settings[r] = aim(r, rd, td)
                floors[r] = td
                fresh.add(r)
            elif not items[t]["fixed"]:
                # the letter is held higher by the notes: the tempo mark goes up to it
                settings[t] = aim(t, td, rd)
                if rd > floors.get(t, 0):
                    floors[t] = lifted[t] = rd
                fresh.add(t)
            else:
                continue
            moves += 1
        for r in [r for r in floors if items[r]["refs"][0][0] == "RehearsalMark" and r not in beside_tempo]:
            del floors[r]                               # no longer beside a tempo mark: one of the other letters again
            if r not in sideways:
                settings.pop(r, None)
        # A dynamic between the two staves of a harp or piano part that a bracket or an arpeggio
        # line through both staves runs into (MuseScore centers it under the chord, and the line
        # stands just left of the chord): to the left of the line, where the hand-made part has it.
        # A stem of notes beamed across the staves is such a line too, and so is an accidental the
        # letters run into (a note on ledger lines under the upper staff: the score has the
        # dynamic before it). At the start of a measure there is no room left of it: the notes of
        # that column start later, by as much as the mark needs (the score has it so), and the
        # mark moves left in the next round.
        if of == 2:
            for k, (system, d, x, x1) in sorted(found.items()):
                if items[k]["kind"] != "dynamic" or items[k]["slot"] != "below" or items[k]["fixed"] or k in not_dodged:
                    continue
                base = staff_lines(systems[system], 0, of, sp)[1] + d * sp
                edge, what = None, None
                if not items[k]["words"]:
                    edge = upright_in(pdf, systems[system][0]["page"], x - 0.2 * sp, x1 + 0.2 * sp, base - 1.3 * sp, base + 0.5 * sp, sp)
                    what = "a line through both staves"
                    if edge is None and k not in dodged:
                        edge, what = accidental_in(pdf, systems[system][0]["page"], x, x1, base, sp), "an accidental"
                if edge is None and k not in dodged:
                    if items[k]["words"]:               # the word before the dynamic is part of the mark: from where it begins
                        x = word_left(k, found[k], systems) or x
                    edge, what = slur_in(systems[system], x, x1, base), "a slur"
                    if edge is not None and k in room:
                        # the slurs were read before the text was placed: where room was made before the
                        # notes of this measure, the slur from its first note now starts that much later
                        edge += room[k] * sp
                if edge is None:
                    continue
                own = next(b for s2 in systems for b in s2 if b["first"] <= items[k]["measure"] <= b["last"])
                # how far left the mark may go: half a staff space after the barline, after the clef and
                # key at the start of a system, and for a word before a dynamic 0.75 after the barline
                # (where the block below would move it back to)
                floor = own["x0"] + sp / 2
                if own is systems[system][0]:
                    top_s, bottom_s = staff_lines(systems[system], 0, of, sp)[0], staff_lines(systems[system], of - 1, of, sp)[1]
                    starts = music_starts(pdf, systems[system][0]["page"], own["x0"], own["x1"], top_s - 10 * sp, bottom_s + 10 * sp, sp)
                    if starts is not None:
                        floor = max(floor, starts + 0.5 * sp)
                if items[k]["words"]:
                    floor = max(floor, own["x0"] + 0.75 * sp)
                move = (edge - 0.6 * sp) - x1
                if k not in dodged and k not in room and items[k]["begins"] and x + move < floor:
                    room[k] = math.ceil(((floor - (x + move)) / sp + 0.2) * 10) / 10
                    not_dodged.pop(k, None)
                    moves += 1
                    continue
                if k in dodged or x + move < floor:
                    not_dodged[k] = what                            # moved once already, or no room left of it: leave it
                    continue
                dodged[k] = move / sp
                shift(k, move)
                settings.setdefault(k, d)
                fresh.add(k)
                moves += 1
        # A dynamic with a word before it ("subito mp") stands at its note with the word to its left;
        # where the word would reach back over the barline, or into a dynamic, a hairpin or text
        # before it on its line, the two move right until the word starts 0.75 staff spaces after
        # the barline and a staff space after the mark before it (0.6 looked touching: the italic
        # f leans out). At the start of a system it starts after the clef and key signature.
        # (MuseScore keeps a dynamic off the barline by itself only while it has no offset of its
        # own; once its distance is written it no longer does, so this is checked every round)
        worded = [k for k in found if items[k]["words"] and not items[k]["fixed"]]
        if worded:
            marks_now, rows_now = pdf_marks(pdf, sp)
            for k in worded:
                system, d, x, x1 = found[k]
                page = systems[system][0]["page"]
                # (the dynamic of this item on the page: the one at its place from left to right, and,
                # where two staves or systems of a page have a dynamic at the very same place, the
                # one on its own line: two staves in unison print "p" one under the other)
                top_k, bottom_k = staff_lines(systems[system], items[k]["staff"], of, sp)
                line_k = bottom_k + d * sp if items[k]["side"] == "below" else top_k - d * sp
                mark = min((m for m in marks_now if m["kind"] == "dynamic" and m["page"] == page),
                           key=lambda m: (abs(m["x"] - x) + abs(m["x1"] - x1), abs(m["y"] - line_k)), default=None)
                want = squeeze(items[k]["words"])
                left = None
                for row in rows_now:
                    if mark is None or row["page"] != page or abs(row["y"] - mark["y"]) > 0.5 * sp:
                        continue
                    chars = [c for c in row["chars"] if c[2] <= x + 0.2 * sp and c[2] >= x - 2 * sp - len(want) * sp]
                    if "".join(c[0] for c in chars).endswith(want):
                        left, word = chars[-len(want)][1], {c[1] for c in chars[-len(want):]}
                if left is None:
                    continue
                own = next(b for s2 in systems for b in s2 if b["first"] <= items[k]["measure"] <= b["last"])
                # what stands on the same line to its left: a dynamic before it ("mf subito p") or the
                # end of a hairpin (whose middle is 0.46 staff spaces over the baseline), or text
                line = lambda m_: m_["y"] + (placement["hairpin_above_dynamic_baseline"] * sp if m_["kind"] == "hairpin" else 0)
                # (before it: what begins to the left of the word. Once the two have moved right, a
                # hairpin that begins after the dynamic's note begins to the left of the dynamic
                # itself: counted as "before it", it sent the word past the end of that hairpin,
                # and a word in the last measure of a system 49 pt past the margin)
                left_of = [m_["x1"] for m_ in marks_now if m_["page"] == page and m_ is not mark and m_["x"] < min(left, mark["x"] - 0.1 * sp)
                           and m_["x1"] > own["x0"] - 3 * sp and abs(line(m_) - mark["y"]) < 0.8 * sp]
                left_of += [c[2] for row in rows_now if row["page"] == page and abs(row["y"] - mark["y"]) < 0.5 * sp
                            for c in row["chars"] if c[1] not in word and c[1] < min(left, mark["x"]) and c[2] > own["x0"] - 3 * sp]
                limit = max([own["x0"] + 0.75 * sp] + [b + 1.0 * sp for b in left_of])
                if own is systems[system][0]:
                    # the first measure of a system begins with the clef and key signature: the word
                    # starts half a staff space after them
                    top_s, bottom_s = staff_lines(systems[system], 0, of, sp)[0], staff_lines(systems[system], of - 1, of, sp)[1]
                    starts = music_starts(pdf, page, own["x0"], own["x1"], top_s - 10 * sp, bottom_s + 10 * sp, sp)
                    if starts is not None:
                        limit = max(limit, starts + 0.5 * sp)
                if left < limit - tol * sp:
                    move = limit - left
                    after_barline[k] = after_barline.get(k, 0) + move / sp
                    shift(k, move)
                    settings.setdefault(k, d)
                    fresh.add(k)
                    moves += 1
        # A hairpin right after a dynamic on its line ("pp >", "subito mp <"): MuseScore starts it
        # where the letters end by their advance width, and an italic f or p reaches past that, so
        # the open end of a diminuendo runs into the letters, or a crescendo touches them. (A
        # dynamic that was moved to the right, as above, takes MuseScore's hairpin along to
        # exactly its end.) Where less than HAIRPIN_GAP_MIN of white is left, the hairpin starts
        # later, its end staying where it is, until HAIRPIN_GAP is left.
        pins = [k for k in found if items[k]["kind"] == "hairpin" and not items[k]["line"] and not items[k]["fixed"] and start_tries[k] < 3]
        if pins:
            marks_now = pdf_marks(pdf, sp)[0]
            for k in pins:
                system, d, x, x1 = found[k]
                page = systems[system][0]["page"]
                hp = min((m_ for m_ in marks_now if m_["kind"] == "hairpin" and m_["page"] == page), key=lambda m_: abs(m_["x"] - x), default=None)
                if hp is None or abs(hp["x"] - x) > 0.5:
                    continue
                before_it = [m_ for m_ in marks_now if m_["kind"] == "dynamic" and m_["page"] == page and abs(m_["y"] - lift * sp - hp["y"]) < 0.8 * sp
                             and hp["x"] - 1.5 * sp < m_["x1"] <= hp["x"] + 0.6 * sp and m_["x"] < hp["x"]]
                if not before_it:
                    continue
                dyn = max(before_it, key=lambda m_: m_["x1"])
                if hp["x"] - dyn["x1"] > 0.8 * sp:          # by the advance width alone far enough: no need to look
                    continue
                white = ink_gap(pdf, page, (dyn["x"] + dyn["x1"]) / 2, min(hp["x1"], hp["x"] + 1.5 * sp), hp["y"], sp)
                if white < HAIRPIN_GAP_MIN * sp:
                    starts_later[k] = starts_later.get(k, 0) + (HAIRPIN_GAP * sp - white) / sp
                    start_tries[k] += 1
                    up = lift if items[k]["side"] == "below" else -lift
                    settings.setdefault(k, d + up)
                    moves += 1
        for r, t in list(pinned.items()):               # a pinned letter no longer keeps clear of things by itself: check
            if r not in found or rnd == pinned_at[r]:
                continue
            rs, rd, rx, rx1 = found[r]
            em = items[r]["kind"][2] / sp               # the frame around the letter reaches this far, in staff spaces
            staff = systems[rs][0]["y"]
            hit = printed_in(pdf, systems[rs][0]["page"], rx - sp, rx1 + sp, staff - (rd + 0.9 * em + 0.7) * sp,
                             staff - (rd - 0.25 * em - 0.7) * sp, (rx, rx1, staff - rd * sp), sp)
            if hit:
                del pinned[r]                           # something runs into it: give the letter back to MuseScore
                unpinned[r] = hit
                if r not in sideways:
                    settings.pop(r, None)
                if t not in pinned.values():
                    floors.pop(t, None)
                    settings.pop(t, None)
                moves += 1
        for k, within in under_dynamics.items():
            if k not in found or not any(j in found for j in within):
                continue
            up = lift if items[k]["side"] == "below" else -lift
            at, line = found[k][1] + up, max(found[j][1] for j in within if j in found) + placement.get("hairpin_under_dynamics", 2.2)
            if abs(at - line) > tol and under_tries[k] < 6:
                settings[k] = aim(k, at, line)
                under_tries[k] += 1
                fresh.add(k)
                moves += 1
        # A word that begins right after a dynamic ("f leger", "p sub.") is read with it and stands on
        # its line. MuseScore keeps the two together by itself, except where a hairpin follows in the
        # measure (render_part.py takes such a word off the line of the dynamics, or a hairpin that
        # begins under it would run through it). Lowering the word is safe: it
        # goes away from the notes.
        for k in found:
            it = items[k]
            if (it["kind"] in ("dynamic", "hairpin") or it["line"] or it["fixed"] or it["cue_label"] or it["slot"] != "below" or it["side"] != "below"
                    or k in with_dynamic or with_tries[k] >= 6):
                continue
            system, d, x, x1 = found[k]
            j = next((j for j in found if items[j]["kind"] == "dynamic" and items[j]["slot"] == "below" and found[j][0] == system and items[j]["staff"] == it["staff"]
                      and items[j]["measure"] == it["measure"] and -0.5 * sp < x - found[j][3] < 2.0 * sp), None)
            if j is None or not (d < found[j][1] - tol and found[j][1] - d < 4.0):
                continue
            # (where a hairpin begins under the word, the word stays over the line of the dynamic and the
            # hairpin, close to the staff, and the hairpin keeps its length: so the composer has it)
            if any(items[h]["kind"] == "hairpin" and items[h]["slot"] == "below" and found[h][0] == system and items[h]["staff"] == it["staff"]
                   and found[h][2] < x1 + 0.5 * sp and found[h][3] > x for h in found):
                continue
            with_dynamic[k] = j
        # A word under the staff that ends just where the dynamic after it begins ("div. ff"): MuseScore
        # puts it a line under the dynamic. Where a little room to the left is free, it goes there
        # and the two stand on one line.
        for k in found:
            it = items[k]
            if (it["kind"] in ("dynamic", "hairpin") or it["line"] or it["fixed"] or it["cue_label"] or it["slot"] != "below" or it["side"] != "below"
                    or k in with_dynamic or k in sideways or with_tries[k]):
                continue
            system, d, x, x1 = found[k]
            j = next((j for j in found if items[j]["kind"] == "dynamic" and items[j]["slot"] == "below" and found[j][0] == system and items[j]["staff"] == it["staff"]
                      and items[j]["measure"] == it["measure"] and -0.5 * sp < x1 - found[j][2] < 1.0 * sp and found[j][2] > x + sp), None)
            if j is None or not d > found[j][1] + 1.5 or system in just_cut:
                continue
            own = next(b for s2 in systems for b in s2 if b["first"] <= it["measure"] <= b["last"])
            others = [found[o][3] for o in found if o != k and found[o][0] == system and items[o]["slot"] == "below" and found[o][2] < x]
            free = x - max([own["x0"] + 0.4 * sp] + [v + 0.5 * sp for v in others])
            move = min(free, x1 - found[j][2] + 0.8 * sp)               # 0.8 staff spaces before the dynamic, or at least 0.5
            if own is systems[system][0] or move < x1 - found[j][2] + 0.5 * sp:
                continue
            foot = staff_lines(systems[system], it["staff"], of, sp)[1] + found[j][1] * sp
            if printed_in(pdf, systems[system][0]["page"], x - move, x1 - move, foot - 2 * sp, foot + 0.7 * sp, (x, x1, foot + (d - found[j][1]) * sp), sp):
                continue
            shift(k, -move)                     # (held there: beside the dynamic MuseScore would still push it under)
            before_dynamic[k] = move / sp
            with_dynamic[k] = j
        for k, j in with_dynamic.items():
            if k in found and j in found and abs(found[k][1] - found[j][1]) > tol and with_tries[k] < 6:
                settings[k] = aim(k, found[k][1], found[j][1])
                with_tries[k] += 1
                fresh.add(k)
                moves += 1
        stale = {found[k][0] for k in moved_now}        # systems in which a letter or tempo mark was just moved sideways
        for key, members in groups.items():
            if key in given_up:
                continue
            if key[2] in stale and key[1] == "above" and key[0] in (tempo_look, letter_look):
                continue                                # what stands over that system is laid out anew next round: line up then
            if key[2] in just_cut and key[0] == "dynamics":
                continue                                # so are the dynamics of a system in which one was found to cut a hairpin
            # a mark that stands over a nearer mark of its kind is stacked on it (two long texts over
            # short measures): it cannot share the line and is left to MuseScore
            # a letter that stands beside a raised tempo mark is on that tempo mark's line (above);
            # the letters by the staff are not lined up with it
            # (nor is a word that stands on the line of the dynamic before it)
            members = [(ref, k) for ref, k in members if k not in high_pairs and k not in with_dynamic]
            # a mark that is held at its place stands where it was put, also in the round in which
            # it was put there and the page still shows it where it was before
            members = [(settings[k] if (k in pinned or k in tucked) and k in settings else ref, k) for ref, k in members]
            if not members:
                continue
            row = []
            for ref, k in sorted(members):
                x, x1 = found[k][2], found[k][3]
                under = [(r2, k2) for r2, k2 in row if ref > r2 + tol and x < found[k2][3] + sp and found[k2][2] < x1 + sp]
                if key[0] != "dynamics" and under:
                    # the hand-made way first: start it after the end of the text it stands over, on that
                    # text's line, if it then still starts in its own measure and ends inside the system
                    before_it = [(r2, k2) for r2, k2 in under if found[k2][2] < x]
                    if before_it and k not in sideways and k not in moved_right and not items[k]["fixed"]:
                        start = max(found[k2][3] for r2, k2 in before_it) + placement["gap_between_texts"] * sp
                        own = next(b for s in systems for b in s if b["first"] <= items[k]["measure"] <= b["last"])
                        if start < own["x1"] - sp and start + (x1 - x) <= systems[key[2]][-1]["x1"]:
                            sideways[k] = (start - x) / sp
                            settings[k] = max(r2 for r2, k2 in before_it)
                            fresh.add(k)
                            moved_right[k] = max(before_it)[1]
                            moves += 1
                            continue
                    # the other way round: the earlier of two words went up, though it ends where the
                    # later one begins ("arco", and "Solo" on the next note). Only the white between
                    # them is missing: the later one starts a little further right, and both stand on
                    # one line. (Tempo marks and letters have rules of their own.)
                    next_to_it = [k2 for r2, k2 in under if found[k2][2] >= x1 - 0.5 * sp]
                    if len(next_to_it) == len(under) == 1 and key[0] not in (tempo_look, letter_look) and not items[k]["cue_label"]:
                        k2 = next_to_it[0]
                        start, wide = x1 + placement["gap_between_texts"] * sp, found[k2][3] - found[k2][2]
                        own = next(b for s in systems for b in s if b["first"] <= items[k2]["measure"] <= b["last"])
                        if (k2 not in sideways and k2 not in moved_right and not items[k2]["fixed"] and start < own["x1"] - sp
                                and start + wide <= systems[key[2]][-1]["x1"]):
                            sideways[k2] = (start - found[k2][2]) / sp
                            settings[k2] = ref
                            fresh.add(k2)
                            moved_right[k2] = k
                            moves += 1
                            row.append((ref, k))
                            continue
                    if k in moved_right and sideways.pop(k, None) is not None:      # it was moved and is stacked again: back
                        settings.pop(k, None)
                        moved_right[k] = None
                        moves += 1
                    if k in settings and k not in sideways:
                        if items[k]["cue_label"]:
                            settings[k] = placement["cue_label"][items[k]["side"]]
                        else:
                            del settings[k]
                            moves += 1
                    stacked.add(k)
                    continue
                row.append((ref, k))
            members = sorted(row, reverse=True)
            before.setdefault(key, members[0][0] - members[-1][0])
            first_line.setdefault(key, members[0][0])
            first_line[key] = max([first_line[key]] + [floors[k] for ref, k in members if k in floors]
                                  + [over_slurs[k] for ref, k in members if k in over_slurs])
            if members[0][0] > first_line[key] + limit + tol:
                # the line keeps moving out: the marks push each other. Back to MuseScore's own places.
                for ref, k in members:
                    if items[k]["cue_label"]:
                        settings[k] = placement["cue_label"][items[k]["side"]]
                    elif k not in sideways:
                        settings.pop(k, None)
                for k in [k for k in cut_by if any(k == m for _, m in members)]:      # no line to cut a hairpin on: it goes under
                    under_dynamics[k] = cut_by.pop(k)
                    cutting.difference_update(under_dynamics[k])
                given_up.add(key)
                moves += 1
                continue
            clusters = []               # marks within reach of the farthest one; a far outlier keeps its own line
            for ref, k in members:
                if clusters and clusters[-1][0][0] - ref <= limit:
                    clusters[-1].append((ref, k))
                else:
                    clusters.append([(ref, k)])
            lines[key] = [(round(cl[0][0], 2), len(cl)) for cl in clusters]
            for cl in clusters:
                # a dynamic or hairpin with no distance of its own that moved since the last round
                # follows the marks that were set (MuseScore lines hairpins and dynamics up with each
                # other): it gets the line written too, or it keeps moving after them by half a step,
                # round after round. (Text is left alone: a letter or tempo mark moves between rounds
                # for reasons of its own, and holding it there put it off its line.)
                for ref, k in cl:
                    if (key[0] == "dynamics" and k not in settings and k in loose and abs(ref - loose[k]) > tol / 2 and not items[k]["fixed"]
                            and k not in fresh and k not in pinned and k not in tucked):
                        settings[k] = ref
                        followers.add(k)
                        moves += 1
                loose.update({k: ref for ref, k in cl if k not in settings})
                free = [ref for ref, k in cl if k not in settings]
                line = max(free) if free else cl[0][0]
                # a mark that stays beyond its own setting is held there by the notes: it sets the line.
                # So does a tempo mark that has to stay clear of a letter under it.
                line = max([line] + [ref for ref, k in cl if k in settings and ref > settings[k] + tol]
                           + [floors[k] for ref, k in cl if k in floors] + [over_slurs[k] for ref, k in cl if k in over_slurs])
                for ref, k in cl:
                    # a mark that was set earlier in this round is where the page shows it only next round
                    # (a letter that was put by the staff under a tempo mark stays there: lined up with a
                    # letter that stands higher it would be back in the words of the tempo mark)
                    if abs(line - ref) > tol and not items[k]["fixed"] and k not in fresh and k not in pinned and k not in tucked:
                        if line > ref and k in beside_tempo and k in floors:
                            # a letter on the line of its tempo mark stays with it: another letter of
                            # the system that is held higher (over a name, say) does not lift it off
                            # that line. Lifted, it came down to its tempo mark in the next round and
                            # went up again in the one after, without end.
                            continue
                        settings[k] = aim(k, ref, line)
                        moves += 1
        if not moves or rnd > rounds:
            break
    if moves:                           # out of rounds: render what was decided last, and say so
        text = apply(mscx_text, items, settings, placement, sideways, set(pinned) | set(tucked) | set(before_dynamic), room, starts_later, cutting)
        pdf, systems = render(text)
    report = dict(rounds=rnd, settled=not moves, marks_given_a_distance=len(settings), lined_up=[], left_alone=over_report,
                  moved_over_rests=["'%s' (m. %d) %.1f staff spaces to the right" % (items[k]["text"], items[k]["measure"], v)
                                    for k, v in sorted(sideways.items()) if k not in moved_right and k not in pulled and k not in beside
                                    and k not in at_start and k not in dodged and k not in after_barline and k not in carried and k not in before_dynamic
                                    and not (items[k]["kind"] == tempo_look and k in beside_tempo.values())],
                  moved_right_of_a_letter=["'%s' (m. %d) %.1f staff spaces to the right of letter %s"
                                           % (items[k]["text"], items[k]["measure"], sideways[k], items[r]["text"])
                                           for k, r in sorted(beside.items()) if k in sideways],
                  moved_left_onto_the_page=["'%s' (m. %d) %.1f staff spaces" % (items[k]["text"], items[k]["measure"], v)
                                            for k, v in sorted(pulled.items())])
    by_family = defaultdict(list)
    for (fam, side, system), found_lines in sorted(lines.items(), key=lambda kv: (str(kv[0][0]), kv[0][2])):
        by_family[(kind_name(fam, cue_look), side)].append((system, found_lines, before[(fam, side, system)]))
    for (name, side), rows in by_family.items():
        several = [r for r in rows if sum(n for _, n in r[1]) > 1]
        report["lined_up"].append(dict(
            kind=name, side=side, marks=sum(n for r in rows for _, n in r[1]),
            systems_with_several=len(several),
            largest_spread_before=round(max([r[2] for r in several] or [0]), 2),
            lines={"system %d" % (system + 1): [d for d, _ in found_lines] if len(found_lines) > 1 else found_lines[0][0]
                   for system, found_lines, _ in rows}))
    for (kind, side, system), in_file, on_page in unmatched:
        what = kind if kind in ("dynamic", "hairpin") else kind_name(kind, cue_look)
        report["left_alone"].append("%s, %s in system %d: %d in the file, %s"
                                    % (what, where(side), system + 1, in_file, "not all found on the page" if on_page is None else "%d found on the page" % on_page))
    for fam, side, system in sorted(given_up, key=str):
        report["left_alone"].append("%s, %s in system %d: the marks push each other, left where MuseScore puts them"
                                    % (kind_name(fam, cue_look), where(side), system + 1))
    report["letters_kept_under_tempo_marks"] = ["%s (m. %d) under '%s'" % (items[r]["text"], items[r]["measure"], items[t]["text"][:30])
                                                for r, t in sorted(pinned.items())]
    # A letter with a tempo mark of its own, kept under the tempo mark of a measure before it: the two
    # texts stand on one line with nothing between them and read as one sentence ("Cédez Un peu à
    # l'aise"). How much further to the right its barline would have to be for "11 Un peu ..." to
    # follow the mark before it on the line: [(measure of the letter, points)].
    report["letters_pressed_by_the_tempo_mark_before"] = [
        (items[r]["measure"] % VIEW_STEP, round(found[t][3] + letter_gap * sp - (found[r][2] - letter_frame * sp), 1))
        for r, t in sorted(pinned.items())
        if r in found and t in found and items[t]["measure"] < items[r]["measure"] and found[t][0] == found[r][0]
        and any(items[k]["kind"] == tempo_look and items[k]["slot"] == "above" and items[k]["measure"] == items[r]["measure"] for k in found)]
    # The same with a letter that nothing had to pin: it stands on the line of the tempo mark before
    # it, but its frame begins right after the last word ("Cédez[11]").
    for r in sorted(found):
        if items[r]["refs"][0][0] != "RehearsalMark" or items[r]["slot"] != "above" or r in pinned:
            continue
        if not any(items[k]["kind"] == tempo_look and items[k]["slot"] == "above" and items[k]["measure"] == items[r]["measure"] for k in found):
            continue                    # (a letter with no words after it stays: nothing reads on)
        for t in found:
            gap = found[r][2] - letter_frame * sp - found[t][3]
            if (items[t]["kind"] == tempo_look and items[t]["slot"] == "above" and found[t][0] == found[r][0] and items[t]["measure"] < items[r]["measure"]
                    and abs(found[t][1] - found[r][1]) < 1.0 and -0.5 * sp < gap < 0.7 * letter_gap * sp):
                report["letters_pressed_by_the_tempo_mark_before"].append((items[r]["measure"] % VIEW_STEP, round(letter_gap * sp - gap, 1)))
    report["texts_pressed_over_a_rest"] = sorted((m % VIEW_STEP, round(v, 1)) for m, v in pressed_over_rest.items())
    # A tempo mark that stands a line higher because the next one of its system begins before it ends:
    # [(its measure, how many points longer the music under it would have to be)].
    over = []
    for k in sorted(stacked):
        if k not in found or items[k]["kind"] != tempo_look or items[k]["slot"] != "above":
            continue
        system, d, x, x1 = found[k]
        real = lambda j: later_in_rest[j]["measure"] if j in later_in_rest else items[j]["measure"]
        after = [(found[j][2] - (letter_frame * sp if items[j]["refs"][0][0] == "RehearsalMark" else 0)) for j in found if j != k and found[j][0] == system
                 and items[j]["slot"] == "above" and found[j][2] > x and real(j) > real(k)
                 and (items[j]["kind"] == tempo_look or items[j]["refs"][0][0] == "RehearsalMark")]
        if after and x1 + letter_gap * sp > min(after):
            over.append((items[k]["measure"] % VIEW_STEP, round(x1 + letter_gap * sp - min(after), 1)))
    report["tempo_marks_over_the_next"] = over
    report["letters_left_above_tempo_marks"] = sorted(items[r]["measure"] for r in unpinned)
    report["text_kept_under_bold_text"] = ["'%s' (m. %d) under '%s'" % (items[i]["text"], items[i]["measure"], items[t]["text"][:30])
                                           for i, t in sorted(tucked.items())]
    report["letters_at_the_left_end_of_a_system"] = sorted(items[r]["measure"] for r in at_start)
    report["tempo_marks_at_the_left_end_of_a_system"] = sorted(items[t]["measure"] for t in tempo_at_start)
    report["letters_on_the_line_of_their_tempo_mark"] = ["%s (m. %d) and '%s'" % (items[r]["text"], items[r]["measure"], items[t]["text"][:30])
                                                         for r, t in sorted(beside_tempo.items())]
    report["dynamics_moved_left_of_a_line"] = ["'%s' (m. %d) %.1f staff spaces" % (items[k]["text"], items[k]["measure"], -v)
                                               for k, v in sorted(dodged.items()) if k not in not_dodged]
    report["text_over_raised_slurs"] = ["'%s' (m. %d)" % (items[k]["text"][:30], items[k]["measure"]) for k in sorted(over_slurs)]
    report["moved_right_of_the_barline"] = ["'%s' (m. %d) %.1f staff spaces" % (items[k]["text"], items[k]["measure"], v)
                                            for k, v in sorted(after_barline.items())]
    report["words_on_the_line_of_their_dynamic"] = ["'%s' (m. %d)" % (items[k]["text"], items[k]["measure"]) for k in sorted(with_dynamic)]
    report["words_moved_left_of_a_dynamic"] = ["'%s' (m. %d) %.1f staff spaces" % (items[k]["text"], items[k]["measure"], v) for k, v in sorted(before_dynamic.items())]
    report["dynamics_inside_a_note"] = ["'%s' (m. %d) %.1f staff spaces" % (items[k]["text"], items[k]["measure"], v) for k, v in sorted(carried.items())]
    beside = sorted((found[k][0], items[k]["slot"], found[k][2], k) for k in found if items[k]["kind"] == "dynamic")
    report["dynamics_as_one"] = [               # what is left of two dynamics that read as one mark, also over a barline
        "'%s' (m. %d) and '%s' (m. %d)" % (items[a]["text"], items[a]["measure"], items[b]["text"], items[b]["measure"])
        for (s1, t1, _, a), (s2, t2, _, b) in zip(beside, beside[1:])
        if (s1, t1) == (s2, t2) and abs(found[a][1] - found[b][1]) < 1.5 and found[b][2] - found[a][3] < 0.4 * sp]
    report["hairpins_under_dynamics"] = ["m. %d" % items[k]["measure"] for k in sorted(under_dynamics) if k in found]
    report["hairpins_cut_by_dynamics"] = ["m. %d (%s)" % (items[k]["measure"], ", ".join(items[j]["text"] for j in within)) for k, within in sorted(cut_by.items()) if k in found]
    report["hairpins_started_later"] = ["m. %d: %.1f staff spaces after the dynamic before it" % (items[k]["measure"], v)
                                        for k, v in sorted(starts_later.items())]
    report["room_made_before_a_dynamic"] = ["'%s' (m. %d): the notes start %.1f staff spaces later" % (items[k]["text"], items[k]["measure"], v)
                                            for k, v in sorted(room.items())]
    for k, what in sorted(not_dodged.items()):
        report["left_alone"].append("m. %d '%s': runs into %s and has no room beside it" % (items[k]["measure"], items[k]["text"], what))
    for i, what in sorted(untucked.items()):
        report["left_alone"].append("m. %d '%s': stays above the bold text beside it, by the staff it would run into %s"
                                    % (items[i]["measure"], items[i]["text"][:30], what))
    for r, what in sorted(unpinned.items()):
        report["left_alone"].append("rehearsal letter %s (m. %d): stays above the tempo mark, by the staff it would run into %s"
                                    % (items[r]["text"], items[r]["measure"], what))
    report["moved_right_to_share_a_line"] = ["'%s' (m. %d) starts after '%s', %.1f staff spaces to the right"
                                             % (items[k]["text"], items[k]["measure"], items[k2]["text"], sideways[k])
                                             for k, k2 in sorted(moved_right.items()) if k2 is not None and k in sideways]
    for k in sorted(stacked):
        if not (moved_right.get(k) is not None and k in sideways):
            report["left_alone"].append("m. %d '%s': stands over another mark of its kind and finds no room on its line; "
                                        "the plan can drop it (text_remove)" % (items[k]["measure"], items[k]["text"][:30]))
    for it in items:
        if it["fixed"]:
            report["left_alone"].append("m. %d '%s': already has its own position in the file" % (it["measure"], it["text"][:30]))
    return text, systems, report
