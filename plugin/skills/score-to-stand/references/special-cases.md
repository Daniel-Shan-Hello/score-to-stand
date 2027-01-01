# Special cases

What some scores need and others do not. `SKILL.md` step 1 says when a section applies; read those and leave the rest. "The questions" are `questions.md`, which the survey writes; the names in `code` are keys of the piece file, described at the top of `scripts/survey_score.py`. Rules of the house style are marked there, not here.

## 1. A file with several movements

The survey stops at a file whose measure numbers start again. The parts are made movement by movement, each as a job of its own. Cut the file first, with its PDF:

```
python3 scripts/split_movements.py SCORE.musicxml JOB/movement --score-pdf SCORE.pdf
```

It also says, at each join, whether the movement ends or seems to run on into the next (no final barline, the word "attacca"). Movements that run on belong in one part (house style 8), which the scripts cannot make yet: tell the composer before making them separately.

**Numbers that jump** are another case: an excerpt whose measures go on from 14 with 196, a free passage whose measures are not counted. Then the file is one movement and nothing is cut. The scripts count the measures of the file from 1, and `questions.md` says in its first lines how the two counts stand to each other ("15-43: mm. 196-224 in the score"). Everything you write into `piece.json` uses the count from 1. Everything the composer reads (the parts, the draft, the record, the MusicXML in the zip) has the score's own numbers, put there by the scripts; use them in your own messages too, and turn the numbers of his answers into the count.

**Two staves of wind players under one name** ("Clarinet", with one staff for the first and one for the second and third) are written by Sibelius as one instrument on two staves, as a piano is. They are taken apart, and the questions name them: compare the names and player numbers the scripts gave them with the first page of the score.

## 2. No rehearsal letters, or only a few

Settle the letters before anything else, because the draft of the cues is built on them. Read the form of the piece (where a theme begins, the development, the reprise, the coda, a tutti entrance), keep every place where the score has a letter, and write the complete list into a start file, `{"rehearsal_marks": [[25, "A"], [52, "B"], ...]}`. Then make the draft again:

```
python3 scripts/survey_score.py SCORE.musicxml JOB/survey --start JOB/start.json
```

No letter goes on the beginning of the piece (m. 1, or a pickup): everyone finds that without one. [default] **The composer has to know of them**: his score does not have these letters, and in a rehearsal a letter that only the players have is worse than none. `draft_pdf.py` prints the list on the first page of the draft and for your message; put it into the message, with the advice to add the same letters to his score, and take them out if he does not want them. When the parts of a piece are made a second time, use the letters of the first time. The start file may also hold `general_pauses`, `title_block` and `only`, and, for a score file that holds cues of its own (section 7), `"source_cues": "rules"` where the composer wants the rules to place every cue.

## 3. Very short measures

The cue rules count measures of about two seconds; in a piece that goes in one beat to the measure they give a cue every few seconds. Ask the composer how many written measures to count as one, and put `"measures_counted_as_one": 2` (or more) into the start file (section 2) before the draft is made. Whatever the count, no part rests more than twelve written measures without a cue (house style 7.1).

## 4. A string section on several staves

A score gives a section more staves where one is not enough: a staff for its solo player while the others play on, further staves for a passage divided in two or three. The players read all of it from one part. The draft proposes one part for each such section: in the piece file the part lists the other staves that belong to it (`"section"`), and each of those staves names the part (`"in"`). They stay in the list of parts for the label they are cued under.

- The table of Q1 says why each staff was put where it is. Check it against the score PDF before it goes to the composer.
- A solo violin that is the soloist of the piece plays throughout and stays a part of its own; where the draft is wrong, take the staff out of `"section"` and take its `"in"` away.
- A system that shows more than one staff names its staves at its start, each by the label it is cued under. Where those labels are a transcriber's ("Vln. 1 div(2)"), ask with Q1 what the players should read, and write the names into `"staff_labels"` of the part, from the top staff down.
- On the pages: the text is placed staff by staff. Nothing is done about a mark of one staff that meets a mark of the staff under it, text meant for a rest is not moved over the rest, and where two staves in unison have the same words, both are printed. Look between the staves.

How such a part looks: house style 13.

## 5. Percussion

A part is made for each player, not for each staff: what one percussionist plays is one part, and each instrument is named where the player goes over to it (house style 10).

- **How many players?** The file does not say. The questions list which staves ever play in the same measure; a printed edition names the players in its list of instruments. It is his to say (Q1), in the one message of step 3. The draft takes the fewest players the staves allow, as the questions name them, joined as below; keep a copy of the piece file from before, to begin again from if he divides them otherwise.
- **What is each part called?** Ask that in the same message: it depends on the habits of whoever makes the score ("Percussion 1", "Percussionist 1", the names of the instruments), and no file says it. Until he has answered, "Percussion 1", "Percussion 2". The name fits beside the title; the instruments are listed under it (`"header"` of `percussion`).
- **One player on several staves:** `python3 scripts/change_parts.py JOB/piece.json SCORE.musicxml --join "Percussionist 1" "Cymbal" "Tambourine"`. It writes `"same_player"` and `"in"`, changes the names everywhere, refuses staves that play in the same measure, and takes out what was settled for the rests of the staves alone. Then write the questions again (`--piece`) and judge the cues of the joined part.
- **The names over the entrances** are those of the staves in the score ("Cymbal", "to Tambourine", "Tambourine"), unless `"instruments"` of `percussion` names them. For joined staves they come by themselves wherever the player goes over to another staff, so `"instruments"` may stay empty; an entry replaces the name at its measure. A score called by players ("Percussion 1") has the names as words over its staves, often over the staff above: the draft pairs them with the entrances; check each, and how the list under the name reads.
- **Words over rests.** The questions name words on these staves that stand over measures without notes. For a player on several staves, those on the staff named first in `--join` are printed; those on his other staves are not (they are about an instrument he does not have in his hands there), and the review of the part names them under "To settle". Read them one by one, and put what the player has to have ready (another instrument, "with sticks") into `"header"`. A word that names another instrument he really plays there ("small drum and castanets" over the first measure of the tambourine) goes into `"instruments"` as well. A beater or a way of playing ("soft mallets") is no instrument: write it beside its instrument under the name ("Snare Drum (brushes)"). Look it up in the printed score's list of instruments, and ask the composer when the two do not say the same.
- **Where the notes stand** on the one line cannot be read from the file: `"positions"` has every instrument on the line unless you set steps above it, as the score PDF shows. Steps are not staff spaces: a step goes from a line to the next space, and 2 steps are one staff space. Where the composer names a height in words ("three spaces"), look at his PDF before you turn it into steps, and where the two differ, ask or say so in the record.
- Not tried: a percussion part that begins on a pitched instrument (MuseScore would draw the first clef at the start of every later one-line system).

## 6. Shared staves, and a file that takes them apart

**Two players on one staff.** A staff named in the plural ("Clarinets in Bb", "Fagotti") is taken as two players when it shows two (notes at once, a second voice, "a 2" or "1."). A staff for three stays one part. The survey lists, under Q2, every measure where the voices come together or a mark decides who plays: look at them against the score.

**A staff for every player, made from a shared one.** A transcription can give every player a staff and keep what stood on the shared staff of its source: "a 2", "1.", "2. sourdine" on the first player's staff, the hairpins of both players at one moment, the same notes in two voices. The scripts keep for each player what is his (house style 10); the questions (section 4) and `review.md` list what was left out or moved. Read that list as a list of clues too: a mark for the second player on the first player's staff, over notes only that staff has, or two different lines at once on the staff of one wind player, mean that notes stand on the wrong staff of the score. Look in the printed score, and take it to the composer: the scripts change no notes.

## 7. Brackets, hidden things, and what an editor added

- **Metronome marks in square brackets.** In a transcription they are often the tempo of the playback, set measure by measure through a ritardando, and no mark of the printed score. The draft leaves them out (`"metronome_in_brackets": "leave out"`). Look at the score PDF: where the printed score does have such a mark, say so and ask whether to keep them (`"keep"`); the composer decides (Q4). Left out, they still set the length of the measures for the page turns.
- **A dynamic in square brackets** is printed without them. Beside a dynamic without brackets it is what an editor would play instead: the part has the other one, and the questions name the places. A short instruction in brackets ("[arco]") loses them too; a sentence of an editor keeps them.
- **The sign of a footnote** ("*)") is left out where the file has no text of the footnote; `review.md` names the measure. If the printed score has the note, it goes into `footnotes`.
- **A staff the score never prints** (hidden in every system: a line for playback, or for study) is left out when the score is read: no part is made of it and nothing is cued from it. The questions name it under "About the file".
- **Notes without heads beside the real notes** are taken as notes for playback and left out. The questions say how many; each review names the measures. Check them against the score.
- **Cues the file holds for its parts** (hidden in the score, as Sibelius 26 exports them) are kept if the composer says so (`source_cues`, Q6b). Cues that a file shows in the score itself, or keeps in another way, are not recognized.

## 8. Harp, keyboard, drum set, guitar

- **Harp.** The draft proposes the pedal diagram the part begins with (`harp_pedals`); pedal changes after it have not come up yet. Two things are guesses about what Finale writes: a vertical line before a chord (exported as a pedal line of no length) is printed as a bracket, and a chord with notes on both staves is divided between them. Look at both.
- **A soloist's part on two staves** has cues where it rests. Where he has no rest at a page end, the plan takes the least bad place and `review.md` names it; for a soloist that is acceptable (tablet, page turner, pedal). Such a part takes several minutes.
- **A drum set on five lines, a guitar with a TAB staff, chord symbols and slashes** have been made from test scores and one big band chart, and their notes agree. Nobody has judged those pages: look at them with more care.
- **Singers.** Parts for a choir or solo voices are made with their words, but are rare: singers read a vocal score.

## 9. What the notation programs do

- **MuseScore.** The export leaves out a dynamic now and then that its page shows (found in three of four scores, one to five in each): give the survey the score PDF (section 10). A tempo mark that was edited by hand comes in pieces, a hairpin can reach a little into the next one, and a dynamic can hang between two notes: the scripts put these in order. An export of MuseScore 4.7 can write a note's playback tuning into its pitch (the survey warns of it under "Before anything else"). Scores downloaded from MuseScore.com come from several versions: an old export can leave measure repeats empty, and notes for playback come without heads (section 7).
- **Sibelius.** What it loses when it imports a file of another program (octave lines, a pitched instrument on a percussion staff) the parts cannot get back. Its title block is read by the order of its lines: the line under the title is taken as the subtitle, which is where a movement heading such as "IV. Finale" ends up. Check `title_block`. Where it writes several staves of one name as one instrument (section 1), it leaves out the slurs of every staff but the first, and it can leave out a tempo mark at the head of the score ("On the page, and nowhere in the file" in the questions).
- **Dorico.** Tempo words, metronome marks and dynamics with a word are read as it writes them. A title lost on import into another program is lost for the parts too: check `title_block`. Two notes in the time of one (a duplet written 2 to 1) are lost in MuseScore's import: the review names the measure as "NOTES ON THE PAGE", and it has to be written by hand in the `.mscz`.
- **Finale.** The title is often exported as a text without a type, and `movement-title` can hold the number of the movement. The survey reads the first page; check what it found.

## 10. The composer's own score PDF against the file

`--score-pdf` is for a vector PDF exported from the same file, by Finale or by MuseScore. Its systems must have the measures of the file's systems, and nearly every note must stand where the file puts it, or nothing is compared and the survey says why. (Dorico's fonts are read as well, but the one file of Dorico that was tried does not hold the systems of its PDF.)

The whole comparison is in `score-marks.md`; each difference is a proposal under "The score PDF against the file" in `questions.md`, and the draft follows the page [stated]:

| On the page | In the piece file |
|---|---|
| a mark drawn with another staff | `text_move` |
| a mark drawn at another note | `text_shift` |
| a mark the page does not have | `text_remove` (Finale; in a MuseScore score it is only named, and stays) |
| a dynamic the file does not have | `dynamics_add` |
| a hairpin drawn over other notes than its beats cover | `hairpin_shift` |
| an arpeggio drawn through both staves | `arpeggio_through` |
| a clef change drawn before other notes | `clef_time` |
| a clef change the file does not have | `clefs_add`: the file of a string quartet, exported by MuseScore 4.5, had lost ten, and its viola would have read 93 measures in the treble clef. Where the PDF cannot be read by the scripts, `questions.md` names the staves where the file changes to the clef that is in force already, which can mean that one is missing; look at every staff that changes its clef |

"Where it is drawn" means the note it is drawn at: a dynamic before a barline, over the rests at the end of a measure, is for the downbeat after it. A hairpin drawn on under the note its stop stands at runs through that note; one drawn from right after the dynamic of the beat before begins on that beat; one drawn ending well before the last note its beats cover ends at that note. [stated]

MuseScore attaches a mark to the note its writer picks, and one drawn a little beside it has only made room for itself: there a mark, or the beginning of a hairpin, moves only where it hangs between two notes or was dragged by five staff spaces or more. [default]

**Words** are read in every vector PDF, also where the music font cannot be read. What stands on a page and nowhere in the file is listed first in that section of `questions.md`: a tempo mark with its metronome number that the export left out (`tempo_marks`), a word for one player (`words_add`), a page of explanations before the music. [default]

The notes are compared too (heads, values, accidentals, dots, articulations; in Finale's PDFs also tremolos, trills, arpeggios, pedal marks). The notes of the parts always come from the file, so a difference there is a question for the composer, not a proposal.

**Any other PDF** (from Sibelius, or of another version of the score) is read by you. Read the page yourself where the survey points at something odd, where a mark in a finished part stands at a place that looks wrong, and where the notes of a one-line percussion staff stand. What differs is a proposal like those of the scripts: write it into the field of the table below, and name it to the composer with the rest.
