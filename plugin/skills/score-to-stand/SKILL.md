---
name: score-to-stand
description: Score to Stand. Make the instrumental parts of a score for orchestra, ensemble or chamber group. Input is the full score as MusicXML, with its PDF where there is one; output is one part per player as PDF, MuseScore file and MusicXML, laid out in the composer's house style with multi-measure rests and cues. Use it when someone asks, in however few words, to extract, make or lay out parts ("分谱") from a full score, or to revise parts made this way. The job always takes two turns. First study the score, make a draft of the parts and send it to the composer together with the questions, then wait. After the answer make, check and hand over the parts as a zip with a record of every decision. Rendering uses MuseScore 4.
---

# Score to Stand: orchestral parts from a full score

Making parts is mechanical work plus a small number of decisions. The scripts do the mechanical work. For the decisions there are three hands, in this order:

1. The scripts draft every decision by rule, without looking at the music.
2. The AI goes through the draft with the score and uses its judgment where a rule cannot see: which line a resting player would recognize, where a cue should begin. It gives a reason for everything it changes.
3. The composer has the last word, and chooses how much of it to use: take every proposal as it stands, change a few, or go through all of them.

Nothing is decided behind the composer's back: he is asked once, before the parts are made for good, and every decision is in the record he gets with them, with who made it and why.

## Two turns, always

A request for parts, however short ("make me the five parts of this quintet"), starts the whole job and answers none of its questions. Whoever writes it mostly does not know that there is anything to decide. So:

1. **First turn: steps 1 to 3.** It ends with one message to the composer: what you found, the choices A, B and C, the questions with your proposals, and the draft of the parts as one PDF (`draft_pdf.py`), in which he sees the places the questions are about. **End your turn there and wait.** Finished parts, the zip, are not handed over in this turn, and you do not answer for him. Nothing is asked before this message, not even who plays which percussion staff: the draft takes your proposal, and the message asks. (One exception: the file is not the score, below.)
2. **Second turn: steps 4 to 6.** It begins with his answer, however short ("A" is enough, and so is one wish about one cue), and goes on to the end without another question. It ends with the zip that `deliver.py` packs: **every part**, also those his answer did not touch, and the record. Never single PDFs, and never only the parts that changed. The same holds for every later turn in which he corrects something (step 7).

What your app remembers of him from other conversations is not this skill and not his answer. If it holds a wish about parts ("page turns on odd pages"), put it into the proposal of the question it belongs to and say where it comes from; for everything else follow the skill.

Only the composer can do without the message, by saying in so many words that he wants no questions; then every proposal is taken as it stands and that sentence is his answer. A request that says nothing about questions is not that. `deliver.py` packs nothing before his answer, in his own words, stands in the piece file.

## Where things live

| What | Where it lives | Who changes it |
|---|---|---|
| Rules that hold for every piece (sizes, distances, when a cue is needed) | `references/house-style.md`, `styles/` | the composer, once |
| Decisions about this piece (names, who is cued where, what the parts print in a cadenza) | the piece file, `piece.json` | the composer, in the conversation |
| Everything that follows from the two | plans, MusicXML, PDF | scripts only |

## What you need

- **The full score as MusicXML**: the source of every note. Plain `.musicxml` or `.xml`; an `.mxl` is a zip archive, unpack it and use the score inside. Where its measure numbers do not run 1, 2, 3 ... (an excerpt, a cut, measures the score does not count), the questions begin with a table of the two ways of counting: `special-cases.md` 1.
- **The score as PDF**, the one the composer engraved himself where there is one: ask for it. Look into it where the survey points at something odd, and where a mark in a part stands at a place that looks wrong: marks are dragged in a notation program to read well, and the file can then hold them at another measure or note than the page shows. What the PDF can tell depends on where it comes from. Ask, check that its systems have the file's measures, and say in the delivery what the parts were checked against:

| The PDF | What to do |
|---|---|
| Exported from the same file as the MusicXML (his own score) | The parts follow the page: a mark belongs to the note it is drawn at. [stated] The survey compares the two (`--score-pdf`, step 1) and proposes each difference. This works for PDFs made by Finale and by MuseScore, where the export loses a dynamic now and then, or a clef change, that only the page still has. One from Sibelius, or one whose systems are not those of the file, is not compared, and the survey says so: read it yourself at the places named above, and propose what differs in the same way (`special-cases.md` 10) |
| Another engraving, or a scan | Nothing is changed by itself. Read it where something looks odd |
| None | The parts follow the file. Render the score once (`MSCORE -f -o JOB/score.pdf SCORE.musicxml`) and read that. What only the composer's page can say (where a note stands on a one-line staff, which footnote belongs where) is a question for him |

- **The file has to be the score.** Before the survey, put the first pages of the score PDF beside the same measures drawn from the MusicXML (`MSCORE -f -o JOB/score.pdf SCORE.musicxml`): the same key signature, clefs, note values, tuplets and grace notes? A file made from MIDI or a scan has the pitches and not the notation (a viola in treble clef, grace notes written out as thirty-seconds), and no player can use parts made from it. Then stop and ask for a MusicXML export from the program the score was written in; do the same where there is only a PDF. This one question does not wait for step 3. Where no such export can be had, a new MusicXML can be written from the PDF if he agrees: every note head of it is then compared with the page, and `"checked_against"` says so.
- **MuseScore Studio 4** and a command that starts it without a window, called `MSCORE` below, for example `xvfb-run -a /path/to/AppRun` on Linux. How to get and start it: `references/rendering-musescore.md`, its first sections.
- Python 3 with `pdfplumber`, `reportlab` and `pypdf`; `pdftoppm` and `pdftocairo` from poppler.
- Check the setup before the first part: `python3 scripts/check_setup.py --mscore "$MSCORE"` must end with "SETUP OK".

Read before you begin: `references/cue-decisions.md` in full, `references/house-style.md` as its reading list says, and the first 40 lines of `references/rendering-musescore.md`. Do not read the references through: they are 230,000 characters, and a large score needs that room itself. The rest is looked up where a step names it. Work in a folder of its own for each piece, on a normal local disk (`JOB` below).

## When your context is shortened on the way, or another session began the job

It happens with a large score: two models that made 29 parts were both cut once, in the first round. Nothing is lost that stands in the files.

- Write each decision into `JOB/piece.json` when you make it, with its reason, not at the end of a step. What you saw on a page and could not mend goes into `"seen"` at once. His answer goes in word for word (`"answer"`) before you act on it.
- Afterwards, first of all: `python3 scripts/job_status.py JOB`. It reads from the files what is done and names the next step. Read that step here again, "In short" at the top of `JOB/review.md`, and `cue-decisions.md` if step 2 is not finished. Go by his answer as it stands in the piece file, not by what you remember of it.
- Do not survey again or begin with a new piece file. `make_parts.py` renders only what has changed.

## The steps

### 1. Survey the score

```
python3 scripts/survey_score.py SCORE.musicxml JOB/survey
    --score-pdf SCORE.pdf               the composer's own score PDF (first row of the table above)
    --only "Violin 1" --only "Tuba"     not all parts are asked for
```

This writes `questions.md` (facts, proposals, the questions Q1 to Q6), `piece.draft.json` (the piece file filled with the proposals) and `survey.json`. Besides the cues, the draft proposes what a part gets that the score does not have: "G.P.", "Tacet al fine", a harp's pedal diagram, the names of percussion instruments (all listed under Q4). Read `questions.md` yourself first. Where it reports something that looks like a slip in the score (a word on the wrong staff, a dynamic twice on one note), look at that measure in the score PDF before you bring it up.

Some scores need more. `references/special-cases.md` has a section for each of these; read the ones that apply:

| If | Read |
|---|---|
| the survey stops because the measure numbers start again (several movements), or the questions begin with a paragraph on measure numbers | 1 |
| the questions say under "Rehearsal marks" that there are no letters, or few | 2, before anything else |
| a measure lasts well under a second (the questions say how long) | 3, before anything else |
| a string section has more than one staff | 4 |
| there is percussion | 5 |
| every player has a staff ("Flute 1", "Flute 2"), or two or three share one ("a 2", a plural name) | 6 |
| there are square brackets (metronome marks, dynamics), footnote signs, a hidden staff, notes for playback, or cues in the file | 7 |
| there is a harp, a keyboard part, a drum set or a guitar | 8 |
| the file was written by Sibelius, Dorico or MuseScore, or downloaded | 9 |
| the score PDF comes from the same file (first row of the table above) | 10 |

### 2. Judge the draft

Copy `JOB/survey/piece.draft.json` to `JOB/piece.json`. Where there are several percussion staves, divide them among players first, as a proposal: staves that never sound together are one player's part, and the questions name the division with the fewest players (`change_parts.py --join`, `special-cases.md` 5; keep a copy of the piece file from before). Then write the questions again (below) and go through the cues, following `references/cue-decisions.md`:

- go through the list of landmark passages in section 6 of the questions, once for the piece: is each on something a player would recognize, should it move, go, or should one be added. A landmark shows where the most recognizable line begins: not a short chord that only marks a letter, not the tail of a phrase that the passage before it begins (`cue-decisions.md` 1.2). A row "the beginning" is the cue that every part with a long rest at the start has on its first two measures: the rule adds it, and what is left to decide is its line (section 5);
- for every passage in section 5, read the music and decide which instrument is cued. Begin with the rows marked "unsure", where two lines stand out about equally; a row marked "clear" needs only a look. The most recognizable line is not the one with the most notes. A cue keeps one instrument from beginning to end; a row that names parts is a line for those parts only;
- for every part in section 6, decide whether the cue before each entrance is one measure or two, and look at what the landmark rule left it with. A landmark marked `+` stands on a rehearsal letter and one marked `*` where a count ran out: neither was chosen by ear, so read the passage and put what a player would recognize into the list (`cue-decisions.md` 1.2);
- judge every cue that section 6 lists at its end as taking its notes from two instruments (mostly not needed: `cue-decisions.md` 2.6), and every cue it lists as only holding a note (a player cannot count by it: 2.9). Look at every long rest without a cue it lists, and add a landmark where something in it can be recognized (1.2). The lists are written again with the questions, so look at them after every change;
- where the cued staff is a keyboard hand in two voices, read the hand as one line first (`"voice": "all"`, `cue-decisions.md` 2);
- go through the words about character in section 4 of the questions: which is a style indication for everyone, and which says how one line is played (`cue-decisions.md` 8; `text_for_all`). The scripts find such a word only where its own staff rests; the others are for you to find;
- write each change into `piece.json` (`landmarks`, `cue_lines`, `cues`, `adjust`, `text_for_all`; the shape of every field, and which lists have to be complete, is in the table `references/piece-file.md`) and give its reason in `judged`, in the composer's language: he reads it in the record of decisions, beside the measures and the instrument and nothing else, so it has to make sense alone (where he asks for the reasons, every cue line and landmark needs one, also those of the draft that you kept;a record for one part says which field it changes: `"about": "cues"`, `"adjust"`, `"text_remove"`). A cue is written `[first, last]` in `cues`; `cue_needs` in `survey.json` has a third value, its kind, which does not belong there;
- **make the parts once now**, all that were asked for, from the piece file as it stands (step 4 says how long it takes, and how to make a few at a time; it asks nobody). They are the draft he sees in step 3, so look at every page as step 5 says, and mend what can be mended without him. Then read the lines "text inside a rest" in `review.md`: text that falls inside a rest and says little to a player who is resting. Which texts these are shows only on the parts. Where `cue-decisions.md` 7 says so, propose to leave the text out (`text_remove`, with a `judged` record); where a text stays, one record answers the question for all parts.

```
python3 scripts/show_passage.py SCORE.musicxml 21 25        # the passage as text, staff by staff
python3 scripts/survey_score.py SCORE.musicxml JOB/survey --piece JOB/piece.json
```

The first shows notes, dynamics and words; trills, hairpins and the beat a mark stands on are in the PDF. The second writes `questions.md` again from the piece file: every proposal says whether it comes from the scripts or from the AI, with the AI's reason next to it.

Judge cues, and the text of `cue-decisions.md` 7 and 8, only. Names, shared staves, cadenza text and stray text are the composer's questions (Q1 to Q4); look at those places in the score so that you can say what you see, and leave the answer open. Where you are not sure, keep the draft. Nothing you decide counts as confirmed.

Do not skip this step: parts made from the draft alone are not ready for players. In one test about a quarter of the cue measures of the draft had another instrument than the composer's own parts (`cue-decisions.md` 6).

### 3. Send the draft with the questions, and wait

He has never seen these parts: a question about "m. 11 of the flute" says nothing to him without the page. So write the questions into the piece file first, in his language (set `"language"` if it is not English) and in their order, each with your proposal (what happens if he says nothing) and, where it is about places, one to three of them (`["part", measure]` or `["part", first, last]`):

```
"ask": [{"text": "How will the parts be printed?", "proposal": "10 x 13 in"},
        {"text": "Is the English Horn the line to cue here?", "proposal": "yes", "places": [["Flute", 88], ["Bassoon", 28, 29]]}]
```
```
python3 scripts/draft_pdf.py SCORE.musicxml JOB/piece.json JOB --style styles/house-style.mss
```

It writes one PDF: the questions in front, then every part, each page marked as a draft, the places of the questions coloured with their number beside them. It also prints the questions with the page numbers, for the message. Look at every page. (A large score whose parts cannot all be made in time: the draft holds those that are made, at least every part a question is about, and names the others.)

Then one message with this PDF, in his language. Take it from `questions.md`, but do not paste that file: he should be able to answer in two minutes. In this order:

1. Two or three sentences: what you found, and what looks like a slip in the score (with measure numbers).
2. The choice, in these words or his language's:
   - **A. Take everything as proposed.** The parts are made at once.
   - **B. Answer what matters.** He changes or confirms any rows and questions; the rest stays as proposed.
   - **C. Go through all of it.** You send him every row.
3. The questions, as the script printed them, and the list of rehearsal letters you added, if it printed one (his score does not have them). First what only he can know and his request left open: which parts, which paper, names, percussion, shared staves, words on one staff, text inside rests. Then the two or three cues where your own judgment was least sure. **Leave out what there is nothing to ask about**: shared staves where none is shared, solo passages where there are none, a tempo mark that is plainly for everyone, what the house style answers, what can be changed later without cost. Seven questions are many.
4. Which instrument is cued where, as a short list, and the offer that he can leave the cues to you.
5. That each part turns after its odd or its even pages, whichever gives the player more time, that the ones with even turns get a cover page, and that the first page of the PDF says where each part turns and how long the rest is there.
6. That the PDF is a draft, that he can also say what else he sees on its pages, and that after his answer he gets all parts in one zip.

Then end your turn. If your app has a form for questions, send the PDF first, then use the form for the choice and the questions. What he picks or writes there after he has the PDF is his answer, also where it comes back within the same turn: go on with it. A form that comes back empty, or was closed, is no answer.

| Question | About | Answer goes into |
|---|---|---|
| Q1 | which parts to make, printed names, how each instrument is named when it is cued, who the soloist is, what the title block says; which staves are one string section, and how its staves are named; how many percussionists there are, what each plays and what each part is called; which paper (10 x 13 in, Letter, or Letter to save paper: house style 1.1) | `only`, `paper`, `parts` (`name`, `label`, `soloist`; `section`, `staff_labels`, `same_player` and `in`), `title_block` |
| Q2 | staves shared by two players: how "a2", "1.", chords and voices are meant; and notes one player cannot play together (two notes at once for a wind or brass instrument, two notes on one string): a mistake in the score, or two players | `parts` (`player`); a passage read differently is a rule to add to `make_part.py`, so report it; a mistake is corrected in the score; a divisi the score does not mark: `words_add` ("div.", "unis."); the notes stay as they are (a double stop, two rolls by one player): `played_together`, with his words, and the reviews stop asking |
| Q3 | a stretch where one instrument plays alone (a cadenza): what the other parts print | `text_replace`, with the part that plays alone under `except` (it keeps the score's words) |
| Q4 | text: one-staff text, spellings, words on the wrong staff; an editor's metronome marks in square brackets | `text_replace`, `text_remove`, `metronome_in_brackets` |
| Q5 | which instrument is cued where | `cue_lines` |
| Q6 | the landmark passages of the piece, and where each part gets its cues | `landmarks`, `cues` |
| Q1b | only for a score with chord symbols or slashes: the house style, or the conventions of jazz parts | `conventions` (only `"house"` is made so far: say so if he chooses the other) |
| Q6b | only for a score file that holds cues of its own for its parts (an editor's, hidden in the score): keep them, or let the rules place the cues | `source_cues` (`"keep"`, the proposal, or `"rules"`) |

After his answer, record it in `JOB/piece.json`:

- `"answered"`: `"defaults"`, `"partly"` or `"all"`, and `"answer"`: **his own words**, copied from his message. `"language"`: the language he writes in, for the record of decisions (`"Chinese"`; left out for English). `"checked_against"`: what the parts were checked against, in a few words;
- a cue line the composer confirmed or changed loses its `"proposed": true`;
- where he leaves the cues to you ("decide it yourself"), record that with his words, `"delegated": {"cues": "..."}` (Q5 and Q6). Your cue decisions are then made in his name: they keep `"proposed": true`, and `review.md` lists each of them once, under "Left to the AI", not as questions;
- a part that gets another name, or one player for several percussion staves: `python3 scripts/change_parts.py JOB/piece.json SCORE.musicxml --rename OLD NEW --join NEW STAFF STAFF`. It changes the name in every field; by hand one is easily forgotten;
- the fields at a glance: `references/piece-file.md`; each in full: the top of `scripts/survey_score.py`. `python3 scripts/check_piece.py JOB/piece.json SCORE.musicxml` checks their shape, the part names, the staves and the measure numbers, and names keys that no script reads. The other scripts run the same check first and stop on a problem.

### 4. Make the parts

```
python3 scripts/make_parts.py SCORE.musicxml JOB/piece.json JOB --style styles/house-style.mss --mscore "MSCORE"
```

The parts are made side by side, as many at once as the machine has room for (`--jobs` sets another number): six parts of a ten-minute score take three to four minutes on two processors. Give it all parts in one run. Where a command may only run for some minutes, add `--minutes 4`: it stops by itself between two parts and names the parts that are not made yet, and the same command, given again, goes on where it stopped. `--only "Horn 3 in F"` (repeatable) makes some parts only. A part whose plan comes out as it was is not rendered again, so after the composer's answer only the parts it changed take time: run it for all of them. Collect your corrections and make the parts once for all of them, not once for each.

Each part gets a folder with `plan.json`, the MusicXML, `.mscz`, `.pdf`, `layout.json`, `check.txt` and `review.md`, the record of the part: everything that was never confirmed (with who decided it and why) and everything a script could not solve. `JOB/review.md` joins the records of all parts: first "In short" (faults, open questions, the places on the pages to look at), then part by part, at the end once what several parts share. The reviews are written for you; the composer gets the record of decisions (step 6).

The scripts plan systems, pages, page turns and the room for text by themselves (house style 8 and 13). They have weighed every page end against every other, so a turn is not made better with `page_breaks` and `system_breaks` by hand: that left a part with two pages of three systems each. Where he is not content with the turns, look at the times first (`review.md`, the first page of the draft); a rest that is not in the music cannot be planned. Breaks by hand are for the places he names. What is left is in `review.md`, in two lists for each part. **To settle**: faults first, then open questions (a text inside a rest, a long rest without a cue), then what was proposed and nobody has confirmed. **To check by eye**: a page that stayed crowded, a turn with less than five seconds of rest, text that found no place, and what the scripts read by rule and is worth comparing with the score. A cue is read, not turned through, so its measures do not count as time for a turn.

### 5. Check before anyone else sees it

1. **`check.txt` of every part, every line of it.** It must end with "notes agree with the score"; if not, stop and find out why, and never hand over a part with wrong notes. "Notes agree" can stand under a line 3 that says a hairpin is missing: look at every "NOT EXPLAINED". Line 5 (a player of a shared staff, a section on several staves) names dynamics and ends of hairpins that stand at another moment than in the score: a few are moved by rule, any other is a fault. Slurs, articulations and words are counted, not placed: where they stand is for your eyes.
2. **`review.md`.** Read "In short" first: it has every fault, every open question and every place on a page to look at, of all parts. The sections of the parts and the lists at the end are for looking a place up. Under "To settle" the faults come first, and none may be left when the parts go out. "Not on the page" names something the part has and MuseScore did not draw (it can also mean a fault in the score's file, a tie between two pitches or a slur with no end). Three lines are never noise: "NOTES ON THE PAGE in m. N are not those of the part", "MUSESCORE CALLS THE .mscz DAMAGED", and "not on the page (read back from MuseScore): beams". What else is open there goes to the composer with the parts (`deliver.py` puts it on the first page of the record). Notes played together (two notes at once in a wind or brass part, two notes on one string) are named to him with the measures. The part prints what the score has; where Q2 has settled them, follow that and do not ask again. Under "To check by eye" look at every "ON THE PAGE" line (what runs into what).
3. **Every page of every PDF, as an image.** `python3 scripts/look.py JOB` writes the pages as pictures, two side by side, and names them; run again, it gives only the parts that have changed since, and only those have to be looked at again. The scripts do not see the page. Look for: anything printed over anything else, cue labels and cue notes that are hard to read, text of the same kind at different heights in one system, a system with one or two measures, more than 7 systems on a page (5 for a two-staff part), a last page with a single system, a rest that looks too wide for its system, a title block that looks squeezed, a tie, a trill or a glissando cut by a system break where the next system could as well begin a measure later, a page that looks crowded, whether `review.md` names it or not, a cue label over a bare rest, a line ("cresc.", a hairpin) that runs over rests, a slur that touches a rest or a tuplet number, a mark at a place that looks wrong for the music (look at the score PDF: it may have been dragged there), and every page turn `review.md` names: can it be made in the time it has? In a part on several staves look between the staves: marks of one staff that meet marks of the next are not found by the scripts, nor are hairpins that cross a system break lined up with the dynamics.
4. Compare with the checks in `references/house-style.md`, section 11.
5. What you saw on the pages and could not mend goes into `"seen"` in the piece file (`[{"part": "Viola", "measures": [35, 36], "text": "..."}]`, in the composer's language): it is printed in the record.

### 6. Hand over

```
python3 scripts/deliver.py SCORE.musicxml JOB/piece.json JOB --style styles/house-style.mss
```

It packs one zip: a folder each for the PDFs, the MuseScore files and the MusicXML, `Record of decisions.pdf`, and a folder "For the AI" with the piece file and the reviews, from which a later session can go on. The record is made from the piece file and the plans, not written by you: how many pages each part has and where its pages turn, what to look at first, what was decided for all parts, then part by part, each with who decided it and why. Do not write another record beside it, or lay this one or the draft out again: what is missing in it goes into the piece file (`judged`, `seen`). The script stops where the composer has not answered, where a part is older than the piece file, or where its notes do not agree with the score. If the record is to be in another language than English, it asks for the phrases once (`JOB/phrases.json`). Look at every page of the record as an image.

Give the composer the zip, with every part in it, not loose files, and say in a few sentences: how many pages each part has (and which have a cover page), the three to five things to look at first, which parts were not made and why. The parts have to be looked through once by a person before players get them: say so.

### 7. Corrections

He answers with corrections, or looks at a part and changes his mind. Record each in the piece file:

| The composer says | Change |
|---|---|
| cue another instrument here | `cue_lines` (for all parts), or a line with `"parts": [...]` for one part |
| a landmark cue belongs here / not here, in every part | `landmarks` |
| this part needs a cue here / not here | `cues` for that part |
| this cue an octave lower, stems the other way, label on the other side, without that note | `adjust` for that part and cue |
| this part should not print that word | `text_remove` |
| the score does not show that grace note after the trill (the questions name such places under "About the file") | `grace_after_remove` |
| print "div." (or another playing instruction) here, which the score does not say; a dynamic is missing that the score's PDF has | `words_add`; `dynamics_add` |
| every part has to turn after pages 1, 3, 5; no cover pages | `page_turns`: `"odd-pages"`; `cover_page`: `false` |
| that note is wrong in the score | the composer corrects the score; for a score that is not the composer's, make a corrected copy of it beside the piece file, say in `judged` what was corrected, and make the parts from the copy |
| end the multi-measure rest here | `rest_breaks` |
| start a new system or page here | `system_breaks`, `page_breaks` |
| the systems of this page stand unevenly | `balance` for that part; ask before setting it for a whole piece |
| always do it this way | a rule: add it to `references/house-style.md` or `references/cue-decisions.md` marked [stated], and to the script or style file that applies it. When and why it changed belongs in your notes on the piece, not in the rule |

Then steps 4 to 6 again: only the parts that changed are rendered, and the zip is packed anew with all of them. He gets the whole zip, whatever changed. Every run starts from the piece file, so the piece file is the record of the piece.

## Rules for whoever runs this

- Parts follow the score. Do not correct a spelling, a note or a mark in a part. Report what looks wrong, with the measure number, and let the composer fix the score or decide.
- Do not write into a `plan.json`, a part's MusicXML or an `.mscx` by hand to make a page look right. A correction that is not in the piece file or the house style is lost with the next run.
- Decide what `references/cue-decisions.md` asks you to decide, and give the reason. Do not answer the composer's questions, and do not mark anything as confirmed that the composer did not confirm.
- A judgment without a reason the composer can check against the score is a guess. Leave the draft as it is instead.
- When a script reports that it left something alone, look at the place on the page and say what you see. Do not hide it.
- Sizes and distances come from the style files. Do not tune them for one part.
- When a rule of the house style and a wish for one place disagree, the wish goes into the piece file and the rule stays.
- `review.md` is written again by every run of `make_parts.py`. What you add to it by hand is lost: put what you decided into `piece.json` (`judged`). A run with `--only` writes the records of its parts and keeps those of the others from earlier runs, each marked with the time it was made; one made before the piece file last changed is marked so, and the parts not made yet are listed. Before you hand the parts over, no record should be older than the piece file.

## What is not supported

- Only MuseScore renders. It has been run on Linux, and once, by a tester, on a Mac. Finale, Dorico and Sibelius read the MusicXML of a part, but the layout work would have to be done again there.
- Paper: 10 x 13 in and Letter. A4 is not made. `"letter-small"` makes only the PDF smaller; the `.mscz` keeps the 10 x 13 in page.
- One part for movements that run on without a break; the conventions of jazz parts; pages with 8 systems; a staff for three players taken apart ("a 3" stays one part).
- A divided passage the score writes on two staves is not written on one staff, nor the other way round.
- The score PDF is not compared for octave signs, pedal brackets, slurs, ties, tuplet numbers and rests, or for the height of unpitched notes. Of a PDF from Sibelius only the words are compared: an export from there can lose slurs, and nothing says so but the page. The page read back from MuseScore is not compared for articulations, dynamics, words, pedal marks and tuplets.
- Room is made by the scripts only where a word, a dynamic or a letter runs into what follows it, where a rest stands on an accidental, and where a hairpin comes out too short; other collisions are named, not repaired.
- A crowded page of a part on two staves, or of a section on several staves, is named and not planned again.

What was tried on test scores only, or is a guess about one notation program, is in `references/special-cases.md` 8 and 9. If a score raises something that stands nowhere, say so and ask.

## Files

`references/`: `cue-decisions.md` (how the AI judges the cues), `house-style.md` (the rules, each marked stated, measured or default), `piece-file.md` (the fields of the piece file in a table, to look things up in), `special-cases.md`, `rendering-musescore.md` (how MuseScore is run, what it does with a part, and what to do when something goes wrong there). `styles/`: the MuseScore style and the distances for text.

You run `check_setup.py`, `job_status.py`, `survey_score.py`, `show_passage.py`, `check_piece.py`, `change_parts.py`, `make_parts.py`, `look.py`, `draft_pdf.py`, `deliver.py`, and `split_movements.py` for a file of several movements. The other scripts are called by these; the first lines of each say what it does, and there is no need to read them through before you begin. `VERSION` says which version of the skill this is; the draft, the record and `review.md` print it.
