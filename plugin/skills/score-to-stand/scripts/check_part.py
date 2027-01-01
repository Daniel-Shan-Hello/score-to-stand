"""Check a finished part against the score, note by note.

The part is built by make_part.py; this script reads the result with code of its own and compares:

  1. the notes the player plays: pitch, place in the measure and length of every note, counted
     note by note both ways (a note twice is two notes). In a part on two staves also: on the
     same staff of the two. A part with a staff of its own holds exactly the notes of that staff.
     A player of a shared staff holds exactly the notes the convention gives that player,
     worked out here on its own: "a2" both, "1." or "2." that player alone until the next mark,
     the upper or lower note of a chord, the first or last voice where the staff has two. The
     measures left to the other player are listed;
  2. the cue notes, both ways: every cue note must be a note the cued instrument plays at that
     moment, whole octaves away, and the same number of octaves through one cue; and every note
     of the cued line (its staff and voice, the top, bottom or all notes of a chord as the plan
     says, less what the plan leaves out) must be in the cue, at its moment and with its length,
     and under a beam where the score has it under one;
  3. the marks: dynamics, hairpins, articulations, slurs and ties, and the notes with a head of
     their own (x, diamond), counted in the score staff and in the part. A difference is
     explained where the plan or the score accounts for it (a mark the plan leaves out, a
     dynamic that stands twice on one note in the score); one that nothing explains is named;
  4. notes the player cannot play together: for a wind or brass instrument two notes at once,
     for a string instrument two notes on one string (no neighbouring strings hold them). Not
     counted as wrong: a question for the composer, as the score may have a mistake there, or
     mean two players (divisi);
  5. for a player of a shared staff, and for a part made of several staves of a section (staff
     by staff): where each dynamic and each end of a hairpin stands. One
     that stands at a moment where the score has none of its kind in that measure is named
     with both moments (beats are counted in quarter notes). Not counted as wrong: some rules
     move such a mark on purpose (a dynamic in the player's rest goes to his next note, a
     hairpin ends with his last note); every other one is a fault of the part.

Usage:
    python3 check_part.py SCORE.musicxml PLAN.json PART.musicxml

Prints a short report and ends with status 1 when a note is wrong. What it cannot see: the
page. Collisions, spacing and text are checked on the rendered PDF.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_part

STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
MARKS = ("staccato", "accent", "tenuto", "strong-accent", "staccatissimo", "fermata")


def chromatic(part):
    """Semitones from written to sounding pitch (first transposition of the part)."""
    t = part.find("measure/attributes/transpose")
    if t is None:
        return 0
    return int(float(t.findtext("chromatic") or 0)) + 12 * int(t.findtext("octave-change") or 0)


def notes_of(measure, div, unpitched=None):
    """[(onset, midi or None, length, cue?, element)] with times in quarter notes.
    unpitched: for a percussion staff, a function that gives an unpitched note the number of the
    place where the part writes it (make_part.py puts it on the line of the staff, or as many
    steps above it as the plan says for its instrument)."""
    t = last = Fraction(0)
    out = []
    for el in measure:
        if el.tag == "note" and el.find("grace") is None:
            d = Fraction(int(el.findtext("duration") or 0), div)
            if el.find("chord") is not None:
                on = last
            else:
                on = last = t
                t += d
            p = el.find("pitch")
            midi = None if p is None else 12 * (int(p.findtext("octave")) + 1) + STEP[p.findtext("step")] + int(float(p.findtext("alter") or 0))
            if p is None and unpitched and el.find("unpitched") is not None:
                midi = unpitched(el)
            out.append((on, midi, d, el.find("cue") is not None, el))
        elif el.tag == "backup":
            t -= Fraction(int(el.findtext("duration")), div)
        elif el.tag == "forward":
            t += Fraction(int(el.findtext("duration")), div)
    return out


def marks_of(measures, div_of, played_only):
    """Counts of the marks on the notes and of the dynamics and hairpins in the measures.
    Unpitched notes count like any others (the part writes them as notes on the staff, the
    score as unpitched: both are counted)."""
    c = Counter()
    for m in measures:
        for on, midi, d, cue, el in notes_of(m, div_of, lambda el: 0):
            if cue and played_only or midi is None:
                continue
            head = el.findtext("notehead")
            if head and head.strip() != "normal":
                c["head " + head.strip()] += 1
            for k in MARKS:
                c[k] += len(el.findall(".//%s" % k))
            c["slur"] += len([s for s in el.findall("notations/slur") if s.get("type") == "start"])
            c["tie"] += len([s for s in el.findall("tie") if s.get("type") == "start"])
        # (the grace notes have no place in time and are not in notes_of: they are counted)
        c["grace note"] += len([n for n in m.findall("note") if n.find("grace") is not None and n.find("chord") is None
                                and n.get("print-object") != "no" and not (played_only and n.find("cue") is not None)])
        for d in m.findall("direction"):
            c["dynamic"] += len(d.findall("direction-type/dynamics"))
            c["hairpin"] += len([w for w in d.findall("direction-type/wedge") if w.get("type") in ("crescendo", "diminuendo")])
    return c


def spans(numbers):
    out = []
    for n in sorted(numbers):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in out)


PLAYER_MARK = re.compile(r"^(?:a\s*2|(?:(?:Fl|Ob|Cl|Kl|Bsn|Bn|Fg|Fag|Hn|Hr|Cor|Tpt|Trp|Tr|Tbn|Trb|Pos)\.?\s*)?(\d+)\.)$", re.I)


def pitch_of(el):
    p = el.find("pitch")
    return None if p is None else 12 * (int(p.findtext("octave")) + 1) + STEP[p.findtext("step")] + int(float(p.findtext("alter") or 0))


def reach(measure, div):
    """How long a measure is as it is printed, in quarter notes: the longest of its voices, counted
    over the notes and rests that are shown. (A score pads a cadenza measure with hidden rests for
    the staves that wait; the part prints what is shown.) None for a measure that is one bar
    rest, whose length is the measure's whatever its number says."""
    sums, bar = defaultdict(Fraction), False
    for el in measure.findall("note"):
        if el.find("chord") is not None or el.find("grace") is not None or el.get("print-object") == "no":
            continue
        if el.find("rest") is not None and el.find("rest").get("measure") == "yes":
            bar = True
        sums[el.findtext("voice") or "1"] += Fraction(int(el.findtext("duration") or 0), div)     # (a voice may cross the staves)
    if bar and not any(el.find("rest") is None and el.get("print-object") != "no" for el in measure.findall("note")):
        return None
    return max(sums.values()) if sums else None


def player_notes(measures, div, upper, player, staff):
    """{measure: Counter of (onset, midi, length, staff)} that one player of a shared staff plays,
    by the convention of shared staves, worked out without make_part.py: a mark "a2" gives the
    line to both players and "1." or "2." to that player alone, until the next mark; of a chord
    the upper player takes the top note and the lower player the bottom one; where the staff has
    two voices in a measure, the upper player takes the first voice and the lower player the
    last, whatever the marks say; and a chord of the other voice, at a time when this player's
    voice shows neither a note nor a rest (the score hides the rest, or writes none), is both
    players on one stem, of which he has his note."""
    out, state = {}, "both"
    for m in measures:
        num, t, last, events, marks, seen = int(m.get("number")), Fraction(0), Fraction(0), [], [], defaultdict(list)
        for el in m:
            if el.tag == "direction":
                words = [(w.text or "").strip() for w in el.iter("words")]
                found = [PLAYER_MARK.match(w) for w in words]
                if words and all(found):
                    marks.append((t, len(events), int(found[0].group(1)) if found[0].group(1) else "both"))
            elif el.tag == "note" and el.find("grace") is None:
                d = Fraction(int(el.findtext("duration") or 0), div)
                if el.find("chord") is not None and events:
                    events[-1][3].append(el)
                    continue
                last = t
                t += d
                if el.find("rest") is None:
                    events.append((last, d, el.findtext("voice") or "1", [el]))
                if el.find("rest") is None or el.get("print-object") != "no":
                    seen[el.findtext("voice") or "1"].append((last, t))
            elif el.tag == "backup":
                t -= Fraction(int(el.findtext("duration")), div)
            elif el.tag == "forward":
                t += Fraction(int(el.findtext("duration")), div)
        voices = sorted({v for _, _, v, _ in events})
        shown = sorted({el.findtext("voice") or "1" for el in m.findall("note") if el.get("print-object") != "no"})
        if len(voices) == 1 and len(shown) > 1:
            voices = shown                              # a voice of rests the score shows: that player rests
        keep = (voices[0] if upper else voices[-1]) if len(voices) > 1 else None
        got = Counter()
        for i, (on, d, v, group) in enumerate(events):
            for _, at, new in [x for x in marks if x[1] <= i]:
                state = new
            marks = [x for x in marks if x[1] > i]
            if keep is not None and v != keep:
                if len(group) < 2 or any(a < on + d and on < b for a, b in seen[keep]):
                    continue
            if len(group) > 1:
                el = max(group, key=pitch_of) if upper else min(group, key=pitch_of)
            elif keep is None and state not in ("both", player):
                continue
            else:
                el = group[0]
            got[(on, pitch_of(el), d, staff(el))] += 1
        for _, _, new in marks:
            state = new
        out[num] = got
    return out


def line_notes(measure, div, cue):
    """(onset, midi or None, length, element, left out?) of every note and rest of the line a cue
    shows in one measure, from the cued staff and voice as the plan names them, without
    make_part.py: the voice of the first note that sounds when the plan names none, every voice
    of the staff for "all"; the events the plan leaves out (counted from 1 over the notes and
    rests of the line) are marked."""
    staff, voice = cue.get("staff"), cue.get("voice")
    notes = [n for n in measure.findall("note") if n.find("grace") is None and n.find("cue") is None
             and (staff is None or n.findtext("staff") in (None, str(staff)))]
    if voice is None:
        sounding = [n.findtext("voice") for n in notes if n.find("rest") is None]
        voice = sounding[0] if sounding else None
    left = set(cue.get("leave_out", {}).get(str(int(measure.get("number"))), []))
    count = 0
    for on, midi, d, _, el in notes_of(measure, div):
        if el not in notes or (voice != "all" and el.findtext("voice") != str(voice)):
            continue
        if el.find("chord") is None:
            count += 1
        yield on, midi, d, el, count in left and voice != "all"


def cue_line(measure, div, cue, chrom):
    """[(onset, length, [sounding midi, ...])] of what a cue shows in one measure (line_notes
    without the events left out); a chord gives its top, bottom or all notes (pick). The voices of
    a staff written as one line ("all", one hand of a piano): at every moment a note is struck, the
    highest one struck there, until the next is struck or it ends."""
    voice = cue.get("voice")
    if voice == "all":
        struck = defaultdict(list)
        for on, midi, d, el, _ in line_notes(measure, div, cue):
            if midi is not None and not any(t.get("type") == "stop" for t in el.findall("tie")):
                struck[on].append((midi + chrom, on + d))
        times = sorted(struck)
        return [(on, min([max(e for _, e in struck[on])] + times[i + 1:i + 2]) - on, [max(m for m, _ in struck[on])]) for i, on in enumerate(times)]
    events = defaultdict(lambda: [None, []])
    for on, midi, d, el, out in line_notes(measure, div, cue):
        if out:
            continue
        e = events[on]
        e[0] = d if e[0] is None else max(e[0], d)
        if midi is not None:
            e[1].append(midi + chrom)
    out = []
    for on in sorted(events):
        d, ps = events[on]
        if not ps:
            continue
        ps = sorted(ps)
        pick = cue.get("pick", "all")
        out.append((on, d, ps if pick == "all" else [ps[-1]] if pick == "top" else [ps[0]]))
    return out


def beat(t):
    """A moment in quarter notes from the barline, said as a beat counted in quarter notes: 1, 2.5, 3.33 (cut off after two places)."""
    b = Fraction(t) + 1
    return str(b.numerator) if b.denominator == 1 else ("%.2f" % (int(b * 100) / 100.0)).rstrip("0").rstrip(".")


def mark_moments(part, staff=None):
    """{measure number: [(kind, moment in quarter notes)]} of the dynamics and of the two ends of
    the hairpins of a part or staff. The moment is where the mark stands, its offset counted.
    staff: only the marks of that staff of a part on several staves (its number as text)."""
    out, div = {}, 1
    for m in part.findall("measure"):
        d = m.find("attributes/divisions")
        if d is not None and (d.text or "").strip().isdigit():
            div = int(d.text)
        t, here = 0, out.setdefault(m.get("number"), [])
        for e in m:
            if e.tag == "note":
                if e.find("grace") is None and e.find("chord") is None:
                    t += int(e.findtext("duration") or 0)
            elif e.tag == "backup":
                t -= int(e.findtext("duration") or 0)
            elif e.tag == "forward":
                t += int(e.findtext("duration") or 0)
            elif e.tag == "direction":
                if staff is not None and (e.findtext("staff") or "1") != staff:
                    continue
                at = Fraction(t + int(e.findtext("offset") or 0), div)
                for x in (x for dt in e.findall("direction-type") for x in dt):
                    if x.tag == "dynamics":
                        here.append(("".join(c.tag for c in x) or "dynamic", at))
                    elif x.tag == "wedge":
                        here.append(("the end of a hairpin" if x.get("type") == "stop" else x.get("type"), at))
    return out


def main():
    score_path, plan_path, part_path = sys.argv[1:4]
    score = make_part.read_score(score_path)
    plan = json.load(open(plan_path, encoding="utf-8"))
    made = ET.parse(part_path).getroot().find("part")
    div = lambda p: int(p.findtext("measure/attributes/divisions"))
    # A part made of several staves of a section: the score is read once more as it stands, and
    # every staff of the part is compared with the staff of the score it was made from (below);
    # for everything else the staves are joined as make_part.py joins them.
    apart = make_part.read_score(score_path) if plan.get("section") is not None or plan.get("same_player") else None
    section = make_part.own_section(score, plan)
    src = score.find("part[@id='%s']" % plan["part_id"])
    # a measure that repeats the one before is in the part a repeat sign over a bar rest (make_part.py):
    # it is compared as such, and the notes it stands for are those of the measure it repeats
    repeats = make_part.empty_repeat_measures(src)
    two_staves = any(int(a.findtext("staves") or 1) > 1 for a in src.iter("attributes"))
    wrong = 0
    # a percussion part: where make_part.py writes each unpitched note
    perc = make_part.is_percussion(src)
    states = make_part.percussion_states(src) if perc else {}
    for cue in plan.get("cues", []) if perc else []:
        if cue.get("pitched"):
            for num in cue["measures"]:
                states[num] = dict(states[num], lines=5, sign="G", pitched=True)
    positions = (plan.get("percussion") or {}).get("positions", {})

    def written(num):
        def f(el):
            st, inst, u = states[num], el.find("instrument"), el.find("unpitched")
            if st["lines"] == 1 or u.findtext("display-step") is None:
                step, alter, octave = make_part.line_pitch(st, positions.get(inst.get("id") if inst is not None else None, 0))
            else:
                step, alter, octave = u.findtext("display-step"), 0, int(u.findtext("display-octave"))
            return 12 * (octave + 1) + STEP[step] + alter
        return f if perc else None

    # 1. the notes the player plays
    cue_measures = {m for c in plan.get("cues", []) for m in c["measures"]}
    extra, missing, other_player, not_theirs, lengths = [], [], [], [], []
    staff = (lambda el: el.findtext("staff") or "1") if two_staves else (lambda el: None)
    shared = None
    if "player" in plan:
        numbers = plan.get("players") or make_part.staff_players(score.findtext("part-list/score-part[@id='%s']/part-name" % plan["part_id"]) or "")
        shared = player_notes(src.findall("measure"), div(src), numbers.index(plan["player"]) == 0 if plan["player"] in numbers else True,
                              plan["player"], staff)
    for sm in src.findall("measure"):
        num = int(sm.get("number"))
        mm = made.find("measure[@number='%d']" % num)
        staff_all = Counter((on, midi, d, staff(el)) for on, midi, d, cue, el in notes_of(sm, div(src), written(num)) if midi is not None and not cue)
        got = Counter((on, midi, d, staff(el)) for on, midi, d, cue, el in notes_of(mm, div(made)) if midi is not None and not cue)
        if got - staff_all:
            extra.append(num)
        if reach(sm, div(src)) is not None and reach(mm, div(made)) is not None and reach(mm, div(made)) != reach(sm, div(src)):
            lengths.append(num)                 # a rest too many or too few: the measure does not add up
        if shared is not None:
            want = shared.get(num, Counter())
            if staff_all and not got:
                other_player.append(num)
            if (got != want) and not (got - staff_all):
                not_theirs.append(num)          # notes of the staff, but not the ones this player has
            if want - got:
                missing.append(num)
        elif staff_all - got:
            missing.append(num)
    print("%s, %d measures" % (plan["name"], len(src.findall("measure"))))
    print("1. played notes: %s" % ("every note of the part is in the score staff" if not extra else
                                   "NOT IN THE SCORE STAFF in mm. " + spans(extra)))
    if repeats:
        print("   repeat signs (the measure before, again): mm. %s, as in the score" % spans(repeats))
    if shared is not None:
        print("   shared staff, player %s: rests while the staff has notes in mm. %s" % (plan["player"], spans(other_player) or "none"))
        print("   %s" % ("and the part has exactly the notes this player has by the marks, chords and voices of the staff" if not not_theirs and not missing
                         else "NOT THIS PLAYER'S NOTES in mm. " + spans(set(not_theirs) | set(missing))))
        wrong += len(set(not_theirs) | set(missing))
    else:
        print("   %s" % ("and every note of the staff is in the part" if not missing else "NOTES OF THE STAFF MISSING in mm. " + spans(missing)))
        wrong += len(missing)
    wrong += len(extra)
    if lengths:
        print("   MEASURES THAT ARE NOT AS LONG AS IN THE SCORE: mm. %s" % spans(lengths))
        wrong += len(lengths)
    if section:
        # each staff of the part against its own staff of the score, read apart: the notes with
        # their moments and lengths, measure by measure, both ways
        said = []
        for st in section:
            origin = apart.find("part[@id='%s']" % st["part_id"])
            many = make_part.staff_count(origin) > 1
            off = []
            for om in origin.findall("measure"):
                num = int(om.get("number"))
                mm = made.find("measure[@number='%d']" % num)
                want = Counter((on, midi, d) for on, midi, d, cue, el in notes_of(om, div(origin)) if midi is not None and not cue
                               and (not many or (el.findtext("staff") or "1") == str(st["source_staff"])))
                got = Counter((on, midi, d) for on, midi, d, cue, el in notes_of(mm, div(made)) if midi is not None and not cue
                              and (el.findtext("staff") or "1") == str(st["staff"]))
                if want != got:
                    off.append(num)
            name = (apart.findtext("part-list/score-part[@id='%s']/part-abbreviation" % st["part_id"])
                    or apart.findtext("part-list/score-part[@id='%s']/part-name" % st["part_id"]) or st["part_id"]).strip()
            said.append("staff %d %s (%s%s)%s" % (st["staff"], "is" if not off else "IS NOT", name,
                                                 ", its staff %d" % st["source_staff"] if many else "",
                                                 "" if not off else " in mm. " + spans(off)))
            wrong += len(off)
        print("   a section on %d staves of the score, each compared with its own: %s" % (len(section), "; ".join(said)))

    if plan.get("same_player"):
        # one player on several staves of the score: every measure of the part against the notes
        # of all those staves together, as the score has them when read without the join
        origins = [apart.find("part[@id='%s']" % pid) for pid in [plan["part_id"]] + list(plan["same_player"])]
        off, from_other = [], 0
        for mm in made.findall("measure"):
            num = mm.get("number")
            want = Counter()
            for k, origin in enumerate(origins):
                om = origin.find("measure[@number='%s']" % num)
                here = Counter((on, d) for on, midi, d, cue, el in notes_of(om, div(origin), lambda el: 0) if midi is not None and not cue) if om is not None else Counter()
                from_other += bool(k and here)
                want += here
            got = Counter((on, d) for on, midi, d, cue, el in notes_of(mm, div(made), lambda el: 0) if midi is not None and not cue)
            if want != got:
                off.append(int(num))
        print("   one player on %d staves of the score: %d measure(s) come from the other staves; every measure %s the notes of those staves together%s"
              % (len(origins), from_other, "has" if not off else "DOES NOT HAVE", "" if not off else " in mm. " + spans(off)))
        wrong += len(off)

    # 2. the cue notes
    cd = chromatic(src)
    bad, uneven, count = [], [], 0
    for cue in plan.get("cues", []):
        from_part = score.find("part[@id='%s']" % cue["source"])
        cs = chromatic(from_part)
        shifts = None
        for num in cue["measures"]:
            sounding = defaultdict(set)
            flat = perc and not states[num]["pitched"]         # a rhythm cue on the line: any note of the line at that moment
            for on, midi, d, _, _ in notes_of(from_part.find("measure[@number='%d']" % num), div(from_part), (lambda el: 0) if flat else None):
                if midi is not None:
                    sounding[on].add(midi + cs)
            for on, midi, d, is_cue, _ in notes_of(made.find("measure[@number='%d']" % num), div(made)):
                if not is_cue or midi is None:
                    continue
                count += 1
                if flat:
                    if on not in sounding:
                        bad.append(num)
                    continue
                fits = {(midi + cd - s) // 12 for s in sounding.get(on, ()) if (midi + cd - s) % 12 == 0}
                if not fits:
                    bad.append(num)
                else:
                    shifts = fits if shifts is None else (shifts & fits or shifts)
                    if not (shifts & fits):
                        uneven.append(num)
    # and the other way: every note of the cued line is in the cue, at its moment, with its length,
    # and under a beam where the score has it under one (a note that stood under a beam with a
    # note the plan leaves out can be alone: such a measure is not compared)
    lost, rhythm, unbeamed = [], [], []
    for cue in plan.get("cues", []):
        from_part = score.find("part[@id='%s']" % cue["source"])
        cs = chromatic(from_part)
        for num in cue["measures"]:
            flat = perc and not states[num]["pitched"]
            shown, beamed = defaultdict(list), defaultdict(bool)
            for on, midi, d, is_cue, el in notes_of(made.find("measure[@number='%d']" % num), div(made)):
                if is_cue and midi is not None:
                    shown[on].append((midi + cd, d))
                    beamed[on] = beamed[on] or el.find("beam") is not None
            of_line = list(line_notes(from_part.find("measure[@number='%d']" % num), div(from_part), cue))
            if not any(out and el.find("beam") is not None for _, _, _, el, out in of_line) \
                    and any(on in beamed and not beamed[on] for on, midi, _, el, out in of_line
                            if not out and midi is not None and el.find("beam") is not None):
                unbeamed.append(num)
            line = list(cue_line(from_part.find("measure[@number='%d']" % num), div(from_part), cue, cs))
            end = max((on for on, _, _ in line), default=None)
            for on, d, sounding in line:
                here = shown.get(on, [])
                if not here:
                    lost.append(num)
                elif not flat and not all(any((m - s) % 12 == 0 for m, _ in here) for s in sounding):
                    lost.append(num)
                elif all(x != d for _, x in here) and not (on == end and all(abs(x - d) <= Fraction(1, 16) for _, x in here)):
                    # (the last note of a measure whose tuplets the program rounded takes up the difference)
                    rhythm.append(num)
    print("2. cues: %d cue notes in %d measures; %s" % (count, len(cue_measures),
          "each one is a note of the cued instrument at that moment, whole octaves away" if not bad else
          "NOT A NOTE OF THE CUED INSTRUMENT in mm. " + spans(set(bad))))
    print("   %s" % ("and every note of the cued line is there, with its length and its beam" if not lost and not rhythm and not unbeamed else
          "; ".join(x for x in ["NOTES OF THE CUED LINE MISSING in mm. " + spans(set(lost)) if lost else "",
                                "A CUE NOTE OF ANOTHER LENGTH in mm. " + spans(set(rhythm)) if rhythm else "",
                                "CUE NOTES NOT UNDER THE BEAM THE SCORE HAS in mm. " + spans(set(unbeamed)) if unbeamed else ""] if x)))
    if uneven:
        print("   the octave changes inside a cue in mm. %s (look at these)" % spans(set(uneven)))
    wrong += len(bad) + len(set(lost) | set(rhythm))

    # 3. the marks
    in_score = marks_of(src.findall("measure"), div(src), False)
    in_part = marks_of([m for m in made.findall("measure")], div(made), True)
    rows = []
    for k in ("dynamic", "hairpin") + MARKS + ("slur", "tie", "grace note") + tuple(sorted(k for k in set(in_score) | set(in_part) if k.startswith("head "))):
        if in_score[k] or in_part[k]:
            rows.append("%s %d/%d" % (k, in_part[k], in_score[k]))
    print("3. marks, part/score staff: " + ", ".join(rows))
    if "player" in plan:
        print("   (a player of a shared staff has fewer where the other plays alone)")
    elif any(in_part[k] != in_score[k] for k in set(in_score) | set(in_part)):
        # what accounts for a difference: the marks the plan leaves out, and a dynamic that the
        # score has twice on one note (the part keeps one)
        known = Counter()
        why = defaultdict(list)
        for num, text in plan.get("text_remove", []):
            if re.fullmatch(r"(?:s?f+z?|f?p+|m[fp]|rf+z?|fp|sfp)", text):
                known["dynamic"] -= 1
                why["dynamic"].append('m. %d "%s" left out (the plan)' % (num, text))
        for num, _, text in plan.get("dynamics_add", []):
            known["dynamic"] += 1
            why["dynamic"].append('m. %d "%s" added, from the PDF of the score (the plan)' % (num, text))
        for num in plan.get("grace_after_remove", []):
            gone = make_part.after_graces(src.find("measure[@number='%d']" % num))
            if gone:
                known["grace note"] -= len([n for n in gone if n.find("chord") is None])
                known["slur"] -= len([q for n in gone for q in n.findall("notations/slur")])
                why["grace note"].append("after the last note of m. %d, left out (the plan)" % num)
                if any(n.findall("notations/slur") for n in gone):
                    why["slur"].append("on the grace note left out in m. %d" % num)
        twice = []
        for m in src.findall("measure"):
            last = None
            for x in m:
                dyn = x.find("direction-type/dynamics") if x.tag == "direction" else None
                key = None if dyn is None else (tuple(c.tag for c in dyn), x.get("placement"), x.findtext("staff"), x.findtext("offset"))
                if key is not None and key == last:
                    twice.append(int(m.get("number")))
                if x.tag == "direction":
                    last = key
                else:
                    last = None
        # hairpins the part does not print by rule: one that begins where the part has no notes in
        # the measure (house style 5), and one inside a longer one of its kind that ends with it
        begun = make_part.hairpins_of(src) or []
        silent = {int(m.get("number")) for m in src.findall("measure") if not any(n.find("rest") is None for n in m.findall("note"))}
        resting = [h["measure"] for h in begun if h["measure"] in silent]
        inside = [a["measure"] for i, a in enumerate(begun) if a["measure"] not in silent and any(
            b is not a and b["kind"] == a["kind"] and b["staff"] == a["staff"] and b["to"] == a["to"] and (b["from"], j) < (a["from"], i) for j, b in enumerate(begun))]
        for ms, said in ((resting, "in a measure of rest, not printed: %s"), (inside, "said twice by the score, printed once: %s")):
            if ms and in_part["hairpin"] < in_score["hairpin"]:
                known["hairpin"] -= len(ms)
                why["hairpin"].append(said % spans(ms))
        if plan.get("section") is None:         # a harp, a keyboard: the dynamic both hands have, printed once between the staves
            spell = lambda d: "".join((x.text or "") if x.tag == "other-dynamics" else x.tag for x in d.findall("direction-type/dynamics/*")).strip()
            hands = []
            for m in src.findall("measure"):
                upper = {(spell(d), make_part.time_of(m, d)) for d in m.findall("direction")
                         if spell(d) and (d.findtext("staff") or "1") == "1" and d.get("placement") != "above"}
                hands += [int(m.get("number")) for d in m.findall("direction")
                          if spell(d) and (d.findtext("staff") or "1") != "1" and (spell(d), make_part.time_of(m, d)) in upper]
            if hands:
                known["dynamic"] -= len(hands)
                why["dynamic"].append("the same for both hands, printed once between the staves: mm. %s" % spans(hands))
        if twice:
            known["dynamic"] -= len(twice)
            why["dynamic"].append("twice on one note in the score, kept once: mm. %s" % spans(twice))
        rows = []
        for k in sorted(set(in_score) | set(in_part)):
            diff = in_part[k] - in_score[k]
            if not diff:
                continue
            if diff == known[k]:
                rows.append("%s %+d (%s)" % (k, diff, "; ".join(why[k])))
            else:
                rows.append("%s %+d, NOT EXPLAINED%s (look at this)" % (k, diff, (": of it " + "; ".join(why[k])) if why[k] else ""))
        print("   differences: " + "; ".join(rows))

    # 4. notes the player cannot play together
    keep = make_part.unplayable_together(score, plan["part_id"])
    if keep is not None:
        divided = make_part.divided_measures(made.findall("measure"))      # where the part says "div.", two players are meant
        two = [(int(mm.get("number")), x) for mm in made.findall("measure") if int(mm.get("number")) not in divided
               for x in make_part.notes_at_once(mm, lambda n: n.find("cue") is None, keep)]
        what = "two notes on one string" if make_part.open_strings(score, plan["part_id"]) else "two notes at once"
        heard = list(dict.fromkeys(", ".join(x) for _, x in two))
        print("4. notes played together: %s" % (
            "none that one player cannot play" if not two else "%s in mm. %s (%s%s) (look at these: a mistake in the score, or meant for two "
            "players? A question for the composer)" % (what, spans({num for num, _ in two}), "; ".join(heard[:3]), " and others" if len(heard) > 3 else "")))
    # 5. A player of a shared staff: where his dynamics and hairpins stand. The measures of such a
    #    part are written anew, and a mark can come out at another moment than the score has it.
    if plan.get("player"):
        want, got, moved = mark_moments(src), mark_moments(made), []
        meant = {(str(x[3]), x[2], round(float(x[4]), 2)) for x in plan.get("hairpin_shift", [])}
        middle = {str(x[3]) for x in make_part.hairpins_from_the_middle(made) + make_part.hairpins_from_the_middle(src)}
        for num, marks in got.items():
            for kind, at in marks:
                there = [t for k, t in want.get(num, []) if k == kind]
                if num in middle and kind in ("crescendo", "diminuendo"):
                    continue                    # (drawn from the middle of its note, house style 5.1)
                if (num, "stop" if kind == "the end of a hairpin" else "start", round(float(at), 2)) in meant:
                    continue                    # (moved there by the piece file, as the PDF of the score has it)
                if at not in there:
                    moved.append("m. %s %s on beat %s (the score: %s)" % (num, kind, beat(at), ", ".join(beat(t) for t in there) or "none in this measure"))
        print("5. where the dynamics and hairpins stand: %s" % (
            "each at a moment where the score has one of its kind" if not moved else
            "%d at another moment than in the score: %s (look at these: a rule sets a dynamic that stands in the player's rest at his next note, "
            "and ends a hairpin with his last note or at the next dynamic; anything else is a fault)" % (len(moved), "; ".join(moved))))
    # 5. (the same for a part made of several staves of a section, staff by staff: the staves are
    #    put together anew, and the lines of each staff are tidied by themselves)
    if section and not plan.get("player"):
        moved = []
        meant = {(str(x[3]), "the end of a hairpin" if x[2] == "stop" else "start") for x in plan.get("hairpin_shift", [])}    # (moved by the piece file)
        meant |= {(str(x[3]), "start") for x in make_part.hairpins_from_the_middle(src)}                                       # (drawn from the middle of its note)
        for st in section:
            want, got = mark_moments(src, str(st["staff"])), mark_moments(made, str(st["staff"]))
            for num, marks in got.items():
                for kind, at in marks:
                    there = [t for k, t in want.get(num, []) if k == kind]
                    if (num, kind if kind == "the end of a hairpin" else "start") in meant:
                        continue
                    if at not in there:
                        moved.append("staff %d m. %s %s on beat %s (the score: %s)" % (st["staff"], num, kind, beat(at),
                                                                                       ", ".join(beat(t) for t in there) or "none in this measure"))
        print("5. where the dynamics and hairpins stand, staff by staff: %s" % (
            "each at a moment where the score has one of its kind on that staff" if not moved else
            "%d at another moment than in the score: %s (look at these: a rule sets a dynamic that stands in a rest at the next note, "
            "ends a hairpin with the last note or at the next dynamic, and prints a mark written a measure ahead of a staff's entrance "
            "at that entrance; anything else is a fault)" % (len(moved), "; ".join(moved))))
    faults = ["%d measure(s) with wrong notes" % wrong] if wrong else []
    if unbeamed:
        faults.append("%d cue measure(s) without the beam the score has" % len(set(unbeamed)))
    print("RESULT: %s" % ("; ".join(faults) or "notes agree with the score"))
    sys.exit(1 if faults else 0)


if __name__ == "__main__":
    main()
