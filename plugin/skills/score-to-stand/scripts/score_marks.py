"""The marks of a full-score PDF against the MusicXML exported with it (SKILL.md, "What you
need", case 1: the composer's own score, exported from the same file).

Usage:
  score_marks.py SCORE.musicxml SCORE.pdf [--out marks.json]
  survey_score.py SCORE.musicxml OUT_DIR --score-pdf SCORE.pdf     (the same, inside the survey)

To make a score look good, marks are dragged where they read well, and a mark can then be
attached in the file to another staff, measure or note than the one it stands with on the page.
Where the two differ, the parts follow the page [stated]. This script finds where they differ.

The PDF must be vector: staff lines and barlines as lines, dynamics and words as text. A scanned
PDF has none of that, and the script says so. What it reads, page by page:
  staves     five lines (or one, for a percussion line) as long horizontal lines; a system is
             the run of staves its left line joins
  names      the text left of each staff, matched to the parts' names and abbreviations in the
             MusicXML (a part of two staves, harp or piano, has its name between them)
  barlines   vertical lines that begin at a top line and end at a bottom line, at one x, across
             most staves of the system
  marks      dynamics (glyphs of the music font: p f F=mf P=mp ƒ=ff π=pp ∏=ppp Ï=fff) and words
             (text in a text font), each with its box
The systems of the PDF are matched in order with those of the MusicXML (its system and page
breaks); each must have as many measures on the page as in the file. Then every dynamic, word
and rehearsal letter of the file is matched with the same text on the page, near where the
file's own positions (default-x, default-y, relative-x) put it, and compared:
  staff      the staff it is drawn with: a mark between two staves belongs to the staff above
             when it stands below a staff (dynamics) and to the staff below when it stands above
  note       the note it is drawn at: a mark near its own beat is where it belongs; one away from
             it points to the note it stands at, or, over rests or before a barline, to the next
             note; it is elsewhere only when a note lies between the two
  end        a mark attached after the last note of a measure (make_part.py moves it to the start
             of the next measure)
  missing    a mark of the file that is not on the page
A mark the file places by its beat alone, on a beat where its staff has no note, stands in the
score's column for that beat (where the other staves' notes on that beat stand).

Hairpins: on the page, open paths of three points (two ends one above the other, the tip between
them), or two sloped lines where a hairpin goes on after a system break. Each hairpin of the
file (its start and stop, with relative-x, and default-y) is matched with one drawn where those
put it, and compared:
  staff      the staff it is drawn with, as for dynamics
  start      the note it is drawn from: the note in whose place its start stands (from a space and
             a half before the head, or halfway back to the note before where notes stand closer),
             or the note of a dynamic it follows
  end        the last note it is drawn over: one whose head its end passes by 0.7 of a space.
             A hairpin that the file stops at the beat of a note, drawn on under that note, runs
             through it (to the next note or rest, or the barline); one drawn ending well before
             the last note its beats cover ends at that note
Where the page can be read both ways (a start just after a dynamic, an end within a few tenths
of a head), the file's reading stands. A stop on the first beat of a measure that begins a
system ends the hairpin on the system before.
Notes: the noteheads, accidentals and marks are characters of the music font (Finale's fonts
share one layout of them), and a head's baseline is its place on the staff. Every note of the file
is looked for where its default-x and its pitch put it (with its clef and octave sign, by time),
then its head (black, half, whole), accidental, dots and marks (staccato, accent, tenuto, tremolo,
trill, arpeggio) beside it; what the page has and the file does not is listed too. Unpitched
notes are checked for being there only. The notes of the parts always come from the file: a
difference is a question for the composer, not a proposal.
Trills and pedal marks (Ped. ... *): see compare_lines.
Not compared yet: octave signs, pedal brackets, slurs and ties, rests.
"""
import argparse
import collections
import json
import re
import sys
import xml.etree.ElementTree as ET

import pdf_pages

import make_part
import page_clefs
import score_shape

DYN_GLYPHS = {"p": "p", "f": "f", "F": "mf", "P": "mp", "ƒ": "ff", "π": "pp", "∏": "ppp", "Ï": "fff"}
# Finale's music fonts share one layout of characters (read from Maestro; Petrucci, Jazz and the
# others have it too): noteheads, accidentals, and the marks a note carries
HEAD_GLYPHS = {"œ": "black", "˙": "half", "w": "whole", "W": "breve"}
ACC_GLYPHS = {"#": "sharp", "b": "flat", "n": "natural", "‹": "double-sharp", "∫": "flat-flat"}
MARK_GLYPHS = {".": ["staccato"], ">": ["accent"], "-": ["tenuto"], "^": ["strong-accent"], "ﬂ": ["accent", "staccato"],
               "˘": ["accent", "staccato"], "æ": ["tremolo"], "Ÿ": ["trill-mark"], "g": ["arpeggiate"]}
LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
STEPS = "CDEFGAB"
CLEF_REF = {"G": ("G", 4), "F": ("F", 3), "C": ("C", 4), "percussion": ("B", 4)}      # the pitch on the clef's line
MUSIC_FONTS = ("Maestro", "Petrucci", "Jazz", "Engraver Font", "Broadway Copyist")
# The fonts of MuseScore and Dorico, which follow SMuFL, the common layout of characters for music
# fonts. Their characters are read as the ones above (see one_layout).
SMUFL_FONTS = ("Leland", "Bravura", "Petaluma", "Emmentaler", "Gonville", "Gootville", "MScore", "MuseJazz", "FinaleMaestro", "FinaleBroadway",
               "FinaleJazz", "FinaleAsh", "Finale Maestro", "Finale Broadway", "Finale Jazz", "Finale Ash", "Sebastian", "Leipzig")
SMUFL = {0xE520: "p", 0xE522: "f", 0xE52D: "F", 0xE52C: "P", 0xE52F: "ƒ", 0xE52B: "π", 0xE52A: "∏", 0xE530: "Ï",
         0xE0A4: "œ", 0xE0A3: "˙", 0xE0A2: "w", 0xE0A0: "W", 0xE262: "#", 0xE260: "b", 0xE261: "n", 0xE263: "‹", 0xE264: "∫",
         0xE1E7: ".", 0xE4A2: ".", 0xE4A3: ".", 0xE4A0: ">", 0xE4A1: ">", 0xE4A4: "-", 0xE4A5: "-", 0xE4AC: "^", 0xE4AD: "^", 0xE4B0: "ﬂ", 0xE4B1: "ﬂ",
         0xE220: "æ", 0xE221: "æ", 0xE222: "æ", 0xE223: "æ", 0xE224: "æ", 0xE566: "Ÿ", 0xEAA4: "~", 0xE650: "°", 0xE655: "*", 0xEAA9: "g", 0xEAAD: "g"}
# dynamics with a sign of their own there, and the letters others are put together from ("fpp")
SMUFL_DYNAMICS = {0xE521: "m", 0xE523: "r", 0xE524: "s", 0xE525: "z", 0xE526: "n", 0xE527: "pppppp", 0xE528: "ppppp", 0xE529: "pppp", 0xE531: "ffff",
                  0xE532: "fffff", 0xE533: "ffffff", 0xE534: "fp", 0xE535: "fz", 0xE536: "sf", 0xE537: "sfp", 0xE538: "sfpp", 0xE539: "sfz", 0xE53A: "sfzp",
                  0xE53B: "sffz", 0xE53C: "rf", 0xE53D: "rfz"}
SMUFL_MARKS = {0xE4B2: ["tenuto", "staccato"], 0xE4B3: ["tenuto", "staccato"], 0xE4B4: ["accent", "tenuto"], 0xE4B5: ["accent", "tenuto"],
               0xE4AE: ["strong-accent", "staccato"], 0xE4AF: ["strong-accent", "staccato"]}
DYN_GLYPHS.update({chr(k): v for k, v in SMUFL_DYNAMICS.items()})
MARK_GLYPHS.update({chr(k): v for k, v in SMUFL_MARKS.items()})


def font(c):
    return c["fontname"].split("+")[-1]


def is_music(c):
    return font(c).startswith(MUSIC_FONTS) and not font(c).startswith("EngraverText")


def one_layout(page):
    """The characters of a page drawn with a SMuFL font, as if one of Finale's fonts had drawn them.
    A music font for text (LelandText, BravuraText: the note of a metronome mark) counts as a
    space in its line of text. Returns whether the page has such a font."""
    found = False
    for c in page.chars:
        f = font(c)
        if not f.startswith(SMUFL_FONTS) or not c["text"]:
            continue
        found = True
        code = ord(c["text"][0])
        if re.search(r"Text", f) and not 0xE520 <= code <= 0xE54F:       # (some versions draw the dynamics with it)
            if 0xE000 <= code <= 0xF8FF:
                c["text"] = " "
            continue
        c["fontname"] = "Maestro Percussion (SMuFL)" if 0xE0A5 <= code <= 0xE0FF else "Maestro (SMuFL)"
        c["text"] = SMUFL.get(code, c["text"])
    return found


def norm(text):
    """Letters only, lower case: the key on which a mark of the page meets a mark of the file."""
    return re.sub(r"[^a-zà-ÿ0-9]", "", "".join(LIGATURES.get(c, c) for c in text).lower())


# ---------------------------------------------------------------- the MusicXML

def read_xml(path):
    root = ET.parse(path).getroot()
    score_shape.count_measures(root)
    musescore = any("MuseScore" in (e.text or "") for e in root.findall("identification/encoding/software"))
    for part in root.findall("part") if musescore else ():
        make_part.hairpins_in_turn(part)            # (as the parts read them)
    tenths = float(root.findtext("defaults/scaling/tenths"))
    mm = float(root.findtext("defaults/scaling/millimeters"))
    pt_per_tenth = mm / tenths / 25.4 * 72
    parts = []
    for sp in root.iter("score-part"):
        abbr = sp.findtext("part-abbreviation") or ""
        disp = sp.find("part-abbreviation-display")
        if disp is not None:
            abbr = "".join((x.text or "") if x.tag == "display-text" else "b" for x in disp)
        parts.append(dict(id=sp.get("id"), name=sp.findtext("part-name") or "", abbr=abbr))
    by_id = {p["id"]: p for p in parts}
    first = root.find("part")
    systems, pages = [], []
    numbers = []
    for k, m in enumerate(first.findall("measure")):
        numbers.append(m.get("number"))
        pr = m.find("print")
        if k == 0 or (pr is not None and (pr.get("new-system") == "yes" or pr.get("new-page") == "yes")):
            systems.append([])
            if k == 0 or pr.get("new-page") == "yes":
                pages.append(len(systems) - 1)
        systems[-1].append(m.get("number"))
    marks = []
    notes = collections.defaultdict(list)       # (part, staff, measure) -> [(onset, default_x)]
    widths = {}
    lengths = {}
    wedges = []
    lines = []
    for part in root.findall("part"):
        pid = part.get("id")
        divisions = 1
        staves = 1
        open_wedges = {}
        open_lines = {}
        for m in part.findall("measure"):
            num = m.get("number")
            if pid == first.get("id"):
                widths[num] = float(m.get("width") or 0)
            pos = 0
            last_start = 0
            longest = 0
            for el in m:
                if el.tag == "attributes":
                    divisions = int(el.findtext("divisions") or divisions)
                    staves = int(el.findtext("staves") or staves)
                    by_id[pid]["staves"] = staves
                elif el.tag == "note":
                    dur = int(el.findtext("duration") or 0)
                    if el.find("chord") is not None:
                        start = last_start
                    else:
                        start = pos
                        if el.find("grace") is None:
                            pos += dur
                            longest = max(longest, pos)
                    last_start = start
                    if el.get("default-x") is not None and el.get("print-object") != "no":
                        notes[(pid, int(el.findtext("staff") or 1), num)].append((start / divisions, float(el.get("default-x")),
                                                                                el.find("rest") is not None))
                    for w in el.iter("wavy-line"):
                        st_ = int(el.findtext("staff") or 1)
                        ev = dict(measure=num, beat=start / divisions, relative_x=_f(w.get("relative-x")),
                                  end=(start + int(el.findtext("duration") or 0)) / divisions)
                        if w.get("type") == "start":
                            open_lines[("trill", st_, w.get("number", "1"))] = dict(kind="trill", part=pid, staff=st_, start=ev, stop=None)
                        elif w.get("type") == "stop" and ("trill", st_, w.get("number", "1")) in open_lines:
                            ln = open_lines.pop(("trill", st_, w.get("number", "1")))
                            ln["stop"] = ev
                            lines.append(ln)
                elif el.tag == "backup":
                    pos -= int(el.findtext("duration") or 0)
                elif el.tag == "forward":
                    pos += int(el.findtext("duration") or 0)
                    longest = max(longest, pos)
                elif el.tag == "direction":
                    make_part.whole_metronome(el)       # (a tempo mark in pieces is one text on the page)
                    at = pos + int(el.findtext("offset") or 0)
                    staff = int(el.findtext("staff") or 1)
                    direction_id = id(el)
                    first_in_direction, tempo_said = True, False
                    for pd in el.iter("pedal"):
                        if pd.get("line") == "yes":                 # a bracket line: not compared
                            continue
                        ev = dict(measure=num, beat=at / divisions, relative_x=_f(pd.get("relative-x")))
                        if pd.get("type") == "start":
                            open_lines[("pedal", staff)] = dict(kind="pedal", part=pid, staff=staff, start=ev, stop=None)
                        elif pd.get("type") == "stop" and ("pedal", staff) in open_lines:
                            ln = open_lines.pop(("pedal", staff))
                            ln["stop"] = ev
                            lines.append(ln)
                    for w in el.iter("wedge"):
                        ev = dict(measure=num, beat=at / divisions, relative_x=_f(w.get("relative-x")))
                        n = (staff, w.get("number", "1"))
                        if w.get("type") in ("crescendo", "diminuendo"):
                            open_wedges[n] = dict(part=pid, staff=staff, type=w.get("type"), start=ev, stop=None,
                                                  default_y=_f(w.get("default-y")), placement=el.get("placement"),
                                                  hidden=el.get("print-object") == "no" or w.get("print-object") == "no")
                            wedges.append(open_wedges[n])
                        elif w.get("type") == "stop" and n in open_wedges:
                            open_wedges.pop(n)["stop"] = ev
                    for dt in el.findall("direction-type"):
                        for x in dt:
                            tempo_said = tempo_said or x.tag == "metronome"
                            if x.tag == "dynamics":
                                kinds = [y.tag if y.tag != "other-dynamics" else (y.text or "").strip() for y in x]
                                # (an editor's brackets around it, "[mp]", are not its text)
                                kinds = [y for y in kinds if norm(y)]
                                text, kind = (kinds[0] if kinds else ""), "dynamic"
                                if text and not re.fullmatch(r"[pfmszrn]+", text):
                                    kind = "words"      # a word typed as a dynamic
                            elif x.tag in ("words", "rehearsal"):
                                text, kind = (x.text or "").strip(), "words"
                            else:
                                continue
                            if not norm(text) or text.isdigit() or (x.tag == "words" and (tempo_said or text.startswith("="))):
                                continue                    # (a figure alone is not looked for on the page; what follows a metronome mark belongs to it)
                            marks.append(dict(part=pid, staff=staff, measure=num, beat=at / divisions, kind=kind, text=text, tag=x.tag,
                                              hidden=el.get("print-object") == "no" or x.get("print-object") == "no",
                                              direction=direction_id, first=first_in_direction,
                                              default_x=_f(x.get("default-x")), default_y=_f(x.get("default-y")),
                                              relative_x=_f(x.get("relative-x")), relative_y=_f(x.get("relative-y")),
                                              placement=el.get("placement")))
                            first_in_direction = False
                            for more in (kinds[1:] if x.tag == "dynamics" else ()):
                                if norm(more) and not re.fullmatch(r"[pfmszrn]+", more):      # "p" and "solo, ad lib." in one mark
                                    marks.append(dict(marks[-1], kind="words", text=more, first=False))
            lengths[(pid, num)] = max(lengths.get((pid, num), 0), longest / divisions)
    for p in parts:
        p.setdefault("staves", 1)
    # the same mark twice at one moment of one staff (entered twice, one over the other) is one mark
    seen, once = set(), []
    for mk in marks:
        key = (mk["part"], mk["staff"], mk["measure"], round(mk["beat"], 4), mk["kind"], norm(mk["text"]))
        if key not in seen:
            seen.add(key)
            once.append(mk)
    marks = once
    # text of the whole score (tempo marks, rehearsal letters): the file has it on several staves
    # (the top staff of each group); it is checked for its measure only
    many = collections.Counter((mk["measure"], round(mk["beat"], 3), norm(mk["text"])) for mk in marks)
    for mk in marks:
        mk["score_text"] = mk["tag"] == "rehearsal" or (mk["kind"] == "words" and many[(mk["measure"], round(mk["beat"], 3), norm(mk["text"]))] >= 3)
    for mk in marks:
        mk["at_end"] = mk["beat"] >= lengths.get((mk["part"], mk["measure"]), 99) - 1e-6 and mk["beat"] > 0
    wedges = [w for w in wedges if w["stop"] is not None]
    return dict(musescore=musescore, parts=parts, systems=systems, pages=pages, numbers=numbers, marks=marks, notes=notes, lengths=lengths,
                widths=widths, pt_per_tenth=pt_per_tenth, wedges=wedges, lines=lines,
                octave_signs=sum(1 for o in root.iter("octave-shift") if o.get("type") in ("up", "down")))


def _f(v):
    return float(v) if v is not None else None


# ---------------------------------------------------------------- the PDF

def staves_of(page):
    """Staves of a page: runs of five long horizontal lines a staff space apart, or one line alone."""
    objs = page.lines + page.rects
    # MuseScore draws a staff line measure by measure: pieces that touch end to end are one line,
    # however short a measure is
    flat = collections.defaultdict(list)
    for o in objs:
        if o["height"] < 1.2 and o["width"] > 4:
            flat[round(o["top"], 1)].append((o["x0"], o["x1"], o["top"]))
    hl = []
    for run in flat.values():
        run.sort()
        a, z, y = run[0]
        for x0, x1, top in run[1:] + [(float("inf"), 0, 0)]:
            if x0 <= z + 0.5:
                z = max(z, x1)
                continue
            if z - a > 60:
                hl.append(dict(x0=a, x1=z, top=y))
            a, z, y = x0, x1, top
    hl.sort(key=lambda o: (o["top"], o["x0"]))
    rows = []                                   # one row per y: merge segments of one staff line
    for o in hl:
        if rows and abs(rows[-1]["y"] - o["top"]) < 0.3 and o["x0"] <= rows[-1]["x1"] + 30:
            rows[-1]["x0"] = min(rows[-1]["x0"], o["x0"])
            rows[-1]["x1"] = max(rows[-1]["x1"], o["x1"])
        else:
            rows.append(dict(y=o["top"], x0=o["x0"], x1=o["x1"]))
    staves = []
    i = 0
    while i < len(rows):
        run = [rows[i]]
        while (i + len(run) < len(rows) and len(run) < 5):
            nxt = rows[i + len(run)]
            gap = nxt["y"] - run[-1]["y"]
            if 1.5 < gap < 6 and (len(run) == 1 or abs(gap - (run[1]["y"] - run[0]["y"])) < 0.4) and abs(nxt["x0"] - run[0]["x0"]) < 2:
                run.append(nxt)
            else:
                break
        if len(run) == 5:
            staves.append(dict(top=run[0]["y"], bottom=run[-1]["y"], x0=run[0]["x0"], x1=run[0]["x1"], lines=5,
                               space=(run[-1]["y"] - run[0]["y"]) / 4))
            i += 5
        else:
            staves.append(dict(top=run[0]["y"], bottom=run[0]["y"], x0=run[0]["x0"], x1=run[0]["x1"], lines=1, space=None))
            i += 1
    space = [s["space"] for s in staves if s["space"]]
    space = sorted(space)[len(space) // 2] if space else 3.0
    for s in staves:
        s["space"] = s["space"] or space
    # a lone line that is not a percussion line (a tie, a beam, a long hairpin) is not a staff:
    # keep one-line staves only where text names them or they lie inside a system
    left = sorted(s["x0"] for s in staves if s["lines"] == 5)
    left = left[len(left) // 2] if left else None
    # a lone line is a staff (a percussion line) only where it begins where the staves begin
    return [s for s in staves if s["lines"] == 5 or (left is not None and abs(s["x0"] - left) < 30 and s["x1"] - s["x0"] > 200)], space


def verticals(page):
    return [o for o in page.lines + page.rects if o["width"] < 4 and o["height"] > 3]


def systems_of(page, staves):
    """Group the staves of a page into systems by the left line that joins them."""
    vl = verticals(page)
    groups = []
    for s in staves:
        for g in groups:
            # (MuseScore draws it from staff to staff, each piece down to the top line of the next one)
            joined = any(abs(v["x0"] - s["x0"]) < 2.5 and v["top"] <= min(g[-1]["top"], s["top"]) + 1 and v["bottom"] >= s["top"] - (1 if s["lines"] == 5 else 2 * s["space"] + 1)
                         and v["top"] <= g[-1]["bottom"] + 1 for v in vl)
            if joined and abs(g[-1]["x0"] - s["x0"]) < 2:
                g.append(s)
                break
        else:
            groups.append([s])
    return groups


def barlines_of(page, system):
    """x of the barlines of a system: vertical lines at one x that cross most of its staves."""
    vl = [v for v in verticals(page) if v["height"] >= system[0]["space"] * 3.5]
    tops = [st["top"] if st["lines"] == 5 else st["top"] - 2 * st["space"] for st in system]
    bottoms = [st["bottom"] if st["lines"] == 5 else st["top"] + 2 * st["space"] for st in system]
    # a barline begins at the top line of a staff and ends at the bottom line of a staff (of the
    # same staff, or of the last of its group); a stem that crosses a staff does not do both
    # (or, as MuseScore draws a barline through a group, at the top line of the next staff)
    vl = [v for v in vl if min(abs(v["top"] - t) for t in tops) < 1.0 and (min(abs(v["bottom"] - b) for b in bottoms) < 1.0
          or any(abs(v["bottom"] - t) < 1.0 and v["height"] > 5 * system[0]["space"] for t in tops))]
    found, solid = collections.defaultdict(set), set()
    for v in vl:
        for k, s in enumerate(system):
            lo, hi = (s["top"], s["bottom"]) if s["lines"] == 5 else (s["top"] - 2 * s["space"], s["top"] + 2 * s["space"])
            if v["top"] <= lo + 0.8 and v["bottom"] >= hi - 0.8 and system[0]["x0"] - 2 <= v["x0"] <= system[0]["x1"] + 2:
                x = round((v["x0"] + v["x1"]) / 2 * 2) / 2
                found[x].add(k)
                if not (v.get("dash") and v["dash"][0]):
                    solid.add(x)
    need = len(system) if len(system) <= 2 else max(2, int(len(system) * 0.6 + 0.5))
    xs = sorted(x for x, ks in found.items() if len(ks) >= need)
    merged = []
    for x in xs:
        if merged and x - merged[-1][-1] < 6:     # double barline, repeat sign
            merged[-1].append(x)
        else:
            merged.append([x])
    lines = [min(g) if not merged or g is not merged[0] else min(g) for g in merged]
    # the measure begins after the last line of a double barline; ends at its first
    # (through: the line goes on from one staff to the next somewhere, as stems that stand over each other never do)
    through = {round((v["x0"] + v["x1"]) / 2 * 2) / 2 for v in vl if any(v["top"] <= a["bottom"] and v["bottom"] >= b["top"] - 1 for a, b in zip(system, system[1:]))}
    out = [dict(left=min(g), right=max(g), dashed=not solid & set(g), stems=not through & set(g)) for g in merged]
    left_edge = system[0]["x0"]
    if not out or out[0]["left"] - left_edge > 3:
        out.insert(0, dict(left=left_edge, right=left_edge))
    return out


def tokens_of(page, letters=()):
    """Dynamics and words of a page, each with its box (letters: the dynamics of the file; a SMuFL
    font writes them with one sign or letter by letter, and "fpp" always so). Words are runs of text on one baseline
    whose letters touch or nearly touch; a gap wider than about half the type size ends a run."""
    marks = []
    words = []
    text_chars = []
    for c in page.chars:
        if is_music(c):
            if c["text"] in DYN_GLYPHS and (c["size"] > 9 or "SMuFL" in font(c)):
                base = page.height - c["matrix"][5]
                # the glyph stands on its baseline; the box pdfplumber gives hangs below it
                marks.append(dict(kind="dynamic", text=DYN_GLYPHS[c["text"]], x0=c["x0"], x1=c["x1"], top=c["top"], bottom=c["bottom"],
                                  base=base, mid=base - 0.16 * c["size"], smufl="SMuFL" in font(c)))
            continue
        text_chars.append(dict(c, base=round(page.height - c["matrix"][5], 1)))
    # a dynamic put together from letters ("f", "p", "p" for "fpp"): one mark (SMuFL fonts only)
    marks.sort(key=lambda m: (round(m["base"], 1), m["x0"]))
    joined, i = [], 0
    while i < len(marks):
        run = [marks[i]]
        while run[-1].get("smufl") and i + len(run) < len(marks):
            m = marks[i + len(run)]
            if not m.get("smufl") or abs(run[-1]["base"] - m["base"]) > 0.3 or not -1.5 <= m["x0"] - run[-1]["x1"] < 1.0:
                break
            run.append(m)
        # the longest beginning of the run that is a dynamic of the file ("mf" and "sf" side by side are two)
        n = next((n for n in range(len(run), 1, -1) if "".join(m["text"] for m in run[:n]) in letters), 1)
        run = run[:n]
        joined.append(dict(run[0], text="".join(m["text"] for m in run), x1=max(m["x1"] for m in run), top=min(m["top"] for m in run),
                           bottom=max(m["bottom"] for m in run)))
        i += n
    marks = joined
    text_chars.sort(key=lambda c: (c["base"], c["x0"]))
    for c in text_chars:
        w = words[-1] if words else None
        if w and abs(w["base"] - c["base"]) < 0.8 and -0.3 * c["size"] <= c["x0"] - w["x1"] < c["size"] * 0.45:
            w["text"] += c["text"]
            w["x1"] = max(w["x1"], c["x1"])
            w["top"] = min(w["top"], c["top"])
            w["bottom"] = max(w["bottom"], c["bottom"])
        else:
            words.append(dict(text=c["text"], x0=c["x0"], x1=c["x1"], top=c["top"], bottom=c["bottom"], base=c["base"],
                              size=c["size"], fontname=font(c)))
    for w in words:
        t = w["text"].strip()
        if t:
            marks.append(dict(kind="words", text=t, x0=w["x0"], x1=w["x1"], top=w["top"], bottom=w["bottom"], base=w["base"],
                              mid=w["base"] - 0.35 * w["size"], size=w["size"], fontname=w["fontname"]))
    return marks


def hairpins_of(page):
    """Hairpins of a page: open paths of three points whose two ends stand one above the other and
    whose tip lies halfway between them; and, where a hairpin goes on after a system break (or
    breaks before its end), two sloped lines that open or close without meeting. Each with its
    x at both ends, the y of its middle line and its opening at both ends."""
    out = []
    for c in page.curves:
        if c.get("fill") or len(c["pts"]) != 3:
            continue
        a, b, d = c["pts"]
        if abs(a[0] - d[0]) > 0.3 or abs(b[0] - a[0]) < 3 or abs(b[1] - (a[1] + d[1]) / 2) > 0.3:
            continue
        o = abs(a[1] - d[1])
        if b[0] < a[0]:
            out.append(dict(kind="crescendo", x0=b[0], x1=a[0], y=b[1], open0=0.0, open1=o))
        else:
            out.append(dict(kind="diminuendo", x0=a[0], x1=b[0], y=b[1], open0=o, open1=0.0))
    sloped = []
    for ln in page.lines:
        p, q = ln["pts"][0], ln["pts"][-1]
        if abs(p[1] - q[1]) > 0.3 and abs(p[0] - q[0]) > 3:
            sloped.append((p, q) if p[0] < q[0] else (q, p))
    used = set()
    for i, (p, q) in enumerate(sloped):
        for j in range(i + 1, len(sloped)):
            p2, q2 = sloped[j]
            if i in used or j in used:
                continue
            if abs(p[0] - p2[0]) < 0.3 and abs(q[0] - q2[0]) < 0.3 and abs((p[1] + p2[1]) / 2 - (q[1] + q2[1]) / 2) < 0.3:
                o0, o1 = abs(p[1] - p2[1]), abs(q[1] - q2[1])
                if abs(o0 - o1) < 0.5 or max(o0, o1) > 12:
                    continue
                used |= {i, j}
                out.append(dict(kind="crescendo" if o1 > o0 else "diminuendo", x0=p[0], x1=q[0], y=(p[1] + p2[1]) / 2,
                                open0=o0, open1=o1))
    return out


def glyphs_of(page):
    """Noteheads, accidentals and the marks of notes on a page: characters of the music font,
    each with its x and its baseline (where a notehead's baseline is, its pitch is)."""
    out = []
    for c in page.chars:
        f = font(c)
        if not f.startswith(MUSIC_FONTS) or f.startswith("EngraverText"):
            continue
        t = c["text"]
        perc = "Percussion" in f
        kind = "head" if (perc or t in HEAD_GLYPHS) else "acc" if t in ACC_GLYPHS else "mark" if t in MARK_GLYPHS else None
        if kind:
            out.append(dict(kind=kind, t=t, head=("percussion" if perc else HEAD_GLYPHS.get(t)), x0=c["x0"], x1=c["x1"],
                            base=page.height - c["matrix"][5], size=c["size"]))
    return out


def lines_of(page):
    """Trills and pedal marks of a page. A trill: its sign "tr" and the wavy line after it (pieces of
    the music font in a row); a wavy line that goes on after a system break has no sign. A pedal
    mark: "Ped." and the release sign "*" after it on its height."""
    chs = [c for c in page.chars if font(c).startswith(MUSIC_FONTS) and not font(c).startswith("EngraverText")]
    base = lambda c: page.height - c["matrix"][5]
    out = []
    waves = sorted([c for c in chs if c["text"] == "~"], key=lambda c: c["x0"])
    used = set()
    signs = [c for c in chs if c["text"] == "Ÿ"]
    for t in signs + [w for w in waves]:
        if id(t) in used:
            continue
        x1 = t["x1"]
        for w in waves:
            if id(w) not in used and abs(base(w) - base(t)) < 3 and x1 - 1 <= w["x0"] <= x1 + 3:
                x1 = w["x1"]
                used.add(id(w))
        used.add(id(t))
        out.append(dict(kind="trill", x0=t["x0"], x1=x1, y=base(t), sign=t["text"] == "Ÿ", line=x1 > t["x1"] + 1))
    stars = [c for c in chs if c["text"] == "*"]
    for p in [c for c in chs if c["text"] == "°"]:
        nxt = sorted([c for c in stars if abs(base(c) - base(p)) < 2 and c["x0"] > p["x1"]], key=lambda c: c["x0"])
        if nxt:
            out.append(dict(kind="pedal", x0=p["x0"], x1=(nxt[0]["x0"] + nxt[0]["x1"]) / 2, y=base(p)))
    return out


def name_key(text):
    return norm(text).replace("bb", "b")


def name_staves(system, marks, parts):
    """Which part each staff of a system belongs to, from the names written left of it.
    Returns a list (one entry per staff) of (part id, staff number in the part) or None."""
    x0 = min(s["x0"] for s in system)
    lines = collections.defaultdict(list)
    lo = system[0]["top"] - 3 * system[0]["space"]
    hi = system[-1]["bottom"] + 3 * system[-1]["space"]
    for m in marks:
        if m["kind"] == "words" and m["x1"] < x0 - 1 and lo <= (m["top"] + m["bottom"]) / 2 <= hi:
            lines[round(m["base"])].append(m)
    keys, namesakes = {}, collections.defaultdict(list)
    for p in parts:
        for key in {name_key(p["abbr"]), name_key(p["name"])}:
            keys[key] = p
            namesakes[key].append(p["id"])
    out = [None] * len(system)
    alike = collections.defaultdict(list)       # {the parts of one name: [staves that bear it, from the top]}
    for base, ms in sorted(lines.items()):
        ms.sort(key=lambda m: m["x0"])
        text = " ".join(m["text"] for m in ms)
        p = keys.get(name_key(text))
        if p is None:
            continue
        mid = (min(m["top"] for m in ms) + max(m["bottom"] for m in ms)) / 2
        centers = [((st["top"] + st["bottom"]) / 2, k) for k, st in enumerate(system)]
        beside = min(centers, key=lambda ck: abs(ck[0] - mid))
        if p["staves"] == 2 and abs(beside[0] - mid) < 1.5 * system[0]["space"]:
            k = beside[1]
            out[k] = (p["id"], 1)               # (a part of two staves of which this system shows one: the name stands beside it)
        elif p["staves"] == 2:
            above = [k for c, k in centers if c < mid]
            below = [k for c, k in centers if c >= mid]
            if above and below:
                out[above[-1]] = (p["id"], 1)
                out[below[0]] = (p["id"], 2)
        else:
            k = beside[1]
            out[k] = (p["id"], 1)
        if len(namesakes[name_key(text)]) > 1 and out[beside[1]] == (p["id"], 1):
            alike[tuple(namesakes[name_key(text)])].append(beside[1])
    # two parts of one name (two staves "Viola" that are two parts of the file): the staves are theirs in
    # the order of the score where all of them are shown; otherwise nobody can say which one it is
    for ids, ks in alike.items():
        for n, k in enumerate(sorted(ks)):
            out[k] = (ids[n], 1) if len(ks) == len(ids) else None
    return out


def read_pdf(path, parts, letters=()):
    pdf = pdf_pages.open_own(path)
    pages, whole = [], [(p["id"], k) for p in parts for k in range(1, p["staves"] + 1)]
    for i, page in enumerate(pdf.pages):
        staves, space = staves_of(page)
        if not staves:
            if not page.chars and page.images:
                pages.append(dict(index=i, scanned=True))
            continue
        smufl = one_layout(page)
        marks = tokens_of(page, letters)
        systems = []
        for g in systems_of(page, staves):
            names = name_staves(g, marks, parts)
            if not any(names) and len(g) == len(whole) and any(st["lines"] == 5 for st in g):
                names = list(whole)         # (a quartet names its staves in the first system only: every staff is there, in the order of the score)
            if not any(names):              # a long line that is no staff (a hairpin, a line of dashes)
                continue
            bars = barlines_of(page, g)
            systems.append(dict(page=i, staves=g, bars=bars, space=space, names=names))
        pages.append(dict(index=i, systems=systems, marks=marks, hairpins=hairpins_of(page), glyphs=glyphs_of(page), lines=lines_of(page), smufl=smufl,
                          clefs=page_clefs.on_page(page) if smufl else []))
    return pages


# ---------------------------------------------------------------- page and file side by side

def layout(xml, pages):
    """One entry per system: its measures with their x on the page, and its staves with their part."""
    systems = [s for pg in pages for s in pg.get("systems", [])]
    if len(systems) != len(xml["systems"]):
        raise SystemExit("the PDF has %d systems, the file %d: not the same layout" % (len(systems), len(xml["systems"])))
    out = []
    for n, (s, numbers) in enumerate(zip(systems, xml["systems"])):
        if len(s["bars"]) - 1 > len(numbers):       # a dashed line inside a measure is no barline of the file's measures
            s["bars"] = [b for b in s["bars"] if not b.get("dashed")]
        if len(s["bars"]) - 1 > len(numbers) and len(s["staves"]) > 1:      # nor are the stems of a chord that all staves strike together
            s["bars"] = [b for b in s["bars"] if not b.get("stems")]
        if len(s["bars"]) - 1 != len(numbers):
            raise SystemExit("system %d (page %d): %d measures on the page, %d in the file" % (n + 1, s["page"] + 1, len(s["bars"]) - 1, len(numbers)))
        measures = [dict(number=num, left=s["bars"][j]["right"], right=s["bars"][j + 1]["left"]) for j, num in enumerate(numbers)]
        staves = [dict(st, part=nm[0] if nm else None, staff=nm[1] if nm else None) for st, nm in zip(s["staves"], s["names"])]
        out.append(dict(index=n, page=s["page"], measures=measures, staves=staves, space=s["space"]))
    return out


def onsets(xml, part, staff, measure, rests=True):
    """(beat, x in tenths from the measure's left) of the notes (and rests) of one staff in one
    measure; staff None: of all staves of the part (a dynamic between the staves of a piano is
    for both hands)."""
    got = {}
    for st in ([staff] if staff else (1, 2, 3, 4)):
        for b, x, is_rest in xml["notes"].get((part, st, measure), []):
            if rests or not is_rest:
                got[b] = min(x, got.get(b, x))
    return sorted(got.items())


def x_of_beat(ons, beat):
    if not ons:
        return None
    for b, x in ons:
        if abs(b - beat) < 1e-6:
            return x
    before = [(b, x) for b, x in ons if b < beat]
    after = [(b, x) for b, x in ons if b > beat]
    if before and after:
        (b0, x0), (b1, x1) = before[-1], after[0]
        return x0 + (x1 - x0) * (beat - b0) / (b1 - b0)
    return (before or after)[-1 if before else 0][1]


def same_text(a, b):
    a, b = norm(a), norm(b)
    return a == b or (len(min(a, b, key=len)) >= 4 and (a.startswith(b) or b.startswith(a)))


def bare(text):
    """Words without the number of a player: "1 O solo", "3.  Solo" > "solo"."""
    return re.sub(r"\b[oO]\b|[\d.,\s\u00ba\u00b0]", "", text).lower()


def staff_box(st):
    if st["lines"] == 5:
        return st["top"], st["bottom"]
    return st["top"] - 2 * st["space"], st["top"] + 2 * st["space"]


def compare(xml, pages):
    k = xml["pt_per_tenth"]
    cols = columns_of(xml)
    L = layout(xml, pages)
    page_marks = {pg["index"]: pg["marks"] for pg in pages if "marks" in pg}
    sys_of = {}
    for s in L:
        for m in s["measures"]:
            sys_of[m["number"]] = s
    results, only_page, seen = [], [], {}
    for s in L:
        sp = s["space"]
        x_lo, x_hi = s["measures"][0]["left"] - 2, s["measures"][-1]["right"] + 2
        y_lo = s["staves"][0]["top"] - 16 * sp
        y_hi = s["staves"][-1]["bottom"] + 10 * sp
        numbers = [m["number"] for m in s["measures"]]
        pm = [dict(m, used=False, key=(s["page"], i)) for i, m in enumerate(page_marks[s["page"]])
              if x_lo <= (m["x0"] + m["x1"]) / 2 <= x_hi and y_lo <= m["mid"] <= y_hi and norm(m["text"])
              and not m["text"].strip().isdigit()]
        staff_at = {(st["part"], st["staff"]): st for st in s["staves"] if st["part"]}
        xm = [mk for mk in xml["marks"] if mk["measure"] in numbers]
        todo = []
        for mk in xm:
            st = staff_at.get((mk["part"], mk["staff"]))
            meas = s["measures"][numbers.index(mk["measure"])]
            if st is None:
                r = dict(mk, system=s["index"] + 1, page=s["page"] + 1, found="staff not shown on this system")
                r.pop("direction", None)
                results.append(r)
                continue
            ons = onsets(xml, mk["part"], mk["staff"], mk["measure"])
            own = [bx for b, bx in ons if abs(b - mk["beat"]) < 1e-6]
            base = mk["default_x"] if mk["default_x"] is not None else (own[0] if own else x_of_beat(cols.get(mk["measure"], []), mk["beat"]))
            if xml["musescore"] and mk["default_x"] is not None:
                # (MuseScore counts it from the place of the beat, not from the barline)
                base = mk["default_x"] + (x_of_beat(ons if ons else cols.get(mk["measure"], []), mk["beat"]) or 0)
            ex = meas["left"] + ((base or 0) + (mk["relative_x"] or 0)) * k
            ey = st["top"] - ((mk["default_y"] or 0) + (mk["relative_y"] or 0)) * k if mk["default_y"] is not None else None
            todo.append((mk, st, meas, ons, ex, ey))
        pairs = []
        for a, (mk, st, meas, ons, ex, ey) in enumerate(todo):
            for b, p in enumerate(pm):
                if p["kind"] != mk["kind"] or not same_text(p["text"], mk["text"]):
                    continue
                if ey is not None:
                    dy = abs(p["base"] - ey)
                else:                               # no position in the file: near its own staff
                    dy = max(0, abs(p["mid"] - (st["top"] + st["bottom"]) / 2) - 7 * s["space"])
                cost = abs(p["x0"] - ex) + dy
                if cost < 8 * s["space"]:
                    pairs.append((cost, a, b))
        pairs.sort()
        got = {}
        for cost, a, b in pairs:
            if a in got or pm[b]["used"]:
                continue
            got[a] = (b, cost)
            pm[b]["used"] = True
        # second pass: what is left of the file and of the page, of the same text, in this system
        far = set()
        pairs = []
        for a, (mk, st, meas, ons, ex, ey) in enumerate(todo):
            if a in got:
                continue
            for b, p in enumerate(pm):
                if not p["used"] and p["kind"] == mk["kind"] and same_text(p["text"], mk["text"]):
                    pairs.append((abs(p["x0"] - ex) + abs(p["mid"] - (st["top"] + st["bottom"]) / 2), a, b))
        for cost, a, b in sorted(pairs):
            if a in got or pm[b]["used"]:
                continue
            got[a] = (b, cost)
            pm[b]["used"] = True
            far.add(a)
        # third pass: words with the number of a player before them ("1 O solo", "3.  Solo"), which the page draws apart or raised
        pairs = []
        for a, (mk, st, meas, ons, ex, ey) in enumerate(todo):
            for b, p in enumerate(pm):
                if a not in got and mk["kind"] == p["kind"] != "dynamic" and not p["used"] and len(bare(mk["text"])) >= 4 and bare(mk["text"]) == bare(p["text"]):
                    pairs.append((abs(p["x0"] - ex) + abs(p["mid"] - (st["top"] + st["bottom"]) / 2), a, b))
        for cost, a, b in sorted(pairs):
            if a not in got and not pm[b]["used"] and cost < 25 * sp:
                got[a] = (b, cost)
                pm[b]["used"] = True
                far.add(a)
        for a, (mk, st, meas, ons, ex, ey) in enumerate(todo):
            r = dict(mk, system=s["index"] + 1, page=s["page"] + 1, expected_x=round(ex, 1))
            r.pop("direction", None)
            if a not in got:
                r["found"] = "hidden in the file" if mk["hidden"] else "not on the page"
                results.append(r)
                continue
            b, cost = got[a]
            p = pm[b]
            r["found"] = "on the page"
            r["where_the_file_puts_it"] = a not in far
            r["off_by"] = round(cost, 1)
            r["box"] = [round(p["x0"], 1), round(p["top"], 1), round(p["x1"], 1), round(p["bottom"], 1)]
            ax = (p["x0"] + p["x1"]) / 2 if mk["kind"] == "dynamic" else p["x0"] + 0.3 * sp
            ay = p["mid"]
            # the measure it is drawn in
            inside = [m for m in s["measures"] if m["left"] - 0.5 * sp <= ax <= m["right"] + 0.5 * sp]
            drawn_m = min(inside, key=lambda m: 0 if m["left"] <= ax <= m["right"] else 1)["number"] if inside else None
            r["drawn_measure"] = drawn_m
            r["measure_clear"] = bool(inside) and all(m["number"] == drawn_m for m in inside)
            if mk["tag"] == "rehearsal":                # a rehearsal letter stands over its barline
                own = s["measures"][numbers.index(mk["measure"])]
                cx = (p["x0"] + p["x1"]) / 2
                r["measure_clear"] = r["measure_clear"] and not (own["left"] - 2 * sp <= cx <= own["right"])
            # the staff it is drawn by
            # a mark between two staves belongs, as engravers place it, to the staff above when it
            # stands below a staff (dynamics) and to the staff below when it stands above (words)
            below = mk["placement"] == "below" or (mk["placement"] is None and mk["kind"] == "dynamic")
            home = None
            for j, st2 in enumerate(s["staves"]):
                lo, hi = staff_box(st2)
                if lo - 0.5 * sp <= ay <= hi + 0.5 * sp:
                    home = st2
                    break
            if home is None:
                above_ = [st2 for st2 in s["staves"] if staff_box(st2)[1] < ay]
                below_ = [st2 for st2 in s["staves"] if staff_box(st2)[0] > ay]
                if below:
                    home = above_[-1] if above_ else below_[0]
                else:
                    home = below_[0] if below_ else above_[-1]
            r["drawn_staff"] = [home["part"], home["staff"]]
            lo, hi = staff_box(st)
            r["distance_to_own_staff"] = round((lo - ay if ay < lo else ay - hi if ay > hi else 0) / sp, 1)
            r["staff_clear"] = home is not st and home["part"] is not None and not (home["part"] == st["part"]) and not mk["score_text"] \
                and not (xml["musescore"] and abs(mk["relative_y"] or 0) < 40)      # (MuseScore keeps it by its own staff unless somebody drags it away)
            if r["staff_clear"] and mk["kind"] == "dynamic" and not onsets(xml, home["part"], home["staff"], drawn_m or mk["measure"], rests=False):
                r["staff_clear"] = False        # (the staff it stands next to rests there: no dynamic is for it)
            # the note it points to. A mark near the place of its own beat is where it belongs. A
            # mark away from it points to the note it stands at, or, standing over rests or between
            # notes, to the next note (a dynamic before the barline is for the downbeat after it).
            if not mk["score_text"] and mk["first"]:
                own_meas = s["measures"][numbers.index(mk["measure"])]
                both = {p2["id"]: p2["staves"] for p2 in xml["parts"]}[mk["part"]] > 1
                staff_n = None if both else mk["staff"]
                ons_all = onsets(xml, mk["part"], staff_n, mk["measure"])
                if mk["at_end"]:
                    own_x = own_meas["right"]
                else:
                    ox = x_of_beat(ons_all, mk["beat"])
                    own_x = own_meas["left"] + ox * k if ox is not None else None
                r["off_own_beat"] = round((ax - own_x) / sp, 1) if own_x is not None else None
                # MuseScore lets a mark hang between the notes: on a moment where its staff has no note
                # and no rest it belongs to the note it is drawn at
                between_notes = (xml["musescore"] and mk["kind"] == "dynamic" and not mk["at_end"] and bool(ons_all)
                                 and not any(abs(b - mk["beat"]) < 1e-6 for b, _ in ons_all))
                if own_x is not None and (abs(ax - own_x) > 3 * sp or between_notes):
                    cand = []
                    j0 = max(0, numbers.index(r["drawn_measure"] or mk["measure"]) - 1)
                    for m2 in s["measures"][j0:]:
                        for b2, x2 in onsets(xml, mk["part"], staff_n, m2["number"], rests=False):
                            cand.append((m2["number"], b2, m2["left"] + x2 * k))
                    at = [c for c in cand if abs(c[2] - ax) <= 2 * sp and abs(c[2] - ax) < 0.5 * abs(own_x - ax)]
                    if between_notes:
                        at = [c for c in cand if abs(c[2] + 0.6 * sp - ax) <= 3 * sp]
                    after = [c for c in cand if c[2] > ax]
                    tgt = min(at, key=lambda c: abs(c[2] - ax)) if at else (after[0] if after else None)
                    if tgt is not None:
                        r["points_to"] = [tgt[0], tgt[1]]
                        other_measure = tgt[0] != mk["measure"]
                        other_beat = abs(tgt[1] - mk["beat"]) > 1e-6
                        # the same place in music: between its own time and the note it points to
                        # there are only rests (a dynamic over the rest before a run, a word after
                        # the last note of a measure for the downbeat after it)
                        order = [m2["number"] for m2 in s["measures"]]
                        here = (order.index(mk["measure"]), mk["beat"])
                        there = (order.index(tgt[0]), tgt[1])
                        lo_, hi_ = min(here, there), max(here, there)
                        between = [c for c in cand if lo_ <= (order.index(c[0]), c[1]) < hi_]
                        same_place = not between
                        # a word is placed by its beginning, which may stand before its note: only
                        # another measure counts for it; a dynamic must stand well away
                        r["points_elsewhere"] = not same_place and (
                            other_measure or (other_beat and mk["kind"] == "dynamic" and abs(ax - own_x) > 5 * sp))
                        if between_notes and at:
                            r["points_elsewhere"] = True
                        elif xml["musescore"] and (mk["kind"] != "dynamic" or abs(ax - own_x) <= 5 * sp or abs(mk["relative_x"] or 0) < 8):
                            # MuseScore attaches a mark to a note the user picks: one drawn a little to
                            # the left ("p subito" before the barline) made room for itself
                            r["points_elsewhere"] = False
            results.append(r)
        for p in pm:
            # a mark between two systems was looked at with both of them: the staff nearest to it says where it stands
            seen.setdefault(p["key"], []).append((min(abs(p["mid"] - y) for st in s["staves"] for y in staff_box(st)), s, p))
    for near in seen.values():
        if any(p["used"] for _, _, p in near):
            continue
        _, s, p = min(near, key=lambda t: t[0])
        got = dict(page=s["page"] + 1, system=s["index"] + 1, kind=p["kind"], text=p["text"],
                   box=[round(p["x0"], 1), round(p["top"], 1), round(p["x1"], 1), round(p["bottom"], 1)])
        if p["kind"] == "dynamic":              # where it stands: the staff above it, the measure, the note over it
            above = [st for st in s["staves"] if staff_box(st)[0] < p["mid"]] or s["staves"][:1]
            home, ax = above[-1], (p["x0"] + p["x1"]) / 2
            under = next((st for st in s["staves"] if staff_box(st)[0] >= p["mid"]), None)
            got["clear"] = under is None or p["mid"] - staff_box(home)[1] <= staff_box(under)[0] - p["mid"]     # nearer to the staff over it
            meas = min(s["measures"], key=lambda m: max(0, m["left"] - ax, ax - m["right"]))
            if home["part"]:
                here = [(abs(meas["left"] + x * k - ax), b) for b, x in onsets(xml, home["part"], home["staff"], meas["number"])]
                got.update(part=home["part"], staff=home["staff"], measure=meas["number"], beat=min(here)[1] if here else 0)
        only_page.append(got)
    return L, results, only_page


# ---------------------------------------------------------------- hairpins

def columns_of(xml):
    """{measure: [(beat, x in tenths)]}: the score's columns, where the notes and rests of all
    staves that begin at a beat stand (the middle one where they differ). A beat on which a staff
    has no note of its own stands in its column: Finale places marks on such beats there."""
    got = collections.defaultdict(lambda: collections.defaultdict(list))
    for (pid, st, num), ns in xml["notes"].items():
        for b, bx, r in ns:
            got[num][round(b, 4)].append(bx)
    return {num: sorted((b, sorted(v)[len(v) // 2]) for b, v in d.items()) for num, d in got.items()}


def events_of(xml, part, staff, measures, order, k):
    """The notes and rests of a part (staff None: all its staves) in some measures of one system,
    in time order: (measure order, beat, x on the page, measure number, is a rest)."""
    out = []
    for m in measures:
        got = {}
        for st in ([staff] if staff else (1, 2, 3, 4)):
            for b, bx, r in xml["notes"].get((part, st, m["number"]), []):
                if b not in got or (got[b][1] and not r):
                    got[b] = (bx, r)
        for b in sorted(got):
            out.append((order[m["number"]], b, m["left"] + got[b][0] * k, m["number"], got[b][1]))
    return out


def compare_hairpins(xml, pages, L):
    """Every hairpin of the file against the page: where it is drawn, by which staff, and the notes
    it is drawn over (see judge_hairpin)."""
    k = xml["pt_per_tenth"]
    cols = columns_of(xml)
    order = {num: i for i, num in enumerate(xml["numbers"])}
    staves_of_part = {p["id"]: p["staves"] for p in xml["parts"]}
    where = {}
    for s in L:
        for m in s["measures"]:
            where[m["number"]] = (s, m)
    page_of = {pg["index"]: pg for pg in pages if "systems" in pg}
    pieces = {i: [dict(h, used=False) for h in pg["hairpins"]] for i, pg in page_of.items()}

    def x_at(w, end):
        ev = w[end]
        num, beat = ev["measure"], ev["beat"]
        s, m = where[num]
        if beat >= xml["lengths"].get((w["part"], num), 99) - 1e-6 and beat > 0:
            base = m["right"]
        else:
            own = [bx for b, bx in onsets(xml, w["part"], w["staff"], num) if abs(b - beat) < 1e-6]
            bx = own[0] if own else x_of_beat(cols.get(num, []), beat)
            base = m["left"] + (bx or 0) * k
        return s, base + (ev["relative_x"] or 0) * k

    results = []
    wanted = []                                     # (wedge index, system, role, ex0, ex1, ey, staff)
    for n, w in enumerate(xml["wedges"]):
        r = dict(w, found=None)
        results.append(r)
        if w["hidden"]:
            r["found"] = "hidden in the file"
            continue
        stop = dict(w["stop"])
        # a stop on the first beat of another measure ends the hairpin at the end of the measure
        # before (where a system breaks between them, on the system before)
        if stop["beat"] == 0 and stop["measure"] != w["start"]["measure"]:
            prev = xml["numbers"][order[stop["measure"]] - 1]
            stop = dict(stop, measure=prev, beat=xml["lengths"].get((w["part"], prev), 0))
        r["stop_drawn"] = stop
        s0, ex0 = x_at(w, "start")
        s1, ex1 = x_at(dict(w, stop=stop), "stop")
        span = [s for s in L if s0["index"] <= s["index"] <= s1["index"]]
        for s in span:
            st = next((t for t in s["staves"] if (t["part"], t["staff"]) == (w["part"], w["staff"])), None)
            if st is None:
                r["found"] = "staff not shown on this system"
                break
            ey = st["top"] - w["default_y"] * k if w["default_y"] is not None else None
            role = "whole" if s0 is s1 else "first" if s is s0 else "last" if s is s1 else "middle"
            a = ex0 if s is s0 else s["measures"][0]["left"]
            z = ex1 if s is s1 else s["measures"][-1]["right"]
            wanted.append((n, s, role, a, z, ey, st))
    pairs = []
    for j, (n, s, role, a, z, ey, st) in enumerate(wanted):
        if results[n]["found"]:
            continue
        sp = s["space"]
        for b, p in enumerate(pieces[s["page"]]):
            if p["kind"] != xml["wedges"][n]["type"]:
                continue
            if ey is not None:
                dy = abs(p["y"] - ey)
            else:
                lo, hi = staff_box(st)
                dy = max(0, abs(p["y"] - (lo + hi) / 2) - 7 * sp)
            if role == "whole":
                dx = abs(p["x0"] - a) + abs(p["x1"] - z)
            elif role == "first":                   # it runs to the end of the system
                dx = abs(p["x0"] - a) + max(0, z - 6 * sp - p["x1"])
            elif role == "last":                    # it goes on after the clef of the next system
                dx = abs(p["x1"] - z) + max(0, p["x0"] - s["measures"][0]["right"])
            else:
                dx = max(0, p["x0"] - s["measures"][0]["right"]) + max(0, z - 6 * sp - p["x1"])
            cost = dx + dy
            if cost < 8 * sp:
                pairs.append((cost, j, b))
    got = {}
    for cost, j, b in sorted(pairs):
        p = pieces[wanted[j][1]["page"]][b]
        if j in got or p["used"]:
            continue
        p["used"] = True
        got[j] = p
    # A hairpin after a long word ("p de la pointe, léger") begins where the word ends, far from its note: what is left
    # over on both sides is one hairpin where the drawn one lies over the same measures, at the height of its staff.
    over = []
    for j, (n, s, role, a, z, ey, st) in enumerate(wanted):
        if j in got or results[n]["found"]:
            continue
        for b, p in enumerate(pieces[s["page"]]):
            if p["used"] or p["kind"] != xml["wedges"][n]["type"]:
                continue
            lo, hi = staff_box(st)
            dy = abs(p["y"] - ey) if ey is not None else max(0, abs(p["y"] - (lo + hi) / 2) - 7 * s["space"])
            shared = min(p["x1"], z) - max(p["x0"], a)
            if dy < 5 * s["space"] and shared > 0.7 * (p["x1"] - p["x0"]):
                over.append((-shared, dy, j, b))
    for _, _, j, b in sorted(over):
        p = pieces[wanted[j][1]["page"]][b]
        if j not in got and not p["used"]:
            p["used"] = True
            got[j] = p
    by_wedge = collections.defaultdict(list)
    for j, (n, s, role, a, z, ey, st) in enumerate(wanted):
        by_wedge[n].append((s, got.get(j), st))
    for n, r in enumerate(results):
        if r["found"]:
            continue
        drawn = by_wedge[n]
        if not drawn or any(p is None for s, p, st in drawn):
            r["found"] = "not on the page"
            continue
        r["found"] = "on the page"
        s, p, st = drawn[0]
        sp = s["space"]
        r["page"] = s["page"] + 1
        r["system"] = s["index"] + 1
        r["drawn"] = [[round(q["x0"], 1), round(q["x1"], 1), round(q["y"], 1)] for s_, q, st_ in drawn]
        # the staff it is drawn by: below a staff it belongs to that staff, above one to it
        below = r["placement"] != "above"
        home = None
        for st2 in s["staves"]:
            lo, hi = staff_box(st2)
            if lo - 0.5 * sp <= p["y"] <= hi + 0.5 * sp:
                home = st2
        if home is None:
            above_ = [st2 for st2 in s["staves"] if staff_box(st2)[1] < p["y"]]
            below_ = [st2 for st2 in s["staves"] if staff_box(st2)[0] > p["y"]]
            home = (above_[-1] if above_ else below_[0]) if below else (below_[0] if below_ else above_[-1])
        r["drawn_staff"] = [home["part"], home["staff"]]
        r["staff_clear"] = home["part"] is not None and home["part"] != st["part"]
        judge_hairpin(xml, r, drawn, page_of, order, staves_of_part, k)
    if xml["musescore"]:                            # an end not dragged by five staff spaces or more stands where the file has it
        for r in results:
            if r.get("start_ok") is False and abs(r["start"]["relative_x"] or 0) < 50:
                r["start_ok"] = True
            if r.get("end_ok") is False and abs(r["stop"]["relative_x"] or 0) < 50 and (order[r["page_stop"][0]], r["page_stop"][1]) < (
                    order[r["stop_drawn"]["measure"]], r["stop_drawn"]["beat"]):
                r["end_ok"] = True
    # Two hairpins that meet at one note (a crescendo to it, a diminuendo from it) are drawn with a gap
    # between them, some way before the note or behind it: they meet at the note all the same
    def when(ev, part):                             # (the end of a measure is the beginning of the next)
        at = order[ev["measure"]], round(ev["beat"], 4)
        return (at[0] + 1, 0.0) if at[1] > 0 and at[1] >= xml["lengths"].get((part, ev["measure"]), 99) - 1e-4 else at
    for a in results:
        for b in results:
            if a is not b and (a["part"], a["staff"]) == (b["part"], b["staff"]) and when(a["stop"], a["part"]) == when(b["start"], b["part"]):
                if a.get("end_ok") is False and (order[a["page_stop"][0]], a["page_stop"][1]) > when(a["stop"], a["part"]):
                    a["end_ok"] = True
                if b.get("start_ok") is False:
                    b["start_ok"] = True
    return results


def judge_hairpin(xml, r, drawn, page_of, order, staves_of_part, k):
    """The notes a hairpin is drawn over, against the notes its beats in the file cover.
    In the file a hairpin covers the notes that sound between its start and its stop. On the
    page it begins at the note in whose place its start stands (a note's place begins a space and
    a half before its head, or halfway back to the note before where they stand closer), or at
    the note of a dynamic it follows; and it covers a note when its end passes 0.7 of a space into
    the note's head. Where the page can be read both ways (just after a dynamic, or an end within a
    few tenths of a head), the file's reading stands."""
    staff = None if staves_of_part[r["part"]] > 1 else r["staff"]
    systems = [s for s, p, st in drawn]
    s0, q0, st0 = drawn[0]
    s1, q1, st1 = drawn[-1]
    sp = s0["space"]
    ev = []
    for s in systems:
        ev += [e + (s["index"],) for e in events_of(xml, r["part"], staff, s["measures"], order, k)]

    def note_from(i):
        while i is not None and i < len(ev) and ev[i][4]:
            i += 1
        return i if i is not None and i < len(ev) else None

    # the start
    on0 = [(i, e) for i, e in enumerate(ev) if e[5] == s0["index"]]
    zone = None
    for j, (i, e) in enumerate(on0):
        prev = on0[j - 1][1][2] if j else e[2] - 10 * sp
        if e[2] - min(1.5 * sp, 0.5 * (e[2] - prev)) <= q0["x0"]:
            zone = i
    readings = {note_from(zone)} if zone is not None else set()
    for d in page_of[s0["page"]]["marks"]:
        if d["kind"] == "dynamic" and q0["x0"] - 2.5 * sp <= d["x1"] <= q0["x0"] + 0.5 * sp and abs(d["mid"] - q0["y"]) < 2 * sp:
            c = (d["x0"] + d["x1"]) / 2
            at = [i for i, e in on0 if e[2] <= c + 0.5 * sp]
            if at:
                readings.add(note_from(at[-1]))
    a = (order[r["start"]["measure"]], r["start"]["beat"])
    before = [i for i, e in enumerate(ev) if (e[0], e[1]) <= a]
    file_start = note_from(before[-1] if before else 0)
    page_start = note_from(zone) if zone is not None else None
    r["start_ok"] = page_start is None or file_start in readings
    # the end
    stop = r["stop_drawn"]
    z = (order[stop["measure"]], stop["beat"])
    if stop["beat"] >= xml["lengths"].get((r["part"], stop["measure"]), 99) - 1e-6:
        z = (z[0] + 1, 0)
    notes1 = [i for i, e in enumerate(ev) if e[5] == s1["index"] and not e[4]]
    through = [i for i in notes1 if ev[i][2] <= q1["x1"] - 0.7 * sp]
    nxt = [i for i in notes1 if ev[i][2] > q1["x1"] - 0.7 * sp]
    ends = set(through[-1:])
    if nxt and ev[nxt[0]][2] <= q1["x1"] + 0.3 * sp:
        ends.add(nxt[0])
    covered = [i for i, e in enumerate(ev) if not e[4] and (e[0], e[1]) < z]
    file_last = covered[-1] if covered else None
    page_last = through[-1] if through else None
    r["end_ok"] = page_last is None or file_last in ends
    if not r["start_ok"]:
        e = ev[page_start]
        r["page_start"] = [e[3], e[1]]
    if not r["end_ok"]:
        e = ev[page_last]
        r["page_last_note"] = [e[3], e[1]]
        # the hairpin then runs to the next note or rest, or to the end of the measure
        after = [f for f in ev if (f[0], f[1]) > (e[0], e[1])]
        if after and after[0][3] == e[3]:
            r["page_stop"] = [e[3], after[0][1]]
        else:
            r["page_stop"] = [e[3], xml["lengths"].get((r["part"], e[3]), 0)]


# ---------------------------------------------------------------- trills and pedals

def compare_lines(xml, pages, L):
    """Trills and pedal marks of the file against the page.
    A trill (a wavy line from one note to another) is judged as a hairpin is, by the notes it is
    drawn over: in the file it covers its notes up to the one its stop stands on (or the one note it
    starts and stops on). A pedal mark: "Ped." at its start, "*" where the pedal is let go. Finale's
    file does not give the place of "*" closely, so it differs only when a note of its staff lies
    between where the file lets go and where "*" stands (and "*" does not stand at that note)."""
    k = xml["pt_per_tenth"]
    cols = columns_of(xml)
    order = {num: i for i, num in enumerate(xml["numbers"])}
    staves_of_part = {p["id"]: p["staves"] for p in xml["parts"]}
    where = {m["number"]: (s, m) for s in L for m in s["measures"]}
    page_of = {pg["index"]: pg for pg in pages if "systems" in pg}
    drawn = {i: [dict(q, used=False) for q in pg["lines"]] for i, pg in page_of.items()}

    def x_at(part, staff, ev, relative=True):
        s, m = where[ev["measure"]]
        if ev["beat"] >= xml["lengths"].get((part, ev["measure"]), 99) - 1e-6 and ev["beat"] > 0:
            base = m["right"]
        else:
            own = [bx for b, bx in onsets(xml, part, staff, ev["measure"]) if abs(b - ev["beat"]) < 1e-6]
            bx = own[0] if own else x_of_beat(cols.get(ev["measure"], []), ev["beat"])
            base = m["left"] + (bx or 0) * k
        return s, base + ((ev["relative_x"] or 0) * k if relative else 0)

    results = []
    for ln in xml["lines"]:
        r = dict(ln, found=None)
        results.append(r)
        if ln["start"]["measure"] not in where or ln["stop"]["measure"] not in where:
            r["found"] = "not compared"
            continue
        s0, ex0 = x_at(ln["part"], ln["staff"], ln["start"])
        s1, ex1 = x_at(ln["part"], ln["staff"], ln["stop"])
        st0 = next((t for t in s0["staves"] if (t["part"], t["staff"]) == (ln["part"], ln["staff"])), None)
        if st0 is None:
            r["found"] = "staff not shown on this system"
            continue
        sp = s0["space"]
        lo, hi = staff_box(st0)
        c = [q for q in drawn[s0["page"]] if q["kind"] == ln["kind"] and not q["used"] and (q.get("sign", True))
             and lo - 10 * sp <= q["y"] <= hi + 10 * sp and abs(q["x0"] - ex0) < 4 * sp]
        if not c:
            r["found"] = "not on the page"
            continue
        # the nearest, by x and by its distance from the staff: a trill stands over its staff, a pedal
        # mark under it (one on the wrong side belongs to the staff on that side)
        def cost(q):
            above, below = max(0, lo - q["y"]), max(0, q["y"] - hi)
            return abs(q["x0"] - ex0) + (above + (below + 10 * sp if below else 0) if ln["kind"] == "trill" else below + (above + 10 * sp if above else 0))
        q = min(c, key=cost)
        q["used"] = True
        r["found"] = "on the page"
        r["page"] = s0["page"] + 1
        pieces = [(s0, q, st0)]
        if ln["kind"] == "trill" and s1 is not s0:          # the wavy line goes on on the next system
            st1 = next((t for t in s1["staves"] if (t["part"], t["staff"]) == (ln["part"], ln["staff"])), None)
            if st1 is not None:
                lo1, hi1 = staff_box(st1)
                c1 = [q1 for q1 in drawn[s1["page"]] if q1["kind"] == "trill" and not q1["used"] and not q1["sign"]
                      and lo1 - 10 * sp <= q1["y"] <= hi1 + 10 * sp and q1["x0"] <= s1["measures"][0]["right"]]
                if c1:
                    q1 = min(c1, key=lambda q1: abs((q1["y"] - lo1) - (q["y"] - lo)))
                    q1["used"] = True
                    pieces.append((s1, q1, st1))
        if ln["kind"] == "trill":
            stop = dict(ln["stop"])
            if (stop["measure"], stop["beat"]) == (ln["start"]["measure"], ln["start"]["beat"]):
                stop["beat"] = stop["end"]                  # on one note: through it
            r["stop_drawn"] = stop
            judge_hairpin(xml, r, pieces, page_of, order, staves_of_part, k)
            continue
        # a pedal mark: a note of its staff between where the file and the page start and let go
        for which, ev, xp, s_ in (("start", ln["start"], q["x0"] + 0.5 * sp, s0), ("end", ln["stop"], q["x1"], s1)):
            _, xf = x_at(ln["part"], ln["staff"], ev, relative=False)
            if s_ is not s0:
                r[which + "_ok"] = True
                continue
            between = [(m["number"], b) for m in s_["measures"] for b, bx, rest in xml["notes"].get((ln["part"], ln["staff"], m["number"]), [])
                       if not rest and min(xf, xp) + 0.3 * sp < m["left"] + bx * k < max(xf, xp) - 0.3 * sp
                       and abs(m["left"] + bx * k - xp) > 1.5 * sp]
            r[which + "_ok"] = not between
            if between:
                r["page_" + which] = [between[0][0], between[0][1]] if xp > xf else [between[-1][0], between[-1][1]]
    only_page = [dict(page=i + 1, kind=q["kind"]) for i, qs in drawn.items() for q in qs
                 if not q["used"] and (q["kind"] == "pedal" or (q["sign"] and q["line"]))]
    return dict(results=results, only_on_the_page=only_page, octave_signs=xml.get("octave_signs", 0))


def lines_text(x, res):
    """Trills and pedal marks, as lines of text."""
    rs = res["results"]
    if res.get("not_read"):
        return "Trills and pedal marks are not compared: the page draws them with a font of MuseScore or Dorico.\n\n- not compared"
    out = ["Trills with a wavy line in the file %d, pedal marks (Ped. ... *) %d; on the page %d of them. Octave signs (%d in the file) "
           "and pedal lines with brackets are not compared." % (sum(1 for r in rs if r["kind"] == "trill"), sum(1 for r in rs if r["kind"] == "pedal"),
                                                                 sum(1 for r in rs if r["found"] == "on the page"), res["octave_signs"]), ""]
    bad = []
    for r in rs:
        a, z = r["start"]["measure"], r["stop"]["measure"]
        what = "%s, %s %s" % (part_name(x, r["part"]), "trill" if r["kind"] == "trill" else "pedal", "m. %s" % a if a == z else "mm. %s-%s" % (a, z))
        if r["found"] == "not on the page":
            bad.append("- %s: not on the page" % what)
        if r["found"] != "on the page":
            continue
        if not r.get("start_ok", True):
            ps = r["page_start"]
            if r["kind"] == "trill":
                bad.append("- %s: the file starts it at m. %s %s; the page draws it from the note of m. %s %s" % (what, a, beat_text(r["start"]["beat"]), ps[0], beat_text(ps[1])))
            else:
                bad.append("- %s: the file puts \"Ped.\" at m. %s %s; the page puts it on the other side of the note of m. %s %s" % (what, a, beat_text(r["start"]["beat"]), ps[0], beat_text(ps[1])))
        if not r.get("end_ok", True):
            if r["kind"] == "trill":
                pe = r["page_last_note"]
                bad.append("- %s: the file runs it to m. %s %s; the page draws it over the notes up to that of m. %s %s" % (what, z, beat_text(r["stop"]["beat"]), pe[0], beat_text(pe[1])))
            else:
                pe = r["page_end"]
                bad.append("- %s: the file lets go at m. %s %s; the page's \"*\" stands on the other side of the note of m. %s %s" % (what, z, beat_text(r["stop"]["beat"]), pe[0], beat_text(pe[1])))
    for o in res["only_on_the_page"]:
        bad.append("- page %d: a %s on the page that the file does not have" % (o["page"], o["kind"]))
    return "\n".join(out + (bad or ["- every one as the file has it"]))


# ---------------------------------------------------------------- notes

def diatonic(step, octave):
    return 7 * int(octave) + STEPS.index(step)


def read_notes(path, clef_changes=None, clefs_add=()):
    """Every note of the file, with what the page should show of it: its diatonic place on the
    staff (pitch, clef, octave sign), head, accidental, dots and marks. Clefs, octave signs and
    the number of staff lines apply by time (measure, then place in it), not by their place in
    the file: Finale writes a clef change inside a measure where the first voice reaches it, and
    a voice after a backup may have notes before it. A clef applies to the staff a note is drawn
    on; an octave sign to the staff its voice belongs to (the staff that has most of the voice's
    notes), so that it also covers a note the voice puts on the other staff, as Finale and
    MuseScore both draw it. clef_changes, if a dict, gets {(part, staff, measure): [(beat, clef,
    clef before)]} for the clef changes inside a measure. clefs_add: clef changes the file has lost
    (page_clefs.lost), read as if it had them."""
    root = ET.parse(path).getroot()
    score_shape.count_measures(root)
    for c in clefs_add:
        page_clefs.add(root.find("part[@id='%s']" % c["part"]), [[c["measure"], c["staff"], c["beat"], c["clef"]]])
    out = []
    for part in root.findall("part"):
        pid = part.get("id")
        div = 1
        events = collections.defaultdict(list)              # (kind, staff) -> [((measure index, time), value)]
        raw = []
        for mi, m in enumerate(part.findall("measure")):
            pos = last = 0
            for el in m:
                if el.tag == "attributes":
                    div = int(el.findtext("divisions") or div)
                    for sd in el.findall("staff-details"):
                        if sd.findtext("staff-lines"):
                            events[("lines", int(sd.get("number", 1)))].append(((mi, pos), int(sd.findtext("staff-lines"))))
                    for c in el.findall("clef"):
                        sign = c.findtext("sign")
                        if sign in CLEF_REF:
                            st, oc = CLEF_REF[sign]
                            line = 3 if sign == "percussion" else int(c.findtext("line") or 2)
                            events[("clef", int(c.get("number", 1)))].append(
                                ((mi, pos), (diatonic(st, oc) + 7 * int(c.findtext("clef-octave-change") or 0), line)))
                elif el.tag == "direction":
                    for o in el.iter("octave-shift"):
                        size = int(o.get("size", 8)) // 7
                        events[("shift", int(el.findtext("staff") or 1))].append(
                            ((mi, pos + int(el.findtext("offset") or 0)), {"down": -size, "up": size}.get(o.get("type"), 0)))
                elif el.tag == "backup":
                    pos -= int(el.findtext("duration") or 0)
                elif el.tag == "forward":
                    pos += int(el.findtext("duration") or 0)
                elif el.tag == "note":
                    chord = el.find("chord") is not None
                    start = last if chord else pos
                    if not chord and el.find("grace") is None:
                        pos += int(el.findtext("duration") or 0)
                    last = start
                    raw.append((mi, m.get("number"), start / div, el))
        for v in events.values():
            v.sort(key=lambda e: e[0])
        home = collections.defaultdict(collections.Counter)             # voice -> notes on each staff
        for mi, num, beat, el in raw:
            home[el.findtext("voice") or "1"][int(el.findtext("staff") or 1)] += 1

        def at(kind, st, when, default):
            val = default
            for w, v in events.get((kind, st), []):
                if w <= when:
                    val = v
            return val
        if clef_changes is not None:
            numbers = [m.get("number") for m in part.findall("measure")]
            for (kind, st), v in events.items():
                if kind != "clef":
                    continue
                for (mi, t), value in v:
                    if t:
                        clef_changes.setdefault((pid, st, numbers[mi]), []).append(
                            (t / div, value, at("clef", st, (mi, t - 1), (diatonic("G", 4), 2))))
        for mi, num, beat, el in raw:
            st = int(el.findtext("staff") or 1)
            p, u = el.find("pitch"), el.find("unpitched")
            d = diatonic(p.findtext("step"), p.findtext("octave")) if p is not None else \
                diatonic(u.findtext("display-step"), u.findtext("display-octave")) if u is not None else None
            when = (mi, beat * div)
            ref, line = at("clef", st, when, (diatonic("G", 4), 2))
            own = home[el.findtext("voice") or "1"].most_common(1)[0][0]
            shift = at("shift", own, when, 0) if p is not None else 0
            marks = [a.tag for a in el.findall("notations/articulations/*")] + \
                    [o.tag for o in el.findall("notations/ornaments/*") if o.tag in ("tremolo", "trill-mark")] + \
                    (["arpeggiate"] if el.find("notations/arpeggiate") is not None else [])
            out.append(dict(part=pid, staff=st, measure=num, beat=beat, rest=el.find("rest") is not None,
                            chord=el.find("chord") is not None, hidden=el.get("print-object") == "no",
                            x=_f(el.get("default-x")), d=None if d is None else d + 7 * shift, clef=(ref, line),
                            lines=at("lines", st, when, 5), type=el.findtext("type"), accidental=el.findtext("accidental"),
                            dots=len(el.findall("dot")), marks=marks, unpitched=u is not None,
                            arpeggio=next((a.get("number") or "1" for a in el.findall("notations/arpeggiate")), None),
                            pitch=None if p is None else p.findtext("step") + {"1": "#", "-1": "b", "2": "##", "-2": "bb"}.get(
                                p.findtext("alter") or "", "") + p.findtext("octave")))
    return out


def letter(d):
    """The name of a diatonic place: 30 -> E4 (without its accidental)."""
    return "%s%d" % (STEPS[d % 7], d // 7)


def note_y(st, note, sp, d=None):
    """Where the page draws a note of diatonic place d on its staff. A staff the page has with one
    line where the file has five (it changes inside the system) has that line as its middle line."""
    bottom = st["bottom"] if st["lines"] == 5 else st["top"] + 2 * sp
    ref, line = note["clef"]
    if note["lines"] == 1 and st["lines"] == 1:
        return st["top"] - ((note["d"] if d is None else d) - ref) * sp / 2
    return bottom - (line - 1) * sp - ((note["d"] if d is None else d) - ref) * sp / 2


def column(a, glyphs, sp):
    """An arpeggio is drawn as a column of pieces, through both staves of a keyboard: all of it."""
    col = [a]
    more = True
    while more:
        more = False
        for b in glyphs:
            if b["t"] == "g" and b not in col and abs(b["x0"] - a["x0"]) < 0.3 * sp and \
                    any(abs(b["base"] - c["base"]) < 1.6 * sp for c in col):
                col.append(b)
                more = True
    return col


def compare_notes(path, pages, L, k, smufl=False, clefs_add=()):
    """Every note of the file against the page: its head where the file puts it (x from default-x,
    y from pitch, clef and octave sign), the head of its value (black, half, whole), its accidental,
    its dots, and its marks (staccato, accent, tenuto, tremolo, trill, arpeggio). Unpitched notes
    are checked for being there, not for their height (the file does not say where a percussion
    note stands; the piece file does). What is left on the page is reported too."""
    clef_changes = {}
    notes = read_notes(path, clef_changes, clefs_add)
    where = {m["number"]: (s, m) for s in L for m in s["measures"]}
    glyphs = {pg["index"]: [dict(g, used=False) for g in pg["glyphs"]] for pg in pages if "systems" in pg}
    todo = []
    for n in notes:
        if n["rest"] or n["hidden"] or n["x"] is None or n["d"] is None or n["measure"] not in where:
            continue
        s, m = where[n["measure"]]
        st = next((t for t in s["staves"] if (t["part"], t["staff"]) == (n["part"], n["staff"])), None)
        if st is None:
            continue
        sp = s["space"]
        todo.append(dict(n=n, s=s, st=st, sp=sp, x=m["left"] + n["x"] * k, y=note_y(st, n, sp), page=s["page"]))
    # heads: where the file puts them; an unpitched note anywhere on its staff
    pairs = []
    for j, t in enumerate(todo):
        for b, g in enumerate(glyphs[t["page"]]):
            if g["kind"] == "head" and abs(g["x0"] - t["x"]) <= t["sp"]:
                dy = abs(g["base"] - t["y"])
                if dy < 0.25 * t["sp"]:
                    pairs.append((abs(g["x0"] - t["x"]) + dy, j, b))
                elif t["n"]["unpitched"]:
                    lo, hi = staff_box(t["st"])
                    if lo - 3 * t["sp"] <= g["base"] <= hi + 3 * t["sp"]:
                        pairs.append((100 + abs(g["x0"] - t["x"]) + dy, j, b))
    for c, j, b in sorted(pairs):
        g = glyphs[todo[j]["page"]][b]
        if "head" not in todo[j] and not g["used"]:
            todo[j]["head"] = g
            g["used"] = True
    # a note not found where the file puts it: a head at its x on a staff of its part, at another height
    for t in todo:
        if "head" in t:
            continue
        own = [st for st in t["s"]["staves"] if st["part"] == t["n"]["part"]]
        boxes = [(staff_box(st)[0] - 6 * t["sp"], staff_box(st)[1] + 6 * t["sp"]) for st in own]
        c = [g for g in glyphs[t["page"]] if g["kind"] == "head" and not g["used"] and abs(g["x0"] - t["x"]) <= 0.5 * t["sp"]
             and any(lo <= g["base"] <= hi for lo, hi in boxes)]
        if c:
            g = min(c, key=lambda g: abs(g["base"] - t["y"]))
            g["used"] = True
            t["head"] = g
            t["steps"] = round((t["y"] - g["base"]) / t["sp"] * 2)
    results = []
    for t in todo:
        n, sp, g = t["n"], t["sp"], t.get("head")
        r = dict(part=n["part"], staff=n["staff"], measure=n["measure"], beat=n["beat"], pitch=n["pitch"], page=t["page"] + 1,
                 system=t["s"]["index"] + 1, problems=[])
        results.append(r)
        t["r"] = r
        if g is None:
            r["problems"].append("not on the page")
            continue
        if "steps" in t:
            st_ = t["steps"]
            far = "drawn %d step%s %s than the file puts it" % (abs(st_), "" if abs(st_) == 1 else "s", "higher" if st_ > 0 else "lower")
            if st_ % 7 == 0:
                r["problems"].append(far + ": an octave (an octave sign the file has elsewhere?)")
            elif st_ % 12 == 0 or (st_ - 12) % 7 == 0 or (st_ + 12) % 7 == 0:
                r["problems"].append(far + ": as another clef would (a clef change the file has at another time?)")
            else:
                r["problems"].append(far + ": the page has %s" % letter(n["d"] + st_))
        want = {"whole": "whole", "half": "half", "breve": "breve"}.get(n["type"], "black")
        if g["head"] not in ("percussion", want):
            r["problems"].append("a %s head where the file has a %s" % (g["head"], n["type"]))
        # accidental: left of the head, on its height
        if n["accidental"]:
            c = [a for a in glyphs[t["page"]] if a["kind"] == "acc" and not a["used"] and ACC_GLYPHS[a["t"]] == n["accidental"]
                 and abs(a["base"] - g["base"]) < 0.3 * sp and g["x0"] - 6 * sp < a["x1"] <= g["x0"] + 0.3 * sp]
            if c:
                t["acc"] = max(c, key=lambda a: a["x1"])
                t["acc"]["used"] = True
            else:
                r["problems"].append("its %s is not on the page" % n["accidental"])
        # dots: right of the head, on its height or in the space above or below
        c = sorted([a for a in glyphs[t["page"]] if a["kind"] == "mark" and a["t"] == "." and not a["used"]
                    and g["x1"] + 0.1 * sp <= a["x0"] <= g["x1"] + 2.5 * sp and abs(a["base"] - g["base"]) <= 0.75 * sp], key=lambda a: a["x0"])
        for a in c[:n["dots"]]:
            a["used"] = True
        if len(c) < n["dots"]:
            r["problems"].append("its dot is not on the page")
    clef_time = clefs_on_the_page(todo, clef_changes)
    # accidentals the file does not have: just left of a head
    for t in todo:
        g = t.get("head")
        if g is None or t["n"]["accidental"]:
            continue
        sp = t["sp"]
        for a in glyphs[t["page"]]:
            if a["kind"] == "acc" and not a["used"] and abs(a["base"] - g["base"]) < 0.3 * sp and g["x0"] - 1.2 * sp < a["x1"] <= g["x0"] + 0.3 * sp:
                a["used"] = True
                t["r"]["problems"].append("a %s on the page, not in the file" % ACC_GLYPHS[a["t"]])
    # marks, by chord: those of all its notes, near any of its heads
    chords = []
    for t in todo:
        if t["n"]["chord"] and chords and chords[-1][0]["n"]["part"] == t["n"]["part"]:
            chords[-1].append(t)
        else:
            chords.append([t])
    for ch in chords:
        hs = [t["head"] for t in ch if t.get("head")]
        if not hs:
            continue
        sp, pg = ch[0]["sp"], ch[0]["page"]
        cx = sum((h["x0"] + h["x1"]) / 2 for h in hs) / len(hs)
        left = min(h["x0"] for h in hs)
        top, bot = min(h["base"] for h in hs), max(h["base"] for h in hs)
        want = collections.Counter(mk for t in ch for mk in t["n"]["marks"] if any(mk in v for v in MARK_GLYPHS.values()) and mk != "arpeggiate")


        def near(a, reach):
            if a["kind"] != "mark" or a["used"] or a["t"] == "g":
                return False
            return abs((a["x0"] + a["x1"]) / 2 - cx) < (1.3 if reach > 4 else 0.8) * sp and \
                (top - reach * sp <= a["base"] <= top - 0.3 * sp or bot + 0.3 * sp <= a["base"] <= bot + reach * sp)
        # the marks of the file, combined glyphs first (accent with staccato is one glyph)
        for gl in sorted(MARK_GLYPHS, key=lambda gl: -len(MARK_GLYPHS[gl])):
            kinds = MARK_GLYPHS[gl]
            while all(want[kd] > 0 for kd in kinds):
                c = [a for a in glyphs[pg] if a["t"] == gl and near(a, 9)]
                if not c:
                    break
                min(c, key=lambda a: min(abs(a["base"] - top), abs(a["base"] - bot)))["used"] = True
                for kd in kinds:
                    want[kd] -= 1
        for kd, nleft in want.items():
            if nleft > 0:
                ch[0]["r"]["problems"].append("its %s is not on the page" % kd)
        for a in glyphs[pg]:
            if near(a, 4):
                a["used"] = True
                ch[0]["r"]["problems"].append("%s on the page, not in the file" % " and ".join(MARK_GLYPHS[a["t"]]))
    # arpeggios: one for the notes of a staff on one beat (every voice). On the page each column of
    # pieces belongs to the notes right of it, the nearest; a column
    # through both staves of a keyboard belongs to both, and then both need it in the file
    groups = collections.OrderedDict()
    for t in todo:
        if t.get("head"):
            groups.setdefault((t["page"], t["n"]["part"], t["n"]["measure"], t["n"]["beat"], t["n"]["staff"]), []).append(t)
    drawn = collections.defaultdict(list)
    for pg, gs in glyphs.items():
        seen = []
        for a in gs:
            if a["t"] != "g" or any(a in col for col in seen):
                continue
            col = column(a, gs, 3.0)
            seen.append(col)
            for b in col:
                b["used"] = True
            x1 = max(b["x1"] for b in col)
            lo, hi = min(b["base"] for b in col), max(b["base"] for b in col)
            nearest = {}                                    # (part, staff) -> (distance, group)
            for key, ts in groups.items():
                if key[0] != pg:
                    continue
                sp = ts[0]["sp"]
                # the notes the column stands beside, by their heads (an accidental may stand left of
                # the arpeggio or between it and the heads)
                beside = [t for t in ts if lo - sp <= t["head"]["base"] <= hi + sp]
                if not beside:
                    continue
                d = min(t["head"]["x0"] for t in beside) - x1
                if -0.8 * sp <= d <= 8 * sp and d < nearest.get((key[1], key[4]), (99999,))[0]:
                    nearest[(key[1], key[4])] = (d, key)
            for d, key in nearest.values():
                drawn[key].append(col)
    # one column for both staves of a part on one beat: one arpeggio through both. The file says so
    # by giving the arpeggios of both staves one number (two numbers: two arpeggios)
    def other(key):
        return next((k2 for k2 in groups if k2[:4] == key[:4] and k2[4] != key[4]), None)
    said = set()
    for key, ts in groups.items():
        wants = any("arpeggiate" in t["n"]["marks"] for t in ts)
        k2 = other(key)
        through = k2 is not None and any(c is c2 for c in drawn[key] for c2 in drawn[k2])
        numbers = {t["n"]["arpeggio"] for t in ts if t["n"]["arpeggio"]}
        numbers2 = {t["n"]["arpeggio"] for t in groups[k2] if t["n"]["arpeggio"]} if k2 else set()
        if wants and not drawn[key]:
            ts[0]["r"]["problems"].append("its arpeggiate is not on the page")
        elif through and (key[:4] not in said):
            if not wants or not numbers2 or numbers != numbers2:
                said.add(key[:4])
                first = min((key, k2), key=lambda kk: kk[4])
                r = groups[first][0]["r"]
                r["through"] = True
                r["problems"].append("one arpeggio through both staves on the page; " + (
                    "the file gives it to one staff only" if not (wants and numbers2) else "in the file two, one on each staff"))
        elif drawn[key] and not wants:
            ts[0]["r"]["problems"].append("arpeggiate on the page, not in the file")
        elif wants and drawn[key] and k2 and drawn[k2] and not through and numbers and numbers == numbers2 and key[:4] not in said:
            said.add(key[:4])
            ts[0]["r"]["problems"].append("two arpeggios on the page, one on each staff; the file joins them into one")
    if smufl:
        # MuseScore draws the strokes of a tremolo as shapes and turns the sign of an arpeggio on its
        # side: neither is looked for. And a mark between two staves, or between two notes of one
        # moment, that is missing with one and too many with the other is the mark of the first.
        for t in todo:
            t["r"]["problems"] = [q for q in t["r"]["problems"] if "tremolo" not in q and "arpeggi" not in q]
        too_many = {}
        for t in todo:
            for q in t["r"]["problems"]:
                if q.endswith(" on the page, not in the file"):
                    too_many.setdefault((t["n"]["measure"], t["n"]["beat"], q[:-len(" on the page, not in the file")]), []).append((t, q))
        for t in todo:
            for q in list(t["r"]["problems"]):
                kind = q[4:-len(" is not on the page")] if q.startswith("its ") and q.endswith(" is not on the page") else None
                there = too_many.get((t["n"]["measure"], t["n"]["beat"], kind))
                if there:
                    t2, q2 = there.pop()
                    t["r"]["problems"].remove(q)
                    t2["r"]["problems"].remove(q2)
    # dots the file does not have: right of a head, on its height, not taken by anything else
    for t in todo:
        g = t.get("head")
        if g is None:
            continue
        sp = t["sp"]
        for a in glyphs[t["page"]]:
            if a["t"] == "." and not a["used"] and g["x1"] + 0.1 * sp <= a["x0"] <= g["x1"] + 1.2 * sp and abs(a["base"] - g["base"]) <= 0.75 * sp:
                a["used"] = True
                t["r"]["problems"].append("a dot on the page, not in the file")
    # heads on the page that no note of the file has: where they are, and what they are
    extra = []
    for pg, gs in glyphs.items():
        for g in gs:
            if g["kind"] != "head" or g["used"]:
                continue
            e = dict(page=pg + 1, x=round(g["x0"], 1), y=round(g["base"], 1), head=g["head"])
            for s_ in L:
                if s_["page"] != pg:
                    continue
                m = next((m for m in s_["measures"] if m["left"] - 1 <= g["x0"] <= m["right"]), None)
                st = min(s_["staves"], key=lambda st: abs((st["top"] + st["bottom"]) / 2 - g["base"]))
                if m is None or abs((st["top"] + st["bottom"]) / 2 - g["base"]) > 8 * s_["space"]:
                    continue
                if st["part"] is None:              # a staff whose part could not be told: its notes were not looked for
                    e = None
                    break
                e.update(system=s_["index"] + 1, measure=m["number"], part=st["part"], staff=st["staff"])
                ref = next((t["n"] for t in todo if t["n"]["part"] == st["part"] and t["n"]["staff"] == st["staff"] and t["n"]["measure"] == m["number"] and not t["n"]["unpitched"]), None)
                if ref is not None:
                    e["pitch"] = letter(ref["d"] + round((note_y(st, ref, s_["space"]) - g["base"]) / s_["space"] * 2))
            if e is not None:
                extra.append(e)
    return dict(results=results, heads_not_in_the_file=extra, clef_time=clef_time,
                counts=dict(notes=len(todo), found=sum(1 for t in todo if t.get("head") and "steps" not in t),
                            accidentals=sum(1 for t in todo if t["n"]["accidental"]), dots=sum(t["n"]["dots"] for t in todo),
                            marks=sum(len(t["n"]["marks"]) for t in todo)))


def clefs_on_the_page(todo, clef_changes):
    """A clef change that the page draws at another note than the file has it. Finale writes a
    clef change inside a measure where the first voice reaches it, which is not always where the
    page draws it; the notes of that staff between the two places are then drawn in the other
    clef. Where exactly those notes are off, every one by what the two clefs make, and they are
    the notes right before the file's clef (the page has it earlier) or right from it on (later),
    the clef goes before the first note that is off, or before the note after the last one.
    Returns [dict(part, staff, measure, beat, to_beat)]; the notes it explains get "clef_time" in
    their result and their message says why."""
    place = lambda clef: 2 * (clef[1] - 1) - clef[0]        # staff step of a pitch = its diatonic number + this
    out = []
    by = collections.defaultdict(list)
    for t in todo:
        if not t["n"]["unpitched"]:
            by[(t["n"]["part"], t["n"]["staff"], t["n"]["measure"])].append(t)
    for key, ts in by.items():
        changes = clef_changes.get(key, [])
        off = [t for t in ts if "steps" in t]
        if len(changes) != 1 or not off:
            continue
        c, new, old = changes[0]
        onsets = sorted({t["n"]["beat"] for t in ts})
        beats = sorted({t["n"]["beat"] for t in off})
        step = place(new) - place(old)                     # a note drawn in the new clef where the file has the old one
        if beats[-1] < c:
            run, want, to = [b for b in onsets if beats[0] <= b < c], step, beats[0]
        elif beats[0] >= c:
            run, want = [b for b in onsets if c <= b <= beats[-1]], -step
            to = next((b for b in onsets if b > beats[-1]), None)
        else:
            continue
        inside = [t for t in ts if t["n"]["beat"] in run]
        if run != beats or to is None or not step or any(t.get("steps") != want for t in inside):
            continue
        out.append(dict(part=key[0], staff=key[1], measure=key[2], beat=c, to_beat=to))
        for t in inside:
            t["r"]["clef_time"] = True
            t["r"]["problems"] = ["drawn in the other clef: the page changes clef before %s, the file at %s" % (beat_text(to), beat_text(c))
                                  if p.startswith("drawn ") else p for p in t["r"]["problems"]]
    return out


def part_name(xml, pid):
    return {p["id"]: p["name"] for p in xml["parts"]}[pid]


def beat_text(b):
    return "beat %.4g" % (b + 1)


def foreign_music_font(pdf_path, pages=3):
    """None when the PDF draws its music with a font this script reads; otherwise the names of its
    fonts that are none of the known text fonts (a Sibelius or MuseScore score: Opus, Helsinki,
    Leland, Bravura), so that the comparison is not made with a page it cannot read."""
    with pdf_pages.open_own(pdf_path) as pdf:
        names = set()
        for page in pdf.pages[:pages]:
            names |= {font(c) for c in page.chars}
    if not names or any(n.startswith(MUSIC_FONTS + SMUFL_FONTS) for n in names):
        return None
    return ", ".join(sorted(names))


def check(score_path, pdf_path):
    """Read both and compare. Returns dict(xml, layout, marks, only_on_the_page), or dict(error)."""
    if ET.parse(score_path).getroot().find("defaults/scaling") is None:
        # positions on the page are read from the file's own (default-x and the like, in tenths);
        # a file that gives no scaling gives none of them either
        return dict(error="the MusicXML gives no page layout (no <defaults><scaling>): the file cannot be laid "
                          "beside the PDF, so the PDF was not compared")
    other = foreign_music_font(pdf_path)
    if other:
        return dict(error="the PDF draws its music in none of the fonts these scripts read (Finale's: %s; this PDF has %s), "
                          "so its notes and marks were not compared" % (", ".join(MUSIC_FONTS), other))
    x = read_xml(score_path)
    pages = read_pdf(pdf_path, x["parts"], {mk["text"] for mk in x["marks"] if mk["kind"] == "dynamic"})
    if not any(pg.get("systems") for pg in pages):
        return dict(error="the PDF is scanned (pages as pictures): nothing to read" if any(pg.get("scanned") for pg in pages)
                    else "no staves found in the PDF")
    try:
        L, results, only_page = compare(x, pages)
    except SystemExit as e:
        return dict(error=str(e))
    hp = compare_hairpins(x, pages, L)
    smufl = any(pg.get("smufl") for pg in pages)
    nt, clefs = compare_notes(score_path, pages, L, x["pt_per_tenth"], smufl=smufl), []
    if smufl and nt["counts"]["found"] < nt["counts"]["notes"]:
        # notes that are not where the file's clef puts them: has the file lost a clef change? Each staff's
        # lost clefs are believed where its notes then stand where they are drawn
        lost = page_clefs.lost(score_path, pages, L, x["pt_per_tenth"], read_notes(score_path))
        if lost:
            right = lambda res: collections.Counter((r["part"], r["staff"]) for r in res["results"] if not any(q.startswith(("drawn ", "not on the page")) for q in r["problems"]))
            before, after = right(nt), right(compare_notes(score_path, pages, L, x["pt_per_tenth"], smufl=smufl, clefs_add=lost))
            clefs = [c for c in lost if after[(c["part"], c["staff"])] > before[(c["part"], c["staff"])]]
            nt = compare_notes(score_path, pages, L, x["pt_per_tenth"], smufl=smufl, clefs_add=clefs) if clefs else nt
    nt["clefs_lost"] = clefs
    c = nt["counts"]
    if c["found"] < 0.95 * c["notes"]:
        return dict(error="the PDF and the MusicXML are not one version of the score, or not one layout of it: only %d of the file's %d notes are "
                          "where the file puts them, so nothing on the page was compared. Ask for a PDF exported together with the file"
                          % (c["found"], c["notes"]))
    ln = compare_lines(x, pages, L)
    if any(pg.get("smufl") for pg in pages):        # (the wavy line of a SMuFL font is drawn in pieces of another kind)
        ln = dict(results=[], only_on_the_page=[], octave_signs=x["octave_signs"], not_read=True)
    return dict(xml=x, layout=L, marks=results, only_on_the_page=only_page, hairpins=hp, notes=nt, lines=ln,
                hairpins_only_on_the_page=sum(1 for pg in pages for h in pg.get("hairpins", [])) - sum(len(h.get("drawn", [])) for h in hp))


def letters_apart(res):
    """Dynamics that the page and the file divide otherwise: "sfp" on the page, "sf" and "p" on two notes
    of the file. Where what is missing of a part within two measures and what is too many there have the
    same letters, they are the same marks. Returns their ids."""
    left = [(r["part"], int(r["measure"]), "file", r) for r in res["marks"] if r["found"] == "not on the page" and r["kind"] == "dynamic"]
    left += [(o["part"], int(o["measure"]), "page", o) for o in res.get("only_on_the_page", []) if o["kind"] == "dynamic" and o.get("part")]
    same = set()
    for part, m, _, _ in left:
        for reach in (0, 1):
            near = [x for x in left if x[0] == part and m <= x[1] <= m + reach]
            spell = lambda side: "".join(sorted("".join(x[3]["text"] for x in near if x[2] == side)))
            if spell("file") and spell("file") == spell("page"):
                same |= {id(x[3]) for x in near}
    return same


def findings(res):
    """The differences that matter for the parts, one dict each: kind (staff, note, missing, end;
    hairpin_start, hairpin_end, hairpin_missing, hairpin_staff; note_page, note_extra,
    arpeggio_through, clef_time; line_page, line_missing),
    measure, part id, staff, text, and where the page has it."""
    out = []
    parted = letters_apart(res)
    for r in res["marks"]:
        base = dict(measure=int(r["measure"]), part=r["part"], staff=r["staff"], text=r["text"], kind_of_mark=r["kind"], beat=r["beat"])
        if id(r) in parted:
            continue
        if r["found"] == "not on the page" and not r["score_text"]:
            # (MuseScore writes what it shows: a mark not found on its page was not read there)
            out.append(dict(base, kind="missing" if not res["xml"]["musescore"] else "not_found"))
        if r["found"] != "on the page":
            continue
        if r["staff_clear"]:
            out.append(dict(base, kind="staff", drawn_with=r["drawn_staff"][0], drawn_staff=r["drawn_staff"][1]))
        if r.get("points_elsewhere"):
            out.append(dict(base, kind="note", to_measure=int(r["points_to"][0]), to_beat=r["points_to"][1]))
        if r.get("at_end"):
            out.append(dict(base, kind="end", to_measure=int(r["points_to"][0]) if r.get("points_to") else int(r["measure"]) + 1))
    for o in res.get("only_on_the_page", []):       # a dynamic of the page that the file does not have
        if o["kind"] == "dynamic" and o.get("part") and o["clear"] and o["text"] in make_part.DYNAMICS | {mk["text"] for mk in res["marks"]} and id(o) not in parted and not any(     # (one the page prints twice is there once already)
                r["kind"] == "dynamic" and r["text"] == o["text"] and (r["measure"] == o["measure"] or r.get("at_end") and int(r["measure"]) + 1 == int(o["measure"]))
                and (r["found"] == "staff not shown on this system" or (r["part"] == o["part"] and abs(r["beat"] - o["beat"]) < 0.01))
                or r["kind"] == "dynamic" and (r["part"], r["measure"]) == (o["part"], o["measure"]) and abs(r["beat"] - o["beat"]) < 0.01
                and set(o["text"]) < set(r["text"])         # (a letter left over where the page has "sf" twice, one over the other)
                for r in res["marks"]):
            out.append(dict(kind="extra", measure=int(o["measure"]), part=o["part"], staff=o["staff"], text=o["text"], beat=o["beat"], page=o["page"]))
    nt = res.get("notes") or {}
    for c in nt.get("clef_time", []):
        out.append(dict(kind="clef_time", part=c["part"], staff=c["staff"], measure=int(c["measure"]), beat=c["beat"], to_beat=c["to_beat"]))
    for c in nt.get("clefs_lost", []):
        out.append(dict(kind="clef_lost", part=c["part"], staff=c["staff"], measure=c["measure"], beat=c["beat"], clef=c["clef"]))
    for r in nt.get("results", []):
        rest = [p for p in r["problems"] if not p.startswith("one arpeggio through both staves") and not (r.get("clef_time") and p.startswith("drawn in the other clef"))]
        if rest:
            out.append(dict(kind="note_page", part=r["part"], staff=r["staff"], measure=int(r["measure"]), beat=r["beat"], pitch=r["pitch"],
                            problems=rest))
        if r.get("through"):
            out.append(dict(kind="arpeggio_through", part=r["part"], measure=int(r["measure"]), beat=r["beat"]))
    for e in nt.get("heads_not_in_the_file", []):
        out.append(dict(kind="note_extra", part=e.get("part"), staff=e.get("staff"), measure=int(e["measure"]) if e.get("measure") else None,
                        pitch=e.get("pitch"), page=e["page"]))
    for r in (res.get("lines") or {}).get("results", []):
        base = dict(part=r["part"], staff=r["staff"], line=r["kind"], measure=int(r["start"]["measure"]), beat=r["start"]["beat"])
        if r["found"] == "not on the page":
            out.append(dict(base, kind="line_missing"))
        elif r["found"] == "on the page" and not (r.get("start_ok", True) and r.get("end_ok", True)):
            out.append(dict(base, kind="line_page", start_ok=r.get("start_ok", True), end_ok=r.get("end_ok", True)))
    for h in res.get("hairpins", []):
        base = dict(part=h["part"], staff=h["staff"], type=h["type"])
        if h["found"] == "not on the page":
            out.append(dict(base, kind="hairpin_missing", measure=int(h["start"]["measure"]), beat=h["start"]["beat"]))
        if h["found"] != "on the page":
            continue
        if h["staff_clear"]:
            out.append(dict(base, kind="hairpin_staff", measure=int(h["start"]["measure"]), beat=h["start"]["beat"],
                            drawn_with=h["drawn_staff"][0], drawn_staff=h["drawn_staff"][1]))
        if not h["start_ok"]:
            out.append(dict(base, kind="hairpin_start", measure=int(h["start"]["measure"]), beat=h["start"]["beat"],
                            to_measure=int(h["page_start"][0]), to_beat=h["page_start"][1]))
        if not h["end_ok"]:
            out.append(dict(base, kind="hairpin_end", measure=int(h["stop"]["measure"]), beat=h["stop"]["beat"],
                            to_measure=int(h["page_stop"][0]), to_beat=h["page_stop"][1],
                            last_note=[int(h["page_last_note"][0]), h["page_last_note"][1]]))
    return out


def proposals(found, piece_parts):
    """What the piece file gets from the findings (case 1: the parts follow the page).
    text_remove {part: [[m, text]]}  a mark the page does not have
    text_move   [{measure, text, from: [parts], to: [parts]}]  drawn with another staff
    text_shift  {part: [[m, text, to_m, to_beat]]}  drawn at another note
    hairpin_shift {part: [[m, beat, "start" or "stop", to_m, to_beat]]}  a hairpin drawn over other
                notes than its beats cover: its start or stop goes where the page has it
    arpeggio_through {part: [[m, beat]]}  one arpeggio through both staves on the page, which the
                file gives to one staff or as two
    clef_time   {part: [[m, staff, beat, to_beat]]}  a clef change inside a measure that the page
                draws at another note than the file has it
    dynamics_add {part: [[m, beat, text]]}  a dynamic of the page that the file does not have
    clefs_add   {part: [[m, staff, beat, clef]]}  a clef change of the page that the file has lost
    A mark after the last note of a measure needs nothing: make_part.py moves it."""
    names = {}
    for p in piece_parts:
        if "skip" not in p:
            names.setdefault(p["part_id"], []).append(p["name"])
    remove, move, shift, hairpin, arpeggio, clef, add, clefs = {}, [], {}, {}, {}, {}, {}, {}
    for f in found:
        own = names.get(f["part"], [])
        if f["kind"] == "missing":
            for n in own:
                remove.setdefault(n, []).append([f["measure"], f["text"]])
        elif f["kind"] == "extra":
            for n in own:
                add.setdefault(n, []).append([f["measure"], round(f["beat"], 4), f["text"]])
        elif f["kind"] == "staff":
            move.append(dict(measure=f["measure"], text=f["text"], **{"from": own, "to": names.get(f["drawn_with"], [])}))
        elif f["kind"] == "note":
            for n in own:
                shift.setdefault(n, []).append([f["measure"], f["text"], f["to_measure"], f["to_beat"]])
        elif f["kind"] in ("hairpin_start", "hairpin_end"):
            for n in own:
                hairpin.setdefault(n, []).append([f["measure"], round(f["beat"], 4), "start" if f["kind"] == "hairpin_start" else "stop",
                                                  f["to_measure"], round(f["to_beat"], 4)])
        elif f["kind"] == "arpeggio_through":
            for n in own:
                arpeggio.setdefault(n, []).append([f["measure"], round(f["beat"], 4)])
        elif f["kind"] == "clef_lost":
            for n in own:
                clefs.setdefault(n, []).append([f["measure"], f["staff"], f["beat"], f["clef"]])
        elif f["kind"] == "clef_time":
            for n in own:
                clef.setdefault(n, []).append([f["measure"], f["staff"], round(f["beat"], 4), round(f["to_beat"], 4)])
    return dict(text_remove=remove, text_move=move, text_shift=shift, hairpin_shift=hairpin, arpeggio_through=arpeggio, clef_time=clef, dynamics_add=add, clefs_add=clefs)


def report(res):
    """The differences as lines of text (markdown)."""
    x, L, results, only_page = res["xml"], res["layout"], res["marks"], res["only_on_the_page"]
    out = []
    found = [r for r in results if r["found"] == "on the page"]
    out.append("Systems %d, measures %d, all as in the file; marks in the file %d, found on the page %d."
               % (len(L), sum(len(s["measures"]) for s in L), len(results), len(found)))

    def who(r):
        return "%s%s" % (part_name(x, r["part"]), " (staff %d)" % r["staff"] if any(p["id"] == r["part"] and p["staves"] > 1 for p in x["parts"]) else "")
    out.append("\n## Drawn with another staff than the file attaches it to\n")
    for r in found:
        if r["staff_clear"]:
            d = r["drawn_staff"]
            out.append("- m. %s \"%s\": attached to %s, drawn with %s%s" % (r["measure"], r["text"], who(r), part_name(x, d[0]), " (staff %d)" % d[1] if d[1] > 1 else ""))
    out.append("\n## Drawn at another note than the file attaches it to\n")
    for r in found:
        if r.get("points_elsewhere"):
            t = r["points_to"]
            out.append("- %s \"%s\": attached to m. %s %s%s; drawn at m. %s %s (%+.1f spaces from its own beat)" % (
                who(r), r["text"], r["measure"], beat_text(r["beat"]), " (after the last note)" if r["at_end"] else "", t[0], beat_text(t[1]), r["off_own_beat"]))
    out.append("\n## Attached after the last note of a measure (make_part.py moves it: to the start of the next measure, a dynamic over rests to the entrance)\n")
    for r in results:
        if r.get("at_end"):
            out.append("- m. %s %s: \"%s\"%s" % (r["measure"], who(r), r["text"], " (drawn at m. %s %s)" % (r["points_to"][0], beat_text(r["points_to"][1])) if r.get("points_to") else ""))
    out.append("\n## In the file, not on the page\n")
    shown = {}
    for r in results:
        if r["found"] == "staff not shown on this system":
            shown.setdefault((r["measure"], norm(r["text"])), []).append(who(r))
            continue
        if r["found"] != "on the page":
            out.append("- m. %s %s: \"%s\" (%s)" % (r["measure"], who(r), r["text"], r["found"]))
    out.append("\n## Attached to a staff the system does not show (score text of a reduced system; nothing to do)\n")
    for (m, t), ws in sorted(shown.items(), key=lambda kv: int(kv[0][0])):
        out.append("- m. %s \"%s\": %s" % (m, [r["text"] for r in results if r["measure"] == m and norm(r["text"]) == t][0], ", ".join(ws)))
    out.append("\n## On the page, not in the file\n")
    c = collections.Counter((o["page"], o["kind"], " ".join(o["text"].split()),
                             ", %s m. %s %s" % (part_name(x, o["part"]), o["measure"], beat_text(o["beat"])) if o.get("part") else "") for o in only_page)
    for (pg, kd, t, place), n in sorted(c.items()):
        out.append("- page %d%s: %s \"%s\"%s" % (pg, place, kd, t, " x%d" % n if n > 1 else ""))
    nt = res.get("notes")
    if nt:
        out.append("\n# Notes\n")
        out.append(notes_lines(x, nt))
    if res.get("lines"):
        out.append("\n# Trills and pedal marks\n")
        out.append(lines_text(x, res["lines"]))
    hp = res.get("hairpins", [])
    if hp:
        out.append("\n# Hairpins\n")
        out.append("Hairpins in the file %d, found on the page %d; on the page and not in the file %d."
                   % (len(hp), sum(1 for h in hp if h["found"] == "on the page"), res.get("hairpins_only_on_the_page", 0)))
        out += ["", hairpin_lines(x, hp)]
    return "\n".join(out)


def notes_lines(x, nt):
    """The notes of the file against the page, as lines of text."""
    c = nt["counts"]
    out = ["Notes in the file %d, found where the file puts them %d (unpitched notes: checked for being there, not for "
           "their height); with them %d accidentals, %d dots and %d marks (staccato, accent, tenuto, tremolo, trill, "
           "arpeggio). Heads on the page that no note of the file has: %d." % (c["notes"], c["found"], c["accidentals"], c["dots"],
                                                                             c["marks"], len(nt["heads_not_in_the_file"])),
           "", "## Differences", ""]
    bad = [r for r in nt["results"] if r["problems"]]
    for r in bad:
        out.append("- %s, m. %s %s, %s: %s" % (part_name(x, r["part"]), r["measure"], beat_text(r["beat"]), r["pitch"] or "unpitched",
                                               "; ".join(r["problems"])))
    if not bad:
        out.append("- none")
    out += ["", "## Heads on the page, not in the file", ""]
    for e in nt["heads_not_in_the_file"]:
        out.append("- page %d%s: a %s head%s" % (e["page"], ", %s m. %s" % (part_name(x, e["part"]), e["measure"]) if e.get("part") else "",
                                                 e["head"], " (%s)" % e["pitch"] if e.get("pitch") else ""))
    if not nt["heads_not_in_the_file"]:
        out.append("- none")
    return "\n".join(out)


def hairpin_text(x, h):
    a, z = h["start"]["measure"], h["stop"]["measure"]
    return "%s, %s %s" % (part_name(x, h["part"]), h["type"], "m. %s" % a if a == z else "mm. %s-%s" % (a, z))


def at_text(x, part, measure, beat):
    if beat >= x["lengths"].get((part, measure), 99) - 1e-6:
        return "the barline of m. %s" % measure
    return "m. %s %s" % (measure, beat_text(beat))


def hairpin_lines(x, hp):
    """The hairpins drawn over other notes than their beats in the file cover, as lines of text."""
    out = []
    out.append("## Drawn on through the note its stop stands at (the stop goes after that note)\n")
    for h in hp:
        if h.get("end_ok") is False:
            ln, st = h["page_last_note"], h["page_stop"]
            to = "to the barline" if st[1] >= x["lengths"].get((h["part"], st[0]), 99) - 1e-6 else "to %s" % beat_text(st[1])
            later = (int(ln[0]), ln[1]) >= (int(h["stop"]["measure"]), h["stop"]["beat"])
            if later:
                out.append("- %s: stops at %s; drawn through the note there, %s" % (hairpin_text(x, h), at_text(x, h["part"], h["stop"]["measure"], h["stop"]["beat"]), to))
    out.append("\n## Drawn ending before the last note its beats cover\n")
    for h in hp:
        if h.get("end_ok") is False:
            ln, st = h["page_last_note"], h["page_stop"]
            if (int(ln[0]), ln[1]) < (int(h["stop"]["measure"]), h["stop"]["beat"]):
                out.append("- %s: stops at %s; drawn ending before m. %s %s" % (hairpin_text(x, h), at_text(x, h["part"], h["stop"]["measure"], h["stop"]["beat"]), st[0], beat_text(st[1])))
    out.append("\n## Drawn from another note than its start\n")
    for h in hp:
        if h.get("start_ok") is False:
            ps = h["page_start"]
            out.append("- %s: starts at m. %s %s; drawn from m. %s %s" % (hairpin_text(x, h), h["start"]["measure"], beat_text(h["start"]["beat"]), ps[0], beat_text(ps[1])))
    out.append("\n## Drawn with another staff, or not on the page\n")
    for h in hp:
        if h["found"] == "on the page" and h["staff_clear"]:
            out.append("- %s: drawn with %s" % (hairpin_text(x, h), part_name(x, h["drawn_staff"][0])))
        elif h["found"] not in ("on the page", "staff not shown on this system"):
            out.append("- %s (%s)" % (hairpin_text(x, h), h["found"]))
    for i in range(len(out) - 1, -1, -1):          # a heading with nothing under it
        if out[i].lstrip("\n").startswith("## ") and (i + 1 == len(out) or out[i + 1].lstrip("\n").startswith("## ")):
            out.insert(i + 1, "- none")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("pdf")
    ap.add_argument("--out", help="every mark, as JSON")
    a = ap.parse_args()
    res = check(a.score, a.pdf)
    if "error" in res:
        raise SystemExit(res["error"])
    if a.out:
        json.dump(dict(marks=res["marks"], only_on_the_page=res["only_on_the_page"], hairpins=res["hairpins"],
                       notes=dict(counts=res["notes"]["counts"], differences=[r for r in res["notes"]["results"] if r["problems"]],
                                  heads_not_in_the_file=res["notes"]["heads_not_in_the_file"], clef_time=res["notes"]["clef_time"])),
                  open(a.out, "w"), ensure_ascii=False, indent=1)
    print(report(res))
