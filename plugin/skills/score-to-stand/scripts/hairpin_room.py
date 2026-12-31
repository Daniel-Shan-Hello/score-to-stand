"""Room for short hairpins.

A hairpin is as long as the notes it stands under are wide. Under the last beat of a narrow
measure, behind the letters of a dynamic, that can be the width of a note head: a mark that looks
like a stain and says nothing. The composer's hand-made parts have none shorter than 4.1 staff
spaces (106 hairpins). So a hairpin that comes out shorter than MIN_LENGTH gets what it lacks:
room before the note, rest or barline at which it ends. Only that column of the measure grows; the
planner counts the measure wider by the same amount.

Used by render_part.py, twice: on the trial rendering, where every measure has the width it takes
by itself (the narrowest it will be), and on the finished page, where the text has been placed and
a hairpin can begin later than MuseScore had it.
"""
import re
import xml.etree.ElementTree as ET
from fractions import Fraction

import pdf_pages

import place_text

MIN_LENGTH = 4.0            # staff spaces
PIECE_LENGTH = 3.0          # the same for a piece of a hairpin that dynamics inside it cut (they stand close, and the eye joins the pieces)
AIM = 0.3                   # what a hairpin that was too short is given beyond that
CUT_WHITE = 0.4             # the white on each side of a dynamic that cuts a hairpin (place_text.WHITE_BEHIND)
WRITTEN = 1.08              # MuseScore makes a column a little less wide than the leading space it is told


def in_part(part):
    """The hairpins of a part (the element make_part.py returns), in time:
    [dict(measure, staff, at: quarter notes from the beginning of its measure, end_measure, end, cuts:
    [(measure, at)] of the dynamics that stand inside it)]."""
    events, div, marks = [], 1, []
    for index, m in enumerate(part.findall("measure")):
        t = 0
        for el in m:
            if el.tag == "attributes" and el.findtext("divisions"):
                div = int(el.findtext("divisions"))
            elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                t += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                t -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                t += int(el.findtext("duration") or 0)
            elif el.tag == "direction":
                if el.find("direction-type/dynamics") is not None:
                    marks.append((index, Fraction(t + int(el.findtext("offset") or 0), div), int(m.get("number")), el.findtext("staff") or "1"))
                for w in el.iter("wedge"):
                    if w.get("type") != "continue":
                        events.append((index, Fraction(t + int(el.findtext("offset") or 0), div), len(events), w, int(m.get("number")), el.findtext("staff") or "1"))
    events.sort(key=lambda e: e[:3])
    opened, out = {}, []
    for index, at, _, w, num, staff in events:
        key = (w.get("number", "1"), staff)
        if w.get("type") == "stop":
            h = opened.pop(key, None)
            if h is not None:
                h.update(end_measure=num, end=at, cuts=sorted({(m, t) for i, t, m, st in marks if st == staff and h["from"] < (i, t) < (index, at)}))
                del h["from"]
                out.append(h)
        else:
            opened[key] = {"measure": num, "at": at, "staff": int(staff), "order": len(out), "from": (index, at)}
    return sorted(out, key=lambda h: (h["measure"], h["at"]))


def on_page(pg, sp):
    """The hairpins drawn on a PDF page: [(x0, x1, y)]. One is a stroke of three points with the
    tip in the middle. Where a system break cuts one in two, the piece without the tip is drawn
    as two lines that open towards one side."""
    out = []
    for c in pg.curves:
        pts = c.get("pts") or []
        if len(pts) == 3 and not c.get("fill") and abs(pts[0][0] - pts[2][0]) < 0.5 and 0.3 * sp < c["bottom"] - c["top"] < 2.5 * sp:
            out.append((c["x0"], c["x1"], (c["top"] + c["bottom"]) / 2))
    slanted = [tuple(sorted(l["pts"])) for l in pg.lines if len(l.get("pts") or ()) == 2 and l["x1"] - l["x0"] > 0.5 * sp and 0.05 * sp < l["bottom"] - l["top"] < 1.5 * sp]
    for i, ((ax, ay), (bx, by)) in enumerate(slanted):
        for (cx, cy), (dx, dy) in slanted[i + 1:]:
            if abs(ax - cx) < 0.6 and abs(bx - dx) < 0.6 and (by - ay) * (dy - cy) < 0 and max(abs(ay - cy), abs(by - dy)) < 2.5 * sp:
                out.append((ax, bx, (ay + by + cy + dy) / 4))
    return out


def lengths(pdf_path, systems, part, sp, tops_of=None):
    """[dict(hairpin (one of in_part), length in staff spaces, page, x0, x1, y in points)] for every hairpin that is found on
    the page; of one that a system break cuts in two, each piece (piece: "beginning" or "end"), its
    measures set so that place_of gives the column that makes the piece longer. How they are found: the n-th hairpin of the part in a system is the n-th on the page (a hairpin can begin
    past the barline of its measure, pushed there by a word). systems: from render_part.read_layout. tops_of: for a part whose systems show several
    staves of a section, a function that gives for a page and a system {staff: its top line};
    then the staff a hairpin is on is read from its height."""
    every, out = in_part(part), []
    with pdf_pages.open(pdf_path) as pdf:
        drawn = {}
        for system in systems:
            page = system[0]["page"]
            if page not in drawn:
                drawn[page] = on_page(pdf.pages[page - 1], sp)
            tops = tops_of(pdf.pages[page - 1], system) if tops_of else {1: system[0]["y"]}
            first, last = min(b["first"] for b in system), max(b["last"] for b in system)
            high, low = system[0]["y"] - 9 * sp, system[0]["y1"] + 12 * sp
            here = {}
            for x0, x1, y in drawn[page]:
                if high < y < low and system[0]["x0"] - sp <= x0 < system[-1]["x1"] + sp:
                    above = [st for st, top in tops.items() if top < y]     # under a staff: the lowest staff whose top line is above it
                    staff = max(above, key=lambda st: tops[st]) if above else min(tops, key=lambda st: tops[st])
                    here.setdefault(staff if tops_of else 1, []).append((x0, x1, y))
            whole = {}                          # the hairpins that begin and end in this system
            for h in every:
                if first <= h["measure"] and h["end_measure"] <= last:
                    whole.setdefault(h["staff"] if tops_of else 1, []).append(h)
            for staff in set(whole) | set(here):
                want, pieces = whole.get(staff, []), sorted(here.get(staff, []))
                # what a system break cuts in two: the piece that goes on from the system before is the
                # first of the system, the one that goes on in the next is its last
                mine = [h for h in every if not tops_of or h["staff"] == staff]
                ends_here = lambda h: h["end_measure"] - 1 if h["end"] == 0 and h["end_measure"] > h["measure"] else h["end_measure"]
                before = [h for h in mine if h["measure"] < first <= ends_here(h) <= last]
                after = [h for h in mine if first <= h["measure"] <= last < ends_here(h)]
                closed = [h for h in mine if first <= h["measure"] and ends_here(h) <= last]
                if (before or after) and len(before) < 2 and len(after) < 2 and len(pieces) == len(closed) + len(before) + len(after):
                    if before:
                        x0, x1, y = pieces.pop(0)
                        at_first = before[0]["end_measure"] == first
                        out.append(dict(before[0], measure=first, at=Fraction(-1), end_measure=first if at_first else last, piece="end", length=(x1 - x0) / sp, page=page, x0=x0, x1=x1, y=y))
                    if after:
                        x0, x1, y = pieces.pop()
                        out.append(dict(after[0], end_measure=after[0]["measure"], end=Fraction(10 ** 6), piece="beginning", length=(x1 - x0) / sp, page=page, x0=x0, x1=x1, y=y))
                    want = closed
                if len(want) == len(pieces):    # the n-th of the system is the n-th on the page
                    out += [dict(h, length=(x1 - x0) / sp, page=page, x0=x0, x1=x1, y=y) for h, (x0, x1, y) in zip(want, pieces)]
                    continue
                for box in system:              # otherwise measure by measure, where the numbers agree
                    w = [h for h in want if h["measure"] == box["first"]]
                    d = [p for p in pieces if box["x0"] - 0.5 * sp <= p[0] < box["x1"] - 0.2 * sp]
                    if len(w) == len(d):
                        out += [dict(h, length=(x1 - x0) / sp, page=page, x0=x0, x1=x1, y=y) for h, (x0, x1, y) in zip(w, d)]
    return cut_pieces(out, pdf_path, sp)


def cut_pieces(found, pdf_path, sp):
    """The hairpins of lengths() with those cut by dynamics inside them (place_text.WHITE_BEHIND) given
    piece by piece: each piece has to be long enough to be read, and gets its own room (before the
    dynamic, or the note or barline, at which it ends). On the trial rendering the hairpin still
    stands under those dynamics: what the pieces will be is read from where the letters stand."""
    if not any(h.get("cuts") and not h.get("piece") for h in found):
        return found
    marks, out = [m for m in place_text.pdf_marks(pdf_path, sp)[0] if m["kind"] == "dynamic"], []
    for h in found:
        inside = sorted((m["x"], m["x1"]) for m in marks if m["page"] == h["page"] and h["x0"] + 0.5 * sp < m["x"] and m["x1"] < h["x1"] + 0.2 * sp
                        and -5.5 * sp < m["y"] - h["y"] < 2 * sp)
        if not h.get("cuts") or h.get("piece") or len(inside) != len(h["cuts"]):
            out.append(h)
            continue
        edges = [h["x0"]] + [x + d for a, b in inside for x, d in ((a, -CUT_WHITE * sp), (b, CUT_WHITE * sp))] + [h["x1"]]
        moments = [(h["measure"], h["at"])] + h["cuts"] + [(h["end_measure"], h["end"])]
        for n, (a, b) in enumerate(zip(edges[0::2], edges[1::2])):
            out.append(dict(h, measure=moments[n][0], at=moments[n][1], end_measure=moments[n + 1][0], end=moments[n + 1][1], length=(b - a) / sp, x0=a, x1=b, cut=n + 1))
    return out


def columns(part):
    """{(measure, staff): [moments at which the notes and rests of the first voice of that staff begin, in quarter notes]}"""
    out, div = {}, 1
    for m in part.findall("measure"):
        t, at = 0, {}
        for el in m:
            if el.tag == "attributes" and el.findtext("divisions"):
                div = int(el.findtext("divisions"))
            elif el.tag == "note":
                if el.find("chord") is None and el.find("grace") is None:
                    at.setdefault(int(el.findtext("staff") or 1), {}).setdefault(el.findtext("voice") or "1", []).append(Fraction(t, div))
                    t += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                t -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                t += int(el.findtext("duration") or 0)
        for staff, voices in at.items():
            out[(int(m.get("number")), staff)] = voices[min(voices, key=lambda v: (len(v), v))]
    return out


def inside_a_note(part):
    """The dynamics that come while a note of their staff is held: [(measure, dynamic, how far into the
    note: 0 to 1)]. For a part on one staff."""
    out, div = [], 1
    for m in part.findall("measure"):
        t, spans, marks = 0, [], []
        for el in m:
            if el.tag == "attributes" and el.findtext("divisions"):
                div = int(el.findtext("divisions"))
            elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                spans.append((t, t + int(el.findtext("duration") or 0), el.find("rest") is not None))
                t = spans[-1][1]
            elif el.tag == "backup":
                t -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                t += int(el.findtext("duration") or 0)
            elif el.tag == "direction":
                marks += [(t + int(el.findtext("offset") or 0), d) for dyn in el.iter("dynamics") for d in [next((x.tag for x in dyn if x.tag != "other-dynamics"), None)] if d]
        for at, name in marks:
            held = [(a, b) for a, b, rest in spans if a < at < b and not rest]
            if held and not any(a == at for a, _, _ in spans):
                out.append((int(m.get("number")), name, (at - held[0][0]) / (held[0][1] - held[0][0])))
    return out


def least(h):
    """How long hairpin h (or this piece of one) has to be."""
    return PIECE_LENGTH if h.get("cut") else MIN_LENGTH


def place_of(h, cols):
    """The column whose room makes hairpin h longer: (measure, staff, n) for the n-th note or rest of
    the first voice in the measure the hairpin begins in, (measure, staff, -1) for its barline."""
    starts = cols.get((h["measure"], h["staff"]), [])
    if h["end_measure"] == h["measure"]:
        for n, at in enumerate(starts):
            if at >= h["end"] and at > h["at"]:
                return (h["measure"], h["staff"], n)
    return (h["measure"], h["staff"], -1)


def start_of(h, cols):
    """The column hairpin h begins at, whose room moves its beginning to the right: (measure, staff, n)
    of the note or rest it begins with; the barline before it (measure - 1, staff, -1) for the first;
    None inside a note."""
    starts = cols.get((h["measure"], h["staff"]), [])
    if h["at"] == 0:
        return (h["measure"] - 1, h["staff"], -1)
    return (h["measure"], h["staff"], starts.index(h["at"])) if h["at"] in starts else None


def share_of(h, cols):
    """How much of the room given at its end a hairpin gets: all of it, unless it begins inside a
    note, whose room MuseScore shares out over the length of the note."""
    starts = [at for at in cols.get((h["measure"], h["staff"]), []) if at <= h["at"]]
    if h["end_measure"] != h["measure"] or not starts or h["at"] in starts:
        return 1.0
    if h.get("piece") == "beginning":           # its measure goes on to the barline, and where in the note it begins is not known here
        return 0.5
    return max(0.25, float((h["end"] - h["at"]) / (h["end"] - max(starts))))


def to_the_end(voice):
    """Where a voice of an .mscx measure closes with a mark that stands inside its last note (MuseScore
    steps back to the moment with a <location> and leaves it there): the step forward to the end of the measure."""
    spare = re.sub(r"<(Chord|Rest|Spanner|Dynamic|Expression|StaffText|Tuplet)\b.*?</\1>", "", voice, flags=re.S)
    back = sum((Fraction(x) for x in re.findall(r"<location>\s*<fractions>(-?\d+/\d+)</fractions>.*?</location>", spare, re.S)), Fraction(0))
    return "<location>\n<fractions>%d/%d</fractions>\n</location>\n" % (-back.numerator, back.denominator) if back else ""


def widen(text, room, real_measure, first_measure=1):
    """Write the room into an .mscx text. room: {place_of(...): staff spaces}. The leading space of
    a column stands in a <Segment> right after the note, rest or barline of that column; a plain
    barline, which MuseScore does not write, is written for it. Returns (text, places written)."""
    if not room:
        return text, 0
    blocks = re.split(r'(<Staff id="\d+">)', text)
    done = 0
    for b in range(1, len(blocks), 2):
        staff = int(re.search(r"\d+", blocks[b]).group(0))
        mine = {(m, n): v for (m, st, n), v in room.items() if st == staff}
        if not mine or "<Measure" not in blocks[b + 1]:
            continue
        parts = re.split(r"(<Measure(?: [^>]*)?>)", blocks[b + 1])
        num = first_measure - 1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1
            for (m, n), spaces in sorted(mine.items(), reverse=True):
                if m != num:
                    continue
                segment = "<Segment>\n<leadingSpace>%.2f</leadingSpace>\n</Segment>\n" % (spaces * WRITTEN)
                end = parts[i + 1].find("</voice>")
                if end < 0:
                    continue
                voice = parts[i + 1][:end]
                if n < 0:
                    bar = voice.rfind("</BarLine>")
                    if bar >= 0:
                        at = bar + len("</BarLine>")
                        voice = voice[:at] + "\n" + segment + voice[at:]
                    else:
                        voice += to_the_end(voice) + "<BarLine>\n<subtype>normal</subtype>\n</BarLine>\n" + segment
                else:
                    ends = [x.end() for x in re.finditer(r"<(Chord|Rest)>.*?</\1>", voice, re.S)
                            if not re.search(r"<(acciaccatura|appoggiatura|grace\d+(after)?)/>", x.group(0))]
                    if n >= len(ends):
                        continue
                    voice = voice[:ends[n]] + "\n" + segment + voice[ends[n]:]
                parts[i + 1] = voice + parts[i + 1][end:]
                done += 1
        blocks[b + 1] = "".join(parts)
    return "".join(blocks), done
