"""Print a passage of the score, staff by staff, so that it can be read and judged.

For the step in which the AI goes through the scripts' draft (SKILL.md step 2,
references/cue-decisions.md): which line would a resting player recognize here, and where does
it begin? The score PDF shows the page; this shows the same measures as text, one line per
staff and measure:

    Violin I        m. 24  mf  | 8 notes, D5 to B5 | slur | D5:1 F#5:½ G5:½ A5:1 B5:1 ...
    Solo Piano (2)  m. 24  f   | 16 notes, D2 to E4 | chords | ...

    dynamic     the last dynamic written on that staff up to this measure
    notes       how many, lowest and highest written pitch
    flags       chords, slur, staccato, accent, trem, grace, two voices, and words on the staff
    the line    pitch:length in quarter notes; of a chord the top note with "+n" for the others;
                "r" is a rest. Long measures are cut off after --notes events.

Staves that rest through the whole passage are listed at the end by name.

Usage:
    python3 show_passage.py SCORE.musicxml FIRST LAST [--only "Violin I" --only "Oboe 1"] [--notes 16]

Requires: nothing beyond the Python standard library.
"""
import argparse
import os
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_part

ALTER = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "x"}
STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def length(q):
    return {Fraction(1, 4): "¼", Fraction(1, 2): "½", Fraction(3, 4): "¾"}.get(q) or (str(q.numerator) if q.denominator == 1 else "%.2f" % float(q))


def read_measure(m, div, staff):
    """Events of one staff in one measure: [(onset, [pitch names high to low] or None, length, voice, note)]."""
    t = last = Fraction(0)
    out = []
    for el in m:
        if el.tag == "note":
            if el.find("grace") is not None:
                continue
            d = Fraction(int(el.findtext("duration") or 0), div)
            chord = el.find("chord") is not None
            on = last if chord else t
            if not chord:
                last = t
                t += d
            if staff is not None and (el.findtext("staff") or "1") != str(staff):
                continue
            p = el.find("pitch")
            if p is None:
                if el.find("rest") is not None and el.find("cue") is None:
                    out.append([on, None, d, el.findtext("voice") or "1", el])
                continue
            midi = 12 * (int(p.findtext("octave")) + 1) + STEP[p.findtext("step")] + int(float(p.findtext("alter") or 0))
            name = p.findtext("step") + ALTER.get(int(float(p.findtext("alter") or 0)), "") + p.findtext("octave")
            if chord and out and out[-1][1] is not None and out[-1][0] == on:
                out[-1][1].append((midi, name))
            else:
                out.append([on, [(midi, name)], d, el.findtext("voice") or "1", el])
        elif el.tag == "backup":
            t -= Fraction(int(el.findtext("duration")), div)
        elif el.tag == "forward":
            t += Fraction(int(el.findtext("duration")), div)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--notes", type=int, default=16)
    a = ap.parse_args()
    root = make_part.read_score(a.score)
    names = {sp.get("id"): " ".join((sp.findtext("part-name") or sp.get("id")).split()) for sp in root.find("part-list").findall("score-part")}
    ev = make_part.structure_of(root)
    marks = []
    for m in range(a.first, a.last + 1):
        here = [("[%s]" % ev["rehearsal"][m]) if m in ev["rehearsal"] else None, ev["tempo"].get(m), ev["other"].get(m), "key change" if m in ev["key"] else None]
        if any(here):
            marks.append("m. %d: %s" % (m, ", ".join(" ".join(x.split()) for x in here if x)))
    print("mm. %d to %d%s" % (a.first, a.last, "   " + "; ".join(marks) if marks else ""))
    silent = []
    for part in root.findall("part"):
        name = names[part.get("id")]
        if a.only and name not in a.only:
            continue
        div = int(part.findtext("measure/attributes/divisions"))
        staves = int(part.findtext("measure/attributes/staves") or 1)
        rows = []
        for staff in (range(1, staves + 1) if staves > 1 else [None]):
            dyn = None
            for m in part.findall("measure"):
                num = int(m.get("number"))
                if num > a.last:
                    break
                for d in m.findall("direction"):
                    if staff is None or (d.findtext("staff") or "1") == str(staff):
                        for x in d.findall("direction-type/dynamics/*"):
                            dyn = x.tag if x.tag != "other-dynamics" else (x.text or "").strip()
                if num < a.first:
                    continue
                evs = read_measure(m, div, staff)
                pitched = [e for e in evs if e[1]]
                if not pitched:
                    continue
                every = [p for e in pitched for p in e[1]]
                flags = []
                if any(len(e[1]) > 1 for e in pitched):
                    flags.append("chords")
                if len({e[3] for e in pitched}) > 1:
                    flags.append("two voices")
                for tag, word in (("slur", "slur"), ("staccato", "staccato"), ("accent", "accent"), ("tremolo", "trem"), ("tied", "tie")):
                    if any(e[4].find(".//%s" % tag) is not None for e in pitched):
                        flags.append(word)
                if any(n.find("grace") is not None for n in m.findall("note")):
                    flags.append("grace")
                words = [make_part.words_text(d) for d in m.findall("direction")
                         if make_part.words_text(d) and not make_part.is_system_text(d) and (staff is None or (d.findtext("staff") or "1") == str(staff))]
                flags += ['"%s"' % w for w in words]
                line = []
                for on, pitches, d, voice, el in evs[:a.notes]:
                    if pitches is None:
                        line.append("r:%s" % length(d))
                    else:
                        top = max(pitches)
                        line.append("%s%s:%s" % (top[1], "+%d" % (len(pitches) - 1) if len(pitches) > 1 else "", length(d)))
                rows.append("%-22s m. %-3d %-3s | %d notes, %s to %s%s | %s%s" % (
                    name + (" (%d)" % staff if staff else ""), num, dyn or "", len(every), min(every)[1], max(every)[1],
                    " | " + ", ".join(flags) if flags else "", " ".join(line), " ..." if len(evs) > a.notes else ""))
        if rows:
            print("\n".join(rows))
        else:
            silent.append(name)
    if silent:
        print("resting throughout: " + ", ".join(silent))


if __name__ == "__main__":
    main()
