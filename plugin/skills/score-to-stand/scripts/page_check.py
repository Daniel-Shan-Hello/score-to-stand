"""What runs into what on the finished pages of a part.

MuseScore exports the pages as SVG, where every element says what it is and is drawn with its real
outline. An element is cut into small boxes (the letters of a text, slices of a hairpin, slur or
beam), and two elements collide where boxes of both overlap by more than LEAST staff spaces in both
directions. Used by render_part.py, which makes room where a word runs into the hairpin after it
and names in the review what is left; analysis/tools/collisions.py runs it over finished parts.

Written on Dec 23, 2026, after a word that ran into the hairpin of the next measure had passed
every other check. Tried on 78 finished parts: 52 places, all of them real, one of them in the 47
parts the composer had already looked through. A slur or tie through a note head was not looked
for then (a slur and its notes may touch), nor one through the number of a tuplet, and the
composer found both: they are since Dec 24.
"""
import glob
import os
import re

import run_musescore

LEAST = 0.15                    # staff spaces
TEXT = {"Expression", "StaffText", "SystemText", "Tempo", "RehearsalMark", "Dynamic", "Tuplet", "MMRest", "MeasureNumber", "Text", "InstrumentName",
        "TextLineSegment", "Fingering", "PlayTechAnnotation"}
LINES = {"HairpinSegment", "OttavaSegment", "TrillSegment", "SlurSegment", "TieSegment"}
MUSIC = {"Note", "Stem", "Beam", "Accidental", "Rest", "NoteDot", "Hook", "Articulation", "Clef", "KeySig", "TimeSig", "Tremolo", "TremoloSingleChord",
         "TremoloTwoChord", "Arpeggio", "LedgerLine", "ChordLine"}
CHORD = {"Note", "Stem", "Beam", "Hook", "LedgerLine", "NoteDot", "Accidental", "Tremolo", "TremoloSingleChord", "TremoloTwoChord", "Arpeggio", "ChordLine"}
# what may touch: the parts of a chord among themselves, a slur and the notes it stands over, ...
MAY = [({"SlurSegment", "TieSegment"}, MUSIC | {"SlurSegment", "TieSegment", "Tuplet"}), (CHORD, CHORD), ({"MMRest"}, {"MMRest"}),
       ({"Articulation"}, {"Articulation"}), ({"TrillSegment"}, {"TrillSegment"}), ({"RehearsalMark"}, {"RehearsalMark"}),
       ({"TextLineSegment"}, {"TextLineSegment"}), ({"Clef", "KeySig", "TimeSig"}, {"Clef", "KeySig", "TimeSig"})]


def points_of(attrs):
    text = attrs.get("d") or attrs.get("points") or ""
    t = re.match(r"matrix\(([^)]*)\)", attrs.get("transform", ""))
    a, b, c, d, e, f = (float(v) for v in t.group(1).split(",")) if t else (1, 0, 0, 1, 0, 0)
    out = []
    for piece in re.split(r"(?=M)", text) if attrs.get("d") else [text]:
        n = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", piece)]
        p = [(a * x + c * y + e, b * x + d * y + f) for x, y in zip(n[0::2], n[1::2])]
        if p:
            out.append(p)
    return out


def box_of(pts):
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def read_page(path):
    """(units per point, [dict(cls, box, pts, pieces)]) of an SVG page."""
    text = open(path, encoding="utf-8").read()
    scale = float(re.search(r'viewBox="0 0 ([\d.]+)', text).group(1)) / (float(re.search(r'width="([\d.]+)mm"', text).group(1)) / 25.4 * 72)
    out = []
    for m in re.finditer(r'<(path|polyline|polygon)\s([^>]*?)/?>', text):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(2)))
        pieces = points_of(attrs) if attrs.get("class") else []
        if pieces:
            pts = [p for piece in pieces for p in piece]
            if attrs["class"] == "Dynamic" and attrs.get("fill", "").lower() == "#ffffff":      # the white behind a dynamic that cuts a hairpin
                out.append(dict(cls="White", pts=pts, box=box_of(pts), pieces=pieces))
                continue
            out.append(dict(cls=attrs["class"], pts=pts, box=box_of(pts), pieces=pieces))
    return scale, out


def bezier(p, t):
    u = 1 - t
    return tuple(u ** 3 * p[0][i] + 3 * u * u * t * p[1][i] + 3 * u * t * t * p[2][i] + t ** 3 * p[3][i] for i in (0, 1))


def slices(shape, sp):
    """Small boxes that together cover the element."""
    cls, pts = shape["cls"], shape["pts"]
    x0, y0, x1, y1 = shape["box"]
    if cls in ("SlurSegment", "TieSegment") and len(pts) >= 7:
        a, b = pts[0:4], [pts[0], pts[5], pts[4], pts[3]]
        return [box_of([bezier(e, t) for e in (a, b) for t in (i / 40, (i + 1) / 40)]) for i in range(40)]
    if cls == "HairpinSegment":
        out = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = max(1, int(abs(bx - ax) / (0.5 * sp)))
            for i in range(n):
                a, b, c, d = box_of([(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in (i, i + 1)])
                out.append((a, b - 0.1 * sp, c, d + 0.1 * sp))
        return out
    if cls == "Beam":
        out, n, ring = [], max(1, int((x1 - x0) / (0.5 * sp))), list(zip(pts, pts[1:] + pts[:1]))
        for i in range(n):
            xs, ys = (x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n), []
            for x in xs:
                ys += [ay + (by - ay) * (x - ax) / (bx - ax) for (ax, ay), (bx, by) in ring if min(ax, bx) <= x <= max(ax, bx) and ax != bx]
            if ys:
                out.append((xs[0], min(ys), xs[1], max(ys)))
        return out
    if cls in TEXT and len(shape["pieces"]) > 1:
        return [box_of(p) for p in shape["pieces"]]
    return [shape["box"]]


def allowed(a, b):
    return any((a in x and b in y) or (a in y and b in x) for x, y in MAY)


def pages(mscore, mscz, work_dir):
    """The SVG pages of a MuseScore file."""
    os.makedirs(work_dir, exist_ok=True)
    for old in glob.glob(os.path.join(work_dir, "page*.svg")):
        os.remove(old)
    run_musescore.convert(mscore, None, mscz, [os.path.join(work_dir, "page.svg")])
    found = glob.glob(os.path.join(work_dir, "page-*.svg")) or glob.glob(os.path.join(work_dir, "page.svg"))
    return sorted(found, key=lambda p: int((re.search(r"-(\d+)\.svg", p) or [0, 1])[1]))


def runs_through(line, boxes, sp):
    """How deep (staff spaces) a slur or tie runs through something between its ends; 0 if it does not.
    boxes: what it is made of (slices). A slur touches what belongs to it, so the two are allowed to
    meet (MAY); through a note head, a rest or the number of a tuplet it never goes."""
    p = line["pieces"][0]
    if len(p) < 6:
        return 0.0
    a, b = p[0:4], [p[0], p[5], p[4], p[3]]
    lo, hi = min(p[0][0], p[3][0]) + 0.75 * sp, max(p[0][0], p[3][0]) - 0.75 * sp
    deep = 0.0
    for k in range(1, 200):
        (xa, ya), (xb, yb) = bezier(a, k / 200), bezier(b, k / 200)
        x = (xa + xb) / 2
        if lo <= x <= hi:
            deep = max([deep] + [min(max(ya, yb) - q[1], q[3] - min(ya, yb)) / sp for q in boxes if q[0] <= x <= q[2]])
    return deep


def collisions(svg_pages, systems, sp, least=LEAST):
    """[dict(page, measure, kinds: the two in order of the alphabet, deep: staff spaces, boxes: {kind:
    box in points}, x, y)]. systems: from render_part.read_layout (the measure is the one whose
    box holds the left end of the later element). sp: points."""
    out = []
    for n, path in enumerate(svg_pages, 1):
        scale, shapes = read_page(path)
        unit = sp * scale
        things = sorted(((s, slices(s, unit)) for s in shapes if s["cls"] in TEXT | LINES | MUSIC), key=lambda t: t[0]["box"][0])
        white = [s["box"] for s in shapes if s["cls"] == "White"]
        cuts = lambda a, b: {a["cls"], b["cls"]} == {"Dynamic", "HairpinSegment"} and any(
            w[0] <= d[0] and d[2] <= w[2] and w[1] <= (d[1] + d[3]) / 2 <= w[3] for w in white for d in [(a if a["cls"] == "Dynamic" else b)["box"]])
        for i, (s, bs) in enumerate(things):
            for t, bt in things[i + 1:]:
                if t["box"][0] > s["box"][2]:
                    break
                if t["box"][1] > s["box"][3] or t["box"][3] < s["box"][1] or cuts(s, t):
                    continue
                if {s["cls"], t["cls"]} & {"Note", "Rest", "Tuplet"} and {s["cls"], t["cls"]} & {"SlurSegment", "TieSegment"}:
                    deep = runs_through(*((t, bs) if s["cls"] in ("Note", "Rest", "Tuplet") else (s, bt)), unit)
                elif allowed(s["cls"], t["cls"]):
                    continue
                else:
                    deep = max((min(min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1])) for p in bs for q in bt), default=0) / unit
                if deep <= least:
                    continue
                pts = lambda b: tuple(round(v / scale, 1) for v in b)
                x, y = t["box"][0] / scale, max(s["box"][1], t["box"][1]) / scale
                near = [z for z in systems if z[0]["page"] == n]
                z = min(near, key=lambda z: max(z[0]["y"] - y, y - z[0]["y1"], 0)) if near else None
                box = ([b for b in z if b["x0"] <= x + 1] or [z[0]])[-1] if z else None
                out.append(dict(page=n, measure=box["first"] if box else None, kinds=sorted((s["cls"], t["cls"])), deep=round(deep, 2),
                                boxes=[(s["cls"], pts(s["box"])), (t["cls"], pts(t["box"]))], x=round(x, 1), y=round(y, 1)))
    return out


BESIDE = 0.5                    # staff spaces between a word and the rest after it on its line (0.7 was looked at and is enough)


def words_against_rests(svg_pages, systems, sp):
    """[dict(page, measure, gap, box)]: a word (the label of a cue under a one-line staff) that ends right
    before a rest on its own line. They do not overlap, so collisions() does not name them, but the
    page reads as if the rest belonged to the word. gap: staff spaces between the two; box: of the rest, in points."""
    out = []
    for n, path in enumerate(svg_pages, 1):
        scale, shapes = read_page(path)
        unit = sp * scale
        rests = [s["box"] for s in shapes if s["cls"] == "Rest"]
        for a in (s["box"] for s in shapes if s["cls"] == "StaffText"):
            for b in rests:
                gap = (b[0] - a[2]) / unit
                if not (-LEAST <= gap < BESIDE and min(a[3], b[3]) - max(a[1], b[1]) > 0.2 * unit):
                    continue
                x, y = b[0] / scale, b[1] / scale
                near = [z for z in systems if z[0]["page"] == n]
                z = min(near, key=lambda z: max(z[0]["y"] - y, y - z[0]["y1"], 0)) if near else None
                if z:
                    out.append(dict(page=n, measure=([q for q in z if q["x0"] <= x + 1] or [z[0]])[-1]["first"], gap=round(gap, 2),
                                    box=tuple(round(v / scale, 1) for v in b)))
    return out


WORDS = {"StaffText", "PlayTechAnnotation", "Expression"}


def words_against_words(svg_pages, systems, sp):
    """[dict(page, measure, gap, x, y, before)]: two words over the staff that stand on one line with
    less than a word space between them ("Tous" on the first beat and "arco" on the second read
    "Tousarco"). They do not overlap, so collisions() does not name them. gap: staff spaces between
    the two; measure, x, y: of the later one, in points; before: x of the earlier one. A text with a
    sign in it ("B flat Cl.") is drawn in pieces, which look the same from here: whether the two
    belong to two notes is for the caller to ask (column_of)."""
    out = []
    for n, path in enumerate(svg_pages, 1):
        scale, shapes = read_page(path)
        unit = sp * scale
        words = [s["box"] for s in shapes if s["cls"] in WORDS]
        for a in words:
            for b in words:
                gap = (b[0] - a[2]) / unit
                if a is b or b[0] <= a[0] or not (-LEAST <= gap < BESIDE and min(a[3], b[3]) - max(a[1], b[1]) > 0.5 * unit):
                    continue
                x, y = b[0] / scale, b[1] / scale
                near = [z for z in systems if z[0]["page"] == n]
                z = min(near, key=lambda z: max(z[0]["y"] - y, y - z[0]["y1"], 0)) if near else None
                if z and b[3] / scale < z[0]["y"]:
                    out.append(dict(page=n, measure=([q for q in z if q["x0"] <= x + 1] or [z[0]])[-1]["first"], gap=round(gap, 2), x=x, y=y, before=a[0] / scale))
    return out


TOUCH = 0.3                     # staff spaces between a word or dynamic and the hairpin after it (MuseScore leaves 0.5 where it sets both)


def words_against_hairpins(svg_pages, systems, sp):
    """[dict(page, measure, gap, word, pin)]: a word or a dynamic that ends right where a hairpin of the next note begins
    ("p mysterieux" in a narrow measure): they do not overlap, but the hairpin seems to grow out of the last letter.
    word, pin: the boxes of the two, in points."""
    out = []
    for n, path in enumerate(svg_pages, 1):
        scale, shapes = read_page(path)
        unit = sp * scale
        words, pins = [s["box"] for s in shapes if s["cls"] in WORDS | {"Dynamic"}], [s["box"] for s in shapes if s["cls"] == "HairpinSegment"]
        for a in words:
            for b in pins:
                gap = (b[0] - a[2]) / unit
                if not (-LEAST <= gap < TOUCH and min(a[3], b[3]) - max(a[1], b[1]) > 0.2 * unit):
                    continue
                x, y = b[0] / scale, (b[1] + b[3]) / 2 / scale
                near = [z for z in systems if z[0]["page"] == n]
                z = min(near, key=lambda z: max(z[0]["y"] - y, y - z[0]["y1"], 0)) if near else None
                if z:
                    out.append(dict(page=n, measure=([q for q in z if q["x0"] <= x + 1] or [z[0]])[-1]["first"], gap=round(gap, 2),
                                    word=tuple(v / scale for v in a), pin=tuple(v / scale for v in b)))
    return out


def column_of(svg_page, box, x, y, sp, nearest=False):
    """(which column of notes and rests of a measure on one staff stands at or after x, or nearest
    to it, how many there are). box: the measure (from read_layout), in points; y: near the staff."""
    scale, shapes = read_page(svg_page)
    xs = []
    for s in shapes:
        a, b, c, d = (v / scale for v in s["box"])
        if s["cls"] in ("Note", "Rest") and box["x0"] <= a < box["x1"] and box["y"] - 8 * sp < (b + d) / 2 < box["y"] + 12 * sp:
            xs.append(a)
    cols = []
    for v in sorted(xs):
        if not cols or v - cols[-1] > 0.9 * sp:
            cols.append(v)
    if nearest:
        return (min(range(len(cols)), key=lambda i: abs(cols[i] - x)) if cols else None), len(cols)
    return next((i for i, v in enumerate(cols) if v >= x), None), len(cols)


SAY = {"HairpinSegment": "hairpin", "SlurSegment": "slur", "TieSegment": "tie", "Expression": "word", "StaffText": "word", "SystemText": "tempo text",
       "Tempo": "tempo text", "RehearsalMark": "rehearsal letter", "MMRest": "number of a rest", "MeasureNumber": "measure number", "Tuplet": "tuplet number",
       "OttavaSegment": "octave line", "TrillSegment": "trill line", "TextLineSegment": "line of a text", "NoteDot": "dot", "LedgerLine": "ledger line", "Note": "note"}


def told(found):
    """What collides, for the review: one line for each two kinds on a page."""
    rows = {}
    for c in found:
        rows.setdefault((c["page"], tuple(c["kinds"])), []).append(c)
    return ["%s %s (page %d): %s and %s overlap by up to %.1f staff spaces" % (
        "m." if len({c["measure"] for c in row}) == 1 else "mm.", ", ".join(map(str, sorted({c["measure"] for c in row}, key=lambda m: m or 0))), page,
        *(SAY.get(k, k.lower()) for k in kinds), max(c["deep"] for c in row)) for (page, kinds), row in sorted(rows.items())]
