"""Clef changes that a score PDF shows and its MusicXML has lost.

A MusicXML file can lose a clef change on its way out of the notation program (the file of a string
quartet, exported by MuseScore 4.5, had lost ten: the viola goes into the treble clef and the file
never takes it back). The notes are right, and the part is written in a clef the player does not read
there. Two ways to see it:

    lost(path, pages, layout, scale)    with a PDF whose music font can be read (score_marks.py):
                                        the clefs of every staff on the page beside those of the file
    said_twice(root)                    from the file alone: a change to the clef that is already in
                                        force can mean that a change back is missing before it

What is found goes into the piece file as `clefs_add` ({"part name": [[measure, staff, beat, clef]]},
beat from 0 in quarter notes, clef "G2", "C3", "C4", "F4", "G2-1" for an octave lower), and add()
writes it into the staff before anything is made of it.
"""
import collections
import re
import xml.etree.ElementTree as ET

import score_shape

# the clefs of a music font with the common layout (SMuFL): (sign, octave change)
GLYPHS = {0xE050: ("G", 0), 0xE051: ("G", -2), 0xE052: ("G", -1), 0xE053: ("G", 1), 0xE054: ("G", 2), 0xE05C: ("C", 0), 0xE05D: ("C", -1),
          0xE062: ("F", 0), 0xE063: ("F", -2), 0xE064: ("F", -1), 0xE065: ("F", 1), 0xE066: ("F", 2), 0xE069: ("percussion", 0), 0xE06A: ("percussion", 0),
          0xE07A: ("G", 0), 0xE07B: ("C", 0), 0xE07C: ("F", 0)}
ORDER = ("footnote", "level", "divisions", "key", "time", "staves", "part-symbol", "instruments", "clef", "staff-details", "transpose", "measure-style")


def spell(sign, line, octave=0):
    return "percussion" if sign == "percussion" else "%s%d%s" % (sign, line, "%+d" % octave if octave else "")


def spelled(clef):
    """The name of a <clef>."""
    return spell(clef.findtext("sign"), int(clef.findtext("line") or 2), int(clef.findtext("clef-octave-change") or 0))


def unspell(name):
    """(sign, line, octave change) of "C3", "G2-1", or None."""
    m = re.fullmatch(r"([GCF])([1-5])([+-][12])?", name or "")
    return (m.group(1), int(m.group(2)), int(m.group(3) or 0)) if m else None


def words(name):
    """A clef for a reader."""
    return {"G2": "treble clef", "F4": "bass clef", "C3": "alto clef", "C4": "tenor clef", "G2-1": "treble clef an octave lower"}.get(name, "clef %s" % name)


def on_page(page):
    """The clefs of a PDF page that one_layout has read: [dict(sign, octave, x0, x1, base, size)]."""
    out = []
    for c in page.chars:
        if "SMuFL" in c["fontname"] and c["text"] and ord(c["text"][0]) in GLYPHS:
            sign, octave = GLYPHS[ord(c["text"][0])]
            out.append(dict(sign=sign, octave=octave, x0=c["x0"], x1=c["x1"], base=page.height - c["matrix"][5], size=c["size"]))
    return out


def in_file(root):
    """{(part id, staff): [(measure index, beat, clef)]} in the order of time; and the measure numbers."""
    out, numbers = collections.defaultdict(list), []
    for part in root.findall("part"):
        div = 1
        numbers = [m.get("number") for m in part.findall("measure")]
        for mi, m in enumerate(part.findall("measure")):
            pos = 0
            for el in m:
                if el.tag == "attributes":
                    div = int(el.findtext("divisions") or div)
                    for c in el.findall("clef"):
                        out[(part.get("id"), int(c.get("number") or 1))].append((mi, pos / div, spelled(c)))
                elif el.tag in ("backup", "forward"):
                    pos += int(el.findtext("duration") or 0) * (1 if el.tag == "forward" else -1)
                elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                    pos += int(el.findtext("duration") or 0)
    for v in out.values():
        v.sort(key=lambda e: e[:2])
    return out, numbers


def lost(path, pages, layout, scale, notes):
    """[dict(part, staff, measure, beat, clef, before)]: clefs of the page that the file does not have
    there, neither at that place nor anywhere in that measure. notes: score_marks.read_notes(path)."""
    root = ET.parse(path).getroot()
    score_shape.count_measures(root)
    have, numbers = in_file(root)
    at = {n: k for k, n in enumerate(numbers)}
    drawn = {pg["index"]: pg.get("clefs") or [] for pg in pages if "systems" in pg}
    place = {m["number"]: m for s in layout for m in s["measures"]}
    onsets = collections.defaultdict(dict)                  # measure -> {beat: the leftmost x of its notes}
    for n in notes:
        if n["x"] is not None and n["measure"] in place:
            x = place[n["measure"]]["left"] + n["x"] * scale
            onsets[n["measure"]][n["beat"]] = min(x, onsets[n["measure"]].get(n["beat"], x))
    seen = collections.defaultdict(list)                    # (part, staff) -> [(measure index, beat, clef)] on the page
    for s in layout:
        sp = s["space"]
        for st in s["staves"]:
            if st["part"] is None or st["lines"] != 5:
                continue
            for c in sorted(drawn.get(s["page"], ()), key=lambda c: c["x0"]):
                line = (st["bottom"] - c["base"]) / sp + 1
                if c["sign"] == "percussion" or not 0.8 <= line <= 5.2 or abs(line - round(line)) > 0.25 or not st["x0"] - sp <= c["x0"] <= st["x1"] + 2 * sp:
                    continue
                name, first = spell(c["sign"], round(line), c["octave"]), s["measures"][0]
                m = next((m for m in s["measures"] if c["x0"] <= m["right"]), None)
                later = sorted((x, b) for b, x in onsets[m["number"]].items() if x > c["x0"]) if m else []
                if m is first and c["x0"] - st["x0"] < 4 * sp:
                    where = (at[first["number"]], 0.0)      # the clef every system begins with
                elif later:
                    where = (at[m["number"]], min(b for _, b in later))
                elif m:
                    where = (at[m["number"]] + 1, 0.0)      # after the last note: for the next measure
                else:
                    continue
                seen[(st["part"], st["staff"])].append(where + (name,))
    out = []
    for key, clefs in seen.items():
        clefs.sort(key=lambda e: e[:2])
        added, mine = [], have.get(key, [])
        for mi, beat, name in clefs:
            if mi >= len(numbers):
                continue
            before = [e for e in mine + added if e[:2] <= (mi, beat + 0.001)]
            now = max(before, key=lambda e: e[:2])[2] if before else None
            near = any(e[2] == name and (mi, 0) <= e[:2] <= (mi + 1, 0.001) for e in mine)     # (at another note of this measure: clef_time)
            if now and now != name and not near:
                added.append((mi, beat, name))
                out.append(dict(part=key[0], staff=key[1], measure=int(numbers[mi]), beat=round(beat, 4), clef=name, before=now))
    return out


def said_twice(root):
    """[dict(part, staff, clef, since, measure)]: a clef change to the clef that has been in force since `since`."""
    out = []
    have, numbers = in_file(root)
    for (part, staff), clefs in have.items():
        last = None
        for mi, beat, name in clefs:
            if last and last[2] == name and name != "percussion" and mi > last[0] and last[0] > 0:
                out.append(dict(part=part, staff=staff, clef=name, since=int(numbers[last[0]]), measure=int(numbers[mi])))
            last = last if last and last[2] == name else (mi, beat, name)
    return out


def add(part, clefs):
    """Writes clef changes into a staff: [[measure, staff, beat, clef]]. Returns (done, not done with the reason).
    A change that is there already is left alone."""
    done, not_done = [], []
    for num, staff, beat, name in clefs:
        m, what = part.find("measure[@number='%s']" % num), unspell(name)
        if m is None or what is None:
            not_done.append([num, staff, beat, name, "no such measure" if m is None else "no such clef"])
            continue
        div = 1
        for x in part.findall("measure"):
            for a in x.findall("attributes"):
                div = int(a.findtext("divisions") or div)
            if x is m:
                break
        at, pos, spot = int(round(beat * div)), 0, None
        children, home = list(m), None
        for k, el in enumerate(children):
            if pos == at and el.tag == "attributes" and any(spelled(c) == name and (c.get("number") or "1") == str(staff) for c in el.findall("clef")):
                home = el
                break
            if pos == at and spot is None and (el.tag in ("note", "direction", "forward", "harmony") or el.tag == "attributes" and at == 0):
                spot = k
            if el.tag in ("backup", "forward"):
                pos += int(el.findtext("duration") or 0) * (1 if el.tag == "forward" else -1)
            elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                pos += int(el.findtext("duration") or 0)
        if home is not None:
            continue
        if spot is None:
            not_done.append([num, staff, beat, name, "nothing begins at that beat"])
            continue
        clef = ET.Element("clef")
        if int(staff) > 1 or part.find("measure/attributes/staves") is not None:
            clef.set("number", str(staff))
        ET.SubElement(clef, "sign").text = what[0]
        ET.SubElement(clef, "line").text = str(what[1])
        if what[2]:
            ET.SubElement(clef, "clef-octave-change").text = str(what[2])
        if children[spot].tag == "attributes":
            a = children[spot]
            for old in [c for c in a.findall("clef") if (c.get("number") or "1") == str(staff)]:
                a.remove(old)
            a.insert(next((i for i, e in enumerate(a) if ORDER.index(e.tag) > ORDER.index("clef")), len(a)) if all(e.tag in ORDER for e in a) else len(a), clef)
        else:
            a = ET.Element("attributes")
            a.append(clef)
            m.insert(spot, a)
        done.append([num, staff, beat, name])
    return done, not_done


def add_to(root, clefs):
    """The same for a whole score: [[part id, measure, staff, beat, clef]]."""
    done, not_done = [], []
    for pid, *x in clefs:
        part = root.find("part[@id='%s']" % pid)
        a, b = add(part, [x]) if part is not None else ([], [x + ["no such staff"]])
        done, not_done = done + a, not_done + b
    return done, not_done


def of_piece(piece, name=None):
    """clefs_add of the piece file with the ids of the staves, for the staves of one part or of all: [[part id, measure, staff, beat, clef]]."""
    own = lambda p: name is None or p["name"] == name or p.get("in") == name
    return [[p["part_id"]] + list(x) for p in piece["parts"] if own(p) for x in piece.get("clefs_add", {}).get(p["name"], [])]
