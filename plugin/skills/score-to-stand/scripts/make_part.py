"""Build the MusicXML of one part from the full-score MusicXML and a part plan.

What it does, in order:
  1. Copies the part's own staff out of the score and drops everything that only made sense in
     the score: system and page breaks, measure widths, text positions and font sizes. When two
     players share the staff ("Horn 1 & 3 in F"), the line of the one player is taken out of it
     first (see take_player). A part on two staves (harp, piano) keeps both: a measure of
     rest becomes one bar rest on each staff, a chord that the score writes across both staves
     is divided between them (split_chords_across_staves), a vertical line in front of a chord
     becomes a bracket on it (lines_to_brackets), and dynamics and hairpins of the lower staff
     go between the staves. A string section that the score writes on several staves (a solo
     staff, staves for a divided passage) is one part with a staff for each of them, each as
     the score has it (join_section); render_part.py shows a staff where it has notes.
  2. Collects the system text of the score (tempo marks, rehearsal letters, "a tempo" and the
     like), which Finale attaches to a few staves only, and adds whatever this part is missing.
  3. Writes the cues listed in the plan: cue-size notes copied from the source line, moved by
     whole octaves and transposed for this part, stems forced one way, and a full-size bar rest
     in the other voice. Cues keep pitch, rhythm, ties and tuplets, nothing else. In a part on
     two staves the cue and its rest stand on one staff and the other staff has a bar rest.
  4. Marks the multi-measure rests worked out by plan_rests.py, so that the renderer breaks them
     where the house style says. Text that falls inside such a rest ("rit." in its last measure)
     is moved to the first measure of the rest, because text in a later measure would break the
     rest in MuseScore; the report lists it so that the renderer can set it over the right spot.
  5. Adds the title block: title, subtitle, composer and the part name.

Also added where the plan says so: "Tacet al fine" for a part that has finished, and the pedal
diagram a harp part begins with.

Everything that is read out of the score (steps 1 and 3) is in part_from_score.py.

Usage:
    python3 make_part.py SCORE.musicxml PLAN.json OUT.musicxml

The plan (JSON):
    part_id        id of the part in the score, e.g. "P1"
    name           name printed on the part, e.g. "Flute 1"
    player         for a staff that two players share: the number of the player this part is
                   for, e.g. 1 on the staff "Horn 1 & 3 in F"
    players        the two numbers of that staff, upper player first, when they cannot be read
                   from its name, e.g. [1, 3]
    section        for the part of a string section that the score writes on several staves:
                   the ids of the other staves of the score that belong to it, e.g. ["P28",
                   "P30"] (the solo staff, the staff of a divided passage); [] for a section the
                   score writes on a pair of staves of its own. The part gets a staff for each,
                   in the order of the score
    top_staff      {measure: staff}: for a part of a section, the top staff the system of that
                   measure shows, where it is not the section's own (written by
                   render_part.py once the systems are known): words of the tempo that are no
                   tempo marks ("rit.", "a tempo") stand over that staff
    staff_labels   the names of the staves of such a part, from the top staff down, printed at
                   the start of a system that shows more than one (render_part.py)
    same_player    for one player whose instruments each have a staff of the score: the ids of
                   the other staves; a measure is taken from the staff that has notes in it
    metronome_in_brackets  "leave out": the metronome marks that stand in square brackets alone
                   (an editor's) are not printed (add_marks)
    shows_key      false for a part without key signatures (default true)
    key_signature  false for a pitched part printed without them: every key is C and the
                   accidentals are written where the notes need them (from the piece file)
    text_replace   {"old text": "new text"} applied to system text (draft_plan.py leaves out what the
                   piece file says this part keeps as the score has it)
    text_remove    [[measure, "text"], ...]: text this part does not print (a second tempo
                   change that finds no room on the line); a dynamic by its name ("f")
    text_add       [[measure, "text", score part id], ...]: a mark of another staff that the
                   score PDF draws with this part's staff (from text_move in the piece file)
    text_shift     [[measure, "text", to measure, to beat], ...]: a mark the score PDF draws at
                   another note (beat counted from 0)
    dynamics_add   [[measure, beat, "mp"], ...]: a dynamic that stands in the score's PDF and not in its
                   file (dynamics_add in the piece file)
    words_add      [[measure, beat, "text"], ...]: a playing instruction the score does not print,
                   above the staff at that beat (beat counted from 0 in quarter notes): "div."
                   where the score writes notes for two players without saying so (from
                   words_add in the piece file)
    hairpin_shift  [[measure, beat, "start" or "stop", to measure, to beat], ...]: a hairpin the
                   score PDF draws over other notes: its start or stop goes there (beats counted
                   from 0 in quarter notes; to beat = the length of the measure: at its end)
    grace_after_remove  [measure, ...]: the grace notes written after the last note of their
                   voice in that measure (the end of a trill) are not printed: a program can
                   hold such a note for playback and hide it on the page, and the file does not
                   say that it is hidden (from grace_after_remove in the piece file)
    clefs_add      [[part id, measure, staff, beat, clef], ...]: clef changes that the score PDF shows
                   and the file has lost (page_clefs.py)
    clef_time      [[measure, staff, beat, to beat], ...]: a clef change inside a measure that
                   the score PDF draws before the notes at another beat: it goes there (beats
                   from 0 in quarter notes)
    arpeggio_through  [[measure, beat], ...]: a part on two staves whose score PDF draws one
                   arpeggio through both staves there: the notes of both get one (beat from 0)
    rest_breaks    measures at which a multi-measure rest ends although no rule ends it there;
                   also keeps a key change inside a cadenza where the score has it
    system_breaks  measures that must start a new system (written by render_part.py)
    page_breaks    measures that must start a new page
    cues           list of
        measures     [first, ..., last] consecutive measure numbers
        label        text printed at the first cue note, e.g. "Vln. I"
        label_side   "below" (default) or "above"
        source       id of the score part the cue is copied from
        staff        source staff number, or null for all staves
        voice        source voice, or null for the first voice that has notes; "all" writes the
                     voices of the staff as one line, the way one hand of a keyboard is cued:
                     every note where it is struck, the upper one where two are struck together
        pick         "all" (default), "top" or "bottom": which notes of a chord to keep
        octaves      whole octaves to move the cue (after transposition), default 0
        leave_out    {"83": [1]}: in measure 83 the first note or chord of the source line is
                     replaced by a rest (a piano cue reduced to its line)
        stems        "up" or "down"; the bar rest goes on the other side
    title_block    {"title", "subtitle", "movement", "composer"}: what the first page prints, where
                   it should differ from what title_block() reads in the score
    tacet_from     105: the part has finished; "Tacet al fine" is printed over the rest that
                   starts in that measure ("tacet_text" for other words)
    harp_pedals    [0, 1, 0, 0, 1, 1, 0]: the pedal diagram printed at the start of a harp part:
                   the pedals D C B E F G A, -1 for flat, 0 for natural, 1 for sharp
    A cue of a part on two staves also has "dest_staff": 1 or 2, the staff it is written on;
    in the part of a section on several staves it is the section's own staff.
    text_for_all   [[measure, "text"], ...]: words that stand on one staff of the score and are
                   meant for everyone (a style indication: "eroico"). Every part prints them: at
                   that measure if it plays there, otherwise where it next enters, and not at all
                   if it does not enter before the next tempo mark
"""
import copy
import itertools
import json
import math
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_rests
import page_clefs
import score_shape
from part_from_score import *      # noqa: F401,F403  (the other scripts reach what is in there as make_part.read_score and so on)
from part_from_score import _FILLERS, _PLAYBACK      # noqa: F401


# ---- percussion ----
# A percussion part is written out as plain notes that MuseScore draws where they stand: on a
# staff of one line the line itself is the top line of a treble clef (which is how a percussion
# clef is read), so a note on the line is F5. Nothing of the score's percussion map is used:
# which instrument a note belongs to is said by the names printed over the staff.


def is_percussion(part):
    """A part with a percussion clef or with unpitched notes (not timpani, which are plain notes)."""
    return any(c.findtext("sign") == "percussion" for c in part.iter("clef")) or next(part.iter("unpitched"), None) is not None


def percussion_states(part):
    """{measure: dict(lines, sign, line, fifths, pitched)}: how the staff of a percussion part is
    drawn in each measure, read from its own clef, staff-lines and key changes. pitched: a clef
    other than the percussion clef (a vibraphone inside a percussion part). A change written
    after the notes of a measure counts from the next measure."""
    state, late, out = dict(lines=5, sign="percussion", line=None, fifths=0), {}, {}
    for m in part.findall("measure"):
        state = dict(state, **late)
        late, seen = {}, False
        for el in m:
            if el.tag == "note":
                seen = True
            elif el.tag == "attributes":
                change = {}
                c = el.find("clef")
                if c is not None:
                    change.update(sign=c.findtext("sign"), line=c.findtext("line"))
                if el.findtext("staff-details/staff-lines"):
                    change["lines"] = int(el.findtext("staff-details/staff-lines"))
                if el.findtext("key/fifths") is not None:
                    change["fifths"] = int(el.findtext("key/fifths"))
                if seen:
                    late.update(change)
                else:
                    state = dict(state, **change)
        out[int(m.get("number"))] = dict(state, pitched=state["sign"] != "percussion")
    return out


def line_pitch(state, steps=0):
    """(step, alter, octave) of a note written `steps` above the line of a one-line staff; on a
    percussion staff of five lines, above its middle line."""
    at = (5 * 7 + STEP["F"] if state["lines"] == 1 else 4 * 7 + STEP["B"]) + steps
    return STEP_NAME[at % 7], 0, at // 7


def opening_attributes(m):
    """The attributes element that opens a measure (made if the measure has none)."""
    if len(m) and m[0].tag == "attributes":
        return m[0]
    a = ET.Element("attributes")
    m.insert(0, a)
    return a


def put_attribute(a, el):
    a.append(el)
    a[:] = sorted(a, key=lambda x: ATTR_ORDER.index(x.tag) if x.tag in ATTR_ORDER else len(ATTR_ORDER))


def move_clefs_to_entrance(part, sounding):
    """A clef change inside a rest (in a measure where the part has nothing to play, no note and no
    cue, after another such measure) is printed where the part plays again, at the start of that
    measure: until then it means nothing, and inside a multi-measure rest MuseScore would break the
    rest at it. A clef change in the first measure of a rest stays there, before the rest. Of
    several changes of one staff on the way the last counts; a clef the entrance measure itself
    opens with counts over them; one after which the part never plays again is dropped. Not in a
    percussion part, whose clefs go with its changes between one line and five. Returns
    [[measure, to measure]] (to measure None: dropped)."""
    if is_percussion(part):
        return []
    measures = part.findall("measure")
    moved = {}                                      # (id of the entrance measure, staff) -> the moved clef
    out = []
    for i, m in enumerate(measures):
        num = int(m.get("number"))
        if i == 0 or num in sounding or int(measures[i - 1].get("number")) in sounding:
            continue
        for a in m.findall("attributes"):
            clefs = a.findall("clef")
            for c in clefs:
                st = c.get("number", "1")
                a.remove(c)
                dest = next((m2 for m2 in measures[i + 1:] if int(m2.get("number")) in sounding), None)
                if dest is None:
                    out.append([num, None])
                    continue
                oa = opening_attributes(dest)
                there = [c2 for c2 in oa.findall("clef") if c2.get("number", "1") == st]
                if there and there[0] is not moved.get((id(dest), st)):
                    out.append([num, None])             # the entrance has a clef of its own
                    continue
                for c2 in there:
                    oa.remove(c2)
                put_attribute(oa, c)
                moved[(id(dest), st)] = c
                out.append([num, int(dest.get("number"))])
            if clefs and not len(a):
                m.remove(a)
    return out


def apply_percussion(part, states, positions):
    """Rewrite a percussion part for the renderer. Returns the sections of the staff,
    [dict(measure, lines, pitched)]: where it begins and where it changes between one line and
    five (render_part.py tells MuseScore; a MusicXML import keeps the first staff throughout).

    Unpitched notes become plain notes on the line, or as many steps above it as `positions`
    says for their instrument ({instrument id of the score: steps}); on a percussion staff of
    five lines they stand where the score displays them. No key signature outside the pitched
    sections; a pitched section begins with the key in force."""
    sections, prev = [], None
    for m in part.findall("measure"):
        num = int(m.get("number"))
        st = states[num]
        for a in list(m.findall("attributes")):
            for tag in ("clef", "key", "staff-details", "instruments"):
                for el in a.findall(tag):
                    a.remove(el)
            if len(a) == 0:
                m.remove(a)
        look, key = (st["lines"], st["sign"], st["line"]), (st["fifths"] if st["pitched"] else 0)
        if prev is None or (look, key) != prev:
            a = opening_attributes(m)
            k = ET.Element("key")
            sub(k, "fifths", str(key))
            put_attribute(a, k)
            if prev is None or look != prev[0]:
                c = ET.Element("clef")
                sub(c, "sign", st["sign"])
                if st["line"]:
                    sub(c, "line", st["line"])
                put_attribute(a, c)
                if prev is None:
                    sd = ET.Element("staff-details")
                    sub(sd, "staff-lines", str(st["lines"]))
                    put_attribute(a, sd)
                sections.append(dict(measure=num, lines=st["lines"], pitched=st["pitched"]))
        prev = (look, key)
        # two voices on one line (a snare drum's two hands): a rest of the second voice that
        # only repeats a rest of the first is not printed
        t, rests, first_voice = 0, {}, None
        for el in m:
            if el.tag == "note" and el.find("grace") is None and el.find("chord") is None:
                d = int(el.findtext("duration") or 0)
                v = el.findtext("voice") or "1"
                first_voice = first_voice or v
                if el.find("rest") is not None:
                    if v == first_voice:
                        rests[(t, d)] = el
                    elif (t, d) in rests:
                        el.set("print-object", "no")
                t += d
            elif el.tag == "backup":
                t -= int(el.findtext("duration"))
            elif el.tag == "forward":
                t += int(el.findtext("duration"))
        for n in m.findall("note"):
            inst = n.find("instrument")
            u = n.find("unpitched")
            if u is not None:
                if st["lines"] == 1 or u.findtext("display-step") is None:
                    step, _, octave = line_pitch(st, positions.get(inst.get("id") if inst is not None else None, 0))
                else:
                    step, octave = u.findtext("display-step"), int(u.findtext("display-octave"))
                p = ET.Element("pitch")
                sub(p, "step", step)
                sub(p, "octave", str(octave))
                n.insert(list(n).index(u), p)
                n.remove(u)
            if inst is not None:
                n.remove(inst)
    return sections


def name_direction(text):
    """An instrument name over the staff of a percussion part, in the look of a cue label."""
    d = ET.Element("direction", placement="above")
    sub(sub(d, "direction-type"), "words", text, **{"font-size": CUE_LABEL_SIZE, "font-family": "Times New Roman"})
    return d


def change_name(text, short=None):
    """'Snare Drum with Sticks' -> 'Snare Drum (Sticks)': how an instrument is named in "to ...".
    short: {name: text} from the piece file, for names that want something else."""
    plain = text.lstrip("* ").strip()
    if short and plain in short:
        return short[plain]
    m = re.match(r"^(.*\S)\s+with\s+(\S.*)$", plain)
    return "%s (%s)" % (m.group(1), m.group(2)[:1].upper() + m.group(2)[1:]) if m else plain


# widths of the letters of a Times-like font, in thousandths of its size
TIMES = dict(zip("abcdefghijklmnopqrstuvwxyz", (444, 500, 444, 500, 444, 333, 500, 500, 278, 278, 500, 278, 778, 500, 500, 500, 500, 333, 389, 278, 500, 500, 722, 500, 500, 444)))
TIMES.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (722, 667, 667, 722, 611, 556, 722, 722, 333, 389, 722, 611, 889, 722, 722, 556, 722, 667, 556, 611, 722, 722, 944, 722, 722, 611)))
TIMES.update({" ": 250, ",": 250, ".": 250, "(": 333, ")": 333, "'": 333, "\u2019": 333, "-": 333, ":": 278, "/": 278})


def text_width(text, size):
    """About how wide a line of text is in a Times-like font of this size, in points."""
    return sum(TIMES.get(c, 500) for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)) * size / 1000


def title_lines(text, size):
    """A title too long for the width between the margins, in lines of about one length (MuseScore sets it in one
    line, which runs over both edges of the paper). A line the score has broken itself stays as it is."""
    room = (PAGE_W - 2 * MARGIN_LR) / TENTHS_PER_INCH * 72
    out = []
    for line in (text or "").split("\n"):
        words, best = line.split(), None
        for n in range(1, len(words) + 1):
            if text_width(line, size) <= room:
                best = [line]
                break
            cuts = ([" ".join(words[a:b]) for a, b in zip((0,) + at, at + (len(words),))] for at in itertools.combinations(range(1, len(words)), n - 1))
            best = min(cuts, key=lambda rows: max(text_width(r, size) for r in rows))
            if max(text_width(r, size) for r in best) <= room or n == 4:
                break
        out += best or [line]
    return "\n".join(out)


def wrap_names(text, title="", width=26, size=14):
    """The list of a player's instruments under the part name, in lines of about `width`
    characters, broken after a comma, so that it stays clear of the title: of the title as it is,
    since a long one begins far to the left. An entry too wide by itself goes on in the next line."""
    _, _, x_title, _, title_size = next(t for t in TITLE_BLOCK if t[0] == "title")
    left = next(t for t in TITLE_BLOCK if t[0] == "part name")[2]
    room = max(72.0, (x_title - left) * 72 - max([text_width(t, title_size) for t in (title or "").split("\n")]) / 2 - 10) if title else 1e9
    fits = lambda t: len(t) <= width and text_width(t, size) <= room
    lines = [""]
    for piece in [x.strip() for x in text.split(",") if x.strip()]:
        trial = (lines[-1] + ", " + piece) if lines[-1] else piece
        if fits(trial):
            lines[-1] = trial
            continue
        if lines[-1]:
            lines[-1] += ","
            lines.append("")
        for word in piece.split():
            trial = (lines[-1] + " " + word).strip()
            if lines[-1] and text_width(trial, size) > room:
                lines.append(word)
            else:
                lines[-1] = trial
    return lines


LINE_TAGS = ("dashes", "wedge", "bracket")
# the dynamics MusicXML has a name for; any other is written as text ("fpp"), see render_part.py
DYNAMICS = {"p", "pp", "ppp", "pppp", "ppppp", "pppppp", "f", "ff", "fff", "ffff", "fffff", "ffffff", "mp", "mf", "sf", "sfp", "sfpp", "fp", "rf", "rfz",
            "sfz", "sffz", "fz", "n", "pf", "sfzp"}
LEVELS = {"pppp", "ppp", "pp", "p", "mp", "mf", "f", "ff", "fff", "ffff"}   # dynamics that set a level (not an accent like sf)


def tidy_lines(part, playing, staff=None, own=None):
    """Pair the lines of a part (the dashes after "cresc." and "dim.", hairpins, brackets) as
    MusicXML pairs them, by kind and number in order of time, and repair what is left unpaired.
    A score made by hand can leave a stop with no start before it, or a start whose line never
    stops; MuseScore pairs those its own way and can draw a line over fifty measures. A line that
    is paired is left as it is, unless a dynamic that sets a level (p, f, ...; not an accent like
    sf) stands between its start and its stop: then it ends before that dynamic (a "cresc." that
    a stop a hundred measures later happens to pair with). A stop with no line open is taken out.
    A line with no stop of its own ends at the first of: the next dynamic of the part, the next
    line of the same kind and number, the end of the playing that it starts in (`playing`: the
    measures in which the part has notes of its own). Returns (stops taken out, lines ended), as
    measure numbers.

    staff: in a part made of several staves of a section, the staff whose lines and dynamics are
    looked at (its number as text), `playing` then being the measures in which that staff has
    notes: each staff is a line of its own, and a hairpin of one staff is not said twice by the
    hairpin of another, nor ended by another staff's dynamic. A stop that is written anew
    names the staff. own: the staff that marks without a staff belong to (the section's own).

    A line that begins with text for everyone ("rit." and its dashes) is not ended at a
    dynamic: it is a line of the tempo, and its end came with it from the score."""
    measures = part.findall("measure")
    num = lambda m: int(m.get("number"))
    events = []                                 # (measure index, time, order, kind, element, measure, direction)
    k = 0
    for mi, m in enumerate(measures):
        pos = 0
        for el in list(m):
            if el.tag == "direction":
                if staff is not None and (el.findtext("staff") or own or "1") != staff:
                    continue
                at = pos + int(el.findtext("offset") or 0)
                for dt in el.findall("direction-type"):
                    for c in dt:
                        k += 1
                        if c.tag in LINE_TAGS:
                            events.append((mi, at, k, "line", c, m, el, dt))
                        elif c.tag == "dynamics":
                            events.append((mi, at, k, "dynamic", c, m, el, dt))
                            if any(x.tag in LEVELS for x in c):
                                events.append((mi, at, k + 0.5, "level", c, m, el, dt))
            elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                pos += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                pos -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                pos += int(el.findtext("duration") or 0)
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    key_of = lambda c: ("line" if c.tag in ("dashes", "bracket") else "wedge", c.get("number", "1"))
    # A hairpin inside a longer one of its kind that ends with it says the same twice (on a shared
    # staff the second is for the player who comes in later): the longer one is enough.
    running, hairpins = {}, []
    for e in events:
        if e[3] == "line" and e[4].tag == "wedge":
            if e[4].get("type") == "stop":
                if key_of(e[4]) in running:
                    hairpins.append((running.pop(key_of(e[4])), e))
            else:
                running[key_of(e[4])] = e
    twice = []
    for a, b in hairpins:
        for c, d in hairpins:
            if (c is not a and c[4].get("type") == a[4].get("type") and not any(c is x[0] for x in twice) and (c[0], c[1]) < (b[0], b[1])
                    and ((c[0], c[1]), -c[2]) <= ((a[0], a[1]), -a[2]) and (d[0], d[1]) >= (b[0], b[1]) and (a, b) not in twice):
                twice.append((a, b))
    gone = [id(x) for pair in twice for x in pair]
    events = [e for e in events if id(e) not in gone]
    for pair in twice:
        for e in pair:
            e[7].remove(e[4])
            if not len(e[7]):
                e[6].remove(e[7])
            if not e[6].findall("direction-type") and e[6] in list(e[5]):
                e[5].remove(e[6])
    opened, orphans, unpaired, too_long = {}, [], [], []    # unpaired: (start event, index in events)
    for i, e in enumerate(events):
        if e[3] != "line":
            continue
        c = e[4]
        key = key_of(c)
        if c.get("type") in ("stop", "continue"):
            if c.get("type") == "stop":
                if key in opened:
                    (s0, j) = opened.pop(key)
                    level = next((f for f in events[j + 1:i] if f[3] == "level" and (f[0], f[1]) > (s0[0], s0[1]) and (f[0], f[1]) < (e[0], e[1])), None)
                    if level is not None and not is_system_text(s0[6]):
                        too_long.append((e, level))
                else:
                    orphans.append(e)
            continue
        if key in opened:                       # a start while a line of its kind is open
            unpaired.append(opened[key])
        opened[key] = (e, i)
    unpaired += list(opened.values())

    def drop(e):
        dt, d, m = e[7], e[6], e[5]
        dt.remove(e[4])
        if not len(dt):
            d.remove(dt)
        if not d.findall("direction-type") and d in list(m):
            m.remove(d)

    for e in orphans:
        drop(e)
    ended = []
    for e, level in too_long:                   # ends before the dynamic that comes first
        stop = ET.Element("direction", placement=e[6].get("placement", "below"))
        sub(sub(stop, "direction-type"), e[4].tag, type="stop", number=e[4].get("number", "1"))
        if staff is not None:
            sub(stop, "staff", staff)
        drop(e)
        level[5].insert(list(level[5]).index(level[6]), stop)
        ended.append(num(level[5]))
    for (e, i) in unpaired:
        c, key = e[4], key_of(e[4])
        stop_tag = c.tag
        # the end: the next dynamic, the next start of the same kind and number, or the end of the playing
        end = None
        for f in events[i + 1:]:
            if f[3] in ("dynamic", "level") or (f[3] == "line" and key_of(f[4]) == key and f[4].get("type") not in ("stop", "continue")):
                end = f
                break
        last = e[0]
        while last + 1 < len(measures) and num(measures[last + 1]) in playing and (end is None or last + 1 <= end[0]):
            last += 1
        stop = ET.Element("direction", placement=e[6].get("placement", "below"))
        sub(sub(stop, "direction-type"), stop_tag, type="stop", number=c.get("number", "1"))
        if staff is not None:
            sub(stop, "staff", staff)
        if end is not None and end[0] <= last:
            end[5].insert(list(end[5]).index(end[6]), stop)     # right before the dynamic or the next line
            ended.append(num(end[5]))
        else:
            measures[last].append(stop)         # at the end of the last measure it can reach
            ended.append(num(measures[last]))
    return sorted(num(e[5]) for e in orphans), sorted(ended)


def lines_out_of_rests(part, rest, cues=(), breaks=()):
    """A hairpin, or the dashes after "cresc.", that runs on where the player has no notes of his
    own: the score lets a line go on over the rests of a staff (a crescendo the whole orchestra
    makes), and MuseScore also ends a multi-measure rest wherever such a line ends. A line ends
    at the end of the last measure with notes before the first rest of two measures or more, or
    the first cue, that comes after its start, and before a rest of any length that its stop falls
    in; a line that begins in a rest or a cue is taken out. Lines are paired as MusicXML pairs
    them (see tidy_lines, which has run before). Returns the measures where a line was ended.
    The line of a tempo change ("rit. - - -") is for everyone, and a player who counts wants to see how
    long it lasts: it keeps its length over his rests and cues, as long as its end divides no rest
    that nothing else divides (breaks: the measures where a rest begins anew)."""
    measures = part.findall("measure")
    num = lambda m: int(m.get("number"))
    rest, cues, breaks = set(rest), set(cues), set(breaks)
    silent = rest | cues
    runs = {}                                   # measure: length of the stretch without notes it is in
    stretch = []
    for m in [num(x) for x in measures] + [None]:
        if m is not None and m in silent and (not stretch or stretch[-1] == m - 1):
            stretch.append(m)
            continue
        for x in stretch:
            runs[x] = len(stretch)
        stretch = [m] if m is not None and m in silent else []
    breaks_line = lambda x: x in cues or (x in rest and runs.get(x, 0) >= 2)
    events, k = [], 0
    for mi, m in enumerate(measures):
        pos = 0
        for el in list(m):
            if el.tag == "direction":
                at = pos + int(el.findtext("offset") or 0)
                for dt in el.findall("direction-type"):
                    for c in dt:
                        if c.tag in LINE_TAGS:
                            k += 1
                            events.append((mi, at, k, c, m, el, dt))
            elif el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                pos += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                pos -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                pos += int(el.findtext("duration") or 0)
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    key_of = lambda c: ("line" if c.tag in ("dashes", "bracket") else "wedge", c.get("number", "1"))
    opened, lines = {}, []
    for e in events:
        c = e[3]
        if c.get("type") == "stop":
            if key_of(c) in opened:
                lines.append((opened.pop(key_of(c)), e))
        elif c.get("type") != "continue":
            opened[key_of(c)] = e

    def drop(e):
        c, m, d, dt = e[3], e[4], e[5], e[6]
        dt.remove(c)
        if not len(dt):
            d.remove(dt)
        if not d.findall("direction-type") and d in list(m):
            m.remove(d)

    changed = []
    for start, stop in lines:
        a, b = num(start[4]), num(stop[4])
        if start[3].tag != "wedge" and is_system_text(start[5]):
            last = b if stop[1] > 0 else b - 1  # the last measure it covers
            said = stop[1] > 0 and any(is_system_text(d) for d in stop[4].findall("direction") if d is not start[5])
            if last not in rest or last + 1 not in rest or last + 1 in breaks or said:
                continue
        if a in silent:                         # the whole line lies where the player has no notes
            drop(start)
            drop(stop)
            changed.append(b)
            continue
        cut = next((x for x in range(a + 1, b + 1) if breaks_line(x) or (x == b and x in silent)), None)
        if cut is None:
            continue
        before = max(x for x in range(a, cut) if x not in silent)
        target = next(m for m in measures if num(m) == before)
        drop(stop)
        moved = ET.SubElement(target, "direction", placement=stop[5].get("placement", "below"))
        sub(sub(moved, "direction-type"), stop[3].tag, type="stop", number=stop[3].get("number", "1"))
        changed.append(b)
    return sorted(changed)


def sounding_measures(root):
    """The measures in which at least one staff has a note."""
    return {int(m.get("number")) for p in root.findall("part") for m in p.findall("measure")
            if any(x.find("rest") is None and x.find("grace") is None for x in m.findall("note"))}


def silent_runs(root):
    """[[first, last]]: runs of measures inside the piece in which no staff has a note. Each is a
    general pause. A silent first or last measure is not one."""
    n = measure_numbers(root)[1]
    sounding = sounding_measures(root)
    runs = []
    for m in range(1, n + 1):
        if m not in sounding:
            if runs and runs[-1][1] == m - 1:
                runs[-1][1] = m
            else:
                runs.append([m, m])
    return [r for r in runs if r[0] > 1 and r[1] < n]


BRACKETS_ONLY = re.compile(r"^[\[\]\s]*$")


def is_bracketed_metronome(d):
    """A metronome mark in square brackets and nothing else: "[", the note and its number, "]"."""
    words = [w.text or "" for w in d.iter("words")]
    return d.find(".//metronome") is not None and any("[" in w for w in words) and all(BRACKETS_ONLY.match(w) for w in words)


def bracketed_metronomes(root):
    """[[measure, "136"], ...]: the metronome marks of the score that stand in square brackets
    alone, an editor's marks (in a transcription often the tempo of the playback)."""
    found = {}
    for p in root.findall("part"):
        for m in p.findall("measure"):
            for d in m.findall("direction"):
                if is_bracketed_metronome(d) and (m.get("number") or "").isdigit():
                    found.setdefault(int(m.get("number")), d.findtext(".//metronome/per-minute") or "")
    return [[k, v] for k, v in sorted(found.items())]


BEATS = {"whole": 4, "half": 2, "quarter": 1, "eighth": 0.5, "16th": 0.25}
METRONOME = re.compile(r"(?P<before>.*?)(?P<open>[(\[]?)\s*(?P<unit>whole|half|quarter|eighth|16th)(?P<dot>\.?)\s*=\s*(?P<number>(?:c\.\s*|ca\.\s*)?\d+(?:\s*[-\u2013]\s*\d+)?)\s*(?P<close>[)\]]?)\s*$")


def tempo_mark(root, num, beat, text):
    """Writes a tempo mark into the first staff, as the score would have it: words, a metronome mark ("quarter. = 144"),
    or both. A metronome mark that the file has at that moment goes, in every staff, and so do words that the new mark says."""
    first = root.find("part")
    m = first.find("measure[@number='%d']" % num)
    if m is None:
        raise SystemExit("the piece file puts a tempo mark in m. %s; the score has no such measure" % num)
    said = " ".join(text.split()).lower()
    for p in root.findall("part"):
        for x in p.findall("measure[@number='%d']" % num):
            for d in list(x.findall("direction")):
                here = abs((onset_of(x, d) + int(d.findtext("offset") or 0)) / divisions(p) - beat) < 0.01
                words = " ".join(words_text(d).split()).lower().strip(" ()[]")
                if here and d.find(".//rehearsal") is None and (d.find(".//metronome") is not None or words and words in said):
                    x.remove(d)
    hit, d = METRONOME.match(text), ET.Element("direction", placement="above")
    bold = lambda t: sub(sub(d, "direction-type"), "words", t).set("font-weight", "bold")
    if not hit:
        bold(text)
    else:
        if (hit.group("before") + hit.group("open")).strip():
            bold(hit.group("before") + hit.group("open"))
        mark = sub(sub(d, "direction-type"), "metronome")
        sub(mark, "beat-unit", hit.group("unit"))
        if hit.group("dot"):
            sub(mark, "beat-unit-dot")
        sub(mark, "per-minute", hit.group("number"))
        if hit.group("close"):
            bold(hit.group("close"))
        number = int(re.search(r"\d+", hit.group("number")).group(0))
        sub(d, "sound").set("tempo", "%g" % (number * BEATS[hit.group("unit")] * (1.5 if hit.group("dot") else 1)))
    put_at_time(m, d, int(round(beat * divisions(first))), first=True)


def add_marks(root, said):
    """Write into a parsed score what the piece file adds to it for every part, so that all that
    reads the score afterwards finds it as if the score had it. `said` is a piece file or a plan.

    "rehearsal_marks": [[measure, "A"], ...]   the rehearsal letters of the parts, all of them:
                       a score without letters gets these, and in a score that has letters they
                       take the place of the score's own
    "general_pauses":  [[first, last], ...] or [{"measures": [first, last]}, ...]: "G.P." is
                       written over the first measure of each, in bold
    "metronome_in_brackets": "leave out": the metronome marks that stand in square brackets alone
                       (an editor's, often the tempo of the playback) are taken out of every
                       staff; what they say of the tempo stays, unseen, where it stood (the
                       pages are planned with it). "keep", or nothing: they stay as the score has them
    "tempo_marks":     [[measure, beat, "Allegro giusto (quarter. = 144)"], ...]: tempo marks that the page of
                       the score has and its file has lost or has otherwise (tempo_mark)

    They go into the first staff; make_part copies such text into every part. Done once per
    parsed score, however often it is called."""
    if root.get("marks-added"):
        return
    root.set("marks-added", "yes")
    first = root.find("part")

    def at_start(num, d):
        m = first.find("measure[@number='%d']" % num)
        if m is None:
            raise SystemExit("the piece file puts a mark in m. %s; the score has no such measure" % num)
        pos = 0
        while pos < len(m) and m[pos].tag in ("attributes", "print"):
            pos += 1
        m.insert(pos, d)

    if said.get("metronome_in_brackets") == "leave out":
        for p in root.findall("part"):
            for m in p.findall("measure"):
                for d in list(m.findall("direction")):
                    if is_bracketed_metronome(d):
                        at = list(m).index(d)
                        m.remove(d)
                        for snd in d.findall("sound"):      # the tempo it sets, for the length of the measures
                            m.insert(at, snd)
    for num, beat, text in said.get("tempo_marks") or []:
        tempo_mark(root, int(num), beat, text)
    marks = said.get("rehearsal_marks")
    if marks:
        for p in root.findall("part"):
            for m in p.findall("measure"):
                for d in list(m.findall("direction")):
                    if d.find(".//rehearsal") is not None:
                        m.remove(d)
        for num, letter in marks:
            d = ET.Element("direction", placement="above")
            r = sub(sub(d, "direction-type"), "rehearsal", str(letter))
            r.set("font-weight", "bold")
            at_start(int(num), d)
    for g in said.get("general_pauses") or []:
        a = int((g["measures"] if isinstance(g, dict) else g)[0])
        m = first.find("measure[@number='%d']" % a)
        if m is not None and any(GP_WORDS.match(words_text(d)) for d in m.findall("direction")):
            continue                            # the score prints it itself
        d = ET.Element("direction", placement="above")
        sub(sub(d, "direction-type"), "words", "G.P.").set("font-weight", "bold")   # bold, upright: set apart from the other text
        at_start(a, d)


def make_part(score_path, plan):
    root = read_score(score_path)
    clefs_added, clefs_not_added = page_clefs.add_to(root, plan.get("clefs_add", []))
    know_staff_names(root)
    # a section on several staves of the score: they are the staves of this part (join_section)
    section = own_section(root, plan)
    main_staff = next((s["staff"] for s in section or [] if s["main"]), None)
    add_marks(root, plan)
    parts = {p.get("id"): p for p in root.findall("part")}
    src = parts[plan["part_id"]]
    part = copy.deepcopy(src)
    repeats = empty_repeat_measures(part)
    # first and second endings are for every player: Sibelius 26 prints the bracket over the top staff
    # only and writes it into the other staves hidden (print-object "no")
    for e in part.iter("ending"):
        if e.get("print-object") == "no":
            del e.attrib["print-object"]
    first_measure, n = measure_numbers(root)
    staves = staff_count(src)
    homes = home_voices(src) if staves > 1 else None
    perc = is_percussion(src)
    pc = plan.get("percussion") or {}

    # one common time unit for this part and every cue source
    divs = [divisions(src)] + [divisions(parts[c["source"]]) for c in plan.get("cues", [])]
    scale = 1
    for d in divs:
        scale = scale * d // math.gcd(scale, d)
    scale_durations(part, scale // divisions(src))

    # 0. one player out of a shared staff
    player = None
    if plan.get("player") is not None:
        numbers = plan.get("players") or staff_players(root.findtext("part-list/score-part[@id='%s']/part-name" % plan["part_id"]) or "")
        if len(numbers) != 2 or plan["player"] not in numbers:
            raise SystemExit("the plan asks for player %s, but the staff %s is for players %s; give \"players\" in the plan"
                             % (plan["player"], plan["part_id"], numbers))
        player = take_player(part, numbers, plan["player"])

    # 1. strip score layout
    doubled, joined, shortened = [], [], []
    brackets, chords_split, chords_left, dynamics_moved = [], [], [], 0
    div_now, ts_len = 1, None
    clef_now, clefs_dropped = {}, []            # the clef in force on each staff
    planned_cues = {num for c in plan.get("cues", []) for num in c["measures"]}
    for m in part.findall("measure"):
        for a in m.findall("attributes"):
            if a.findtext("divisions"):
                div_now = int(a.findtext("divisions"))
            # a clef change to the clef already in force (a score made by hand has them) is not printed
            for c in a.findall("clef"):
                staff_no = c.get("number", "1")
                sign = (c.findtext("sign"), c.findtext("line"), c.findtext("clef-octave-change") or "0")
                if clef_now.get(staff_no) == sign and c.get("print-object") != "no":
                    a.remove(c)
                    clefs_dropped.append(int(m.get("number")))
                clef_now[staff_no] = sign
            t = a.find("time")
            if t is not None and beats_of(t.findtext("beats")) and (t.findtext("beat-type") or "").isdigit():
                ts_len = div_now * 4 * beats_of(t.findtext("beats")) // int(t.findtext("beat-type"))
        if staves > 1 and not section:
            # what a part on two staves needs before anything else: brackets that the score draws
            # as lines, chords written across both staves, and dynamics between the staves
            # (a harp, a keyboard; the staves of a section are lines of their own)
            if lines_to_brackets(m):
                brackets.append(int(m.get("number")))
            done, left = split_chords_across_staves(m, homes)
            if done:
                chords_split.append(int(m.get("number")))
            if left:
                chords_left.append(int(m.get("number")))
            for d in m.findall("direction"):
                st = d.find("staff")
                if ((d.find("direction-type/dynamics") is not None or d.find("direction-type/wedge") is not None)
                        and st is not None and st.text != "1"):
                    # (each hand has its dynamic in the score, and between the staves one says it for both)
                    spell = lambda x: "".join((y.text or "") if y.tag == "other-dynamics" else y.tag for y in x.findall("direction-type/dynamics/*")).strip()
                    if spell(d) and len(d.findall("direction-type")) == 1 and any(
                            x is not d and spell(x) == spell(d) and (x.findtext("staff") or "1") == "1" and x.get("placement") != "above"
                            and time_of(m, x) == time_of(m, d) for x in m.findall("direction")):
                        m.remove(d)
                        doubled.append(int(m.get("number")))
                        dynamics_moved += 1
                        continue
                    st.text = "1"
                    d.set("placement", "below")
                    dynamics_moved += 1
        m.attrib.pop("width", None)
        for pr in m.findall("print"):
            m.remove(pr)
        for el in m.iter():
            if el.tag in ("words", "rehearsal", "metronome", "dynamics", "wedge", "note", "stem", "slur", "tied", "tuplet",
                          "accidental", "articulations", "staccato", "accent", "tenuto", "fermata", "trill-mark", "wavy-line",
                          "ornaments", "direction", "rest", "dot", "beam", "barline"):
                for a in POSITION_ATTRS + ("bezier-x", "bezier-y", "bezier-x2", "bezier-y2"):
                    el.attrib.pop(a, None)
        for a in m.findall("attributes"):
            for sd in a.findall("staff-details"):
                if sd.find("staff-lines") is None:
                    a.remove(sd)                    # hidden-staff flags and staff sizes from the score
                else:
                    sd.attrib.pop("print-object", None)

        if clean_directions(m, by_staff=bool(section)):
            doubled.append(int(m.get("number")))
        # a measure of rests written out as several rests (two half rests) becomes one bar rest;
        # otherwise the renderer does not count it into a multi-measure rest. A fermata over one of
        # the rests goes over the bar rest, which MuseScore centres in the measure (a long measure
        # in which another instrument plays a cadenza is written so: a rest with the fermata at its
        # start and hidden rests after it, and the fermata would stand at the left end)
        notes = m.findall("note")
        only_fermata = lambda x: x.find("notations") is None or all(c.tag == "fermata" for c in x.find("notations"))
        if (len(notes) > 1 and all(x.find("rest") is not None and x.find("staff") is None and only_fermata(x) for x in notes)
                and len({x.findtext("voice") for x in notes}) == 1 and not m.findall("backup") and not m.findall("forward")
                and not mid_barlines(m)):       # (a repeat sign inside the measure stands between its two rests)
            rest = ET.Element("note")
            sub(rest, "rest", measure="yes")
            sub(rest, "duration", str(sum(int(x.findtext("duration")) for x in notes)))
            sub(rest, "voice", notes[0].findtext("voice") or "1")
            held = [f for x in notes for f in x.findall("notations/fermata")]
            if held:
                sub(rest, "notations").append(held[0])
            m.insert(list(m).index(notes[0]), rest)
            for x in notes:
                m.remove(x)
            joined.append(int(m.get("number")))
        # A measure longer than its time signature (a cadenza written into one measure) in which this
        # part only rests: in the part it has the length of the time signature. MuseScore draws a
        # measure rest of two whole notes or more as a breve rest, which reads as a rest of two
        # measures; the printed score has a measure of the time signature there.
        notes = m.findall("note")
        if (staves == 1 and ts_len and notes and all(x.find("rest") is not None and x.find("staff") is None for x in notes)
                and not m.findall("backup") and measure_length(m) > ts_len):
            held = [f for x in notes for f in x.findall("notations/fermata")]
            at = list(m).index(notes[0])
            for x in [x for x in m if x.tag in ("note", "forward")]:
                m.remove(x)
            rest = bar_rest(ts_len, notes[0].findtext("voice") or "1")
            if held:
                sub(rest, "notations").append(held[0])
            m.insert(at, rest)
            shortened.append(int(m.get("number")))
        # The same measure in a part that plays at its start and then rests while the other
        # instrument goes on with the cadenza: the notes and the time signature's length. What it
        # plays stays as it is; the rests after it become a rest to the end of the time signature,
        # with the fermata that stood over one of them. (Left as it is where the part has a cue
        # there, two voices, or text after its last note.)
        elif (staves == 1 and ts_len and notes and not m.findall("backup") and not m.findall("forward")
              and int(m.get("number")) not in planned_cues and measure_length(m) > ts_len):
            kids = list(m)
            played = [i for i, x in enumerate(kids) if x.tag == "note" and x.find("rest") is None]
            pos, end = 0, 0
            for x in kids:
                if x.tag == "note" and x.find("chord") is None and x.find("grace") is None:
                    if x.find("rest") is None:
                        end = pos + int(x.findtext("duration") or 0)
                    pos += int(x.findtext("duration") or 0)
            after = kids[played[-1] + 1:] if played else []
            held = [f for x in after if x.tag == "note" for f in x.findall("notations/fermata")]
            last = kids[played[-1]] if played else None
            if (played and 0 < end <= ts_len and all(x.tag == "note" and (x.find("rest") is not None or x.find("chord") is not None) for x in after)
                    and not (end == ts_len and held and last.find("notations/fermata") is None)):
                chord_tail = [x for x in after if x.find("rest") is None]
                for x in after:
                    if x not in chord_tail:
                        m.remove(x)
                at = list(m).index(chord_tail[-1] if chord_tail else last) + 1
                for j, r in enumerate(rests_for(ts_len - end, div_now, last.findtext("voice") or "1")):
                    if j == 0 and held:
                        sub(r, "notations").append(held[0])
                    m.insert(at + j, r)
                shortened.append(int(m.get("number")))
        # On two staves: a measure in which nothing is played is one bar rest on each staff,
        # however the score writes it (several rests, or nothing at all on one staff).
        if staves > 1 and notes and all(x.find("rest") is not None for x in notes):
            old = [x for x in m if x.tag in ("note", "backup", "forward")]
            plain = (len(notes) == staves and all(x.find("rest").get("measure") == "yes" for x in notes)
                     and sorted(int(x.findtext("staff") or 1) for x in notes) == list(range(1, staves + 1)))
            if not plain:
                length = measure_length(m)
                at = list(m).index(old[0])
                for x in old:
                    m.remove(x)
                new = []
                for st in range(1, staves + 1):
                    if new:
                        new.append(backup(length))
                    new.append(bar_rest(length, (homes.get(st) or [str(30 + st)])[0], st))
                for j, x in enumerate(new):
                    m.insert(at + j, x)
                joined.append(int(m.get("number")))

    # 1b. a percussion part: plain notes, one line or five, no key signature outside pitched sections
    states, staff_sections = None, []
    if perc:
        states = percussion_states(src)
        for cue in plan.get("cues", []):
            if cue.get("pitched"):              # a cue written with its pitches: five lines and a treble clef for as long as it lasts
                for num in cue["measures"]:
                    states[num] = dict(states[num], lines=5, sign="G", line="2", pitched=True)
        staff_sections = apply_percussion(part, states, pc.get("positions", {}))
        # A key change means nothing on a percussion line: no signature is drawn, a rest runs on
        # across it (as in the hand-made parts), and the double barline that announces it goes.
        ev0 = structure_of(root)
        other = plan_rests.break_points(dict(ev0, irregular=set()), False)
        for k in ev0["key"]:
            before = part.find("measure[@number='%d']" % (k - 1))
            if k in other or states[k]["pitched"] or before is None:
                continue
            for bl in before.findall("barline"):
                if bl.get("location", "right") == "right" and bl.findtext("bar-style") == "light-light":
                    before.remove(bl)

    # 2. system text this part is missing
    own, own_words, own_plain = {}, {}, {}
    for m in part.findall("measure"):
        # (words of the part's own that are no tempo mark do not stand for the tempo mark of the same words)
        plain = lambda d: words_text(d) and not is_system_text(d) and not of_the_tempo(words_text(d))
        own_plain[int(m.get("number"))] = set(direction_key(d) for d in m.findall("direction") if plain(d))
        own[int(m.get("number"))] = set(direction_key(d) for d in m.findall("direction") if not plain(d))
        # the same tempo words on several staves, with the metronome mark on one of them only, are
        # one mark: the part gets them once, with the metronome mark where the score has it
        own_words[int(m.get("number"))] = {words_text(d): d for d in m.findall("direction") if is_system_text(d) and words_text(d)}
    for_all = {(int(a), " ".join(b.split())) for a, b in plan.get("text_for_all", [])}
    added, lines_for_all = [], []
    # (a line that comes with text for everyone gets a number no line of the part has: "cresc." and
    # its dashes may run under "rit." and its dashes)
    line_number = str(min(16, 1 + max([int(c.get("number", "1")) for c in part.iter() if c.tag in ("dashes", "bracket")
                                       and c.get("number", "1").isdigit()] + [0])))
    moved_in = {(src, int(m), t) for m, t, src in plan.get("text_add", [])}
    for pid, p in parts.items():
        if pid == plan["part_id"]:
            continue
        f = scale / divisions(p)
        for m in p.findall("measure"):
            num = int(m.get("number"))
            wanted = {}
            for d in m.findall("direction"):
                # (text every player needs, words the piece file says are meant for everyone, and a
                # mark the score PDF draws with this part's staff although the file attaches it to another)
                if is_system_text(d) or (num, words_text(d)) in for_all or (pid, num, mark_text(d)) in moved_in:
                    key = direction_key(d)
                    if key not in wanted or (d.get("placement") == "above" and wanted[key].get("placement") != "above"):
                        wanted[key] = d
            for key, d in wanted.items():
                if key in own[num] or key in own_plain[num] and not is_system_text(d) or key == ("text", ""):
                    continue
                same = own_words[num].get(words_text(d)) if words_text(d) else None
                if same is not None:
                    if same.find(".//metronome") is not None or d.find(".//metronome") is None:
                        continue                    # the part has these words already
                    home = part.find("measure[@number='%d']" % num)
                    if same in list(home):          # the words without the metronome make way for the words with it
                        home.remove(same)
                own[num].add(key)
                new = copy.deepcopy(d)
                for el in new.iter():
                    for a in POSITION_ATTRS:
                        el.attrib.pop(a, None)
                for tag in ("staff", "voice", "offset"):
                    for el in new.findall(tag):
                        new.remove(el)
                fix_tempo_text(new)
                dest = part.find("measure[@number='%d']" % num)
                # where the text stands in its own measure: its place among the notes plus its own offset
                on = int(round((onset_of(m, d) + float(d.findtext("offset") or 0)) * f))
                on = max(0, min(on, onset_of(dest, None) - 1))
                if all(x.find("rest") is not None for x in dest.findall("note")):
                    on = 0                          # in a bar of rest the text goes to the start of the bar
                if on:
                    off = ET.Element("offset")
                    off.text = str(on)
                    new.insert(len(new.findall("direction-type")), off)
                pos = 0                             # after the attributes and directions that open the measure
                while pos < len(dest) and dest[pos].tag in ("attributes", "direction"):
                    pos += 1
                dest.insert(pos, new)
                if words_text(new):
                    own_words[num][words_text(new)] = new
                added.append((num, key, pid))
                # A line that begins with the text (the dashes after "rit."): its end is a direction
                # without words, which by itself is no text for everyone and was not brought along.
                # The line then ended where the rule for a line without an end put it (the next
                # dynamic of the part), measures before the score ends it.
                for c in [c for dt in new.findall("direction-type") for c in dt
                          if c.tag in ("dashes", "bracket") and c.get("type") not in ("stop", "continue")]:
                    end = line_end_of(p, m, d, c.tag, c.get("number", "1"))
                    if end is None:
                        continue
                    c.set("number", line_number)
                    end_num = int(end[0].get("number"))
                    home = part.find("measure[@number='%d']" % end_num)
                    if home is None:
                        continue
                    at = int(round((onset_of(end[0], end[1]) + float(end[1].findtext("offset") or 0)) * f))
                    stop = ET.Element("direction", placement=new.get("placement", "above"))
                    sub(sub(stop, "direction-type"), c.tag, type="stop", number=line_number)
                    if at >= onset_of(home, None):
                        home.append(stop)           # at the end of its measure
                    else:
                        if at > 0:
                            sub(stop, "offset", str(at))
                        k = 0
                        while k < len(home) and home[k].tag in ("attributes", "direction"):
                            k += 1
                        home.insert(k, stop)
                    lines_for_all.append([num, end_num, words_text(new)])
    for m in part.findall("measure"):
        for w in m.iter("words"):
            t = " ".join((w.text or "").split())
            if t in plan.get("text_replace", {}):
                # (the space between the words and the metronome mark after them stays)
                w.text = re.match(r"\s*", w.text).group(0) + plan["text_replace"][t] + re.search(r"\s*$", w.text).group(0)
    def at_start(m, d):
        pos = 0                                     # after the attributes and directions that open the measure
        while pos < len(m) and m[pos].tag in ("attributes", "direction"):
            pos += 1
        m.insert(pos, d)

    # a part that has finished: "Tacet al fine" over the rest that begins there
    if plan.get("tacet_from"):
        d = ET.Element("direction", placement="above")
        sub(sub(d, "direction-type"), "words", plan.get("tacet_text", "Tacet al fine"), **{"font-style": "italic"})
        if staves > 1:
            sub(d, "staff", str(main_staff or 1))   # (a section on several staves: its own staff, which every system shows)
        # before the other text of the measure: what is laid out first stands nearest to the staff,
        # and a tempo mark of the same measure goes over it, as in the hand-made Harp part
        home = part.find("measure[@number='%d']" % plan["tacet_from"])
        home.insert(next((k + 1 for k, x in enumerate(home) if x.tag == "attributes"), 0), d)
    # the pedal diagram a harp part begins with, between the staves
    if plan.get("harp_pedals"):
        d = ET.Element("direction", placement="below")
        hp = sub(sub(d, "direction-type"), "harp-pedals")
        for step, alter in zip(PEDALS, plan["harp_pedals"]):
            pt = sub(hp, "pedal-tuning")
            sub(pt, "pedal-step", step)
            sub(pt, "pedal-alter", str(alter))
        if staves > 1:
            sub(d, "staff", "1")
        at_start(part.find("measure"), d)

    removed = []
    for num, text in plan.get("text_remove", []):
        m = part.find("measure[@number='%d']" % num)
        for d in list(m.findall("direction")):
            if mark_text(d) == text:
                m.remove(d)
                removed.append([num, text])

    # A playing instruction the score does not print (words_add): above the staff, where it begins.
    words_added = []
    for num, beat, text in plan.get("words_add", []):
        m = part.find("measure[@number='%d']" % num)
        if m is None:
            continue
        d = ET.Element("direction", placement="above")
        sub(sub(d, "direction-type"), "words", text)
        put_at_time(m, d, int(round(beat * divisions(part))))
        words_added.append([num, beat, text])

    # A dynamic the score PDF has and the file does not (dynamics_add): below the staff.
    dynamics_added = []
    for num, beat, text in plan.get("dynamics_add", []):
        m = part.find("measure[@number='%d']" % num)
        if m is None:
            continue
        d = ET.Element("direction", placement="below")
        dyn = sub(sub(d, "direction-type"), "dynamics")
        if text in DYNAMICS:
            sub(dyn, text)
        else:
            sub(dyn, "other-dynamics", text)
        put_at_time(m, d, int(round(beat * divisions(part))))
        dynamics_added.append([num, beat, text])

    # A mark the score PDF draws at another note than the file attaches it to (text_shift): it goes
    # where the page has it.
    shifted = []
    for num, text, to_num, to_beat in plan.get("text_shift", []):
        m = part.find("measure[@number='%d']" % num)
        dest = part.find("measure[@number='%d']" % to_num)
        for d in list(m.findall("direction")):
            # ("p" names the mark "p solo, ad lib." too: the words go with their dynamic)
            if text not in (mark_text(d), dynamics_text(d)) or dest is None:
                continue
            m.remove(d)
            for off in d.findall("offset"):
                d.remove(off)
            at = int(round(to_beat * divisions(part)))
            first = next((x for x in dest if x.tag in ("note", "backup", "forward")), None)
            if at:
                off = ET.Element("offset")
                off.text = str(at)
                d.insert(len(d.findall("direction-type")), off)
            if first is None:
                dest.append(d)
            else:
                dest.insert(list(dest).index(first), d)
            shifted.append([num, text, to_num, to_beat])
            break

    hairpins_shifted, hairpins_not_shifted = shift_hairpins(part, plan.get("hairpin_shift", []))
    from_the_middle, _ = shift_hairpins(part, hairpins_from_the_middle(part))
    graces_left_out, graces_not_found = remove_after_graces(part, plan.get("grace_after_remove", []))
    arpeggios_joined, arpeggios_not_joined = arpeggios_through(part, plan.get("arpeggio_through", []))
    clefs_timed, clefs_not_timed = clefs_to_their_time(part, plan.get("clef_time", []))

    # A word, or a dynamic in a measure that is played, that the score attaches after the last
    # note of a measure stands on the page before the barline, for the downbeat after it ("Div."
    # before the measure that divides). It moves to the start of the next measure, where it still
    # stands with the notes it is for when the part breaks the line between the two. (A dynamic
    # in a measure of rest goes to the entrance, below.)
    after_last_note = []
    measures = part.findall("measure")
    for m, nxt in zip(measures, measures[1:]):
        length = measure_length(m)
        played = any(n.find("rest") is None for n in m.findall("note"))
        for d in list(m.findall("direction")):
            kinds = {x.tag for dt in d.findall("direction-type") for x in dt}
            if not kinds or not kinds <= {"words", "dynamics"} or (kinds == {"dynamics"} and not played):
                continue
            at = onset_of(m, d) + int(d.findtext("offset") or 0)
            if length == 0 or at < length and not divides_the_next(m, nxt, d, at):
                continue
            m.remove(d)
            for off in d.findall("offset"):
                d.remove(off)
            first = next((x for x in nxt if x.tag in ("note", "backup", "forward")), None)
            if first is None:
                nxt.append(d)
            else:
                nxt.insert(list(nxt).index(first), d)
            after_last_note.append([int(m.get("number")), mark_text(d)])

    # 3. cues
    dest_trans = transposition(src)
    play = set(repeats)                     # a measure that repeats the one before is played (its sign stands alone)
    for m in part.findall("measure"):
        if any(x.find("rest") is None for x in m.findall("note")):
            play.add(int(m.get("number")))
    # A dynamic that the score attaches to the end of a measure of rest, just before an entrance,
    # belongs to the first note of that entrance (and would otherwise cut the rest in two).
    dynamics_to_entrance = []
    for m in part.findall("measure"):
        num = int(m.get("number"))
        nxt = part.find("measure[@number='%d']" % (num + 1))
        if num in play or num + 1 not in play or nxt is None:
            continue
        for d in list(m.findall("direction")):
            if d.find("direction-type/dynamics") is None or words_text(d):
                continue
            m.remove(d)
            for off in d.findall("offset"):
                d.remove(off)
            first = next(x for x in nxt if x.tag == "note" and x.find("rest") is None)
            nxt.insert(list(nxt).index(first), d)
            dynamics_to_entrance.append(num + 1)
    dynamics_over_rests = dynamics_out_of_rests(part, play)

    # A percussion part: the instrument is named over each entrance the piece file lists, and
    # "to ..." stands at the first measure of rest after the last note of the instrument before
    # it, when more than two measures lie between the two (the hand-made parts: 14 of 14 changes
    # after such a rest have it, 0 of 3 after one or two measures). The score's own names are taken out first: a score often attaches the name over one
    # percussion staff to the staff above it.
    names_printed, changes_printed, names_removed = [], [], []
    if pc.get("instruments") or pc.get("drop_text"):
        drop = {" ".join(t.split()) for t in pc.get("drop_text", [])} | {" ".join(t.split()) for _, t in pc.get("instruments", [])}
        for m in part.findall("measure"):
            for d in list(m.findall("direction")):
                if words_text(d) in drop:
                    m.remove(d)
                    names_removed.append([int(m.get("number")), words_text(d)])
        entries = sorted((int(a), b) for a, b in pc.get("instruments", []))
        for num, text in entries:
            m = part.find("measure[@number='%d']" % num)
            first = next((x for x in m if x.tag == "note" and x.find("rest") is None), None)
            if first is None:
                at_start(m, name_direction(text))
            else:
                m.insert(list(m).index(first), name_direction(text))
            names_printed.append([num, text])
        for (m0, t0), (m1, t1) in zip(entries, entries[1:]):
            if t0.lstrip("* ").strip() == t1.lstrip("* ").strip():
                continue
            last = max((x for x in play if x < m1), default=None)
            if last is None or m1 - last - 1 <= 2 or last < m0:     # no warning before a rest of one or two measures
                continue
            text = "to " + change_name(t1, pc.get("to"))
            at_start(part.find("measure[@number='%d']" % (last + 1)), name_direction(text))
            changes_printed.append([last + 1, text])

    # Words meant for everyone (a style indication) in a measure where this part rests: they are
    # printed where the part next enters, as a hand-made part has its "eroico" at its entrance
    # three measures after the score has the word, not over its rest; and left out when the part
    # does not enter before the next tempo mark, where the indication no longer holds.
    said_to_all = []
    tempo_at = sorted(structure_of(root)["tempo"])
    for num, text in sorted(for_all):
        m = part.find("measure[@number='%d']" % num)
        found = [d for d in (m.findall("direction") if m is not None else []) if words_text(d) == text]
        if not found:
            said_to_all.append(dict(measure=num, text=text, printed_at=None, why="not found in the score at that measure"))
            continue
        if num in play:
            said_to_all.append(dict(measure=num, text=text, printed_at=num))
            continue
        for d in found:
            m.remove(d)
        until = next((x for x in tempo_at if x > num), n + 1)
        entrance = next((x for x in sorted(play) if x > num), None)
        if entrance is None or entrance >= until:
            said_to_all.append(dict(measure=num, text=text, printed_at=None, why="the part does not enter before the next tempo mark"))
            continue
        d = found[0]
        for off in d.findall("offset"):
            d.remove(off)
        home = part.find("measure[@number='%d']" % entrance)
        pos = 0
        while pos < len(home) and home[pos].tag in ("attributes", "direction"):
            pos += 1
        home.insert(pos, d)
        said_to_all.append(dict(measure=num, text=text, printed_at=entrance))

    # A percussion staff of one line: cue and played notes stand at one height, so the stems tell
    # them apart. Cues have them up (house style 7.4), the notes to play down. A measure in two
    # voices keeps its stems, which say which hand or instrument plays.
    stems_turned = []
    if perc and plan.get("cues"):
        for m in part.findall("measure"):
            st = states.get(int(m.get("number"))) if states else None
            if st is None or st["pitched"] or st["lines"] != 1:
                continue
            notes = [x for x in m.findall("note") if x.find("rest") is None and x.find("cue") is None]
            if not notes or len({x.findtext("voice") or "1" for x in m.findall("note")}) > 1:
                continue
            turned = False
            for x in notes:
                stem = x.find("stem")
                if stem is not None and (stem.text or "").strip() == "up":
                    stem.text, turned = "down", True
                    stem.attrib.pop("default-y", None)
            if turned:
                stems_turned.append(int(m.get("number")))

    cue_measures, rolls_cued, ties_cut = set(), [], []
    for cue in plan.get("cues", []):
        if section:
            cue.setdefault("dest_staff", main_staff)    # on the section's own staff, which every system shows
        stems = cue.get("stems", "down")
        for i, num in enumerate(cue["measures"]):
            if num in play:
                raise SystemExit("m. %d is in a cue but the part plays there" % num)
            m = part.find("measure[@number='%d']" % num)
            old = [x for x in m if x.tag in ("note", "backup", "forward")]
            length = (measure_length(m) if staves > 1 else
                      sum(int(x.findtext("duration")) for x in old if x.tag == "note" and x.find("chord") is None))
            at = list(m).index(old[0])
            inside = mid_barlines(m)
            inside_at = onset_of(m, inside[0]) if inside else None
            for x in old + inside:
                m.remove(x)
            flat = line_pitch(states[num]) if perc and not states[num]["pitched"] else None
            beats = part.find("measure/attributes/time")
            full = (beats_of(beats.findtext("beats")) * 4 / float(beats.findtext("beat-type"))) if beats is not None and beats.findtext("beats") else 0
            short = m is part.find("measure") and length < full * scale
            new = build_cue(parts, cue, num, dest_trans, scale, length, homes, flat, short)
            if i == 0 and cue.get("label"):
                if staves > 1:
                    # the label stands with the first note of the cue, on the staff of the cue
                    first = next(k for k, x in enumerate(new) if x.tag == "note" and x.find("cue") is not None)
                    new.insert(first, label_direction(cue["label"], cue.get("label_side", "below"), new[first].findtext("voice"),
                                                      cue.get("dest_staff", 1)))
                else:
                    new.insert(0, label_direction(cue["label"], cue.get("label_side", "below"), "1" if stems == "up" else "2"))
            if inside:
                # a repeat sign inside the measure: the rest over the cue is written as two rests
                # with the sign between them, where the score has it
                k = next((k for k, x in enumerate(new) if x.tag == "note" and x.find("cue") is None
                          and x.find("rest") is not None and x.find("rest").get("measure") == "yes"), None)
                if k is not None and 0 < inside_at < length:
                    whole = new[k]
                    halves = []
                    for d in (inside_at, length - inside_at):
                        r = copy.deepcopy(whole)
                        del r.find("rest").attrib["measure"]
                        r.find("duration").text = str(d)
                        halves.append(r)
                    new[k:k + 1] = [halves[0]] + inside + [halves[1]]
                else:
                    new += inside
            for j, x in enumerate(new):
                m.insert(at + j, x)
            cue_measures.add(num)
        # a wavy line that begins or ends outside the cue is left out (its trill sign stays)
        holders = [o for num in cue["measures"] for x in part.find("measure[@number='%d']" % num).findall("note")
                   if x.find("cue") is not None for o in x.findall("notations/ornaments")]
        waves = [w.get("type") for o in holders for w in o.findall("wavy-line")]
        if waves.count("start") != waves.count("stop"):
            for o in holders:
                for w in o.findall("wavy-line"):
                    o.remove(w)
        if any(len(o) for o in holders):
            rolls_cued.append(cue["measures"][0])
        # a tie that leads out of the cue, or into it from before, is left out: the note it goes to
        # is not in the part (MuseScore draws a tie with no end, or ties the cue to the player's note).
        # Out of the cue: from a note that sounds to the end of the last measure; into it: to a note
        # on the first beat of the first. A tie inside the cue stays.
        first_m, last_m = (part.find("measure[@number='%d']" % x) for x in (cue["measures"][0], cue["measures"][-1]))
        for mm, kind in ((last_m, "start"), (first_m, "stop")):
            spans = note_spans(mm)
            length = measure_length(mm)
            for x in mm.findall("note"):
                if x.find("cue") is None or x.find("grace") is not None:
                    continue
                start, end = spans[id(x)]
                if (kind == "start" and end < length) or (kind == "stop" and start > 0):
                    continue
                for t in [t for t in x.findall("tie") if t.get("type") == kind]:
                    x.remove(t)
                    ties_cut.append(int(mm.get("number")))
                nt = x.find("notations")
                if nt is not None:
                    for t in [t for t in nt.findall("tied") if t.get("type") == kind]:
                        nt.remove(t)
                        ties_cut.append(int(mm.get("number")))
                    if not len(nt):
                        x.remove(nt)

    # A clef change in a measure the part rests through stands where it plays again
    clefs_moved = move_clefs_to_entrance(part, play | cue_measures)

    # 4. multi-measure rests
    ev = structure_of(root)
    # a measure of another length than its time signature, as this part has it: in a part of its
    # own MuseScore measures each bar by what that part holds, so it is the part's lengths that count
    holder = ET.Element("score-partwise")
    holder.append(part)
    ev["irregular"] = {k for k, (got, sig) in measure_lengths(holder).items() if sig is not None and got and got != sig}
    # a double or final barline the part keeps: MuseScore ends a multi-measure rest there too
    ev["double"] = {num + (bl.get("location", "right") == "right") for m in part.findall("measure") for num in [int(m.get("number"))]
                    for bl in m.findall("barline") if bl.findtext("bar-style") in ("light-light", "light-heavy", "heavy-light", "heavy-heavy", "heavy")}
    ev["double"] -= plan_rests.cadenza_keys(ev)     # that one moves with its key to where the rest begins (below)
    rest = [x for x in range(1, n + 1) if x not in play and x not in cue_measures]
    breaks = (plan_rests.break_points(ev, plan.get("shows_key", True)) | set(plan.get("rest_breaks", []))
              | {s["measure"] for s in staff_sections}         # where the staff changes between one line and five
              | ({k for k in ev["key"] if states[k]["pitched"]} if perc else set()))
    # a rest that carries a fermata in this staff of the score is a bar rest by itself, under its
    # fermata (MuseScore ends a multi-measure rest there as well). A fermata that only another
    # staff has, a soloist's for one, is not printed in this part and breaks nothing.
    held_rests = sorted(set(rest) & {int(m.get("number")) for m in part.findall("measure") if m.find("note/notations/fermata") is not None})
    breaks |= {x for f in held_rests for x in (f, f + 1)}
    if section:                                 # each staff of a section is a line of its own
        tidied = []
        for st in range(1, staves + 1):
            own_play = {int(m.get("number")) for m in part.findall("measure")
                        if any(x.find("rest") is None and x.find("cue") is None and (x.findtext("staff") or "1") == str(st) for x in m.findall("note"))}
            tidied.append(tidy_lines(part, own_play, str(st), str(main_staff)))
        lines_tidied = (sorted(x for t in tidied for x in t[0]), sorted(x for t in tidied for x in t[1]))
    else:
        lines_tidied = tidy_lines(part, set(play))
    # a line that ends where the player has no notes of his own (a rest, or a cue) ends at his last note
    lines_ended = lines_out_of_rests(part, rest, cue_measures, breaks)
    multi, single = plan_rests.segment_rests(rest, breaks)
    # One text can stand over an unbroken rest. Where a second one falls inside the same rest,
    # the rest ends there, so that every text keeps a place of its own.
    split = []
    for first, length in multi:
        inside = [num for num in range(first + 1, first + length)
                  if any(words_text(d) for d in part.find("measure[@number='%d']" % num).findall("direction"))]
        split += inside[1:]
    if split:
        multi, single = plan_rests.segment_rests(rest, breaks | set(split))
    # a measure of rest that the score writes as several rests (two half rests: Sibelius 26; rests and
    # a gap after them: Finale, in the last measure of a piece with a pickup) is one bar rest in the
    # part: MuseScore joins only bar rests into a multi-measure rest
    rests_joined = []
    for num in rest:
        m = part.find("measure[@number='%d']" % num)
        notes = m.findall("note") if m is not None else []
        gaps = m.findall("forward") if m is not None else []
        if (len(notes) > 1 or notes and gaps) and all(x.find("rest") is not None and x.find("notations") is None for x in notes) \
                and len({x.findtext("voice") or "1" for x in notes}) == 1 and m.find("backup") is None:
            at = list(m).index(notes[0])
            for x in notes + gaps:
                m.remove(x)
            m.insert(at, bar_rest(sum(int(x.findtext("duration") or 0) for x in notes + gaps), notes[0].findtext("voice") or "1",
                                  notes[0].findtext("staff")))
            rests_joined.append(num)
    # Two measures of rest side by side that belong to two rests (a general pause of one measure and
    # the measure after it): nothing in the MusicXML says so, and MuseScore would make one rest of
    # them. render_part.py writes the break into MuseScore's file.
    set_apart = [x for x in single if x - 1 in single]
    for first, length in multi:
        m = part.find("measure[@number='%d']" % first)
        a = m.find("attributes")
        if a is None:
            a = ET.Element("attributes")
            m.insert(0, a)
        ms = sub(a, "measure-style")
        sub(ms, "multiple-rest", str(length))
    # A key change inside a solo cadenza that falls into a rest: the new signature is written where
    # that rest begins, with its double barline, and the rest stays whole.
    keys_moved = []
    for k in sorted(plan_rests.cadenza_keys(ev)) if plan.get("shows_key", True) else []:
        first = next((f for f, length in multi if f < k < f + length), None)
        old = part.find("measure[@number='%d']" % k)
        from_attr = next((a for a in old.findall("attributes") if a.find("key") is not None), None) if old is not None else None
        if first is None or from_attr is None:
            continue
        keys = from_attr.findall("key")
        for key in keys:
            from_attr.remove(key)
        if len(from_attr) == 0:
            old.remove(from_attr)
        home = part.find("measure[@number='%d']" % first)
        to_attr = home.find("attributes")
        for key in to_attr.findall("key"):          # an earlier change moved here already: the later one counts
            to_attr.remove(key)
        at = 1 if len(to_attr) and to_attr[0].tag == "divisions" else 0
        for i, key in enumerate(keys):
            to_attr.insert(at + i, key)
        before_old, before_home = part.find("measure[@number='%d']" % (k - 1)), part.find("measure[@number='%d']" % (first - 1))
        for bl in before_old.findall("barline") if before_old is not None else []:
            if bl.get("location", "right") == "right" and bl.findtext("bar-style") == "light-light":
                before_old.remove(bl)
                if before_home is not None and not any(x.get("location", "right") == "right" for x in before_home.findall("barline")):
                    before_home.append(bl)
        keys_moved.append(dict(measure=k, to=first))
    # text inside a multi-measure rest moves to the first measure of the rest
    over_rests = []
    for first, length in multi:
        home = part.find("measure[@number='%d']" % first)
        at = next(i for i, x in enumerate(home) if x.tag == "note")
        for num in range(first + 1, first + length):
            m = part.find("measure[@number='%d']" % num)
            for d in list(m.findall("direction")):
                text = words_text(d)
                if not text:
                    continue
                m.remove(d)
                for off in d.findall("offset"):
                    d.remove(off)
                home.insert(at, d)
                at += 1
                over_rests.append(dict(text=text, measure=num, rest_start=first, rest_length=length))

    for d in part.iter("direction"):
        d.attrib.pop("staff-words", None)       # (our own mark, as_musescore_shows)
    whole_beams(part)
    for key, attr in (("system_breaks", "new-system"), ("page_breaks", "new-page")):
        for num in plan.get(key, []):
            m = part.find("measure[@number='%d']" % num)
            pr = m.find("print")
            if pr is None:
                pr = ET.Element("print")
                m.insert(0, pr)
            pr.set(attr, "yes")

    # a part made of several staves of a section: no staff is shown for a mark alone
    marks_homed = home_section_marks(part, main_staff, plan.get("top_staff")) if section else None

    # 5. header and part list
    out = ET.Element("score-partwise", version="3.1")
    block = dict(title_block(root), **(plan.get("title_block") or {}))
    title = block.get("title") or ""
    sub(out, "movement-title", title)
    ident = sub(out, "identification")
    composer = root.findtext("identification/creator[@type='composer']") or ""
    sub(ident, "creator", composer, type="composer")
    enc = sub(ident, "encoding")
    sub(enc, "software", "parts-skill make_part.py")
    misc = sub(ident, "miscellaneous")
    sub(misc, "miscellaneous-field", plan["name"], name="partName")
    # MuseScore needs the page size to sort the credits into a title block. Giving it has a side
    # effect: the importer then resets every text font to its own default, which is why
    # render_part.py applies the house style a second time after the import.
    defaults = sub(out, "defaults")
    sc = sub(defaults, "scaling")
    sub(sc, "millimeters", str(STAFF_MM))
    sub(sc, "tenths", "40")
    pg = sub(defaults, "page-layout")
    sub(pg, "page-height", "%.1f" % PAGE_H)
    sub(pg, "page-width", "%.1f" % PAGE_W)
    pm = sub(pg, "page-margins", type="both")
    for tag, v in (("left-margin", MARGIN_LR), ("right-margin", MARGIN_LR), ("top-margin", MARGIN_TOP), ("bottom-margin", MARGIN_BOTTOM)):
        sub(pm, tag, "%.1f" % v)
    # a movement heading ("I") goes under the subtitle, as a second line of it
    subtitle = "\n".join(x for x in (block.get("subtitle"), block.get("movement")) if x)
    composer = block.get("composer") or composer
    # A percussion player's instruments are listed under the part name ("Percussion 2:" and the
    # list). The list is added by render_part.py: a credit of several lines makes MuseScore's
    # import give the whole title block more height.
    part_name = plan["name"] + (":" if pc.get("header") else "")
    size_of = {t[0]: t[4] for t in TITLE_BLOCK}
    title, subtitle = title_lines(title, size_of["title"]), title_lines(subtitle, size_of["subtitle"])
    texts = {"title": title, "subtitle": subtitle, "composer": composer, "part name": part_name}
    for ctype, justify, x, y, size in TITLE_BLOCK:
        if texts[ctype]:
            c = sub(out, "credit", page="1")
            sub(c, "credit-type", ctype)
            sub(c, "credit-words", texts[ctype], justify=justify, valign="top", **{
                "default-x": "%.1f" % (x * TENTHS_PER_INCH), "default-y": "%.1f" % (PAGE_H - y * TENTHS_PER_INCH), "font-size": str(size)})
    pl = sub(out, "part-list")
    sp = copy.deepcopy(root.find("part-list/score-part[@id='%s']" % plan["part_id"]))
    sp.find("part-name").text = plan["name"]
    sp.find("part-name").set("print-object", "no")
    for tag in ("part-abbreviation", "part-name-display", "part-abbreviation-display") + (
            ("score-instrument", "midi-device", "midi-instrument") if perc else ()):
        for el in sp.findall(tag):
            sp.remove(el)
    pl.append(sp)
    # A pitched part printed without key signatures ("key_signature": false for the part in the
    # piece file: the trumpets and timpani of a classical score, where the edition prints them so).
    # Every key becomes C, and the accidentals that came with the notes are taken off: they were
    # written against the old key, and MuseScore writes the ones the notes need in C.
    keys_dropped = []
    if plan.get("key_signature", True) is False and not perc:
        for m in part.findall("measure"):
            for k in m.findall("attributes/key"):
                if k.findtext("fifths") not in (None, "0"):
                    keys_dropped.append(int(m.get("number")))
                for c in list(k):
                    k.remove(c)
                sub(k, "fifths", "0")
        for note in part.iter("note"):
            for acc in note.findall("accidental"):
                if not any(acc.get(a) == "yes" for a in ("cautionary", "editorial", "parentheses", "bracket")):
                    note.remove(acc)
    # A note of the score that is silent but printed at full size (<cue/> with <type size="full">:
    # Finale exports a note so when it is muted). MuseScore's import makes every <cue/> note small, the
    # same as the cues of other instruments, and keeps nothing that tells them apart. The note gets a
    # colour one step from black, which the import keeps on the note and its stem, and polish_mscx in
    # render_part.py makes the chord full size again and takes the colour off (FULL_SIZE_MARK).
    full_size = []
    for mm in part.findall("measure"):
        for note in mm.findall("note"):
            typ = note.find("type")
            if note.find("cue") is not None and typ is not None and typ.get("size") == "full":
                note.set("color", FULL_SIZE_MARK)
                full_size.append(int(mm.get("number")))
    out.append(part)
    own_staves = [plan["part_id"]] + [x for x in list(plan.get("section") or []) + list(plan.get("same_player") or []) if x != plan["part_id"]]
    report = dict(measures=n, first_measure=first_measure, repeat_measures=repeats, staves=staves, section=section, section_marks=marks_homed, plays=len(play), cue_measures=sorted(cue_measures), multirests=multi, bar_rests=single,
                  marks=sorted(set(ev["rehearsal"]) | set(ev["tempo"])
                               | ((set(ev["key"]) - {x["measure"] for x in keys_moved}) | {x["to"] for x in keys_moved} if plan.get("shows_key", True) else set())),
                  letters=sorted(set(ev["rehearsal"]) - ev["inside"]),
                  system_text_added=[dict(measure=a, what=b[1], from_part=c) for a, b, c in added],
                  lines_of_text_for_all=lines_for_all, stems_turned=stems_turned,
                  filling_rests_not_printed=sorted({m for p, m in _FILLERS.get(id(root), (None, []))[1] if p in own_staves}),
                  dynamics_in_brackets_left_out=sorted((x for pid in own_staves for x in alternatives(root, pid)), key=lambda x: x["measure"]),
                  players_marks=[{k: v for k, v in x.items() if k not in ("part_id", "name")} for pid in own_staves for x in split_marks(root, pid)],
                  words_of_a_resting_instrument=words_of_a_resting_instrument(root, plan["part_id"]),
                  footnote_signs_left_out=[[m, sign] for pid, m, sign in footnote_signs(root) if pid in own_staves],
                  doubled_slurs_removed=[m for pid, m in slurs_twice(root) if pid in own_staves],
                  doubled_dynamics_removed=sorted(doubled + [m for pid, m, _ in said_twice(root) if pid in own_staves]), rests_joined_into_bar_rests=joined, rests_set_apart=set_apart,
                  text_removed=removed, words_added=words_added, dynamics_added=dynamics_added, player=player,
                  marks_after_last_note_moved=after_last_note, marks_shifted=shifted,
                  playback_notes_left_out=playback_left_out(root, plan["part_id"]),
                  hairpins_from_the_middle=from_the_middle,
                  hairpins_shifted=hairpins_shifted, hairpins_not_shifted=hairpins_not_shifted,
                  arpeggios_through=arpeggios_joined, arpeggios_not_through=arpeggios_not_joined,
                  clefs_timed=clefs_timed, clefs_not_timed=clefs_not_timed, clefs_added=clefs_added, clefs_not_added=clefs_not_added,
                  tuplets_joined=score_shape.joined_tuplets(root, plan["part_id"]),
                  grace_notes_after_left_out=graces_left_out, grace_notes_after_not_found=graces_not_found,
                  fermata_rests=held_rests, lines_ended_before_a_rest=lines_ended,
                  orphan_line_ends_removed=lines_tidied[0], unpaired_lines_ended=lines_tidied[1], clefs_already_in_force_dropped=clefs_dropped, clefs_moved_to_entrance=clefs_moved, key_signatures_dropped=keys_dropped, cue_ties_cut=sorted(set(ties_cut)), long_measures_of_rest_shortened=shortened,
                  text_over_rests=over_rests, rests_split_for_text=sorted(split), keys_moved=keys_moved,
                  text_for_all=said_to_all, movement_heading=bool(block.get("movement") and block.get("subtitle")),
                  brackets_from_lines=brackets, chords_split_between_staves=chords_split, chords_across_staves_left=chords_left,
                  dynamics_moved_between_staves=dynamics_moved, tacet_from=plan.get("tacet_from"), harp_pedals=plan.get("harp_pedals"),
                  dynamics_moved_to_entrance=dynamics_to_entrance, dynamics_over_rests=dynamics_over_rests, rolls_in_cues=rolls_cued, silent_full_size_notes=sorted(set(full_size)),
                  percussion=None if not perc else dict(sections=staff_sections, names=names_printed, changes=changes_printed,
                                                        names_removed=names_removed, header=pc.get("header"),
                                                        header_lines=wrap_names(pc["header"], title) if pc.get("header") else []))
    return out, report


def same_words(a, b):
    """Whether two lines say the same: a notation program writes one title twice, once with a
    curved apostrophe and once with a straight one, or in capitals, or with other spaces."""
    def plain(t):
        t = unicodedata.normalize("NFKC", t or "")
        t = re.sub("[\u2018\u2019\u201b\u02bc\u00b4`]", "'", t)
        t = re.sub("[\u201c\u201d\u201e\u00ab\u00bb]", '"', t)
        t = re.sub("[\u2010-\u2015\u2212]", "-", t)
        return " ".join(t.split()).casefold()
    return plain(a) == plain(b)


# lines on the first page that speak of the score and not of the music: no part prints them
ABOUT_THE_SCORE = re.compile(r"(?:(?:full|transposed|transposing|concert|concert pitch|study|miniature|condensed|short|conductor['\u2019]?s?)\s+)?score(?:\s+in\s+c)?"
                             r"|c[ -]score|partitur|partitura|partition|\u603b\u8c31|\u7e3d\u8b5c", re.I)

RIGHTS = re.compile(r"\u00a9|\bCC(?:0|[ -]BY)\b|creative commons|public domain|copyright|\(c\)\s*\d{4}|all rights reserved", re.I)     # (a licence is no line under the title)


ACCENTS = ("sf", "sfz", "sffz", "sfp", "sfpp", "sfzp", "fz", "fp", "rf", "rfz")      # dynamics that say how one note is struck


def dynamics_out_of_rests(part, play):
    """A dynamic that the score has in a measure of rest with more rest after it. Nobody plays there, and in
    the part it would stand under a multi-measure rest and cut it in two (or under a cue, as if it were the
    cue's). It is what the player needs at his next entrance: it goes to its first note, where that measure
    has no dynamic of its own, and is left out where it has one, where he does not come in again, and
    where it is an accent ("sf"), which belongs to a note and not to a level.
    Words that belong to it ("sempre pp") stay as they are, and so does a dynamic in the first measure of
    the rest: a hairpin before it may lead there. Returns [[measure, the mark, the measure it went
    to or None], ...]."""
    out = []
    for m in reversed(part.findall("measure")):         # (the last one before an entrance is the one that holds)
        num = int(m.get("number"))
        if num in play or num - 1 in play:
            continue
        later = min((x for x in play if x > num), default=None)
        for d in reversed([d for d in m.findall("direction") if d.find("direction-type/dynamics") is not None and not words_text(d)]):
            m.remove(d)
            mark = " ".join(x.tag for x in d.iterfind("direction-type/dynamics/*"))
            to = part.find("measure[@number='%d']" % later) if later is not None else None
            if to is None or mark in ACCENTS or to.find("direction/direction-type/dynamics") is not None or to.find("note/notations/dynamics") is not None:
                out.append([num, mark, None])
                continue
            for off in d.findall("offset"):
                d.remove(off)
            notes = [x for x in to if x.tag == "note" and x.find("rest") is None]
            first = next((x for x in notes if (x.findtext("staff") or "1") == (d.findtext("staff") or "1")), notes[0])
            to.insert(list(to).index(first), d)
            out.append([num, mark, later])
    return out[::-1]


def title_block(root):
    """What the first page of the score says the piece is called: dict(title, subtitle, movement,
    composer), empty strings where it says nothing.

    A notation program does not always export the title as the title. Finale writes the text
    blocks of the first page as credits, some with a type (subtitle, composer) and the title
    itself often without; <movement-title> may hold the number of the movement ("I") while the
    name of the work stands in a credit. So: a credit of type "title" if there is one; otherwise
    the untyped credits near the top of the first page that are at least as large as the subtitle
    (that leaves out "Score", "Transposed Score" and footnotes), the highest one being the title
    and one below the subtitle the movement heading; <work-title> and <movement-title> fill
    what is still empty.
    """
    # (a page number, or the wildcard a program leaves for it, "\\$PageNum\\" in Sibelius 26, is no line of the title block)
    furniture = lambda c: re.fullmatch(r"\s*(\\\$\w+\\|\W*\d+\W*)\s*", "".join(w.text or "" for w in c.findall("credit-words")))
    credits = [c for c in root.findall("credit") if c.get("page", "1") == "1" and c.find("credit-words") is not None
               and not (furniture(c) and not c.findtext("credit-type"))]
    # the lines of a credit stay lines ("Hank Levy" / "Arr. ..."), the spaces within a line single
    words = lambda c: "\n".join(" ".join(l.split()) for l in "".join(w.text or "" for w in c.findall("credit-words")).split("\n") if l.strip())
    credits = [c for c in credits if not ABOUT_THE_SCORE.fullmatch(words(c).strip(" ()[].")) and not RIGHTS.search(words(c))]
    size = lambda c: float(c.find("credit-words").get("font-size") or 0)
    height = lambda c: float(c.find("credit-words").get("default-y") or 0)
    page_h = float(root.findtext("defaults/page-layout/page-height") or 0)
    mm, tenths = float(root.findtext("defaults/scaling/millimeters") or 7), float(root.findtext("defaults/scaling/tenths") or 40)
    line = lambda c: size(c) * 0.3528 * tenths / mm       # the height of a line of that credit, in tenths

    def typed(t):
        """The first credit of a type; and with it the pieces a program cut off the same line (a
        raised letter is written as a credit of its own, at the same place: "N" and "o" and ".")."""
        same = [c for c in credits if c.findtext("credit-type") == t]
        if not same:
            return ""
        first, text = same[0], words(same[0])
        for c in same[1:]:
            w = c.find("credit-words")
            if w.get("default-x") == first.find("credit-words").get("default-x") and abs(height(c) - height(first)) < 0.8 * line(first) \
                    and len(words(c)) <= 2 and "\n" not in text:
                text += words(c)
        return text
    title, subtitle = typed("title"), typed("subtitle")
    work, mvt = root.findtext("work/work-title") or "", root.findtext("movement-title") or ""
    flow = typed("flow title")                  # Dorico: the heading of the movement on its first page
    heads = [c for c in root.findall("credit") if c.findtext("credit-type") == "title" and c.find("credit-words") is not None]
    if work and title != work and title.startswith(work) and len({c.get("page", "1") for c in heads}) > 1:
        # the "title" of every page is the running head ("Work - I"): the title is the work's
        title = work
    on_page = typed("composer")                 # the page's lines win over the one line of <creator>
    composer = on_page if "\n" in on_page else root.findtext("identification/creator[@type='composer']") or on_page
    sub_credit = next((c for c in credits if c.findtext("credit-type") == "subtitle"), None)
    loose = [c for c in credits if not c.findtext("credit-type") and words(c) and (not page_h or height(c) > 0.8 * page_h)]
    # a line at the right edge is the composer's name (Dorico gives it no type), one at the left edge the
    # lyricist's: beside the lines in the middle of the page, neither is a title
    side = lambda c: c.find("credit-words").get("justify")
    if any(side(c) == "center" for c in loose) or title:
        right = [words(c) for c in sorted(loose, key=height, reverse=True) if side(c) == "right"]
        composer = composer or (right[0] if right else "")
        loose = [c for c in loose if side(c) not in ("left", "right")]
    least = size(sub_credit) if sub_credit is not None else 0.7 * max([size(c) for c in loose] or [0])
    loose = sorted((c for c in loose if size(c) >= least), key=height, reverse=True)
    movement = ""
    if not loose and sub_credit is None and not subtitle:
        # Sibelius 26 gives the lines of the title block heights that are not counted from the
        # foot of the page (the title 169 on a page 2031 high), so none of them is "near the top".
        # Their order still holds: of the centred lines that share the title's place across the
        # page, the one under the title is the line under the title.
        centred = [c for c in credits if not c.findtext("credit-type") and words(c) and c.find("credit-words").get("justify") == "center"]
        head = next((c for c in centred if words(c) == (title or work)), None) or (max(centred, key=size) if centred else None)
        if head is not None:
            under = [c for c in centred if c is not head and height(c) < height(head)
                     and c.find("credit-words").get("default-x") == head.find("credit-words").get("default-x")]
            if under:
                subtitle = words(max(under, key=height))
            title = title or words(head)
    if not title and loose:
        title = words(loose.pop(0))
    for c in loose:                             # a large line under the subtitle: the heading of the movement
        if not same_words(words(c), title) and (sub_credit is None or height(c) < height(sub_credit)):
            movement = words(c)
            break
    title = title or work or mvt
    if re.fullmatch(r"(?:Flow|Partie|Flusso|Flujo|Fluxo|Flux|\u4e50\u6d41|\u6d41)\s*\d+", flow):
        flow = ""                               # (the name Dorico gives a flow nobody has named)
    if re.fullmatch(r"Flow\s*\d+", mvt):
        mvt = ""
    if re.fullmatch(r"(?:Untitled Project|Untitled score|\u65e0\u6807\u9898\u9879\u76ee)\s*\d*", work, re.I) and title:
        work = ""
    if not movement and flow and not same_words(flow, title):
        movement = flow
    if not movement and mvt and not same_words(mvt, title) and work:
        movement = mvt
    # (a line that says the title again is not printed under it)
    subtitle = "" if same_words(subtitle, title) else subtitle
    movement = "" if same_words(movement, title) or same_words(movement, subtitle) else movement
    return dict(title=title, subtitle=subtitle, movement=movement, composer=composer)


def file_name(name):
    """The folder and file name of a part, from its printed name: letters and digits of any
    language, a flat sign as "b", a sharp sign as "sharp", everything else as "_" ("Clarinet in Bb 1"
    -> "Clarinet_in_Bb_1", "C, G Timpani" -> "C_G_Timpani"). Every script names the files of a
    part with this."""
    name = name.replace("\u266d", "b").replace("\u266f", " sharp")
    return re.sub(r"[^\w]+", "_", name, flags=re.UNICODE).strip("_") or "part"


def form_of(root):
    """The repeats and jumps of the score, read from every staff (a mark stands where one staff has it):
        start    measures that begin with a repeat barline
        end      {measure: times}: measures that end with one (times: how often the section is played)
        endings  [[numbers, first measure, last measure]]: the brackets of first and second endings
        segno, coda, fine    the measure of the sign, of the coda's beginning, of "Fine" (or None)
        tocoda   the measure after which "To Coda" leaves for the coda (or None)
        back     [measure, "ds" or "dc", "coda" or "fine" or None]: "D.S. al Coda", "D.C. al Fine"... (or None)
    From the <sound> of a direction where the file has it, otherwise from the signs and the words."""
    start, end, brackets, open_at = set(), {}, {}, {}
    found = dict(segno=None, coda=None, tocoda=None, fine=None)
    back, signs = None, []
    for p in root.findall("part"):
        for m in p.findall("measure"):
            num = int(m.get("number"))
            for bl in m.findall("barline"):
                for r in bl.findall("repeat"):
                    if r.get("direction") == "forward":
                        # (inside a measure, before an upbeat: the section begins with the next measure)
                        start.add(num + 1 if bl.get("location") == "middle" else num)
                    else:
                        end[num] = max(end.get(num, 2), int(r.get("times") or 2))
                for e in bl.findall("ending"):
                    numbers = tuple(int(x) for x in re.findall(r"\d+", e.get("number") or ""))
                    if not numbers:
                        continue
                    if e.get("type") == "start":
                        open_at[(p.get("id"), numbers)] = num
                    else:
                        first = open_at.pop((p.get("id"), numbers), num)
                        brackets[(numbers, first)] = max(brackets.get((numbers, first), first), num)
            for d in list(m.findall("direction")) + [m]:
                for snd in d.findall("sound"):
                    for key in ("segno", "coda", "tocoda", "fine"):
                        if snd.get(key) and found[key] is None:
                            found[key] = num
                    if snd.get("dalsegno") and back is None:
                        back = [num, "ds", None]
                    if snd.get("dacapo") == "yes" and back is None:
                        back = [num, "dc", None]
                if d is m:
                    continue
                t = " ".join(words_text(d).split()).lower()
                al = "coda" if "coda" in t else "fine" if "fine" in t else None
                if d.find("direction-type/segno") is not None and found["segno"] is None:
                    found["segno"] = num
                if d.find("direction-type/coda") is not None:
                    signs.append(num)
                if re.match(r"^\W*(d\.?\s?s\b\.?|dal segno)", t):
                    back = [num, "ds", al] if back is None or back[0] == num else back
                elif re.match(r"^\W*(d\.?\s?c\b\.?|da capo)", t):
                    back = [num, "dc", al] if back is None or back[0] == num else back
                elif re.match(r"^\W*to coda", t):
                    found["tocoda"] = num if found["tocoda"] is None else found["tocoda"]
                elif re.match(r"^\W*fine\b", t):
                    found["fine"] = num if found["fine"] is None else found["fine"]
                elif re.match(r"^\W*coda\b", t):
                    found["coda"] = num if found["coda"] is None else found["coda"]
    # coda signs without words or sound: the first is where the music leaves, the last where the coda begins
    signs = sorted(set(signs))
    if found["coda"] is None and signs:
        later = [x for x in signs if found["tocoda"] is None or x > found["tocoda"]]
        if found["tocoda"] is None and len(signs) > 1:
            found["tocoda"], found["coda"] = signs[0], signs[-1]
        elif found["tocoda"] is not None and later:
            found["coda"] = later[-1]
    if back and back[2] is None:            # "D.S." alone: to the coda if there is one to go to, else to "Fine"
        back[2] = "coda" if found["tocoda"] is not None and found["coda"] is not None else "fine" if found["fine"] is not None else None
    endings = sorted([list(numbers), first, last] for (numbers, first), last in brackets.items())
    return dict(start=sorted(start), end={str(k): v for k, v in sorted(end.items())}, endings=endings, back=back, **found)


def structure_of(root):
    """Structural events straight from a parsed score (the marks a part is laid out by).
    fermata: the measures in which any staff has a fermata, over a note, a rest or the barline
    (for the survey; what a part does with a fermata goes by its own staff).
    repeat: the measures that begin after a repeat barline or with one, and those where a first
    or second ending begins or the measure after one ends.
    pause: [(first, last)], the general pauses: from a measure marked "G.P." as far as no staff
    has a note."""
    names = {" ".join((sp.findtext("part-name") or "").split()).lower() for sp in root.iter("score-part")} - {""}
    rehearsal, tempo, other, key, fermata, repeat, marked, jump = {}, {}, {}, set(), set(), set(), set(), set()
    inside = set()                              # the letters that stand over a beat inside their measure, not at its barline
    first, n = measure_numbers(root)
    for p in root.findall("part"):
        ms = p.findall("measure")
        for m in ms:
            num = int(m.get("number"))
            for a in m.findall("attributes"):
                if a.find("key") is not None and num > 1:
                    key.add(num)
            if m.find("note/notations/fermata") is not None or m.find("barline/fermata") is not None:
                fermata.add(num)
            for bl in m.findall("barline"):
                right = bl.get("location", "right") == "right"
                for r in bl.findall("repeat"):
                    repeat.add(num + 1 if r.get("direction") == "backward" else num)
                for e in bl.findall("ending"):
                    repeat.add(num if e.get("type") == "start" else num + 1 if right else num)
            for d in m.findall("direction"):
                for r in d.iter("rehearsal"):
                    if (r.text or "").strip():
                        rehearsal[num] = r.text.strip()
                        (inside.add if onset_of(m, d) + int(d.findtext("offset") or 0) > 0 else inside.discard)(num)
                words = [w for w in d.iter("words") if (w.text or "").strip()]
                text = words_text(d)
                if GP_WORDS.match(text):
                    marked.add(num)
                elif is_navigation(d):
                    jump.add(num)
                elif is_instrument_change(text) and d.find(".//metronome") is None:
                    pass
                elif d.get("staff-words") == "yes" and d.find(".//metronome") is None:
                    pass                                    # bold words of one staff (as_musescore_shows): the other parts do not have them
                elif d.find(".//metronome") is None and " ".join(text.split()).lower() in names:
                    pass                                    # the name of a staff (a role over its singer)
                elif (any(w.get("font-weight") == "bold" for w in words) or d.find(".//metronome") is not None):
                    if len(text) >= len(tempo.get(num, "")):
                        tempo[num] = text
                elif re.match(r"^(a tempo|tempo primo)\b", text, re.I):
                    other[num] = text
    repeat = {x for x in repeat if 1 < x <= n}
    # a general pause: from the measure marked "G.P." as far as nobody plays
    pause, sounding = [], sounding_measures(root) if marked else set()
    for a in sorted(marked):
        if pause and a <= pause[-1][1]:
            continue
        b = a
        while b + 1 <= n and b + 1 not in sounding:
            b += 1
        pause.append((a, b))
    # time: where the time signature changes; irregular: a measure longer or shorter than its time
    # signature (a cadenza bar, or a rounding in an exported tuplet). MuseScore ends a
    # multi-measure rest at both, and after an irregular measure.
    lengths = measure_lengths(root)
    sig_at = {k: s for k, (_, s) in lengths.items()}
    time = {k for k in sig_at if k > max(first, 1) and k - 1 in sig_at and sig_at[k] != sig_at[k - 1]}
    irregular = {k for k, (got, s) in lengths.items() if s is not None and got and got != s}
    # a measure the score does not count, and a place where its numbers jump (score_shape): no rest runs over it
    names = score_shape.labels(root)
    irregular |= {k for k, x in names.items() if not x.isdigit()}
    renumbered = {k for k, x in names.items() if x.isdigit() and names.get(k - 1, "").isdigit() and int(x) != int(names[k - 1]) + 1}
    # order: the measures as they are played, repeats and jumps followed (plan_rests.performance_order)
    form = form_of(root)
    return dict(measures=n, first=first, rehearsal=rehearsal, tempo=tempo, key=key, other=other, fermata=fermata, repeat=repeat,
                pause=pause, time=time, irregular=irregular, renumbered=renumbered, inside=inside, jump=jump, form=form,
                order=plan_rests.performance_order(form, first, n))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    plan = json.load(open(sys.argv[2], encoding="utf-8"))
    tree, report = make_part(sys.argv[1], plan)
    ET.indent(tree)
    with open(sys.argv[3], "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n'
                b'<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n')
        f.write(ET.tostring(tree, encoding="utf-8"))
    print(json.dumps(report, ensure_ascii=False))
