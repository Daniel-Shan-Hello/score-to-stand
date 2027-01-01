# The piece file at a glance

A table to look things up in while you write `piece.json`, not a text to read before you begin. Every field is described in full at the top of `scripts/survey_score.py`. Do not write the file from nothing: copy `JOB/survey/piece.draft.json` and change it. Then run `python3 scripts/check_piece.py JOB/piece.json SCORE.musicxml`, which names every wrong shape, part name and measure.

What holds for all fields:

- **Whole or added.** *Whole*: what you write is all there is, and an entry you leave out is gone. *Added*: each entry changes one place, and everything else follows the score and the rules.
- Part names are written exactly as in `name`. Measures are `[first, last]`, also for a single one (`[41, 41]`). A beat is counted from 0, in quarter notes.
- `"proposed": true` stands on an entry until the composer has confirmed it. Fields without room for it (`cues`, `adjust`, `text_remove`) have a record in `judged` instead; once he agrees, that record gets `"confirmed": "date"`.

## Cues (step 2, Q5 and Q6)

| Field | Written as | |
|---|---|---|
| `landmarks` | `[{"measures": [40, 41], "proposed": true}]` | Whole, one list for the piece. The rule decides which part takes which |
| `cue_lines` | `[{"measures": [1, 2], "source": "P7", "staff": null, "proposed": true}]` | One entry for each passage. `"parts": ["Harp"]`: for these parts only, and it goes before a line for all. `"voice"`: `"1"`, `"2"` or `"all"`. A measure without a line gets the scripts' own choice, and the review says so |
| `cues` | `{"Tuba": [[41, 41], [57, 58]]}` | Whole for each part you name: entrance cues, landmarks and the beginning. Take the list from `cue_needs` in `survey.json` (without the third value) and edit it. A part you do not name follows the rules |
| `adjust` | `{"Viola": {"83": {"octaves": -1}}}` | Added. The key is the first measure of the cue. `"leave_out": {"83": [1]}` leaves out its first note; `"leave_out": {}` keeps the one the scripts would leave out (`cue-decisions.md` 2.8). `octaves` (from the sounding pitch), `stems` (`"up"`, `"down"`), `label_side` (`"above"`, `"below"`), `label`, `pick` (of a chord: `"top"`, `"bottom"`, `"all"`), `leave_out` (`{"83": [1]}`: the first note of m. 83) |
| `source_cues` | `"keep"` or `"rules"` | Q6b |

## Text (Q3, Q4)

| Field | Written as | |
|---|---|---|
| `text_for_all` | `[{"measure": 29, "text": "eroico", "proposed": true}]` | Whole. A word for everyone |
| `tempo_marks` | `[[1, 0, "Allegro giusto (quarter. = 144)"]]` | Whole. Measure, beat from 0: a tempo mark as the score's page has it, where the file has lost it or has another. `whole`, `half`, `quarter`, `eighth`, `16th`, with a point for a dotted one |
| `text_replace` | `{"old": "new"}`, or `{"old": {"text": "new", "except": ["Violin 1"]}}` | Added. In every part |
| `text_remove` | `{"Tuba": [[144, "souple"]]}` | Added |
| `words_add` | `{"Viola": [[21, 0, "div."]]}` | Added. Measure, beat, text |
| `dynamics_add` | `{"Oboe 2": [[30, 2, "mf"]]}` | Added. A dynamic that stands in the score's PDF and not in its file (`special-cases.md` 10) |
| `clefs_add` | `{"Viola": [[25, 1, 0, "C3"]]}` | Added. Measure, staff, beat, clef (G2, C3, C4, F4): a clef change of the score's PDF that its file has lost (`special-cases.md` 10) |
| `general_pauses`, `tacet`, `footnotes` | `[{"measures": [57, 57]}]`, `[{"part": "Harp", "measure": 105}]`, `[{"part": "Percussion 2", "measure": 37, "text": "* Stems up"}]` | Whole |
| `metronome_in_brackets` | `"leave out"` or `"keep"` | |
| `text_move`, `text_shift`, `hairpin_shift`, `arpeggio_through`, `clef_time`, `grace_after_remove` | see `survey_score.py` | Added. What the score's page has otherwise than the file (`special-cases.md` 10) |

## Parts and pages (Q1, Q2)

| Field | Written as | |
|---|---|---|
| `parts` | `[{"name": "Horn 1 in F", "part_id": "P9", "player": 1, "label": "Hn. 1"}]` | Whole: every staff of the score, also those that belong to another part (`"in"`). Change a name with `change_parts.py --rename`: other fields use it |
| `section`, `same_player` (in `parts`) | `"same_player": ["P21"]`, and the staff P21 has `"in": "Percussionist 1"` | `change_parts.py --join` writes both sides |
| `only` | `["Violin 1", "Tuba"]` | Whole: the parts asked for. Without it, all |
| `percussion` | `{"Percussionist 1": {"header": "Cymbal, Tambourine", "instruments": [[46, "Tambourine"]], "positions": {}}}` | `instruments`: whole for a part on one staff. For joined staves the names of the staves come by themselves, and an entry replaces the one in its measure (`special-cases.md` 5) |
| `harp_pedals` | `{"Harp": [0, 0, 0, 0, 1, 1, 0]}` | D C B E F G A: -1 flat, 0 natural, 1 sharp |
| `title_block`, `paper`, `conventions` | `{"title": "...", "composer": "..."}`, `"10x13"`, `"house"` | |
| `rest_breaks`, `system_breaks`, `page_breaks` | `{"Tuba": [64]}` | Added. The measure that begins the new rest, system or page |
| `played_together` | `"as the score has them"`, or `{"Percussion 1": "both rolls, one player"}` | Only his answer, in his words, about notes one player cannot play together (Q2): the reviews name the places and do not ask any more |
| `page_turns` | `"odd-pages"` | Every part turns after pages 1, 3, 5. Without it each part turns after its odd or its even pages, whichever gives the player more time |
| `cover_page` | `false` | No cover pages. Without it a part of three pages or more that turns after its even pages gets one |
| `balance`, `full_pages` | `["Percussionist 1"]` | Whole. `balance` may be `true` for all parts |
| `rehearsal_marks`, `measures_counted_as_one` | `[[25, "A"], [52, "B"]]`, `2` | Whole. In the start file, before the draft is made (`special-cases.md` 2 and 3) |

## Who decided what

| Field | Written as | |
|---|---|---|
| `judged` | `[{"measures": [58, 60], "decision": "from this to that", "reason": "..."}]` | One record for each change. `part`: a part's name, `"landmarks"`, `"text"` or `"text_remove"`; left out for a line of all parts. `about`: the field, in a record of one part (`cue-decisions.md` 5) |
| `ask` | `[{"text": "Is this the line to cue?", "proposal": "yes", "places": [["Flute", 88], ["Bassoon", 28, 29]]}]` | Your questions for the composer, in their order. `draft_pdf.py` prints them and colours the places on the pages |
| `answered`, `answer` | `"defaults"`, `"partly"` or `"all"`; `"A, but leave out the metronome marks"` | Only after the composer has answered. `answer` is his own words, copied. `deliver.py` packs nothing without both |
| `language`, `checked_against` | `"Chinese"`; `"the score PDF, by eye"` | For the record of decisions. Without `language` it is in English |
| `seen` | `[{"part": "Viola", "measures": [35, 36], "text": "..."}]` | What you saw on the pages and could not mend. Without `part`: all parts |
| `delegated` | `{"cues": "his words"}` | Where he left the cues to you |
