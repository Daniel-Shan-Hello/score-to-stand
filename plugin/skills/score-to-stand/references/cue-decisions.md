# Cue decisions

How the AI judges the cues of a piece, in step 2 of `SKILL.md`.

Three hands work on the cues, in this order:

1. **The scripts** draft them by rule, without looking at the music (`plan_rests.py`, `survey_score.py`).
2. **The AI** goes through the draft with the score, measure by measure where it matters, and changes what its judgment changes. That is this document.
3. **The composer** takes the result as it stands, or changes any part of it.

The AI decides, and the composer keeps the last word. So every decision that departs from the draft is written down with its reason, in one line the composer can read in ten seconds and overrule. A decision without a reason is not allowed. Agreeing with the draft needs no record.

Every rule below carries its source, as in `house-style.md`: **[stated]** the composer of this house style said it, **[measured]** found in his hand-made parts, **[default]** neither, a proposal. The examples describe music in general terms; none of them is a place in the piece at hand.

## What a cue is for

A player who has been counting rests looks up and wants to know: where are we? A cue answers that only if the player hears the line without trying and reads it without effort. Both halves count. A line everybody hears but nobody can read on this staff is a bad cue, and so is a neat line nobody hears.

## The order of the decisions

Where two rules pull in different directions, this order decides. [stated]

1. **Where** a cue is needed (section 1.1 for entrances, 1.2 for long rests).
2. **Which line** it shows (section 2). The line is chosen for the passage, before its length.
3. **How long** it is (section 1.1). A cue stays with one instrument: it is two measures only where the chosen instrument carries both, and one measure otherwise. "When unsure: two" decides between one and two only where the chosen instrument carries both.
4. **How it is written** (section 3).

**Before all of this, how measures are counted.** Every number in sections 1.1 and 1.2 is a number of measures of about two seconds. The questions say how long a measure lasts in the piece. Where it is well under a second, the piece file says how many written measures are counted as one (`measures_counted_as_one`; house style 7.1), and then "one or two measures" below reads two or four, "more than two" reads more than four, "ten" reads twenty. This is settled before the draft is made, in the start file, with the composer.

A change in a later step can send you back: a cue that was shortened can open a stretch of ten measures without a cue, which is a question for step 1 again.

## 1. Where a cue goes

### 1.1 Before an entrance

- After a rest of more than two measures, the last one or two measures before the entrance are cued. After exactly two measures of rest, nothing. [stated]
- Before the first entrance of the piece there is always a cue, also after one or two measures of rest, and also where a single measure of rest opens the piece: the last measure before the entrance. [stated] The draft puts it there; which line it shows is decided as for any cue.
- One measure or two is a judgment about the tempo and about how recognizable the line is. [stated] No simple rule predicts it. In the hand-made parts: at a fast tempo (quarter = 138) one measure 17 times and two measures 25 times; at a slow one (quarter = 60) two measures every time; after a short rest (3 to 5 measures) one measure 8 times of 13, after a longer one two measures 29 times of 41. [measured] At a moderate tempo one measure or two are both possible: two are kinder to the player, and one is enough. [stated]

The draft has one measure after three or four measures of rest and two after five or more, counted from the last thing the player had: playing, or an earlier cue in the same rest. [measured: 36 of 52 entrance cues in six parts] For each entrance, read the cued line in the last two measures (`show_passage.py`) and decide:

- **One measure is enough** when the last measure alone cannot be mistaken: the line begins in that measure (on the downbeat or after a rest), it moves, and it runs up to the barline where the player enters.
- **Take two** when the last measure is a held note, a tail of something that began earlier, or nearly empty; when the gesture starts in the measure before (a cue starts where the gesture starts); when the same figure is repeated measure after measure, so that one measure does not say which repetition it is, and the two measures together differ from what came before; or when the rest was long and the tempo is fast.
- **A motif that goes through the orchestra**, a new instrument every measure or every two: the cue is one whole statement, the last one before the entrance (or the one the player takes over), from where it begins. Two measures counted back from the entrance can begin in the middle of a statement and end in the middle of the next, from two instruments. [default]
- **Three** only when a phrase of three measures cannot be cut. It happens once or twice in a part at most. [measured]
- **Two only with one instrument.** If the instrument chosen in section 2 does not carry both measures, the cue is one measure (2.6, and the order above). [stated]
- When unsure, and the chosen instrument carries both: two. They are kinder to the player. [stated]
- **A cue earlier in the same rest starts the count again.** The length answers how long the player has had nothing. After a long rest without any cue, two measures; where a landmark cue stands a few measures before the entrance, one measure is enough, also where the same entrance would get two without that landmark. [stated]
- The players of one shared staff who enter together get the same cue. [default]
- **Repeats, endings, jumps.** A cue shows what the player hears before he comes in, in the order the music is played. [stated] The draft follows the repeats and jumps the file marks (`plan_rests.follow_form`): the cue before a coda stands before "To Coda"; no cue runs from one ending into the next; an entrance reached by going back gets its cue from the measures before the repeat barline or the "D.S.". `review.md` lists what it changed under "repeats and jumps". Check it against the score where the form is written in words only ("D.C. senza rep.", a repeat played three times, a coda without its sign): the draft knows the usual signs and words and takes "D.S." and "D.C." without their repeats.
- **An entrance right after a general pause.** Nothing sounds in the pause, so the cue is the last measures before it: the cue, then the pause as the part prints it, then the entrance. The draft puts the cue on the pause itself; move it (`cues`). [default]

### 1.2 In a long rest

- When a player is silent for about ten measures or more, a cue is added as a landmark, near a rehearsal letter: at the very start of the letter, or a few measures in, on the most recognizable melody. [stated]
- **The landmark passages belong to the piece, not to the part.** The same passages serve every part that rests through them, as the cue lines do. [measured]
- A part takes a landmark only where it would otherwise rest for ten measures or more without a cue, and never more than twelve written measures where measures are counted two or more as one [stated]; the count starts again after a fermata or a general pause [default]. It takes the last passage of the list that keeps the stretch before it under ten measures, or else the first one there is if it comes within twelve measures. Where the list has nothing within twelve measures, the landmark goes on the first two measures of the last rehearsal letter that keeps the stretch under ten measures [stated: sixteen measures of rest that run through a letter get a cue at the beginning of the letter, and a cue that a count had put one measure after a letter belongs on the letter's first two measures]; where there is no such letter, on the first passage of the list further on, or else where the count runs out (a rehearsal letter that would stand inside such a cue takes it). Three measures of rest must lie before the landmark and two after it, before the part plays or its entrance cue begins (with two measures counted as one: six and four, or three and two where those do not fit). A stretch of ten to twelve measures in which neither a passage of the list nor the count fits keeps no landmark. [default; measured against seven hand-made parts before the letters were added: the rule puts 27 of their 28 landmark cues in place and 4 where they have none. Measured again with the letters, against the cue lists the piece file of that piece gives for eleven parts (hand-made parts and parts settled with the composer): 40 of their 44 landmark cues get a landmark and 9 landmarks stand where they have none; without the letters 36 of 44, and 9]
- A landmark that this rule gives a part is welcome also where the composer, writing the part by hand, would have left the stretch without one (he has left 11 and 13 measures so): the player is only better off with it. It is not a mistake to take out. [stated]
- A landmark cue is two measures. One measure where only one measure has anything to show. Three where a phrase of three measures cannot be cut. [measured]
- A solo cadenza gets no landmark inside it. Its last two measures are a landmark for every part that plays again afterwards. [measured]
- **The beginning of the piece is a landmark for a part that begins with a long rest**: its first two measures are cued, as well as the landmarks further on. [stated] The scripts add it by themselves where the opening rest is long enough to have a landmark of its own (`house-style.md` 7.1; an opening rest too short to hold a landmark, ten to about thirteen measures before the cue of the first entrance, has none); in the questions it reads "1-2 (the beginning)". To give it another length, put a passage that starts in m. 1 into `landmarks`. The cue takes the line the piece file has for m. 1 and stays with it; if another instrument is the one a player would know the beginning by, say so in `cue_lines` for mm. 1-2 (with `parts` if it is meant for some parts only). [default]

So the judgment is about the list, once for the piece. Which part takes which landmark then follows from the rule.

The draft list has a passage on every rehearsal letter, every new tempo and every key change, two measures from the mark. For each passage of the draft, read the score from three measures before to four after (`show_passage.py`) and decide:

- **Keep it** if it stands on something a player notices without counting: a new theme, the entrance of a section or of the soloist, a tutti chord that begins something, a change of texture, a new tempo. A short chord of the orchestra that only marks the letter, after which the soloist runs on over an accompaniment, is not such a chord: move the landmark to the next entrance with a tune, within four measures. [stated]
- **Move it** to the nearest such event within four measures if the mark itself has nothing (the texture simply goes on, or only a figure runs). Example: at a rehearsal letter the orchestra plays one short chord, then the soloist runs on over broken chords in the left hand and pizzicato basses, and a few measures later the upper strings enter in unison with a new tune: the landmark is the entrance of the strings. The broken chords are a figure, not a line a player recognizes; the tune of the strings is the most audible line of the passage. [measured; stated]
- **A landmark shows where something begins**: where the most recognizable line of the passage begins, not where it ends, and not a figure that goes on under it. Where two passages of the list next to each other hold one phrase (a tune that begins at a key change and ends leading into a new tempo), keep the passage where it begins and take the other out: otherwise a part takes the later one, which is only the tail. [stated]
- **Take it out** if nothing within four measures deserves the name.
- **Add one** where the marks are far apart and the music has an event: a stretch of more than ten measures between two landmarks is a place to look.
- **At a new tempo the landmark stands on the mark, not in the measures before it**: there the theme begins, and what comes before is often the end of an accompaniment. [stated, for a place where the solo violin's theme begins with the new tempo and the first violins have only chords after the beat before it] It stands before the mark only where the tune is there and the mark itself has nothing to recognize it by: a phrase that ends in the new tempo, over which others then hold notes; the last two measures of a cadenza. [default; the hand-made parts have such places]
- In the hand-made parts a landmark starts on a letter, or covers the one to three measures leading into a letter or a new tempo, or sits on an entrance a few measures after a letter. [measured]
- Which instrument is cued in a landmark is decided as for any cue (section 2).

After the list is settled, look at each part's result (`questions.md`, section 6): where the rule leaves a part with a landmark two or three measures away from another cue, or with a stretch of ten measures or more that nothing in the list can cut, decide for that part and say why.

- A landmark by count (`*` in the questions) means the list had nothing where a part needed something: add a passage to the list there, or say why there is none.
- A landmark at a letter (`+` in the questions) means the same, with a letter near: the cue stands on the letter's first two measures, a place the player sees in his part, and nobody has listened to it. Read the passage from the letter to four measures on. Where something a player would recognize begins at the letter, put the passage into the list; where it begins a few measures on, put that passage into the list instead; where the letter has nothing and nothing follows, leave the cue at the letter and say so. `review.md` names every landmark at a letter or by count of a part until the list or the part's own `cues` settle it.
- The players of one shared staff get the same landmarks where they rest through the same passage. [default]
- A passage added to the list moves the landmarks after it, in every part that takes it: the rule counts on from there, and the next ones can come to stand in the middle of a letter instead of at its beginning. Where only a few parts need the earlier place, give it to them in their own `cues`. Compare the landmarks of all parts before and after a change of the list. [default]
- Look at "Longest rests left without a cue" in the questions after every change to a part's cues: shortening an entrance cue can open a stretch of ten measures.

### 1.3 Recording it

A change to the list of landmark passages goes into `landmarks` (a passage the composer has not confirmed keeps `"proposed": true`), with one record in `judged` that has `"part": "landmarks"`. Write the questions again afterwards (section 5): they show which part takes which landmark.

A changed position in one part goes into `cues` for that part, as the complete list of that part's cue passages (take the list from `survey.json`, key `cue_needs`, and edit it), plus one record in `judged` with the part's name.

## 2. Which instrument

- **The cue is the most recognizable line, and the most recognizable line is not the one with the most notes.** A rhythm with a profile and a clear line of pitches is recognized; a run of sixteenth notes is not, however loud. Example: the piano plays a chromatic figure in sixteenth notes, ff, in octaves, and under it cellos and basses have a melody: the cue is the bass melody. [stated]
- It is looked for in the whole orchestra. The part's own instrument family is not preferred as such. [stated] In four hand-made parts, 3 of 84 cue measures come from the part's own family. [measured]
- One line per passage for all parts: at a given measure every part that needs a cue takes it from the same instrument, with few exceptions. [measured] The exceptions are cues of different parts that overlap without being the same measures: each keeps one instrument through its own cue, and the two instruments may differ. [measured]
- Always a principal player or the soloist. [measured]

The draft does not hear anything. It gives every line of a measure (each staff, each hand of a keyboard) points, and the line with the most is its proposal. Points for: many different note lengths, a line that fills its measure, many different pitches, "solo", "dolce" and the like shortly before, being louder than the rest, being high. Points against: holding a note from before, playing what it played a measure ago, repeated notes, the same rhythm as several other staves, lying under most of the others, percussion, timpani and harp. The soloist comes after an orchestral line that stands out about as well. (The soloist is a staff called "Solo ...", or the one instrument the title names, as in "Piano Concerto"; the survey says whom it took, and `"soloist"` in the piece file settles it. First players and string sections are principals, the second violins included; a second wind player is not.) How much each point counts was fitted to 96 movements in which listeners had marked who has the main line, and tried each time on a composer who was left out: 69 of 100 measures, where the rule before it had 62. [measured]

Then the draft gives every cue one line from beginning to end: the line that carries the most of the cue. A two-measure cue keeps the instrument that has both measures where one has; where none has, it takes the line that leads into the entrance (for a landmark cue, the line at the landmark), and the measure at the other end is left to rest, so the cue is one measure (6 below). Where the cues of several parts overlap, the line most of them have is the line of all, and a part whose cue has another line gets a line of its own (`"parts"`); the survey shows it as a row that names the part.

The finished draft had the marked line, or one that plays the same, in 76 of 100 cue measures of 18 movements, and the composer's own line in 69 of 93 cue measures of one piece. [measured] So one cue in four is wrong, and the draft says where to look first: a row marked "clear" stands far before every other line of its measures (right in 84 of 100 measures), one marked "unsure" has a rival about as strong (62 of 100). [measured] **Read the "unsure" rows with the most care, the others too.** What it cannot see is what these four kinds of mistake have in common, and they are what to look for:

- it takes a figure for a line (the soloist's arpeggio, where the cue is two long notes of the first violins over it);
- it puts the soloist behind the orchestra, though the soloist with a shaped line is very often the cue;
- of several instruments playing one line it names the wrong one (step 4 below);
- it follows a line through a cue where that line is lost in the second measure (the soloist's run going on under the entrance of the tutti): the cue is then one measure, from the tutti.

For each passage, read all staves (`show_passage.py FIRST LAST`) and decide:

1. **Which lines have a shape?** A shape is a rhythm one could tap and a contour one could sing: long and short notes, a motif, an upbeat, a bass line that walks somewhere. Set aside held notes, single hits, repeated accompaniment patterns, and running figures (scales, arpeggios, chromatic runs, trills in notes of one length), in whatever instrument and at whatever dynamic. A short cell repeated in sequence, the same four notes a step lower every measure, is not a running figure but a motif, even in notes of one length; beside it, the same descent as a plain scale is the running figure. [stated for one passage: violins with such a cell in eighths, winds and lower strings with the scale in quarters; the composer chose the violins]
2. **Which shaped line carries the passage?** In this order:
   - a line several instruments play together, in unison or in octaves, including a bass line (cellos and basses);
   - a line marked "solo", and the soloist's line when it has a shape;
   - the line that leads into the entrance of the part: an upbeat, a scale that lands on the player's first note, the phrase the player answers or continues;
   - then the louder, then the higher.
   Between a line marked "solo" and the soloist's line, take the one that has a shape through the measures of the cue. Where the solo line only holds notes there, the soloist's line is the cue. Where the solo line has a figure in one measure of the cue and the soloist's line has a shape in all of them, the soloist's line is the better cue, and the solo line as a cue of that one measure is not wrong. [stated]
   A slow line can be the cue: two long notes over an arpeggio are the cue, and the arpeggio is not.
3. **A running figure is the cue only when nothing else has a shape**: the soloist alone, or a solo run that the player then repeats. [measured: 20 of 105 cue measures]
4. **Name the instrument a player would name.** Of the instruments that play the line together:
   - the first trumpet, whenever it is among them, also beside the first oboe or the first violins; [stated; measured]
   - another trumpet (the second or third) only where neither the first flute nor the first violins play the line: beside clarinets, horns or trombones it is named, beside Fl. 1 or Vln. I it is not; [stated; measured]
   - the wind principal before strings playing pizzicato or percussion doubling it; [measured]
   - the first desk or first player otherwise (Fl. 1, Ob. 1, Vln. I, Vc.). Where winds and violins have the same line, a wind or timpani part reads Fl. 1 and a string, harp or percussion part reads Vln. I. [measured]
5. **Can it be read as one line on this staff?** One voice; of chords and octaves the top note; a compass that fits the staff with at most three ledger lines after moving it by octaves. If not, the next shaped line, or, for a landmark, another place (1.2). Unpitched percussion is a cue line for other percussion parts only. [measured]
6. **Keep one instrument through a cue.** Either one instrument has both measures, or the cue is one measure. This is settled before the length (the order of the decisions, above). [stated] The draft gives every cue one line where it chooses the lines itself. When you change the line of a cue, change it for the whole cue; before you make a cue one measure, look for an instrument that has both. A note held into the second measure counts: the line goes on, under what enters there. [measured]
   **A cue that would take its notes from two instruments is judged every time.** [stated] It comes about without anyone choosing it: the measures of a cue are settled first, each measure then reads its line from `cue_lines`, and the piece file may hold different lines for two neighbouring measures because each was chosen for the cue of another part. A cue by count, a landmark that was moved, an entrance cue made longer: each can end up across two such lines. The questions list these cues at the end of section 6, and `review.md` names them part by part as not confirmed. For each one, read both measures in the score (`show_passage.py`) and take the first of these that holds:
   - one of the two instruments carries the whole cue: give the part that line for both measures (`cue_lines` with `"parts"`). Two instruments are mostly not needed; the composer took the soloist's right hand through a two-measure landmark whose second measure the list gave to the first violins;
   - a third instrument has both measures and is as easy to hear: take it (he took a mallet instrument that repeats one figure in both measures, in place of an oboe and the soloist);
   - only the last measure matters: make the cue one measure, from the line that leads into the entrance, and let the other measure join the rest before it (`cues` for the part; he did this to a two-measure entrance cue from a flute and the soloist's left hand, and took the right hand);
   - the two instruments answer each other measure by measure, and that exchange is what the player hears: keep both, and say so in `judged`.
   A decision for one part goes to every part whose cue is the same measures (7).
7. **One line for all parts** whose cues are the same measures. Give a part a line of its own (`"parts": [...]`) only when the shared line cannot be read on its staff, or when another line leads straight into that part's own entrance (the first flute's upbeat for a wind part that enters with it, where the other parts have the soloist). [measured] Cues that overlap without being the same measures keep one instrument each (6), and their lines may differ; the draft writes such lines of their own already.
8. **Start the cue where the line starts.** A first note that only ends the gesture before (a chord on the downbeat, the landing of a run) is left out, and the cue begins with a rest. In the piece file this is `leave_out` in `adjust`. [stated; measured] The scripts do it by themselves where it is plain: the line sounds up to the barline, and after that first note it goes on more than an octave away (or an octave, after a rest). `review.md` names each; `"leave_out": {}` keeps the note. The others are for you to hear.

9. **A cue has something to count by.** A line with one held note a measure, or one held note in the only measure of a cue, tells the player nothing until it changes. Take a line with a rhythm in the same measures instead. [default, drawn from two places the composer decided so] The tune first (2). Where the tune is not chosen, a steady accompaniment will do: even notes that go through every measure of the cue, better still where they change with the harmony. This is the one place where the pattern that step 1 sets aside comes back. [stated for the two places, in one piece: six wind and keyboard parts had a horn with one long note a measure as their cue, and the composer took the second violins, who move in eighths; a string part had one held note of the violins, and he named the lower strings, or any wind that repeats eighths there] The questions list the cues that only hold a note, at the end of section 6, and the review names one that is still there. [measured: in the 29 parts of a piece in which he settled 67 of 89 cue lines, 1 cue of 382 is of this kind, a percussion player's] Two exceptions: long notes that make a tune over an arpeggio (2), and measures so short that several count as one, where one note a measure is a beat. [stated; default]

A score can bring labels of its own for the main line (an analysis, a corpus whose listeners marked the most prominent instrument). They are a help for finding the tune, not a list of cues: a listener also marks a repeated note, an arpeggio or an accompaniment that comes to the front. Where a label names such a line and the tune is in another instrument in the same measures, the tune is the cue (2 and 3 above), and the reason in `judged` says what the label had. [default]

The label names the staff of the score the notes are taken from, with the label the piece file has for that staff. [stated] A line is never named after a player who rests there.

For a keyboard, say which staff (`"staff": 1`); the label says "(left hand)" by itself when it is the lower staff. Where the staff is written in two voices, look at the hand as one line before anything else: `"voice": "all"` writes at every moment a note is struck the highest note struck then, and lets it last until the next one. Two voices of one hand are very often one line to the ear, the notes of the tune where they fall and the moving voice between them, and that is what the composer writes: a right hand of two half notes over six eighth notes is cued as one line of eighth notes, a left hand with its bass notes where the tenor voice rests. [measured: 3 of 3 cue measures taken from a hand in two voices] It is the easiest for the player to judge. [stated] Take one voice alone (`"voice": "1"`) only when it is a whole tune by itself and the other voice is a pattern that would bury it. Decide what the line is first, and only then how long the cue has to be: one voice of two half notes looks as if it needed a second measure, and the hand read as one line does not.

A changed line goes into `cue_lines` (the entry keeps `"proposed": true`, since the composer has not confirmed it), plus one record in `judged`: without `"part"` for a line of every part, with the part's name for a line with `"parts"` (one record for each of those parts). Either way the review no longer calls the line the scripts' proposal: a record without a part gives its reason beside the line, a record for one part that touches only this cue has a remark of its own. A line with `"parts"` wins over the shared line for those parts: when you change the shared line, look at the lines of their own in the same measures too.

## 3. How the cue is written

Octave, stem direction and the side of the label follow rules (`draft_plan.py`). In a part on two staves the plan also says on which staff the cue is written (`dest_staff`): the staff that reads the clef of the cued line, with the label between the staves (house style, 7.4). Change it in `adjust` where the other staff reads better. The rule for the octave is the composer's: a cue sits off the middle of the staff, so that with its turned stems it is not taken for notes to play; all its notes above the third line or all below, better still above the fourth or below the second; not absolute, the compass sometimes decides. [stated] The label is below the staff, unless the page asks for the other side in one place. [stated] What remains to look at:

- Where the remarks of `draft_plan.py` say that a cue "crosses the middle line of the staff in every octave" or "spans more than the staff can hold", first ask whether the line is the right one (2.5). If it is, choose the octave by eye and set it in `adjust`, or leave notes out (`leave_out`): the lower note of an octave on the first beat, say. [stated]
- A label that would stand in something below the staff (a dynamic of the entrance, a hairpin) can go above: `label_side` in `adjust`, with a `judged` record.
- The second player of a shared staff takes over what was settled for the first player's cue at the same place (`adjust`), so that the two stands read the same thing. [default]

**In a percussion part** a cue is the rhythm of the line on the one line of the staff (house style 7.4), so the octave rule has nothing to decide there, and a line is chosen for its rhythm: a figure of even sixteenths says little on one line. Two decisions are the AI's: which cue is written with its pitches on five lines (by default every cue that leads into an entrance on a pitched instrument; in an unpitched part only where you set `"pitched": true` for a cue in `adjust`, for a figure known by its shape), and whether a colleague's instrument is the line to follow (the other percussion player's roll that leads into a new tempo; give the cue line the label of the instrument, not of the staff). The cue of such a line keeps the signs of a roll.

## 4. What the AI does not decide

- Whether cues that the score file already holds for its parts are kept (`source_cues`, Q6b). The composer's word is to keep them or to ask him; the draft keeps them and the question is put to him. Kept cues are an editor's decisions: do not judge them cue by cue as in sections 1 and 2, but say so where one of them looks wrong on the page (a line that could not be traced, a cue that ends in the wrong place for a player of a shared staff).
- Names of parts, cue labels, what a shared staff means, what the parts print during a cadenza, which text belongs where, and where the rehearsal letters of the parts go when the score has none or few (the AI proposes them from the form, before the cues are drafted: house style 9). These are questions for the composer (`questions.md`, Q1 to Q4). The AI may look at the place in the score and say what it sees.
- Anything in the house style.
- Whether a proposal is confirmed. Nothing the AI decides loses its `"proposed": true`, and `"answered"` is set only from what the composer said. Once the composer has agreed to a decision recorded for one part, add `"confirmed": "date"` to its record in `judged`. Where the composer has left the cues to you ("decide it yourself"), that goes into `delegated` with his words (SKILL.md, step 3); your decisions stay unconfirmed in the piece file, and `review.md` lists them as decided by the AI as he asked, once each, not as questions.

## 5. The record

```
"judged": [
  {"measures": [58, 60],
   "decision": "cue the piano's right hand, the upper voice, in place of its left hand",
   "reason": "the left hand is an arpeggio accompaniment over three octaves; the tune is in the right hand, in octaves, f, over held notes in the orchestra"},
  {"part": "Horn 3 in F", "measures": [40, 41], "about": "cues",
   "decision": "landmark cue shortened from mm. 40-41 to m. 41",
   "reason": "m. 40 has held notes and a quiet harp scale, and the draft changed instrument inside the cue; the piano run in m. 41 leads into the new tempo"}
]
```

- `measures`: first and last measure the decision is about.
- `part`: the part's name when the decision is about one part's cue positions or its `adjust`; `"landmarks"` when it is about the list of landmark passages; left out when it is about the cue line of all parts.
- `about`: in a record of one part, the field of the piece file it changes: `"cues"`, `"adjust"`, `"cue_lines"` (a line with `"parts"`), `"text_remove"`. It tells a cue decision, which the composer may have left to you, from the rest.
- `decision`: what was changed from the draft, in the form "from this to that".
- `reason`: what in the music led to it. Name measures and instruments. "More recognizable" is not a reason; "the strings enter in unison in m. 40" is.

After judging, write the questions again so that the composer sees the proposals as they now stand:

```
python3 scripts/survey_score.py SCORE.musicxml JOB/survey --piece JOB/piece.json
```

`questions.md` then says for every cue line who decided it (the scripts, the AI with its reason, or the composer), and lists the changed positions under Q6. `review.md` repeats, part by part, whatever was never confirmed; what the composer left to you it lists once, at its end.

## 6. How far to trust this

The procedure was tried three times on parts that were planned before their hand-made versions were seen: a wind part and a string part of one piece for piano and orchestra, and the first violins of a second piece for piano and strings, all by the composer of this house style. With the judgment of this document 10 of 12, 10 of 12 and 6 of 8 cue passages came out in the same place and of the same length as in the hand-made part (the scripts alone: 8, 6 and 4), and nearly all cue measures from the same line. Of the 14 changes the AI made to the drafts in the last two tests, one made a right draft wrong: a cue was lengthened because one voice of a keyboard hand said too little, where the hand read as one line needed no second measure (section 2).

In a later test two other models ran the whole skill on five parts with these documents. Where they differed from the composer, they differed alike: both kept landmarks of the draft that he had not written, and both cut an entrance cue to one measure where he has two. Asked, he took both as right, and the rules above say so (1.1, 1.2).

Four low brass parts of the first piece (two trombones, bass trombone, tuba: parts with few entrances) were then made from the draft alone, without the AI's step, and the composer checked them as parts for players. Of their 53 cue passages he changed 6 and added 1: four cues with two instruments (2.6: two, the same passage in two parts, given to the instrument of the first measure; one given to a third instrument; one made a single measure from another line), a landmark that a count had put one measure after a rehearsal letter (1.2), a first note that only ended the gesture before (2.8), and a landmark he added at a letter in a rest of sixteen measures (1.2). Every one of these is a decision this document gives to the AI, and none of them had been looked at: a part made from the draft alone is not ready for a player. The scripts now put the two landmarks where he put them, and name every cue with two instruments.

Not tried: a brass part planned unseen with the AI's step; any piece by another composer. One part of each kind is one part.

## 7. Text a resting part does not need

The score's tempo and expression text goes into every part. Now and then a text falls inside a rest of a part and says little to a player who is not playing: a "sempre più mosso" inside a rest of four measures, right after a "poco a poco accelerando". The composer leaves such a text out of a part when three things hold together: the place is crowded; the text says nearly what the text before it says; it is addressed to the instruments that are playing. [stated]

No script decides this. For each part, look at the text that falls inside its rests (`text_over_rests` in `layout.json`, and what `review.md` reports as left alone):

- A new tempo, a fermata, a general pause, "attacca", anything a resting player counts by: always stays.
- A text that only continues or strengthens the one before it, in a rest, where the line is crowded: propose to leave it out of this part. Put it into `text_remove` for the part, with a record in `judged` that names the three reasons as they apply here.
- A text that has room and a meaning of its own stays, also in a rest.

This is a proposal until the composer has said yes; `review.md` lists it as not confirmed. The same text can stay in a part that plays there.

`review.md` asks about every text inside a rest until somebody has decided. Where a text stays in all parts that rest there, one record in `judged` answers it for all of them: `{"part": "text_remove", "text": "rit.", "measures": [66, 66], "decision": "stays in the parts that rest there", "reason": "..."}`. The review then says in one line which texts stay and why.

## 8. Words on one staff that are meant for everyone

A style indication is addressed to all instruments: an "eroico" where the tutti begins. A notation program can attach such a word to one staff only, so in the score file it stands on one staff, and nothing in the file says that it is for everyone. [stated] The part of that staff would get it and no other part would.

In the piece file such a word is listed in `text_for_all`. Every part then prints it:

- a part that plays in that measure: there;
- a part that rests there: at its next entrance; [measured, one part; stated]
- a part that does not enter before the next tempo mark: not at all. [stated]

The survey lists the candidates (section 4 of the questions): italic words above a staff that are not system text, not part of a dynamic and not a playing technique. The scripts propose "for everyone" in one case only, the one that cannot be meant otherwise: the staff that carries the word rests in that measure. The others are yours to judge, word by word, with the passage in front of you (`show_passage.py`):

- **For everyone**, when the word names the character of the passage and not a way of playing one line: it stands where a section begins (a tempo mark, a rehearsal letter, the entry of the tutti); several parts play there, in the same character or the same material; it stands on the top staff of the score or of its group, where a program puts what belongs to all. "eroico", "grandioso", "con fuoco", "maestoso", "agitato", "appassionato" are words of this kind. [stated for four such words in one piece; the rest is a default]
- **With its staff**, when it says how that line is to be played: "dolce", "espressivo", "cantabile" over a tune that one instrument has while the others accompany; any word on the soloist's staff; a word that the other parts would contradict (accompaniment marked pizzicato and p under a "cantabile").
- When unsure: with its staff. A missing word is added in a moment; a wrong one in every part misleads every player.

Record each word you take as for everyone in `text_for_all` with `"proposed": true`, and a record in `judged` (`"part": "text", "text": "..."`) with the reason. `review.md` names them as not confirmed until the composer has answered Q4.
