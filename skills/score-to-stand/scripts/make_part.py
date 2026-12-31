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
from fractions import Fraction
import copy
import json
import math
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_rests

STEP = dict(C=0, D=1, E=2, F=3, G=4, A=5, B=6)
STEP_NAME = "CDEFGAB"
SEMI = [0, 2, 4, 5, 7, 9, 11]
TEMPO_WORDS = re.compile(r"\b(rit|rall|accel|a tempo|tempo|mosso|lento|allarg|string|ritard|rubato|tenuto)", re.I)
# words that change the tempo as they go, alone or with "poco", "molto" and the like around them
DIVIDES = re.compile(r"^(?:div\.?|divisi|divis[ée]s?|unis\.?|unisono|unisoni|non div\.?|geteilt|get\.)(?:\s|$)", re.I)      # what divides a section, or joins it again
TEMPO_CHANGE = re.compile(r"^(?:(?:poco|molto|un|più|piu|meno|sempre|e|ed|gradual(?:ly)?|slight(?:ly)?|big|long|slow|steady)\s+)*(?:rit(?:\.|ard(?:\.|ando)?|enuto)?|rall(?:\.|entando)?|accel(?:\.|erando)?|"
                          r"string(?:\.|endo)?|allarg(?:\.|ando)?)(?:\s+(?:poco a poco|molto|un poco|assai|e dim\.?|e cresc\.?))*$", re.I)
GP_WORDS = re.compile(r"^G\.\s?P\.$")       # the mark of a general pause
# Where the music goes next: every player needs these, wherever the score writes them.
NAV_WORDS = re.compile(r"^\W*(D\.\s?S\.|D\.\s?C\.|dal segno|da capo|to coda|fine\b|coda\b)", re.I)
# A change of instrument ("Clarinet in B♭", "muta in Picc.", "to Flute"), often bold or italic like
# a tempo mark: it belongs to its own staff. Instrument names are capitalized; "piano" is a dynamic.
INSTRUMENT_WORDS = re.compile(r"\b(Piccolo|Picc\.|Flute|Fl\.|Alto Flute|Oboe|English Horn|Cor anglais|Clarinet|Cl\.|Bass Clarinet|"
                              r"Bassoon|Contrabassoon|Saxophone|Sax\.?|Horn|Trumpet|Tpt\.|Cornet|Flugelhorn|Trombone|Tuba|Euphonium|"
                              r"Timpani|Glockenspiel|Xylophone|Vibraphone|Marimba|Celesta|Harp|Piano|Organ|Guitar|Mandolin|Banjo|"
                              r"Violin|Viola|Cello|Violoncello|Double Bass|Contrabass)\b")


def is_navigation(d):
    """A segno or coda sign, or "D.S.", "D.C.", "To Coda", "Fine", "Coda"."""
    if d.find("direction-type/segno") is not None or d.find("direction-type/coda") is not None:
        return True
    return bool(NAV_WORDS.match(words_text(d)))


def is_instrument_change(text):
    """Words that name an instrument to change to: "muta in B♭", "to Flute", "Clarinet in B♭"."""
    t = " ".join((text or "").split())
    return bool(re.match(r"^(muta|change to|to)\b", t, re.I) and len(t.split()) <= 6) or bool(INSTRUMENT_WORDS.search(t) and len(t.split()) <= 5)
# Page geometry of the house style, in MusicXML tenths (40 tenths = one staff = 7.23 mm)
STAFF_MM = 7.23
TENTHS_PER_INCH = 25.4 / STAFF_MM * 40
PAGE_W, PAGE_H = 10 * TENTHS_PER_INCH, 13 * TENTHS_PER_INCH
MARGIN_LR, MARGIN_TOP, MARGIN_BOTTOM = 0.5 * TENTHS_PER_INCH, 0.35 * TENTHS_PER_INCH, 0.4 * TENTHS_PER_INCH
# title block: (credit type, justify, x in inches from the left edge, y in inches from the top edge, size)
TITLE_BLOCK = (("title", "center", 5.0, 0.40, 36), ("subtitle", "center", 5.0, 0.95, 24),
               ("composer", "right", 9.5, 1.15, 18), ("part name", "left", 0.5, 0.50, 18))
TEMPO_SIZE = "15.4"
CUE_LABEL_SIZE = "14"

POSITION_ATTRS = ("default-x", "default-y", "relative-x", "relative-y", "font-size", "font-family", "halign", "valign")


# ---------------------------------------------------------------- small helpers

def transposition(part):
    """(diatonic, chromatic) written -> sounding, from the part's first <transpose>."""
    for a in part.iter("attributes"):
        t = a.find("transpose")
        if t is not None:
            oc = int(t.findtext("octave-change") or 0)
            return int(t.findtext("diatonic") or 0) + 7 * oc, int(t.findtext("chromatic") or 0) + 12 * oc
    return 0, 0


def divisions(part):
    return int(next(part.iter("divisions")).text)


def measure_numbers(root):
    """(first, last): the numbers of the first and the last measure. The scripts count measures by
    their numbers, so these must be whole numbers in order, the same in every part, beginning with
    0 (a pickup, as Finale and MuseScore number it) or 1. Anything else stops here, with the place."""
    first = last = None
    for p in root.findall("part"):
        nums = [m.get("number") or "" for m in p.findall("measure")]
        bad = next((k for k, x in enumerate(nums) if not x.isdigit() or int(x) != int(nums[0] if nums[0].isdigit() else -9) + k), None)
        if not nums or bad is not None or int(nums[0]) not in (0, 1):
            where = "measure %d of part %s is numbered \"%s\"" % (bad + 1, p.get("id"), nums[bad]) if nums and bad is not None else \
                    "the first measure of part %s is numbered \"%s\"" % (p.get("id"), nums[0] if nums else "")
            again = nums and bad is not None and nums[bad].isdigit() and int(nums[bad]) in (0, 1)
            raise SystemExit("measure numbers: the scripts need whole numbers in order from 0 or 1 in every part; %s%s" % (where,
                             ". The numbers start again there: the file holds several movements. Parts are made movement by movement: "
                             "run split_movements.py on the file (it also says whether the movements run on, which is the composer's "
                             "exception), then survey each movement by itself" if again else ""))
        if first is None:
            first, last = int(nums[0]), int(nums[-1])
        elif (first, last) != (int(nums[0]), int(nums[-1])):
            raise SystemExit("measure numbers: part %s runs from %s to %s, the first part from %d to %d" % (p.get("id"), nums[0], nums[-1], first, last))
    return first, last


def measure_lengths(root):
    """{measure: (length, signature)} in quarters (Fraction): how long the longest staff of the
    measure is, and what its time signature says. A pickup (implicit="yes") is left out."""
    from fractions import Fraction
    out = {}
    for p in root.findall("part"):
        div, sig = 1, None
        for m in p.findall("measure"):
            t = top = Fraction(0)
            for e in m:
                if e.tag == "attributes":
                    if e.findtext("divisions"):
                        div = int(e.findtext("divisions"))
                    tm = e.find("time")
                    if tm is not None and tm.findtext("beats") and tm.findtext("beat-type"):
                        try:
                            sig = sum(Fraction(int(b), 1) for b in tm.findtext("beats").split("+")) * 4 / int(tm.findtext("beat-type"))
                        except ValueError:
                            sig = None
                elif e.tag == "note" and e.find("chord") is None and e.find("grace") is None:
                    t += Fraction(int(e.findtext("duration") or 0), div)
                elif e.tag == "backup":
                    t -= Fraction(int(e.findtext("duration")), div)
                elif e.tag == "forward":
                    t += Fraction(int(e.findtext("duration")), div)
                top = max(top, t)
            if m.get("implicit") == "yes":
                continue
            num = int(m.get("number"))
            was = out.get(num, (Fraction(0), sig))
            out[num] = (max(was[0], top), sig)
    return out


def move_pitch(step, alter, octave, dia, chrom):
    """Move a pitch by `dia` diatonic steps and `chrom` semitones, keeping the spelling logic."""
    idx = STEP[step] + 7 * octave + dia
    new_oct, new_step = divmod(idx, 7)
    midi = 12 * octave + SEMI[STEP[step]] + alter + chrom
    return STEP_NAME[new_step], midi - (12 * new_oct + SEMI[new_step]), new_oct


def words_text(direction):
    return " ".join(" ".join((w.text or "").split()) for w in direction.iter("words")).strip()


def mark_text(direction):
    """Its words, or else the names of its dynamics ("f", "mp"): how the piece file names a mark."""
    return words_text(direction) or dynamics_text(direction)


def dynamics_text(direction):
    return " ".join(x.tag if x.tag != "other-dynamics" else (x.text or "").strip() for dyn in direction.iter("dynamics") for x in dyn)


def direction_key(d):
    """What a direction is, for telling whether the part already has it."""
    r = d.find(".//rehearsal")
    if r is not None:
        return ("rehearsal", (r.text or "").strip())
    for sign in ("segno", "coda"):
        if d.find("direction-type/" + sign) is not None:
            return (sign, words_text(d))
    text = words_text(d)
    metro = d.find(".//metronome")
    if metro is not None:
        text += " %s=%s" % (metro.findtext("beat-unit"), metro.findtext("per-minute"))
    return ("text", text)


_FILE_CUES = {}             # id(root) -> (root, hidden_cues(root)), read before normalize takes the notes out


def read_score(path):
    """The score's MusicXML, with what some programs write differently made the same (normalize).
    The cue notes the file holds for its parts are remembered first (file_cues). A staff the
    score never prints is left out (drop_hidden_staves; hidden_staves says which)."""
    root = ET.parse(path).getroot()
    _HIDDEN[id(root)] = (root, drop_hidden_staves(root))
    one_divisions(root)
    joined = join_split_measures(root)
    cues = hidden_cues(root)
    drop_cue_clefs(root, cues)
    normalize(root)
    keys_said_twice(root)
    _FOOTNOTE_SIGNS[id(root)] = (root, signs_without_a_footnote(root))
    _SLURS_TWICE[id(root)] = (root, one_slur_at_a_time(root))
    left_out, twice = one_dynamic_at_a_time(root)
    _ALTERNATIVES[id(root)], _SAID_TWICE[id(root)] = (root, left_out), (root, twice)
    as_musescore_shows(root)
    _SPLIT[id(root)] = (root, split_staff_marks(root))
    _FILE_CUES[id(root)] = (root, cues)
    _PLAYBACK[id(root)] = (root, drop_playback_notes(root))
    _JOINED[id(root)] = (root, joined)
    return root


_FILLERS = {}               # id(root) -> (root, [(part id, measure)]): the filling rests under notes that rests_where_shown took off the page
_ALTERNATIVES = {}          # id(root) -> (root, [dict(part_id, measure, text, beside)]): the dynamics one_dynamic_at_a_time left out
_FOOTNOTE_SIGNS = {}        # id(root) -> (root, [(part_id, measure, sign)]): the signs signs_without_a_footnote took out
_SLURS_TWICE = {}           # id(root) -> (root, [(part_id, measure)]): where one_slur_at_a_time took a second slur over the same notes out
_SAID_TWICE = {}            # id(root) -> (root, [(part_id, measure, dynamic)]): the ones it left out because the same one stands beside them
_SPLIT = {}                 # id(root) -> (root, [dict(part_id, measure, text, what, ...)]): what split_staff_marks did
_PLAYBACK = {}              # id(root) -> (root, {part id: [measures]}): the notes for playback only that were left out
_JOINED = {}                # id(root) -> (root, [measures]): the measures a file wrote in two halves, made one again


def keys_said_twice(root):
    """A key signature that says again what is in force (a transcription entered it a second time, on
    some staves only) prints nothing and changes nothing. Read as a change of key it divided the
    rests of every part there. It is taken out."""
    for part in root.findall("part"):
        have = {}
        for m in part.findall("measure"):
            for a in m.findall("attributes"):
                if a.find("transpose") is not None:
                    have = {}
                for k in a.findall("key"):
                    what = [(x.tag, (x.text or "").strip()) for x in k if x.tag != "mode"]
                    if what and have.get(k.get("number")) == what:
                        a.remove(k)
                    elif k.get("number") is None:
                        have = {None: what}
                    else:
                        have.pop(None, None)
                        have[k.get("number")] = what
                if len(a) == 0:
                    m.remove(a)


def measures_joined(root):
    """The measures the file wrote as two (cut by a barline inside them) that read_score made one again."""
    kept = _JOINED.get(id(root))
    return list(kept[1]) if kept else []


def playback_left_out(root, part_id):
    """The measures of a staff where notes without heads, taken as notes for playback, were left out."""
    kept = _PLAYBACK.get(id(root))
    return list(kept[1].get(part_id, [])) if kept else []


def drop_playback_notes(root):
    """A note without a head that sounds while another voice of its staff has a note with a head
    is a note for playback only: the score has it so that an ornament or a second instrument is
    heard, with its stem hidden, and MusicXML has no word for a hidden stem (MuseScore 4.7 writes
    the stem as if it were printed). In a part it would stand as a stem with no head beside the
    real note. Such notes are taken out; their time stays (a forward). A note without head that
    stands alone at its moment is left: that is notation (the invisible end of a fall), and so is
    one that carries a slur, tie or glissando. (The end of a trill's wavy line on such a note is
    given to the real note at that moment.) Where the notes with heads of a later voice stand
    exactly where the notes taken out stood and that voice has nothing else, they take their
    place, so that one voice is left (a drum with its rests). Returns {part id: [measures]}."""
    headless = lambda n: (n.findtext("notehead") or "").strip() == "none" and n.find("rest") is None

    def only_trill_line(n):
        """Whether the note carries nothing but, at most, an end of a trill's wavy line."""
        nt = n.find("notations")
        if n.find("tie") is not None:
            return False
        return nt is None or all(x.tag == "ornaments" and all(y.tag == "wavy-line" for y in x) for x in nt)

    out = {}
    for part in root.findall("part"):
        for m in part.findall("measure"):
            if not any(headless(n) for n in m.findall("note")):
                continue
            events, t = [], 0
            for x in m:
                if x.tag == "note":
                    if x.find("grace") is not None:
                        continue
                    d = int(x.findtext("duration") or 0)
                    if x.find("chord") is not None and events:
                        events[-1][4].append(x)
                        continue
                    events.append((t, d, x.findtext("voice") or "1", x.findtext("staff") or "1", [x]))
                    t += d
                elif x.tag == "backup":
                    t -= int(x.findtext("duration"))
                elif x.tag == "forward":
                    t += int(x.findtext("duration"))
            real = [(on, on + d, v, st) for on, d, v, st, g in events
                    if d and g[0].find("rest") is None and g[0].get("print-object") != "no" and not all(headless(n) for n in g)]
            gone = []
            for on, d, v, st, g in events:
                if d and all(headless(n) for n in g) and all(only_trill_line(n) for n in g) \
                        and any(a < on + d and on < b and st2 == st and v2 != v for a, b, v2, st2 in real):
                    gone.append((on, d, v, st, g))
                    # the line of a trill that begins or ends on such a note belongs to the real note there
                    home = next((g2[0] for on2, d2, v2, st2, g2 in events if on2 == on and st2 == st and v2 != v
                                 and g2[0].find("rest") is None and not headless(g2[0])), None)
                    for n in g:
                        for w in n.findall("notations/ornaments/wavy-line"):
                            if home is not None:
                                nt = home.find("notations")
                                if nt is None:
                                    nt = ET.Element("notations")
                                    later = [i for i, y in enumerate(home) if y.tag in ("lyric", "play", "listen")]
                                    home.insert(later[0] if later else len(home), nt)
                                orn = nt.find("ornaments")
                                if orn is None:
                                    orn = sub(nt, "ornaments")
                                orn.append(copy.deepcopy(w))
            if not gone:
                continue
            # the voice that has nothing but notes standing where the notes taken out stood: it takes their place
            taken = {id(g[0]) for on, d, v, st, g in gone}
            moved = {}
            for v2 in sorted({v for on, d, v, st, g in events}):
                mine = [e for e in events if e[2] == v2 and e[4][0].get("print-object") != "no"]
                if not mine or any(e[4][0].find("rest") is not None or id(e[4][0]) in taken for e in mine):
                    continue
                slots = {(on, d, st): (v, g) for on, d, v, st, g in gone if v < v2}
                if all((e[0], e[1], e[3]) in slots for e in mine):
                    for e in mine:
                        moved[id(slots[(e[0], e[1], e[3])][1][0])] = (slots[(e[0], e[1], e[3])][0], e[4])
                    break
            for on, d, v, st, g in gone:
                at = list(m).index(g[0])
                for n in g:
                    m.remove(n)
                if id(g[0]) in moved:
                    voice, notes = moved[id(g[0])]
                    first = list(m).index(notes[0])
                    f = ET.Element("forward")
                    sub(f, "duration", str(d))
                    m.insert(first, f)
                    for n in notes:
                        m.remove(n)
                    at = at if at <= first else at + 1 - len(notes)
                    for k, n in enumerate(notes):
                        if n.find("voice") is not None:
                            n.find("voice").text = voice
                        m.insert(at + k, n)
                else:
                    f = ET.Element("forward")
                    sub(f, "duration", str(d))
                    sub(f, "voice", v)
                    m.insert(at, f)
            # a voice of which nothing is left: its backup and its forwards go
            kids = list(m)
            i = 0
            while i < len(kids):
                if kids[i].tag == "backup":
                    j, total = i + 1, 0
                    while j < len(kids) and kids[j].tag == "forward":
                        total += int(kids[j].findtext("duration"))
                        j += 1
                    if j > i + 1 and total == int(kids[i].findtext("duration")) and (j == len(kids) or kids[j].tag in ("backup", "barline")):
                        for x in kids[i:j]:
                            m.remove(x)
                        i = j
                        continue
                i += 1
            if (m.get("number") or "").isdigit():
                out.setdefault(part.get("id"), []).append(int(m.get("number")))
    return out


def drop_cue_clefs(root, cues):
    """A clef that the file sets for a hidden cue alone (the bassoon's bass clef over a cue in the
    oboe's staff, and the oboe's own clef again where the cue ends) goes: the staff keeps its clef,
    and a cue that is kept is written in it by the rules of the house style. Such a clef is known
    by the one after the cue, which sets the staff back to what it had. Returns how many went."""
    key = lambda c: (c.findtext("sign"), c.findtext("line"), c.findtext("clef-octave-change") or "0")
    gone = 0
    for part in root.findall("part"):
        measures = cues.get(part.get("id"))
        if not measures:
            continue
        ms = part.findall("measure")
        index = {int(m.get("number")): i for i, m in enumerate(ms) if (m.get("number") or "").isdigit()}
        runs = []
        for num in sorted(measures):
            if runs and runs[-1][-1] == num - 1:
                runs[-1].append(num)
            else:
                runs.append([num])
        for run in runs:
            a, b = index[run[0]], index[run[-1]]
            before = {}
            for m in ms[:a]:
                for c in m.iter("clef"):
                    before[c.get("number") or "1"] = key(c)
            inside = [(m, at, c) for m in ms[a:b + 1] for at in m.findall("attributes") for c in at.findall("clef")]
            after = [(ms[b + 1], at, c) for at in ms[b + 1].findall("attributes") for c in at.findall("clef")] if b + 1 < len(ms) else []
            for staff in {c.get("number") or "1" for _, _, c in inside}:
                back = [x for x in after if (x[2].get("number") or "1") == staff]
                if not back or key(back[0][2]) != before.get(staff):
                    continue                    # the clef stays for what follows: it is the staff's own
                for m, at, c in [x for x in inside if (x[2].get("number") or "1") == staff] + back[:1]:
                    at.remove(c)
                    if len(at) == 0:
                        m.remove(at)
                    gone += 1
    return gone


def hidden_cues(root):
    """The cue notes a file holds for its parts without showing them in the score (<cue/> with
    print-object "no": Sibelius keeps the cues of the parts so): {part id: {measure: [(onset,
    length, written midi)]}}, times in quarters, measures with at least one note. They are an
    editor's decisions on where a part is cued and from whom (survey_score.file_cue_passages)."""
    out = {}
    for part in root.findall("part"):
        div = 1
        for m in part.findall("measure"):
            for a in m.findall("attributes"):
                if a.findtext("divisions"):
                    div = int(a.findtext("divisions"))
            t = last = 0
            found = []
            for e in m:
                if e.tag == "note" and e.find("grace") is None:
                    d = int(e.findtext("duration") or 0)
                    if e.find("chord") is not None:
                        on = last
                    else:
                        on = last = t
                        t += d
                    if e.find("cue") is not None and e.get("print-object") == "no" and e.find("pitch") is not None:
                        found.append((Fraction(on, div), Fraction(d, div), midi_of(e)))
                elif e.tag == "backup":
                    t -= int(e.findtext("duration"))
                elif e.tag == "forward":
                    t += int(e.findtext("duration"))
            if found and (m.get("number") or "").isdigit():
                out.setdefault(part.get("id"), {})[int(m.get("number"))] = found
    return out


def file_cues(root):
    """hidden_cues of a score that read_score has read; {} for any other tree."""
    kept = _FILE_CUES.get(id(root))
    return kept[1] if kept and kept[0] is root else {}


def join_split_measures(root):
    """A measure that a repeat barline cuts in two (the sign stands before the upbeat of the next
    section) is written by some programs as two measures, the second one not counted: implicit,
    with a number that is no number ("X89" after 89, Dorico 6). The scripts count measures by
    whole numbers, and the part must keep the numbers of the score, so the two halves are made
    one measure again, with the barline between them inside it (location "middle"). Only where
    the two halves together are as long as the time signature says. Returns the numbers joined."""
    joined = set()
    for part in root.findall("part"):
        div, sig, prev = 1, None, None
        for m in list(part.findall("measure")):
            for a in m.findall("attributes"):
                if (a.findtext("divisions") or "").strip().isdigit():
                    div = int(a.findtext("divisions"))
                t = a.find("time")
                if t is not None and beats_of(t.findtext("beats")) and (t.findtext("beat-type") or "").isdigit():
                    sig = Fraction(4 * beats_of(t.findtext("beats")), int(t.findtext("beat-type")))
            num = m.get("number") or ""
            if (prev is not None and m.get("implicit") == "yes" and not num.isdigit() and (prev.get("number") or "").isdigit() and sig
                    and not any((a.findtext("divisions") or "").strip() for a in m.findall("attributes"))
                    and Fraction(measure_length(prev) + measure_length(m), div) == sig):
                for bl in prev.findall("barline"):
                    if bl.get("location", "right") == "right":
                        bl.set("location", "middle")
                for child in list(m):
                    if child.tag == "print":
                        continue                # a new system in the middle of a measure is the score's
                    if child.tag == "barline" and child.get("location") == "left":
                        child.set("location", "middle")
                    prev.append(child)
                part.remove(m)
                joined.add(int(prev.get("number")))
                continue
            prev = m
    return sorted(joined)


def mid_barlines(m):
    """The barlines that stand inside a measure (a repeat sign before an upbeat)."""
    return [b for b in m.findall("barline") if b.get("location") == "middle"]


def one_divisions(root):
    """A program may set the divisions of a quarter note anew in every measure, and to another
    value where the measure has tuplets (Dorico 6: 4, then 12, 60 or 84 for a measure, then 4
    again). The scripts count time in one unit for a whole part, so such a part gets one value,
    the smallest that all of its measures divide into, and every duration, backup, forward and
    offset is written in it. A part that keeps one value is left as it is, apart from the
    repeats of that value, which go. Returns the ids of the parts that were rewritten."""
    done = []
    for part in root.findall("part"):
        values = [int(d.text) for d in part.iter("divisions") if (d.text or "").strip().isdigit()]
        if not values:
            continue
        unit = 1
        for v in set(values):
            unit = unit * v // math.gcd(unit, v)
        now, first = None, True
        for m in part.findall("measure"):
            for a in m.findall("attributes"):
                d = a.find("divisions")
                if d is not None and (d.text or "").strip().isdigit():
                    now = int(d.text)
                    if first:
                        d.text, first = str(unit), False
                    else:
                        a.remove(d)
                        if not len(a):
                            m.remove(a)
            if now is None or now == unit:
                continue
            k = unit // now
            for tag in ("duration", "offset"):
                for el in m.iter(tag):
                    if (el.text or "").strip().lstrip("-").isdigit():
                        el.text = str(int(el.text) * k)
        if len(set(values)) > 1:
            done.append(part.get("id"))
    return done


def beats_of(text):
    """The beats of a time signature as a number: "7" is 7, and "3+2" (a meter written as its
    groups) is 5. 0 when it is no number."""
    pieces = [x.strip() for x in (text or "").split("+")]
    return sum(int(x) for x in pieces) if pieces and all(x.isdigit() for x in pieces) else 0


MUSIC_SIGNS = {chr(0xE520): "p", chr(0xE522): "f", chr(0xE529): "pppp", chr(0xE52A): "ppp", chr(0xE52B): "pp", chr(0xE52C): "mp", chr(0xE52D): "mf", chr(0xE52F): "ff",
               chr(0xE530): "fff", chr(0xE531): "ffff", chr(0xE534): "fp", chr(0xE535): "fz", chr(0xE536): "sf", chr(0xE537): "sfp", chr(0xE538): "sfpp",
               chr(0xE539): "sfz", chr(0xE53B): "sffz", chr(0xE53C): "rf", chr(0xE53D): "rfz"}


METRONOME_REST = re.compile(r"^\s*=\s*((?:(?:ca|circa|c)\b\.?\s*)?\d[\d.,]*(?:\s*[-\u2013\u2014/]\s*\d[\d.,]*)?)\s*(.*)$", re.S)
AUGMENTATION_DOT = chr(0xECB7)     # the dot of a metronome mark in the text fonts of notation programs


def whole_metronome(d):
    """A metronome mark that the file has in pieces, put together. MuseScore writes a tempo mark that
    was edited by hand as words, a metronome mark with a note and no number, and the rest as words
    again ("Allegro", the note, the dot of a music font, " = 144"): read back, the number stands
    before the note, or the dot alone behind the words. Where the words after the note are a dot, an
    equals sign and a number, they go into the metronome mark; what follows the number stays as words.
    Any other text (a note equal to another note) stays as it is. Returns whether d was changed."""
    types = d.findall("direction-type")
    kinds = [(dt, x) for dt in types for x in dt]
    at = next((i for i, (_, x) in enumerate(kinds) if x.tag == "metronome"), None)
    if at is None or kinds[at][1].find("per-minute") is not None or len(kinds[at][1].findall("beat-unit")) != 1:
        return False
    behind = []
    for dt, x in kinds[at + 1:]:
        if x.tag != "words":
            break
        behind.append((dt, x))
    said = "".join(x.text or "" for _, x in behind).replace("\u00a0", " ")
    dots = said.count(AUGMENTATION_DOT)
    found = METRONOME_REST.match(said.replace(AUGMENTATION_DOT, "")) if re.match(r"^[\s%s]*=" % AUGMENTATION_DOT, said) else None
    if found is None:
        return False
    mark = kinds[at][1]
    unit = list(mark).index(mark.find("beat-unit")) + 1 + len(mark.findall("beat-unit-dot"))
    for _ in range(dots):
        mark.insert(unit, ET.Element("beat-unit-dot"))
    ET.SubElement(mark, "per-minute").text = found.group(1)
    for k, (dt, x) in enumerate(behind):
        if k == 0 and found.group(2).strip():
            x.text = found.group(2) if found.group(2)[:1] in ")," else " " + found.group(2)
            for a in ("font-family", "font-size"):
                x.attrib.pop(a, None)
            continue
        dt.remove(x)
        if not len(dt):
            d.remove(dt)
    return True


def normalize(root):
    """Two things in exports of Sibelius 26, made as other programs write them:
    a chord tone has the duration of the first note of its chord (Sibelius gives chord tones their
    length without the dot or the tuplet); and a cue note hidden in the score (<cue/>, print-object
    "no": a cue that the program shows only in the part) becomes a hidden rest of its length, so
    that the staff rests there, as the score shows it. And a measure that repeats the one before
    (measure-repeat, drawn as a slash between two dots) keeps no text and no chord symbols: MuseScore
    4.7 writes into it a copy of what the repeated measure has, which is not printed there.
    Returns how many chord tones and hidden cue notes were changed."""
    tones = hidden = padded = 0
    # words spread over the page with runs of spaces ("cresc.      poco      a      poco") were
    # spread for the widths of the score: in a part they are words with single spaces
    for tag in ("words", "other-dynamics"):
        for e in root.iter(tag):
            if e.text and re.search(r"\S {2,}\S", e.text):
                e.text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", e.text)
    # A rehearsal mark written into one direction with a tempo mark or other text (Dorico 6) gets
    # a direction of its own, before the rest: the two are different things on the page.
    for m in root.iter("measure"):
        for d in [x for x in m if x.tag == "direction"]:
            types = d.findall("direction-type")
            marks = [dt for dt in types if dt.find("rehearsal") is not None and all(x.tag == "rehearsal" for x in dt)]
            if not marks or len(marks) == len(types):
                continue
            own = ET.Element("direction", {k: v for k, v in d.attrib.items()})
            for dt in marks:
                d.remove(dt)
                own.append(dt)
            for tag in ("offset", "voice", "staff"):
                x = d.find(tag)
                if x is not None:
                    ET.SubElement(own, tag).text = x.text
            m.insert(list(m).index(d), own)
    for m in root.iter("measure"):
        for d in m.findall("direction"):
            whole_metronome(d)
            if d.find("direction-type/metronome") is not None:
                for w in d.iter("words"):           # broken into two lines for the width of the score
                    if w.text and "\n" in w.text.strip("\n") + "\n" and w.text.strip():
                        w.text = re.sub(r"\s*\n\s*", " ", w.text)
    # A tempo mark of words and a metronome mark. The words run straight into the note where the
    # file has no space after them ("Allegro" and the note, Dorico 6), so they get one. And where
    # the words open a parenthesis before the note, the same program writes the ")" that closes
    # it as a text of its own at the same place, before the tempo mark: it goes behind the number.
    for m in root.iter("measure"):
        kids = list(m)
        for d in [x for x in kids if x.tag == "direction"]:
            kinds = [x for dt in d.findall("direction-type") for x in dt]
            tags = [x.tag for x in kinds]
            if "metronome" not in tags or "words" not in tags:
                continue
            at = tags.index("metronome")
            before = [x for x in kinds[:at] if x.tag == "words" and (x.text or "").strip()]
            after = [x for x in kinds[at + 1:] if x.tag == "words" and (x.text or "").strip()]
            if not before:
                continue
            last = before[-1]
            said = "".join(x.text or "" for x in before)
            if said.count("(") > said.count(")") and not any(")" in (x.text or "") for x in after) and kinds[at].get("parentheses") != "yes":
                # the ")" at the same place: no note between the two
                here = kids.index(d)
                lo = hi = here
                while lo > 0 and kids[lo - 1].tag not in ("note", "backup", "forward"):
                    lo -= 1
                while hi + 1 < len(kids) and kids[hi + 1].tag not in ("note", "backup", "forward"):
                    hi += 1
                for other in kids[lo:hi + 1]:
                    if other is d or other.tag != "direction" or other not in list(m):
                        continue
                    stray = next((w for dt in other.findall("direction-type") for w in dt
                                  if w.tag == "words" and (w.text or "").strip()), None)
                    if stray is None or stray.text.strip() != ")":
                        continue
                    for dt in other.findall("direction-type"):
                        if stray in list(dt):
                            dt.remove(stray)
                            if not len(dt):
                                other.remove(dt)
                    if other.find("direction-type") is None:
                        m.remove(other)
                    t = ET.Element("direction-type")
                    ET.SubElement(t, "words", {k: v for k, v in last.attrib.items() if k in ("font-weight", "font-style")}).text = ")"
                    types = d.findall("direction-type")
                    d.insert(list(d).index(types[-1]) + 1, t)
                    break
            if last.text[-1:].isalnum() or last.text[-1:] == ".":
                last.text += " "
    # a word and a dynamic written as one dynamic ("poco" and "f" inside one <dynamics>, Dorico 6):
    # MuseScore draws the two on top of each other. They become what Finale writes, the word as
    # words and the dynamic as a dynamic in one direction, in the order of the file.
    # An editor's square brackets around an instruction for the instrument ("[arco]"): the parts
    # print the instruction alone, as they do with dynamics (house style 5). A sentence of the editor
    # to the player ("[Play lower line unless ...]") keeps them: they say who is speaking.
    for d in root.iter("direction"):
        for w in d.iter("words"):
            inner = re.match(r"^\s*\[\s*([^\[\]]+?)\s*\]\s*$", w.text or "")
            if inner and HOW_TO_PLAY.match(inner.group(1)) and len(inner.group(1).split()) <= 4:
                w.text = inner.group(1)
    for d in root.iter("direction"):
        for dt in list(d.findall("direction-type")):
            dyn = dt.find("dynamics")
            if dyn is None or dyn.find("other-dynamics") is None:
                continue
            # a dynamic written with the sign of a music font (SMuFL) is that dynamic: "sf" beside "mf"
            for x in dyn.findall("other-dynamics"):
                sign = MUSIC_SIGNS.get((x.text or "").strip())
                if sign:
                    x.tag, x.text = sign, None
            if dyn.find("other-dynamics") is None:
                continue
            # (words alone, typed as a dynamic, are words all the same: "chanté doux". What is made
            # of the letters of dynamics only can be a dynamic the format has no name for.)
            if all(x.tag == "other-dynamics" for x in dyn) and not re.search(r"[^\W\d_pfmszrn]", "".join(x.text or "" for x in dyn), re.I):
                continue
            # An editor's square brackets around a dynamic ("[mp]"): the parts print the dynamic
            # alone (house style 5). The two brackets are what stands first and last in it.
            kids = list(dyn)
            if len(kids) > 2 and (kids[0].text or "").strip() == "[" and (kids[-1].text or "").strip() == "]":
                dyn.remove(kids[0])
                dyn.remove(kids[-1])
                d.set("in-brackets", "yes")             # (editors_alternatives reads it and takes it off)
                if all(x.tag != "other-dynamics" for x in dyn):
                    continue
            at = list(d).index(dt)
            new_types, run = [], []

            def flush():
                if run:
                    t = ET.Element("direction-type")
                    nd = ET.SubElement(t, "dynamics", {k: v for k, v in dyn.attrib.items() if k in ("default-y", "relative-y", "placement")})
                    nd.extend(run)
                    new_types.append(t)
                    del run[:]

            for x in list(dyn):
                if x.tag == "other-dynamics":
                    flush()
                    t = ET.Element("direction-type")
                    ET.SubElement(t, "words", {"font-style": "italic"}).text = (x.text or "").strip()
                    new_types.append(t)
                else:
                    run.append(x)
            flush()
            d.remove(dt)
            for k, t in enumerate(new_types):
                d.insert(at + k, t)
    for part in root.findall("part"):
        for m in repeat_measures(part):
            for e in list(m):
                if e.tag in ("direction", "harmony"):
                    m.remove(e)
    for part in root.findall("part"):
        div, meter = 1, None
        for m in part.findall("measure"):
            for a in m.findall("attributes"):
                if a.findtext("divisions"):
                    div = int(a.findtext("divisions"))
                if a.find("time/beats") is not None and beats_of(a.findtext("time/beats")) and (a.findtext("time/beat-type") or "").isdigit():
                    meter = Fraction(4 * beats_of(a.findtext("time/beats")), int(a.findtext("time/beat-type")))
            head, turned = None, []
            for e in list(m):
                if e.tag != "note":
                    continue
                if e.find("chord") is None:
                    head = e
                elif head is not None and e.find("grace") is None and e.find("duration") is not None \
                        and head.find("duration") is not None and e.findtext("duration") != head.findtext("duration"):
                    e.find("duration").text = head.findtext("duration")
                    tones += 1
                if e.find("chord") is not None and head is not None and e.find("voice") is None and head.find("voice") is not None:
                    # (Sibelius 26 leaves the voice out of a chord tone: it is the voice of its chord)
                    after = [i for i, x in enumerate(e) if x.tag in ("chord", "pitch", "unpitched", "rest", "duration", "tie", "instrument", "cue", "grace")]
                    e.insert(after[-1] + 1 if after else 0, copy.deepcopy(head.find("voice")))
                if e.find("cue") is not None and e.get("print-object") == "no":
                    hidden += 1
                    if e.find("chord") is not None:
                        m.remove(e)
                        continue
                    for x in list(e):
                        if x.tag in ("cue", "pitch", "unpitched", "tie", "notations", "stem", "beam", "accidental",
                                     "notehead", "lyric", "instrument", "play"):
                            e.remove(x)
                    e.insert(0, ET.Element("rest"))
                    turned.append(e)
            if turned:
                drop_hidden_voice(m, turned)
            padded += tuplets_padded(m, div, meter * div if meter is not None and m.get("implicit") != "yes" else None)
    return tones, hidden


TYPE_QUARTERS = {"breve": 8, "whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1, 2), "16th": Fraction(1, 4),
                 "32nd": Fraction(1, 8), "64th": Fraction(1, 16), "128th": Fraction(1, 32)}


def tuplets_padded(m, div, length=None):
    """A tuplet that Sibelius 26 writes against another note value ("6 in the time of a quarter" over
    sixteenths): each note gets a sixth of its own value, and <forward>s fill the rest of the
    time; at the end of a voice the last forward, or all of them, can be missing, so that the voice
    falls short of the measure. The notes of such a run take their whole time again, the forwards
    go, the backup after the voice is lengthened by what it gained, and the ratio is written in the
    value of the notes (6 sixteenths in the time of 4). length: the measure's length by its time
    signature, in divisions. Returns how many notes were mended."""
    def nominal(n):
        tm, kind = n.find("time-modification"), n.findtext("type")
        unit = tm.findtext("normal-type") or kind
        if kind not in TYPE_QUARTERS or unit not in TYPE_QUARTERS:
            return None
        dots = len(n.findall("dot"))
        q = TYPE_QUARTERS[kind] * (2 - Fraction(1, 2 ** dots)) * int(tm.findtext("normal-notes")) * TYPE_QUARTERS[unit] \
            / TYPE_QUARTERS[kind] / int(tm.findtext("actual-notes"))
        return q * div
    done, run, pads, t = 0, [], [], 0

    def close(after):
        nonlocal done, t
        heads = [n for n in run if n.find("chord") is None]
        ends = after is None or after.tag == "backup"
        if not heads or not all(nominal(n) is not None for n in heads) or not (pads or ends):
            return
        have = sum(int(n.findtext("duration")) for n in heads) + sum(int(f.findtext("duration")) for f in pads)
        want = [nominal(n) for n in heads]
        gained = 0
        if ends and 0 < sum(want) - have and length is not None and abs(t + sum(want) - have - length) <= len(heads):
            gained = int(round(sum(want))) - have        # the voice falls short of the measure by what the run lacks
            have += gained
        if abs(have - sum(want)) > len(heads) or not (pads or gained):
            return
        at, used = Fraction(0), 0
        for n, w in zip(heads, want):
            at += w
            d = (have if n is heads[-1] else int(round(at))) - used
            used += d
            n.find("duration").text = str(d)
        head = None
        for n in run:
            if n.find("chord") is None:
                head = n
            elif head is not None and n.find("duration") is not None:
                n.find("duration").text = head.findtext("duration")
            tm, kind = n.find("time-modification"), n.findtext("type")
            unit = tm.findtext("normal-type")
            if unit and unit != kind and kind in TYPE_QUARTERS and unit in TYPE_QUARTERS:
                tm.find("normal-notes").text = str(int(Fraction(int(tm.findtext("normal-notes"))) * TYPE_QUARTERS[unit] / TYPE_QUARTERS[kind]))
                tm.find("normal-type").text = kind
        for f in pads:
            m.remove(f)
        if gained and after is not None:
            after.find("duration").text = str(int(after.findtext("duration")) + gained)
        t += gained
        done += len(heads)

    for e in list(m):
        if e.tag == "note" and e.find("time-modification") is not None and e.find("grace") is None and e.find("duration") is not None:
            run.append(e)
        elif e.tag == "forward" and run:
            pads.append(e)
        else:
            close(e)
            run.clear()
            pads.clear()
        if e.tag == "note" and e.find("chord") is None and e.find("grace") is None:
            t += int(e.findtext("duration") or 0)
        elif e.tag == "backup":
            t -= int(e.findtext("duration"))
        elif e.tag == "forward":
            t += int(e.findtext("duration"))
    close(None)
    return done


def drop_hidden_voice(m, turned):
    """A voice of a measure that held nothing but hidden cue notes (now hidden rests) goes, with the
    backup that separates it from the staff's own voice: Sibelius 26 writes such a cue as the first
    voice and the staff's own rest as the second. The voice left over is the first then."""
    kids = list(m)
    total = lambda run: sum(int(x.findtext("duration") or 0) for x in run)
    runs, cur = [], []
    for x in kids:
        if x in turned and (x.find("chord") is None):
            cur.append(x)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    for run in runs:
        i, j = kids.index(run[0]), kids.index(run[-1])
        after = kids[j + 1] if j + 1 < len(kids) else None
        before = kids[i - 1] if i > 0 else None
        starts = not any(x.tag in ("note", "backup", "forward") for x in kids[:i])
        if starts and after is not None and after.tag == "backup" and int(after.findtext("duration")) == total(run):
            gone = run + [after]
        elif before is not None and before.tag == "backup" and int(before.findtext("duration")) == total(run) \
                and not any(x.tag in ("note", "backup", "forward") for x in kids[j + 1:]):
            gone = [before] + run
        else:
            continue
        for x in gone:
            m.remove(x)
    notes = m.findall("note")
    if notes and not any((x.findtext("voice") or "1") == "1" for x in notes) and len({x.findtext("voice") for x in notes}) == 1:
        for x in notes:
            if x.find("voice") is not None:
                x.find("voice").text = "1"


def repeat_measures(part):
    """The measures of a part that repeat the measure before (a measure-repeat for the whole staff):
    from the measure that starts it up to the one before the measure that stops it."""
    out, inside = [], False
    for m in part.findall("measure"):
        marks = [x for x in m.iter("measure-repeat") if x.get("number") in (None, "1") or len(m.findall("note")) == 0]
        if any(x.get("type") == "stop" for x in marks):
            inside = False
        if any(x.get("type") == "start" for x in marks):
            inside = True
        if inside:
            out.append(m)
    return out


def empty_repeat_measures(part):
    """A measure that repeats the one before holds only a bar rest, so that MuseScore draws the
    repeat sign alone (with notes in it, it draws the sign and the notes of a second voice).
    The score's file keeps the notes; the part keeps the sign. Returns the measure numbers."""
    done = []
    staves = int(part.findtext("measure/attributes/staves") or 1)
    if staves > 1:
        return done
    for m in repeat_measures(part):
        t = length = 0
        for e in m:
            if e.tag == "note" and e.find("chord") is None and e.find("grace") is None:
                t += int(e.findtext("duration") or 0)
            elif e.tag == "backup":
                t -= int(e.findtext("duration"))
            elif e.tag == "forward":
                t += int(e.findtext("duration"))
            length = max(length, t)
        if not length:
            continue
        for e in list(m):
            if e.tag in ("note", "backup", "forward", "direction", "harmony"):
                m.remove(e)
        n = sub(m, "note")
        sub(n, "rest").set("measure", "yes")
        sub(n, "duration", str(length))
        sub(n, "voice", "1")
        done.append(int(m.get("number")))
    return done


STAFF_NAMES = set()     # the names of the staves of the score being read, in lower case (know_staff_names)


def know_staff_names(root):
    """Remember the names of the score's staves: bold words that are only the name of a staff
    (a singer's name over the staff where the role begins) label that staff and are no tempo mark."""
    STAFF_NAMES.clear()
    STAFF_NAMES.update(" ".join((sp.findtext("part-name") or "").split()).lower() for sp in root.iter("score-part"))
    STAFF_NAMES.discard("")


def is_system_text(d):
    """Tempo marks, rehearsal letters, tempo changes and the marks of where the music goes (segno,
    coda, D.S., To Coda): text every player needs. Not a change of instrument, bold as it may be,
    and not the name of a staff (a role over its singer's staff)."""
    if d.find(".//rehearsal") is not None or d.find(".//metronome") is not None or is_navigation(d):
        return True
    words = [w for w in d.iter("words") if (w.text or "").strip()]
    if not words or is_instrument_change(words_text(d)):
        return False
    if " ".join(words_text(d).split()).lower() in STAFF_NAMES:
        return False
    if GP_WORDS.match(words_text(d)):
        return True
    if d.get("directive") == "yes" or (any(w.get("font-weight") == "bold" for w in words) and d.get("staff-words") != "yes"):
        return True                             # (staff-words: a file that marks its system text says this is text of one staff)
    # a gradual change of tempo is for everyone in whatever type the file sets it (a program may
    # export "accel." as plain words of the top staff)
    if TEMPO_CHANGE.match(" ".join(words_text(d).split())):
        return True
    return all(w.get("font-style") == "italic" for w in words) and bool(TEMPO_WORDS.search(words_text(d)))


def line_end_of(part, measure, direction, tag, number):
    """Where a line (dashes, a bracket) that begins in `direction` of `measure` ends in `part`:
    (measure, direction) of the first stop of its kind and number after it; None when the next
    line of that number begins first, or the part ends."""
    measures = part.findall("measure")
    seen = False
    for m in measures[measures.index(measure):]:
        for d in m.findall("direction"):
            if d is direction:
                seen = True
                continue
            if not seen:
                continue
            for c in d.iter(tag):
                if c.get("number", "1") == number:
                    return (m, d) if c.get("type") == "stop" else None
    return None


def onset_of(measure, child):
    """Time position of a child element inside its measure, in the part's divisions."""
    t = 0
    for el in measure:
        if el is child:
            return t
        if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
            t += int(el.findtext("duration") or 0)
        elif el.tag == "backup":
            t -= int(el.findtext("duration"))
        elif el.tag == "forward":
            t += int(el.findtext("duration"))
    return t


def of_the_tempo(text):
    """Words that say the same whoever has them: "rit.", "a tempo", "Lento". (Not so "gracieux", which over the
    score is the character of the passage, and in italics under one line of it says how this line is played.)"""
    return bool(TEMPO_CHANGE.match(" ".join(text.split())) or TEMPO_WORDS.search(text))


def divides_the_next(measure, following, d, at):
    """Whether "div." or "unis." stands over the rests that end a measure and means the notes the next one begins
    with: said of a rest it says nothing."""
    if not DIVIDES.match(" ".join(words_text(d).split())) or d.find("direction-type/dynamics") is not None:
        return False
    staff = d.findtext("staff") or "1"
    mine = lambda m: [n for n in m.findall("note") if (n.findtext("staff") or "1") == staff and n.find("chord") is None]
    after = [n for n in mine(measure) if onset_of(measure, n) >= at]
    first = [n for n in mine(following) if onset_of(following, n) == 0]
    return bool(after) and all(n.find("rest") is not None for n in after) and any(n.find("rest") is None for n in first)


def time_of(measure, child):
    """Time of a direction in its measure: where it stands, and its offset."""
    return onset_of(measure, child) + int(child.findtext("offset") or 0)


def put_at_time(measure, d, t, first=True):
    """Put a direction into a measure at time t: before the note or rest that begins there (first:
    also before the directions already standing before it, as the stop of a hairpin goes before
    the start of the next), or after the last one where t is the end of the measure; where nothing
    begins at t, before the first note, with an offset."""
    pos = 0
    kids = list(measure)
    for i, el in enumerate(kids):
        moves = (el.tag == "note" and el.find("chord") is None and el.find("grace") is None) or el.tag in ("forward", "backup")
        if moves and pos == t and not (el.tag == "backup" and t == 0):
            j = i
            while first and j > 0 and kids[j - 1].tag == "direction":
                j -= 1
            measure.insert(j, d)
            return
        if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
            pos += int(el.findtext("duration") or 0)
        elif el.tag == "forward":
            pos += int(el.findtext("duration"))
        elif el.tag == "backup":
            pos -= int(el.findtext("duration"))
    if pos == t:
        measure.append(d)
        return
    first = next((x for x in kids if x.tag in ("note", "backup", "forward")), None)
    if t:
        off = ET.Element("offset")
        off.text = str(t)
        d.insert(len(d.findall("direction-type")), off)
    if first is None:
        measure.append(d)
    else:
        measure.insert(kids.index(first), d)


def hairpins_from_the_middle(part):
    """A hairpin that stands wholly in the second half of one held note begins at the middle of that note.

    In the score such a hairpin (the last beat of a whole note) has the width its beat has there:
    other staves play sixteenths on it, and it looks as if it filled half the measure. In the part
    nothing but the note stands in the measure, and the last beat has the width of a small sign.
    Returns shifts in the form shift_hairpins takes."""
    out, div = [], divisions(part)
    for m in part.findall("measure"):
        held, starts, wedges = [], set(), []
        length = 0
        t = 0
        for el in m:
            if el.tag == "note":
                d = int(el.findtext("duration") or 0) if el.find("grace") is None else 0
                if el.find("chord") is None and d:
                    staff = el.findtext("staff") or "1"
                    starts.add((staff, t))
                    if el.find("rest") is None and el.find("cue") is None:
                        held.append((staff, t, t + d))
                    t += d
                    length = max(length, t)
            elif el.tag in ("backup", "forward"):
                t += int(el.findtext("duration") or 0) * (1 if el.tag == "forward" else -1)
            elif el.tag == "direction":
                for w in el.iter("wedge"):
                    wedges.append((time_of(m, el), w.get("type"), w.get("number", "1"), el.findtext("staff") or "1"))
        for at, kind, number, staff in wedges:
            if kind not in ("crescendo", "diminuendo") or (staff, at) in starts:
                continue
            ends = sorted(x[0] for x in wedges if x[1] == "stop" and x[2] == number and x[3] == staff and x[0] > at)
            note = next(((a, b) for st, a, b in held if st == staff and a < at < b), None)
            if note is None or not ends or ends[0] > note[1] or 2 * at <= note[0] + note[1]:
                continue
            if any(st == staff and note[0] < x < note[1] for st, x in starts):
                continue                        # another voice moves under the note: the hairpin has its beat on the page
            middle = (note[0] + note[1]) / 2.0
            out.append([int(m.get("number")), at / float(div), "start", int(m.get("number")), middle / div])
    return out


def hairpins_in_turn(part):
    """Two hairpins of one staff do not sound together. Where one ends a little after the next one on
    its side of the staff begins (a crescendo to a downbeat whose end was dragged past the barline,
    and a diminuendo from that downbeat), it ends where the next one begins: on the page of the
    score the two were moved apart by hand, in a part they would be drawn over each other. A little:
    less than half of the shorter one. Returns [measure of the one that was shortened]."""
    pairs = hairpins_of(part)
    if not pairs:
        return []
    done = []
    for a in pairs:
        after = [b for b in pairs if b is not a and (b["staff"], b["above"]) == (a["staff"], a["above"]) and a["from"] < b["from"] < a["to"] <= b["to"]]
        if not after:
            continue
        b = min(after, key=lambda b: b["from"])
        if 2 * (a["to"] - b["from"]) >= min(a["to"] - a["from"], b["to"] - b["from"]):
            continue
        (m, d), (dest, start) = a["stop_in"], b["start_in"]
        dt = next(dt for dt in d.findall("direction-type") if a["stop"] in list(dt))
        dt.remove(a["stop"])
        if not len(dt):
            d.remove(dt)
        if d.find("direction-type") is None:
            m.remove(d)
        new = ET.Element("direction", {k: v for k, v in start.attrib.items() if k == "placement"})
        for x in ("default-x", "relative-x"):
            a["stop"].attrib.pop(x, None)
        ET.SubElement(new, "direction-type").append(a["stop"])
        for tag in ("offset", "voice", "staff"):
            if start.find(tag) is not None:
                ET.SubElement(new, tag).text = start.findtext(tag)
        dest.insert(list(dest).index(start), new)
        done.append(a["measure"])
    return done


def shift_hairpins(part, shifts):
    """Move the start or stop of hairpins (hairpin_shift in the plan). Only the wedge moves: a
    dynamic in the same direction stays. A move that would make a hairpin cross another of the
    same number, or that finds no such hairpin in a measure that has hairpins, is left undone and
    reported; a measure without any (the other player's on a shared staff) is passed over."""
    div = divisions(part)
    measures = part.findall("measure")
    index = {m.get("number"): i for i, m in enumerate(measures)}
    done, not_done = [], []
    for num, beat, end, to_num, to_beat in shifts:
        m = part.find("measure[@number='%s']" % num)
        dest = part.find("measure[@number='%s']" % to_num)
        t, to_t = int(round(beat * div)), int(round(to_beat * div))
        found = None
        if m is not None and dest is not None:
            for d in m.findall("direction"):
                for dt in d.findall("direction-type"):
                    w = dt.find("wedge")
                    if w is None or abs(time_of(m, d) - t) > 1:
                        continue
                    if (end == "stop") == (w.get("type") == "stop"):
                        found = (d, dt, w)
        if found is None:
            # a measure without any hairpin: on a shared staff, the other player's (nothing to do)
            if m is not None and m.find(".//wedge") is not None:
                not_done.append([num, beat, end, to_num, to_beat, "no such hairpin"])
            continue
        d, dt, w = found
        # the other ends of hairpins with this number, in time order: the moved end must keep its place among them
        number = w.get("number", "1")
        staff = d.findtext("staff") or "1"
        ends = []
        for mm in measures:
            for d2 in mm.findall("direction"):
                if (d2.findtext("staff") or "1") != staff:
                    continue
                for w2 in d2.iter("wedge"):
                    if w2 is not w and w2.get("number", "1") == number:
                        ends.append(((index[mm.get("number")], time_of(mm, d2)), w2.get("type") == "stop"))
        here, there = (index[str(num)], t), (index[str(to_num)], to_t)
        lo, hi = min(here, there), max(here, there)
        if any(lo < at < hi or (at == there and is_stop == (end == "stop")) for at, is_stop in ends):
            not_done.append([num, beat, end, to_num, to_beat, "another hairpin is in the way"])
            continue
        if len(d.findall("direction-type")) > 1:
            d.remove(dt)
            new = ET.Element("direction", {k: v for k, v in d.attrib.items()})
            new.append(dt)
            for tag in ("voice", "staff"):
                if d.find(tag) is not None:
                    sub(new, tag, d.findtext(tag))
        else:
            m.remove(d)
            for off in d.findall("offset"):
                d.remove(off)
            new = d
        put_at_time(dest, new, to_t, first=(end == "stop"))
        done.append([num, beat, end, to_num, to_beat, to_t >= measure_length(dest)])
    return done, not_done


def arpeggios_through(part, places):
    """One arpeggio through both staves (arpeggio_through in the plan): every note struck at that
    moment on either staff gets <arpeggiate> with one number. MuseScore joins arpeggios of one
    number at one moment into one, drawn from the upper staff through the lower (as Finale's file
    says of an arpeggio through both staves). A place without notes on both staves, or with a
    bracket (non-arpeggiate) there, is left as it is and reported."""
    div = divisions(part)
    done, not_done = [], []
    for num, beat in places:
        m = part.find("measure[@number='%s']" % num)
        if m is None:
            not_done.append([num, beat, "no such measure"])
            continue
        spans = note_spans(m)
        t = int(round(beat * div))
        notes = [n for n in m.findall("note") if n.find("rest") is None and n.find("grace") is None and n.find("cue") is None
                 and abs(spans[id(n)][0] - t) <= 1]
        if len({n.findtext("staff") or "1" for n in notes}) < 2:
            not_done.append([num, beat, "no notes on both staves"])
            continue
        if any(n.find("notations/non-arpeggiate") is not None for n in notes):
            not_done.append([num, beat, "a bracket stands there"])
            continue
        used = [a.get("number") for n in notes for a in n.iter("arpeggiate") if a.get("number")]
        number = used[0] if used else "1"
        for n in notes:
            nt = n.find("notations")
            if nt is None:
                nt = sub(n, "notations")
            arps = nt.findall("arpeggiate")
            if not arps:
                arps = [sub(nt, "arpeggiate")]
            for a in arps:
                a.set("number", number)
        done.append([num, beat])
    return done, not_done


def clefs_to_their_time(part, moves):
    """A clef change inside a measure that the score PDF draws at another note (clef_time in the
    plan: [[measure, staff, beat in the file, beat on the page]], beats from 0 in quarter notes):
    the clef of that staff is taken from where the file has it and put before the notes that
    begin at the page's beat. Finale writes a clef change inside a measure where the first voice
    reaches it, which is not always where its page draws it. Returns (done, not done with the
    reason)."""
    div = divisions(part)
    done, not_done = [], []
    for num, staff, beat, to in moves:
        m = part.find("measure[@number='%s']" % num)
        if m is None:
            not_done.append([num, staff, beat, to, "no such measure"])
            continue
        t, t2 = int(round(beat * div)), int(round(to * div))
        found = [(a, c) for a in m.findall("attributes") for c in a.findall("clef")
                 if c.get("number", "1") == str(staff) and onset_of(m, a) == t]
        if len(found) != 1:
            not_done.append([num, staff, beat, to, "no clef change of that staff at that beat in the file"])
            continue
        if not any(n.find("chord") is None and n.find("grace") is None and (n.findtext("staff") or "1") == str(staff)
                   and onset_of(m, n) == t2 for n in m.findall("note")):
            not_done.append([num, staff, beat, to, "no note of that staff begins at the page's beat"])
            continue
        a, c = found[0]
        a.remove(c)
        if not len(a):
            m.remove(a)
        new = ET.Element("attributes")
        new.append(c)
        put_at_time(m, new, t2, first=False)
        done.append([num, staff, beat, to])
    return done, not_done


def staff_count(part):
    """How many staves the part is written on (1, or 2 for harp and keyboards)."""
    return max([int(a.findtext("staves")) for a in part.iter("attributes") if a.find("staves") is not None] or [1])


def home_voices(part):
    """{staff: [voices that live on it, lowest first]}. A voice lives on the staff where most of
    its notes and rests stand (a voice may reach over to the other staff). MuseScore gives the
    voices of a staff their places in this order: the first is its upper voice."""
    count = {}
    for n in part.iter("note"):
        c = count.setdefault(n.findtext("voice") or "1", {})
        st = int(n.findtext("staff") or 1)
        c[st] = c.get(st, 0) + 1
    homes = {}
    for v, c in count.items():
        homes.setdefault(max(c, key=lambda st: (c[st], -st)), []).append(v)
    return {st: sorted(vs, key=lambda v: (not v.isdigit(), int(v) if v.isdigit() else 0, v)) for st, vs in homes.items()}


def note_spans(measure):
    """{id(note): (start, end)} in the part's time units; a chord's notes share the span of its first."""
    out = {}
    pos = 0
    last = (0, 0)
    for x in measure:
        if x.tag == "note":
            dur = int(x.findtext("duration") or 0)
            if x.find("chord") is not None:
                out[id(x)] = last
            elif x.find("grace") is not None:
                out[id(x)] = (pos, pos)
            else:
                last = (pos, pos + dur)
                out[id(x)] = last
                pos += dur
        elif x.tag == "backup":
            pos -= int(x.findtext("duration"))
        elif x.tag == "forward":
            pos += int(x.findtext("duration"))
    return out


def measure_length(measure):
    """Length of a measure in the part's time units: how far its notes, rests and skips reach."""
    t = longest = 0
    for x in measure:
        if x.tag == "note" and x.find("chord") is None and x.find("grace") is None:
            t += int(x.findtext("duration") or 0)
        elif x.tag == "forward":
            t += int(x.findtext("duration"))
        elif x.tag == "backup":
            t -= int(x.findtext("duration"))
        longest = max(longest, t)
    return longest


REST_TYPES = ((4, "whole", 0), (3, "half", 1), (2, "half", 0), (1.5, "quarter", 1), (1, "quarter", 0), (0.75, "eighth", 1),
              (0.5, "eighth", 0), (0.25, "16th", 0), (0.125, "32nd", 0))


def rests_for(length, div, voice):
    """Rests of written lengths that together last `length` (in units of `div` to the quarter),
    the longest first."""
    out, left = [], length
    while left > 0:
        q, kind, dots = next(((q, k, d) for q, k, d in REST_TYPES if q * div <= left and float(q * div).is_integer()), (None, None, 0))
        if q is None:
            break
        r = ET.Element("note")
        sub(r, "rest")
        sub(r, "duration", str(int(q * div)))
        sub(r, "voice", voice)
        sub(r, "type", kind)
        for _ in range(dots):
            sub(r, "dot")
        out.append(r)
        left -= int(q * div)
    return out


def bar_rest(length, voice, staff=None):
    rest = ET.Element("note")
    sub(rest, "rest", measure="yes")
    sub(rest, "duration", str(length))
    sub(rest, "voice", voice)
    if staff is not None:
        sub(rest, "staff", str(staff))
    return rest


def backup(length):
    back = ET.Element("backup")
    sub(back, "duration", str(length))
    return back


def scale_durations(part, factor):
    if factor == 1:
        return
    for tag in ("duration", "divisions", "offset"):
        for el in part.iter(tag):
            el.text = str(int(round(float(el.text) * factor)))


def sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, attrs)
    if text is not None:
        el.text = text
    return el


# ---------------------------------------------------------------- what MuseScore writes its own way

def whole_beams(part):
    """A passage taken out of a beam (a cue that begins where a beam of the score runs over the
    barline) leaves half a beam: "continue" or "end" with no beginning, a beginning with no end.
    MuseScore then gives the notes no beam at all. What is left of the beam becomes one of its own;
    a single note loses it."""
    voices = {}
    for m in part.findall("measure"):
        for n in m.findall("note"):
            if n.find("chord") is None and n.find("grace") is None:
                voices.setdefault(n.findtext("voice") or "1", []).append(n)
    beam = lambda n, k="1": next((b for b in n.findall("beam") if b.get("number", "1") == k), None)
    for notes in voices.values():
        run = []

        def close(run):
            """Make the notes of a run one beam: first begin, last end."""
            if not run or (beam(run[0]).text == "begin" and beam(run[-1]).text == "end"):
                return
            while run and run[-1].find("rest") is not None:     # a beam does not end on the rest behind it
                for b in run.pop().findall("beam"):
                    b.text = None
            if len(run) < 2:
                for n in run:
                    for b in n.findall("beam"):
                        n.remove(b)
                return
            for b in run[0].findall("beam"):
                b.text = {"continue": "begin", "end": "forward hook"}.get(b.text, b.text)
            for b in run[-1].findall("beam"):
                b.text = {"continue": "end", "begin": "backward hook"}.get(b.text, b.text)
        for n in notes:
            b = beam(n)
            if b is None:
                if run and n.find("rest") is None:      # (a rest inside a beam need not say so)
                    close(run)
                    run = []
                continue
            if b.text == "begin":
                close(run)
                run = [n]
            else:
                run.append(n)
                if b.text == "end":
                    close(run)
                    run = []
        close(run)
    for n in part.iter("note"):
        for b in [b for b in n.findall("beam") if b.text is None]:
            n.remove(b)


# instructions for the instrument, which stand above the staff in the parts (house style 5) also where a
# score has them in italics beside a dynamic; what tells of character stays with the dynamic
HOW_TO_PLAY = re.compile(r"^(?:\(?(?:con|senza|avec|sans|ohne|mit|ôtez|mettez)\s+(?:les?\s+|la\s+)?(?:sord|sourd|mute|dämpf)|sourd|sord|muted?\b|open\b|pizz|arco|solo\b|soli\b|"
                         r"unis|div\b|div\.|tutti\b|col legno|sul\s|bouch|gestopft|stopped|cuivr)", re.I)


FOOTNOTE_SIGN = re.compile(r"^\(?([*\u2020\u2021]{1,3})\)?$")       # "*", "*)", "(**)", a dagger


def signs_without_a_footnote(root):
    """The sign of a footnote ("*)") over a staff, where the file has no footnote that begins with it: a
    player would look for it at the foot of the page. It is taken out. A file that has the text of the
    note (a credit, or words that begin with the sign) keeps the sign.
    Returns [(part_id, measure, sign)]."""
    said = [" ".join("".join(c.itertext()).split()) for c in root.findall("credit")]
    said += [" ".join((w.text or "").split()) for w in root.iter("words")]
    notes = {FOOTNOTE_SIGN.match(t.split()[0]).group(1) for t in said if len(t.split()) > 1 and FOOTNOTE_SIGN.match(t.split()[0])}
    notes |= {re.match(r"[*\u2020\u2021]+", t).group(0) for t in said if re.match(r"[*\u2020\u2021]+\)?\s*\w", t)}
    out = []
    for part in root.findall("part"):
        for m in part.findall("measure"):
            for d in list(m.findall("direction")):
                types = d.findall("direction-type")
                text = " ".join(" ".join(w.text or "" for w in d.iter("words")).split())
                sign = FOOTNOTE_SIGN.match(text)
                if sign and sign.group(1) not in notes and all(x.tag == "words" for t in types for x in t):
                    m.remove(d)
                    out.append((part.get("id"), int(m.get("number")) if (m.get("number") or "").isdigit() else 0, text))
    return out


def footnote_signs(root):
    """[(part_id, measure, sign)]: the signs of footnotes read_score has taken out of a score."""
    kept = _FOOTNOTE_SIGNS.get(id(root))
    return list(kept[1]) if kept else []


def one_slur_at_a_time(root):
    """The same slur twice: from the same note to the same note, one above and one below, or one on
    top of the other. A file made from a staff that two players shared, or written with a slur for
    each of them, gives each player's staff both. One is kept: the one that names no side, which
    then goes where the stems send it. Slurs from or to a chord are left alone (one for each line
    of a double stop is notation). Returns [(part_id, measure the slur begins in)]."""
    out = []
    for part in root.findall("part"):
        opened, by_ends, k, heads = {}, {}, 0, {}
        for m in part.findall("measure"):
            for n in m.findall("note"):
                if n.find("chord") is None:
                    k += 1
                heads[k] = heads.get(k, 0) + 1
                for holder in n.findall("notations"):
                    for sl in holder.findall("slur"):
                        number = sl.get("number", "1")
                        if sl.get("type") == "start":
                            opened[number] = (k, int(m.get("number")) if (m.get("number") or "").isdigit() else 0, holder, sl)
                        elif sl.get("type") == "stop" and number in opened:
                            a = opened.pop(number)
                            by_ends.setdefault((a[0], k), []).append((a, (holder, sl)))
        for (a, b), found in by_ends.items():
            if len(found) < 2 or heads[a] > 1 or heads[b] > 1:
                continue
            kept = next((f for f in found if not (f[0][3].get("placement") or f[0][3].get("orientation"))), found[0])
            for f in found:
                if f is not kept:
                    f[0][2].remove(f[0][3])
                    f[1][0].remove(f[1][1])
            out.append((part.get("id"), found[0][0][1]))
    return sorted(out)


def slurs_twice(root):
    """[(part_id, measure)]: where a score read_score has read had the same slur twice."""
    kept = _SLURS_TWICE.get(id(root))
    return list(kept[1]) if kept else []


def one_dynamic_at_a_time(root):
    """Two dynamics at one moment on one side of one staff, which the page would print on top of
    each other. An editor's dynamic in square brackets beside one without ("mf [mp]") says what the
    editor would play instead: the part has the one of the source, and the other is named in the
    review, for the composer or conductor to choose. The same dynamic said twice is one.
    Returns [dict(part_id, measure, text, beside)] of the first kind and [(part_id, measure, dynamic)]
    of the second; the marks in-brackets are taken off."""
    out, twice = [], []
    spell = lambda d: "".join((x.text or "") if x.tag == "other-dynamics" else x.tag for x in d.findall("direction-type/dynamics/*")).strip()
    for part in root.findall("part"):
        for m in part.findall("measure"):
            t, at = 0, {}
            for el in m:
                if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                    t += int(el.findtext("duration") or 0)
                elif el.tag == "backup":
                    t -= int(el.findtext("duration") or 0)
                elif el.tag == "forward":
                    t += int(el.findtext("duration") or 0)
                elif el.tag == "direction" and spell(el):
                    at.setdefault((t + int(el.findtext("offset") or 0), el.findtext("staff") or "1", stands_above(el)), []).append(el)
            for here in at.values():
                plain = [d for d in here if d.get("in-brackets") != "yes"]
                for d in here:
                    said = [x for x in plain if x is not d and spell(x) == spell(d) and here.index(x) < here.index(d)]
                    if (d.get("in-brackets") == "yes" and plain) or (said and len(d.findall("direction-type")) == 1):
                        if d.get("in-brackets") == "yes" and spell(d) != spell(plain[0]):
                            out.append(dict(part_id=part.get("id"), measure=int(m.get("number")), text=spell(d), beside=spell(plain[0])))
                        else:
                            twice.append((part.get("id"), int(m.get("number")), spell(d)))
                        m.remove(d)
                for d in here:
                    d.attrib.pop("in-brackets", None)
    return out, twice


def said_twice(root):
    """[(part_id, measure, dynamic)]: where a score read_score has read had the same dynamic twice at one moment."""
    kept = _SAID_TWICE.get(id(root))
    return list(kept[1]) if kept else []


def alternatives(root, part_id):
    """What one_dynamic_at_a_time left out of one staff of a score read_score has read."""
    kept = _ALTERNATIVES.get(id(root))
    return [{k: v for k, v in x.items() if k != "part_id"} for x in (kept[1] if kept else []) if x["part_id"] == part_id]


def as_musescore_shows(root):
    """Three things in a file that MuseScore wrote, read as MuseScore shows them on its page:

    - Bold words that are text of one staff. MuseScore says of its system text that it is system
      text (`system` on the direction). In a file where some words say so, bold words that do
      not are text of their staff ("sans lourdeur" over the two flutes), not of the tempo.
      They get the attribute staff-words, which is_system_text reads and make_part takes off.
    - A word in italics under the staff at the moment of a dynamic. MuseScore sets it to the
      right of the dynamic, whichever of the two the file writes first; read in the order of
      the file, or as Finale means it, "mf gracieux" came out as "gracieux mf". The word joins
      the direction of the dynamic, behind it. Where the dynamic has a word of its own already
      ("pp doux" and "sourd."), the second one goes above the staff, where the parts have
      their playing instructions.
    - A rest that the page shows on the other staff of a part on two staves (moved there because its
      own staff has the notes of the other hand at that moment). The file leaves it on its staff
      and only its height tells: exactly the place a rest has on the other staff.
    - Two hairpins open at the same time that carry one number (one above the staff, one below
      it): each gets a number of its own, so that the ends are not taken for each other's.
    """
    if not any("MuseScore" in (x.text or "") for x in root.findall("identification/encoding/software")):
        return
    plain = lambda d: d.find(".//rehearsal") is None and d.find(".//metronome") is None and not any(x.get("tempo") for x in d.findall("sound"))
    if any(d.get("system") for d in root.iter("direction")):
        for d in root.iter("direction"):
            words = [w for w in d.iter("words") if (w.text or "").strip()]
            if words and not d.get("system") and plain(d) and any(w.get("font-weight") == "bold" for w in words):
                d.set("staff-words", "yes")
    for m in root.iter("measure"):
        at, t = {}, 0
        for el in m:
            if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                t += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                t -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                t += int(el.findtext("duration") or 0)
            elif el.tag == "direction" and el.get("placement") == "below" and not el.get("system"):
                at.setdefault((t + int(el.findtext("offset") or 0), el.findtext("staff") or "1"), []).append(el)
        for here in at.values():
            loud = next((d for d in here if any(x.tag != "other-dynamics" for x in d.findall("direction-type/dynamics/*"))), None)
            if loud is None:
                continue
            for d in here:
                kinds = [x for dt in d.findall("direction-type") for x in dt]
                if d is loud or not kinds or any(x.tag != "words" for x in kinds) or not plain(d):
                    continue
                if not all(x.get("font-style") == "italic" for x in kinds if (x.text or "").strip()):
                    continue
                if loud.find("direction-type/words") is not None or HOW_TO_PLAY.match(" ".join(words_text(d).split())):
                    d.set("placement", "above")
                    for x in kinds:
                        for a in ("default-x", "default-y", "relative-x", "relative-y"):
                            x.attrib.pop(a, None)
                    continue
                last = [i for i, x in enumerate(loud) if x.tag == "direction-type"][-1]
                for k, dt in enumerate(d.findall("direction-type")):
                    loud.insert(last + 1 + k, dt)
                m.remove(d)
            # and so does an instruction in upright letters where a word already follows the dynamic
            # ("p sans sourd." and "Solo")
            if loud.find("direction-type/words") is not None:
                for d in here:
                    kinds = [x for dt in d.findall("direction-type") for x in dt]
                    if (d is not loud and d in list(m) and kinds and all(x.tag == "words" for x in kinds) and plain(d) and d.get("placement") == "below"
                            and not any(x.get("font-style") == "italic" for x in kinds)):
                        d.set("placement", "above")
                        for x in kinds:
                            for a in ("default-x", "default-y", "relative-x", "relative-y"):
                                x.attrib.pop(a, None)
    for part in root.findall("part"):
        if staff_count(part) == 2:
            rests_where_shown(root, part)
        pairs = hairpins_of(part)
        if pairs is None:
            continue
        for i, a in enumerate(pairs):
            taken = {b["start"].get("number", "1") for b in pairs[:i] if b["staff"] == a["staff"] and b["from"] < a["to"] and a["from"] < b["to"]}
            if a["start"].get("number", "1") in taken:
                free = next(str(n) for n in range(1, 17) if str(n) not in taken)
                a["start"].set("number", free)
                a["stop"].set("number", free)
        hairpins_in_turn(part)


def rests_where_shown(root, part):
    """See as_musescore_shows. The top line of a staff is read from its notes and its clef."""
    on_line = {"G": ("G", 4), "F": ("F", 3), "C": ("C", 4)}
    clef = {}
    for m in part.findall("measure"):
        tops, rests = {}, []
        for e in m:
            if e.tag == "attributes":
                for c in e.findall("clef"):
                    clef[c.get("number") or "1"] = c
            elif e.tag == "note" and e.get("default-y") and e.find("grace") is None:
                staff, y = e.findtext("staff") or "1", float(e.get("default-y"))
                c = clef.get(staff)
                if e.find("rest") is not None:
                    if e.get("print-object") != "no" and e.find("rest").get("measure") != "yes" and e.findtext("type") not in (None, "whole"):
                        rests.append((e, staff, y))
                elif e.find("pitch") is not None and c is not None and c.findtext("sign") in on_line:
                    name, octave = on_line[c.findtext("sign")]
                    step = lambda s, o: "CDEFGAB".index(s) + 7 * o
                    top = step(name, octave + int(c.findtext("clef-octave-change") or 0)) + 2 * (5 - int(c.findtext("line") or 2))
                    tops.setdefault(staff, []).append(round(y - 5 * (step(e.findtext("pitch/step"), int(e.findtext("pitch/octave"))) - top), 1))
        top = {k: max(set(v), key=v.count) for k, v in tops.items()}
        for e, staff, y in rests:
            other = {"1": "2", "2": "1"}[staff]
            if staff in top and other in top and abs(y - (top[other] - 20)) < 1 and abs(y - (top[staff] - 20)) > 45:
                e.find("staff").text = other
        # A voice that has nothing but rests in the measure, put there to fill a staff while the other
        # hand's voice crosses over to it: a rest under notes of that staff says nothing and stands
        # in their way. It is not printed; the rests at the moments without notes are.
        spans, only = [], {}
        for e in m.findall("note"):
            if e.find("chord") is None and e.find("grace") is None:
                v, at = e.findtext("voice") or "1", time_of(m, e)
                only[v] = only.get(v, True) and e.find("rest") is not None
                spans.append((e, v, e.findtext("staff") or "1", at, at + int(e.findtext("duration") or 0)))
        for e, v, staff, a, b in spans:
            if (only[v] and e.find("rest").get("measure") != "yes" and e.findtext("type") is not None and e.get("print-object") != "no"
                    and any(not only[w] and n.find("rest") is None and n.get("print-object") != "no" and st == staff and c < b and a < d
                            # (MuseScore numbers the voices of the upper staff 1 to 4, of the lower 5 to 8)
                            and w.isdigit() and (int(w) - 1) // 4 + 1 != int(st) for n, w, st, c, d in spans)):
                e.set("print-object", "no")
                _FILLERS.setdefault(id(root), (root, []))[1].append((part.get("id"), int(m.get("number"))))


def hairpins_of(part):
    """The hairpins of a part as a file of MuseScore means them, in the order of their beginning:
    [dict(start, stop: the wedges, start_in, stop_in: (measure, direction), kind, above, staff,
    from, to: divisions from the beginning of the part, measure)]. A beginning and its end have one number and stand
    on one side of the staff. None when an end is left without a beginning, or the other way."""
    events, clock = [], 0
    for m in part.findall("measure"):
        t = top = 0
        for el in m:
            if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                t += int(el.findtext("duration") or 0)
            elif el.tag == "backup":
                t -= int(el.findtext("duration") or 0)
            elif el.tag == "forward":
                t += int(el.findtext("duration") or 0)
            elif el.tag == "direction":
                for w in el.iter("wedge"):
                    if w.get("type") != "continue":
                        events.append((clock + t + int(el.findtext("offset") or 0), len(events), w, m, el))
            top = max(top, t)
        clock += top
    events.sort(key=lambda e: e[:2])
    opened, out = {}, []
    for at, _, w, m, d in events:
        key = (w.get("number", "1"), stands_above(d), d.findtext("staff") or "1")
        if w.get("type") == "stop":
            if key not in opened:
                return None
            h = opened.pop(key)
            h.update(stop=w, stop_in=(m, d), to=at)
            out.append(h)
        else:
            if key in opened:
                return None
            opened[key] = dict(start=w, start_in=(m, d), kind=w.get("type"), above=key[1], staff=key[2], measure=int(m.get("number")))
            opened[key]["from"] = at
    return None if opened else sorted(out, key=lambda h: (h["from"], h["to"]))


# ---------------------------------------------------------------- staves that a file took apart

# marks that only say which of the players of a shared staff plays: "a2", "à 2", "1.", "1º" (also
# as MuseScore writes it, a 1 and a raised O), "1., 2."
_ONE_PLAYER = r"[1-9]\s*(?:\.|[oO]\b|º|°)\.?"
PLAYERS_ONLY = re.compile(r"^(?:[aàá]\s*[2-4]\.?|%s(?:\s*(?:,|\+|&|/|-|et|e|and|und)?\s*%s)*)$" % (_ONE_PLAYER, _ONE_PLAYER))
PLAYER_FIRST = re.compile(r"^(?:([1-9])\s*(?:\.|[oO]\b|º|°)\.?|[aàá]\s*[2-4]\b\.?)\s+(\S.*)$")


def voice_events(measure):
    """{voice: [(time, first note, [the notes of the chord])]} of a measure, without grace notes."""
    out, t = {}, 0
    for el in measure:
        if el.tag == "note" and el.find("grace") is None:
            v = el.findtext("voice") or "1"
            if el.find("chord") is not None and out.get(v):
                out[v][-1][2].append(el)
                continue
            out.setdefault(v, []).append((t, el, [el]))
            t += int(el.findtext("duration") or 0)
        elif el.tag == "backup":
            t -= int(el.findtext("duration") or 0)
        elif el.tag == "forward":
            t += int(el.findtext("duration") or 0)
    return out


def drop_voice(m, voice):
    """Take one of the two voices out of a measure; its rests stay where the other voice has a gap.
    False, and nothing changed, where the measure is not full then. The marks stay at their moments;
    the notes that are left take the stems MuseScore gives a single voice."""
    if any(n.find("grace") is not None for n in m.findall("note")):
        return False
    events = voice_events(m)
    long = lambda ev: int(ev[1].findtext("duration") or 0)
    kept = [ev for v, evs in events.items() if v != voice for ev in evs]
    kept += [ev for ev in events[voice] if ev[1].find("rest") is not None and not any(k[0] < ev[0] + long(ev) and ev[0] < k[0] + long(k) for k in kept)]
    kept.sort(key=lambda ev: ev[0])
    if sum(long(ev) for ev in kept) != measure_length(m):
        return False
    marks = [(time_of(m, d), d) for d in m.findall("direction")]
    at = next(i for i, x in enumerate(m) if x.tag in ("note", "backup", "forward", "direction"))
    for x in m.findall("note") + m.findall("backup") + m.findall("forward") + [d for _, d in marks]:
        m.remove(x)
    for n in reversed([n for ev in kept for n in ev[2]]):
        m.insert(at, n)
    for n in m.findall("note"):
        if n.find("voice") is not None:
            n.find("voice").text = "1"
        for s in n.findall("stem"):
            n.remove(s)
    for at, d in marks:
        for off in d.findall("offset"):
            d.remove(off)
        put_at_time(m, d, at, first=False)
    return True


def split_staff_marks(root):
    """A score in which two players of a wind or brass instrument share a staff says who plays:
    "1.", "à 2", "2. Solo". A file made from it can give every player a staff ("Flute 1",
    "Flute 2") and keep the marks. On a staff of one player they say nothing, and a part has none
    of them (as a player's part made from a shared staff has none). So, on a staff whose name
    ends with a number and that has a neighbour of the same name with another number:

    - a mark that only names players is taken out;
    - a mark with an instruction keeps the instruction ("1. Solo" is "Solo"). Where it names
      another player who has a staff, it goes to that staff, to the measure where he enters (this
      one or one of the next two): "4. sourd." was left on the third horn's staff;
    - hairpins of one kind that overlap. Where both staves have the same two, one above the staff
      and one below it, the file has copied both to both: the upper is the first player's, the
      lower the second's. Otherwise he plays one hairpin, from the first beginning to the last end.

    Returns [dict(part_id, name, measure, text, what)]: what was done, for the survey and the review."""
    names = {sp.get("id"): " ".join((sp.findtext("part-name") or "").split()) for sp in root.iter("score-part")}
    numbered = {}
    for part in root.findall("part"):
        pid = part.get("id")
        hit = re.match(r"^(.*?\D)\s*([1-9])$", names.get(pid, ""))
        if hit and one_note_instrument(root, pid) and staff_count(part) == 1:
            numbered[pid] = (hit.group(1).strip().lower(), int(hit.group(2)))
    staff_of = {v: k for k, v in numbered.items()}
    alone = {pid for pid, (base, n) in numbered.items() if not any(b == base and k != n for b, k in numbered.values())}
    parts = {p.get("id"): p for p in root.findall("part")}
    done, moves = [], []
    for pid, (base, own) in numbered.items():
        if pid in alone:
            continue
        part = parts[pid]
        note = lambda m, text, what: done.append(dict(part_id=pid, name=names[pid], measure=int(m.get("number")), text=text, what=what))
        for m in part.findall("measure"):
            for d in list(m.findall("direction")):
                words = [w for w in d.iter("words")]
                text = " ".join(" ".join((w.text or "") for w in words).split())
                if not text:
                    continue
                first = PLAYER_FIRST.match(text)
                if PLAYERS_ONLY.match(text):
                    keep, what = "", "left out"
                elif first:
                    keep = first.group(2)
                    n = int(first.group(1)) if first.group(1) else own
                    other = staff_of.get((base, n)) if n != own else None
                    what = "printed as \"%s\"" % keep
                    if other:
                        moves.append((pid, m, d, text, keep, other, len(done)))
                        what, keep = "moved", ""
                else:
                    continue
                note(m, text, what)
                if what == "moved":
                    continue                    # (taken out below, once the other staff has it)
                put_words(m, d, words, keep)
    for pid, m, d, text, keep, other, k in moves:
        num = int(m.get("number"))
        home = next((x for x in parts[other].findall("measure") if num <= int(x.get("number")) <= num + 2
                     and any(n.find("rest") is None for n in x.findall("note"))), None)
        if home is None:
            done[k]["what"] = "printed as \"%s\" (it names %s, who does not enter there)" % (keep, names[other])
            put_words(m, d, list(d.iter("words")), keep)
            continue
        new = copy.deepcopy(d)
        put_words(None, new, list(new.iter("words")), keep)
        for x in new.findall("offset"):
            new.remove(x)
        new.set("placement", "above")
        first = next(i for i, x in enumerate(home) if x.tag == "note" and x.find("rest") is None)
        if not any(" ".join(words_text(x).split()).lower() == keep.lower() for x in home.findall("direction")):
            home.insert(first, new)
        put_words(m, d, list(d.iter("words")), "")
        done[k]["what"] = "moved to %s, m. %s, as \"%s\"" % (names[other], home.get("number"), keep)
    # The same instruction twice with nothing to play between ("sans sourd." over the rests of one
    # measure and again under the first note of the next: once for each player of the shared staff).
    for pid in numbered:
        if pid in alone:
            continue
        said = {}
        for m in parts[pid].findall("measure"):
            num = int(m.get("number"))
            for el in list(m):
                if el.tag == "note" and el.find("rest") is None:
                    said.clear()
                text = " ".join(words_text(el).split()) if el.tag == "direction" else ""
                if not text or is_system_text(el) or any(x.tag != "words" for dt in el.findall("direction-type") for x in dt):
                    continue
                if num - said.get(text.lower(), -9) <= 2:
                    m.remove(el)
                    done.append(dict(part_id=pid, name=names[pid], measure=num, text=text, what="left out: said in m. %d, with nothing to play between" % said[text.lower()]))
                else:
                    said[text.lower()] = num
    # Two voices on the staff of one player: what the other player of the shared staff had there. Two
    # that are the same note for note are one; a voice of rests beside a voice that plays is none.
    # (Two different lines are not touched: survey_score.py names them, for the score is wrong there.)
    if len(alone) < len(numbered):
        for pid in names:
            one = pid not in alone if pid in numbered else (pid in parts and one_note_instrument(root, pid) and staff_count(parts[pid]) == 1
                                                            and not re.search(r"\d", names[pid]) and not names[pid].rstrip().endswith("s"))
            if not one:
                continue
            for m in parts[pid].findall("measure"):
                lines_ = {v: [(at, int(n.findtext("duration") or 0), sorted((x.findtext("pitch/step") or "", x.findtext("pitch/alter") or "0", x.findtext("pitch/octave") or "")
                                                                           for x in chord if x.find("rest") is None)) for at, n, chord in ev]
                          for v, ev in voice_events(m).items()}
                if len(lines_) != 2:
                    continue
                a, b = sorted(lines_)
                rests_only = [v for v in (a, b) if not any(t for _, _, t in lines_[v])]
                gone = b if lines_[a] == lines_[b] else rests_only[0] if len(rests_only) == 1 else None
                if gone is None or not drop_voice(m, gone):
                    continue
                done.append(dict(part_id=pid, name=names[pid], measure=int(m.get("number")), text="second voice" if gone == b else "first voice",
                                 what="left out: %s" % ("the same notes as the first" if not rests_only else "nothing but rests, beside the notes")))
    # hairpins of one kind that overlap on the staff of one player: he plays one
    same = lambda a, b: all(a[k] == b[k] for k in ("kind", "above", "from", "to"))
    lines = {pid: hairpins_of(parts[pid]) or [] for pid in numbered if pid not in alone}
    copied = {pid: [dict(h) for h in hs] for pid, hs in lines.items()}     # (as the file has them: the lists change below)
    unit = {pid: divisions(parts[pid]) for pid in lines}
    for pid, pairs in lines.items():
        base, own = numbered[pid]
        near = [copied[k] for k, (b, n) in numbered.items() if b == base and k != pid and k in lines and unit[k] == unit[pid]]
        gone = []
        for i, a in enumerate(pairs):
            for b in pairs[i + 1:]:
                if a["kind"] != b["kind"] or a["staff"] != b["staff"] or not (a["from"] < b["to"] and b["from"] < a["to"]) or a in gone or b in gone:
                    continue
                if a["above"] != b["above"] and any(any(same(a, x) for x in other) and any(same(b, x) for x in other) for other in near):
                    drop = b if a["above"] == (own % 2 == 1) else a
                    gone.append(drop)
                    done.append(dict(part_id=pid, name=names[pid], measure=drop["measure"], text=drop["kind"],
                                     what="left out: the hairpin %s the staff is the other player's" % ("above" if drop["above"] else "below")))
                elif b["to"] <= a["to"]:
                    gone.append(b)
                    done.append(dict(part_id=pid, name=names[pid], measure=b["measure"], text=b["kind"], what="left out: it lies inside another of its kind"))
                else:                           # one goes on where the other ends: one hairpin over both
                    take_out(b["start"], b["start_in"])
                    take_out(a["stop"], a["stop_in"])
                    b["stop"].set("number", a["start"].get("number", "1"))
                    if a["above"] != b["above"]:
                        for _, d in (a["start_in"], b["stop_in"]):
                            d.set("placement", "below")
                    a.update(stop=b["stop"], stop_in=b["stop_in"], to=b["to"])
                    b["from"] = b["to"]
                    done.append(dict(part_id=pid, name=names[pid], measure=a["measure"], text=a["kind"],
                                     what="joined with the one that begins in m. %d and goes on where it ends" % b["measure"]))
        for h in gone:
            take_out(h["start"], h["start_in"])
            take_out(h["stop"], h["stop_in"])
        # what is left above the staff stood there to tell the players apart: under the staff, like any dynamic
        for h in pairs:
            if h["above"] and h not in gone:
                for _, d in (h["start_in"], h["stop_in"]):
                    if all(x.tag == "wedge" for dt in d.findall("direction-type") for x in dt):
                        d.set("placement", "below")
    return done


def take_out(mark, place):
    """Take one mark out of its direction (place: the measure and the direction), and the
    direction out of the measure when nothing else is in it."""
    m, d = place
    for dt in d.findall("direction-type"):
        if mark in list(dt):
            dt.remove(mark)
            if not len(dt):
                d.remove(dt)
    if d.find("direction-type") is None and d in list(m):
        m.remove(d)


def put_words(m, d, words, text):
    """Give a direction the one text `text` in the look of the word that carries letters; with no
    text the words go, and the direction with them (out of measure m) when nothing else is in it."""
    lead = max(words, key=lambda w: sum(c.isalpha() for c in (w.text or ""))) if text else None
    for w in words:
        if w is lead:
            w.text = text
            continue
        for dt in d.findall("direction-type"):
            if w in list(dt):
                dt.remove(w)
                if not len(dt):
                    d.remove(dt)
    if m is not None and d.find("direction-type") is None and d in list(m):
        m.remove(d)


def split_marks(root, part_id=None):
    """What split_staff_marks did in a score read_score has read; for one staff, or for all."""
    kept = _SPLIT.get(id(root))
    return [x for x in (kept[1] if kept else []) if part_id is None or x["part_id"] == part_id]


# ---------------------------------------------------------------- one player out of a shared staff

# "a2", "1.", and "1." with the instrument before it ("Hn 1.", "Cl. 2.")
PLAYER_MARK = re.compile(r"^(?:a\s*2|(?:(?:Fl|Ob|Cl|Kl|Bsn|Bn|Fg|Fag|Hn|Hr|Cor|Tpt|Trp|Tr|Tbn|Trb|Pos)\.?\s*)?(\d+)\.)$", re.I)


def staff_players(name):
    """Player numbers in the name of a staff: 'Horn 1 & 3 in F' -> [1, 3], 'Trombone 1-2' -> [1, 2]."""
    return [int(x) for x in re.findall(r"\d+", re.split(r"\s+in\s+", " ".join(name.split()))[0])]


def to_rest(note):
    """The rest that stands where a note of the other player was."""
    r = ET.Element("note")
    sub(r, "rest")
    for tag in ("duration", "voice", "type", "dot", "time-modification"):
        for x in note.findall(tag):
            r.append(copy.deepcopy(x))
    return r


def reduce_chord(measure, group, top):
    """Keep one note of a chord: the first note of the chord keeps the rhythm, beams, slurs and
    articulations, and takes the pitch, accidental and ties of the chosen note."""
    height = lambda n: (int(n.findtext("pitch/octave")), STEP[n.findtext("pitch/step")], float(n.findtext("pitch/alter") or 0))
    chosen = max(group, key=height) if top else min(group, key=height)
    head = group[0]
    if chosen is not head:
        head[list(head).index(head.find("pitch"))] = copy.deepcopy(chosen.find("pitch"))
        for x in head.findall("tie") + head.findall("accidental"):
            head.remove(x)
        at = list(head).index(head.find("duration")) + 1
        for x in reversed(chosen.findall("tie")):
            head.insert(at, copy.deepcopy(x))
        if chosen.find("accidental") is not None:
            later = [i for i, x in enumerate(head) if x.tag in ("time-modification", "stem", "notehead", "staff", "beam", "notations", "lyric")]
            head.insert(later[0] if later else len(head), copy.deepcopy(chosen.find("accidental")))
        nt = head.find("notations")
        for x in (nt.findall("tied") if nt is not None else []):
            nt.remove(x)
        ties = chosen.findall("notations/tied")
        if ties:
            if nt is None:
                nt = sub(head, "notations")
            for x in reversed(ties):
                nt.insert(0, copy.deepcopy(x))
        elif nt is not None and not len(nt):
            head.remove(nt)
    # A slur belongs to the chord, whichever of its notes the file hangs it on (one program writes
    # the start on the lowest note and the end on the highest): the note that stays keeps it.
    have = {(x.get("type"), x.get("number") or "1") for x in head.findall("notations/slur")}
    for n in group[1:]:
        for x in n.findall("notations/slur"):
            if (x.get("type"), x.get("number") or "1") not in have:
                nt = head.find("notations")
                if nt is None:
                    nt = ET.Element("notations")
                    later = [i for i, y in enumerate(head) if y.tag in ("lyric", "play", "listen")]
                    head.insert(later[0] if later else len(head), nt)
                nt.append(copy.deepcopy(x))
                have.add((x.get("type"), x.get("number") or "1"))
    for n in group[1:]:
        measure.remove(n)


def stands_above(d):
    """Whether a direction stands above its staff: its placement, or a default-y above the top line."""
    if d.get("placement") in ("above", "below"):
        return d.get("placement") == "above"
    ys = [float(e.get("default-y")) for e in d.iter() if e.get("default-y")]
    return bool(ys) and min(ys) > 0


def drop_wedge_end(measures, k, after, number):
    """The end of the hairpin `number` that begins in measure k after child index `after`: taken
    out of a later measure, or returned when it stands in measure k itself (the caller leaves it out)."""
    for j in range(k, len(measures)):
        for x in list(measures[j])[after + 1 if j == k else 0:]:
            w = x.find("direction-type/wedge") if x.tag == "direction" else None
            if w is not None and w.get("number", "1") == number:
                if w.get("type") != "stop":
                    return None                 # (a new hairpin of that number begins first: nothing to end)
                if j == k:
                    return x
                measures[j].remove(x)
                return None
    return None


def after_graces(measure):
    """The played grace notes of a measure that are written after their note: a note of their
    voice stands before them in the measure, and none after them (the end of a trill)."""
    notes = [n for n in measure.findall("note") if n.find("cue") is None]
    main = lambda n, voice: n.find("grace") is None and n.find("rest") is None and (n.findtext("voice") or "1") == voice
    return [n for i, n in enumerate(notes) if n.find("grace") is not None
            and any(main(y, n.findtext("voice") or "1") for y in notes[:i])
            and not any(main(y, n.findtext("voice") or "1") for y in notes[i + 1:])]


def remove_after_graces(part, numbers):
    """The plan's grace_after_remove: the grace notes after their note leave those measures. A slur
    that had one end on such a note goes with it (its other end in the same measure or the next).
    Returns (the measures where grace notes were left out, the measures where none was found)."""
    done, not_found = [], []
    measures = part.findall("measure")
    for num in numbers:
        at = next((i for i, m in enumerate(measures) if m.get("number") == str(num)), None)
        gone = after_graces(measures[at]) if at is not None else []
        for n in gone:
            for sl in n.findall("notations/slur"):
                other = "stop" if sl.get("type") == "start" else "start"
                near = measures[at:at + 2] if other == "stop" else measures[at:at + 1]
                pair = [(y, nt, q) for m in near for y in m.findall("note") if y is not n and y not in gone
                        for nt in y.findall("notations") for q in nt.findall("slur")
                        if q.get("type") == other and (q.get("number") or "1") == (sl.get("number") or "1")]
                if pair:
                    y, nt, q = pair[0] if other == "stop" else pair[-1]
                    nt.remove(q)
                    if not len(nt):
                        y.remove(nt)
            measures[at].remove(n)
        (done if gone else not_found).append(num)
    return done, not_found


def player_trill_lines(part):
    """After a shared staff is taken apart, the wavy line of a trill can be left with one end: a
    score's file ends the line on the last note of the staff under it, which can be a note of
    the other player. MuseScore draws a line that has no end from the beginning of the part to
    its trill, over every system. A line that begins on a note of the player ends with the last
    note the player holds from it (the end of its ties; the trilled note itself where it is not
    tied); an end with no beginning before it is taken out.
    Returns (the measures where a line got its end, the measures where an end was taken out)."""
    ended, dropped, open_ = [], [], {}
    notes = [(int(m.get("number")), n) for m in part.findall("measure") for n in m.findall("note") if n.find("cue") is None]

    def same(a, b):
        return a.find("pitch") is not None and b.find("pitch") is not None and (a.findtext("voice") or "1") == (b.findtext("voice") or "1") \
            and [a.findtext("pitch/" + x) for x in ("step", "alter", "octave")] == [b.findtext("pitch/" + x) for x in ("step", "alter", "octave")]

    def end(k):
        i, w = open_.pop(k)
        first = i
        while any(t.get("type") == "start" for t in notes[i][1].findall("notations/tied")):
            nxt = next((j for j in range(i + 1, len(notes)) if same(notes[i][1], notes[j][1])
                        and any(t.get("type") == "stop" for t in notes[j][1].findall("notations/tied"))), None)
            if nxt is None:
                break
            i = nxt
        n = notes[i][1]
        nt = n.find("notations")
        if nt is None:
            nt = sub(n, "notations")
        orn = nt.find("ornaments")
        if orn is None:
            orn = sub(nt, "ornaments")
        stop = sub(orn, "wavy-line", type="stop")
        if w.get("number"):
            stop.set("number", w.get("number"))
        ended.append(notes[first][0])

    for i, (num, n) in enumerate(notes):
        for nt in n.findall("notations"):
            for orn in nt.findall("ornaments"):
                for w in orn.findall("wavy-line"):
                    k = w.get("number") or "1"
                    if w.get("type") == "start":
                        if k in open_:
                            end(k)
                        open_[k] = (i, w)
                    elif w.get("type") == "stop":
                        if k in open_:
                            del open_[k]
                        else:
                            orn.remove(w)
                            dropped.append(num)
                if not len(orn):
                    nt.remove(orn)
            if not len(nt):
                n.remove(nt)
    for k in list(open_):
        end(k)
    return ended, dropped


def orphan_slurs(part, touched):
    """After a shared staff is taken apart, a slur can be left with one end: it began on a note of
    both players and ended in the other player's line, or the other way round. MuseScore draws
    such a start on to the next end of any slur, over rests and all. Taken out are: an end with
    no start before it; and a start, in one of the measures `touched` (those that were taken
    apart), that meets a rest of its own voice, a new start of its number or the end of the part
    before its end. (A slur that crosses a rest in measures the score has as they are is the
    score's own and stays.) Returns the measures where a slur was taken out."""
    out, open_ = [], {}

    def close(k, at_voice=None):
        keep = []
        for nt, sl, at, voice in open_.get(k, []):
            if at in touched and (at_voice is None or voice == at_voice):
                nt.remove(sl)
                out.append(at)
            else:
                keep.append((nt, sl, at, voice))
        open_[k] = keep

    for m in part.findall("measure"):
        num = int(m.get("number"))
        for n in m.findall("note"):
            if n.find("cue") is not None:
                continue
            voice = n.findtext("voice") or "1"
            if n.find("rest") is not None:
                if n.get("print-object") != "no":
                    for k in list(open_):
                        close(k, voice)
                continue
            nt = n.find("notations")
            slurs = nt.findall("slur") if nt is not None else []
            for sl in [x for x in slurs if x.get("type") == "stop"]:
                k = sl.get("number") or "1"
                if open_.get(k):
                    open_[k].pop()
                else:
                    nt.remove(sl)
                    out.append(num)
            for sl in [x for x in slurs if x.get("type") == "start"]:
                k = sl.get("number") or "1"
                close(k)                        # a start of this number still open: it has lost its end
                open_.setdefault(k, []).append((nt, sl, num, voice))
    for k in list(open_):
        for nt, sl, at, voice in open_[k]:
            nt.remove(sl)
            out.append(at)
    for n in part.iter("note"):
        nt = n.find("notations")
        if nt is not None and not len(nt):
            n.remove(nt)
    return sorted(set(out))


def slurs_over_ties(part, touched):
    """A slur from a note to the note it is tied to, in a measure that was taken apart: the file writes
    the slur of the upper player on the lower note of the chord, whose player has the tie. In his
    part it would arch over his tie and say nothing. Returns the measures."""
    out, notes = [], []
    for m in part.findall("measure"):
        for n in m.findall("note"):
            if n.find("grace") is None and n.find("cue") is None and n.find("chord") is None and n.get("print-object") != "no":
                notes.append((int(m.get("number")), n))
    same = lambda a, b: all(a.findtext("pitch/" + t) == b.findtext("pitch/" + t) for t in ("step", "alter", "octave"))
    for (num, a), (_, b) in zip(notes, notes[1:]):
        if num not in touched or a.find("pitch") is None or b.find("pitch") is None or not same(a, b) \
                or not any(t.get("type") == "start" for t in a.findall("tie")):
            continue
        for sl in [x for x in a.findall("notations/slur") if x.get("type") == "start"]:
            end = next((x for x in b.findall("notations/slur") if x.get("type") == "stop" and x.get("number", "1") == sl.get("number", "1")), None)
            if end is not None:
                a.find("notations").remove(sl)
                b.find("notations").remove(end)
                out.append(num)
    for n in part.iter("note"):
        nt = n.find("notations")
        if nt is not None and not len(nt):
            n.remove(nt)
    return out


def player_spans(m):
    """[(start, end)] of the notes a player has in a measure of his part, in divisions."""
    spans, t, last = [], 0, 0
    for e in m:
        if e.tag == "note":
            if e.find("grace") is not None:
                continue
            d = int(e.findtext("duration") or 0)
            on = last if e.find("chord") is not None else t
            if e.find("chord") is None:
                last, t = t, t + d
            if e.find("rest") is None and e.find("cue") is None and e.get("print-object") != "no":
                spans.append((on, on + d))
        elif e.tag == "backup":
            t -= int(e.findtext("duration") or 0)
        elif e.tag == "forward":
            t += int(e.findtext("duration") or 0)
    return spans


def dynamics_to_notes(part, others):
    """In the part of one player of a shared staff: a dynamic that stands where he rests while the
    other player has a note (written at the other's note, or for both where the first of them
    comes in) goes to his next note of the measure, as a dynamic at the end of a measure of rest
    goes to the entrance. One that has another dynamic between it and that note stays. A dynamic
    the score sets in a rest of both players is left where it is. others: {measure: [(from, to)]}
    where the other player has notes. Returns the measures."""
    out = []
    for m in part.findall("measure"):
        spans = player_spans(m)
        theirs = others.get(m.get("number"), [])
        if not spans or not theirs:
            continue
        for d in list(m.findall("direction")):
            if d.find("direction-type/dynamics") is None or d.find("direction-type/wedge") is not None or words_text(d):
                continue
            at = time_of(m, d)
            later = sorted(lo for lo, hi in spans if lo > at)
            if any(lo <= at < hi for lo, hi in spans) or not later or not any(lo <= at < hi for lo, hi in theirs):
                continue
            more = [time_of(m, x) for x in m.findall("direction") if x is not d and x.find("direction-type/dynamics") is not None]
            if any(at < o <= later[0] for o in more):
                continue
            m.remove(d)
            for off in d.findall("offset"):
                d.remove(off)
            put_at_time(m, d, later[0])
            out.append(int(m.get("number")))
    return sorted(set(out))


def hairpins_to_notes(part, others):
    """In the part of one player of a shared staff: a hairpin that begins in a rest of his while the
    other player has a note begins at his next note of the measure, and one that ends in a rest
    after his last note of the measure, the other player still playing, ends where that note
    ends (it was drawn to the length of the other player's line). Only where the hairpin keeps
    a length. others: {measure: [(from, to)]} where the other player has notes. Returns the measures."""
    out = []
    ends = {}                                   # number of a running hairpin -> (measure, time) of its start
    for m in part.findall("measure"):
        spans = player_spans(m)
        theirs = others.get(m.get("number"), [])
        for d in list(m.findall("direction")):
            w = d.find("direction-type/wedge")
            if w is None or len(d.findall("direction-type")) != 1:
                continue
            at, num = time_of(m, d), w.get("number", "1")
            if w.get("type") in ("crescendo", "diminuendo"):
                later = sorted(lo for lo, hi in spans if lo > at)
                stop = next((time_of(m, x) for x in m.findall("direction") if x.find("direction-type/wedge") is not None
                             and x.find("direction-type/wedge").get("type") == "stop"
                             and x.find("direction-type/wedge").get("number", "1") == num and time_of(m, x) > at), None)
                if (spans and not any(lo <= at < hi for lo, hi in spans) and later and (stop is None or stop > later[0])
                        and any(lo <= at < hi for lo, hi in theirs)):
                    m.remove(d)
                    for off in d.findall("offset"):
                        d.remove(off)
                    put_at_time(m, d, later[0], first=False)
                    out.append(int(m.get("number")))
                    at = later[0]
                ends[num] = (m, at)
            elif w.get("type") == "stop":
                begun = ends.pop(num, None)
                before = [hi for lo, hi in spans if lo < at]
                if before and max(before) < at and not any(lo <= at - 1 < hi for lo, hi in spans) \
                        and any(lo <= at - 1 < hi for lo, hi in theirs) \
                        and (begun is None or begun[0] is not m or begun[1] < max(before)):
                    to = max(before)
                    m.remove(d)
                    for off in d.findall("offset"):
                        d.remove(off)
                    put_at_time(m, d, to)
                    out.append(int(m.get("number")))
    return sorted(set(out))


def drop_unseen_voices(part):
    """In the part of one player of a shared staff: a voice of rests that the score hides (a filler of the
    other player's) goes, where one voice that is seen fills the measure. Left in, MuseScore takes
    the measure for one of two voices and moves the player's own rests off the middle of the staff."""
    for m in part.findall("measure"):
        notes = m.findall("note")
        seen = {x.findtext("voice") or "1" for x in notes if x.get("print-object") != "no" and x.find("chord") is None}
        unseen = [x for x in notes if x.get("print-object") == "no"]
        if len(seen) != 1 or not unseen or m.find("forward") is not None or any(x.find("rest") is None for x in unseen):
            continue
        voice = next(iter(seen))
        if any((x.findtext("voice") or "1") == voice for x in unseen):
            continue
        filled = sum(int(x.findtext("duration") or 0) for x in notes if x.find("chord") is None and x.find("grace") is None
                     and (x.findtext("voice") or "1") == voice)
        if filled != measure_length(m):
            continue
        marks = [(time_of(m, d), d) for d in m.findall("direction")]
        for x in unseen + m.findall("backup") + [d for _, d in marks]:
            m.remove(x)
        for x in m.findall("note"):
            if x.find("voice") is not None:
                x.find("voice").text = "1"
        for at, d in marks:
            for off in d.findall("offset"):
                d.remove(off)
            put_at_time(m, d, at, first=False)


def mend_rests(m, div):
    """In a 4/4 measure of one voice, in which rests stand where the other player had notes: every run of
    rests is written as rests are written, a half rest only on the first or third beat, in place of
    four eighth rests or a dotted half rest. Only plain rests (no fermata, no tuplet) are touched."""
    if measure_length(m) != 4 * div or m.find("forward") is not None:
        return
    back = next((i for i, x in enumerate(m) if x.tag == "backup"), len(m))
    if any(x.tag == "note" and x.get("print-object") != "no" for x in list(m)[back:]):
        return                                      # (after a backup only rests that the score hides may follow)
    runs, run, t = [], [], 0
    for x in list(m)[:back] + [None]:
        plain = (x is not None and x.tag == "note" and x.find("rest") is not None and x.find("notations") is None
                 and x.find("time-modification") is None and x.find("cue") is None and x.get("print-object") != "no")
        if plain:
            run.append((t, x))
        elif run:
            runs.append(run)
            run = []
        if x is not None and x.tag == "note" and x.find("chord") is None and x.find("grace") is None:
            t += int(x.findtext("duration") or 0)
    for run in runs:
        at, length = run[0][0], sum(int(x.findtext("duration") or 0) for _, x in run)
        if length == 4 * div:
            continue                                # (a whole measure of rest is dealt with elsewhere)
        new, pos, left = [], at, length
        while left > 0:
            size = next((q for q in (2, 1, 0.5, 0.25) if q * div <= left and float(q * div).is_integer() and pos % int(q * div) == 0), None)
            if size is None:
                break
            new += rests_for(int(size * div), div, run[0][1].findtext("voice") or "1")
            pos, left = pos + int(size * div), left - int(size * div)
        if left or len(new) >= len(run) and all(x.find("type") is not None for _, x in run):
            continue
        i = list(m).index(run[0][1])
        for _, x in run:
            m.remove(x)
        for k, r in enumerate(new):
            m.insert(i + k, r)


def mend_beams(m, cue=False):
    """Where notes of another voice have come into a line, a beam can be left without its first or
    last note. The notes that follow one another under a beam are made one whole beam again
    (the first begins it, the last ends it); a note left alone under a beam has its flag.
    m: a measure, whose played notes are mended; or, with cue, the notes and rests of a cue in
    the order written (a note the plan leaves out is a rest there, and breaks the beam)."""
    run = []

    def flush():
        if len(run) == 1:
            for b in run[0].findall("beam"):
                run[0].remove(b)
        for k, n in enumerate(run if len(run) > 1 else []):
            first = next(b for b in n.findall("beam") if b.get("number", "1") == "1")
            first.text = "begin" if k == 0 else "end" if k == len(run) - 1 else "continue"
        # the beams under the first (sixteenths and shorter): each stretch of them is whole again
        # too, and one left alone is a hook toward the notes it stands with
        for level in sorted({b.get("number") for n in run for b in n.findall("beam")} - {"1", None}) if len(run) > 1 else []:
            group = []

            def close():
                if len(group) == 1:
                    group[0][1].text = "forward hook" if group[0][0] == 0 else "backward hook"
                for j, (_, b) in enumerate(group if len(group) > 1 else []):
                    b.text = "begin" if j == 0 else "end" if j == len(group) - 1 else "continue"
                del group[:]
            for k, n in enumerate(run):
                b = next((b for b in n.findall("beam") if b.get("number") == level), None)
                if b is None or "hook" in (b.text or ""):
                    close()
                    continue
                if b.text == "begin":
                    close()
                group.append((k, b))
                if b.text == "end":
                    close()
            close()
        del run[:]

    for n in (m if cue else m.findall("note")):
        if n.find("chord") is not None or n.find("grace") is not None or (n.find("cue") is not None) != cue:
            continue
        b = next((b for b in n.findall("beam") if b.get("number", "1") == "1"), None)
        if b is None or n.find("rest") is not None:
            flush()
            continue
        if b.text == "begin":
            flush()
        run.append(n)
        if b.text == "end":
            flush()
    flush()


def staff_voices(m):
    """The voices of a measure of a shared staff: those with notes; and, when only one has notes,
    those the score shows (a voice of nothing but rests that the score shows is a player who
    rests there: the first voice a whole rest, the second the notes of the second player)."""
    voices = sorted({x.findtext("voice") or "1" for x in m.findall("note") if x.find("rest") is None})
    shown = sorted({x.findtext("voice") or "1" for x in m.findall("note") if x.get("print-object") != "no"})
    return shown if len(voices) == 1 and len(shown) > 1 else voices


def staff_events(m):
    """[(onset, length, voice, [the note, or the notes of the chord])] of the notes and rests of a
    measure, in the order of the file, grace notes left out."""
    out, t = [], 0
    for x in m:
        if x.tag == "note":
            if x.find("grace") is not None:
                continue
            d = int(x.findtext("duration") or 0)
            if x.find("chord") is not None and out:
                out[-1][3].append(x)
                continue
            out.append((t, d, x.findtext("voice") or "1", [x]))
            t += d
        elif x.tag == "backup":
            t -= int(x.findtext("duration"))
        elif x.tag == "forward":
            t += int(x.findtext("duration"))
    return out


def joined_chords(m, keep):
    """Where the two voices of a shared staff come together: a chord in the other voice, at a
    time when the voice `keep` shows nothing (a rest the score hides, or no rest at all), is
    both players on one stem, and each has his note of it. Returns those chords as
    [(onset, length, [notes])]."""
    events = staff_events(m)
    mine = [(on, on + d) for on, d, v, g in events
            if v == keep and d and (g[0].find("rest") is None or g[0].get("print-object") != "no")]
    return [(on, d, g) for on, d, v, g in events
            if v != keep and len(g) > 1 and g[0].find("rest") is None and d
            and not any(a < on + d and on < b for a, b in mine)]


def player_sounds(m, upper):
    """[(from, to)] in divisions where one player of a shared staff has notes in a measure, by the
    voices alone (the marks "1." and "a2" are not read here)."""
    voices = staff_voices(m)
    events = staff_events(m)
    if len(voices) < 2:
        return [(on, on + d) for on, d, v, g in events if g[0].find("rest") is None]
    keep = voices[0] if upper else voices[-1]
    return sorted([(on, on + d) for on, d, v, g in events if v == keep and g[0].find("rest") is None]
                  + [(on, on + d) for on, d, g in joined_chords(m, keep)])


def take_player(part, numbers, player):
    """Reduce a staff that two players share to the line of one of them. Returns a report.

    How the score says who plays (a common convention):
      "a2"             both players, until the next mark
      "1." or "3."     that player alone, until the next mark
      a two-note chord the upper player has the upper note, the lower player the lower one
      two voices       the upper player has the first voice, the lower player the second;
                       where one voice shows nothing and the other has a chord, the two have
                       come together on one stem, and each player has his note of the chord;
                       a rest of his voice that the score hides (one rest serves both voices
                       there) is printed in his part

    With two voices the dynamics and hairpins are given out too. Of two that stand above and
    below the staff at one moment, the upper is the upper player's and the lower the lower
    player's. One above the staff alone is the upper player's. A hairpin under which this player
    has no note is not his. A dynamic that stands where he rests is not his when another dynamic
    takes its place before he plays again: one at or before his next note of the measure, or,
    after his last note, one at the start of the next measure. The rest are for both.

    The marks themselves are removed. Where only the other player plays, this player has rests,
    and a measure left without notes becomes a bar rest and loses its dynamics and hairpins.
    Stems are left to the renderer wherever a chord or a voice was taken apart.

    The report lists the measures where something was done, and under "unclear" the measures
    where a single line follows a divided passage with no new mark: there the last mark is taken
    to hold, which should be checked against the score.
    """
    upper = numbers.index(player) == 0
    rep = dict(player=player, shares_staff_with=[x for x in numbers if x != player], marks_removed=[], chords_reduced=[],
               voices_split=[], voices_joined=[], silent_for_other_player=[], partly_silent=[], unclear=[], marks_of_other_player=[], words_of_other_player=[], slurs_left_out=[])
    state, after_division, dropped_wedges = "both", False, set()
    measures = part.findall("measure")
    # where the other player has notes, measure by measure, before anything is taken apart
    others = {m.get("number"): player_sounds(m, not upper) for m in measures}
    for index, m in enumerate(measures):
        num = int(m.get("number"))
        had_notes = any(x.find("rest") is None for x in m.findall("note"))
        length = sum(int(x.findtext("duration")) for x in m.findall("note")
                     if x.find("chord") is None and x.find("grace") is None and (x.findtext("voice") or "1") == (m.findtext("note/voice") or "1"))
        voices = staff_voices(m)
        if len(voices) > 1:
            # two voices: rebuild the measure from the voice of this player, text at its place in time
            keep = voices[0] if upper else voices[-1]
            lead = [x for x in m if x.tag in ("attributes", "print") or (x.tag == "barline" and x.get("location") == "left")]
            tail = [x for x in m if x.tag == "barline" and x.get("location") not in ("left", "middle")]
            inside = [(onset_of(m, x), 0, i, x) for i, x in enumerate(m) if x.tag == "barline" and x.get("location") == "middle"]
            joined = joined_chords(m, keep)
            taken = {id(n) for on, d, g in joined for n in g}
            sounds = player_sounds(m, upper)
            marks = [(time_of(m, d), "wedge" if d.find("direction-type/wedge") is not None else "dynamics", stands_above(d))
                     for d in m.findall("direction")
                     if d.find("direction-type/dynamics") is not None
                     or (d.find("direction-type/wedge") is not None and d.find("direction-type/wedge").get("type") != "stop")]
            nxt = measures[index + 1] if index + 1 < len(measures) else None
            next_has_dynamic = nxt is not None and any(d.find("direction-type/dynamics") is not None and time_of(nxt, d) == 0
                                                       for d in nxt.findall("direction"))

            def under_hairpin(i, number, on):
                """Whether this player has a note between a hairpin's start (child i of this measure) and its end."""
                for j in range(index, len(measures)):
                    mj = measures[j]
                    end = None
                    for y in list(mj)[i + 1 if j == index else 0:]:
                        wy = y.find("direction-type/wedge") if y.tag == "direction" else None
                        if wy is not None and wy.get("number", "1") == number:
                            end = time_of(mj, y) if wy.get("type") == "stop" else 0
                            break
                    a = on if j == index else 0
                    for lo, hi in (sounds if j == index else player_sounds(mj, upper)):
                        if hi > a and (end is None or lo < end):
                            return True
                    if end is not None:
                        return False
                return False

            def other_players(i, x):
                dyn, w = x.find("direction-type/dynamics"), x.find("direction-type/wedge")
                if dyn is None and (w is None or w.get("type") == "stop"):
                    return False
                on, kind, above = time_of(m, x), "wedge" if w is not None else "dynamics", stands_above(x)
                if (on, kind, not above) in marks:
                    return above != upper       # one above and one below: one for each player
                if dyn is not None:
                    # the same dynamic again in one measure, at a note where the other player comes in after
                    # a rest: written for him; this player has had it
                    said = mark_text(x)
                    before = [time_of(m, d) for d in m.findall("direction") if d is not x and d.find("direction-type/dynamics") is not None
                              and time_of(m, d) < on]
                    same = [time_of(m, d) for d in m.findall("direction") if d is not x and mark_text(d) == said and time_of(m, d) < on]
                    theirs = player_sounds(m, not upper)
                    if same and max(before) == max(same) and any(lo <= max(same) < hi for lo, hi in sounds) \
                            and not any(lo <= max(same) < hi for lo, hi in theirs) and any(lo == on for lo, hi in theirs):
                        return True
                if x.findtext("voice") == keep:
                    return False
                if above and not upper:
                    return True
                if w is not None:
                    return not under_hairpin(i, w.get("number", "1"), on)
                if any(lo <= on < hi for lo, hi in sounds):
                    return False
                later = [lo for lo, hi in sounds if lo > on]
                if not later:
                    return next_has_dynamic     # the dynamic of his next measure takes its place
                return any(k == "dynamics" and on < t <= min(later) for t, k, a in marks)

            events, t, pending, ends = list(inside), 0, [], []
            for i, x in enumerate(m):
                if x.tag == "direction":
                    if any(x is e for e in ends):
                        continue                # the end of a hairpin that was left out
                    if other_players(i, x):
                        w = x.find("direction-type/wedge")
                        if w is not None:
                            ends.append(drop_wedge_end(measures, index, i, w.get("number", "1")))
                        rep["marks_of_other_player"].append(num)
                        continue
                    events.append((onset_of(m, x), 0, i, x))
                elif x.tag == "note":
                    chord = x.find("chord") is not None
                    at = t if not chord else t - int(x.findtext("duration") or 0)
                    if id(x) in taken:
                        # a chord of both players: it comes into this player's line (and is reduced below)
                        events.append((at, 1, i, x))
                    elif (x.findtext("voice") or "1") == keep:
                        hidden = x.find("rest") is not None and x.get("print-object") == "no"
                        if not (hidden and any(on < at + int(x.findtext("duration") or 0) and at < on + d for on, d, g in joined)):
                            if hidden:
                                # a rest the score hides because the other voice shows one at that
                                # moment: in this player's part it is his rest, and is printed
                                del x.attrib["print-object"]
                            events.append((at, 1, i, x))
                    if not chord and x.find("grace") is None:
                        t += int(x.findtext("duration") or 0)
                elif x.tag == "backup":
                    t -= int(x.findtext("duration"))
                elif x.tag == "forward":
                    # a forward without a voice of its own belongs to the voice it continues (the note
                    # before it since the last backup), else to the voice of the note after it
                    before = None
                    for y in reversed(list(m)[:i]):
                        if y.tag == "backup":
                            break
                        if y.tag == "note":
                            before = y
                            break
                    following = next((y for y in list(m)[i + 1:] if y.tag == "note"), None)
                    near = before if before is not None else following
                    if (x.findtext("voice") or (near.findtext("voice") if near is not None else None) or "1") == keep \
                            and not any(on < t + int(x.findtext("duration")) and t < on + d for on, d, g in joined):
                        gap = ET.Element("note")
                        sub(gap, "rest")
                        sub(gap, "duration", x.findtext("duration"))
                        sub(gap, "voice", keep)
                        events.append((t, 1, i, gap))
                    t += int(x.findtext("duration"))
            # the time this voice leaves empty (a voice that begins in the middle of the measure: Sibelius
            # 26 writes no rest before it) becomes a rest of this player
            whole = max([0] + [ev[0] + int(ev[3].findtext("duration") or 0) for ev in events if ev[1] == 1]
                        + [sum(int(x.findtext("duration") or 0) for x in m.findall("note")
                               if x.find("chord") is None and x.find("grace") is None and (x.findtext("voice") or "1") == v) for v in voices])
            cursor, gaps = 0, []
            for on, kind, i, x in sorted(events, key=lambda e: e[:3]):
                if kind != 1 or x.find("chord") is not None or x.find("grace") is not None:
                    continue
                if on > cursor:
                    gaps.append((cursor, on - cursor, i))
                cursor = max(cursor, on + int(x.findtext("duration") or 0))
            if whole > cursor:
                gaps.append((cursor, whole - cursor, len(m)))
            for at, d, i in gaps:
                gap = ET.Element("note")
                sub(gap, "rest")
                sub(gap, "duration", str(d))
                sub(gap, "voice", keep)
                events.append((at, 1, i - 0.5, gap))
            # a direction keeps its time: the note it stood after may be longer in this player's voice
            # than in the voice it stood in, and its place would then be later by as much
            times = [(e[3], time_of(m, e[3])) for e in events if e[1] == 0]
            for x in list(m):
                m.remove(x)
            for x in lead + [e[3] for e in sorted(events, key=lambda e: e[:3])] + tail:
                m.append(x)
            for x, at in times:
                off = at - onset_of(m, x)
                if off != int(x.findtext("offset") or 0):
                    if x.find("offset") is None:
                        x.insert(len(x.findall("direction-type")), ET.Element("offset"))
                    x.find("offset").text = str(off)
            for x in m.findall("note"):
                if x.find("voice") is not None:
                    x.find("voice").text = "1"
            if joined:
                mend_beams(m)
                rep["voices_joined"].append(num)
            rep["voices_split"].append(num)
            after_division = True
        changed = silenced = False
        group = []
        for x in list(m) + [None]:
            if x is not None and x.tag == "note" and x.find("chord") is not None and group:
                group.append(x)
                continue
            if group:                                   # a note or chord is complete: decide what this player has of it
                if len(group) > 1:
                    reduce_chord(m, group, upper)
                    changed = after_division = True
                    if num not in rep["chords_reduced"]:
                        rep["chords_reduced"].append(num)
                elif len(voices) <= 1:
                    if after_division and num not in rep["unclear"]:
                        rep["unclear"].append(num)
                    if state not in ("both", player):
                        m[list(m).index(group[0])] = to_rest(group[0])
                        silenced = True
                group = []
            if x is None:
                break
            if x.tag == "direction":
                marks = [PLAYER_MARK.match((w.text or "").strip()) for w in x.iter("words")]
                if marks and all(marks):
                    state = int(marks[0].group(1)) if marks[0].group(1) else "both"
                    after_division = False
                    m.remove(x)
                    rep["marks_removed"].append(num)
            elif x.tag == "note" and x.find("rest") is None:
                if x.find("grace") is not None:
                    if state not in ("both", player) and len(voices) <= 1:
                        m.remove(x)
                else:
                    group = [x]
        plays = any(x.find("rest") is None for x in m.findall("note"))
        if had_notes and not plays:
            # nothing left for this player: one bar rest, and the dynamics of the other player go
            notes = [x for x in m if x.tag in ("note", "backup", "forward")]
            at = list(m).index(notes[0])
            for x in notes:
                m.remove(x)
            rest = ET.Element("note")
            sub(rest, "rest", measure="yes")
            sub(rest, "duration", str(length))
            sub(rest, "voice", "1")
            m.insert(at, rest)
            for d in list(m.findall("direction")):
                w = d.find("direction-type/wedge")
                if d.find("direction-type/dynamics") is not None or (w is not None and w.get("type") != "stop"):
                    if w is not None:
                        dropped_wedges.add(w.get("number", "1"))
                    m.remove(d)
                elif (words_text(d).strip() and not stands_above(d) and not is_system_text(d) and d.find("direction-type/dashes") is None
                        and d.find("direction-type/rehearsal") is None and not NAV_WORDS.match(words_text(d))
                        and not is_instrument_change(words_text(d))):
                    # a word under the staff ("dolce", "espress.") is the other player's, as the dynamic beside it is
                    m.remove(d)
                    rep["words_of_other_player"].append([num, " ".join(words_text(d).split())])
            rep["silent_for_other_player"].append(num)
        elif silenced:
            for x in m.findall("note"):
                for b in x.findall("beam"):
                    x.remove(b)
            rep["partly_silent"].append(num)
        if plays and (silenced or (len(voices) > 1 and any(n.find("rest") is not None and n.find("type") is None for n in m.findall("note")))):
            mend_rests(m, divisions(part))
        for d in list(m.findall("direction")):          # the end of a hairpin whose start was dropped
            w = d.find("direction-type/wedge")
            if w is not None and w.get("type") == "stop" and w.get("number", "1") in dropped_wedges and d in list(m):
                dropped_wedges.discard(w.get("number", "1"))
                m.remove(d)
        if changed or num in rep["voices_split"]:
            for x in m.findall("note"):
                if x.find("cue") is None:
                    for st in x.findall("stem"):
                        x.remove(st)
    drop_unseen_voices(part)
    rep["dynamics_set_at_the_note"] = dynamics_to_notes(part, others)
    rep["hairpins_kept_to_the_notes"] = hairpins_to_notes(part, others)
    rep["marks_of_other_player"] = sorted(set(rep["marks_of_other_player"]))
    rep["slurs_left_out"] = orphan_slurs(part, set(rep["voices_split"]) | set(rep["chords_reduced"]) | set(rep["partly_silent"])
                                         | set(rep["silent_for_other_player"]))
    rep["slurs_over_ties"] = slurs_over_ties(part, set(rep["voices_split"]) | set(rep["chords_reduced"]))
    rep["trill_lines_ended_with_the_player"], rep["trill_line_ends_left_out"] = player_trill_lines(part)
    return rep


# ---------------------------------------------------------------- cue notes

FULL_SIZE_MARK = "#000001"       # see the end of make_part: a silent note of the score printed at full size

TYPE_QUARTERS = {"whole": 4.0, "half": 2.0, "quarter": 1.0, "eighth": 0.5, "16th": 0.25, "32nd": 0.125}


def merged_events(measure, staff):
    """The voices of one staff written as one line, as [[note], ...] in time order: at every moment
    a note is struck, the highest note struck there, lasting until the next note is struck (or
    until it ends, with a rest after it). This is how one hand of a keyboard is cued: a tune in
    long notes over a moving inner voice comes out as the moving voice with the notes of the tune
    on top of it where they fall. The notes returned are new elements; each takes its notation
    (type, dots, tuplet) from the note or rest of the staff that has the same place and length.
    """
    t, last, timed = 0, 0, []                   # (onset, length, element)
    for el in measure:
        if el.tag == "note":
            if el.find("grace") is not None or el.find("cue") is not None:
                continue
            d = int(el.findtext("duration") or 0)
            if el.find("chord") is not None:
                onset = last
            else:
                onset, last = t, t
                t += d
            if staff is None or el.findtext("staff") in (None, str(staff)):
                timed.append((onset, d, el))
        elif el.tag == "backup":
            t -= int(el.findtext("duration"))
        elif el.tag == "forward":
            t += int(el.findtext("duration"))
    length = max((o + d for o, d, _ in timed), default=0)
    per_quarter = next((d / TYPE_QUARTERS[n.findtext("type")] for _, d, n in timed if n.findtext("type") in TYPE_QUARTERS
                        and n.find("dot") is None and n.find("time-modification") is None and d), None)
    height = lambda n: (int(n.find("pitch").findtext("octave")), STEP[n.find("pitch").findtext("step")], float(n.find("pitch").findtext("alter") or 0))
    struck = {}
    for o, d, n in timed:
        if n.find("pitch") is not None and not any(x.get("type") == "stop" for x in n.findall("tie")):
            struck.setdefault(o, []).append((d, n))

    def written(onset, dur, top):
        """One note (top: the element whose pitch it takes) or rest of that place and length."""
        model = next((n for o, d, n in timed if o == onset and d == dur and n.find("chord") is None and n.find("type") is not None), None)
        new = ET.Element("note")
        if top is None:
            sub(new, "rest")
        else:
            new.append(copy.deepcopy(top.find("pitch")))
        sub(new, "duration", str(dur))
        sub(new, "voice", "1")
        if model is not None:
            sub(new, "type", model.findtext("type"))
            for _ in model.findall("dot"):
                sub(new, "dot")
            if model.find("time-modification") is not None:
                new.append(copy.deepcopy(model.find("time-modification")))
            tuplets = [copy.deepcopy(x) for x in model.findall("notations/tuplet")]
            if tuplets:
                sub(new, "notations").extend(tuplets)
            return new
        quarters = dur / per_quarter if per_quarter else None
        for name, q in TYPE_QUARTERS.items():
            for dots, factor in ((0, 1.0), (1, 1.5)):
                if quarters is not None and abs(quarters - q * factor) < 1e-6:
                    sub(new, "type", name)
                    for _ in range(dots):
                        sub(new, "dot")
                    return new
        raise SystemExit("m. %s: the voices of this staff cannot be written as one line (a note or rest of %s divisions at %s); "
                         "name one voice in the piece file instead of \"all\"" % (measure.get("number"), dur, onset))

    def rests(a, b):
        """Rests that fill a to b, in the lengths the staff itself uses there where it can."""
        out = []
        while a < b:
            fits = [d for o, d, n in timed if o == a and 0 < d <= b - a and n.find("chord") is None and n.find("type") is not None]
            d = max(fits) if fits else b - a
            out.append([written(a, d, None)])
            a += d
        return out

    events, now, line = [], 0, []               # line: (onset, end, element) of the notes of the new line
    times = sorted(struck)
    for i, at in enumerate(times):
        events += rests(now, at)
        end = min(times[i + 1] if i + 1 < len(times) else length, max(at + d for d, _ in struck[at]))
        events.append([written(at, end - at, max((n for _, n in struck[at]), key=height))])
        line.append((at, end, events[-1][0]))
        now = end
    events += rests(now, length)

    # Beams. MuseScore beams nothing that comes without beams, so the line gets its own: notes
    # that fall inside one beam of the staff are beamed together, and a note the staff did not
    # beam (it stood where a voice rests) joins its neighbour in the same beat.
    spans, open_at = [], {}
    for o, d, n in timed:
        b = n.find("beam[@number='1']") if n.find("beam[@number='1']") is not None else n.find("beam")
        if b is None or n.find("chord") is not None:
            continue
        if b.text == "begin":
            open_at[n.findtext("voice")] = o
        elif b.text == "end" and n.findtext("voice") in open_at:
            spans.append((open_at.pop(n.findtext("voice")), o + d))
    short = lambda el: el.findtext("type") in ("eighth", "16th", "32nd")
    group = [next((k for k, (a, b) in enumerate(spans) if a <= o < b), None) if short(el) else "none" for o, _, el in line]
    beat = lambda o: int(o // per_quarter) if per_quarter else 0
    for step in (1, -1):                        # a note without a beam of its own: with the one before it, then the one after
        order = range(len(line)) if step == 1 else range(len(line) - 1, -1, -1)
        for i in order:
            j = i - step
            if group[i] is None and 0 <= j < len(line) and group[j] not in (None, "none") and beat(line[i][0]) == beat(line[j][0]) \
                    and (line[j][1] == line[i][0] if step == 1 else line[i][1] == line[j][0]):
                group[i] = group[j]
    fresh = len(spans)
    for i in range(len(line)):                  # two such notes side by side in one beat
        if group[i] is None:
            if i and group[i - 1] not in ("none",) and isinstance(group[i - 1], tuple) and beat(line[i][0]) == beat(line[i - 1][0]) and line[i - 1][1] == line[i][0]:
                group[i] = group[i - 1]
            else:
                group[i] = ("new", fresh)
                fresh += 1
    i = 0
    while i < len(line):
        j = i
        while j + 1 < len(line) and group[j + 1] == group[i] and group[i] != "none" and line[j][1] == line[j + 1][0]:
            j += 1
        if j > i:
            for k in range(i, j + 1):
                b = ET.Element("beam", number="1")
                b.text = "begin" if k == i else "end" if k == j else "continue"
                el = line[k][2]
                at = list(el).index(el.find("notations")) if el.find("notations") is not None else len(el)
                el.insert(at, b)
        i = j + 1
    return events


def source_events(measure, staff, voice):
    """Notes and rests of one staff and voice, as [[note, chord member, ...], ...] in time order.
    voice "all": the voices of the staff as one line (merged_events)."""
    if voice == "all":
        return merged_events(measure, staff)
    notes = [n for n in measure.findall("note") if n.find("grace") is None and n.find("cue") is None
             and (staff is None or n.findtext("staff") in (None, str(staff)))]
    if voice is None:
        sounding = [n.findtext("voice") for n in notes if n.find("rest") is None]
        voice = sounding[0] if sounding else (notes[0].findtext("voice") if notes else None)
    events = []
    for n in notes:
        if n.findtext("voice") != str(voice):
            continue
        if n.find("chord") is not None and events:
            events[-1].append(n)
        else:
            events.append([n])
    return events


def cue_note(src, pitch, dur, voice, stem, first_of_chord=True, staff=None, roll=False):
    """A cue-size copy of `src` with the given pitch (None for a rest). staff: the staff of a
    part on two staves that the cue is written on. roll: keep the signs of a roll (trill sign,
    wavy line, tremolo strokes), for the cue of a percussion colleague's line."""
    n = ET.Element("note")
    sub(n, "cue")
    if not first_of_chord:
        sub(n, "chord")
    if pitch is None:
        sub(n, "rest")
    else:
        p = sub(n, "pitch")
        sub(p, "step", pitch[0])
        if pitch[1]:
            sub(p, "alter", str(pitch[1]))
        sub(p, "octave", str(pitch[2]))
    sub(n, "duration", str(dur))
    sub(n, "voice", voice)
    typ = src.find("type")
    if typ is not None:
        sub(n, "type", typ.text, size="cue")
    for _ in src.findall("dot"):
        sub(n, "dot")
    tm = src.find("time-modification")
    if tm is not None:
        n.append(copy.deepcopy(tm))
    if pitch is not None:
        sub(n, "stem", stem)
    if staff is not None:
        sub(n, "staff", str(staff))
    if pitch is not None and first_of_chord:
        for b in src.findall("beam"):
            n.append(copy.deepcopy(b))
    keep = [copy.deepcopy(x) for x in src.findall("notations/*") if x.tag in ("tied", "tuplet")]
    for x in keep:
        for a in POSITION_ATTRS + ("bezier-x", "bezier-y", "bezier-x2", "bezier-y2", "orientation", "placement"):
            x.attrib.pop(a, None)
    if keep and (first_of_chord or any(x.tag == "tied" for x in keep)):
        nt = sub(n, "notations")
        for x in keep:
            if x.tag == "tied" or first_of_chord:
                nt.append(x)
    signs = [copy.deepcopy(x) for o in src.findall("notations/ornaments") for x in o if x.tag in ("trill-mark", "wavy-line", "tremolo")] if roll else []
    if signs and pitch is not None:
        for x in signs:
            for a in POSITION_ATTRS:
                x.attrib.pop(a, None)
        nt = n.find("notations")
        if nt is None:
            nt = sub(n, "notations")
        sub(nt, "ornaments").extend(signs)
    return n


def build_cue(score_parts, cue, m, dest_trans, scale, measure_len, homes=None, flat=None, short=False):
    """List of elements (cue voice, backup, bar rest) for measure m of a cue.

    flat: (step, alter, octave) for a cue on the staff of an unpitched percussion part: the
    rhythm of the line, every note on that one place. An unpitched line can be cued this way too.

    short: the measure is a pickup, shorter than its time signature.

    homes: for a part on two staves, home_voices() of the part. The cue and its bar rest go on the
    staff the cue names ("dest_staff"), every other staff gets an ordinary bar rest."""
    src_part = score_parts[cue["source"]]
    sdia, schrom = transposition(src_part)
    ddia, dchrom = dest_trans
    factor = scale // divisions(src_part)
    octs = cue.get("octaves", 0)
    stems = cue.get("stems", "down")
    upper, lower, on = "1", "2", None
    if homes:
        on = cue.get("dest_staff", 1)
        mine = homes.get(on, [])
        # a second voice for a staff that has one: a number no staff uses, above the staff's own
        # (voices 11, 12 for the upper staff, 21, 22 for the lower)
        used = {v for vs in homes.values() for v in vs}
        fresh = [str(10 * on + k) for k in range(1, 10) if str(10 * on + k) not in used
                 and all(10 * on + k > int(v) for v in mine if v.isdigit())]
        upper = mine[0] if mine else fresh.pop(0)
        lower = mine[1] if len(mine) > 1 else fresh.pop(0)
    cue_voice, rest_voice = (upper, lower) if stems == "up" else (lower, upper)
    measure = src_part.find("measure[@number='%d']" % m)
    left = cue.get("leave_out", {}).get(str(m), [])
    out, total, last_start, beam_broken = [], 0, 0, False
    for count, ev in enumerate(source_events(measure, cue.get("staff"), cue.get("voice")), 1):
        head = ev[0]
        beam_broken = beam_broken or (count in left and head.find("beam") is not None)
        last_start = len(out)
        dur = int(head.findtext("duration")) * factor
        total += dur
        pitched = [n for n in ev if n.find("pitch") is not None]
        if flat and count not in left and (pitched or any(n.find("unpitched") is not None for n in ev)):
            # the roll of another percussion instrument keeps its trill sign and wavy line: without
            # them the cue of a triangle roll is one long note
            out.append(cue_note(head, flat, dur, cue_voice, stems, staff=on, roll=not pitched))
            continue
        if not pitched or count in left:
            out.append(cue_note(head, None, dur, cue_voice, stems, staff=on))
            continue
        pitched.sort(key=lambda n: (int(n.find("pitch").findtext("octave")), STEP[n.find("pitch").findtext("step")]), reverse=True)
        pick = cue.get("pick", "all")
        chosen = pitched if pick == "all" else [pitched[0]] if pick == "top" else [pitched[-1]]
        for i, n in enumerate(chosen):
            p = n.find("pitch")
            step, alter, octv = move_pitch(p.findtext("step"), int(float(p.findtext("alter") or 0)), int(p.findtext("octave")),
                                           sdia - ddia, schrom - dchrom)
            # rhythm and beams come from the first note of the event, ties from the note itself
            model = head if i == 0 else n
            out.append(cue_note(model, (step, alter, octv + octs), dur, cue_voice, stems, first_of_chord=(i == 0), staff=on))
    if total != measure_len and out and abs(measure_len - total) <= max(1, measure_len // 50):
        # a measure whose tuplets the program rounded (it lasts a little more or less than the
        # measure of the part): the last note of the cue takes up the difference
        for n in out[last_start:]:
            d = n.find("duration")
            if d is not None:
                d.text = str(int(d.text) + measure_len - total)
        total = measure_len
    if total != measure_len:
        raise SystemExit("cue from %s in m. %d fills %d of %d divisions; check staff/voice in the plan"
                         % (cue["source"], m, total, measure_len))
    if beam_broken:                             # a beam has lost a note: the notes left under it are one beam again
        mend_beams(out, cue=True)
    own = [bar_rest(measure_len, rest_voice, on)]
    if short:                                   # a pickup: a rest of its length, not a whole rest (house style 12)
        own = rests_for(measure_len, scale, rest_voice) or own
        if on is not None:
            for r in own:
                sub(r, "staff", str(on))
    mine = (own + [backup(measure_len)] + out) if rest_voice == upper else (out + [backup(measure_len)] + own)
    if not homes:
        return mine
    whole = []
    for st in sorted(set(homes) | {on}):
        if whole:
            whole.append(backup(measure_len))
        whole += mine if st == on else [bar_rest(measure_len, (homes.get(st) or [str(30 + st)])[0], st)]
    return whole


def label_direction(text, side, voice, staff=None):
    d = ET.Element("direction", placement=side)
    dt = sub(d, "direction-type")
    sub(dt, "words", text, **{"font-size": CUE_LABEL_SIZE, "font-family": "Times New Roman"})
    sub(d, "voice", voice)
    if staff is not None:
        sub(d, "staff", str(staff))
    return d


def clean_directions(m, by_staff=False):
    """Tidy the directions of one measure after the score layout has been stripped.
    Returns the number of doubled dynamics removed. by_staff: the staves are lines of their own
    (a section on several staves), and each keeps its words: "arco" over each of two staves."""
    seen = {}
    # the same dynamic twice on the same note (two stacked copies in the score file): keep one
    doubled, last = 0, None
    for x in list(m):
        dyn = x.find("direction-type/dynamics") if x.tag == "direction" else None
        key = None if dyn is None else (tuple(c.tag for c in dyn), x.get("placement"), x.findtext("staff"), x.findtext("offset"))
        if key is not None and key == last:
            m.remove(x)
            doubled += 1
        elif x.tag == "direction":
            last = key
        else:
            last = None                             # a note or anything else in between: a new position
    silent = all(x.find("rest") is not None for x in m.findall("note"))
    first_note = next((i for i, x in enumerate(m) if x.tag == "note"), None)
    for d in list(m.findall("direction")):
        if silent:
            # Finale hangs text in a bar of rest on the rest, with an offset to the beat it was
            # attached to. In a part that bar may be inside a multi-measure rest, so the text
            # goes to the start of the bar.
            for off in d.findall("offset"):
                d.remove(off)
            if first_note is not None and list(m).index(d) > first_note:
                m.remove(d)
                m.insert(first_note, d)
                first_note += 1
        text = words_text(d)
        if text and d.find(".//metronome") is None and d.find(".//rehearsal") is None:
            plain = " ".join(text.split())
            if text.lower().startswith("gliss") or by_staff:
                text += " / staff %s" % (d.findtext("staff") or "1")     # a glissando in each hand: each keeps its word
            # "gracieux", bold, over the score, and "gracieux", italic, under one line of it: the first is a tempo
            # mark for everyone, the second says how this line is played. (Not so with "rit.", which means the same twice.)
            if any(w.get("font-weight") == "bold" for w in d.iter("words")) and not of_the_tempo(plain):
                text += " / tempo mark"
            if text in seen:                        # the same words twice in one measure: keep the one above
                keep, drop = (seen[text], d) if seen[text].get("placement") == "above" or d.get("placement") != "above" else (d, seen[text])
                m.remove(drop)
                seen[text] = keep
                continue
            seen[text] = d
        fix_tempo_text(d)
    return doubled


def fix_tempo_text(d):
    """'Tempo I (' + metronome + ')' becomes 'Tempo I' + a metronome in parentheses; bold text that
    carries no tempo is given the tempo size, so that 'Cadenza ...' matches the tempo marks."""
    dts = d.findall("direction-type")
    kinds = [dt[0].tag if len(dt) else None for dt in dts]
    if kinds == ["words", "metronome", "words"]:
        a, b = dts[0][0], dts[2][0]
        if (a.text or "").rstrip().endswith("(") and (b.text or "").strip() == ")" and (a.text or "").count("(") == 1:
            a.text = (a.text or "").rstrip()[:-1].rstrip() + "  "
            a.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            dts[1][0].set("parentheses", "yes")
            d.remove(dts[2])
    if d.find("sound") is None and d.find(".//metronome") is None:
        for w in d.iter("words"):
            if w.get("font-weight") == "bold":
                w.set("font-size", TEMPO_SIZE)
    # a tempo mark goes above the staff, also where the score has it under a crowded staff
    if d.find(".//metronome") is not None or any(w.get("font-weight") == "bold" for w in d.iter("words")):
        d.set("placement", "above")


# ---------------------------------------------------------------- a section written on several staves

_HIDDEN = {}                # id(root) -> (root, [dict(id, name, abbreviation, notes)]): the staves a score never prints, left out
_SECTIONS = {}              # id(root) -> (root, {part id: staves as join_section returns them})
NOTE_TAIL = ("beam", "notations", "lyric", "play", "listen")       # what follows <staff> in a note


def drop_hidden_staves(root):
    """A staff that the score never prints is no part of the piece, whatever notes it holds (a
    line kept for playback, or for analysis: one corpus keeps the main melody of the whole piece
    on such a staff). MuseScore writes at the start of every system which staves are not printed
    there (<staff-details print-object="no">); a staff that is not printed in any system, and
    has notes, is taken out. A staff hidden only where it is empty (the staves of a divided
    section, which come and go) is printed where it plays and stays.
    Returns [dict(id, name, abbreviation, notes)] of what was taken out."""
    gone = []
    for part in list(root.findall("part")):
        measures = part.findall("measure")
        if not measures:
            continue
        staves = staff_count(part)
        never, systems = True, 0
        for k, m in enumerate(measures):
            pr = m.find("print")
            if k and not (pr is not None and (pr.get("new-system") == "yes" or pr.get("new-page") == "yes")):
                continue
            systems += 1
            off = {sd.get("number", "1") for sd in m.iter("staff-details") if sd.get("print-object") == "no"}
            if not all(str(s) in off for s in range(1, staves + 1)):
                never = False
                break
        notes = sum(1 for n in part.iter("note") if n.find("rest") is None and n.find("cue") is None)
        if not (never and systems and notes):
            continue
        sp = root.find("part-list/score-part[@id='%s']" % part.get("id"))
        gone.append(dict(id=part.get("id"), name=" ".join((sp.findtext("part-name") or "").split()) if sp is not None else "",
                         abbreviation=" ".join((sp.findtext("part-abbreviation") or "").split()) if sp is not None else "", notes=notes))
        root.remove(part)
        if sp is not None:
            root.find("part-list").remove(sp)
    return gone


def hidden_staves(root):
    """The staves read_score left out because the score never prints them."""
    kept = _HIDDEN.get(id(root))
    return list(kept[1]) if kept else []


def set_staff(el, number):
    """Write <staff> into a note, a direction or a forward, at its place among the children."""
    st = el.find("staff")
    if st is None:
        st = ET.Element("staff")
        after = NOTE_TAIL if el.tag == "note" else ("sound", "listening")
        el.insert(next((i for i, c in enumerate(el) if c.tag in after), len(el)), st)
    st.text = str(number)


LINE_TAGS_NUMBERED = ("slur", "glissando", "slide", "wavy-line", "wedge", "dashes", "bracket", "octave-shift")
LINE_STARTS = ("start", "crescendo", "diminuendo", "up", "down")


def renumber_lines(part):
    """Slurs, hairpins, octave lines, trill lines and glissandi carry a number that tells apart
    those of one kind that are open at the same time. Every staff of a score counts its own from
    1. Once the staves are one part, the lines of two staves would share their numbers: "slur 1
    begins" of one staff meets a slur 1 of the staff before it that is still open, MuseScore's
    import pairs the ends across the staves and loses slurs from there on, and tidy_lines,
    which pairs by number in the order of time, takes the hairpin of one staff for the other's.
    So every staff gets numbers of its own: for each kind of line, the numbers of staff 2 follow
    those of staff 1, and so on."""
    top = {}
    marks = [(el, x) for m in part.findall("measure") for el in m if el.tag in ("note", "direction")
             for x in el.iter() if x.tag in LINE_TAGS_NUMBERED]
    for el, x in marks:
        n = x.get("number", "1")
        top[x.tag] = max(top.get(x.tag, 1), int(n) if n.isdigit() else 1)
    for el, x in marks:
        n = x.get("number", "1")
        staff = int(el.findtext("staff") or 1)
        x.set("number", str((staff - 1) * top[x.tag] + (int(n) if n.isdigit() else 1)))


def section_of(root, part_id):
    """The staves of a part that join_section made of several staves of the score, or None."""
    kept = _SECTIONS.get(id(root))
    return kept[1].get(part_id) if kept else None


def join_section(root, part_id, others):
    """A string section that the score writes on several staves is one part for its players.

    A score gives a section more staves where one is not enough: a staff for its solo player
    while the others go on, a second and third staff for a passage divided in two or three.
    Programs keep each of them as a staff of its own for the whole piece (MuseScore: an
    instrument that is hidden wherever it is empty). The players read all of it from one part.
    So the staves named here become the staves of one part, in the order of the score, each
    with the notes, marks and clefs the score gives it; the part is part_id, the section's own
    staff, and the others are no parts of their own any more. A staff of the score that has two
    staves itself (a section written on a pair of staves) brings both.

    Time is counted in one unit for all of them; voices get numbers no other staff uses (four
    to a staff, as MuseScore reads them). Key, time signature, barlines and repeats are the
    section's own staff's; every staff keeps its clefs.

    Returns the staves: [dict(staff, part_id, source_staff, main)], main: the first staff of
    part_id. With no others, a staff of the score that has two staves itself is such a part as
    it stands (nothing is rewritten), and a single staff is no section: None."""
    order = [p.get("id") for p in root.findall("part")]
    ids = [part_id] + [x for x in others if x != part_id]
    missing = [x for x in ids if x not in order]
    if missing:
        raise SystemExit("section of %s: the score has no staff %s" % (part_id, ", ".join(missing)))
    if len(ids) == 1:
        count = staff_count(root.find("part[@id='%s']" % part_id))
        if count == 1:
            return None
        staves = [dict(staff=s, part_id=part_id, source_staff=s, main=s == 1) for s in range(1, count + 1)]
        _SECTIONS.setdefault(id(root), (root, {}))[1][part_id] = staves
        return staves
    ids.sort(key=order.index)
    parts = {pid: root.find("part[@id='%s']" % pid) for pid in ids}
    trans = {pid: transposition(parts[pid]) for pid in ids}
    if len(set(trans.values())) > 1:
        raise SystemExit("section of %s: its staves do not transpose alike (%s); they cannot be one part"
                         % (part_id, ", ".join("%s %s" % (pid, trans[pid]) for pid in ids)))
    unit = 1
    for pid in ids:
        d = divisions(parts[pid])
        unit = unit * d // math.gcd(unit, d)
    for pid in ids:
        scale_durations(parts[pid], unit // divisions(parts[pid]))
    base, staves = {}, []
    for pid in ids:
        base[pid] = len(staves)
        for s in range(1, staff_count(parts[pid]) + 1):
            staves.append(dict(staff=len(staves) + 1, part_id=pid, source_staff=s, main=pid == part_id and s == 1))
    voice = lambda pid, v: str(4 * base[pid] + int(v)) if (v or "1").isdigit() else "%d.%s" % (base[pid] + 1, v)
    by = {pid: {m.get("number"): m for m in parts[pid].findall("measure")} for pid in ids}
    joined = ET.Element("part", dict(parts[part_id].attrib))
    for count, own_m in enumerate(parts[part_id].findall("measure")):
        num = own_m.get("number")
        new = ET.Element("measure", dict(own_m.attrib))
        opening = ET.Element("attributes")
        head, left, body, right = [], [], [], []
        cursor = 0                              # where the staff before this one left off, in time
        for pid in ids:
            m = by[pid].get(num)
            if m is None:
                raise SystemExit("section of %s: staff %s has no measure %s" % (part_id, pid, num))
            own, seen, chunk = pid == part_id, False, []
            for el in list(m):
                if el.tag == "print":
                    if own:
                        head.append(el)
                    continue
                if el.tag == "barline":
                    if own:
                        (left if el.get("location") == "left" else chunk if el.get("location") == "middle" else right).append(el)
                    continue
                if el.tag == "attributes":
                    keep = ET.Element("attributes")
                    for a in list(el):
                        if a.tag in ("clef", "staff-details"):
                            a.set("number", str(base[pid] + int(a.get("number", "1"))))
                        elif a.tag in ("staves", "part-symbol") or not own:
                            continue            # key, time and the like are the section's own staff's
                        (keep if seen else opening).append(a)
                    if seen and len(keep):
                        chunk.append(keep)      # a clef change inside the measure stays where it is
                    continue
                if el.tag in ("note", "backup", "forward"):
                    seen = True
                if el.tag == "note":
                    v = el.find("voice")
                    if v is None:
                        v = ET.Element("voice")
                        el.insert(next((i for i, c in enumerate(el) if c.tag in ("type", "dot", "accidental", "time-modification", "stem",
                                                                                  "notehead", "notehead-text", "staff") + NOTE_TAIL), len(el)), v)
                    v.text = voice(pid, v.text)
                    set_staff(el, base[pid] + int(el.findtext("staff") or 1))
                elif el.tag == "direction":
                    if not own and is_system_text(el):
                        continue                # text for everyone, which a score can write on every staff: once, from the section's own staff
                    if el.find("voice") is not None:
                        el.find("voice").text = voice(pid, el.findtext("voice"))
                    set_staff(el, base[pid] + int(el.findtext("staff") or 1))
                elif el.tag == "forward":
                    if el.find("voice") is not None:
                        el.find("voice").text = voice(pid, el.findtext("voice"))
                    if el.find("staff") is not None:
                        set_staff(el, base[pid] + int(el.findtext("staff")))
                elif el.tag not in ("backup",) and not own:
                    continue                    # sound, harmony and the like: once, from the section's own staff
                chunk.append(el)
            if not chunk:
                continue
            if cursor:
                body.append(backup(cursor))
            cursor = 0
            for el in chunk:
                if el.tag == "note" and el.find("chord") is None and el.find("grace") is None:
                    cursor += int(el.findtext("duration") or 0)
                elif el.tag == "forward":
                    cursor += int(el.findtext("duration"))
                elif el.tag == "backup":
                    cursor -= int(el.findtext("duration"))
            body += chunk
        if count == 0:
            sub(opening, "staves", str(len(staves)))
        opening[:] = sorted(opening, key=lambda x: ATTR_ORDER.index(x.tag) if x.tag in ATTR_ORDER else len(ATTR_ORDER))
        for el in head + ([opening] if len(opening) else []) + left + body + right:
            new.append(el)
        joined.append(new)
    at = min(list(root).index(parts[pid]) for pid in ids)
    for pid in ids:
        root.remove(parts[pid])
        if pid != part_id:
            sp = root.find("part-list/score-part[@id='%s']" % pid)
            if sp is not None:
                root.find("part-list").remove(sp)
    root.insert(at, joined)
    renumber_lines(joined)
    kept = _SECTIONS.setdefault(id(root), (root, {}))
    kept[1][part_id] = staves
    return staves


_PLAYER = {}                                # (id of a score, part id): the stretches join_same_player took from each staff
_PLAYER_WORDS = {}                          # (id of a score, part id): the words it did not take, see words_of_a_resting_instrument


def join_same_player(root, part_id, others):
    """One player whose instruments each have a staff of the score (a percussionist with a
    cymbal on one staff and a tambourine on another): the staves become the one staff of the
    part, measure by measure. A measure in which another staff has notes takes its music
    (notes, rests and marks) from that staff; what the part's own staff has in such a measure
    besides its rests stays. Two of the staves with notes in one measure are not one player:
    that is said and nothing is made. Returns [[first measure, last measure, part id]], which
    staff the notes of each stretch come from; a score is joined once."""
    if (id(root), part_id) in _PLAYER:
        return _PLAYER[(id(root), part_id)][1]
    parts = {p.get("id"): p for p in root.findall("part")}
    ids = [part_id] + [x for x in others if x != part_id]
    for pid in ids:
        if pid not in parts:
            raise SystemExit("one player on several staves: the score has no staff %s" % pid)
        if staff_count(parts[pid]) != 1:
            raise SystemExit("one player on several staves: %s has more than one staff, and the staves of such a part have one each" % pid)
    unit = 1
    for pid in ids:
        d = divisions(parts[pid])
        unit = unit * d // math.gcd(unit, d)
    for pid in ids:
        scale_durations(parts[pid], unit // divisions(parts[pid]))
    plays = lambda m: m is not None and any(n.find("rest") is None for n in m.findall("note"))
    by = {pid: {m.get("number"): m for m in parts[pid].findall("measure")} for pid in ids[1:]}
    music = ("note", "backup", "forward")
    taken = []
    for own_m in parts[part_id].findall("measure"):
        num = own_m.get("number")
        having = [pid for pid in ids[1:] if plays(by[pid].get(num))]
        if plays(own_m) or len(having) > 1:
            if having:
                raise SystemExit("one player on several staves: m. %s has notes on more than one of them (%s): that is more than one player"
                                 % (num, ", ".join(([part_id] if plays(own_m) else []) + having)))
            taken.append((int(num), part_id))
            continue
        if not having:
            continue
        own = [el for el in own_m if el.tag in music]
        at = list(own_m).index(own[0]) if own else len(own_m)
        for el in own:
            own_m.remove(el)
        for k, el in enumerate(x for x in by[having[0]][num] if x.tag in music or x.tag == "direction"):
            own_m.insert(at + k, copy.deepcopy(el))
        taken.append((int(num), having[0]))
    # the instruments of the other staves belong to the part now (its notes name them)
    listed = {sp.get("id"): sp for sp in root.findall("part-list/score-part")}
    for pid in ids[1:]:
        for tag in ("score-instrument", "midi-instrument"):
            for el in listed[pid].findall(tag):
                listed[part_id].append(copy.deepcopy(el))
    runs = []
    for num, pid in taken:
        if runs and runs[-1][2] == pid:
            runs[-1][1] = num
        else:
            runs.append([num, num, pid])
    _PLAYER[(id(root), part_id)] = (root, runs)
    took = {(num, pid) for num, pid in taken}
    names = {sp.get("id"): " ".join((sp.findtext("part-name") or "").split()) for sp in root.findall("part-list/score-part")}
    _PLAYER_WORDS[(id(root), part_id)] = [
        {"measure": int(num), "staff": names.get(pid, pid), "text": text}
        for pid in ids[1:] for num, m in by[pid].items() if (int(num), pid) not in took
        for d in m.findall("direction") if d.get("system") is None
        for text in [" ".join(" ".join(w.text or "" for w in d.iter("words")).split())] if text]
    return runs


def words_of_a_resting_instrument(root, part_id):
    """What another staff of one player says in measures where nothing is taken from that staff:
    [{"measure", "staff", "text"}]. Such words (a list of the instruments a player needs, "with
    sticks" ahead of the entrance) are about an instrument that rests there. Printed over that
    measure of the joined part they would seem to be about the instrument the player has in his
    hands. They are not printed, and the review names them."""
    return _PLAYER_WORDS.get((id(root), part_id), [])


def own_section(root, plan):
    """Join the section of a plan (or of a part's entry in the piece file) in a score that was
    just read: its "section" lists the other staves of the score that belong to the part (an
    empty list for a section the score writes on a pair of staves of its own).
    Returns the staves (join_section), or None for a part on its own staff.

    A plan with "same_player" (one player whose instruments each have a staff) is joined here
    too (join_same_player); it is a part on one staff, and None is returned for it."""
    if plan.get("same_player"):
        join_same_player(root, plan["part_id"], plan["same_player"])
    if plan.get("section") is None:
        return None
    return section_of(root, plan["part_id"]) or join_section(root, plan["part_id"], plan["section"])


STAFF_LINES = ("wedge", "dashes", "bracket", "octave-shift", "pedal")


def home_section_marks(part, own, top=None):
    """Where the marks of a part made of several staves of a section stand, so that no staff is
    shown for a mark alone. MuseScore shows a staff that is hidden when empty in every system
    where it has a note, a word, a dynamic or a line. Tempo marks and rehearsal marks are
    marks of the system: they stand over the top staff a system shows, whichever staff of the
    file carries them, and keep no staff on the page. Everything else does. So:

    - a mark that names no staff (text taken from another staff of the score, the end of a
      hairpin that the part ends earlier) would land on the first staff of the file, which is
      often the solo staff: the end of a line goes to the staff where the line began, any other
      mark to the section's own staff, which every system shows. A line that the score has
      for the whole system ("rit." and its dashes) stands over the section's own staff, as a
      line of that staff: left a line of the system on a lower staff, MuseScore would draw
      every tempo mark over that staff as well;
    - a word or dynamic that a further staff has in a measure where it has no notes, the
      measure before it enters ("Solo" written ahead of the entrance), goes to that entrance.

    Returns dict(to_own_staff, line_ends, to_entrance=[[measure, text]])."""
    done = dict(to_own_staff=0, line_ends=0, to_entrance=[], over_the_top_staff=0)
    measures = part.findall("measure")
    has_notes = lambda m, st: any(n.find("rest") is None and n.find("cue") is None and (n.findtext("staff") or "1") == st for n in m.findall("note"))
    top = {int(k): str(v) for k, v in (top or {}).items()}     # measure: the top staff its system shows, where that is not the section's own
    opened = {}                                 # (kind of line, its number): the staff it began on
    for k, m in enumerate(measures):
        for d in list(m.findall("direction")):
            kinds = [x for dt in d.findall("direction-type") for x in dt]
            lines = [x for x in kinds if x.tag in STAFF_LINES]
            st = d.find("staff")
            of_system = not lines and (d.find(".//rehearsal") is not None or d.find(".//metronome") is not None
                                       or d.get("system") is not None or any(x.get("tempo") for x in d.findall("sound")))
            # Words of the tempo that MuseScore does not take for marks of the system ("rit.",
            # "a tempo", a tempo change with its dashes) stand over the top staff the system
            # shows, as the tempo marks do: the composer's hand-made part has them over the solo
            # staff of its one system on two staves. Which staff that is, is known once the
            # systems are (`top`, from render_part.py); until then, the section's own staff.
            if not of_system and is_system_text(d) and int(m.get("number")) in top and not any(x.get("type") not in LINE_STARTS for x in lines):
                if st is None or st.text != top[int(m.get("number"))]:
                    set_staff(d, top[int(m.get("number"))])
                    d.attrib.pop("system", None)
                    done["over_the_top_staff"] += 1
                    st = d.find("staff")
            if of_system:
                # A mark of the system belongs to no staff of the part. With a staff other than
                # the first written on it, MuseScore's import keeps it on that staff and on the
                # first as well, and it is drawn twice (a score that writes its tempo marks and
                # rehearsal letters on every staff gives the section's own staff one of each).
                if st is not None:
                    d.remove(st)
                continue
            if st is None:
                begun = [opened[(x.tag, x.get("number", "1"))] for x in lines
                         if x.get("type") not in LINE_STARTS and (x.tag, x.get("number", "1")) in opened]
                set_staff(d, begun[0] if begun else own)
                d.attrib.pop("system", None)
                done["line_ends" if begun else "to_own_staff"] += 1
                st = d.find("staff")
            for x in lines:
                if x.get("type") in LINE_STARTS:
                    opened[(x.tag, x.get("number", "1"))] = st.text
            nxt = measures[k + 1] if k + 1 < len(measures) else None
            cued = any(n.find("cue") is not None and (n.findtext("staff") or "1") == st.text for n in m.findall("note"))
            if (st.text != str(own) and not lines and nxt is not None and not has_notes(m, st.text) and has_notes(nxt, st.text)
                    and not cued and not is_system_text(d)      # (a cue on this staff shows it here already, and its label stays with it)
                    and (words_text(d) or d.find("direction-type/dynamics") is not None)):
                first = next(x for x in nxt if x.tag == "note" and x.find("rest") is None and x.find("cue") is None and (x.findtext("staff") or "1") == st.text)
                m.remove(d)
                for off in d.findall("offset"):
                    d.remove(off)
                nxt.insert(list(nxt).index(first), d)
                done["to_entrance"].append([int(m.get("number")), mark_text(d)])
    return done


def copy_score(root):
    """A copy of a score that read_score has read, with what was remembered of it (the file's own
    cues, the notes left out, the staves never printed). For work that changes the tree for one
    part only (join_section) while other parts still need the score as it was read."""
    new = copy.deepcopy(root)
    for kept in (_FILE_CUES, _PLAYBACK, _JOINED, _HIDDEN, _SPLIT, _ALTERNATIVES, _FILLERS):
        if id(root) in kept:
            kept[id(new)] = (new, kept[id(root)][1])
    return new


# ---------------------------------------------------------------- a part on two staves

PEDALS = "DCBEFGA"         # the seven pedals of the harp in the order of the diagram: left foot D C B, right foot E F G A


def is_harp(root, part_id):
    sp = root.find("part-list/score-part[@id='%s']" % part_id)
    if sp is None:
        return False
    return bool(re.search(r"\b(harp|harpe|harfe|arpa)\b", sp.findtext("part-name") or "", re.I)
                or "harp" in (sp.findtext("score-instrument/instrument-sound") or ""))


ONE_NOTE_SOUNDS = ("wind.", "brass.")
CHORD_WINDS = ("harmonica", "accordion", "melodica", "harmonium", "bagpipe", "concertina")
ONE_NOTE_NAMES = re.compile(r"flute|flauto|piccolo|oboe|anglais|english horn|clarinet|bassoon|fagott|saxophone|horn|corno|trumpet|tromba|"
                            r"cornet|trombone|tuba|euphonium|flugelhorn|recorder", re.I)


def one_note_instrument(root, part_id):
    """True for an instrument that plays one note at a time: the winds and the brass (by the sound
    the file names, else by the name of the staff), not the harmonica, accordion and the like."""
    sp = root.find("part-list/score-part[@id='%s']" % part_id)
    if sp is None:
        return False
    sounds = [x.text.strip() for x in sp.iter("instrument-sound") if x.text and x.text.strip()]
    name = " ".join([sp.findtext("part-name") or ""] + [x.text or "" for x in sp.iter("instrument-name")])
    if any(w in " ".join(sounds + [name]).lower() for w in CHORD_WINDS):
        return False
    if sounds:
        return all(x.startswith(ONE_NOTE_SOUNDS) for x in sounds)
    return bool(ONE_NOTE_NAMES.search(name))


# the open strings, sounding (MIDI), of the string instruments; the double bass in its usual tuning
OPEN_STRINGS = (("contrabass", (28, 33, 38, 43)), ("double bass", (28, 33, 38, 43)), ("kontrabass", (28, 33, 38, 43)),
                ("violoncello", (36, 43, 50, 57)), ("cello", (36, 43, 50, 57)), ("viola", (48, 55, 62, 69)), ("violin", (55, 62, 69, 76)))
REACH = 19          # how far above its open string a note is taken to lie on that string (a twelfth and more)


def open_strings(root, part_id):
    """The open strings of a string instrument (sounding MIDI, low to high), else None."""
    sp = root.find("part-list/score-part[@id='%s']" % part_id)
    if sp is None:
        return None
    what = " ".join([x.text or "" for x in sp.iter("instrument-sound")] + [sp.findtext("part-name") or ""]).lower()
    return next((s for name, s in OPEN_STRINGS if name in what), None)


def stoppable(pitches, strings):
    """Can the notes (sounding MIDI) be stopped together, one on each of as many neighbouring strings?"""
    ps = sorted(pitches)
    return any(all(o <= p <= o + REACH for o, p in zip(strings[i:i + len(ps)], ps)) for i in range(len(strings) - len(ps) + 1))


def midi_of(note):
    p = note.find("pitch")
    return 12 * (int(p.findtext("octave")) + 1) + SEMI[STEP[p.findtext("step")]] + int(float(p.findtext("alter") or 0))


def pitch_name(note):
    """'E♭6': the written pitch of a note."""
    p = note.find("pitch")
    alter = int(float(p.findtext("alter") or 0))
    return p.findtext("step") + {-2: "𝄫", -1: "♭", 0: "", 1: "♯", 2: "𝄪"}.get(alter, "") + p.findtext("octave")


def notes_at_once(measure, played=lambda n: True, keep=lambda notes: True):
    """The pitches that sound together in a measure, where two different ones overlap (in one chord
    or in two voices): [['G5', 'E♭6'], ...], one list for each moment a new overlap begins.
    played: which notes count (e.g. not the cue notes); keep: which overlaps are listed, given
    their notes."""
    spans = note_spans(measure)
    notes = [(spans[id(n)][0], spans[id(n)][1], n) for n in measure.findall("note")
             if n.find("pitch") is not None and n.find("grace") is None and played(n)]
    midi = midi_of
    out, seen = [], set()
    for start, end, n in sorted(notes, key=lambda x: x[0]):
        with_it = [m for a, b, m in notes if a < max(end, start + 1) and start < max(b, a + 1)]
        heights = sorted({midi(m) for m in with_it})
        if len(heights) > 1 and start not in seen and keep(with_it):
            seen.add(start)
            by = {}
            for m in with_it:
                by.setdefault(midi(m), pitch_name(m))
            out.append([by[h] for h in heights])
    return out


def unplayable_together(root, part_id):
    """For notes_at_once: which overlaps of this staff no single player can play. A wind or brass
    instrument: any two notes; a string instrument: notes that cannot be stopped on neighbouring
    strings (two of them on one string). None for any other instrument (nothing is listed)."""
    if one_note_instrument(root, part_id):
        return lambda notes: True
    strings = open_strings(root, part_id)
    if strings is None:
        return None
    shift = transposition(root.find("part[@id='%s']" % part_id))[1]
    # (a chord held over from the measure before is the chord named there, not a new one)
    held = lambda notes: all(any(t.get("type") == "stop" for t in n.findall("tie")) for n in notes)
    return lambda notes: not held(notes) and not stoppable({midi_of(n) + shift for n in fingered(notes)}, strings)


# What a finger that only touches a string makes sound, over the stopped note, in semitones within
# the octave: {interval touched: interval heard}. (Touching the fourth sounds two octaves higher.)
HARMONICS = {12: 0, 7: 7, 5: 0, 4: 4, 3: 7, 9: 4}


def fingered(notes):
    """The notes of a string chord that take a string each. An artificial harmonic is written with
    two or three notes and played on one string: the stopped note, the touched one (a diamond head)
    and often the sound that comes out, over them. Only the stopped note counts."""
    marked = lambda n, what: n.find("notations/technical/harmonic/%s" % what) is not None
    touched = [n for n in notes if (n.findtext("notehead") or "") == "diamond" or marked(n, "touching-pitch")]
    if not touched:
        return notes
    rest = [n for n in notes if not any(n is t for t in touched) and not marked(n, "sounding-pitch")]
    heard = set()
    for t in touched:
        under = [midi_of(n) for n in rest if midi_of(n) < midi_of(t)]
        if under and midi_of(t) - max(under) in HARMONICS:
            heard.add((midi_of(t), (max(under) + HARMONICS[midi_of(t) - max(under)]) % 12))
    left = [n for n in rest if not any(midi_of(n) > at and midi_of(n) % 12 == pc for at, pc in heard)]
    return left or touched[:1]


def divided_measures(measures):
    """The measures (their numbers) in which the words say that a section is divided: from "div."
    to "unis.". Two notes there are for two players."""
    out, divided = set(), False
    for m in measures:
        said = " ".join(w.text or "" for w in m.iter("words")).lower()
        if re.search(r"\bdiv(?:\b|is)", said):
            divided = True
        elif re.search(r"\buni(?:s|t[ie]\b)", said):
            divided = False
        if divided:
            out.add(int(m.get("number")))
    return out


def first_pedals(part):
    """The pedal setting a harp part begins with, as far as the notes say it: every pedal where its
    string is first played (-1 flat, 0 natural, 1 sharp); natural for a string that is never
    played. This gives the diagram of the composer's hand-made harp part, all seven pedals, among
    them one whose string is not played before the second page."""
    found = {}
    for n in part.iter("note"):
        p = n.find("pitch")
        if p is not None and n.find("cue") is None and p.findtext("step") not in found:
            found[p.findtext("step")] = int(float(p.findtext("alter") or 0))
    return [found.get(step, 0) for step in PEDALS]


def chord_groups(m):
    """[(onset, [the notes of one chord or the one rest])] for a measure, in the order written."""
    t, groups = 0, []
    for el in m:
        if el.tag == "note":
            if el.find("grace") is not None:
                continue
            if el.find("chord") is None:
                groups.append((t, [el]))
                t += int(el.findtext("duration") or 0)
            elif groups:
                groups[-1][1].append(el)
        elif el.tag == "backup":
            t -= int(el.findtext("duration"))
        elif el.tag == "forward":
            t += int(el.findtext("duration"))
    return groups


def pitch_height(n):
    p = n.find("pitch")
    return (int(p.findtext("octave")) * 7 + STEP[p.findtext("step")], float(p.findtext("alter") or 0))


def set_chord_tags(notes):
    """The first note of a chord has no <chord/>, the others have one."""
    for i, n in enumerate(notes):
        c = n.find("chord")
        if i == 0 and c is not None:
            n.remove(c)
        elif i and c is None:
            n.insert(1 if len(n) and n[0].tag in ("grace", "cue") else 0, ET.Element("chord"))


def lines_to_brackets(m):
    """A vertical line in front of a chord, drawn in the score with a line tool, means the chord
    is not broken (the bracket of harp and piano writing). Finale exports such a line as a pedal
    line or a bracket that starts and stops at the same moment, which a notation program reads as
    a pedal mark of no length. It becomes what it means: <non-arpeggiate> on the lowest and the
    highest note of the chord that follows. Returns the number of lines changed."""
    done = 0
    kids = list(m)
    for i in range(len(kids) - 1):
        a, b = kids[i], kids[i + 1]
        if a.tag != "direction" or b.tag != "direction":
            continue
        ta, tb = a.find("direction-type"), b.find("direction-type")
        if ta is None or tb is None or len(ta) != 1 or len(tb) != 1 or ta[0].tag != tb[0].tag or ta[0].tag not in ("pedal", "bracket"):
            continue
        if ta[0].get("type") != "start" or tb[0].get("type") != "stop":
            continue
        head = next((x for x in kids[i + 2:] if x.tag in ("note", "backup", "forward")), None)
        if head is None or head.tag != "note" or head.find("rest") is not None or head.find("chord") is not None:
            continue
        chord = [head]
        for x in kids[kids.index(head) + 1:]:
            if x.tag == "note" and x.find("chord") is not None:
                chord.append(x)
            elif x.tag in ("note", "backup", "forward"):
                break
        if len(chord) < 2:
            continue
        low, high = min(chord, key=pitch_height), max(chord, key=pitch_height)
        for n, kind in ((low, "bottom"), (high, "top")):
            nt = n.find("notations")
            if nt is None:
                nt = ET.SubElement(n, "notations")
            for old in nt.findall("arpeggiate"):
                nt.remove(old)
            ET.SubElement(nt, "non-arpeggiate", type=kind)
        m.remove(a)
        m.remove(b)
        done += 1
    return done


def split_chords_across_staves(m, homes):
    """A chord of one voice with notes on both staves (harp and piano writing: one stem through
    the two staves) is written as two chords, one on each staff, struck together. MuseScore keeps
    a chord on one staff, and would print all its notes there with ledger lines. The notes of the
    other staff go into that staff's own voice, which must be silent at that moment; nothing is
    printed in the silence around them, as in the score. Returns (chords split, chords left)."""
    split = left = 0
    for onset, notes in chord_groups(m):
        sounding = [x for x in notes if x.find("rest") is None]
        here = {int(x.findtext("staff") or 1) for x in sounding}
        if len(here) < 2:
            continue
        voice = notes[0].findtext("voice") or "1"
        home = next((st for st, vs in homes.items() if voice in vs), min(here))
        if home not in here:
            continue                                # a whole chord written on the other staff: left as it is
        dur = int(notes[0].findtext("duration"))
        ok = True
        for st in sorted(here - {home}):
            go = [x for x in sounding if int(x.findtext("staff") or 1) == st]
            target = (homes.get(st) or [None])[0]
            if target is None or target == voice or not put_in_voice(m, go, target, onset, dur):
                ok = False
                continue
            stay = [x for x in notes if x not in go]
            set_chord_tags(stay)
        split += ok
        left += not ok
    return split, left


def put_in_voice(m, notes, voice, onset, dur):
    """Move notes (one chord) into another voice of the measure at the same moment. That voice must
    be skipped there in the score (<forward>), or not be written in this measure at all.
    Returns False, and changes nothing, when the voice has something else at that moment."""
    passes, cur, t = [], [], 0                      # the measure as written: one pass per voice, backups between
    for el in m:
        if el.tag == "backup":
            passes.append(cur)
            t -= int(el.findtext("duration"))
            cur = []
        elif el.tag in ("note", "forward") and el not in notes:
            cur.append((el, t))
            if el.tag == "forward" or (el.find("chord") is None and el.find("grace") is None):
                t += int(el.findtext("duration") or 0)
        elif el.tag == "note" and el.find("chord") is None:
            t += int(el.findtext("duration") or 0)
    passes.append(cur)
    end = t
    mine = [p for p in passes if any(e.tag == "note" and (e.findtext("voice") or "1") == voice for e, _ in p)]
    empty = [p for p in passes if p and all(e.tag == "forward" for e, _ in p)]
    gap = next(((el, at) for p in mine + empty for el, at in p
                if el.tag == "forward" and at <= onset and onset + dur <= at + int(el.findtext("duration"))), None)
    if gap is None and (mine or empty):
        return False

    def skip(length):
        f = ET.Element("forward")
        sub(f, "duration", str(length))
        return f

    for x in notes:
        m.remove(x)
        x.find("voice").text = voice
        for st in x.findall("stem"):
            x.remove(st)
    set_chord_tags(notes)
    if gap is not None:
        el, at = gap
        length = int(el.findtext("duration"))
        i = list(m).index(el)
        m.remove(el)
        seq = ([skip(onset - at)] if onset > at else []) + notes + ([skip(at + length - onset - dur)] if at + length > onset + dur else [])
    else:                                           # the voice is not written in this measure
        i = max(k for k, x in enumerate(m) if x.tag in ("note", "backup", "forward")) + 1
        seq = [backup(end)] + ([skip(onset)] if onset else []) + notes
    for j, x in enumerate(seq):
        m.insert(i + j, x)
    return True


# ---------------------------------------------------------------- the part

# ---- percussion ----
# A percussion part is written out as plain notes that MuseScore draws where they stand: on a
# staff of one line the line itself is the top line of a treble clef (which is how a percussion
# clef is read), so a note on the line is F5. Nothing of the score's percussion map is used:
# which instrument a note belongs to is said by the names printed over the staff.
ATTR_ORDER = ("footnote", "level", "divisions", "key", "time", "staves", "part-symbol", "instruments", "clef", "staff-details",
              "transpose", "for-part", "directive", "measure-style")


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

    Both go into the first staff; make_part copies such text into every part. Done once per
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
    # a measure of rest that the score writes as several rests (two half rests: Sibelius 26) is one
    # bar rest in the part: MuseScore joins only bar rests into a multi-measure rest
    rests_joined = []
    for num in rest:
        m = part.find("measure[@number='%d']" % num)
        notes = m.findall("note") if m is not None else []
        if len(notes) > 1 and all(x.find("rest") is not None and x.find("notations") is None for x in notes) \
                and len({x.findtext("voice") or "1" for x in notes}) == 1 and m.find("backup") is None and m.find("forward") is None:
            at = list(m).index(notes[0])
            for x in notes:
                m.remove(x)
            m.insert(at, bar_rest(sum(int(x.findtext("duration") or 0) for x in notes), notes[0].findtext("voice") or "1",
                                  notes[0].findtext("staff")))
            rests_joined.append(num)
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
                  letters=sorted(ev["rehearsal"]),
                  system_text_added=[dict(measure=a, what=b[1], from_part=c) for a, b, c in added],
                  lines_of_text_for_all=lines_for_all, stems_turned=stems_turned,
                  filling_rests_not_printed=sorted({m for p, m in _FILLERS.get(id(root), (None, []))[1] if p in own_staves}),
                  dynamics_in_brackets_left_out=sorted((x for pid in own_staves for x in alternatives(root, pid)), key=lambda x: x["measure"]),
                  players_marks=[{k: v for k, v in x.items() if k not in ("part_id", "name")} for pid in own_staves for x in split_marks(root, pid)],
                  words_of_a_resting_instrument=words_of_a_resting_instrument(root, plan["part_id"]),
                  footnote_signs_left_out=[[m, sign] for pid, m, sign in footnote_signs(root) if pid in own_staves],
                  doubled_slurs_removed=[m for pid, m in slurs_twice(root) if pid in own_staves],
                  doubled_dynamics_removed=sorted(doubled + [m for pid, m, _ in said_twice(root) if pid in own_staves]), rests_joined_into_bar_rests=joined,
                  text_removed=removed, words_added=words_added, dynamics_added=dynamics_added, player=player,
                  marks_after_last_note_moved=after_last_note, marks_shifted=shifted,
                  playback_notes_left_out=playback_left_out(root, plan["part_id"]),
                  hairpins_from_the_middle=from_the_middle,
                  hairpins_shifted=hairpins_shifted, hairpins_not_shifted=hairpins_not_shifted,
                  arpeggios_through=arpeggios_joined, arpeggios_not_through=arpeggios_not_joined,
                  clefs_timed=clefs_timed, clefs_not_timed=clefs_not_timed,
                  grace_notes_after_left_out=graces_left_out, grace_notes_after_not_found=graces_not_found,
                  fermata_rests=held_rests, lines_ended_before_a_rest=lines_ended,
                  orphan_line_ends_removed=lines_tidied[0], unpaired_lines_ended=lines_tidied[1], clefs_already_in_force_dropped=clefs_dropped, clefs_moved_to_entrance=clefs_moved, key_signatures_dropped=keys_dropped, cue_ties_cut=sorted(set(ties_cut)), long_measures_of_rest_shortened=shortened,
                  text_over_rests=over_rests, rests_split_for_text=sorted(split), keys_moved=keys_moved,
                  text_for_all=said_to_all, movement_heading=bool(block.get("movement") and block.get("subtitle")),
                  brackets_from_lines=brackets, chords_split_between_staves=chords_split, chords_across_staves_left=chords_left,
                  dynamics_moved_between_staves=dynamics_moved, tacet_from=plan.get("tacet_from"), harp_pedals=plan.get("harp_pedals"),
                  dynamics_moved_to_entrance=dynamics_to_entrance, rolls_in_cues=rolls_cued, silent_full_size_notes=sorted(set(full_size)),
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
    credits = [c for c in credits if not ABOUT_THE_SCORE.fullmatch(words(c).strip(" ()[]."))]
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
    # order: the measures as they are played, repeats and jumps followed (plan_rests.performance_order)
    form = form_of(root)
    return dict(measures=n, first=first, rehearsal=rehearsal, tempo=tempo, key=key, other=other, fermata=fermata, repeat=repeat,
                pause=pause, time=time, irregular=irregular, jump=jump, form=form,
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
