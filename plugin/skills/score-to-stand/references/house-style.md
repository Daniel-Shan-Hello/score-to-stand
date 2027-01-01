# Part-making house style (Daniel Shan)

First renderer: MuseScore. Input: full-score MusicXML, and the score PDF where there is one.

This is the house style of one composer, taken from what he said and from the parts he made by hand in Finale. Another composer answers the questions of the survey (`SKILL.md`, step 3) and changes what is different in his or her parts.

**What to read.** The scripts apply nearly all of these rules; you need them to answer questions, to judge a page and to know what is his word and what is not.

- Before the first part of a piece: this page, 5 (its table and the list "Placement"), 6, 7.1 to 7.3, 9, 10 and 11.
- When a page looks wrong, or the composer wants something laid out otherwise: 1 to 4, 5.1 to 5.3, 8.
- When the score has it: 7.4 (percussion, harp, keyboard, TAB), 13 (a string section on several staves), 12 (repeats, voices, jazz, movements).

Every rule carries its source:

- **[stated]** The composer said it.
- **[measured]** Found in all or nearly all of his hand-made parts. Not confirmed by him one by one.
- **[default]** Neither stated nor measurable. A proposed value until the composer decides. Do not take it for his word: when a piece raises one, ask.

Sizes are in points and distances in inches, both on the real 10 x 13 in page. Distances between a mark and its staff are in staff spaces (one staff space is 1.81 mm, a quarter of the staff height).

## 1. Page

| Item | Rule | Source |
|---|---|---|
| Paper | 10 x 13 in, portrait | stated |
| Letter version | A layout of its own, with the staff of 7.2 mm: section 1.1. For whoever wants to save paper there is a second way, the 10 x 13 page printed smaller, with a staff of 6.1 mm | stated |
| Left and right margins | 0.5 in. Staves run from 0.5 in to 9.5 in | measured |
| First system indent | 0.5 in (staff starts at 1.0 in) | measured |
| Staff height | 7.2 mm (staff space 1.81 mm). In Finale this is the 24 pt Maestro staff reduced to 85% | measured |
| Systems per page | 7. A crowded page gets 6 (section 8) | stated |
| Systems per page, two-staff part | 5 | stated |
| Two-staff part, distances | 8 staff spaces between the two staves of a system (bottom line to top line). Between systems 15 on a full first page, 17 to 20 on a later one; the pipeline allows 14 to 22 | measured |
| Last page | Left as a partial page. Systems are not stretched to fill it | measured |
| Top staff line of the first system | Page 1: 2.1 to 2.5 in below the top edge. Later pages: 0.8 to 1.6 in | measured |
| Lowest staff line | No closer than 0.8 in to the bottom edge | measured |
| Distance between systems | Bottom line to next top line: about 1.1 to 1.4 in on a 7-system page, up to about 2.0 in on looser pages | measured |
| Collisions | None, anywhere | stated |

### 1.1 Letter (8.5 x 11 in)

Asked in Q1 (`paper` in the piece file; `scripts/paper.py`). 10 x 13 in is what a part gets when nothing is said.

- **`"letter"`, the one to propose** [stated]: laid out for the page, not made smaller. The staff keeps its 7.2 mm and the margins their 0.5 in; a line holds fewer measures, and a part has as many pages as on 10 x 13 or one or two more. The text is smaller, by the numbers of a hand-made part on Letter: [measured]

| | 10 x 13 in | Letter |
|---|---|---|
| Title, subtitle | 36, 24 | 24, 18 |
| Part name, composer | 18 | 13 (his 12) |
| Tempo marks | 15.4 | 12 |
| Tempo changes, expression, techniques | 12.8 | 10.2 |
| Cue labels, percussion names, footnotes | 14 | 12 |
| Rehearsal letters | 14 | 11.6 (his 12) |
| Header and page number | 12 | 11.5 (his 12) |
| Measure and tuplet numbers | 8.5 | 8.5 |
| Systems on a page, two staves | 7, 5 | 7, 4 [default] |
| Least distance between systems | 18 staff spaces | 14 |

  The scripts tell texts from each other by their size, so three sizes differ a little from his. Distances between a mark and its staff, and the limit for a crowded page, are the same as on 10 x 13. [default]
- **`"letter-small"`, to save paper** [stated]: the finished 10 x 13 page as a whole at 11/13. Nothing moves; the staff is 6.1 mm, under the usual minimum of 7 mm for parts. Only the PDF is made smaller.
- A4 and other sizes are not made.

## 2. Fonts

- Text: Times New Roman. [measured]
- Music: Maestro, with Maestro Percussion for percussion noteheads. [measured] MuseScore 4 ships a Finale Maestro music font, which the parts use.

## 3. Page 1 title block

| Element | Size | Style | Position | Source |
|---|---|---|---|---|
| Instrument name | 18 | regular | Top left. The top-left corner of the text box is the same distance from the left edge and the top edge of the paper | stated |
| Instrument name, distance | | | 0.5 in from both edges. Measured values range from 0.3 to 0.6 in | default |
| Title | 36 | regular | Centered. Top of text 0.3 to 0.65 in below the top edge in the hand-made parts; 0.4 in as the default | size stated, position measured |
| Subtitle | 24 | regular | Centered, directly under the title | size stated, position measured |
| Movement heading ("I") | 24 | regular | Centered, under the subtitle and clear of it: an empty line of 14 pt between the two. Only when the score has one | size default; "a little lower, further from the subtitle" stated; the 14 pt are the default chosen |
| Composer | 18 | regular | Right-aligned to the right margin (9.5 in), a little below the subtitle line | size stated, position measured |
| A long instrument name | 18 | regular | Where the name ends less than 18 pt from the title, it moves toward the upper left corner until the two are 18 pt apart, at most 14 pt to the left and 8 pt up. Nothing under the title block moves. Where the title is so long that the two would still come nearer than 6 pt, the name goes 14 pt to the left and 14 pt up, into the corner, and the title moves down with all that stands under it until it is clear of the name. [default] This is for the name; the list of a percussionist's instruments under it stands lower than the title and may end close to it | "a little to the upper left" stated, Dec 23; the numbers are defaults; the list measured: in one hand-made part its longest line ends 6.6 pt before the title |
| Percussion instrument list | 14 | regular | Under the instrument name, which then ends with a colon: "Percussion 1:" followed by the instruments of that player, separated by commas | measured |

The first tempo mark sits above the first system, starting just right of the clef.

What the title block says is read from the first page of the score and can be set in the piece file (`title_block`): an export can give the movement number as its title and the real title as a text without a type, so the survey asks whether what it found is right (Q1). A line that says the title a second time, with another apostrophe for one, is not printed.

A title or subtitle wider than the space between the margins is broken into lines of about one length, and what stands under it goes down by as much. [default]

## 4. Later pages

- Header: instrument name only. No title, no composer. [stated]
- Instrument name on later pages: top center, 12 pt. [stated]
- It must not be mistaken for a cue label, which is also an instrument name in regular type and can sit just under it above the first system. [stated] The name is italic (cue labels stay regular), and the header line is 0.1 in higher than the top margin. [stated: chosen from four renderings]
- Page number: from page 2. Even pages top left, aligned to the left margin; odd pages top right, aligned to the right margin. [measured] It shares the header line with the instrument name: the top of the digits is 0.25 in below the top edge.
- Page number size: 12 pt. [measured, majority]

## 5. Text on the music

The composer sets these sizes in Finale, which reduces text attached to the staff along with the staff (85%); cue labels and the title block are not reduced. **The parts use the size on the page.** [stated]

| Text | Size set | Size on the page | Style | Source |
|---|---|---|---|---|
| Tempo marks (Allegro vivace..., Meno mosso, Tempo I, Cadenza...) | 18 | 15.4 | bold | size stated, bold measured |
| Metronome mark | 18 | 15.4 | note symbol, then "= 138" in regular weight | measured |
| Metronome mark in square brackets | | | not printed: an editor's or a transcriber's mark, not the score's | stated, for a transcription whose printed edition has none; `metronome_in_brackets` can keep them |
| Tempo changes and expression (rit., molto rit., a tempo, espressivo, poco a poco accelerando, Tacet al fine, senza Ped.) | 15 | 12.8 | italic | size stated, italic measured |
| Playing techniques (pizz., arco, Div., Unis., gliss.) | 15 | 12.8 | regular | size stated, regular measured |
| Rehearsal letters | 14 | 14.0 | bold, in a square box | "a little larger" than the 12.0 of the hand-made parts stated; 14 is the default chosen |
| Measure numbers | 10 | 8.5 | italic | measured |
| Tuplet numbers | 10 | 8.5 | bold italic; 70% of that in cues | measured |
| Cue labels | 14 | 14.0 | regular | stated |
| Percussion instrument names and "to ..." warnings | 14 | 14.0 | regular | measured |
| Footnotes | 14 | 14.0 | regular, at the bottom of the page, marked with an asterisk | measured |

Placement, marks at the staff:

- Rehearsal letter: above the staff at its barline. When it starts a system it sits at the far left, above the clef. [measured]
- Measure number: at the start of every system, above the clef. Omitted on the first system and on a system that starts with a rehearsal letter. [measured]
- Key change: double barline before it, and a courtesy key signature at the end of the previous system when the change falls on a system break. [measured]
- Key signatures: a part has those of the score file, also where a printed edition gives trumpets and timpani none. [stated] Only where the composer asks for it is a pitched part printed without them (`"key_signature": false`); every accidental is then written at the note.
- A clef that is already in force is not printed again. [default]
- Nothing on the page runs into anything else. Where it would, the music there gets a little more room. ["no collisions" stated; the room is a default]

Words and dynamics:

- A word that the score sets before a dynamic ("subito mp", "sempre f") stays before it: the dynamic at its note, the word to its left. ["subito mp", not "mp subito": stated] Where the word would reach back over the barline or into a mark before it, the two move right. [measured] In the first measure of a system the word starts after the clef and key signature. [stated] Where a slur that rises from the lower staff would run between the word and the dynamic, the notes of that measure start later, so that both stand before the slur. [stated]
- A word that tells of character beside a dynamic follows it on its line ("mf gracieux"), whichever of the two a file writes first. [default] An instruction for the instrument (muted, open, solo, pizz.) stands above the staff. [default] Its type is the score's: upright in one place and italic in another, if the score has it so. [stated]
- A word right after a dynamic ("f senza Ped.") stands on the line of the dynamic. Where a hairpin begins under the word, the word stands over that line, close to the staff. [measured in two places; as a rule, a default] A word that ends just where a dynamic begins ("div. ff") moves a little to the left and stands on the same line. [default]
- **A dynamic in square brackets** ("[mp]") loses the brackets. Beside a dynamic without brackets it says what an editor would play instead: the part has the one of the source. [stated; asked in every new score] An instruction in brackets ("[arco]") loses them too. [stated] A sentence of an editor and a tempo mark in brackets keep them. [default]
- **The sign of a footnote** ("*)") is not printed where the score file has no footnote that begins with it. [stated]
- Two dynamics of one measure keep a little white between them, so that "p" and "mf" on one held note do not read as one mark. [default]
- A word, or a dynamic in a measure that is played, that the score attaches after the last note of a measure stands at the start of the next measure: on the page it stands before the barline, for the downbeat after it. [stated] A dynamic in the last measure of a rest goes to the first note of the entrance after it. One in the middle of a longer rest goes there as well if that measure has no dynamic of its own; if it has one, or the mark is an accent (sf), it is left out and the review names it as a possible slip. One in the first measure of a rest stays: a hairpin may lead there. [default]
- Bold words are text of the tempo, for every part, only where the score says so; bold words of one staff are that staff's alone. [default]
- Two tempo marks of neighbouring measures do not read as one sentence: the second begins at its own barline after its rehearsal letter, and the measure before it gets the room that takes. [stated for one place; as a rule, a default]

Lines:

- **A dynamic inside a hairpin** (one crescendo from an "sf" to an "ff" with another "sf" in the middle) stands on the line of the hairpin and cuts it: the hairpin stops before the letters and goes on after them. [stated] Each piece is at least 3 staff spaces long. Only where one would still be shorter than 2, the hairpin stands a line lower. [default]
- "cresc." and "dim." with a line after them are the word in italic and a dashed line, on the line of the dynamics; after a dynamic on the same note they follow it on its baseline ("p cresc. - - -"). [stated]
- These dashes, and hairpins, end at the player's last note before a rest of two measures or more, or before a cue, and before a dynamic that sets a new level (p, f; not an accent like sf); one that would begin over a rest is not printed. A line with no end of its own ends at the next dynamic, at the next line of its kind, or where the playing ends; an end with no line is left out. [default]
- A line of the tempo ("rit." and its dashes) is as long as the score has it and stands on the line of the tempo marks, its word in their type; a dynamic does not end it. It runs on over the player's rests and cues: who counts wants to know how long the change lasts. Where it begins inside a multi-measure rest, the word stands over the rest at the place of its measure (the fourth measure of five: a little past the middle), not over its beginning, and the rest is not divided for it; where the rest has no room for the dashes too, "rit." stands alone. [default; a second composer asked for the line]
- **A tie does not run through a note of another voice** of its staff: the whole tie moves away from the notes. [no collision: stated; that the whole tie moves: measured]
- The same slur twice over the same notes is one slur. Slurs between chords stay as they are. [default]

### 5.1 Distance from the staff

From the baseline of the mark to the nearest staff line, when nothing is in the way; a mark moves farther out when notes, stems or beams reach into its place.

| Mark | Distance | Source |
|---|---|---|
| Dynamics | baseline 3.5 staff spaces below the bottom line | "a bit lower" than MuseScore's own stated; the number is a default, from the hand-made parts (medians 3.3 to 3.9) |
| Hairpins | on the line of the dynamics, opening around the middle of the dynamic letters; one that follows a dynamic starts half a staff space after it where there would be no white between them | default |
| Length of a hairpin | not shorter than 4 staff spaces, also the piece of one that a system break cuts in two: the measure gets room | that there is a limit is stated; the number is measured (the shortest of 106: 4.1) |
| A hairpin inside a held note | one that stands wholly in the second half of a held note, with nothing else in the staff to show the beat, begins at the middle of the note | stated |
| Cue label below the staff | baseline 4.5 staff spaces below the bottom line, and at least 1 staff space clear of the cue notes | "farther from the system" stated; the numbers are defaults, from the hand-made parts |
| Cue label above the staff | baseline 2 staff spaces above the top line, and at least 1 staff space clear of the cue notes | default |

### 5.2 One line per kind of mark within a system

Within one system, marks of the same kind share one horizontal line: dynamics with dynamics, cue labels with cue labels, and so on, also over the first system of a percussion part. [stated] (The hand-made parts are not strict about it: the typical difference is 0.2 to 0.5 staff spaces. [measured])

- The kinds are: dynamics together with hairpins; cue labels; tempo changes and expression (italic); tempo marks; rehearsal letters; playing techniques. Marks above the staff and marks below it are lined up separately. [default]
- The line is that of the mark that has to sit farthest from the staff; nothing moves toward the notes. A mark that would have to move more than 4 staff spaces is left where it is. [default]
- Two texts of one kind that would run into each other stay on one line: the second starts after the end of the first, 1.5 staff spaces on, as long as it still starts inside its own measure and ends inside the system. [measured; the limits are defaults]
- Where there is no room for that, the second text is dropped. [stated, as the composer's own way out] The scripts do not drop text by themselves: they leave it on a second line and report it. Leaving a text out of a part that rests there is a judgment (the place is crowded, the text says nearly the same as the one before it, it is addressed to the instruments that are playing [stated]): the AI proposes it, the composer confirms (`text_remove`; `cue-decisions.md` 7).

### 5.3 Tempo marks and rehearsal letters

- Heights when nothing is in the way, baseline above the top staff line: rehearsal letters 3.8 staff spaces; tempo changes, expression and techniques 3.0; tempo marks 4.5. ["a bit farther" than MuseScore's own stated; the numbers are the measured ones] A text that announces a cadenza counts as a tempo mark.
- A letter at the same barline as a tempo mark stands to the left of it, on one baseline: "E Meno mosso". [stated] Whichever of the two would stand lower goes up to the other, and the other letters of the system are lined up with that letter; a letter that something else holds higher does not lift it. [default] The tempo mark begins one staff space after the frame of the letter. [stated]
- Where a tempo mark runs over the letter of a later measure, the letter stays by the staff at its barline and the tempo mark goes above it. [measured] Its baseline is then 4.2 staff spaces above the letter's. [default] The other letters of that system stay by the staff. [default]
- **At the start of a system** a rehearsal letter stands at the left end of the staff, over the clef, its frame half a staff space left of the staff's end, and a tempo mark of that measure begins three staff spaces after the frame. [stated] A tempo mark that begins a system without a letter begins over the clef, 3.25 staff spaces right of the staff's left end. [stated: "a little further left"; the number measured] An expression text under it stays at its beat.
- A rehearsal letter that has room neither at its own height nor under the tempo mark that reaches it starts a new system. Two tempo marks are never stacked: where one reaches the next, the later one starts a new system. [default]
- A letter over a rhythm cue on the one line of a percussion staff can stand by the staff, under the words of a tempo mark. [measured; stated: a rest stretched wide to keep the two apart "is ugly"]
- Italic text under bold text that is set like a tempo mark ("Tacet al fine" under the cadenza text) stands by the staff, the bold text 3.1 staff spaces higher. [measured]
- A text that starts right after a rehearsal letter at the same height ("arco" at a letter) keeps one staff space clear of the letter's frame. [default]

## 6. Multi-measure rests

- Two or more measures of rest are combined into one multi-measure rest. [stated] A single measure of rest is an ordinary whole rest with no cue. [measured] (For the single measure of rest that opens a piece, see 7.1.)
- A multi-measure rest is broken at these marks and nowhere else: [the first three stated, the rest measured, unless marked]
  - a rehearsal letter
  - a key signature change, in a part that shows key signatures (unpitched percussion runs straight through), and not inside a solo cadenza
  - a time signature change: a part that rests through a run of changing meters prints one bar rest per meter, each with its time signature [stated]
  - a measure longer or shorter than its time signature, and the measure after it, and a double or final barline the part keeps
  - a segno, a coda sign, "To Coda" or "D.S. al Coda" [default]
  - a tempo mark, "a tempo", system text such as "Cadenza"
  - a repeat barline, and the bracket of a first or second ending [stated; the endings have not come up]
  - a general pause
- A key change inside a solo cadenza does not break the rest of a part that rests through the cadenza: the new key signature is written where the rest begins, with a double barline before it. [stated] A cadenza is what the score announces with the word "Cadenza", up to the next tempo mark or rehearsal letter. A part that plays or has a cue at the key change keeps the signature where the score has it.
- A measure of rest over which the score gives this part a fermata is a bar rest by itself, with the fermata over it, in the middle of the measure, also where the score writes it over a rest at the start of a long measure in which another instrument plays a cadenza. [stated] Such a measure has the length of the time signature in every part that rests in it or plays only at its start; it is not drawn as wide as the cadenza. [stated for two parts; as a rule, a default] A fermata that only another staff has is not printed in the part and breaks nothing. [measured]
- A general pause, one or more measures in which nobody plays, is marked "G.P." in every part, bold and upright, once, over its first measure, on the line of the tempo marks. It is a rest of its own. [stated] The survey proposes every stretch inside a piece in which no staff has a note (`general_pauses`).
- "rit." and "molto rit." do not break it. [stated] The text is printed above the rest, toward the place of its own measure: the text of measure k of an n-measure rest starts (k - 1)/n of the way across. [measured; the formula is a default] One text over one rest: where a second text falls inside the same rest, the rest ends before it. [default]
- Shape: thick horizontal bar with the count above it in the music font. [measured]
- A clef change inside a rest is printed where the part plays again, at the start of that measure; one in the first measure of a rest stays there. [default]
- A part that is finished before the end is marked "Tacet al fine" (section 9) and its remaining rests are still divided at rehearsal letters. [measured]

## 7. Cues

How the AI judges a cue, passage by passage, is in `cue-decisions.md`. These are the rules the draft is built on.

### 7.1 When

- **The counts in this section are counts of measures of about two seconds.** Where a measure lasts well under a second, two or more written measures are counted as one, in every rule here (`measures_counted_as_one`, decided for the piece). [stated for one piece] One count is not stretched with it: **a part never rests more than twelve written measures without a cue**: a long count of fast measures is easily miscounted. [stated]
- A rest of exactly two measures gets no cue. A rest of more than two measures gets a cue before the entrance. [stated]
- The first entrance of the piece is the exception: a part that does not play from the first measure gets a cue before it comes in, also after one or two measures of rest. The cue is the last measure before the entrance. [stated]
- The cue covers the last one or two measures before the entrance, depending on the tempo and on how recognizable the line is. [stated] It is decided case by case (`cue-decisions.md` 1). The draft: one measure after three or four measures, two after five or more, counted from the last thing the player had, playing or an earlier cue in the same rest. [stated: an earlier cue starts the count again; the numbers are measured, right in 36 of 52 cues]
- The line comes before the length: a cue stays with one instrument, and is two measures only where that instrument carries both. [stated]
- **Landmark cues**: when a player is silent for about ten measures or more, the rest is broken and a cue is added as a landmark. The count starts again after a fermata or a general pause. [stated; the fermata a default] Landmarks usually sit near a rehearsal letter or a new tempo, at its very start or a few measures in, on the most recognizable melody, and show where that melody begins: not its tail, not a figure (broken chords, an accompaniment), not a short chord that only marks the letter. [stated]
- What calls for a landmark is the time without a cue; the letter is where it goes. A cue at every letter would be too many. [stated] One that the rule adds where the composer would have left the stretch without is welcome. [stated]
- The landmark passages are the same in all parts: a list for the piece (`landmarks`). A part takes one where it would otherwise rest for ten measures or more without a cue, with three measures of rest before it and two after. [default]
- Where the list has nothing within twelve measures, the landmark goes on the first two measures of a rehearsal letter. [stated] Such a cue is not chosen by ear; `review.md` names it.
- **The beginning of the piece is a landmark too.** A part that does not play for a long stretch at the beginning has a cue on the first two measures of the piece, as well as the landmarks further on. [stated] Long means that the rest before the first entrance has a landmark of its own by the rules above. It is left out where fewer than three measures of rest would lie between it and the next cue. It stays with one instrument, and ends after m. 1 where that instrument stops there. [default]
- A long solo cadenza gets no landmark inside it, but its last two measures are cued in every part that plays afterwards. [measured]
- Where the music is not played as it is written (a repeat, endings, "D.S. al Coda"), a cue shows what the player hears before he comes in, in the order it is played. [stated] The cue before a coda that is reached from "To Coda" stands in the measures before "To Coda". No cue runs from a first ending into the second, or across a jump. An entrance that is reached by going back after a rest gets its cue from the measures before the repeat barline or the "D.S.". [default: it follows from the first] The rests are counted as they are written.
- Cues that the score file already holds for its parts can be kept: ask the composer; keeping them is the proposal (`source_cues`). [stated] What is kept is where a part is cued and from which instrument; the cue is written as in 7.3. A staff that has such cues gets no others. [default]

### 7.2 Which line to cue

- The most recognizable line of the whole orchestra, which is not the one with the most notes: a rhythm with a profile and a clear line of pitches, not a run. The part's own instrument family is not preferred as such. [stated]
- A cue starts where its line starts: a first note that only ends the gesture before is left out, and the cue begins with a rest (`leave_out`). [stated] It does not begin or end with a measure in which its line has no notes, and does not begin with a measure that only holds the end of a note from before; a measure of rest inside a cue stays where it is part of the figure. [default]
- One cue line per passage, shared by all parts, with few exceptions. Always a principal player or the soloist. [measured]
- A piano cue is reduced to a single line. When the line is the left hand, the label says so. [measured]

### 7.3 How it is written

- Cue notes are 70% of normal size. [stated] Cue stems point the opposite way from normal: [stated] the whole cue takes one direction, up in the upper half of the staff, down in the lower half. [measured]
- Each cue measure also carries a whole rest in a second voice, full size, at a moderate distance from the cue notes, [stated] on the side away from the cue. [measured]
- Pitch and spelling: note for note from the source, at the pitch the part would read (a cue in a Horn in F part is written in F), as the score spells it, [stated] moved by whole octaves. No clef change for a cue and no 8va marking. [measured]
- Octave: the cue sits off the middle of the staff, so that with its turned stems it is not taken for notes to play: all its notes above the third line or all below it; better still, all above the fourth line or all below the second. The compass of a line sometimes decides otherwise. [stated] In this order: within two ledger lines below and four above the staff; on the side of the staff where the line sounds; not across the middle line; no more than three ledger lines above; clear of the middle; nearest to the sounding octave; in the clef the staff has where the cue begins. Two cue passages of one line that follow each other get one octave. [default]
- Content: pitches, rhythm, ties, tuplets and accidentals only. No dynamics, no articulations, no slurs. [measured] A tie out of the last cue note, or into the first, is not printed. [default]
- Label: the abbreviated instrument name, 14 pt, at the first cue note, below the staff; the look of the page may ask for the other side in a single place (`label_side` in `adjust`). [stated] It names the staff of the score the notes come from, [stated] as the score abbreviates it, with what the composer changes in the survey (Q1). A cue from another percussion player is labelled with the instrument. When a cue continues after a page turn, the label is repeated in parentheses: "(Pno.)". [measured]

### 7.4 Special staves

Unpitched percussion:

- One line with a percussion clef; a pitched instrument inside the part (a vibraphone) on five lines with a treble clef and its key signature, the line running on as the middle line of the five. [measured] No key signature on the one line, and no cancelling naturals on it after a pitched section. [stated] A key change does not end a multi-measure rest and has no double barline. [measured]
- The list of instruments under the name is broken where the title beside it begins, between two names. [default]
- The notes stand on the line. An instrument can be given a place of its own (`positions`), a triangle three steps above the line for one (one and a half staff spaces). A note keeps the head the score gives it. [measured] A rest of a second voice that only repeats a rest of the first is not printed. [measured]
- A cue is the rhythm of the cued line on the line of the staff, stems up, the bar rest under the line, the label below; so is the cue of another percussion instrument, where a roll keeps its trill sign and wavy line. [measured; stated]
- A cue that leads straight into an entrance on a pitched instrument is written with its pitches, on five lines with a treble clef. [stated] In a part that stays unpitched a cue can be written so too when its figure is known by its shape (`adjust`, `"pitched": true`). [measured: one cue]

Two staves (harp, keyboard):

- The cue goes on the staff that reads the clef of the cued instrument; where no staff has that clef, on the one where it needs the smaller move by octaves. A line in bass clef that lies two or more ledger lines above its staff goes on the upper staff. [default] The other staff has an ordinary whole rest. The label stands between the two staves. A multi-measure rest has its number over each of the two. [measured]
- Dynamics and hairpins stand between the staves, also where the score file hangs them on the lower staff; one that the score prints above the upper staff stays there. [measured] A dynamic stands to the left of a bracket or an arpeggio line that runs through both staves, [stated] of a stem through both staves, and of an accidental under the upper staff; where such a line stands at the start of a measure, the notes start later. [measured]
- **A soloist's part**: the soloist's own staves, with cues where it rests by the same rules as every part. Five systems on every page but the last (`full_pages` names the part). Where the soloist has no rest long enough to turn, the page turns at the best place there is, and `review.md` names it; that is acceptable for a soloist (tablet, page turner, pedal). [stated]

**A TAB staff under a five-line staff** shows the fret numbers only: no stems, no beams, no rests. A part that has a TAB staff alone keeps its stems. [stated: as is usual in print]

## 8. System and page breaks

- Systems start at a rehearsal letter, tempo mark or key change where that is possible. A third to a half of all systems do. [measured]
- **Page turns.** The last measures of the last system of a page should be a multi-measure rest. How many turns a part needs depends on its length, because two pages lie open side by side: [stated]
  - one or two pages: none;
  - three pages: one, at the end of page 1 or at the end of page 2;
  - four pages or more: one every two pages.
- **After the odd pages or after the even ones** is decided for each part by itself, by where the music gives the player more time. [stated] After the odd pages, page 1 stands alone and 2-3, 4-5 lie open; after the even ones, 1-2 and 3-4. A part of three pages or more that turns after its even pages gets **a cover page** in front: title, subtitle, composer and the part's name. [stated] With it the pages lie the same way printed on both sides of the paper, on one side, or bound, and nobody has to be asked how the parts will be printed. A part of one or two pages gets none. [stated] The first page of music stays page 1; in a part with a cover the page numbers change corners, so that they stand at the outer edge. [default]
- What counts as a turn: three measures and five seconds without playing around the page end, at the bottom of the page or the top of the next. That is a guide, not a rule: some pieces leave two measures and the page has to be turned there. [stated] The plan rates a turn by its time, and a rest inside the last measure before the turn, or the first one after it, counts. [default] `review.md` lists every turn under five seconds.
- **A page may end early for a turn**, with six systems, five or fewer (three at the least), but only where that gives a better turn: a page with its turn in place must still look good and natural, and fewer systems are the last choice. [stated; the least number is a default] The systems of a page that ends early are spread down to its foot, so that it ends where the page beside it ends; where that would set them farther apart than about 1.4 times the usual limit (four systems of seven and fewer), they keep their distance and the foot stays white. The last page is never spread: white there means that the music is over. [default; the composer found both ways good and left it to the player's view]
- A cue is read, not turned through: the turn falls in the rests before a cue, and the cue begins the next page. [default]
- A cue passage stays on one system, except where a rehearsal letter or tempo mark inside it starts the next system. [measured]
- A trill or roll held over a barline, and the two notes of a glissando, stay on one system where the page allows it [stated for the glissando]; a system rather ends at a barline that no note is tied over. `review.md` names a glissando or trill that is cut all the same. [default]
- **A crowded page gets one system fewer**: six in place of seven. [stated] Crowded is measured on the printed page: two systems of a page with the full number come nearer than 3.25 staff spaces where they are closest, each counted with everything that belongs to it (labels, dynamics, tempo marks). [stated: shown pairs of systems in order of their distance, he called one 3.0 apart crowded and one 3.5 apart not too crowded] The page stays at seven where every other plan is worse (a last page with a single system, a turn without rest). `review.md` says which pages were changed and which stayed crowded. A part on two staves, and one whose pages are asked to be full, are named and not changed. [default]
- **A last page with one or two systems is filled up from the first page**: 6, 7 and 3 systems in place of 7, 7 and 2, because page 1 holds the title and looks full with fewer. [stated] A page turn is not given up for it, only a little of one that has time to spare. [stated] Where page 1 needs its seven systems for the turn after it, or has six already, the system comes from a later page (7, 6, 3; 6, 6, 3). Three systems on the last page are enough. [default]
- All breaks of a part are planned together (`scripts/plan_layout.py`): every way of dividing the part costs something, and the cheapest plan is rendered. Two things weigh most: a page end that needs a turn and has no rest at all, and a last page with a single system. The weights are at the top of the script. [default]
- A rest is made wider where the text over it needs the room. [measured; default] Italic text or a cue label in the last measure of a system that would stick out past the right margin by a little is moved left until it ends on the margin; a tempo mark that sticks out starts a new system. [default]
- The room between the systems of a page. In the hand-made parts there is more room where more is printed between two staves, so that the page looks even. [stated] MuseScore makes the distances equal; `balance` moves the systems toward the same clear height between them. It is set part by part, and its strength is confirmed. [stated]
- **Several movements** are made movement by movement, each with its own page 1. Movements that run on without a break (attacca) belong in one part, so that the player does not change booklets in the middle of the music; that part is not built yet. [stated]

## 9. Content that exists only in the parts

The score MusicXML does not contain these. The pipeline has to create them.

Added for the player:

- **Percussion**: under the part name, which then ends with a colon, the list of the player's instruments. The instrument is named over each entrance, also when it is the same as before. After the last note on one instrument, "to ..." names the next one at the first measure of rest, when more than two measures lie between the two. [measured] In "to ...", "Snare Drum with Sticks" becomes "Snare Drum (Sticks)". [measured] In a measure that begins with a rehearsal letter the name stands right after the letter, on its line: "[B] Slapstick", "[K] to Triangle". [stated] Words over a rest that name another instrument tell the player what to have ready; where he really plays it, it belongs in the list and in the names over the entrances. [stated] Which name stands where is in the piece file (`percussion`, `instruments`) and is confirmed for the piece.
- **A footnote** for a special technique, marked with an asterisk at the spot ("* Snare Drum with Brushes"), stands at the foot of the page that holds the spot; a later page repeats the mark with a short note ("* as at m. 20"). [measured] The piece file says which measure of which part it belongs to (`footnotes`).
- **Harp**: a pedal diagram at the start, between the staves, under the first measure: every pedal where its string is first played, natural for a string that is never played. [stated: the rule is right] The composer confirms it for the piece (`harp_pedals`).
- **A part that has finished**: "Tacet al fine", italic, over the rest that begins after its last note, where a part rests through its last ten measures or more and that rest is divided by a letter, a tempo mark or a key change; no cues in that rest (`tacet`). [stated: the rule is right]
- **Rehearsal letters for a score that has none, or few**: the places where the score has letters stay, and more are added by the form of the piece, where a section begins, at a tutti entrance the ear cannot miss, and at a return of the first tempo. [stated] For a movement of 502 short measures he took 15. They run from A in order, so a letter of the score can change its name. [default] He decides where they go (`rehearsal_marks`).
- **Names of the parts**: the instrument, the player's number, and the key of a transposing instrument after "in" ("Horn 1 in F"). [measured] The timpani part is called "Timpani", without the pitches of the drums. [stated]

What the score says, for the right player:

- **Players who share a staff**: each player gets an own part. Of a two-note chord, the upper note goes to the first player. A single note marked "a2" goes to both; one marked "1." or "2." goes to that player only, and the other rests. The marks themselves are removed. [measured in one part] The rest is [default] unless marked:
  - Where the staff is written in two voices, the first voice is the upper player. Where the two voices come together on one stem, each player has his note of the chord, and a rest of his voice that the score hides is printed in his part. [measured: in two scores by other hands]
  - A measure in which only the other player plays is a bar rest. A single line that follows a divided passage with no new mark continues under the last mark, and the measure is reported.
  - Dynamics and hairpins are given out as well. One above the staff is the upper player's alone; [stated] of two above and below at one moment, the lower is the lower player's. A hairpin under which a player has no note is not his, nor is a dynamic in his rest that another one replaces before he plays again. All others are for both. The review names the measures where a mark was left out.
  - Every dynamic and every end of a hairpin stands at the moment the score has it. Two exceptions, both where the mark stands in his rest while the other player has a note: a dynamic goes to his next note of the measure, and a hairpin begins at his next note and ends with his last one.
  - In a measure a player rests through, the words under the staff go with the other player's dynamics; the review names them. Words above the staff stay.
  - A slur belongs to the chord, so the note a player keeps carries it. A slur whose other end lies in the other player's line is taken out and named: a part must not show a slur the score does not have. [stated]
- **System text meant for the rest of the orchestra**: "Cadenza, l'istesso tempo" becomes "Cadenza (Solo Pno.), l'istesso tempo" in the parts of the orchestra; the part that plays alone keeps the score's words. [stated] What the parts print is asked (Q3; `text_replace` with `except`).
- **A gradual change of tempo** ("rit.", "accel.", "string.") is for every part, in whatever type and on whichever staff the file has it. [default]
- **Style indications**: a word about the character of the music ("eroico") is for all instruments, though the file has it on one staff. A part that rests there has it at its next entrance; one that does not enter before the next tempo mark does not get it. [stated] Which words these are is judged word by word (`cue-decisions.md` 8).
- **Spelling**: the parts print the words of the score as the score spells them, also where a word looks misspelled. A word is changed only where the composer says so (`text_replace`). [stated] Words spread out with spaces to reach over two measures are printed with single spaces. [default]

How it is drawn, where MuseScore or the export would have it otherwise:

- **A slur and the number of a tuplet under it**: the slur arches over the number. [stated] It keeps its ends at its notes; where the number stands right beside one of them, that end goes up a little. [default]
- **A slur over notes beamed across two staves** arches over all of them, clear of the stems, and text goes over the slur. [stated] In a part on two staves a slur also clears a rest of the other voice and a tuplet number between its ends. [default]
- **The bracket of a tuplet** is printed where the score has one and the notes are not held together by a beam. Where a beam holds the group together, the number stands alone. [stated] The number of a tuplet beamed across two staves stands by its beam, between the staves. [default]
- **What the import loses and the part must print**: a courtesy accidental, the accidental over a trill, a wavy glissando line, one head with two stems on a percussion line. ["follow the score" stated] A grace note written after its note (the end of a trill) stands after it, without a slash. [default] Where the score's page does not show such a note, the part does not print it (`grace_after_remove`). [stated for one score] A slur over grace notes alone is not printed under a longer slur; [stated] elsewhere it is drawn from the first of them to the note they lead to. [default]
- **A note the score prints but does not let sound** is printed at full size and stays silent in the MuseScore file. [measured: one note] **Notes for playback only**, without heads beside a real note of another voice, are not printed. A note without a head that stands alone at its moment (the unseen end of a fall) is notation and stays. [measured: in one score]
- **Chords across both staves** (one stem through the two staves) are two chords struck together, one on each staff, with one bracket or one arpeggio line through both. [stated: both mean the same to the player] **A vertical line in front of a chord** is printed as a bracket on the chord, and the review names the measures. [measured]
- **Stems of unpitched percussion on one line**: cues up, played notes down, except where the player has two voices. [stated]
- **Rests that only fill a staff** of a harp or keyboard part while the other hand's voice crosses over to it are not printed. [default]

## 10. What comes from the ensemble

These come from the orchestra the parts were first made for, and from how its composer works, and could change for another ensemble. Check the ensemble's own protocol.

- Parts on 10 x 13 in paper. Letter: section 1.1.
- One part per wind and brass player. String solos printed inside the section part (section 13). [stated]
- **Names come from the score.** The printed name of every part, the label it is cued under and the names of the staves of a section are those of the MusicXML the user brings: nothing is respelt after other pieces. The piece file can change any of them. [stated]
- **Percussion: one part for each player**, not for each staff or instrument. How many players there are, and what each part is called ("Percussion 1", "Percussionist 1" or the names of the instruments), is asked before the parts are made. The instruments are listed under the name. [stated]
- **A file that gives every player a staff and keeps the marks of a shared one**: "à 2", "1º", "2." say nothing on the staff of one player and are not in his part. [stated] A mark with an instruction keeps the instruction ("1. Solo" is "Solo"); one that names another player goes to that player's part, where he enters next. The same instruction twice with nothing to play between is said once; two voices that are the same note for note are one; of the hairpins of both players at one moment, each has his own. [default]

## 11. Checks before a part is done

- No collisions. [stated]
- The part has the same number of measures as the score, and the measure number printed on each system matches the count.
- Every multi-measure rest starts at one of the marks in section 6.
- Every entrance after more than two measures of rest has a cue.
- Every cue matches its source note for note, apart from whole octaves.
- Cue notes are 70%, the rest in a cue measure is full size, and text sizes match section 5.
- Within each system every kind of mark sits on one line (section 5.2), and cue labels and dynamics are at least at their distance from the staff (section 5.1).

All but the first can be checked by script; `scripts/check_part.py` does the note comparisons. Collisions need the rendered page to be looked at.

## 12. Less common notation, and what is open

Answered by the composer on the parts of a test score: [stated]

- A cue from a voice is written without its words. Separate parts for singers are rare (they read a vocal score); where they are made, their cues are chosen like any other part's.
- A part that does not play a pickup prints a rest of the pickup's length (a quarter rest before a 4/4 measure).
- Jazz parts are made either in this house style or in the conventions of the genre (every measure numbered, few cues): the composer's choice for each piece (`conventions`). Only the house style is built.

Still [default]: the marks of the form (segno, coda, "D.S. al Coda") are printed in every part, as a tempo mark is; a change of instrument, bold as it may be, stays with its staff.

Nothing is stated or measured for: first and second endings and repeats beyond section 6, a cue before an entrance that follows a general pause (the pause is not yet counted as something the player has had), mutes, lyrics, a drum kit on five lines, guitar, a percussion part that begins on a pitched instrument, pages of 8 systems, and how the second movement begins inside a part of movements that run on.

## 13. A string section on several staves

One hand-made part of the composer has such a system once (a solo violin over the section); what is measured there is marked so.

- One part for the section: the solo staff and the staves of a divided passage are printed inside it. [stated for solos; default for divided passages] A soloist of the piece is a part of its own.
- The part follows the score: a staff for every staff the score gives the section, in the order of the score. A passage the score divides on two staves stays on two staves: on one staff as two voices it is too hard to read in a part. [stated] Nothing is moved from one staff onto two either. [default]
- A system that shows more than one staff names its staves at its start, one name to the left of each: the labels the staves are cued under, or `staff_labels`. A system that shows the section's own staff alone has no name. [stated] The names are 11.8 pt, upright, each in the middle of its staff; the system stands in from the margin for them (40 pt in the hand-made part, more for a longer name). [measured: one system]
- Each further staff is shown only in the systems where it has notes, through their whole width; the section's own staff is shown in every system. The staves of a system stand 8 staff spaces apart [measured] and are joined by a bracket. [default]
- A multi-measure rest needs every staff of the section to rest. [default]
- A page is counted by the staves its systems show: every further staff takes half a system or more, as much as the marks between the staves need. A system likes to begin where a divided passage begins and to end where it ends. [default]
- The text of each staff is placed by the rules of a part on one staff (section 5), staff by staff. No staff is shown for a mark alone: tempo marks, rehearsal marks and the words of the tempo ("rit.", "a tempo") stand over the top staff a system shows, once; [measured] any other word that the part takes from another staff of the score stands over the section's own staff. [default]
- A cue that leads straight into the entrance of another staff of the section, while the section's own staff goes on resting, is written on the staff that enters. [measured: one case] Every other cue is written on the section's own staff. [default] When another part is cued from a staff of the section, the label is the score's name of that staff.
- Not decided, to ask with a page in front of him: a word at the start of every system that says which staff is which ("Solo", "div."), where the score says it only once; whether a simple divided passage on two staves should be written on one to save room; whether the multi-measure rest of a system that shows two staves is drawn on both.
