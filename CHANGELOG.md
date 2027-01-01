# Changelog

The version is the date of the package. It is printed on the draft, on the record of decisions and in `review.md`.

## 2027-01-01.2

After the first whole orchestra: 29 parts of one piece in one chat, made by two models.

- **Long jobs.** Both models reached the end of their context once. `job_status.py` reads from the files what is done and names the next step, and `SKILL.md` says how to go on. `review.md` begins with a short list of what is wrong, open or worth a look, and says once what many parts share; the scripts print much less.
- **Rests of a player on a shared staff** (trumpets 1 and 2) stood high or low where the score made room for the other player. They stand in the middle now.
- **A solo piano part** has five systems on every page from the first draft on; the draft had pages of two.
- **A cue that began with the last note of the phrase before**, two octaves away, begins with a rest now.
- **Pedal marks with a dashed line** (vibraphone): the dashes stand in one row with "Ped." and the asterisk.
- **A footnote on a page with room left** goes down to the foot of the page.
- The record: a flat sign came out as an empty box with some fonts; "Nothing is open." stood above open points; cover pages are counted; a heading no longer ends a page; a word that went to another part says where.
- `played_together` with an answer for one part was refused by the check.
- Hairpins moved to where the score PDF has them are no longer reported as differences.

## 2027-01-01

- **Footnotes**: a part with a footnote was not made when the last system of that page begins with a long rest, and a footnote could run off the page where the systems above it were spread. Both are mended.
- For a PDF from Finale, the list of words that the file does not have was full of noteheads read as letters, and a real word could be lost among them.

## 2026-12-31.3

After the second half of that stress test: five more scores, from Sibelius, Dorico and MuseScore (a symphony movement, a piece for wind orchestra, a string quartet and a piano sextet of today, and a string quartet in four movements).

- **Clef changes that the MusicXML has lost.** The file of the quartet, exported by MuseScore 4.5, had lost ten; the viola would have read 93 measures in the treble clef. The clefs of the score PDF are compared now, and the parts follow the page. Without a readable PDF the questions name the places where one may be missing.
- **PDFs of chamber music** are compared now also when only the first system names its instruments.
- **Words on the page that the file does not have** are listed in the questions, for every PDF: a tempo mark the export has lost, for example. `tempo_marks` in the piece file puts it into every part.
- **Measure numbers that jump or stop counting** (an excerpt, a cut, a free passage) no longer stop the survey. The parts print the score's own numbers.
- **Tuplets inside tuplets** came out with other music on the page (the review said so). They are right now, and the number of a tuplet that the score hides stays hidden.
- **From Sibelius**: two staves of clarinets, horns, trumpets or trombones under one name became one part on two staves, like a piano; they are separate players now. A flute staff with "a 2" makes two parts. Chords of grace notes, and hairpins that end just before a barline, are read rightly.
- **From Dorico**: courtesy accidentals are printed without parentheses, as in the score. The composer's name is no longer taken for a subtitle.
- The second tempo mark in one measure, and a rehearsal letter over the last note of a measure, stay where the score has them.
- A cue taken from a tremolo between two notes is written as one.
- A licence line such as "OpenScore (CC0)" is not printed as a subtitle.

Known: Sibelius does not export the slurs of the second staff of such a pair. The questions say where.

## 2026-12-31.2

After a stress test with four more scores (two symphony movements from MuseScore, a cantata movement and a string quartet from Finale; every part of all four).

- **Letter paper**: cue labels and "G.P." came out in the sizes for 10 x 13 in since 2026-12-31. They have their own sizes again.
- **No part is left unmade because of a long rest.** Eight of the 58 parts were: a dynamic in the middle of a rest, a general pause of one measure next to another measure of rest, or a last measure with a gap in it. All three are dealt with. If MuseScore ends a rest for some other reason, the part is made all the same, with that rest printed in two, and the review says where.
- **Long titles**: one that is wider than the page is broken into lines. One that reaches the name of the instrument moves down under it.
- A subtitle with "by" in it ("after a poem by ...") was printed over the composer's name.
- "B♭ Clarinet" is printed with a flat sign, as in the score, not as "Bb Clarinet".
- The questions name staves without a single note, lines of the title that were set as staff text, and a score without a title.

## 2026-12-31

The parts come out the same as with 2026-12-30.3. `make_part.py` is two files now (`part_from_score.py` is new), because the Claude directory lets no file over 256 KB pass without a person.

## 2026-12-30.3

First public version.
