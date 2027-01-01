"""Draft the plan of one part from the score, the piece file and the rules of the house style.

The piece file (written by survey_score.py, completed with the composer's answers) says what the
part is called, which player of a shared staff it is for, which text the parts change, and which
instrument is cued where. This script adds what follows from rules:

    where the cues go      the piece file's "cues" for this part if given; else the cues the score
                           file itself holds for the part's staff, where the piece keeps them
                           ("source_cues": "keep"; survey_score.kept_cues); otherwise plan_rests.py:
                           a cue before every entrance after more than two measures of rest (and
                           before the first entrance of the piece after any rest), and landmark
                           cues from the piece file's "landmarks" where the part would otherwise
                           rest for ten measures or more without a cue, and one on the first
                           measures of the piece where its opening rest has such a landmark; where the music
                           is not played as written (repeats, endings, jumps) the cues follow the
                           performance
    from which line        the piece file's "cue_lines"; a kept cue of the file, the line it was
                           taken from; a measure these do not cover gets the survey's proposal and
                           is reported
    chords                 a cue is one line: of a chord the top note is kept (the bottom note for
                           the second player of a shared staff)
    octave                 the cue sits off the middle of the staff, so that with its turned
                           stems it is not taken for notes to play (octave_for)
    stems                  up when the cue sits in the upper half of the staff, down otherwise;
                           the bar rest goes on the other side
    label                  below the staff

The piece file's "adjust" then changes single cues (what the composer corrected on the page).

The octave rule and the label side are the composer's words: all notes of a cue
above the third staff line or all below it, better still above the fourth or below the second;
not an absolute rule, the compass sometimes decides; the label below the staff, unless the page
asks for something else. The Viola part, made last, has the octave of this rule in 12 of 12 cues;
over six hand-made parts it is 56 of 77, because the earlier parts often have a cue inside the
staff at its sounding octave (24 of 77 cross the middle line). The stems agree in 69 of 75 with
the hand-made octave. The label is below in 55 of 76; the three earliest parts put it above a
high cue. A draft is therefore reviewed on the rendered page, and what the composer wants
otherwise goes into the piece file's "adjust".

Usage:
    python3 draft_plan.py SCORE.musicxml PIECE.json "Part name" OUT_PLAN.json
    python3 draft_plan.py SCORE.musicxml PIECE.json --all OUT_DIR      (writes OUT_DIR/Part_name.plan.json)

The plan is checked by building the part once; anything that does not work is reported.
Then: render_part.py SCORE OUT_PLAN.json PART_DIR --style ... --mscore ...
make_parts.py does all of this for every part of the piece file in one go.
"""
import copy
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_piece
import make_part
import page_clefs
import plan_rests
import survey_score

LEFT_TO_AI = "left to the AI by the composer"   # the end of a remark on a decision he left to the AI ("delegated")
# remarks that say how a rule wrote something: to be looked at on the page, nothing to decide (make_parts.py)
BY_RULE = ("each instrument is named where the player goes over to it", "the cues are the file's own", "repeats and jumps: ",
           "written in one octave", "cue ends the gesture before", "spans more than the staff can hold", "crosses the middle line of the staff")


def measures_text(numbers):
    """"m. 9", "mm. 83-84", "mm. 9, 11-12": measure numbers as a remark names them."""
    runs = survey_score.ranges(set(numbers))
    words = ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in runs)
    return ("m. " if len(runs) == 1 and runs[0][0] == runs[0][1] else "mm. ") + words

# diatonic number (octave * 7 + step) of the bottom staff line, by clef sign and line
BOTTOM_LINE = {("G", "2"): 30, ("F", "4"): 18, ("C", "3"): 24, ("C", "4"): 22, ("G", "1"): 32, ("F", "3"): 20, ("C", "1"): 28}
# staff positions: 0 is the bottom line, 8 the top line, 4 the middle line
LOW = -5                    # a cue reaches down to two ledger lines below the staff
HIGH, HIGHEST = 14, 16      # up to three ledger lines above; four when nothing else keeps it off the middle line
MIDDLE = 4


def first_clef(part, staff=None):
    """The clef a staff of the part begins with (staff: its number in a part on several staves)."""
    clefs = part.findall("measure/attributes/clef")
    return next((c for c in clefs if staff is None or int(c.get("number") or 1) == staff), clefs[0] if clefs else None)


def clef_in_force(part, staff, measure):
    """The clef a staff reads at the start of a measure: the last clef change of that staff before
    it, or one at the very start of it (staff: its number in a part on several staves). A part
    keeps the clef changes of the score, and one inside a rest is printed at the entrance after
    it (make_part.move_clefs_to_entrance), so at the start of a cue the staff reads this clef."""
    found = None
    for m in part.findall("measure"):
        num = int(m.get("number"))
        if num > measure:
            break
        for a in m.findall("attributes"):
            if num == measure and make_part.onset_of(m, a):
                continue
            for c in a.findall("clef"):
                if staff is None or int(c.get("number") or 1) == staff:
                    found = c
    return found if found is not None else first_clef(part, staff)


def staff_positions(src, dest, cue, dest_staff=None, clef=None):
    """Staff positions of the cue notes as the part would read them, before any octave move.
    Also returns the measures in which the line has no notes, and whether it has chords.
    dest_staff: the staff of a part on two staves that the cue would be written on.
    clef: (sign, line) to read the cue in, when it is not the clef the staff reads at the start of
    the cue (a cue written with its pitches in a percussion part)."""
    sdia, _ = make_part.transposition(src)
    ddia, _ = make_part.transposition(dest)
    if clef:
        bottom = BOTTOM_LINE[clef]
    else:
        clef = clef_in_force(dest, dest_staff, cue["measures"][0])
        bottom = BOTTOM_LINE[(clef.findtext("sign"), clef.findtext("line") or "")] + 7 * int(clef.findtext("clef-octave-change") or 0)
    positions, empty, chords = [], [], False
    for m in cue["measures"]:
        got = False
        events = make_part.source_events(src.find("measure[@number='%d']" % m), cue.get("staff"), cue.get("voice"))
        for count, ev in enumerate(events, 1):
            pitches = [n.find("pitch") for n in ev if n.find("pitch") is not None]
            if not pitches or count in cue.get("leave_out", {}).get(str(m), []):
                continue
            got = True
            chords = chords or len(pitches) > 1
            ps = sorted((int(p.findtext("octave")) * 7 + make_part.STEP[p.findtext("step")] + sdia - ddia - bottom for p in pitches), reverse=True)
            positions += ps if cue.get("pick", "all") == "all" else [ps[0]] if cue["pick"] == "top" else [ps[-1]]
        if not got:
            empty.append(m)
    return positions, empty, chords


SEMITONE = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def tail_first(src, cue):
    """Does the cue begin with a note that only ends the gesture before (cue-decisions.md 2.8)? The line sounds up to the
    barline before the cue, and its next note stands more than an octave away, or an octave after a rest. At least three
    notes have to be left. Returns {measure: [1]} for "leave_out", or {}."""
    first = cue["measures"][0]
    line = lambda m: make_part.source_events(src.find("measure[@number='%d']" % m), cue.get("staff"), cue.get("voice"))
    top = lambda ev: max(int(n.findtext("pitch/octave")) * 12 + SEMITONE[n.findtext("pitch/step")] + int(float(n.findtext("pitch/alter") or 0))
                         for n in ev if n.find("pitch") is not None)
    sounds = lambda ev: any(n.find("pitch") is not None for n in ev)
    if src.find("measure[@number='%d']" % (first - 1)) is None:
        return {}
    try:
        before, here = line(first - 1), line(first)
        after = [ev for m in cue["measures"][1:] for ev in line(m)]
    except SystemExit:                                  # (voices that cannot be read as one line: in the measure before the cue that is no fault)
        return {}
    if not before or not here or not sounds(before[-1]) or not sounds(here[0]) or any(n.find("tie[@type='start']") is not None for n in here[0]):
        return {}
    after = here[1:] + after
    notes = [k for k, ev in enumerate(after) if sounds(ev)]
    if len(notes) < 3 or notes[0] >= len(here) - 1:
        return {}
    leap = abs(top(after[notes[0]]) - top(here[0]))
    return {str(first): [1]} if leap > 12 or (leap == 12 and notes[0] > 0) else {}


def fills(src, cue):
    """Does the line (staff and voice of the cue) fill each of the cue's measures?"""
    for m in cue["measures"]:
        measure = src.find("measure[@number='%d']" % m)
        got = sum(int(ev[0].findtext("duration") or 0) for ev in make_part.source_events(measure, cue.get("staff"), cue.get("voice")))
        if got != make_part.measure_length(measure):
            return False
    return True


def pedal_words(pedals):
    """[0, 1, 0, 0, 1, 1, 0] -> 'D C# B | E F# G# A'."""
    names = ["%s%s" % (step, {-1: "b", 0: "", 1: "#"}[a]) for step, a in zip(make_part.PEDALS, pedals)]
    return " ".join(names[:3]) + " | " + " ".join(names[3:])


def octave_for(positions):
    """The move by whole octaves that puts a cue where the house style wants it. In this order:
    1. within reach: between LOW and HIGHEST (if no octave is, the one that goes least beyond);
    2. on its own side: a line that sounds above the middle line is not written below it, and the
       other way round;
    3. not across the middle line: all notes above the third line or all below it;
    4. no more than three ledger lines above the staff;
    5. clear of the middle: all notes above the fourth line or below the second;
    6. nearest to the sounding octave."""
    high = sum(positions) / len(positions) >= MIDDLE

    def rank(k):
        moved = [p + 7 * k for p in positions]
        lo, hi = min(moved), max(moved)
        return (sum(max(0, p - HIGHEST) + max(0, LOW - p) for p in moved),
                (sum(moved) / len(moved) >= MIDDLE) != high,
                lo <= MIDDLE <= hi,
                hi > HIGH,
                not (lo > MIDDLE + 2 or hi < MIDDLE - 2),
                abs(k), -k)
    return min(range(-4, 5), key=rank)


def draft(root, piece, name):
    """(plan, remarks) for the part called name."""
    entry = next((p for p in piece["parts"] if p["name"] == name), None)
    if entry is None:
        raise SystemExit("no part called '%s' in the piece file; it has: %s" % (name, ", ".join(p["name"] for p in piece["parts"])))
    if "skip" in entry:
        raise SystemExit("%s cannot be made yet: %s" % (name, entry["skip"]))
    if entry.get("in"):
        raise SystemExit("%s is a staff of the part %s and is made with it" % (name, entry["in"]))
    # A section on several staves of the score: for this part they are the staves of one part
    # (make_part.join_section), in a copy of the score: the other parts read it as it is
    # and cue each of these staves under its own label.
    if entry.get("section") is not None or entry.get("same_player"):
        root = make_part.copy_score(root)
    page_clefs.add_to(root, page_clefs.of_piece(piece))     # clef changes the file has lost
    make_part.add_marks(root, piece)            # rehearsal letters and general pauses that the piece file adds
    section = make_part.own_section(root, entry)
    own_staff = next((s["staff"] for s in section or [] if s["main"]), None)
    infos = survey_score.part_infos(root)
    by_id = {i["id"]: i for i in infos}
    info = by_id[entry["part_id"]]
    dest = root.find("part[@id='%s']" % entry["part_id"])
    ev = make_part.structure_of(root)
    play, _ = survey_score.player_line(root, info, entry.get("player"))
    remarks = []
    two_staves = make_part.staff_count(dest) == 2 and not section

    plan = dict(part_id=entry["part_id"], name=name)
    if section:
        plan["section"] = list(entry["section"])
        # the name each staff carries at the start of a system that shows more than one of them:
        # the label its staff is cued under in the other parts, unless the piece file names the
        # staves of this part itself ("staff_labels", from the top staff down)
        by_part = {p.get("part_id"): p for p in piece.get("parts", [])}
        names = [(by_part.get(st["part_id"]) or {}).get("label") or (by_part.get(st["part_id"]) or {}).get("name") or "" for st in section]
        if entry.get("staff_labels") is not None:
            if len(entry["staff_labels"]) != len(section):
                raise SystemExit('"%s": "staff_labels" has %d names, the part has %d staves (%s)'
                                 % (name, len(entry["staff_labels"]), len(section), ", ".join(names)))
            names = list(entry["staff_labels"])
        plan["staff_labels"] = names
    if entry.get("player") is not None:
        plan["player"] = entry["player"]
        plan["players"] = info["players"]
    perc = make_part.is_percussion(dest)
    states = make_part.percussion_states(dest) if perc else None
    plan["shows_key"] = not (info["unpitched"] or perc) and entry.get("key_signature", True) is not False
    if entry.get("key_signature", True) is False:
        plan["key_signature"] = False           # a pitched part printed without key signatures
    if perc:
        # what the piece file says about this player's instruments: where each is named, where
        # its notes stand, and the list under the part name
        said = piece.get("percussion", {})
        mine = said.get(name, {})
        plan["percussion"] = dict(positions=mine.get("positions", {}), instruments=mine.get("instruments", []),
                                  drop_text=sorted({t for v in said.values() for _, t in v.get("instruments", [])} | set(mine.get("drop_text", []))),
                                  header=mine.get("header"))
        if entry.get("same_player"):
            # one player on several staves of the score: where each of its instruments stands
            # (from the entries of those staves), and its name where the player goes over to it
            # (the name of its staff in the score), unless the piece file names the instruments
            by_part = {p.get("part_id"): p for p in piece.get("parts", [])}
            staff_name = lambda pid: (root.findtext("part-list/score-part[@id='%s']/part-name" % pid) or pid).strip()
            for pid in entry["same_player"]:
                for k, v in said.get((by_part.get(pid) or {}).get("name"), {}).get("positions", {}).items():
                    plan["percussion"]["positions"].setdefault(k, v)
            runs = make_part.join_same_player(root, entry["part_id"], entry["same_player"])
            named = {int(m) for m, _ in plan["percussion"]["instruments"]}
            plan["percussion"]["instruments"] = sorted(plan["percussion"]["instruments"] + [[a, staff_name(pid)] for a, b, pid in runs if a not in named])
            if not plan["percussion"]["header"]:
                plan["percussion"]["header"] = ", ".join(dict.fromkeys(staff_name(pid) for a, b, pid in runs))
            plan["same_player"] = list(entry["same_player"])
            remarks.append("one player on %d staves of the score (%s): each instrument is named where the player goes over to it"
                           % (1 + len(entry["same_player"]), ", ".join(dict.fromkeys(staff_name(pid) for pid in [entry["part_id"]] + list(entry["same_player"])))))
        if mine.get("to"):
            plan["percussion"]["to"] = mine["to"]
        if mine.get("proposed"):
            remarks.append("instrument names, their places and the list under the part name are the scripts' proposal, not confirmed")
        if not plan["percussion"]["instruments"] and not plan["percussion"]["header"] and (
                survey_score.PLAYERS_STAFF.search(name) or not mine):
            remarks.append("the piece file names no instruments for this part (\"percussion\"); the staff shows none")
    if piece.get("title_block"):
        plan["title_block"] = piece["title_block"]
    if piece.get("tempo_marks"):
        plan["tempo_marks"] = piece["tempo_marks"]
    if piece.get("rehearsal_marks"):
        plan["rehearsal_marks"] = piece["rehearsal_marks"]
    if piece.get("metronome_in_brackets"):          # an editor's metronome marks: "keep" or "leave out"
        plan["metronome_in_brackets"] = piece["metronome_in_brackets"]
    if piece.get("general_pauses"):
        plan["general_pauses"] = [list(g["measures"] if isinstance(g, dict) else g) for g in piece["general_pauses"]]
        if any(isinstance(g, dict) and g.get("proposed") for g in piece["general_pauses"]):
            remarks.append("\"G.P.\" over the measures in which nobody plays (%s) is the scripts' proposal, not confirmed"
                           % ", ".join("m. %d" % a if a == b else "mm. %d-%d" % (a, b) for a, b in plan["general_pauses"]))
    if piece.get("text_for_all"):
        plan["text_for_all"] = [[t["measure"], t["text"]] for t in piece["text_for_all"]]
    # a harp begins with its pedal diagram: the piece file's, or every pedal where its string is first played
    if make_part.is_harp(root, entry["part_id"]) and ("harp_pedals" not in piece or name in piece["harp_pedals"]):
        said = piece.get("harp_pedals", {}).get(name)
        proposed = said is None or (isinstance(said, dict) and said.get("proposed"))
        plan["harp_pedals"] = (said["pedals"] if isinstance(said, dict) else said) or make_part.first_pedals(dest)
        if proposed:
            remarks.append("pedal diagram at the start: %s (each pedal where its string is first played), not confirmed"
                           % pedal_words(plan["harp_pedals"]))
    # a part that has finished long before the end
    tacet = next((t for t in piece.get("tacet", []) if t["part"] == name), None)
    if tacet:
        plan["tacet_from"] = tacet["measure"]
        if tacet.get("proposed"):
            remarks.append("m. %d: \"Tacet al fine\" is the scripts' proposal, not confirmed" % tacet["measure"])
    # {"old": "new"} for every part, or {"old": {"text": "new", "except": [part names]}}: text meant for the
    # rest of the orchestra ("Cadenza (Solo Pno.), ...") that the parts named under "except" print as the
    # score has it (the soloist's own part)
    plan["text_replace"] = {old: new if isinstance(new, str) else new["text"] for old, new in piece.get("text_replace", {}).items()
                            if isinstance(new, str) or name not in new.get("except", [])}
    if piece.get("text_remove", {}).get(name):
        plan["text_remove"] = piece["text_remove"][name]
    # marks the score PDF draws with another staff (text_move) or at another note (text_shift)
    # than the file attaches them to (score_marks.py)
    ids = {p["name"]: p["part_id"] for p in piece["parts"]}
    for mv in piece.get("text_move", []):
        if name in mv["from"]:
            plan.setdefault("text_remove", [])
            if [mv["measure"], mv["text"]] not in plan["text_remove"]:
                plan["text_remove"].append([mv["measure"], mv["text"]])
        if name in mv["to"] and mv["from"]:
            plan.setdefault("text_add", []).append([mv["measure"], mv["text"], ids[mv["from"][0]]])
    if piece.get("text_shift", {}).get(name):
        plan["text_shift"] = piece["text_shift"][name]
    if piece.get("dynamics_add", {}).get(name):
        plan["dynamics_add"] = piece["dynamics_add"][name]
    if piece.get("words_add", {}).get(name):
        plan["words_add"] = piece["words_add"][name]
    if piece.get("hairpin_shift", {}).get(name):
        plan["hairpin_shift"] = piece["hairpin_shift"][name]
    if piece.get("arpeggio_through", {}).get(name):
        plan["arpeggio_through"] = piece["arpeggio_through"][name]
    if piece.get("clef_time", {}).get(name):
        plan["clef_time"] = piece["clef_time"][name]
    if page_clefs.of_piece(piece, name):
        plan["clefs_add"] = page_clefs.of_piece(piece, name)
    if piece.get("grace_after_remove", {}).get(name):
        plan["grace_after_remove"] = piece["grace_after_remove"][name]
    if piece.get("rest_breaks", {}).get(name):
        plan["rest_breaks"] = piece["rest_breaks"][name]
    # the room between systems evened out by what is printed there (true for the piece, or a list of parts)
    if piece.get("balance") is True or name in (piece.get("balance") or []):
        plan["balance"] = True
    if piece.get("paper"):                              # another paper than the 10 x 13 in of the house style (paper.py)
        plan["paper"] = piece["paper"]
    if piece.get("page_turns") in ("odd-pages", "both-sides"):      # the turns come after pages 1, 3, 5 in every part ("both-sides": the name it had first)
        plan["page_turns"] = "odd-pages"
    if piece.get("cover_page") is False:                # no cover page for the parts that turn after their even pages
        plan["cover_page"] = False
    if name in piece.get("full_pages", []):             # every page but the last holds the full number of systems
        plan["full_pages"] = True
    notes = [[f["measure"], f["text"]] for f in piece.get("footnotes", []) if f.get("part") == name]
    if notes:                                           # text at the foot of the page that holds the measure
        plan["footnotes"] = notes
    for key in ("system_breaks", "page_breaks"):        # breaks the composer asked for; render_part.py adds its own
        if piece.get(key, {}).get(name):
            plan[key] = sorted(piece[key][name])

    # where the cues go
    roles = {}
    kept = None if name in piece.get("cues", {}) else survey_score.kept_cues(root, infos, piece, entry, play)
    if name in piece.get("cues", {}):
        passages = [(a, b) for a, b in piece["cues"][name]]
    elif kept:
        # the cues the file holds for this staff (an editor's): where they stand and from whom, drawn in the house style
        passages = [tuple(c["measures"]) for c in kept]
        remarks.append("the cues are the file's own (\"source_cues\": \"keep\"), mm. %s; the rules add none to them"
                       % ", ".join("%d-%d" % p if p[0] != p[1] else "%d" % p[0] for p in passages))
    else:
        pool = [tuple(l["measures"]) for l in piece["landmarks"]] if "landmarks" in piece else None
        rests = plan_rests.plan(play, ev["measures"], ev, plan["shows_key"], pool=pool, unit=int(piece.get("measures_counted_as_one", 1)))
        passages = [(first, first + length - 1) for first, length, _ in rests["cues"]]
        roles = {(first, first + length - 1): role for first, length, role in rests["cues"]}
        # where the music is not played as it is written (a repeat, an ending, a jump), the cues follow the performance
        remarks += ["repeats and jumps: " + note for note in rests.get("form", [])]
    for a, b in passages:
        clash = [m for m in range(a, b + 1) if m in play]
        if clash:
            raise SystemExit("%s: the cue at mm. %d to %d covers m. %s, where the part plays" % (name, a, b, clash))

    # from which line
    decided = {}
    for line in sorted(piece.get("cue_lines", []), key=lambda l: "parts" in l):     # a line for named parts wins
        if "parts" in line and name not in line["parts"]:
            continue
        for m in range(line["measures"][0], line["measures"][1] + 1):
            decided[m] = line
    for c in kept or []:                    # the line of a kept cue is the one it was taken from, unless the piece file names one for this part
        for a, b, line in c["lines"]:
            for m in range(a, b + 1):
                if line is None:
                    if m not in decided:
                        remarks.append("m. %d: the line of the file's cue could not be told; the scripts' proposal stands in" % m)
                elif not (m in decided and "parts" in decided[m]):
                    decided[m] = dict(line, measures=[a, b])
    # The cue on the first measures of the piece (plan_rests, rule 3a) stays with one instrument, as
    # the composer has it for every cue of two measures: the line the piece file has for m. 1 goes
    # on through the passage (the cue ends where that instrument stops). A line the piece file has
    # for a later measure alone was chosen for the entrance of another part; only one that names
    # this part is kept.
    for (a, b), role in roles.items():
        if role != "opening":
            continue
        for m in range(a + 1, b + 1):
            if m in decided and "parts" in decided[m]:
                continue
            if a not in decided:
                decided.pop(m, None)
            elif m not in decided or any(decided[m].get(k) != decided[a].get(k) for k in ("source", "staff", "voice", "player")):
                decided[m] = dict(decided[a], proposed=True)
    act = survey_score.activity(root)
    def prints_nothing(cue, m, first):
        src = root.find("part[@id='%s']" % cue["source"])
        left = piece.get("adjust", {}).get(name, {}).get(str(cue["measures"][0]), {}).get("leave_out", {}).get(str(m), [])
        events = make_part.source_events(src.find("measure[@number='%d']" % m), cue.get("staff"), cue.get("voice"))
        sounding = [ev for k, ev in enumerate(events, 1) if k not in left
                    and any(n.find("pitch") is not None or n.find("unpitched") is not None for n in ev)]
        held = lambda ev: all(any(t.get("type") == "stop" for t in n.findall("tie")) for n in ev
                              if n.find("pitch") is not None or n.find("unpitched") is not None)
        return not sounding or (first and all(held(ev) for ev in sounding))

    # A line that rests through the whole of this passage (it was chosen for a longer stretch, where it
    # plays) says nothing here: a label over a bare rest. The passage gets the line the scripts
    # find for it; one that names this part, or that the composer confirmed, is only told of.
    for a, b in passages:
        rest_through = [m for m in range(a, b + 1) if m in decided]
        if rest_through and all(prints_nothing(dict(decided[m], measures=[a]), m, True) for m in rest_through):
            named = any("parts" in decided[m] or not decided[m].get("proposed") for m in rest_through)
            by = survey_score.line_label(decided[rest_through[0]], piece["parts"], infos)
            where = "m. %d" % a if a == b else "mm. %d-%d" % (a, b)
            remarks.append("%s: %s, the line of the piece file, rests there%s" % (where, by, "" if named else "; the cue is from another line"))
            if not named:
                for m in rest_through:
                    del decided[m]
    need = [m for a, b in passages for m in range(a, b + 1)]
    guess = survey_score.choose_lines([m for m in need if m not in decided], infos, act)
    for a, b in passages:                   # a passage the piece file has no line for stays with one instrument
        if not any(m in decided for m in range(a, b + 1)):
            line = survey_score.passage_line(a, b, "entry" if b + 1 in play or roles.get((a, b)) == "entry" else "anchor", guess, act)
            guess.update({m: line for m in range(a, b + 1) if line})

    cues = []
    for a, b in passages:
        for m in range(a, b + 1):
            line = decided.get(m)
            if line is None:
                if m not in guess:
                    remarks.append("m. %d: no line to cue from; the measure is left as a rest" % m)
                    continue
                pid, staff = guess[m]
                line = dict(source=pid, staff=staff, proposed=True)
            label = survey_score.line_label(line, piece["parts"], infos)
            key = (line["source"], line.get("staff"), line.get("voice"), line.get("player"), label)
            if cues and cues[-1]["_key"] == key and cues[-1]["measures"][-1] == m - 1 and m != a:
                cues[-1]["measures"].append(m)
            else:
                cues.append(dict(measures=[m], label=label, source=line["source"], staff=line.get("staff"), voice=line.get("voice"),
                                 _key=key, _proposed=[], _player=line.get("player")))
            if line.get("proposed"):            # nobody has confirmed the line of this measure
                cues[-1]["_proposed"].append(m)
    # A cue does not begin or end with a measure in which its line has no notes (only rests): the
    # label would stand over a bare rest. Nor does it begin with a measure that only holds the end
    # of a note from before: the line begins where its notes begin. Such a measure is left as a
    # rest. Inside a cue a measure of rest stays: it is part of the figure (winds and strings
    # answering each other measure by measure).
    for cue in cues:
        cut = []
        while len(cue["measures"]) > 1 and prints_nothing(cue, cue["measures"][0], True):
            cut.append(cue["measures"].pop(0))
        while len(cue["measures"]) > 1 and prints_nothing(cue, cue["measures"][-1], False):
            cut.append(cue["measures"].pop())
        if cut:
            cue["_proposed"] = [m for m in cue["_proposed"] if m not in cut]
            a, b = cue["measures"][0], cue["measures"][-1]
            remarks.append("m. %s: %s has no notes of its own there; the cue is %s and that measure is a rest"
                           % (", ".join(map(str, sorted(cut))), cue["label"], "m. %d" % a if a == b else "mm. %d-%d" % (a, b)))
    def status(field):
        """What a decision of the AI on this field of the piece file is, as long as the composer has
        not confirmed it: left to the AI by the composer ("delegated"), or not confirmed."""
        return LEFT_TO_AI if check_piece.left_to_ai(piece, field) else "not confirmed"

    def line_remark(cue):
        """The remark on a cue line nobody has confirmed: chosen by the AI for every part (a record of
        `judged` without a part), or the scripts' proposal. A record of `judged` for this part that
        touches this cue and no other is the AI's decision on this cue; it gets its own remark below,
        with its reason, and the line is not called the scripts' proposal beside it (the record may
        be about the line or about something else of the cue). A record over many cues, such as a
        list of positions, says nothing of lines, and neither does the record of another line whose
        measures overlap with these (check_piece.reasons_for_line)."""
        open_measures = cue.pop("_proposed")
        if not open_measures:
            return
        a, b = open_measures[0], open_measures[-1]
        over = [j for j in piece.get("judged", []) if min(j["measures"]) <= b and a <= max(j["measures"])]
        touches = lambda j, c: min(j["measures"]) <= c["measures"][-1] and c["measures"][0] <= max(j["measures"])
        why = [j["reason"] for j in check_piece.reasons_for_line(piece, a, b, cue["source"], cue.get("staff"), [name], cue["label"])]
        own = [j for j in over if j.get("part") == name and [c for c in cues if touches(j, c)] == [cue]]
        where, state = measures_text(open_measures), status("cue_lines")
        if why:
            remarks.append("%s: cue line %s was chosen by the AI (%s), %s" % (where, cue["label"], "; ".join(why), state))
        elif own:
            if state != LEFT_TO_AI:             # (left to the AI, the decision below says it all)
                remarks.append("%s: cue line %s, %s; the AI's decision on this cue is below" % (where, cue["label"], state))
        elif state == LEFT_TO_AI:               # the AI went through the draft and left this line as it was
            remarks.append("%s: cue line %s is the scripts' proposal, kept by the AI, %s" % (where, cue["label"], state))
        else:
            remarks.append("%s: cue line %s is the scripts' proposal, %s" % (where, cue["label"], state))
    for cue in cues:
        src = root.find("part[@id='%s']" % cue["source"])
        players = by_id[cue["source"]].get("players")
        cue["pick"] = "all"
        before = len(remarks)
        if not fills(src, cue):
            # keyboard writing that moves between the staves, or a staff with two voices: follow one voice
            voices = {}
            for m in cue["measures"]:
                for n in src.find("measure[@number='%d']" % m).findall("note"):
                    if n.find("rest") is None and (cue["staff"] is None or n.findtext("staff") in (None, str(cue["staff"]))):
                        voices[n.findtext("voice") or "1"] = voices.get(n.findtext("voice") or "1", 0) + 1
            tries = [dict(cue, voice=v) for v in sorted(voices, key=lambda v: -voices[v])] + [dict(cue, staff=None, voice=v) for v in sorted(voices, key=lambda v: -voices[v])]
            good = next((t for t in tries if fills(src, t)), None)
            if good:
                cue.update(staff=good["staff"], voice=good["voice"])
                remarks.append("mm. %s: the %s line does not stay on one staff or in one voice; the cue follows voice %s%s"
                               % ("-".join(map(str, cue["measures"])), cue["label"], good["voice"], "" if good["staff"] else " across both staves"))
            else:
                remarks.append("mm. %s: no single line of %s fills the measure; choose another instrument" % ("-".join(map(str, cue["measures"])), cue["label"]))
        # A part on two staves: the cue goes on the staff that reads the clef of the cued line
        # (a bassoon on the lower staff of the harp, a violin on the upper one); where no staff
        # has that clef, on the staff where it needs the smaller move by octaves.
        changed = piece.get("adjust", {}).get(name, {}).get(str(cue["measures"][0]), {})
        # A percussion part: a cue is the rhythm of the line on the staff's one line, stems up,
        # its bar rest below. A cue that leads straight into an entrance on a pitched instrument
        # (or stands inside a pitched section) is written with its pitches on five lines and a
        # treble clef: a hand-made percussion part has it so in 3 of 4 places, and the composer wants it in all.
        line_cue = False
        if perc:
            # (decided for the whole passage: two cues that follow each other are written alike)
            a, b = next((a, b) for a, b in passages if a <= cue["measures"][0] <= b)
            pitched = all(states[m]["pitched"] for m in range(a, b + 1)) or (b + 1 in states and states[b + 1]["pitched"])
            pitched = piece.get("adjust", {}).get(name, {}).get(str(a), {}).get("pitched", pitched)
            pitched = changed.get("pitched", pitched)
            line_cue = not pitched
        if line_cue:
            sounding = lambda m: any(n.find("pitch") is not None or n.find("unpitched") is not None for ev_ in
                                     make_part.source_events(src.find("measure[@number='%d']" % m), cue.get("staff"), cue.get("voice")) for n in ev_)
            empty = [m for m in cue["measures"] if not sounding(m)]
            if empty:
                remarks.append("m. %s: %s has no notes there; the cue shows rests" % (", ".join(map(str, empty)), cue["label"]))
            cue.update(pick="top", octaves=0, stems="up", label_side="below")
            line_remark(cue)
            del cue["_key"], cue["_player"]
            cue.update({k: v for k, v in changed.items() if k != "pitched"})
            continue
        clef = ("G", "2") if perc else None
        if perc:
            cue["pitched"] = True
        on = None
        if two_staves:
            from_clef = first_clef(src, cue.get("staff"))
            same = [st for st in (1, 2) if from_clef is not None and first_clef(dest, st).findtext("sign") == from_clef.findtext("sign")]
            trial = {st: staff_positions(src, dest, dict(cue, pick="top"), st)[0] for st in (1, 2)}
            if len(same) == 1:
                on = same[0]
                # a cello that plays high up: two ledger lines or more over the lower staff, where the upper one needs none or one
                ledgers = {st: max([max(0, (p + 7 * octave_for(trial[st]) - 8) // 2, (-p - 7 * octave_for(trial[st])) // 2) for p in trial[st]] or [0]) for st in (1, 2)}
                if on == 2 and ledgers[2] >= 2 > ledgers[1] and abs(octave_for(trial[1])) <= 1:
                    on = 1
            else:
                on = min((1, 2), key=lambda st: (abs(octave_for(trial[st])) if trial[st] else 0, st))
            cue["dest_staff"] = on
        elif section:
            # On the section's own staff, which every system shows. But a cue that leads straight
            # into the entrance of another staff of the section, while the section's own staff
            # goes on resting, is written on the staff that enters: the composer's hand-made
            # part has the cue before the solo violin's entrance on the solo staff.
            after = dest.find("measure[@number='%d']" % (cue["measures"][-1] + 1))
            enters = sorted({int(n.findtext("staff") or 1) for n in after.findall("note") if n.find("rest") is None}) if after is not None else []
            on = cue["dest_staff"] = own_staff if not enters or own_staff in enters else enters[0]
        tail = {} if "leave_out" in changed else tail_first(src, cue)
        if tail:
            cue["leave_out"] = tail
            remarks.append("m. %d: the first note of the %s cue ends the gesture before (the line goes on more than an octave away): a rest stands for it (\"leave_out\": {} in `adjust` keeps the note)"
                           % (cue["measures"][0], cue["label"]))
        _, _, chords = staff_positions(src, dest, cue, on, clef)
        if players:                             # a shared staff: the line of one player
            cue["pick"] = "bottom" if cue["_player"] == players[1] else "top"
        elif chords:
            cue["pick"] = "top"
            remarks.append("mm. %s: the %s line has chords; the cue keeps the top notes" % ("-".join(map(str, cue["measures"][::max(1, len(cue["measures"]) - 1)])), cue["label"]))
        positions, empty, _ = staff_positions(src, dest, cue, on, clef)
        if empty:
            remarks.append("m. %s: %s has no notes there; the cue shows rests" % (", ".join(map(str, empty)), cue["label"]))
        # the label: below the staff; in a part on two staves between the staves, which is below
        # the upper staff and above the lower one
        side = "above" if two_staves and on == 2 else "below"
        if not positions:
            cue.update(octaves=0, stems="up", label_side=side)
        else:
            cue["octaves"] = octave_for(positions)
            cue["_positions"] = positions
            moved = [p + 7 * cue["octaves"] for p in positions]
            cue["stems"] = "up" if sum(moved) / len(moved) >= MIDDLE else "down"
            cue["label_side"] = side
            if min(moved) < LOW or max(moved) > HIGHEST:
                remarks.append("mm. %s: the %s cue spans more than the staff can hold in one octave (positions %d to %d)"
                               % ("-".join(map(str, cue["measures"])), cue["label"], min(moved), max(moved)))
            elif min(moved) <= MIDDLE <= max(moved):
                remarks.append("mm. %s: the %s cue crosses the middle line of the staff in every octave it can be written in"
                               % ("-".join(map(str, cue["measures"])), cue["label"]))
        line_remark(cue)
        del cue["_key"], cue["_player"]
        cue.update(changed)                     # what was changed for this cue after the rules
        if any(k in changed for k in ("pick", "octaves", "leave_out", "staff", "voice", "dest_staff")):
            remarks[before:] = [r for r in remarks[before:] if "keeps the top notes" not in r and "spans more than" not in r
                                and "crosses the middle line" not in r]
    # Two cue passages of one line that follow each other (split where a letter or tempo mark
    # starts a system) are one line to the player: they get one octave, that of the notes of both
    # together, unless the piece file sets the octave of either.
    runs = []
    for cue in cues:
        same = lambda c: all(c.get(k) == cue.get(k) for k in ("source", "staff", "voice", "label", "dest_staff"))
        if (runs and same(runs[-1][-1]) and runs[-1][-1]["measures"][-1] + 1 == cue["measures"][0]
                and "_positions" in cue and "_positions" in runs[-1][-1]):
            runs[-1].append(cue)
        else:
            runs.append([cue])
    for run in runs:
        changed = [piece.get("adjust", {}).get(name, {}).get(str(c["measures"][0]), {}) for c in run]
        if len(run) < 2 or any("octaves" in ch for ch in changed):
            continue
        k = octave_for([p for c in run for p in c["_positions"]])
        for c, ch in zip(run, changed):
            if c["octaves"] != k:
                c["octaves"] = k
                moved = [p + 7 * k for p in c["_positions"]]
                if "stems" not in ch:
                    c["stems"] = "up" if sum(moved) / len(moved) >= MIDDLE else "down"
        remarks.append("mm. %s: cue passages of one line that follow each other, written in one octave"
                       % ", ".join("-".join(map(str, c["measures"][::max(1, len(c["measures"]) - 1)])) for c in run))
    for cue in cues:
        cue.pop("_positions", None)
    # A landmark that stands on a rehearsal letter or where the count ran out was not chosen by ear
    # (plan_rests, rule 3): the review says so, until the passage is in the list of the piece or
    # the part has its own list of cues.
    for (a, b), role in sorted(roles.items()):
        if role == "anchor at a letter":
            remarks.append("mm. %d-%d: landmark cue on the first measures of letter %s, because the list of landmarks has nothing within "
                           "twelve measures there: look whether something a player would recognize begins there or a few measures on "
                           "(cue-decisions.md 1.2)" % (a, b, ev["rehearsal"].get(a, "")))
        elif role == "anchor by count":
            remarks.append("mm. %d-%d: landmark cue by count (no passage of the list and no rehearsal letter fits): move it to the "
                           "nearest thing a player would recognize (cue-decisions.md 1.2)" % (a, b))
    if not kept:
        cued = {m for a, b in passages for m in range(a, b + 1)}
        for a, b in plan_rests.too_long(play, cued, ev["measures"], ev, int(piece.get("measures_counted_as_one", 1))):
            if not check_piece.long_rest_settled(piece, name, a, b):
                remarks.append("mm. %d-%d: %d measures of rest without a cue (the composer has called 15 and 16 too many). Is there something in them a "
                               "player would recognize? (`landmarks`, or `cues` of this part; cue-decisions.md 1.2)" % (a, b, b - a + 1))
    # A cue that only holds a note, one new note in a measure or none: nothing to count by (cue-decisions.md
    # 2.9; survey_score.py lists the same ones). No question where somebody gave a reason for it.
    if not kept and int(piece.get("measures_counted_as_one") or 1) == 1:
        for a, b in passages:
            inside = [c for c in cues if a <= c["measures"][0] and c["measures"][-1] <= b]
            if not inside or any((act.get((c["source"], m)) or {"notes": 0})["notes"] > 1 for c in inside for m in c["measures"]):
                continue
            if not any((decided.get(m) or {"proposed": True}).get("proposed") for c in inside for m in c["measures"]):
                continue
            if any(j.get("part") == name and min(j["measures"]) <= b and a <= max(j["measures"]) for j in piece.get("judged", [])) or any(
                    check_piece.reasons_for_line(piece, c["measures"][0], c["measures"][-1], c["source"], c.get("staff"), [name], c["label"]) for c in inside):
                continue
            remarks.append("%s: the %s cue only holds a note, nothing to count by: look for a line with a rhythm in these measures (cue-decisions.md 2.9)"
                           % ("m. %d" % a if a == b else "mm. %d-%d" % (a, b), " and ".join(dict.fromkeys(c["label"] for c in inside))))
    # One cue passage with notes of more than one instrument. The composer: two instruments in one
    # cue are mostly not needed; every such cue is judged. It is not a question any more where it
    # was decided for this part: by lines the piece file gives this part by name, by a record of
    # `judged` for this part, or in the part's own list of cues with lines somebody confirmed.
    for a, b in passages:
        inside = [c for c in cues if a <= c["measures"][0] and c["measures"][-1] <= b]
        labels = list(dict.fromkeys(c["label"] for c in inside))
        if len(labels) < 2:
            continue
        lines = [decided.get(m) for c in inside for m in c["measures"]]
        for_this_part = all(l is not None and name in l.get("parts", ()) for l in lines)
        judged_here = any(j.get("part") == name and min(j["measures"]) <= b and a <= max(j["measures"]) for j in piece.get("judged", []))
        own_list = name in piece.get("cues", {}) and all(l is not None and not l.get("proposed") for l in lines)
        if for_this_part or judged_here or own_list:
            continue
        remarks.append("mm. %d-%d: one cue from %d instruments (%s): decide whether one of them carries the whole cue "
                       "(cue-decisions.md 2.6), not confirmed" % (a, b, len(labels), ", ".join(labels)))
    for j in piece.get("judged", []):
        if j.get("part") == name:
            # "confirmed": "date" in the record once the composer has seen the decision and agreed
            # "about" says which field of the piece file it changes; one the composer left to the AI
            # is his decision by proxy, not a question
            field = check_piece.about(j)
            remarks.append("%s: %s. Decided by the AI (%s), %s" % (measures_text(range(min(j["measures"]), max(j["measures"]) + 1)), j["decision"].rstrip(". "), j["reason"],
                                                                     "confirmed by the composer (%s)" % j["confirmed"] if j.get("confirmed")
                                                                     else status(field) if field else "not confirmed"))
    plan["cues"] = cues
    return plan, remarks


def file_name(name):
    """The folder and file name of a part: see make_part.file_name."""
    return make_part.file_name(name)


def write(score_path, root, piece, name, out_path):
    plan, remarks = draft(root, piece, name)
    try:                                        # build the part once: a plan that does not work is of no use
        _, report = make_part.make_part(score_path, copy.deepcopy(plan))
    except SystemExit as e:
        remarks.append("DOES NOT BUILD: %s" % e)
        report = None
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print("%s: %d cue passages, %d cue measures%s -> %s" % (name, len(plan["cues"]), sum(len(c["measures"]) for c in plan["cues"]),
          "" if report is None else ", %d multi-measure rests, %d bar rests" % (len(report["multirests"]), len(report["bar_rests"])), out_path))
    for r in remarks:
        print("   " + r)
    remarks = [re.sub(r"^mm\. (\d+):", r"m. \1:", r) for r in remarks]        # (one measure)
    return plan, remarks


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    score_path, piece_path, name, out = sys.argv[1:]
    root = make_part.read_score(score_path)
    piece = json.load(open(piece_path, encoding="utf-8"))
    found, lines = check_piece.report(piece, root)
    if lines:
        print("\n".join(lines))
    if found:
        sys.exit("stopped: correct the piece file first")
    if name == "--all":
        os.makedirs(out, exist_ok=True)
        for p in piece["parts"]:
            if "skip" not in p and not p.get("in"):
                write(score_path, root, piece, p["name"], os.path.join(out, file_name(p["name"]) + ".plan.json"))
    else:
        write(score_path, root, piece, name, out)
