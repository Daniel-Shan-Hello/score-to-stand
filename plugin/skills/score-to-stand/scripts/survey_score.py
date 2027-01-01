"""Read a full score and write down what has to be settled with the composer before parts are made.

Scripts can lay out a part, but some things in a part are decisions: what the parts are called,
who plays what on a shared staff, what the orchestra's parts print during a solo cadenza, and
above all which instrument is cued where. This script finds every such place in the score, states
the facts, and proposes a default. The questions go to the composer in one round; the answers
are recorded in a piece file, from which draft_plan.py builds the plan of each part.

Usage:
    python3 survey_score.py SCORE.musicxml OUT_DIR
    python3 survey_score.py SCORE.musicxml OUT_DIR --start START.json
    python3 survey_score.py SCORE.musicxml OUT_DIR --piece PIECE.json
    any of these with --only "Violin 1" --only "Tuba": the questions, the cues and later the parts are
    those of the parts named (`only` in the piece file); every staff can still be cued
    any of these with --score-pdf SCORE.pdf: the composer's own score, exported from the same
    file; score_marks.py compares its marks and hairpins with the file's, and where they differ
    the draft follows the page (text_remove, text_move, text_shift, hairpin_shift), each a
    proposal in questions.md

Writes into OUT_DIR:
    questions.md        the facts and the questions, to go through with the composer
    piece.draft.json    the piece file filled with the proposals of the scripts
    survey.json         the same facts as data

Three hands work on the piece file, in this order (SKILL.md, steps 1 to 3):
    the scripts     write the draft
    the AI          goes through the draft with the score and references/cue-decisions.md, changes
                    what its judgment changes, and gives a reason for each change in "judged"
    the composer    takes all of it as it stands, or changes any part of it
With --piece the questions are written again from a piece file that has been worked on, so that
the composer sees the proposals as they stand, who made each one and why. Only questions.md is
written then.
With --start the draft is made again with what has to be settled before it: START.json holds
"rehearsal_marks" for a score without letters (or with too few), "measures_counted_as_one" for
a piece with very short measures, and may hold "general_pauses" and "title_block". Where the
cues go depends on the letters and on that count, so they come first.

The piece file:
    score          file name of the score
    rehearsal_marks  [[25, "A"], [52, "B"], ...]: the rehearsal letters of the parts, all of them, for
                   a score that has none or too few. Where given, they take the place of the
                   score's own. Empty in the draft: where letters go is a decision
    measures_counted_as_one  1, or 2 and more for a piece that goes in one beat to the measure (a fast 2/4
                   or 3/8): the cue rules count measures as the composer's own pieces have them,
                   about two seconds each, and every count in them (the rest before an entrance,
                   the length of a cue, the ten measures without a cue) is multiplied by this.
                   The questions say how long a measure lasts. Settled in the start file, before
                   the draft
    general_pauses [{"measures": [57, 57]}, ...]: "G.P." is printed over each, and it is a rest of
                   its own in every part. The draft proposes every stretch inside the piece in
                   which nobody plays ("proposed": true)
    paper          "10x13" (the house style), "letter" (a layout of its own for Letter, staves of the
                   same height) or "letter-small" (the 10 x 13 page printed smaller, to save paper);
                   scripts/paper.py. Asked in Q1
    only           ["Violin 1", ...]: the parts that are asked for, where it is not all of them; the
                   questions go through these, and make_parts.py makes these
    title_block    what every part prints on its first page: "title", "subtitle", "movement"
                   (the heading of a movement, printed under the subtitle), "composer". The
                   draft reads it from the first page of the score (make_part.title_block)
    parts          the parts to make: name (as printed), part_id (staff in the score), player
                   (on a shared staff), label (how this instrument is named when it is cued),
                   "soloist": true for the soloist (a staff called "Solo ...", or the instrument
                   the title names: "Piano Concerto"), "key_signature": false for a pitched
                   part printed without key signatures (the trumpets and timpani of a classical
                   score, where its edition prints them so), and "skip" with a reason for parts
                   the pipeline cannot make yet. A string section that the score writes on
                   several staves is one part: "section": the part_ids of its other staves (a
                   solo staff, the staves of a divided passage; [] for a section on a pair of
                   staves of its own), and each of those staves is in the list with "in": the
                   name of that part, for the label it is cued under; no part is made of it.
                   The draft proposes both (propose_sections); Q1 asks. "staff_labels" of
                   such a part names its staves at the start of a system that shows several,
                   from the top staff down (otherwise each by its cue label). One player whose
                   instruments each have a staff (percussion) is one part too: "same_player":
                   the part_ids of the other staves, each of which says "in" likewise; a
                   measure is taken from the staff that has notes in it, and each instrument
                   is named where the player goes over to it. Nothing proposes this: how many
                   players there are is asked (Q1)
    tempo_marks    [[1, 0, "Allegro giusto (quarter. = 144)"], ...]: measure, beat from 0, the tempo mark
                   as the score's page has it where its file has lost it, or has another (make_part.tempo_mark)
    tempo_marks    [[1, 0, "Allegro giusto (quarter. = 144)"], ...]: measure, beat from 0, the tempo
                   mark as the page of the score has it, where its file has lost it or has another
                   (make_part.tempo_mark: whole, half, quarter, eighth, 16th, with "." for a dot)
    metronome_in_brackets  "keep" or "leave out", for a score with metronome marks in square
                   brackets (an editor's; in a transcription often the tempo of the playback):
                   whether the parts print them. The draft says "leave out" (house style 5)
    text_replace   {"text in the score": "text in the parts"} for every part, or
                   {"text in the score": {"text": "text in the parts", "except": [part names]}}: the
                   parts named keep the score's text. The answer to Q3 is of the second kind: what the
                   other parts print where one instrument plays alone, while that instrument's own
                   part keeps the score's words
    text_remove    {"part name": [[measure, "text"], ...]}
    text_move      [{"measure": m, "text": "...", "from": [part names], "to": [part names]}]: a
                   mark the score PDF draws with another staff than the file attaches it to
    text_shift     {"part name": [[measure, "text", to measure, to beat], ...]}: a mark the score
                   PDF draws at another note (beat counted from 0, in quarter notes)
    dynamics_add   {"part name": [[measure, beat, "mp"], ...]}: a dynamic that stands in the score's PDF
                   and not in its file (an export can lose one); score_marks.py finds them
    words_add      {"part name": [[measure, beat, "text"], ...]}: a playing instruction the score
                   does not print, above the staff at that beat (from 0, in quarter notes): "div."
                   and "unis." where the score writes notes for two players without saying so
                   (the composer's answer to "two notes on one string")
    played_together  "as the score has them", or {"part name": "..."}: what the composer answered about
                   notes one player cannot play together (Q2). With it nothing asks about them any more
    hairpin_shift  {"part name": [[measure, beat, "start" or "stop", to measure, to beat], ...]}: a
                   hairpin the score PDF draws over other notes than its beats cover (to beat = the
                   length of the measure: to the barline)
    arpeggio_through  {"part name": [[measure, beat], ...]}: a part on two staves whose score PDF
                   draws one arpeggio through both staves where the file has it on one, or as two
    clefs_add      {"part name": [[measure, staff, beat, clef], ...]}: a clef change that the score PDF
                   shows and the file has lost; beat from 0, clef "G2", "C3", "C4", "F4" (page_clefs.py)
    clef_time      {"part name": [[measure, staff, beat, to beat], ...]}: a clef change inside a
                   measure that the score PDF draws before another note than the file has it at
                   (Finale writes it where the first voice reaches it); beats from 0
    grace_after_remove  {"part name": [measure, ...]}: the grace notes written after the last note
                   of their voice in that measure (the end of a trill) are not printed. A program
                   can hold such a note for playback and hide it on the page; the file does not
                   say that it is hidden, so the composer says so (the questions name the places)
    tacet          [{"part": "Harp", "measure": 105}, ...]: a part that has finished; "Tacet al
                   fine" is printed over the rest that begins in that measure. The draft
                   proposes it where a part rests through its last ten measures or more and that
                   rest is divided by a letter, a tempo mark or a key change
    harp_pedals    {"Harp": [0, 1, 0, 0, 1, 1, 0]}: the pedal diagram a harp part begins with:
                   the pedals D C B E F G A, -1 flat, 0 natural, 1 sharp. The draft has
                   {"pedals": [...], "proposed": true}: every pedal where its string is first played
    percussion     {"Percussion 2": {"positions": {"P18-X47": 3}, "instruments": [[2, "Crash Cymbals"],
                   ...], "header": "Crash Cymbals, Triangle, Snare Drum (sticks and brushes)"}}: for a
                   percussion part, the instrument named over each entrance, the list under the
                   part name, and how many steps above the line of the staff the notes of an
                   instrument stand (by its id in the score; 0 if not given; a step goes from a
                   line to the next space, so 2 steps are one staff space). "to": {name: text}
                   replaces what "to ..." says for a name. The draft proposes names and list
                   ("proposed": true) and puts every note on the line; "lines": 5 says the staff
                   has five lines (a drum set), where the notes stand as the score puts them
    footnotes      [{"part": "Percussion 2", "measure": 37, "text": "* Stems up ..."}, ...]: a note
                   at the foot of the page of that part which holds the measure. The draft pairs
                   the notes a score prints on its pages with the names that begin with "*"
    balance        true, or a list of part names: the room between the systems of a page is
                   evened out by what is printed there (render_part.py, finish_pages)
    full_pages     a list of part names: every page but the last holds the full number of
                   systems (7, or 5 on two staves), also where a page with one system fewer
                   would give a better turn. Without it a page may hold fewer
    page_turns     "odd-pages": every part turns after pages 1, 3, 5. Without it, or "either": each part
                   turns after its odd pages or its even ones, whichever gives the player more time, and
                   a part of three pages or more that turns after the even ones gets a cover page, so
                   that it can be printed on both sides, on one, or bound
    cover_page     false: no cover pages; the parts that turn after their even pages then lie right
                   on the stand only when they are printed on one side of the paper
    text_for_all   [{"measure": 29, "text": "eroico"}, ...]: words that stand on one staff and are
                   meant for everyone, a style indication. Every part prints them: where it plays,
                   or at its next entrance when it rests there. "proposed": true while nobody has
                   confirmed it. The draft proposes it only where the staff that carries the word
                   rests in that measure; the AI judges the others (cue-decisions.md, section 8)
    cue_lines      which instrument is cued where, for the whole piece: a list of
                   {"measures": [first, last], "source": part_id, "staff": n or null}.
                   Every part that needs a cue in those measures takes it from this line. The
                   cue is labelled with the "label" of that part in "parts" (plus "(left hand)"
                   for the lower staff of a keyboard); a "label" on the line itself overrides it.
                   "voice": "1" takes one voice of a staff that has two (the tune over a figure).
                   "proposed": true marks a line that nobody has confirmed. "player": n picks a
                   player of a shared staff other than its first. "parts": [names] limits a line
                   to those parts, for the places where one part is cued differently; the draft
                   writes one where a part's cue passage overlaps another part's and the two
                   passages have different lines (a cue stays with one instrument)
    landmarks      the passages where a landmark cue can stand in a long rest, for the whole
                   piece: a list of {"measures": [first, last]}, "proposed": true while nobody
                   has confirmed it. A part takes one only where it would otherwise rest for ten
                   measures or more without a cue (plan_rests.py). The draft puts them on
                   rehearsal letters, new tempos and key changes, from the first measure.
    cues           {"part name": [[first, last], ...]}: the cue passages of a part, when they
                   should differ from what the rules and the landmarks give
    source_cues    "keep" or "rules", for a score file that holds cues of its own for its parts
                   (cue notes hidden in the score, as Sibelius keeps them: an editor's
                   decisions). "keep": a part whose staff has such cues gets these and no
                   others, each from the line it was taken from (file_cue_passages), written in
                   the house style. "rules": they are left out. The draft says "keep" where the
                   file has such cues; the composer is asked (Q6b)
    conventions    "house" or "jazz", asked for a score with chord symbols or slashes (Q1b): the
                   composer's choice for each such piece. Only "house" is made so far
    rest_breaks    {"part name": [64]}: measures at which a multi-measure rest of that part ends,
                   besides the places where the rules end it
    system_breaks  {"part name": [65]}: measures that start a new system because the composer
                   wants it (render_part.py finds the others); "page_breaks" likewise
    adjust         {"part name": {"83": {...}}}: changes to single cues after the composer has
                   seen the page, keyed by the first measure of the cue: "octaves", "stems",
                   "label_side", "pick", "leave_out", "label"
    judged         what the AI decided differently from the scripts' draft, one record each:
                   {"measures": [first, last], "part": "name" (left out when it is the cue line
                   of all parts; "landmarks" for the list of landmarks; "text" with "text": "..."
                   for a word judged to be, or not to be, for everyone; "text_remove" with "text"
                   for a text inside the rests of several parts that stays there), "decision": "...",
                   "reason": "...", "about": the field of the piece file it changes ("cues",
                   "adjust", "cue_lines", "text_remove", ...; needed in a record of one part)};
                   add "confirmed": "date" to the record of a part once the composer has agreed
                   to it, and review.md stops listing it as not confirmed
    ask            the questions the AI puts to the composer, in their order, for the draft he gets with them
                   (draft_pdf.py): [{"text": "...", "proposal": "what happens if he says nothing",
                   "places": [["part name", measure] or ["part name", first, last], ...]}]
    answered       how the composer answered: "defaults" (took every proposal as it stood),
                   "partly" or "all". A cue line the composer has confirmed loses its "proposed".
    answer         his answer in his own words, copied from his message. deliver.py packs nothing without it
    language       the language he writes in, for the record of decisions ("Chinese"); without it, English
    checked_against  what the parts were checked against, in a few words, for the record
    seen           what the AI saw on the pages and could not mend, for the record: [{"part": "name" (left out: all
                   parts), "measures": [first, last] (or left out), "text": "..."}]
    delegated      what the composer left to the AI, with his words: {"cues": "..."} ("cues":
                   which instrument is cued where and where the cues go, Q5 and Q6: the fields
                   cue_lines, landmarks, cues, adjust). The AI's decisions there keep their
                   "proposed", and review.md lists them once, as left to the AI, not as questions

How the proposals are made, and how good they are (measured on one piece against the composer's
hand-made parts):
    where a part gets cues       plan_rests.py: the cue before an entrance is always there, its
                                 length is right in 37 of 54 cases. Landmark cues, with the list
                                 drafted from the marks: 22 of 28 found within two measures, 10
                                 proposed that the hand-made parts do not have. With the list
                                 the composer's own parts use: 27 of 28 found, 4 too many
    which instrument is cued     an orchestral principal before the soloist: the highest line
                                 among those with three notes or more in the measure; the soloist
                                 when no such line exists, and only with three notes or more of
                                 its own (a soloist that holds a note is a quieter line); percussion, timpani and harp last. Of
                                 a keyboard, the staff whose line has a shape, not the one with
                                 more notes. A line is kept over neighbouring measures unless
                                 another is clearly better. Measure by measure, without that
                                 smoothing: the composer's instrument in 77 of 105 cue measures of
                                 five hand-made parts, and whenever it is the piano, his hand too.
                                 Then every cue passage gets one line, so that a cue never changes
                                 instrument (passage_line): the line that carries the most of it;
                                 where a line carries only part of it, the measures at its ends
                                 are left to rest. Where the passages of several parts overlap,
                                 the line most of them have is the line of all, and a part with
                                 another line gets a line of its own. On the four hand-made parts
                                 of the test (round 2, Dec 2026): his line in 46 of 63 cue
                                 measures, where the draft that could change instrument inside a
                                 cue had 39 of 64.
So the proposals are a starting point for the conversation, not a result.

Requires: nothing beyond the Python standard library.
"""
import collections
import copy
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter, defaultdict
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_piece
import make_part
import page_clefs
import page_words
import plan_rests
import score_marks
import score_shape

# words on a staff that tell its player how to play, and so are never meant for everyone
TECHNIQUE = re.compile(r"^(pizz|arco|cresc|dim|decresc|div|unis|tutti|solo|soli|ord|trem|gliss|simile|sim\b|legato|stacc|marc|ten\b|"
                       r"con sord|senza sord|sul |col |mute|open|[IV]+\.?$|\d)", re.I)
TACET_FROM = 10             # a part that rests through its last ten measures or more may be marked "Tacet al fine"
SOLO_STRETCH = 8            # measures one instrument plays alone before the survey asks about it
BUSY = 3                    # notes in a measure that make a line worth cueing
RUN = 9                     # notes of one short length in a measure that make a running figure
STAY = 2.0                  # how much weaker than the best line of a measure a line may be before the cue moves to another
# What makes a line the one a listener follows. The weights were fitted to 96 movements (from Bach to about 1918, 23,000
# measures) in which listeners had marked who has the main line (the Hauptstimme corpus), always tried on a composer that had no part in
# the fitting: the first choice is a marked line, or one that plays the same, in 69 of 100 measures (the rule before this one, the
# highest moving line: 62). Differences between lines count, not the sums. It is a guess for the draft: what is recognized is judged by reading.
LINE = dict(rhythm=2.33,        # x different note lengths in the measure, 4 or more = 1
            full=2.06,          # x the share of the measure it fills
            held=-1.82,         # only holds a note from before
            pitches=1.11,       # x different pitches, 7 or more = 1
            under=-1.11,        # x the share of the staves that lie higher
            again=-0.96,        # plays what it played in the measure before
            marked=0.95,        # "solo", "dolce", "espr." and the like in the last 8 measures
            louder=0.90,        # x steps of dynamics against the loudest staff, 3 steps = 1
            with_others=-0.81,  # x other staves with the same rhythm and other notes, 6 = 1
            height=0.79,        # x octaves over middle C
            repeats=-0.62,      # x the share of notes that repeat the one before
            slurred=0.51,
            background=-2.26)   # percussion, timpani, harp
CLEAR = 1.5                 # a line this far before every other in its measure was the marked one in 84 of 100 measures,
UNSURE = 0.5                # one less than this before another in 62
SOLOIST = -2.0              # a soloist's line against the orchestra's: a resting player listens to the orchestra first [stated]
MARKED = re.compile(r"\b(?:solo|soli|espr|dolce|cantab|cant\.|marcato|marc|en dehors|melod|hervor|legato|ausdruck|gesang|zart|sul g|expr|chant)", re.I)
LEVEL = {d: i for i, d in enumerate(("pppp", "ppp", "pp", "p", "mp", "mf", "f", "ff", "fff", "ffff"))}
SHARED = re.compile(r"^(.*?)(\d+)\s*(?:&|-|,|/|and)\s*(\d+)(.*)$")


# a staff named in the plural holds two players when it has notes at once or marks for them
# ("Clarinets in Bb", "Fagotti"): the name in the singular, for the names of its two parts
PLURAL = dict(Flutes="Flute", Oboes="Oboe", Clarinets="Clarinet", Bassoons="Bassoon", Horns="Horn", Trumpets="Trumpet",
              Trombones="Trombone", Flauti="Flauto", Oboi="Oboe", Clarinetti="Clarinetto", Fagotti="Fagotto", Corni="Corno",
              Trombe="Tromba", Tromboni="Trombone")
TWO_MARKS = re.compile(r"^(a\s*2|1\.|2\.|I\.|II\.|1\.\s*solo|I\.\s*solo)$", re.I)


def two_players(part):
    """Whether a staff named in the plural shows two players: two notes at once, a second voice,
    or a mark that says who plays ("a 2", "1.", "2.")."""
    words = [" ".join((w.text or "").split()) for w in part.iter("words")]
    if any(re.match(r"^(a\s*3|a\s*tre|III\.)", w, re.I) for w in words):
        return False                            # three players: not two parts (the staff stays one part)
    notes = [n for n in part.iter("note") if n.find("rest") is None and n.find("cue") is None]
    if any(n.find("chord") is not None for n in notes) or any((n.findtext("voice") or "1") != "1" for n in notes):
        return True
    return any(TWO_MARKS.match(w) for w in words)


def says_two(part):
    """Whether the words over a staff named in the singular say that two players read it: "a 2", "2."."""
    words = [" ".join((w.text or "").split()) for w in part.iter("words")]
    return any(re.match(r"^(a\s*2|a\s*due|2\.|II\.)$", w, re.I) for w in words) and not any(re.match(r"^(a\s*3|a\s*tre|3\.|III\.)", w, re.I) for w in words)


# the instruments of the string sections, by the sound a file names for a staff or by its name
STRING_KINDS = (("violin", re.compile(r"\b(violins?|violons?|violinen?|violin[oi]|vlns?|vln|vl|vn)\b", re.I)),
                ("viola", re.compile(r"\b(violas?|viole|altos?|bratschen?|vlas?|va)\b", re.I)),
                ("cello", re.compile(r"\b(violoncell[oi]|violoncelles?|cell[oi]|cellos|vcs?|vlc|vc)\b", re.I)),
                ("bass", re.compile(r"\b(contrabass(?:es)?|contrabass[oi]|contrebasses?|double bass(?:es)?|kontrab[aä]sse?|cb|db|kb)\b", re.I)))
SOLO_STAFF = re.compile(r"\bsol[oi]\b", re.I)
SECTION_SHARE = 0.5         # a staff that plays in fewer measures than this share of the busiest staff of its instrument is no section of its own


def string_kind(sp, name, abbreviation):
    """"violin", "viola", "cello" or "bass" for a staff of a bowed string instrument, else None:
    by the sound the file names for it (strings.violin), or by its name or abbreviation."""
    sound = " ".join((x.text or "") for x in sp.iter("instrument-sound")).lower()
    for kind, key in (("violin", "strings.violin"), ("viola", "strings.viola"), ("cello", "strings.cello"), ("bass", "strings.contrabass")):
        if key in sound:
            return kind
    if sound.strip() and "strings." not in sound:
        return None                             # the file names another sound for it
    # (no sound named, or a string group: "strings.group" is what one program gives its "Violins")
    names = [name, abbreviation] + [x.text or "" for x in sp.iter("instrument-name")]
    return next((kind for kind, pattern in STRING_KINDS if any(pattern.search(t) for t in names)), None)


def propose_sections(infos):
    """Which staves of the score are one string section: {id of the section's own staff: [ids of
    its other staves]}, and for every other staff why it was put there.

    A score gives a section more staves where one is not enough (a staff for its solo player,
    staves for a divided passage), and a notation program keeps each as a staff for the whole
    piece. They are told from the staves of the sections themselves by how little they play:
    among neighbouring staves of one instrument, a staff with notes in fewer than half as many
    measures as the busiest of them is such a staff. It goes to the section whose name its own
    name or abbreviation begins with ("Violin 1 div(2)", "Vln. 2 Solo"); with no such name, a
    staff marked solo to the section under it (a solo staff stands over its section), any other
    to the section over it. A soloist's staff plays throughout and stays a part of its own. A
    proposal: the composer is asked (Q1)."""
    flat = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    out, why = {}, {}
    k = 0
    while k < len(infos):
        j = k
        while j + 1 < len(infos) and infos[k].get("strings") and infos[j + 1].get("strings") == infos[k]["strings"]:
            j += 1
        run = infos[k:j + 1]
        k = j + 1
        if not run[0].get("strings") or len(run) < 2:
            continue
        most = max(i["measures_with_notes"] for i in run)
        own = [i for i in run if most and i["measures_with_notes"] >= SECTION_SHARE * most]
        for i in run:
            if i in own or not i["measures_with_notes"] or i.get("soloist"):
                continue                            # (the soloist of the piece is a part of its own, however little it plays)
            named = [o for o in own if any(flat(a) and flat(b).startswith(flat(a)) and flat(a) != flat(b)
                                           for a, b in ((o["name"], i["name"]), (o["abbreviation"], i["abbreviation"])))]
            solo = bool(SOLO_STAFF.search(i["name"]) or SOLO_STAFF.search(i["abbreviation"]))
            at = run.index(i)
            below = next((o for o in run[at + 1:] if o in own), None)
            above = next((o for o in reversed(run[:at]) if o in own), None)
            if named:
                home = max(named, key=lambda o: max(len(flat(o["name"])), len(flat(o["abbreviation"]))))
                reason = "its name begins with that section's"
            elif len(own) == 1:
                home, reason = own[0], "the only section of that instrument beside it"
            elif solo and below is not None:
                home, reason = below, "marked solo, and a solo staff stands over its section"
            else:
                home = above or below
                reason = "it stands under that section" if above is not None else "it stands over that section"
            if home is None:
                continue
            out.setdefault(home["id"], []).append(i["id"])
            why[i["id"]] = "%d of %d measures have notes; %s" % (i["measures_with_notes"], home["measures_with_notes"], reason)
    return out, why


def squash(text):
    """Text with its spaces made single, and with entities written twice undone: MuseScore 4.7
    exports "Horn 1 & 3 in F" as "Horn 1 &amp;amp; 3 in F", which reads "Horn 1 &amp; 3 in F"."""
    return " ".join(html.unescape(text or "").split())


def part_infos(root):
    """One dict per staff of the score: id, name, abbreviation, staves, clef, transposition,
    unpitched, and for a staff shared by two players their numbers."""
    out = []
    for sp in root.find("part-list").iter("score-part"):
        part = root.find("part[@id='%s']" % sp.get("id"))
        a = part.find("measure/attributes")
        clef = a.find("clef") if a is not None else None
        notes = [n for n in part.iter("note") if n.find("rest") is None]
        info = dict(id=sp.get("id"), name=squash(sp.findtext("part-name")), abbreviation=squash(sp.findtext("part-abbreviation")),
                    staves=int(a.findtext("staves") or 1) if a is not None else 1,
                    clef=(clef.findtext("sign") or "") + (clef.findtext("line") or "") if clef is not None else "",
                    transposition=list(make_part.transposition(part)),
                    unpitched=bool(notes) and all(n.find("unpitched") is not None for n in notes),
                    measures_with_notes=sum(1 for m in part.findall("measure") if any(n.find("rest") is None for n in m.findall("note"))))
        info["strings"] = string_kind(sp, info["name"], info["abbreviation"])
        shown = name_as_shown(sp, info["name"])
        if shown != info["name"]:
            info["shown"] = shown                   # "B\u266d Clarinet 1" on the page, "Bb Clarinet 1" in the name of the file
        lines = [l.strip() for l in html.unescape(sp.findtext("part-name") or "").split("\n") if l.strip()]
        if len(lines) > 1 and (lines[0].startswith("in ") or sum(1 for l in lines if re.match(r"in\s", l)) > 1):
            info["name_lines"] = lines              # "in Fa / Corni / in Si♭": one label for two staves
        numbers = make_part.staff_players(info["name"])
        # (the numbers in "Violin 1 div(2)" name a section and its second staff, not two players)
        if len(numbers) == 2 and info["staves"] == 1 and not (info["strings"] and re.search(r"\bdiv", info["name"], re.I)):
            info["players"] = numbers
        word = (info["name"].split() or [""])[0]
        if "players" not in info and info["staves"] == 1 and not info["unpitched"]:
            if word in PLURAL and two_players(part):
                info["players"], info["plural"] = [1, 2], PLURAL[word]
            elif word and not numbers and not re.search(r"\d", info["name"]) and make_part.one_note_instrument(root, info["id"]) and says_two(part):
                info["players"], info["plural"] = [1, 2], word      # ("Flute", with "a 2" over its staff)
        out.append(info)
    return out


# instruments that never go without one of these clefs in a finished score: (name, the signs). "Alto" is left out: it is a
# viola in French and a singer elsewhere
USUAL_CLEFS = [(r"\bviolas?\b|\bviole\b|\bbratschen?\b", ("C",)),
               (r"violoncell|\bcell[oi]\b|contrabass\b|double bass|kontrabass|contrebasse|\bbassoon|\bfagott|\bbasson|\btrombone|\bposaune|\btuba\b", ("F", "C")),
               (r"\bviolin|\bflute|\bpiccolo|\boboe|\btrumpet", ("G",)),
               (r"\bpiano\b|\bpianoforte\b|\bharp\b|\bharpsichord|\borgan\b", ("F",))]


def odd_clefs(root, infos):
    """Staves written in a clef their instrument is not written in, from the first measure to the last (a viola that
    never has an alto clef, a piano without a bass clef): a file played in, or made from a MIDI file or a scan, not
    exported from the finished score. A transposing part may have its own custom and is not named."""
    out = []
    for i in infos:
        if i["unpitched"] or not i["measures_with_notes"] or any(i["transposition"]):
            continue
        signs = {c.findtext("sign") for c in root.find("part[@id='%s']" % i["id"]).iter("clef")}
        usual = next((u for pattern, u in USUAL_CLEFS if re.search(pattern, i["name"], re.I)), None)
        if usual and signs and not signs & set(usual):
            out.append(dict(part=i["name"], clefs=sorted(x for x in signs if x), usual=list(usual)))
    return out


def score_doubts(root, infos):
    """Places where the score may lack something, found by rule: nothing is changed there. (kind, staff, measure, words)

    A staff whose first note comes without a dynamic, not before it and not up to the measure after. Players of the
    same instrument, in the same transposition, whose key signatures differ where both have one."""
    out, keys = [], {}
    for i in infos:
        measures = root.find("part[@id='%s']" % i["id"]).findall("measure")
        first = next((k for k, m in enumerate(measures) if any(n.find("rest") is None and n.find("grace") is None and n.find("cue") is None for n in m.iter("note"))), None)
        if first is None:
            continue
        near = measures[:first + 2]
        if not any(True for m in near for _ in m.iter("dynamics")) and not any(
                re.search(r"\b(p{1,4}|m[pf]|f{1,4}|niente|piano|forte)\b", w.text or "") for m in near for w in m.iter("words")):
            out.append(("dynamic", i["name"], int(measures[first].get("number")), "its first note has no dynamic%s" % (
                ", only a hairpin that begins from nothing written" if any(True for m in near for _ in m.iter("wedge")) else ", and none follows in the next measure")))
        if i["unpitched"] or i["staves"] > 1:
            continue
        now, by_measure = None, {}
        for m in measures:
            for f in m.iter("fifths"):
                now = int(f.text)
            by_measure[int(m.get("number"))] = now
        word = re.sub(r"[\s\d.,/&-]+(I{1,3}|IV|V)?\s*", " ", SHARED.sub(r"\1", i["name"])).strip().lower()
        keys.setdefault((word, tuple(i["transposition"])), []).append((i["name"], by_measure))
    if sum(1 for x in out if x[0] == "dynamic") * 3 > len(infos):
        out = []                                # a score that writes few dynamics (Baroque music): nothing is missing there
    for staves in keys.values():
        for name, key in staves[1:]:
            other, ref = staves[0]
            apart = [m for m in key if None not in (key[m], ref.get(m)) and key[m] != ref[m]]
            if apart:
                sign = lambda n: "none" if n == 0 else "%d %s" % (abs(n), ("sharp" if n > 0 else "flat") + ("s" if abs(n) > 1 else ""))
                out.append(("key", name, apart[0], "its key signature (%s) is not that of %s (%s), %s" % (
                    sign(key[apart[0]]), other, sign(ref[apart[0]]), "in the whole piece" if len(apart) == len(key) else "mm. " + ", ".join(
                        str(a) if a == b else "%d-%d" % (a, b) for a, b in ranges(apart)))))
    return out


def fewest_players(pairs):
    """[[staves of player 1], [staves of player 2], ...] for percussion staves: in the order of the score each staff goes
    to the first player none of whose staves ever plays in the same measure. A proposal: the file does not say who plays what."""
    apart = {frozenset((x["a"], x["b"])) for x in pairs if not x["together"]}
    players = []
    for staff in dict.fromkeys(n for x in pairs for n in (x["a"], x["b"])):
        mine = next((p for p in players if all(frozenset((staff, s)) in apart for s in p)), None)
        if mine is None:
            players.append([staff])
        else:
            mine.append(staff)
    return players


TITLE_HEIGHT = 100              # tenths above the staff from which a text over the first measure belongs to the title


def title_words(root):
    """Staff texts that are lines of the title: over the first measure, so far above their staff that they stand
    beside the title ("Movement I", the name of the work) or the same as a line of it; and the composer's name
    wherever it is set as staff text. [dict(part_id, measure, text)]. A tempo mark is none, wherever it stands."""
    out, block = [], {k: squash(v) for k, v in make_part.title_block(root).items() if v}
    for part in root.findall("part"):
        for i, m in enumerate(part.findall("measure")):
            for d in m.findall("direction"):
                words = d.findall("direction-type/words")
                if not words or d.find("direction-type/metronome") is not None or (d.find("sound") is not None and d.find("sound").get("tempo")):
                    continue
                text = squash(make_part.words_text(d))
                high = all(float(w.get("default-y") or 0) + float(w.get("relative-y") or 0) >= TITLE_HEIGHT for w in words)
                if text == block.get("composer") or i == 0 and (high or text in block.values()):
                    out.append(dict(part_id=part.get("id"), measure=int(m.get("number")) if (m.get("number") or "").isdigit() else i + 1, text=make_part.words_text(d)))
    return out


def name_as_shown(sp, name):
    """The name of a staff as the page of the score shows it: with the flat or sharp the program writes apart from
    the plain name (<part-name-display>; MuseScore for every "B\u266d Clarinet"), or "B\u266d" for a plain "Bb"."""
    signs = {"flat": "\u266d", "sharp": "\u266f"}
    display = sp.find("part-name-display")
    if display is not None and display.find("accidental-text") is not None:
        shown = squash("".join((x.text or "") if x.tag == "display-text" else signs.get((x.text or "").strip(), "") for x in display))
        if squash(shown.replace("\u266d", "b").replace("\u266f", "#")).lower() == name.lower():
            return shown
    return with_flat_sign(name)


def with_flat_sign(name):
    """"Clarinet in Bb" -> "Clarinet in B\u266d"."""
    return re.sub(r"\b([ABE])b(?=\s|$)", "\\1\u266d", name)


def printed_names(info):
    """[(printed name, player or None, cue label)] for the part or parts that come out of one staff."""
    flat = lambda t: squash(t).replace("Bb", "B♭").replace("Eb", "E♭")
    if "players" not in info:
        name = info.get("shown", info["name"])
        return [(name, None, flat(info["abbreviation"]) or name)]
    name, abbr = SHARED.match(info["name"]), SHARED.match(info["abbreviation"])
    out = []
    if info.get("plural"):
        base = info["plural"] + info["name"][len(info["name"].split()[0]):]
        head, sep, tail = base.partition(" in ")
        for number in info["players"]:
            printed = flat("%s %d%s%s" % (head, number, sep, tail))
            out.append((printed, number, flat("%s %d" % (info["abbreviation"], number)) if info["abbreviation"] else printed))
        return out
    for number in info["players"]:
        printed = with_flat_sign(squash("%s%d%s" % (name.group(1), number, name.group(4))) if name else "%s (%d)" % (info["name"], number))
        label = flat("%s%d%s" % (abbr.group(1), number, abbr.group(4))) if abbr else printed
        out.append((printed, number, label))
    return out


def activity(root):
    """What every staff does in every measure: {(part id, measure): dict(notes, mean, staves, chords, shapes)}.
    notes counts attacks; mean is the average sounding pitch (MIDI numbers); staves counts the
    attacks on each staff of a two-staff part; shapes says for each staff how many notes its
    upper voice has and whether they are a running figure (RUN notes or more, nearly all of one
    short length: a scale, an arpeggio, a figuration). lines: {staff: how much its line stands out (LINE)}."""
    out, seen = {}, {}
    for part in root.findall("part"):
        pid, chrom = part.get("id"), 0
        div = int(part.findtext("measure/attributes/divisions") or 1)
        dynamic, said = {}, {}                  # the last dynamic of each staff, and where it was last told to sing
        for at, m in enumerate(part.findall("measure")):
            for a in m.findall("attributes"):
                t = a.find("transpose")
                if t is not None:
                    chrom = int(t.findtext("chromatic") or 0) + 12 * int(t.findtext("octave-change") or 0)
            for staff, look in line_looks(m, chrom, int(float(m.findtext("attributes/divisions") or 0)) or div, dynamic, said, at).items():
                seen.setdefault(at, {})[(pid, staff, int(m.get("number")))] = look
            div = int(m.findtext("attributes/divisions") or div)
            notes, pitches, staves, chords = 0, [], defaultdict(int), False
            lengths = defaultdict(lambda: defaultdict(list))        # staff -> voice -> lengths of its notes, in quarters
            for n in m.findall("note"):
                if n.find("rest") is not None or n.find("grace") is not None or n.find("cue") is not None:
                    continue
                if n.find("chord") is not None:
                    chords = True
                elif not any(t.get("type") == "stop" for t in n.findall("tie")):
                    notes += 1
                    staves[n.findtext("staff") or "1"] += 1
                    lengths[n.findtext("staff") or "1"][n.findtext("voice") or "1"].append(int(n.findtext("duration") or 0) / div)
                p = n.find("pitch")
                if p is not None:
                    pitches.append(12 * (int(p.findtext("octave")) + 1) + make_part.SEMI[make_part.STEP[p.findtext("step")]]
                                   + int(float(p.findtext("alter") or 0)) + chrom)
            if notes or pitches:
                shapes = {}
                for staff, voices in lengths.items():
                    upper = voices[min(voices)]
                    most = max(upper.count(x) for x in set(upper))
                    shapes[staff] = dict(n=len(upper), running=len(upper) >= RUN and most >= 0.8 * len(upper)
                                         and max(set(upper), key=upper.count) <= 0.5)
                out[(pid, int(m.get("number")))] = dict(notes=notes, mean=sum(pitches) / len(pitches) if pitches else None,
                                                        staves=dict(staves), chords=chords, shapes=shapes, lines={}, plays={})
    for at in sorted(seen):
        for (pid, staff, num), score in standing_out(seen[at], seen.get(at - 1, {})).items():
            if (pid, num) in out:
                out[(pid, num)]["lines"][staff] = score
                look = seen[at][(pid, staff, num)]      # (what it plays, in one word: the same for lines in unison or octaves)
                out[(pid, num)]["plays"][staff] = "%08x" % (zlib.crc32(repr((look["rhythm"], [t % 12 for t in look["tones"]])).encode()))
    return out


def line_looks(m, chrom, div, dynamic, said, at):
    """What the upper line of each staff of a measure is like: {staff: dict}. dynamic and said go on from measure to measure."""
    events, slurs, pos = defaultdict(list), set(), 0
    for e in m:
        staff = e.findtext("staff") or "1"
        if e.tag == "backup":
            pos -= int(e.findtext("duration"))
        elif e.tag == "forward":
            pos += int(e.findtext("duration"))
        elif e.tag == "direction":
            for d in e.findall("direction-type/dynamics"):
                if len(d) and d[0].tag in LEVEL:
                    dynamic[staff] = LEVEL[d[0].tag]
            if MARKED.search(" ".join(w.text or "" for w in e.iter("words"))):
                said[staff] = at
        elif e.tag == "note" and e.find("grace") is None:
            p, length = e.find("pitch"), int(e.findtext("duration") or 0)
            midi = None if p is None else (12 * (int(p.findtext("octave")) + 1) + make_part.SEMI[make_part.STEP[p.findtext("step")]]
                                           + int(float(p.findtext("alter") or 0)) + chrom)
            if e.find("chord") is not None:
                if midi is not None and events[staff]:
                    events[staff][-1][2] = max(events[staff][-1][2], midi)
                continue
            if midi is not None and e.get("print-object") != "no" and e.find("cue") is None:
                events[staff].append([pos / div, length / div, midi, any(t.get("type") == "stop" for t in e.findall("tie")), e.findtext("voice") or "1"])
                if e.find("notations/slur") is not None:
                    slurs.add(staff)
            pos += length
    out = {}
    for staff, line in events.items():
        if not line:
            continue
        upper = min(x[4] for x in line)
        line = [x for x in line if x[4] == upper]
        struck = [x[2] for x in line if not x[3]]
        moves = [b - a for a, b in zip(struck, struck[1:])]
        time = sum(x[1] for x in line)
        out[staff] = dict(struck=len(struck), time=time, mean=sum(x[1] * x[2] for x in line) / max(time, 1e-6), lengths=len({x[1] for x in line}), pitches=len(set(struck)),
                          repeats=sum(1 for d in moves if d == 0) / len(moves) if moves else 0.0, slurred=staff in slurs,
                          rhythm=tuple((round(x[0], 3), round(x[1], 3)) for x in line), tones=tuple(x[2] for x in line),
                          dynamic=dynamic.get(staff, dynamic.get("1")), marked=staff in said and at - said[staff] <= 8)
    return out


def standing_out(now, before):
    """{(part id, staff, measure number): how much the line stands out among those that sound with it}, by the weights of LINE."""
    if not now:
        return {}
    earlier = {(pid, staff): look for (pid, staff, _), look in before.items()}
    whole, loudest = max(x["time"] for x in now.values()) or 1, max([x["dynamic"] for x in now.values() if x["dynamic"] is not None] or [5])
    rhythms, same = Counter(x["rhythm"] for x in now.values()), Counter((x["rhythm"], tuple(t % 12 for t in x["tones"])) for x in now.values())
    out = {}
    for key, x in now.items():
        was = earlier.get(key[:2])
        others = rhythms[x["rhythm"]] - same[(x["rhythm"], tuple(t % 12 for t in x["tones"]))]
        look = dict(rhythm=min(x["lengths"], 4) / 4, full=x["time"] / whole, held=x["struck"] == 0, pitches=min(x["pitches"], 7) / 7,
                    under=sum(1 for y in now.values() if y["mean"] > x["mean"] + 0.01) / max(1, len(now) - 1),
                    again=was is not None and x["struck"] > 1 and (was["rhythm"], was["tones"]) == (x["rhythm"], x["tones"]), marked=x["marked"],
                    louder=((x["dynamic"] if x["dynamic"] is not None else loudest) - loudest) / 3, with_others=min(others, 6) / 6,
                    height=(x["mean"] - 60) / 12, repeats=x["repeats"], slurred=x["slurred"])
        out[key] = sum(LINE[k] * v for k, v in look.items())
    return out


def is_soloist(info):
    return bool(info.get("soloist")) or info["name"].lower().startswith("solo") or info["abbreviation"].lower().startswith("solo")


def find_soloist(root, infos):
    """Mark the soloist: info["soloist"] = why. A staff called "Solo ..." says so itself. Otherwise
    the title can: "Piano Concerto", "For Piano and String Quintet" name one instrument, and if
    exactly one staff is that instrument, it is the soloist. (A soloist's line is a cue line of
    its own kind: see rank_lines.)"""
    if any(i["name"].lower().startswith("solo") or i["abbreviation"].lower().startswith("solo") for i in infos):
        return
    block = make_part.title_block(root)
    said = " | ".join(block[k] for k in ("title", "subtitle") if block.get(k))
    for word in {i["name"].split()[0] for i in infos if i["name"]}:
        named = re.search(r"\b%s\s+concert(o|ino)\b|\bconcert(o|ino)\s+for\s+%s\b|\bfor\s+(solo\s+)?%s\s+and\b" % ((re.escape(word),) * 3), said, re.I)
        same = [i for i in infos if i["name"].split()[0] == word]
        if named and len(same) == 1:
            same[0]["soloist"] = "the title says \"%s\"" % named.group(0)


def is_principal(info):
    """A first player, a section, or the soloist: the instruments the house style cues from.
    The second violins are a section ("Violin II"); a second wind player ("Horn 2") is not."""
    numbers = [int(x) for x in re.findall(r"\d+", re.split(r"\s+in\s+", info["name"])[0])]
    if re.search(r"\bII\b", info["name"]):
        return re.search(r"violin|viola|cello|bass", info["name"], re.I) is not None
    return not numbers or 1 in numbers


def is_background(info):
    """Instruments a resting player does not listen for: percussion, timpani, harp."""
    return (info["unpitched"] or info["clef"].startswith("percussion")
            or re.search(r"percussion|timpani|harp", info["name"], re.I) is not None)


def rank_lines(measure, infos, act, exclude=()):
    """The staves that could be cued in a measure, best first: [(part id, staff or None, score)], by how much each
    line stands out (LINE), the soloist's less (SOLOIST), percussion, timpani and harp last."""
    ranked = []
    for info in infos:
        a = act.get((info["id"], measure))
        if not a or a["mean"] is None or not a["lines"] or info["id"] in exclude or not is_principal(info):
            continue
        staff = None
        if info["staves"] > 1 and a["staves"]:
            # Of a keyboard part: the staff whose line has a shape (BUSY notes or more that are not
            # a running figure). "Most recognizable" is not "most notes": an arpeggio under a tune
            # has more notes than the tune. Then the staff whose line stands out more.
            shaped = [st for st in a["staves"] if st in a["lines"] and a["shapes"][st]["n"] >= BUSY and not a["shapes"][st]["running"]]
            staff = max(sorted(shaped or [st for st in a["staves"] if st in a["lines"]] or a["staves"]), key=lambda st: a["lines"].get(st, -99))
        score = a["lines"].get(staff, max(a["lines"].values())) + (LINE["background"] if is_background(info) else 0) + (SOLOIST if is_soloist(info) else 0)
        ranked.append((info["id"], int(staff) if staff is not None else None, round(score, 3)))
    return sorted(ranked, key=lambda r: -r[2])


def choose_lines(measures, infos, act):
    """One line for every measure that needs a cue: {measure: (part id, staff or None)}.
    Within a run of neighbouring measures a line is kept unless another one stands out by more
    than STAY, so that a cue of two measures is not handed from one instrument to another."""
    chosen = {}
    for first, last in ranges(measures):
        run = list(range(first, last + 1))
        ranks = [rank_lines(m, infos, act) for m in run]
        cost = [dict() for _ in run]            # cost[i][part id] = (total so far, part id in the measure before)
        for i, ranked in enumerate(ranks):
            for pid, staff, score in ranked:
                before = None
                if i and cost[i - 1]:
                    before = min(cost[i - 1], key=lambda q: cost[i - 1][q][0] + (0 if q == pid else STAY))
                cost[i][pid] = (ranked[0][2] - score + (cost[i - 1][before][0] + (0 if before == pid else STAY) if before else 0), before)
        pid = None
        for i in range(len(run) - 1, -1, -1):
            if pid is None or pid not in cost[i]:
                pid = min(cost[i], key=lambda q: cost[i][q][0]) if cost[i] else None
            if pid is None:
                continue
            chosen[run[i]] = next(c for c in ranks[i] if c[0] == pid)[:2]
            pid = cost[i][pid][1]
    return chosen


def how_sure(facts, line):
    """", clear", ", unsure" or "" for a line the scripts chose: how far it stands before every other line in its measures."""
    ahead = []
    for m in range(line["measures"][0], line["measures"][1] + 1):
        at = dict(facts["cue_strength"].get(str(m), {}))
        own = at.get("%s %s" % (line["source"], line.get("staff") or ""))
        if own is None:
            if at:
                ahead.append(-1.0)
            continue
        others = [v for v, plays_ in at.values() if plays_ != own[1]]       # (an instrument that plays the same line is no other line)
        ahead.append(own[0] - max(others) if others else 9.0)
    return "" if not ahead else ", clear" if min(ahead) >= CLEAR else ", unsure" if min(ahead) < UNSURE else ""


def plays(act, line, m):
    """Whether a line has notes in a measure (an attack, or a note held into it); of a keyboard
    staff, an attack on that staff."""
    a = act.get((line[0], m))
    if not a or a["mean"] is None:
        return False
    return line[1] is None or not a["staves"] or a["staves"].get(str(line[1]), 0) > 0


def attacks(act, line, m):
    """Whether a line strikes a note in a measure (not only holds one from before)."""
    a = act.get((line[0], m))
    if not a or not a["notes"]:
        return False
    return line[1] is None or a["staves"].get(str(line[1]), 0) > 0


def passage_line(first, last, kind, line_at, act):
    """The one line of a cue passage [first, last] (a cue stays with one instrument), from the lines
    chosen measure by measure (line_at). Of those lines, the one that carries the most of the
    passage: from the first measure in which it strikes a note to the last in which it sounds.
    Where two carry the same, for a cue before an entrance the one that reaches the entrance, for
    a landmark cue the one that is at the landmark; then the line the cue begins with.
    A line that does not carry the whole passage leaves the measures at its ends to rest
    (draft_plan.py), and the cue is shorter: two measures only where one instrument carries both.
    None when no measure has a line."""
    have = list(dict.fromkeys(line_at[m] for m in range(first, last + 1) if line_at.get(m)))
    if not have:
        return None

    def carried(line):
        start = next((m for m in range(first, last + 1) if attacks(act, line, m)), None)
        end = next((m for m in range(last, first - 1, -1) if plays(act, line, m)), None)
        return (end - start + 1) if start is not None and end is not None and end >= start else 0

    def reach(line):
        return plays(act, line, last) if kind == "entry" else attacks(act, line, first)
    return max(have, key=lambda line: (carried(line), reach(line), line == have[0]))


def passage_lines(needs, line_at, act):
    """One line for every cue passage of every part: {(part name, first, last): line}."""
    return {(name, a, b): passage_line(a, b, kind, line_at, act) for name, cues in needs.items() for a, b, kind in cues}


_FILE_PASSAGES = {}


def file_cue_passages(root, infos):
    """The cues the file itself holds for its parts (make_part.file_cues), passage by passage, with
    the line of the score each was taken from, as far as that can be told:
    [dict(part_id, measures=[first, last], lines=[[first, last, line or None]], share)], a line
    being dict(source, staff, voice, player) as in the piece file's "cue_lines".
    A line is told by its notes: of every staff (each staff of a part on two, each voice, the upper
    or the lower notes of a staff for two players) the one whose notes stand where the cue's notes
    stand, with the same pitches whatever the octave; share is the part of the cue's notes it has.
    A cue that no one staff has (it goes from one instrument to another) is told measure by
    measure. Under 0.8 no line is named."""
    if id(root) in _FILE_PASSAGES and _FILE_PASSAGES[id(root)][0] is root:
        return _FILE_PASSAGES[id(root)][1]
    held = make_part.file_cues(root)
    by_id = {i["id"]: i for i in infos}
    out = []

    def line_notes(part, m, staff, voice, pick, chrom):
        """{onset: sounding pitch class} of one line in one measure."""
        measure = part.find("measure[@number='%d']" % m)
        if measure is None:
            return {}
        div = int(next((a.findtext("divisions") for mm in part.findall("measure") for a in mm.findall("attributes") if a.findtext("divisions")), 1))
        notes = [n for n in measure.findall("note") if n.find("grace") is None and n.find("cue") is None
                 and n.get("print-object") != "no" and (staff is None or n.findtext("staff") in (None, str(staff)))]
        v = voice
        if v is None:
            sounding = [n.findtext("voice") for n in notes if n.find("rest") is None]
            v = sounding[0] if sounding else None
        spans = make_part.note_spans(measure)
        at = defaultdict(list)
        for n in notes:
            if n.find("pitch") is not None and n.findtext("voice") == v:
                at[Fraction(spans[id(n)][0], div)].append(make_part.midi_of(n) + chrom)
        return {on: (max(ps) if pick == "top" else min(ps)) % 12 for on, ps in at.items()}

    def best_line(pid, measures, run, chrom):
        """(share, line) of the staff that has most of the cue's notes in these measures."""
        want = {(m, on): (midi + chrom) % 12 for m in run for on, _, midi in measures[m]}
        best = None
        for info in infos:
            if info["id"] == pid or info["unpitched"]:
                continue
            src = root.find("part[@id='%s']" % info["id"])
            c2 = make_part.transposition(src)[1]
            voices = sorted({n.findtext("voice") for m in run for mm in src.findall("measure[@number='%d']" % m) for n in mm.findall("note")
                             if n.find("pitch") is not None and n.findtext("voice")})
            for staff in ([None] if info["staves"] == 1 else list(range(1, info["staves"] + 1))):
                for voice in [None] + (voices if len(voices) > 1 else []):
                    for pick in (("top", "bottom") if info.get("players") else ("top",)):
                        got = {(m, on): pc for m in run for on, pc in line_notes(src, m, staff, voice, pick, c2).items()}
                        if not got:
                            continue
                        hit = sum(1 for k, pc in want.items() if got.get(k) == pc)
                        rank = (Fraction(hit, len(want)), Fraction(hit, len(got)), voice is None, pick == "top")
                        if best is None or rank > best[0]:
                            line = dict(source=info["id"])
                            if staff is not None:
                                line["staff"] = staff
                            if voice is not None:
                                line["voice"] = voice
                            if info.get("players"):
                                line["player"] = info["players"][0 if pick == "top" else 1]
                            best = (rank, line)
        return (float(best[0][0]), best[1]) if best else (0.0, None)

    for pid, measures in sorted(held.items()):
        if pid not in by_id:
            continue
        chrom = make_part.transposition(root.find("part[@id='%s']" % pid))[1]
        runs = []
        for m in sorted(measures):
            if runs and runs[-1][-1] == m - 1:
                runs[-1].append(m)
            else:
                runs.append([m])
        for run in runs:
            share, line = best_line(pid, measures, run, chrom)
            lines = [[run[0], run[-1], line if share >= 0.8 else None]]
            if share < 0.8 and len(run) > 1:        # a cue that goes from one instrument to another: measure by measure
                lines, shares = [], []
                for m in run:
                    sh, ln = best_line(pid, measures, [m], chrom)
                    ln = ln if sh >= 0.8 else None
                    shares.append(sh)
                    if lines and lines[-1][2] == ln:
                        lines[-1][1] = m
                    else:
                        lines.append([m, m, ln])
                share = min(shares)
            out.append(dict(part_id=pid, measures=[run[0], run[-1]], lines=lines, share=round(share, 2)))
    _FILE_PASSAGES[id(root)] = (root, out)
    return out


def kept_cues(root, infos, piece, entry, play):
    """The file's own cues for one part of the piece file, where the piece keeps them
    ("source_cues": "keep", which the survey proposes when the file has such cues; "rules" leaves
    them out and the rules place the cues): the passages of file_cue_passages for its staff, or None
    when the staff has none or the piece does not keep them. For a player of a shared staff who has
    notes inside a passage, the passage ends before them (the cue was written for his colleague's
    entrance); one that begins with his notes is not his."""
    if (piece or {}).get("source_cues", "keep") != "keep":
        return None
    mine = []
    for c in file_cue_passages(root, infos):
        if c["part_id"] != entry["part_id"]:
            continue
        a, b = c["measures"]
        own = next((m for m in range(a, b + 1) if m in play), None)
        if own is not None:                     # a player of a shared staff who comes in before the cue ends: his cue ends there
            if own == a:
                continue
            b = own - 1
            c = dict(c, measures=[a, b], lines=[[x, min(y, b), line] for x, y, line in c["lines"] if x <= b])
        mine.append(c)
    return mine or None


def player_line(root, info, player):
    """(measures in which the player has notes, report of take_player or None)."""
    part = root.find("part[@id='%s']" % info["id"])
    report = None
    if player is not None:
        part = copy.deepcopy(part)
        report = make_part.take_player(part, info["players"], player)
    play = {int(m.get("number")) for m in part.findall("measure") if any(n.find("rest") is None and n.find("cue") is None for n in m.findall("note"))}
    return play, report


def system_text(root, infos):
    """Text that reads like system text (bold, or with a metronome mark, or a rehearsal letter):
    {measure: {text: [part ids]}}."""
    out = defaultdict(lambda: defaultdict(list))
    for info in infos:
        for m in root.find("part[@id='%s']" % info["id"]).findall("measure"):
            for d in m.findall("direction"):
                words = [w for w in d.iter("words") if (w.text or "").strip()]
                text = make_part.words_text(d)
                for r in d.iter("rehearsal"):
                    if (r.text or "").strip():
                        out[int(m.get("number"))]["[%s]" % r.text.strip()].append(info["id"])
                if text and (any(w.get("font-weight") == "bold" for w in words) or d.find(".//metronome") is not None) \
                        and not make_part.is_navigation(d) and not (make_part.is_instrument_change(text) and d.find(".//metronome") is None):
                    out[int(m.get("number"))][text].append(info["id"])
    return out


def navigation_marks(root):
    """[[measure, what]]: the segno and coda signs, "D.S. al Coda", "To Coda", "Fine" and the like,
    once each, wherever the score writes them."""
    out = set()
    for p in root.findall("part"):
        for m in p.findall("measure"):
            for d in m.findall("direction"):
                if make_part.is_navigation(d):
                    what = make_part.words_text(d) or ("segno" if d.find("direction-type/segno") is not None else "coda sign")
                    out.add((int(m.get("number")), what))
    return [list(x) for x in sorted(out)]


def other_text(root, infos):
    """Playing instructions and other words on the staves (not system text): {text: [(part id, measure)]}."""
    out = defaultdict(list)
    for info in infos:
        for m in root.find("part[@id='%s']" % info["id"]).findall("measure"):
            for d in m.findall("direction"):
                text = make_part.words_text(d)
                if text and not make_part.is_system_text(d):
                    out[text].append((info["id"], int(m.get("number"))))
    return out


def character_words(root, infos):
    """Words about the character of the music on one staff ("eroico", "dolce", "cantabile"), as far
    as the file shows it: italic, above the staff, not part of a dynamic ("sempre f", "subito p"),
    not system text and not a playing technique. Instrument changes, "a2", "pizz." and the like
    are upright or stand below, and are not listed. [{measure, text, part_id}], in score order."""
    out = []
    for info in infos:
        for m in root.find("part[@id='%s']" % info["id"]).findall("measure"):
            for d in m.findall("direction"):
                text = make_part.words_text(d)
                words = [w for w in d.iter("words") if (w.text or "").strip()]
                if text and not make_part.is_system_text(d) and d.get("placement") == "above" and d.find(".//dynamics") is None \
                        and any(w.get("font-style") == "italic" for w in words) and not TECHNIQUE.search(text) \
                        and not make_part.is_instrument_change(text):
                    out.append(dict(measure=int(m.get("number")), text=text, part_id=info["id"]))
    return sorted(out, key=lambda t: (t["measure"], t["text"]))


def stray_text(texts):
    """Words that stand once on one staff and three times or more on one other staff, and nowhere
    else: most likely a text hung on the wrong staff in the score file."""
    out = []
    for text, places in texts.items():
        count = defaultdict(int)
        for pid, _ in places:
            count[pid] += 1
        if len(count) == 2 and sorted(count.values())[0] == 1 and sorted(count.values())[1] >= 3:
            odd = min(count, key=count.get)
            home = max(count, key=count.get)
            out.append(dict(text=text, part_id=odd, measure=next(m for pid, m in places if pid == odd), home=home, home_count=count[home]))
    return out


# a staff called after its player ("Percussion 2"), not after an instrument ("Triangle"): the names
# of his instruments stand over his entrances
PLAYERS_STAFF = re.compile(r"\b(perc|schlagz|schlagw|batterie|bater|slagwerk|slagv|drum ?(set|kit)|drums$|player|spieler)", re.I)
# what a player strikes with ("with soft mallets", "baguette d'eponges"): no instrument
NO_INSTRUMENT = re.compile(r"^(a\s*\d|\d\.(\s*\d\.)*|[ivx]+\.?|div\w*\.?|unis\w*\.?|soli?|tutti|solo)$", re.I)      # words that say how many play
BEATER = re.compile(r"^(?:(?:with|w/|avec|mit|con|two|deux|zwei|due|2)\s+(?:[\w'\u2019-]+\s+){0,3}|(?:[\w'\u2019-]+\s+)?)"
                    r"(?:baguettes?|mailloches?|(?:drum)?sticks?|mallets?|beaters?|brush(?:es)?|schl(?:\u00e4|ae|e)geln?|besen|bacchett[ae]|mazzuol[aeio]|spazzole)\b", re.I)


def percussion_proposal(root, infos, parts, lines):
    """What the scripts propose for every percussion part: ({part name: dict(positions,
    instruments, header, proposed)}, remarks).

    instruments: [[measure, name]], the instrument named over an entrance. The names are the
    upright words over the percussion staves of the score. A score often attaches the name over
    one percussion staff to the staff above it, so each name goes to the percussion part that
    enters there (at that measure or within two after it); between two parts that both enter,
    to the staff the name is attached to, and otherwise to the one that has no name there yet.
    Only a staff called after its player ("Percussion 2") takes a name from another staff: one
    called after its instrument ("Triangle") has its name. Words about a beater ("soft mallets")
    are in no list of instruments, and on a staff called after its instrument they stay where
    they stand.
    positions: {instrument id: 0}: every unpitched note on the line of the staff. Where the score
    puts a note off the line cannot be read from its MusicXML; the composer or the AI changes it.
    header: the instruments in the order they first appear, for the list under the part name."""
    perc = [i for i in infos if make_part.is_percussion(root.find("part[@id='%s']" % i["id"]))]
    name_of = {p["part_id"]: p["name"] for p in parts}
    ids = [i["id"] for i in perc]
    if not ids:
        return {}, []
    entrances = {pid: sorted(m for m in lines[name_of[pid]] if m - 1 not in lines[name_of[pid]]) for pid in ids}
    found = []
    for info in infos:
        for m in root.find("part[@id='%s']" % info["id"]).findall("measure"):
            for d in m.findall("direction"):
                text = make_part.words_text(d)
                words = [w for w in d.iter("words") if (w.text or "").strip()]
                if (text and not NO_INSTRUMENT.match(" ".join(text.split())) and not make_part.is_system_text(d) and d.find("direction-type/dynamics") is None
                        and not any(w.get("font-style") == "italic" for w in words) and d.get("placement") != "below"):
                    found.append((int(m.get("number")), text, info["id"]))
    names = {t for _, t, pid in found if pid in ids}
    by_player = {i["id"] for i in perc if PLAYERS_STAFF.search(i["name"])}
    found = sorted((x for x in found if x[1] in names), key=lambda x: (x[2] not in ids, x[0]))
    given, remarks = {pid: {} for pid in ids}, []
    for m, text, pid in found:
        nxt = {q: next((e for e in entrances[q] if m <= e <= m + 2), None) for q in ids}
        cands = sorted((q for q in ids if nxt[q] is not None and (q == pid or q in by_player)), key=lambda q: (nxt[q] - m, q != pid, nxt[q] in given[q]))
        if not cands:
            remarks.append("m. %d: \"%s\" on the staff of %s stands where %s; it stays as a word of that staff. If it names an "
                           "instrument to have ready, it belongs into `instruments` and `header` of the part" % (m, text, name_of.get(pid, pid),
                           "that staff does not enter" if pid in ids and pid not in by_player else "no percussion part enters"))
            continue
        q = cands[0]
        if q not in by_player and BEATER.match(text):
            continue                            # an instruction on the staff it is for
        rank = lambda c: (nxt[c] - m, c != pid, nxt[c] in given[c])
        if len(cands) > 1 and rank(cands[1]) == rank(q):
            remarks.append("m. %d: \"%s\" could belong to %s or to %s; given to the first" % (m, text, name_of[q], name_of[cands[1]]))
        if nxt[q] in given[q]:
            if given[q][nxt[q]] != text:
                remarks.append("m. %d: %s already has \"%s\" there; \"%s\" is left out" % (nxt[q], name_of[q], given[q][nxt[q]], text))
            continue
        given[q][nxt[q]] = text
    out = {}
    for pid in ids:
        part = root.find("part[@id='%s']" % pid)
        used = dict.fromkeys(n.find("instrument").get("id") for n in part.iter("note")
                             if n.find("unpitched") is not None and n.find("instrument") is not None)
        unnamed = [e for e in entrances[pid] if e not in given[pid]]
        if not given[pid]:
            if pid in by_player:
                remarks.append("%s: no instrument is named over its staff" % name_of[pid])
        elif unnamed and unnamed[0] < min(given[pid]):
            remarks.append("%s: enters in m. %d before any instrument is named" % (name_of[pid], unnamed[0]))
        out[name_of[pid]] = dict(positions={k: 0 for k in used}, instruments=[[m, t] for m, t in sorted(given[pid].items())],
                                 header=", ".join(dict.fromkeys(re.sub(r"^\((.*)\)$", r"\1", t.lstrip("* ").strip(" ,")) for _, t in sorted(given[pid].items()) if not BEATER.match(t))),
                                 proposed=True)
        if not any((x.text or "").strip() == "1" for x in part.iter("staff-lines")):
            out[name_of[pid]]["lines"] = 5          # a drum set and the like: the notes stand where the score puts them
    return out, remarks


def footnotes(root):
    """Text a score prints on one of its pages without tying it to a measure (a footnote):
    [dict(page, text)]. Credits that are no title, name or page number, after the first page or
    beginning with an asterisk. A program may write the furniture of every page as such credits
    (Sibelius 26: the page numbers, and the title lines again on the second page), so these are
    left out: a number alone, a text the first page has too or that stands on three pages or
    more, and a text in the upper half of its page (a footnote stands at the foot)."""
    out = []
    page_h = float(root.findtext("defaults/page-layout/page-height") or 0)
    words = lambda c: " ".join(" ".join((w.text or "") for w in c.findall("credit-words")).split())
    credits = [c for c in root.findall("credit") if words(c) and c.find("credit-type") is None]
    first = {words(c) for c in credits if int(c.get("page") or 1) == 1}
    pages = defaultdict(set)
    for c in credits:
        pages[words(c)].add(int(c.get("page") or 1))
    for c in credits:
        text, page = words(c), int(c.get("page") or 1)
        if not text.startswith("*"):
            y = c.find("credit-words").get("default-y")
            if page <= 1 or re.fullmatch(r"\W*\d+\W*", text) or text in first or len(pages[text]) > 2 \
                    or (page_h and y is not None and float(y) > 0.5 * page_h):
                continue
        if dict(page=page, text=text) not in out:
            out.append(dict(page=page, text=text))
    return out


def line_label(line, parts, infos):
    """How a cue from this line is labelled: its own "label", or the label of the part it comes from."""
    if line.get("label"):
        return line["label"]
    players = next(i for i in infos if i["id"] == line["source"]).get("players")
    player = line.get("player", players[0] if players else None)
    entry = next(p for p in parts if p["part_id"] == line["source"] and p.get("player") == player)
    # (the lower staff of a keyboard or a harp; the second staff of a string section is no hand)
    hands = entry.get("section") is None and not entry.get("in")
    return entry["label"] + (" (left hand)" if hands and line.get("staff") and line["staff"] > 1 else "")


def doubled_dynamics(root):
    """[(part id, measure, dynamic)] where the same dynamic stands twice on one note (read_score has taken most of them out already)."""
    before = make_part.said_twice(root)
    out = []
    for part in root.findall("part"):
        out += [x for x in before if x[0] == part.get("id")]
        for m in part.findall("measure"):
            last = None
            for x in m:
                dyn = x.find("direction-type/dynamics") if x.tag == "direction" else None
                key = None if dyn is None else (tuple(c.tag for c in dyn), x.get("placement"), x.findtext("staff"), x.findtext("offset"))
                if key is not None and key == last:
                    out.append((part.get("id"), int(m.get("number")), "".join(key[0])))
                last = key if x.tag == "direction" else None
    return out


def ranges(numbers):
    """Sorted measure numbers as [first, last] runs."""
    out = []
    for x in sorted(numbers):
        if out and x == out[-1][1] + 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return out


def span(r):
    return "m. %d" % r[0] if r[0] == r[1] else "mm. %d to %d" % (r[0], r[1])


def measure_seconds(root):
    """How long a measure lasts, in seconds: the length most measures have, from the metronome
    marks of the first staff. None when the score has no tempo to go by."""
    import plan_layout
    part = root.find("part")
    if part is None or not any(x.get("tempo") for x in part.iter("sound")):
        return None
    secs = sorted(plan_layout.seconds_per_measure(part).values())
    return round(secs[len(secs) // 2], 2)


def uncued(play, cues, n, limit, resets=()):
    """[[first, last]] stretches of more than `limit` measures in which the player neither plays nor
    has a cue, up to the last entrance. resets: measures after which the count starts again."""
    busy = set(play) | {m for a, b in cues for m in range(a, b + 1)}
    out, run = [], []
    for m in range(1, (max(play) if play else 0) + 1):
        if m - 1 in resets and run:
            if len(run) > limit:
                out.append([run[0], run[-1]])
            run = []
        if m in busy:
            if len(run) > limit:
                out.append([run[0], run[-1]])
            run = []
        else:
            run.append(m)
    return out


def survey(score_path, given=None, start=None):
    """The facts of the score and a piece file with proposals. `given` is a piece file that has
    been worked on: its cues and cue lines are reported in place of the scripts' draft. `start`
    holds what was settled before the draft is made ("rehearsal_marks", "general_pauses",
    "measures_counted_as_one", "title_block"): the draft is made with it and carries it."""
    root = make_part.read_score(score_path)
    make_part.know_staff_names(root)
    # what a piece file adds to the score for every part: its rehearsal letters, and "G.P." over a
    # general pause. The first draft proposes a general pause wherever nobody plays.
    said = given or start or {}
    pauses = said["general_pauses"] if "general_pauses" in said else [] if given else [dict(measures=r, proposed=True) for r in make_part.silent_runs(root)]
    # (an editor's metronome marks in square brackets: listed as the score has them, and left out
    # of everything that follows where the piece file leaves them out of the parts)
    boxed = make_part.bracketed_metronomes(root)
    # (the first draft leaves them out: a landmark must not lead into a mark the parts do not print)
    in_brackets = said.get("metronome_in_brackets") or (None if given or not boxed else "leave out")
    make_part.add_marks(root, dict(rehearsal_marks=said.get("rehearsal_marks"), tempo_marks=said.get("tempo_marks"), general_pauses=pauses, metronome_in_brackets=in_brackets))
    infos = part_infos(root)
    by_id = {i["id"]: i for i in infos}
    if given and any("soloist" in p for p in given["parts"]):       # the piece file says who the soloist is
        for p in given["parts"]:
            if p.get("soloist"):
                by_id[p["part_id"]]["soloist"] = "the piece file says so"
    else:
        find_soloist(root, infos)
    ev = make_part.structure_of(root)
    n = ev["measures"]
    act = activity(root)

    # A string section on several staves of the score is one part (make_part.join_section): the
    # piece file says which staves ("section" of the part, "in" of each other staff), or the
    # draft proposes it (propose_sections; a section the score writes on a pair of staves of its
    # own has no other staff). The other staves stay in the list, each with its label for a cue.
    renamed = {(p["part_id"], p.get("player")): p for p in (given or {}).get("parts", [])}
    if given:
        sections, why_section = {p["part_id"]: list(p["section"]) for p in given["parts"] if p.get("section") is not None}, {}
    else:
        sections, why_section = propose_sections(infos)
        for i in infos:
            if i.get("strings") and i["staves"] > 1 and i["id"] not in sections and not any(i["id"] in v for v in sections.values()):
                sections[i["id"]] = []
    home = {x: own for own, others in sections.items() for x in others}
    own_name = {own: renamed[(own, None)]["name"] if (own, None) in renamed else printed_names(by_id[own])[0][0] for own in sections}
    # one player whose instruments each have a staff ("same_player" of the piece file): one part too
    one_player = {p["part_id"]: list(p["same_player"]) for p in (given or {}).get("parts", []) if p.get("same_player")}
    played_by = {x: renamed[(own, None)]["name"] for own, others in one_player.items() for x in others if (own, None) in renamed}

    # the parts, and the line of each player
    parts, lines, shared = [], {}, {}
    for info in infos:
        for printed, player, label in printed_names(info):
            if info["id"] in home:                  # a staff of a section: named after its part
                printed = "%s / %s" % (own_name[home[info["id"]]], info["abbreviation"] or info["name"])
                if any(p["name"] == printed for p in parts):
                    printed += " (%s)" % info["id"]
            if (info["id"], player) in renamed:     # the piece file has given this part its name and its label
                printed = renamed[(info["id"], player)]["name"]
                label = renamed[(info["id"], player)].get("label", label)
            entry = dict(name=printed, part_id=info["id"], label=label)
            if info.get("soloist"):
                entry["soloist"] = True
            if player is not None:
                entry["player"] = player
            if info["id"] in sections:
                entry["section"] = list(sections[info["id"]])
            elif info["id"] in home:
                entry["in"] = own_name[home[info["id"]]]
            elif info["id"] in one_player:
                entry["same_player"] = one_player[info["id"]]
            elif info["id"] in played_by:
                entry["in"] = played_by[info["id"]]
            elif info["staves"] > 2:
                entry["skip"] = "written on %d staves; the pipeline makes parts on one or two staves" % info["staves"]
            play, report = player_line(root, info, player)
            lines[printed] = play
            if report:
                shared[printed] = report
            parts.append(entry)
    for entry in parts:                             # a section plays where any of its staves does, and so does one player on several staves
        for other in list(entry.get("section") or ()) + list(entry.get("same_player") or ()):
            lines[entry["name"]] = lines[entry["name"]] | next(lines[p["name"]] for p in parts if p["part_id"] == other)
    only = said.get("only") or []                   # (not all parts are asked for)
    for x in only:
        p = next((p for p in parts if p["name"] == x), None)
        if p is None or p.get("in"):
            sys.exit('--only: %s; the parts are: %s' % ('no part is called "%s"' % x if p is None else '"%s" is a staff of the part "%s"' % (x, p["in"]),
                                                        ", ".join(p["name"] for p in parts if not p.get("in"))))
    made = [p for p in parts if not p.get("in") and (not only or p["name"] in only)]    # the parts to make: a staff of a section is made with its part
    asked = {x for p in made for x in [p["part_id"]] + list(p.get("section") or ()) + list(p.get("same_player") or ())}
    shared = {k: v for k, v in shared.items() if next(p["part_id"] for p in parts if p["name"] == k) in asked}

    # one instrument alone, and nobody at all
    playing = {m: sorted({pid for (pid, mm) in act if mm == m}) for m in range(1, n + 1)}
    alone = []
    for pid in by_id:
        run = []
        for m in range(1, n + 2):
            if m <= n and playing[m] == [pid]:
                run.append(m)
            else:
                if len(run) >= SOLO_STRETCH:
                    alone.append(dict(part_id=pid, measures=[run[0], run[-1]]))
                run = []
    silent = ranges([m for m in range(1, n + 1) if not playing[m]])

    # system text: on how many staves, and spelled how
    texts = system_text(root, infos)
    # (a tempo mark over the top staff, with a metronome mark or marked in the file as text of the whole
    # score, is for everyone, and nobody has to be asked about it)
    top = root.find("part")
    for_all = {(int(m.get("number")), make_part.words_text(d)) for m in top.findall("measure") for d in m.findall("direction")
               if d.get("system") or d.find(".//metronome") is not None}
    one_staff, spellings = [], []
    for m in sorted(texts):
        for text, pids in texts[m].items():
            if len(pids) == 1 and not text.startswith("[") and (m, text) not in for_all:
                one_staff.append(dict(measure=m, text=text, part_id=pids[0]))
        seen = defaultdict(set)
        for text in texts[m]:
            seen[re.sub(r"[^a-z0-9]", "", text.lower())].add(text)
        spellings += [dict(measure=m, texts=sorted(v)) for v in seen.values() if len(v) > 1]

    # where the rules put cues, part by part; the landmark passages are those of the piece file, or drafted from the marks
    unit = int(said.get("measures_counted_as_one", 1))      # how many written measures the cue rules count as one
    pool = [tuple(l["measures"]) for l in given["landmarks"]] if given and "landmarks" in given else plan_rests.landmark_pool(ev, n, unit)
    needs, long_rests, kept_lines, too_long = {}, {}, {}, []
    for entry in made:
        info = by_id[entry["part_id"]]
        p = plan_rests.plan(lines[entry["name"]], n, ev, shows_key=not info["unpitched"], pool=pool, unit=unit)
        needs[entry["name"]] = [[first, first + length - 1, role] for first, length, role in p["cues"]]
        long_rests[entry["name"]] = [[first, first + length - 1] for first, length in p["long"]]
        play = lines[entry["name"]]
        kept = kept_cues(root, infos, said, entry, play)        # ("source_cues" of the piece file, or of the start file)
        if given and entry["name"] in given.get("cues", {}):
            needs[entry["name"]] = [[a, b, "entry" if b + 1 in play else "anchor"] for a, b in given["cues"][entry["name"]]]
            long_rests[entry["name"]] = uncued(play, given["cues"][entry["name"]], n, plan_rests.limit_for(unit), plan_rests.resets_for(ev, unit))
        elif kept:                              # the cues the file holds for this staff, kept ("source_cues")
            here = [c["measures"] for c in kept]
            needs[entry["name"]] = [[a, b, "entry" if b + 1 in play else "anchor"] for a, b in here]
            long_rests[entry["name"]] = uncued(play, here, n, plan_rests.limit_for(unit), plan_rests.resets_for(ev, unit))
            kept_lines[entry["name"]] = {(a, b) for c in kept for a, b, line in c["lines"] if line is not None}
        if not kept:
            cued = {m for a, b, _ in needs[entry["name"]] for m in range(a, b + 1)}
            too_long += [[entry["name"], a, b] for a, b in plan_rests.too_long(play, cued, n, ev, unit)
                         if not check_piece.long_rest_settled(said, entry["name"], a, b)]

    # a line for every measure in which some part needs a cue (a kept cue of the file brings its line with it)
    with_line = lambda name, first, last: any(a <= first and last <= b for a, b in kept_lines.get(name, ()))
    wanted = defaultdict(list)
    for name, cues in needs.items():
        for first, last, _ in cues:
            for m in range(first, last + 1):
                if not with_line(name, m, m):
                    wanted[m].append(name)
    stands = {m: rank_lines(m, infos, act) for m in wanted}
    choice = {m: [c[:2] for c in ranked] for m, ranked in stands.items()}
    settled = {m for line in (given or {}).get("cue_lines", []) for m in range(line["measures"][0], line["measures"][1] + 1)}
    picked = choose_lines(sorted(m for m in wanted if m not in settled), infos, act)
    # A cue stays with one instrument: every passage gets one line (passage_line). Where the
    # passages of several parts meet in a measure, the line most of them have there is the line
    # of all parts; a passage with another line gets a line of its own for its parts ("parts").
    # A measure counts for a line only where the line has notes in it.
    open_needs = {name: [c for c in cues if not any(m in settled for m in range(c[0], c[1] + 1)) and not with_line(name, c[0], c[1])
                         and all(m in wanted for m in range(c[0], c[1] + 1))]
                  for name, cues in needs.items()}
    own = passage_lines(open_needs, picked, act)
    votes = defaultdict(collections.Counter)
    for (name, a, b), line in own.items():
        for m in range(a, b + 1):
            if line is not None and plays(act, line, m):
                votes[m][line] += 1
    order = lambda m, line: next((k for k, c in enumerate(choice[m]) if tuple(c) == line), len(choice[m]))
    common = {}
    for m in sorted(wanted):
        if m in settled:
            continue
        if votes[m]:
            common[m] = max(votes[m], key=lambda line: (votes[m][line], line == picked.get(m), -order(m, line)))
        elif picked.get(m):
            common[m] = picked[m]
    for key, line in own.items():               # a passage takes the common line where that line carries it too
        name, a, b = key
        there = {common.get(m) for m in range(a, b + 1)}
        if line is not None and there != {line} and len(there) == 1 and None not in there:
            other = there.pop()
            if attacks(act, other, a) and plays(act, other, b):
                own[key] = other
    cue_lines = []
    for m in sorted(common):
        best = common[m]
        if cue_lines and cue_lines[-1]["measures"][1] == m - 1 and (cue_lines[-1]["source"], cue_lines[-1]["staff"]) == best:
            cue_lines[-1]["measures"][1] = m
        else:
            cue_lines.append(dict(measures=[m, m], source=best[0], staff=best[1], proposed=True))
    separate = defaultdict(list)
    for (name, a, b), line in own.items():
        if line is not None and any(common.get(m) != line for m in range(a, b + 1)):
            separate[(a, b, line)].append(name)
    cue_lines += [dict(measures=[a, b], source=line[0], staff=line[1], parts=names, proposed=True) for (a, b, line), names in separate.items()]
    cue_lines.sort(key=lambda l: (l["measures"][0], "parts" in l))

    facts = dict(score=os.path.basename(score_path), measures=n, staves=infos, measure_numbers=score_shape.two_counts(score_shape.labels(root)),
                 taken_apart=score_shape.taken_apart(root), structure=dict(
                     rehearsal=ev["rehearsal"], tempo=ev["tempo"], a_tempo=ev["other"], key_changes=sorted(ev["key"]),
                     fermatas=sorted(ev["fermata"]), repeats=sorted(ev["repeat"]), measure_seconds=measure_seconds(root),
                     navigation=navigation_marks(root), time_changes=sorted(ev.get("time", ())), irregular=sorted(ev.get("irregular", ()))),
                 shared_staves=shared, alone=alone, nobody_plays=silent, text_on_one_staff=one_staff, spellings=spellings,
                 doubled_dynamics=[list(x) for x in doubled_dynamics(root)], cue_needs=needs, long_rests_without_cue=long_rests,
                 cue_candidates={str(m): [list(c) for c in choice[m][:4]] for m in sorted(choice)},
                 cue_strength={str(m): {"%s %s" % (pid, staff or ""): [v, act[(pid, m)]["plays"].get(str(staff or 1), "")] for pid, staff, v in stands[m][:6]} for m in sorted(stands)},
                 no_line_to_cue=sorted(m for m in wanted if not choice[m]))
    facts["sections"] = [dict(part=own_name[own], part_id=own, staves=[dict(part_id=x, name=by_id[x]["name"], abbreviation=by_id[x]["abbreviation"],
                                                                             why=why_section.get(x, "")) for x in others],
                              own_staves=by_id[own]["staves"]) for own, others in sections.items()]
    facts["hidden_staves"] = make_part.hidden_staves(root)
    facts["doubled_slurs"] = make_part.slurs_twice(root)
    # Unpitched percussion on staves of their own: which of them ever play in the same measure.
    # How many players there are is not in the file; a part is made for each player (Q1).
    drums = [p for p in parts if by_id[p["part_id"]]["unpitched"] and by_id[p["part_id"]]["staves"] == 1 and p["name"] in lines]
    facts["percussion_staves"] = [dict(a=x["name"], b=y["name"], together=sorted(lines[x["name"]] & lines[y["name"]]))
                                  for i, x in enumerate(drums) for y in drums[i + 1:]] if len(drums) > 1 else []
    if len(drums) > 1:                          # words over measures of rest often name what the player has to have ready
        staff_of = {p.get("id"): p for p in root.findall("part")}
        facts["percussion_words_over_rests"] = [
            dict(name=x["name"], measure=int(m.get("number")), text=text) for x in drums for m in staff_of[x["part_id"]].findall("measure")
            if not any(e.find("rest") is None for e in m.findall("note")) for d in m.findall("direction") if d.get("system") is None
            for text in [" ".join(" ".join(w.text or "" for w in d.iter("words")).split())] if text]
    facts["metronome_in_brackets"] = boxed
    name_by_id = {i["id"]: i["name"] for i in infos}
    facts["players_marks"] = [dict(x, name=name_by_id.get(x["part_id"], x["part_id"])) for x in make_part.split_marks(root)]
    facts["dynamics_in_brackets"] = [dict(x, part_id=i["id"], name=i["name"]) for i in infos for x in make_part.alternatives(root, i["id"])]
    odd = [float(a.text) for a in root.iter("alter") if a.text and abs(float(a.text) * 2 - round(float(a.text) * 2)) > 0.01]
    facts["odd_alters"] = dict(count=len(odd), examples=sorted({round(x, 2) for x in odd})[:4]) if odd else {}
    facts["odd_clefs"] = odd_clefs(root, infos)
    facts["score_doubts"] = score_doubts(root, infos)
    held = make_part._PLAYBACK.get(id(root))
    facts["playback_notes"] = {pid: ms for pid, ms in (held[1] if held else {}).items()}
    # grace notes written after their note (the end of a trill): a program can hold one for playback and hide it on the page
    facts["graces_after"] = {pid: ms for pid, ms in ((part.get("id"), [int(m.get("number")) for m in part.findall("measure") if make_part.after_graces(m)])
                                                      for part in root.findall("part")) if ms}
    # measures with a barline inside them (a repeat sign before an upbeat); those the file wrote as two measures are named
    inside = sorted({int(m.get("number")) for m in root.iter("measure") if make_part.mid_barlines(m)})
    facts["barlines_inside"] = dict(measures=inside, joined=[m for m in make_part.measures_joined(root) if m in inside])
    facts["jazz_signs"] = dict(chord_symbols=sum(1 for _ in root.iter("harmony")),
                               slash_measures=sum(1 for ms in root.iter("measure-style") for x in ms if x.tag in ("slash", "beat-repeat") and x.get("type") == "start")
                               + sum(1 for n in root.iter("notehead") if n.text == "slash"))
    texts = other_text(root, infos)
    # notes no single player plays together, on the staff of one player: two notes at once for a
    # wind or brass instrument, two notes on one string for a string instrument
    facts["notes_at_once"] = []
    for i in infos:
        keep = None if "players" in i or i["id"] not in asked else make_part.unplayable_together(root, i["id"])
        if keep is None:
            continue
        measures = root.find("part[@id='%s']" % i["id"]).findall("measure")
        apart = make_part.divided_measures(measures) if make_part.open_strings(root, i["id"]) is not None else set()
        found = [(int(m.get("number")), x) for m in measures if int(m.get("number")) not in apart for x in make_part.notes_at_once(m, keep=keep)]
        if found:
            facts["notes_at_once"].append(dict(part_id=i["id"], staff=i["name"], strings=make_part.open_strings(root, i["id"]) is not None,
                                               measures=sorted({m for m, _ in found}), pitches=[list(x) for x in dict.fromkeys(tuple(x) for _, x in found)]))
    facts["other_text"] = [dict(text=t, count=len(v), staves=[by_id[pid]["name"] for pid in dict.fromkeys(pid for pid, _ in v)])
                           for t, v in sorted(texts.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    facts["stray_text"] = stray_text(texts)
    # Words on one staff that may be meant for everyone: a style indication ("eroico") can be
    # attached to one staff only in a notation program. Listed: words about the character of the
    # music (character_words). Proposed for everyone by the scripts: only where the staff that
    # carries the word rests in that measure, so that it cannot be meant for that player alone.
    # The others are the AI's to judge.
    facts["character_words"] = [dict(t, staff_rests=(t["part_id"], t["measure"]) not in act,
                                     playing=[by_id[p]["name"] for p in playing[t["measure"]] if p != t["part_id"]])
                                for t in character_words(root, infos)]
    for_all = [dict(measure=t["measure"], text=t["text"], proposed=True) for t in facts["character_words"] if t["staff_rests"]]
    remove = {}
    for st in facts["stray_text"]:              # proposed: the part does not print it
        for part in parts:
            if part["part_id"] == st["part_id"]:
                remove.setdefault(part.get("in") or part["name"], []).append([st["measure"], st["text"]])
    facts["title_words"] = [dict(x, name=part.get("in") or part["name"]) for x in title_words(root) for part in parts if part["part_id"] == x["part_id"]]
    for x in facts["title_words"]:              # proposed as well: they are lines of the title block
        remove.setdefault(x["name"], []).append([x["measure"], x["text"]])
    facts["title_block"] = make_part.title_block(root)
    # What a part gets that the score does not have. A part that has finished long before the end:
    # "Tacet al fine" over its last rest, when that rest is ten measures or more and is divided
    # (by a rehearsal letter, a tempo mark, a key change), so that the page alone would not say
    # that nothing follows. A harp: the pedal diagram it begins with.
    breaks = plan_rests.break_points(ev)
    tacet, pedals = [], {}
    for entry in made:
        if "skip" in entry:
            continue
        last = max(lines[entry["name"]] or [0])
        if last and n - last >= TACET_FROM and any(last + 1 < b <= n for b in breaks):
            tacet.append(dict(part=entry["name"], measure=last + 1, proposed=True))
        if make_part.is_harp(root, entry["part_id"]):
            pedals[entry["name"]] = dict(pedals=make_part.first_pedals(root.find("part[@id='%s']" % entry["part_id"])), proposed=True)
    percussion, perc_remarks = percussion_proposal(root, infos, parts, lines)
    if given and "percussion" in given:
        percussion = given["percussion"]
    facts["percussion"] = dict(remarks=perc_remarks, footnotes=footnotes(root),
                               instruments={sp.get("id"): {si.get("id"): squash(si.findtext("instrument-name") or "") for si in sp.findall("score-instrument")}
                                            for sp in root.find("part-list").iter("score-part") if sp.get("id") in {p["part_id"] for p in parts if p["name"] in percussion}})
    # A footnote of the score goes to the foot of the page of the part that prints its mark: the
    # notes of the score, in order, are paired with the names that begin with an asterisk.
    starred = sorted((m, name) for name, p in percussion.items() for m, t in p.get("instruments", []) if t.startswith("*"))
    notes = [dict(part=name, measure=m, text=f["text"], proposed=True) for (m, name), f in zip(starred, facts["percussion"]["footnotes"])]
    if given and "footnotes" in given:
        notes = given["footnotes"]
    if given and "tacet" in given:
        tacet = given["tacet"]
    if given and "harp_pedals" in given:
        pedals = given["harp_pedals"]
    facts["tacet"] = [dict(t, last_played=t["measure"] - 1, rest=n - t["measure"] + 1) for t in tacet]
    piece = dict(score=os.path.basename(score_path), title_block=facts["title_block"], parts=parts, text_replace={}, text_remove=remove,
                 text_for_all=for_all, tacet=tacet, harp_pedals=pedals, percussion=percussion, footnotes=notes, cue_lines=cue_lines,
                 landmarks=[dict(measures=list(p), proposed=True) for p in pool], cues={}, rest_breaks={}, adjust={}, judged=[],
                 rehearsal_marks=(start or {}).get("rehearsal_marks", []), general_pauses=pauses, measures_counted_as_one=unit)
    if start and start.get("title_block"):
        piece["title_block"] = start["title_block"]
    piece["paper"] = said.get("paper", "10x13")
    full = said.get("full_pages") or [e["name"] for e in parts if is_soloist(by_id[e["part_id"]]) and by_id[e["part_id"]]["staves"] > 1 and "in" not in e]
    if full:                                    # five systems on every page of a solo keyboard part (house style 7.4)
        piece["full_pages"] = list(full)
    if only:
        piece["only"] = list(only)
    if facts["metronome_in_brackets"]:          # an editor's metronome marks: left out unless the piece file keeps them (house style 12)
        piece["metronome_in_brackets"] = in_brackets or "leave out"
    # cues the file holds for its parts: kept unless the composer says otherwise (he said: keep them, or ask)
    label_of = lambda line: line_label(line, parts, infos) if line else "?"
    facts["file_cues"] = [dict(part_id=c["part_id"], staff=by_id[c["part_id"]]["name"], measures=c["measures"], share=c["share"],
                               lines=[[a, b, label_of(line)] for a, b, line in c["lines"]]) for c in file_cue_passages(root, infos)]
    if facts["file_cues"]:
        piece["source_cues"] = said.get("source_cues", "keep")
    at = lambda m: ("letter %s" % ev["rehearsal"][m] if m in ev["rehearsal"] else "key change" if m in ev["key"] else "")
    said_at = lambda m: " ".join((ev["tempo"].get(m) or ev["other"].get(m) or "").split())[:28]
    into = lambda m: ("into \"%s\"" % said_at(m) if said_at(m) else "into a metronome mark") if (m in ev["tempo"] or m in ev["other"]) else ""
    # the beginning of the piece, where a part has its cue (plan_rests, rule 3a), stands in the list with the passages of the pool
    opening = sorted({(c[0], c[1]) for cues in needs.values() for c in cues if c[2] == "opening"} - set(pool))
    # so does a rehearsal letter where a part has a landmark because the list has nothing near (plan_rests, rule 3)
    lettered = sorted({(c[0], c[1]) for cues in needs.values() for c in cues if c[2] == "anchor at a letter"} - set(pool) - set(opening))
    facts["landmarks"] = [dict(measures=list(p), at=("the beginning" if p[0] == 1 else at(p[0]) or into(p[1] + 1) or ""),
                               taken_by=[name for name, cues in needs.items() if any(c[2] != "entry" and c[0] <= p[1] and p[0] <= c[1] for c in cues)],
                               **(dict(rule="letter") if p in lettered else {}))
                          for p in sorted(opening + lettered + list(pool))]
    if given:                                   # the piece file as it stands, plus a line for measures it does not cover yet
        piece = dict(given, cue_lines=sorted(given.get("cue_lines", []) + [dict(l, missing=True) for l in cue_lines],
                                             key=lambda l: l["measures"][0]))
    # Cue passages that would take their notes from more than one instrument: the lines the piece
    # file has for their measures differ (lines chosen for the cues of other parts). Each is judged
    # (cue-decisions.md 2.6). Not listed: the cue on the first measures of the piece, which stays
    # with one line by rule (draft_plan.py), and a passage decided for its part already (lines that
    # name the part, a record of `judged` for it, or its own list of cues with confirmed lines).
    # Beside them, cues with at most one new note in every measure: a held note gives a resting
    # player nothing to count by (cue-decisions.md 2.9). Only where a measure is counted as itself:
    # one note in each of two short measures is a beat.
    mixed, held = [], []
    counted = int(piece.get("measures_counted_as_one") or 1)
    for entry in made:
        name = entry["name"]
        lines = {}
        for line in sorted(piece.get("cue_lines", []), key=lambda l: "parts" in l):
            if "parts" in line and name not in line["parts"]:
                continue
            for m in range(line["measures"][0], line["measures"][1] + 1):
                lines[m] = line
        for first, last, role in needs[name]:
            here = [lines[m] for m in range(first, last + 1) if m in lines and not with_line(name, m, m)]
            line = here[-1] if here else None
            if (line and counted == 1 and (line.get("proposed") or line.get("missing"))
                    and all((act.get((lines[m]["source"], m)) or {"notes": 0})["notes"] <= 1 for m in range(first, last + 1) if m in lines)
                    and not any(j.get("part") == name and min(j["measures"]) <= last and first <= max(j["measures"]) for j in piece.get("judged", []))):
                held.append([name, first, last, line_label(line, parts, infos)])
            labels = list(dict.fromkeys(line_label(l, parts, infos) for l in here))
            if role == "opening" or len(labels) < 2:
                continue
            if all(name in l.get("parts", ()) for l in here):
                continue
            if any(j.get("part") == name and min(j["measures"]) <= last and first <= max(j["measures"]) for j in piece.get("judged", [])):
                continue
            if given and name in given.get("cues", {}) and not any(l.get("proposed") or l.get("missing") for l in here):
                continue
            mixed.append([name, first, last, labels])
    facts["cues_from_two_instruments"] = mixed
    facts["cues_of_held_notes"] = held
    facts["rests_too_long"] = too_long
    return facts, piece, by_id, wanted


def questions(facts, piece, by_id, wanted):
    """The survey as a text to go through with the composer."""
    name_of = lambda pid: by_id[pid]["name"]
    out = ["# Questions before the parts are made", "",
           "Score: %s, %d measures, %d staves." % (facts["score"], facts["measures"], len(facts["staves"])), "",
           "Each section states what the score shows and what will be done if nothing is said. There are three ways to answer:", "",
           "- **A. Take everything as proposed.** Nothing more to do. The parts are made from the proposals, and the review list names every "
           "decision nobody confirmed.",
           "- **B. Answer what matters to you.** Change or confirm any rows, any questions; the rest stays as proposed.",
           "- **C. Go through all of it.**", "",
           "Every proposal says who made it: the scripts (a rule, applied blindly), the AI (it looked at the music; its reason is given), "
           "or you. The answers are recorded in `piece.json`.", ""]
    if facts.get("measure_numbers"):
        out += [facts["measure_numbers"], ""]
    only = piece.get("only") or []
    if only:
        out += ["**Only these parts are asked for** (`only` in the piece file): %s. The questions about cues, shared staves and notes played "
                "together are about them; the table of the parts names every staff, because any of them can be cued." % ", ".join(only), ""]

    if facts.get("odd_alters"):
        out += ["**Before anything else:** %d notes have an alteration that is no step of a quarter tone (%s). That is a playback tuning "
                "written into the pitch (MuseScore 4.7 exports a note's tuning so): the parts would print these notes with the wrong "
                "accidentals. Take the tuning off in the notation program and export again, or use an export that writes the notes as printed."
                % (facts["odd_alters"]["count"], ", ".join("%g" % x for x in facts["odd_alters"]["examples"])), ""]
    if facts.get("odd_clefs"):
        name = {"G": "treble", "C": "alto or tenor", "F": "bass"}
        out += ["**Before anything else:** %s. A finished score is not written so: the file looks as if it was made from a MIDI file or by "
                "another program, not exported from the score. Compare its first page with the score PDF (key signature, clefs, note values, "
                "grace notes, tuplets). Where they are not the same, the parts cannot be used: export the MusicXML again from the notation "
                "program the score was written in."
                % "; ".join("%s stands in %s clef from beginning to end" % (x["part"], " and ".join(name.get(c, c) for c in x["clefs"])) for x in facts["odd_clefs"]), ""]
    if facts.get("playback_notes"):
        ms = sorted({m for v in facts["playback_notes"].values() for m in v})
        out += ["**About the file:** in %d staves it holds notes without heads that sound beside the real notes (measures %s). They are taken as "
                "notes for playback only, whose stems the score hides (the file cannot say that a stem is hidden), and are left out of the "
                "parts. If the score prints any of them (stems without heads, as a rhythm), say so."
                % (len(facts["playback_notes"]), ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in ranges(ms))), ""]
    if facts.get("graces_after"):
        where = "; ".join("%s m. %s" % (by_id[pid]["name"], ", ".join(map(str, ms))) for pid, ms in facts["graces_after"].items())
        left = {n: ms for n, ms in (piece.get("grace_after_remove") or {}).items() if ms}
        out += ["**About the file:** it has grace notes written after the last note of their measure, as the end of a trill is written (%s). "
                "A notation program can hold such a note for playback and hide it on the page, and the file does not say that it is hidden. "
                "The parts print them, after their note and without a slash. If the score does not show one of them, say so "
                "(`grace_after_remove` in the piece file: `{\"part name\": [measure]}`).%s"
                % (where, (" Left out now: %s." % "; ".join("%s m. %s" % (n, ", ".join(map(str, ms))) for n, ms in left.items())) if left else ""), ""]
    for t in facts.get("taken_apart") or []:
        out += ["**About the file:** it writes the %d staves named \"%s\" as one instrument on %d staves, as a piano is written. They are read as staves of "
                "their own, with these names: %s. The numbers are a guess from the words and the notes on them: compare them with the names on the first "
                "page of the score, and correct the names and the players of the parts where they differ."
                % (t["staves"], t["name"], t["staves"], ", ".join("\"%s\"" % x for x in t["parts"])), ""]
    bare = [(t["parts"][k], t["slurs"][0]) for t in facts.get("taken_apart") or [] for k in range(1, len(t["parts"])) if not t["slurs"][k] and t["slurs"][0] > 4]
    if bare:
        out += ["**Slurs lost:** the file has none on the staff of %s. Sibelius leaves out the slurs of every staff but the first when it writes "
                "several staves as one instrument. Look at the page: if the score has slurs there, these parts come without them, and no field of the piece "
                "file puts them in. Say so to the composer in the first message: he can make each of these staves an instrument of its own in the "
                "score and export again, or draw the slurs in the finished MuseScore files."
                % ", ".join("%s (the first staff has %d)" % x for x in bare), ""]
    for h in facts.get("hidden_staves") or []:
        out += ["**About the file:** the staff \"%s\"%s (%s, %d notes) is never printed in the score: the file marks it as hidden in every "
                "system. It is taken as a line kept for playback or for study, not as an instrument: no part is made of it and nothing is "
                "cued from it. If it is an instrument of the piece, show the staff in the notation program and export again."
                % (h["name"], " (%s)" % h["abbreviation"] if h.get("abbreviation") else "", h["id"], h["notes"]), ""]
    if facts.get("score_doubts"):
        out += ["**Worth a look in the score** (found by rule, nothing is changed): %s. Look at each place on the page. Where the page has what the "
                "file lacks, add it (`dynamics_add`); where the page lacks it too, it is the composer's to decide: a line in `seen`, or one question "
                "for all such places if players cannot begin without it."
                % "; ".join("%s, m. %d: %s" % (name, m, words) for _, name, m, words in facts["score_doubts"]), ""]
    out += ["## 1. The parts and their names", "",
            "| Staff in the score | Part | Printed name | Label when cued | Note |", "|---|---|---|---|---|"]
    said_why = {x["part_id"]: x["why"] for sec in facts.get("sections") or [] for x in sec["staves"]}
    for p in piece["parts"]:
        info = by_id[p["part_id"]]
        note = []
        if p.get("in"):
            note.append("no part of its own: a staff of the part %s%s" % (p["in"], " (%s)" % said_why[p["part_id"]] if said_why.get(p["part_id"]) else ""))
        if p.get("section") is not None:
            others = [x["name"] for x in piece["parts"] if x.get("in") == p["name"]]
            note.append("one part for the section, with the staves the score gives it: %s" % (
                ", ".join(others) if others else "the score writes it on %d staves" % info["staves"]))
        if "player" in p:
            note.append("shares the staff, player %d%s" % (p["player"], " (named in the singular; the score says \"a 2\" or \"2.\" there)" if info.get("plural") == info["name"].split()[0] else ""))
        if p.get("soloist") or (info.get("soloist") and "soloist" not in p):
            note.append("soloist" + (" (%s)" % info["soloist"] if info.get("soloist") and not info["soloist"].startswith("the piece") else ""))
        if info["transposition"] != [0, 0]:
            note.append("transposing: written as in the score")
        if info.get("name_lines"):
            note.append("the score sets this name on %d lines (%s): it may be one label for two staves, check the name" % (len(info["name_lines"]), " / ".join(info["name_lines"])))
        if re.fullmatch(r"\w\.?", p["label"] or ""):
            note.append("a label of one letter can be taken for another instrument: the name may be clearer")
        if "skip" in p:
            note.append("NOT MADE: " + p["skip"])
        if only and not p.get("in") and p["name"] not in only:
            note.append("not asked for")
        out.append("| %s | %s | %s | %s | %s |" % (info["name"], p["part_id"], "" if p.get("in") else p["name"], p["label"], "; ".join(note)))
    block = piece.get("title_block") or facts.get("title_block") or {}
    if facts.get("percussion_staves"):
        apart = ["%s and %s" % (x["a"], x["b"]) for x in facts["percussion_staves"] if not x["together"]]
        both = ["%s and %s (%s)" % (x["a"], x["b"], ", ".join(span(r) for r in ranges(x["together"]))) for x in facts["percussion_staves"] if x["together"]]
        out += ["", "**Percussion: how many players?** The score gives unpitched percussion several staves, one for each instrument. A part is "
                "made for each player, not for each staff: what one player plays is one part, and each instrument is named where the player "
                "goes over to it (`scripts/change_parts.py --join` writes that into the piece file). The file does not "
                "say how many players there are: that is a question for the composer, unless the list of instruments of a printed edition says it. "
                "It waits for the one message of step 3. For the draft take the fewest players: %s. (Keep a copy of the piece file "
                "from before the joining: if he divides them otherwise, begin again from it.) What the staves show: %s%s" % (
                                "; ".join("one has %s" % " and ".join(p) for p in fewest_players(facts["percussion_staves"])),
                                "never in the same measure: %s. " % "; ".join(apart) if apart else "",
                                "In the same measure, so not one player: %s." % "; ".join(both) if both else ""),
                "", "**What is each percussionist's part called?** Ask that in the same message: it depends on the habits of whoever makes "
                "the score. \"Percussion 1\", \"Percussionist 1\", or the names of the instruments themselves are all in use; the draft takes the first. The name goes into "
                "`\"name\"` of the part (and `\"in\"` of the staves that belong to it), the list of instruments under it into `\"header\"` of "
                "`percussion`. As it stands: %s." % (", ".join("\"%s\"" % p["name"] for p in piece["parts"] if not p.get("in") and p["name"] in {
                    q.get("in") or q["name"] for q in piece["parts"] if any(q["name"] in (x["a"], x["b"]) for x in facts["percussion_staves"])}) or "each staff a part of its own")]
        if facts.get("percussion_words_over_rests"):
            out += ["", "Words on these staves over measures without notes: %s. They may name an instrument to have ready, which belongs into that "
                    "list; where one player has several staves, only those on the first staff of the joined part are printed." % "; ".join(
                        "\"%s\" (%s, m. %d)" % (x["text"], x["name"], x["measure"]) for x in facts["percussion_words_over_rests"])]
    lines = ["%s \"%s\"" % (what, block[key]) for what, key in (("title", "title"), ("under it", "subtitle"), ("then the movement", "movement"), ("composer", "composer")) if block.get(key)]
    out += ["", "On the first page every part prints: %s. (`title_block` in the piece file.)" % "; ".join(lines) if lines else
            "**The score file names neither a title nor a composer:** as it stands the parts print only the instrument. Look at the first page of the score's PDF, or ask (`title_block` in the piece file)."]
    if facts.get("title_words"):
        out += ["", "Set as staff text, but beside the title of the page or a repetition of it: %s. Taken for lines of the title and left out of the part (`text_remove`); "
                "what of it the parts should say belongs into `title_block`." % "; ".join("\"%s\" (%s, m. %d)" % (x["text"], x["name"], x["measure"]) for x in facts["title_words"])]
    mute = [p["name"] for p in piece["parts"] if "skip" not in p and not p.get("in") and not by_id[p["part_id"]]["measures_with_notes"]]
    if mute:
        out += ["", "**No note in the whole score:** %s. As it stands each is made and is a page of rests. Ask whether to leave %s out (\"skip\" with the reason, in `parts`)." % (
                    ", ".join(mute), "them" if len(mute) > 1 else "it")]
    if facts.get("sections"):
        out += ["", "**A string section on several staves.** The score gives %s more than one staff: a staff for a solo player while the "
                "others go on, staves for a passage divided in two or three. Each such section is one part, as its players read it: the "
                "part shows every staff the score gives the section, in the systems where that staff has notes, and one staff everywhere "
                "else. Which staff belongs to which section is read from the names and from how little a staff plays (the table says why): "
                "check it. A staff that is a soloist of its own (a part of its own) loses its \"in\" in the piece file, and its section "
                "loses it from \"section\". A system that shows more than one staff names its staves at its start, each by its cue label "
                "of the table: ask whether those are the names the players should read (\"staff_labels\" of the part names them "
                "otherwise, from the top staff down, e.g. [\"Solo\", \"Vln. I\"])." % ", ".join(sec["part"] for sec in facts["sections"])]
    out += ["", "**Q1.** Are these the parts to make, and are the printed names and cue labels right? Is the soloist named rightly, and is the title block right? "
            "(The labels come from the abbreviations in the score; a house style may spell them differently, e.g. \"Pno.\" for \"Solo Pno.\".) "
            "A page holds 7 systems, 5 on two staves, or fewer where that gives a better page turn: should any part have every page full "
            "(`full_pages`)?", "",
            "**Page turns.** " + ("Every part turns after pages 1, 3, 5 (`page_turns`)." if piece.get("page_turns") in ("odd-pages", "both-sides") else
            "Each part turns after its odd pages or after its even ones, whichever gives the player more time. A part of three pages or more that turns after "
            "the even ones gets a cover page in front%s, so every part can be printed on both sides of the paper, on one side, or bound. Nothing to ask: say it "
            "in one sentence of the message; where each part turns, and how long the rest is, stands on the first page of the draft."
            % (" (left out here: `cover_page`)" if piece.get("cover_page") is False else "")), "",
            "**Paper.** The parts are laid out for %s. The house style is made for 10 x 13 inches (`\"10x13\"`). For whoever prints on Letter "
            "(8.5 x 11) there are two ways: a layout of its own, with staves of the same height and now and then a page more (`\"letter\"`, the one to "
            "propose), or the 10 x 13 page printed smaller, which saves paper and has a small staff of 6.1 mm (`\"letter-small\"`). "
            "Ask which paper the parts are printed on (`paper` in the piece file)."
            % {"letter": "Letter, a layout of its own", "letter-small": "Letter, the 10 x 13 page printed smaller"}.get(piece.get("paper"), "10 x 13 inches"), ""]

    js = facts.get("jazz_signs") or {}
    if js.get("chord_symbols") or js.get("slash_measures"):
        out += ["**Q1b.** The score has %s, as a jazz chart has. Its parts can follow this house style, or the conventions of jazz parts "
                "(a measure number on every measure, few cues). Which one? (`conventions` in the piece file: `\"house\"` or `\"jazz\"`. "
                "Ask: the composer chooses this piece by piece.)" % " and ".join(x for x in (
                    "%d chord symbols" % js["chord_symbols"] if js.get("chord_symbols") else "",
                    "slash notation" if js.get("slash_measures") else "") if x), ""]

    out += ["## 2. Staves shared by two players", ""]
    if not facts["shared_staves"]:
        out += ["None: nothing to ask here, leave it out of the message.", ""]
    if facts["notes_at_once"]:
        say = lambda t: "%s %s (%s%s)" % (t["staff"], ", ".join(map(span, ranges(t["measures"]))), "; ".join(", ".join(x) for x in t["pitches"][:3]),
                                              " and others" if len(t["pitches"]) > 3 else "")
        winds = [t for t in facts["notes_at_once"] if not t["strings"]]
        strings = [t for t in facts["notes_at_once"] if t["strings"]]
        if winds:
            out += ["**Two notes at once for one player** of an instrument that plays one note at a time: %s." % "; ".join(map(say, winds)), ""]
        if strings:
            out += ["**Two notes on one string**: a string player cannot stop these together (no neighbouring strings hold them): %s. "
                    "Divisi, though the score does not say so?" % "; ".join(map(say, strings)), ""]
        out += ["The parts print what the score has; a mistake is corrected in the score.", ""]
    done = set()
    for name, rep in facts["shared_staves"].items():
        p = next(x for x in piece["parts"] if x["name"] == name)
        if p["part_id"] in done:
            continue
        done.add(p["part_id"])
        both = [x for x in piece["parts"] if x["part_id"] == p["part_id"]]
        reps = [facts["shared_staves"][x["name"]] for x in both]
        out.append("**%s** becomes %s." % (name_of(p["part_id"]), " and ".join(x["name"] for x in both)))
        for what, key in (("Marks (\"a2\", \"1.\" and the like)", "marks_removed"), ("Chords divided between the two players", "chords_reduced"),
                          ("Two voices", "voices_split")):
            out.append("- %s: %s." % (what, "mm. " + ", ".join(map(str, rep[key])) if rep[key] else "none"))
        for x, r in zip(both, reps):
            if r["silent_for_other_player"] or r["partly_silent"]:
                out.append("- %s rests while the other plays alone in mm. %s." % (x["name"], ", ".join(map(str, sorted(r["silent_for_other_player"] + r["partly_silent"])))))
        joined = sorted({m for r in reps for m in r.get("voices_joined", [])})
        if joined:
            out.append("- Two voices that come together on one stem (a chord in one voice while the other shows nothing): each player has his note "
                       "of the chord. mm. %s." % ", ".join(map(str, joined)))
        for x, r in zip(both, reps):
            if r.get("marks_of_other_player"):
                out.append("- %s does not get the dynamics or hairpins of mm. %s: they stand above the staff, or where this player rests, "
                           "and are taken to be the other player's." % (x["name"], ", ".join(map(str, r["marks_of_other_player"]))))
            if r.get("slurs_left_out"):
                out.append("- %s: a slur that ends in the other player's line is left out in mm. %s."
                           % (x["name"], ", ".join(map(str, r["slurs_left_out"]))))
        unclear = sorted(set(reps[0]["unclear"]) | set(reps[-1]["unclear"]))
        if unclear:
            out.append("- **Unclear:** in mm. %s a single line follows a divided passage with no new mark. Default: the last mark still holds." % ", ".join(map(str, unclear)))
        out.append("")
    if facts["shared_staves"]:
        out += ["**Q2.** Read this way: \"a2\" both, \"1.\" that player alone, upper note of a chord to the first player, first voice to the first player "
                "(and where the two voices come together in a chord, each player his note of it), "
                "and notes before any mark are played by both. Is that how the score means it, and what about the unclear measures?"
                + (" And the notes one player cannot play together: a mistake in the score, or meant for two players (divisi)?" if facts["notes_at_once"] and not piece.get("played_together") else ""), ""]
    if facts["notes_at_once"] and piece.get("played_together"):
        said = piece["played_together"]
        out += ["The notes one player cannot play together, settled by the composer: %s." % (said if isinstance(said, str) else "; ".join("%s: %s" % x for x in said.items())), ""]
    elif facts["notes_at_once"] and not facts["shared_staves"]:
        out += ["**Q2.** The notes one player cannot play together: a mistake in the score, or meant for two players (divisi)?", ""]

    out += ["## 3. One instrument alone", ""]
    if not facts["alone"]:
        out += ["No stretch of %d measures or more with a single instrument: nothing to ask here, leave it out of the message." % SOLO_STRETCH, ""]
    for a in facts["alone"]:
        near = [t for t in facts["text_on_one_staff"] if t["part_id"] == a["part_id"] and a["measures"][0] - 2 <= t["measure"] <= a["measures"][1]]
        out.append("- %s: only %s plays (%d measures).%s" % (span(a["measures"]).capitalize(), name_of(a["part_id"]), a["measures"][1] - a["measures"][0] + 1,
                   "".join(" Its staff says \"%s\" at m. %d." % (t["text"], t["measure"]) for t in near)))
    if facts["alone"]:
        out += ["", "**Q3.** What should the other parts print there? Default: the text of the score as it stands. "
                "(The composer's own parts say who is playing: \"Cadenza (Solo Pno.), l'istesso tempo\". That goes into `text_replace`, "
                "with the part of the instrument that plays alone under `except`: its own part keeps the score's words.)", ""]
    if facts["nobody_plays"]:
        marked = [g["measures"] if isinstance(g, dict) else g for g in piece.get("general_pauses") or []]
        out += ["Nobody plays in %s.%s" % (", ".join(span(r) for r in facts["nobody_plays"]),
                                           " Every part prints \"G.P.\" over %s, a rest of its own (house style 6; `general_pauses` in the piece file)."
                                           % ", ".join(span(r) for r in marked) if marked else ""), ""]

    out += ["## 4. Text in the score", "",
            "Rehearsal marks: %s." % (", ".join("%s (m. %d)" % (v, int(k)) for k, v in sorted(facts["structure"]["rehearsal"].items(), key=lambda kv: int(kv[0])))
                                      or "none. The parts will have a measure number at every system and nothing else to rehearse by: ask whether letters should be added, and where (`rehearsal_marks` in the piece file)")
            + (" These are the piece file's letters (`rehearsal_marks`), not the score's." if piece.get("rehearsal_marks") else ""),
            "", "Tempo marks:", ""]
    tidy = lambda t: re.sub(r"\s+\)", ")", re.sub(r"\(\s*\)", "", t)).strip()
    out += ["- m. %d: %s" % (int(k), tidy(v) or "(a metronome mark alone)") for k, v in sorted(facts["structure"]["tempo"].items(), key=lambda kv: int(kv[0]))]
    out += ["", "Every part gets these, on whichever staff the score has them."]
    boxed = facts.get("metronome_in_brackets") or []
    if boxed:
        out += ["", "**Metronome marks in square brackets:** %d of them (%s). Brackets mark what an editor added; in a transcription they are "
                "often the tempo of the playback, set measure by measure through a ritardando, and no mark of the printed score. Look at the "
                "score PDF. As it stands the parts %s (`metronome_in_brackets` in the piece file: `\"keep\"` or `\"leave out\"`; "
                "left out, a multi-measure rest no longer ends at them)."
                % (len(boxed), ", ".join("m. %d: %s" % (m, v) for m, v in boxed[:8]) + (", ..." if len(boxed) > 8 else ""),
                   "leave them out" if piece.get("metronome_in_brackets") == "leave out" else "print them, as the score does")]
    split = facts.get("players_marks") or []
    if split:
        kept = [x for x in split if x["what"] != "left out"]
        out += ["", "**Marks that name players, on a staff for one player:** the file gives every player a staff and kept the marks of a staff "
                "shared by two (\"à 2\", \"1.\"). A part does not print them: %d left out (%s). %sThey can also tell of a mistake in the score: "
                "a mark that names one player on the staff of the other, over notes that only one of the two staves has, is worth a look in the "
                "printed score." % (len(split) - len(kept), ", ".join(sorted({"\"%s\"" % x["text"] for x in split if x["what"] == "left out"})),
                                    "With an instruction: %s. " % "; ".join('%s m. %d "%s" %s' % (x["name"], x["measure"], x["text"], x["what"]) for x in kept) if kept else "")]
    instead = facts.get("dynamics_in_brackets") or []
    if instead:
        out += ["", "**Two dynamics at one moment, one of them in square brackets:** %s. The one in brackets is what the score's editor would play "
                "instead. The parts print the other one; ask which it should be (`text_remove` with the name of a dynamic takes one out)."
                % "; ".join("%s m. %d: \"%s\" and \"[%s]\"" % (x["name"], x["measure"], x["beside"], x["text"]) for x in instead)]
    nav = facts["structure"].get("navigation") or []
    if nav:
        out += ["", "Where the music goes next (every part prints these, as it prints the tempo marks): %s."
                % ", ".join("%s (m. %d)" % (w, m) for m, w in nav)]
    if facts["structure"].get("time_changes"):
        tc = facts["structure"]["time_changes"]
        out += ["", "The time signature changes %d times (%s). A multi-measure rest ends at every change, so a part that rests "
                "through them prints a bar rest for each measure of a new meter (house style 6, a default)."
                % (len(tc), ", ".join("m. %d" % x for x in tc[:12]) + (", ..." if len(tc) > 12 else ""))]
    if facts["structure"].get("irregular"):
        out += ["", "Measures longer or shorter than their time signature: %s. A multi-measure rest ends before and after each."
                % ", ".join("m. %d" % x for x in facts["structure"]["irregular"])]
    secs, unit = facts["structure"].get("measure_seconds"), int(piece.get("measures_counted_as_one", 1))
    if secs:
        out += ["", "A measure lasts about %s seconds (most measures; from the metronome marks).%s" % (
            ("%.1f" % secs).rstrip("0").rstrip("."),
            " The cue rules count %d written measures as one (`measures_counted_as_one`)." % unit if unit > 1 else
            " The cue rules count measures of about two seconds: with measures this short, ask whether two or more should be counted as one "
            "(`measures_counted_as_one` in the start file), or the parts get a cue every few seconds." if secs < 1.0 else "")]
    if facts["structure"].get("fermatas"):
        out += ["", "Fermatas: %s. A part that rests under a fermata of its own staff prints that measure as a bar rest under the fermata, "
                    "and counts the rests before and after it separately (house style 6, a default)." % ", ".join("m. %d" % m for m in facts["structure"]["fermatas"])]
    if facts["structure"].get("repeats"):
        out += ["", "Repeat barlines or endings: before %s. No multi-measure rest runs across one (house style 6, a default)."
                    % ", ".join("m. %d" % m for m in facts["structure"]["repeats"])]
    if facts.get("barlines_inside", {}).get("measures"):
        b = facts["barlines_inside"]
        out += ["", "A barline inside a measure (a repeat sign before an upbeat): %s. The parts draw it where the score has it, and the measure keeps its one number.%s"
                    % (", ".join("m. %d" % m for m in b["measures"]),
                       " The file writes %s as two measures, the second one without a number; they are read as one, so the measure numbers of the parts are those of the score."
                       % ("this measure" if len(b["joined"]) == 1 else "%d of these" % len(b["joined"]) if b["joined"] != b["measures"] else "these measures")
                       if b["joined"] else "")]
    lonely = [t for t in facts["text_on_one_staff"]]
    if lonely:
        out += ["", "On one staff only (taken as meant for everyone):", ""]
        out += ["- m. %d \"%s\" (%s)" % (t["measure"], t["text"], name_of(t["part_id"])) for t in lonely]
    if facts["spellings"]:
        out += ["", "Spelled differently on different staves:", ""]
        out += ["- m. %d: %s" % (s["measure"], " / ".join("\"%s\"" % t for t in s["texts"])) for s in facts["spellings"]]
    if facts.get("doubled_slurs"):
        per = {}
        for p_, m in facts["doubled_slurs"]:
            per.setdefault(p_, []).append(m)
        out += ["", "The same slur twice over the same notes (one is kept): " + "; ".join("%s %s %s" % (name_of(p_), "m." if len(ms) == 1 else "mm.", ", ".join(map(str, ms))) for p_, ms in per.items()) + "."]
    if facts["doubled_dynamics"]:
        out += ["", "The same dynamic twice on one note (one is kept): " + ", ".join("%s m. %d" % (name_of(p), m) for p, m, _ in facts["doubled_dynamics"]) + "."]
    if facts["other_text"]:
        out += ["", "Playing instructions and other words on the staves (each part keeps its own, as written):", ""]
        out += ["- \"%s\", %d time%s: %s" % (t["text"], t["count"], "" if t["count"] == 1 else "s", ", ".join(t["staves"])) for t in facts["other_text"]]
    if facts["stray_text"]:
        out += ["", "Probably hung on the wrong staff in the score file:", ""]
        out += ["- m. %d \"%s\" on %s; the other %d are all on %s. Proposed: the %s part leaves it out (`text_remove` in `piece.draft.json`; delete the entry to keep the text)."
                % (t["measure"], t["text"], name_of(t["part_id"]), t["home_count"], name_of(t["home"]), name_of(t["part_id"])) for t in facts["stray_text"]]
    if facts.get("character_words"):
        chosen = {(t["measure"], t["text"]): t for t in piece.get("text_for_all", [])}
        why = {(j["measures"][0], j.get("text")): j["reason"] for j in piece.get("judged", []) if j.get("part") == "text"}
        out += ["", "Words about the character of the music (italic, above the staff), each on one staff. A notation program can attach such a word to one staff only, "
                "so the staff does not say whom it is for. A style indication is for everyone: every part prints it, where it plays, or at its next entrance when it rests there. "
                "A word about how one line is played stays with its staff (`text_for_all` in the piece file):", "",
                "| Measure | Word | On the staff of | That staff | Proposed | Decided by |", "|---|---|---|---|---|---|"]
        for t in facts["character_words"]:
            key = (t["measure"], t["text"])
            c = chosen.get(key)
            who = "" if c is None and key not in why else ("you" if c is not None and not c.get("proposed") else
                                                           "AI: " + why[key] if key in why else "scripts: the staff rests there")
            out.append("| %d | \"%s\" | %s | %s | %s | %s |" % (t["measure"], t["text"], name_of(t["part_id"]), "rests" if t["staff_rests"] else "plays",
                                                             "for everyone" if c is not None else "stays with its staff", who))
    added = []
    for t in piece.get("tacet", []):
        added.append("- %s plays its last note in m. %d of %d: \"Tacet al fine\" over the rest that begins in m. %d (`tacet`). %s"
                     % (t["part"], t["measure"] - 1, facts["measures"], t["measure"], "Proposed by the scripts." if t.get("proposed") else "Decided by you."))
    for name, p in piece.get("harp_pedals", {}).items():
        setting = p["pedals"] if isinstance(p, dict) else p
        words = ["%s%s" % (step, {-1: " flat", 0: "", 1: " sharp"}[a]) for step, a in zip(make_part.PEDALS, setting)]
        added.append("- %s begins with its pedal diagram: %s | %s (`harp_pedals`). %s" % (
            name, ", ".join(words[:3]), ", ".join(words[3:]),
            "Proposed by the scripts: every pedal where its string is first played." if isinstance(p, dict) and p.get("proposed") else "Decided by you."))
    for name, p in piece.get("percussion", {}).items():
        off = {k: v for k, v in p.get("positions", {}).items() if v}
        added.append("- %s: the instrument is named over each entrance: %s; \"to ...\" at the first measure of rest before a change of instrument; "
                     "under the part name: %s; %s%s (`percussion`). %s" % (
                         name, ", ".join("m. %d %s" % (m, t) for m, t in p.get("instruments", [])) or "none found", p.get("header") or "nothing",
                         "a staff of five lines: its notes stand where the score puts them" if p.get("lines") == 5 else "its notes stand on the line of the staff",
                         (", except " + ", ".join("%s (%+d steps, %g staff spaces)" % (k, v, v / 2) for k, v in off.items())) if off and p.get("lines") != 5 else "",
                         "Proposed by the scripts." if p.get("proposed") else "Decided by you."))
    for r in facts.get("percussion", {}).get("remarks", []):
        added.append("- percussion names: %s" % r)
    paired = {f["text"]: f for f in piece.get("footnotes", [])}
    for f in facts.get("percussion", {}).get("footnotes", []):
        to = paired.get(f["text"])
        added.append("- the score prints a note on its page %d that belongs to no measure: \"%s\". %s" % (f["page"], f["text"][:90],
                     "It goes to the foot of the page of %s that holds m. %d (`footnotes`). %s" % (to["part"], to["measure"], "Proposed by the scripts: the notes in order, to the names that begin with an asterisk." if to.get("proposed") else "Decided by you.")
                     if to else "No part prints its mark; it is left out."))
    if added:
        out += ["", "What the parts get that the score does not have:", ""] + added
    out += ["", "**Q4.** Is any of the one-staff text meant for that instrument only? Which of the words about character are style indications for everyone? "
            "Which spelling should the parts use? Is any word on the wrong staff, or missing from one? "
            "Anything else the parts should say that the score does not?", ""]

    out += ["## 5. Which instrument is cued where", "",
            "A cue shows the most prominent line of the whole orchestra at that moment, the one a resting player cannot miss, and it stays with one "
            "instrument. The scripts guess at prominence: a line stands out by many different note lengths and pitches, by filling its measure, by being high, louder than the "
            "rest or marked (solo, dolce), and it stands back where it repeats itself or moves with the accompaniment; the soloist comes after the orchestra. The same line is "
            "kept over neighbouring measures. Then each cue keeps one line throughout: the line that carries the most of it. "
            "Where that line does not play at one end of a cue, the cue is shorter there (a two-measure cue only where one instrument has both measures). "
            "Parts that need a cue in the same measures take it from the same line; where their cues overlap without being the same and have different "
            "lines, a row names the parts it is for. In 18 movements the scripts' line was one that listeners had marked as the main line, or played the same, in 76 of 100 "
            "cue measures; against a composer's own choices in one piece it was his in 69 of 93. **Begin with the rows marked \"unsure\"**: two lines stand out about equally "
            "there. A row marked \"clear\" has one line far before the others and needs only a look.", "",
            "| Measures | Proposed line | Also playing | Needed by | Decided by |", "|---|---|---|---|---|"]
    judged = piece.get("judged", [])
    own = [l for l in piece["cue_lines"] if "parts" in l]
    for line in piece["cue_lines"]:
        a, b = line["measures"]
        if not any(m in wanted for m in range(a, b + 1)):
            continue                            # no part needs a cue there any more
        others, users = [], []
        for m in range(a, b + 1):
            for pid, staff in [tuple(c) for c in facts["cue_candidates"].get(str(m), [])[:4]]:
                if name_of(pid) not in others and pid != line["source"]:
                    others.append(name_of(pid))
            elsewhere = {p for l in own if l["measures"][0] <= m <= l["measures"][1] for p in l["parts"]}
            users += [u for u in wanted.get(m, []) if u not in users and (u in line["parts"] if "parts" in line else u not in elsewhere)]
        if not users:
            continue                            # every part that needs a cue here has a line of its own
        why = check_piece.reasons_for_line(piece, a, b, line["source"], line.get("staff"), line.get("parts"), line_label(line, piece["parts"], facts["staves"]))
        who = ("scripts (no line in the piece file yet)" if line.get("missing") else "you" if not line.get("proposed") else
               "AI: " + "; ".join(j["reason"] for j in why) if why else "scripts" + how_sure(facts, line))
        out.append("| %s | %s | %s | %s | %s |" % (("%d" % a) if a == b else "%d-%d" % (a, b), line_label(line, piece["parts"], facts["staves"]),
                                                  ", ".join(n for n in others[:3]) or "nobody else",
                                                  ", ".join(users) if len(users) <= 4 else "%d parts" % len(users), who))
    if facts["no_line_to_cue"]:
        out += ["", "No pitched line to cue in mm. %s." % ", ".join(map(str, facts["no_line_to_cue"]))]
    out += ["", "**Q5.** For each passage: is this the line a resting player would recognize? Name another instrument where it is not "
            "(and say \"left hand\" for a keyboard cue from the lower staff).", ""]

    out += ["## 6. Where each part gets its cues", "",
            "In a long rest a part gets landmark cues. The passages where a landmark can stand are the same for all parts; "
            "a part takes one only where it would otherwise rest for ten measures or more without a cue. A part that begins "
            "the piece with a rest long enough to have such a landmark has a cue on the first two measures of the piece as well. The list:", "",
            "| Measures | Where | Taken by | Decided by |", "|---|---|---|---|"]
    lm_why = lambda a, b: [j for j in piece.get("judged", []) if j.get("part") == "landmarks" and j["measures"][0] <= b and a <= j["measures"][-1]]
    marked = {tuple(l["measures"]): l for l in piece.get("landmarks", [])}
    for l in facts["landmarks"]:
        a, b = l["measures"]
        why = lm_why(a, b)
        who = ("you" if not marked.get((a, b), {}).get("proposed") else "AI: " + "; ".join(j["reason"] for j in why) if why else "scripts")
        if (a, b) not in marked:                # the beginning of the piece, or a rehearsal letter: not from the list
            who = "rule (the list has nothing near: see below)" if l.get("rule") == "letter" else "rule"
        out.append("| %s | %s | %s | %s |" % ("%d" % a if a == b else "%d-%d" % (a, b), l["at"] or "", (", ".join(l["taken_by"]) if len(l["taken_by"]) <= 4 else "%d parts" % len(l["taken_by"])) or "no part", who))
    out += ["", "And part by part:", "",
            "| Part | Cues before entrances | Landmark cues | Longest rests left without a cue |", "|---|---|---|---|"]
    for p in piece["parts"]:
        if p.get("in") or p["name"] not in facts["cue_needs"]:      # a staff of a section: its cues are those of its part
            continue
        cues = facts["cue_needs"][p["name"]]
        short = lambda c: "%d" % c[0] if c[0] == c[1] else "%d-%d" % (c[0], c[1])
        entry = [short(c) for c in cues if c[2] == "entry"]
        anchor = [short(c) + ("*" if c[2] == "anchor by count" else "+" if c[2] == "anchor at a letter" else " (the beginning)" if c[2] == "opening" else "")
                  for c in sorted(cues) if c[2] != "entry"]
        longs = ["%d-%d" % (r[0], r[1]) for r in facts["long_rests_without_cue"][p["name"]]]
        out.append("| %s | %s | %s | %s |" % (p["name"], ", ".join(entry) or "none", ", ".join(anchor) or "none", ", ".join(longs) or "none"))
    star = any(c[2] == "anchor by count" for cues in facts["cue_needs"].values() for c in cues)
    if star:
        out += ["", "A landmark cue marked * stands where the count ran out, with no rehearsal letter or tempo mark near. Its place is a count, "
                "not a choice: it belongs on the nearest thing a player would recognize."]
    if any(c[2] == "anchor at a letter" for cues in facts["cue_needs"].values() for c in cues):
        out += ["", "A landmark cue marked + stands on the first two measures of a rehearsal letter, because the list above has no passage "
                "within twelve measures there and the part would rest too long without one. The letter is a place the player sees in his "
                "part; whether something he would recognize by ear begins there, or a few measures on, has not been looked at: add that "
                "passage to the list, or leave the cue at the letter."]
    if facts.get("cues_from_two_instruments"):
        out += ["", "Cues that would take their notes from two instruments, because the lines above differ from one measure of the cue "
                "to the next. Two instruments in one cue are mostly not needed: each of these is judged before the parts are made "
                "(one instrument that carries the whole cue, a line of its own for the part, or a cue of one measure; two only where "
                "the instruments answer each other).", ""]
        out += ["- %s, mm. %d-%d: %s" % (n_, a, b, ", ".join(labels)) for n_, a, b, labels in facts["cues_from_two_instruments"]]
    if facts.get("cues_of_held_notes"):
        out += ["", "Cues that only hold a note, one new note in a measure or none. A player cannot count by them: look for a line with a rhythm "
                "in the same measures, an accompaniment that moves in even notes if there is no other.", ""]
        out += ["- %s, m%s: %s" % (n_, "m. %d-%d" % (a, b) if a != b else ". %d" % a, label) for n_, a, b, label in facts["cues_of_held_notes"]]
    if facts.get("rests_too_long"):
        out += ["", "Long rests without a cue, because the next passage of the list stands further on. The composer has called 15 "
                "and 16 measures too many. Is there something in these measures that a player would recognize? Add it to the list of landmarks "
                "(or to `cues` of the part); where there is nothing, a record in `judged` for the part (`\"about\": \"cues\"`) says so.", ""]
        out += ["- %s, mm. %d-%d: %d measures" % (n_, a, b, b - a + 1) for n_, a, b in facts["rests_too_long"]]
    mine = [j for j in judged if j.get("part")]
    if mine:
        out += ["", "Changed by the AI:", ""]
        out += ["- %s, mm. %s: %s. Reason: %s%s" % (j["part"], "-".join(map(str, sorted(set(j["measures"])))), j["decision"].rstrip(". "), j["reason"],
                                                    " (confirmed by the composer, %s)" % j["confirmed"] if j.get("confirmed") else "") for j in mine]
    if facts.get("file_cues"):
        kept = piece.get("source_cues", "keep") == "keep"
        out += ["", "**Q6b.** The file holds cues of its own for its parts: %d passages of cue notes that the score does not show (a notation "
                "program keeps the cues of its parts so). They are an editor's decisions on where a part is cued and from whom. %s "
                "(`source_cues` in the piece file: `\"keep\"` or `\"rules\"`. Ask: the composer said to keep such cues, or to ask him.)"
                % (len(facts["file_cues"]),
                   "Proposed and in force: the parts keep them, drawn in the house style from the line each was taken from; a part whose staff has "
                   "such cues gets no others, and a part whose staff has none is cued by the rules. Or should the rules place every cue?" if kept else
                   "The piece file says the rules place every cue; these are left out."), "",
                "| Staff | Measures | Taken from |", "|---|---|---|"]
        for c in facts["file_cues"]:
            a, b = c["measures"]
            out.append("| %s | %s | %s |" % (c["staff"], "%d" % a if a == b else "%d-%d" % (a, b),
                                           ", then ".join("%s%s" % (lab, "" if (x, y) == (a, b) else " (m. %s)" % ("%d" % x if x == y else "%d-%d" % (x, y)))
                                                          for x, y, lab in c["lines"])))
        if any(lab == "?" for c in facts["file_cues"] for _, _, lab in c["lines"]):
            out += ["", "\"?\": no staff of the score has these notes; where the cue is kept, its line there is the scripts' proposal."]
    out += ["", "**Q6.** Two things. First the list of landmark passages: is each one on something a resting player would recognize, "
            "should one move by a few measures, go, or be added? (In `landmarks`; this settles the landmark cues of all parts at once.) "
            "Then, part by part: before an entrance after more than two measures of rest the cue is one measure (after 3 or 4 measures without anything) "
            "or two (after more); before the first entrance of the piece there is always one. Where should a cue be longer, shorter, moved, added or dropped? (Per part, in `cues`.)",
            "", "Q5 and Q6 can also be left to the AI: it then decides them by the rules of the house style, and `review.md` lists each of its "
            "decisions once, with the reason and the parts that have it, as decided in your name (`delegated`).", ""]
    return "\n".join(out)


def clef_missing(twice):
    """What questions.md says where the file changes to a clef that is in force already (page_clefs.said_twice)."""
    return ["**A clef change may be missing in the file:** %s, with no other clef between. Look at that staff on the page: where it goes back to "
            "another clef between these measures, write that into `clefs_add` (`{\"Viola\": [[25, 1, 0, \"C3\"]]}`: measure, staff, beat from 0, "
            "clef), and look at the other staves that change their clef too: a program that loses one loses more. (Some files only say a clef twice.)" % "; ".join(
                "%s changes to the %s in m. %d and to the same in m. %d" % (x["name"], page_clefs.words(x["clef"]), x["since"], x["measure"]) for x in twice), ""]


def score_pdf_section(res, found, props, piece, lost=(), twice=()):
    """questions.md: what the score PDF says against the file, and what the piece file does with it."""
    out = ["", "## The score PDF against the file", ""]
    if lost:
        out += ["**On the page, and nowhere in the file:** %s. Look at each on its page. A tempo mark, which every part needs, goes into `tempo_marks` "
                "(`[[1, 0, \"Allegro giusto (quarter. = 144)\"]]`; it takes the place of a metronome mark the file has there), a word or dynamic of one "
                "player into `words_add` or `dynamics_add`. Where a page of text tells the players what signs mean or how to play, ask the composer "
                "whether the parts should have it." % "; ".join("p. %d \"%s\"" % (w["page"], w["text"]) for w in lost), ""]
    if twice:
        out += clef_missing(twice)
    if "error" in res:
        return out + ["Not compared: %s." % res["error"], ""]
    out += [score_marks.report(res).split("\n")[0], "",
            "Where the page and the file differ, the parts follow the page (the composer's own score). The proposals, in the piece file:", ""]
    moves = piece.get("text_move", [])
    for mv in moves:
        out.append("- m. %d \"%s\": drawn with %s, attached to %s. The mark moves (`text_move`)." % (mv["measure"], mv["text"], ", ".join(mv["to"]), ", ".join(mv["from"])))
    for name, items in piece.get("text_shift", {}).items():
        for m, t, to_m, to_b in items:
            out.append("- %s m. %d \"%s\": drawn at m. %d beat %.4g. It goes there (`text_shift`)." % (name, m, t, to_m, to_b + 1))
    pdf_removed = {(n, m, t) for n, items in props["text_remove"].items() for m, t in items}
    for name, items in piece.get("text_remove", {}).items():
        for m, t in items:
            if (name, m, t) in pdf_removed:
                out.append("- %s m. %d \"%s\": in the file, not on the page. Left out (`text_remove`)." % (name, m, t))
    for f in found:
        if f["kind"] == "not_found":
            name = next((p["name"] for p in piece["parts"] if p.get("part_id") == f["part"] and "skip" not in p), f["part"])
            out.append("- %s m. %d \"%s\": in the file, not found on the page. It stays; look at the page." % (name, f["measure"], f["text"]))
    for name, items in piece.get("dynamics_add", {}).items():
        for m, b, t in items:
            out.append("- %s m. %d beat %.4g \"%s\": on the page, not in the file. Added (`dynamics_add`)." % (name, m, b + 1, t))
    ends = [f for f in found if f["kind"] == "end"]
    if ends:
        out.append("- Attached after the last note of a measure, for the measure after it (moved by `make_part.py`, nothing to decide): "
                   + ", ".join("m. %d \"%s\"" % (f["measure"], f["text"]) for f in ends) + ".")
    if len(out) == 5:
        out.append("- none: every mark stands where the file attaches it.")
    # hairpins: one line per kind, the measures of each part
    shifts = piece.get("hairpin_shift", {})
    groups = collections.OrderedDict((k, collections.OrderedDict()) for k in ("through", "short", "start"))
    lengths = res["xml"]["lengths"]
    for name, items in shifts.items():
        pid = next((p["part_id"] for p in piece["parts"] if p["name"] == name), None)
        for m, b, end, to_m, to_b in items:
            if end == "start":
                groups["start"].setdefault(name, []).append("m. %d from beat %.4g (not %g)" % (to_m, to_b + 1, b + 1))
            elif (to_m, to_b) > (m, b):
                groups["through"].setdefault(name, []).append("%d" % m)
            else:
                groups["short"].setdefault(name, []).append("m. %d to beat %.4g (not %s)" % (to_m, to_b + 1, "the barline" if b >= lengths.get((pid, str(m)), 99) - 1e-6 else "beat %.4g" % (b + 1)))
    hp = res.get("hairpins", [])
    out += ["", "Hairpins: %d in the file, %d found on the page. Where one is drawn over other notes than its beats cover, it goes as the page has it (`hairpin_shift`):" % (len(hp), sum(1 for h in hp if h["found"] == "on the page")), ""]
    said = {"through": "drawn on through the note its stop stands at, to the next beat or the barline",
            "short": "drawn ending before the last note its beats cover",
            "start": "drawn from another note than its start (most often right after the dynamic of the beat before)"}
    for k, parts in groups.items():
        if parts:
            out.append("- %s in the parts, %s: %s." % (sum(len(v) for v in parts.values()), said[k],
                                         "; ".join("%s %s" % (n, ", ".join(v)) if k != "through" else "%s m. %s" % (n, ", ".join(v)) for n, v in parts.items())))
    if not any(groups.values()):
        out.append("- none: every hairpin is drawn over the notes its beats cover.")
    for name, items in piece.get("arpeggio_through", {}).items():
        for m, b in items:
            out.append("- %s m. %d beat %.4g: one arpeggio through both staves on the page, which the file gives to one staff or as two. "
                       "The part has it so (`arpeggio_through`)." % (name, m, b + 1))
    for name, items in piece.get("clefs_add", {}).items():
        out.append("- %s: the file has lost %s of the page (%s). The part has %s as the page (`clefs_add`)." % (
            name, "a clef change" if len(items) == 1 else "%d clef changes" % len(items),
            ", ".join("m. %d%s %s%s" % (m, " beat %.4g" % (b + 1) if b else "", page_clefs.words(c), ", staff %d" % st if st > 1 else "") for m, st, b, c in items),
            "it" if len(items) == 1 else "them"))
    for name, items in piece.get("clef_time", {}).items():
        for m, st, b, to in items:
            out.append("- %s m. %d: the page changes the clef of the %s staff before beat %.4g, the file at beat %.4g, so the notes between "
                       "are drawn in the other clef. The part has it as the page (`clef_time`)." % (name, m, "upper" if st == 1 else "lower" if st == 2 else "%d." % st, to + 1, b + 1))
    nt = res.get("notes")
    if nt:
        c = nt["counts"]
        out += ["", "Notes: %d in the file, %d found where the file puts them, with their accidentals, dots and marks. The parts take "
                    "the notes from the file, so each difference is a question (no proposal):" % (c["notes"], c["found"]), ""]
        names = {p_["id"]: p_["name"] for p_ in res["xml"]["parts"]}
        bad = [(r, [p_ for p_ in r["problems"] if not p_.startswith("one arpeggio through both staves")
                    and not (r.get("clef_time") and p_.startswith("drawn in the other clef"))]) for r in nt["results"] if r["problems"]]
        bad = [(r, ps) for r, ps in bad if ps]
        for r, ps in bad:
            out.append("- %s m. %s beat %.4g, %s: %s." % (names[r["part"]], r["measure"], r["beat"] + 1, r["pitch"] or "unpitched", "; ".join(ps)))
        for e in nt["heads_not_in_the_file"]:
            out.append("- page %d%s: a %s head the file does not have%s." % (e["page"], ", %s m. %s" % (names.get(e.get("part")), e["measure"]) if e.get("part") else "",
                                                                             e["head"], " (%s)" % e["pitch"] if e.get("pitch") else ""))
        if not bad and not nt["heads_not_in_the_file"]:
            out.append("- none: every note is on the page as the file has it.")
    if res.get("lines"):
        txt = score_marks.lines_text(res["xml"], res["lines"]).split("\n")
        if res["lines"].get("not_read"):
            out += ["", txt[0]]
        else:
            out += ["", "Trills and pedal marks: " + txt[0][0].lower() + txt[0][1:] + " Differences are questions (no proposal):", ""] + txt[2:]
    out += ["", "The whole comparison is in `score-marks.md`. Not compared yet: octave signs, pedal brackets, slurs and ties, rests.", ""]
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    given = start = score_pdf = None
    if "--score-pdf" in args:
        i = args.index("--score-pdf")
        score_pdf = args[i + 1]
        del args[i:i + 2]
    if "--piece" in args:
        i = args.index("--piece")
        given = json.load(open(args[i + 1], encoding="utf-8"))
        del args[i:i + 2]
        found, lines = check_piece.report(given, ET.parse(args[0]).getroot())
        if lines:
            print("\n".join(lines))
        if found:
            sys.exit("stopped: correct the piece file first")
    only = []
    while "--only" in args:
        i = args.index("--only")
        only.append(args[i + 1])
        del args[i:i + 2]
    if "--start" in args:
        i = args.index("--start")
        start = json.load(open(args[i + 1], encoding="utf-8"))
        del args[i:i + 2]
    if len(args) != 2 or (given and start):
        sys.exit(__doc__)
    if only:
        given, start = (dict(given, only=only), None) if given else (None, dict(start or {}, only=only))
    facts, piece, by_id, wanted = survey(args[0], given, start)
    os.makedirs(args[1], exist_ok=True)
    extra = []
    if not score_pdf and not given:
        root = ET.parse(args[0]).getroot()
        score_shape.count_measures(root)
        twice = [dict(x, name=by_id[x["part"]]["name"]) for x in page_clefs.said_twice(root) if x["part"] in by_id]
        extra = ["", "## The clefs", ""] + clef_missing(twice) if twice else []
    if score_pdf:
        res = score_marks.check(args[0], score_pdf)
        found = score_marks.findings(res) if "error" not in res else []
        props = score_marks.proposals(found, piece["parts"]) if "error" not in res else dict(text_remove={}, text_move=[], text_shift={}, hairpin_shift={}, arpeggio_through={}, clef_time={}, dynamics_add={}, clefs_add={})
        if not given:                       # the draft follows the page; a worked-on piece file keeps what it has
            for name, items in props["text_remove"].items():
                have = piece.setdefault("text_remove", {}).setdefault(name, [])
                have += [x for x in items if x not in have]
            if props["text_move"]:
                piece["text_move"] = props["text_move"]
            if props["text_shift"]:
                piece["text_shift"] = props["text_shift"]
            if props["dynamics_add"]:
                piece["dynamics_add"] = props["dynamics_add"]
            if props["hairpin_shift"]:
                piece["hairpin_shift"] = props["hairpin_shift"]
            if props["arpeggio_through"]:
                piece["arpeggio_through"] = props["arpeggio_through"]
            if props["clef_time"]:
                piece["clef_time"] = props["clef_time"]
            if props["clefs_add"]:
                piece["clefs_add"] = props["clefs_add"]
        if "error" not in res:
            with open(os.path.join(args[1], "score-marks.md"), "w", encoding="utf-8") as f:
                f.write(score_marks.report(res) + "\n")
        facts["score_pdf"] = dict(error=res.get("error"), findings=found)
        root = ET.parse(args[0]).getroot()
        score_shape.count_measures(root)
        facts["page_words"] = page_words.missing(root, score_pdf)
        twice = [dict(x, name=by_id[x["part"]]["name"]) for x in (page_clefs.said_twice(root) if "error" in res else []) if x["part"] in by_id]
        extra = score_pdf_section(res, found, props, piece, facts["page_words"], twice)
    with open(os.path.join(args[1], "questions.md"), "w", encoding="utf-8") as f:
        f.write(questions(facts, piece, by_id, wanted) + "\n" + "\n".join(extra))
    made = [p for p in piece["parts"] if "skip" not in p and not p.get("in") and (not piece.get("only") or p["name"] in piece["only"])]
    if given:
        lines = [l for l in piece["cue_lines"] if any(m in wanted for m in range(l["measures"][0], l["measures"][1] + 1))]
        # a line is the AI's when a record of `judged` covers it: one without a part, or one for a
        # part the line is written for ("parts")
        judged_line = lambda l: (check_piece.reasons_for_line(piece, l["measures"][0], l["measures"][1], l["source"], l.get("staff"), l.get("parts"))
                                 or any(j for j in piece.get("judged", []) if j.get("part") in l.get("parts", [])
                                        and min(j["measures"]) <= l["measures"][1] and l["measures"][0] <= max(j["measures"])))
        print("%d cue passages: %d confirmed by the composer, %d judged by the AI, %d as the scripts drafted them, %d without a line in the piece file"
              % (len(lines), sum(1 for l in lines if not l.get("proposed") and not l.get("missing")),
                 sum(1 for l in lines if l.get("proposed") and not l.get("missing") and judged_line(l)),
                 sum(1 for l in lines if l.get("proposed") and not l.get("missing") and not judged_line(l)),
                 sum(1 for l in lines if l.get("missing"))))
        print("written:", os.path.join(args[1], "questions.md"))
        if not piece.get("answered"):
            print("The composer has not answered yet. When the draft is judged and the parts are made once, send him the draft of the parts and the "
                  "questions in one message (draft_pdf.py) and end your turn there (SKILL.md, step 3).")
        sys.exit(0)
    with open(os.path.join(args[1], "piece.draft.json"), "w", encoding="utf-8") as f:
        json.dump(piece, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args[1], "survey.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=1)
    print("%d staves, %d parts (%d to make), %d cue passages to settle, %d places where one instrument is alone"
          % (len(facts["staves"]), sum(1 for p in piece["parts"] if not p.get("in")), len(made), len(piece["cue_lines"]), len(facts["alone"])))
    print("written:", ", ".join(os.path.join(args[1], x) for x in ("questions.md", "piece.draft.json", "survey.json")))
    for x in facts.get("odd_clefs") or []:
        print("LOOK AT THIS FIRST: %s never has its usual clef. Is this file an export of the score? (questions.md, \"Before anything else\")" % x["part"])
    print("Next: judge the draft and make the parts once (SKILL.md, step 2), then send the composer the draft of the parts with the questions "
          "and wait for his answer (step 3). Finished parts are handed over after his answer, not before.")
