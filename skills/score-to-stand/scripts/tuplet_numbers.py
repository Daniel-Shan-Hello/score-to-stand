"""The number of a tuplet whose notes are beamed across the two staves of a piano or harp part: MuseScore
sets it over (or under) the notes of one staff, where slurs and accidentals stand; it reads best by the
beam, between the staves. It is moved to just under the beam (over the beam stand the accidentals of the
upper staff). Written by a test run (Dec 20, 2026; see import_repairs.py) for the sextuplets of a
piano part, and taken into the skill after a review; called by render_part.py for parts on two
staves, before the slurs are raised. The page is looked at again after the move: a number not where
it was sent is named, and when the numbers are not all found, none is moved."""
import os
import re

import run_musescore

GAP = 0.4               # staff spaces between the number and the beam
SPANS = re.compile(r"<Tuplet>.*?<endTuplet/>", re.S)


def crossing(text):
    """The tuplets whose chords stand on both staves, in the order of the file."""
    out = []
    for m in SPANS.finditer(text):
        chords = re.findall(r"<Chord>.*?</Chord>", m.group(0), re.S)
        moved = sum("<staffMove>" in c for c in chords)
        if chords and 0 < moved < len(chords):
            out.append(m)
    return out


def with_offsets(text, todo, offsets):
    for m, y in reversed(list(zip(todo, offsets))):
        text = text[:m.start()] + m.group(0).replace("<Number>", '<offset x="0" y="%g"/>\n<Number>' % round(y, 2), 1) + text[m.end():]
    return text


def look(text, cmd, style, folder, svg_shapes, span_at):
    """[(page, system, x, top of the number, where its top should be)] in staff spaces, for the numbers
    beside a beam that has notes on both sides."""
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        os.remove(os.path.join(folder, old))
    src = os.path.join(folder, "numbers.mscx")
    with open(src, "w", encoding="utf-8") as f:
        f.write(text)
    run_musescore.convert(cmd, style, src, [os.path.join(folder, "n.svg")])
    pages = sorted((f for f in os.listdir(folder) if re.match(r"n-\d+\.svg$", f)), key=lambda f: int(re.findall(r"\d+", f)[-1]))
    found = []
    for page_no, page in enumerate(pages):
        shapes = svg_shapes(os.path.join(folder, page))
        lines = sorted({s["box"][1] for s in shapes if s["cls"] == "StaffLines"})
        sp = min((b - a for a, b in zip(lines, lines[1:]) if b - a > 1), default=None)
        if sp is None:
            continue
        stems, beams = [s for s in shapes if s["cls"] == "Stem"], [s for s in shapes if s["cls"] == "Beam"]
        tops = [y for k, y in enumerate(lines) if k == 0 or y - lines[k - 1] > 1.5 * sp][0::2]
        for s in shapes:
            x0, y0, x1, y1 = s["box"]
            if s["cls"] != "Tuplet" or len(s["pts"]) < 6:           # a bracket (the outline of a 7 has 10 points)
                continue
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            near = [(abs((b[0] + b[1]) / 2 - y), b, o) for o in beams for b in [span_at(o, x, sp)] if b and abs((b[0] + b[1]) / 2 - y) < 8 * sp]
            if not near:
                continue
            _, _, beam = min(near, key=lambda n: n[0])
            left, right = beam["box"][0] - 0.2 * sp, beam["box"][2] + 0.2 * sp
            mine = [t["box"] for t in stems if left <= t["box"][0] <= right and t["box"][1] < beam["box"][3] + 0.3 * sp and t["box"][3] > beam["box"][1] - 0.3 * sp]
            mid = (beam["box"][1] + beam["box"][3]) / 2
            if not (any(t[1] < mid - 2 * sp for t in mine) and any(t[3] > mid + 2 * sp for t in mine)):
                continue
            bottom = max(b[1] for _, b, o in near if abs((b[0] + b[1]) / 2 - mid) < 2.5 * sp)      # both strokes of a double beam
            found.append((page_no, sum(1 for t in tops if t <= mid), x / sp, y0 / sp, bottom / sp + GAP))
    return sorted(found)


def by_the_beam(text, cmd, style, folder, svg_shapes, span_at):
    """(text, how many numbers were moved, [what is left over])."""
    todo = crossing(text)
    if not todo:
        return text, 0, []
    before = look(text, cmd, style, folder, svg_shapes, span_at)
    if len(before) != len(todo):
        return text, 0, ["%d tuplets are beamed across the staves, %d of their numbers were found on the pages: none was moved" % (len(todo), len(before))]
    offsets = [f[4] - f[3] for f in before]
    # The offset is written to the tuplet, not to its number: MuseScore 4.7 loses the number's own offset
    # when it saves the file. What the page then shows decides whether it was the right one.
    now = look(with_offsets(text, todo, offsets), cmd, style, folder, svg_shapes, span_at)
    if len(now) != len(todo):
        return text, 0, ["the tuplet numbers were not found again after they were moved: they stay where they were"]
    offsets = [o * (b[4] - b[3]) / (n[3] - b[3]) if abs(n[3] - b[3]) > 0.1 else o for o, b, n in zip(offsets, before, now)]
    text = with_offsets(text, todo, offsets)
    after = look(text, cmd, style, folder, svg_shapes, span_at)
    off = [round(f[3] - f[4], 1) for f in after if abs(f[3] - f[4]) > 0.3]
    return text, len(todo), ["%d tuplet number(s) between the staves are not where they were sent (%s staff spaces off)" % (len(off), off)] if off else []
