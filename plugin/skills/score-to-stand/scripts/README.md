# The scripts

For whoever works on the skill. (The skill package does not hold this file; `SKILL.md` names the scripts an AI starts itself, and the first lines of each script say how it is used.)

Started by hand, in the order of the steps:

| Script | What it does |
|---|---|
| `check_setup.py` | whether this machine can make parts (Python, pdfplumber, reportlab, pypdf, pdftoppm, MuseScore) |
| `split_movements.py` | a file of several movements cut into one file each |
| `survey_score.py` | steps 1 and 2: `questions.md` and the draft piece file |
| `show_passage.py` | step 2: a passage of the score as text, for judging it |
| `check_piece.py` | the piece file: shape of every key, part names, staves, measures |
| `change_parts.py` | a part renamed, or several percussion staves joined for one player, in every field of the piece file |
| `make_parts.py` | step 4: all parts of a piece file, and `review.md`. Several side by side (`--jobs`), in portions where a command may run only for some minutes (`--minutes`). A part whose plan has not changed is not rendered again |
| `job_status.py` | where a job stands, read from its files: after a session that was cut short or whose context was shortened |
| `look.py` | step 5: the pages as pictures, two side by side, only of the parts that have changed since |
| `draft_pdf.py` | step 3: one PDF with the draft of all parts and the numbered questions (`"ask"` in the piece file), the places they are about coloured on the pages |
| `deliver.py` | step 6: the zip for the composer and `Record of decisions.pdf`. Stops where he has not answered |

Called by these:

| Script | What it does |
|---|---|
| `score_marks.py` | the composer's score PDF against the file (Finale, MuseScore): marks, hairpins, notes, trills, pedal |
| `page_clefs.py` | clef changes that the score PDF shows and the file has lost |
| `page_words.py` | words of the score PDF that stand nowhere in the file (a tempo mark, a page of instructions); works with every vector PDF |
| `score_shape.py` | the score as the other scripts need it: one count of the measures beside the score's own numbers, staves of winds apart that a program wrote as one instrument, and what a program writes in a way MuseScore reads otherwise (grace chords, hidden tuplet numbers, courtesy accidentals) |
| `draft_plan.py` | the plan of one part from the piece file |
| `plan_rests.py` | where rests are divided and where cues are needed |
| `part_from_score.py` | what one player has to play, read out of the score: the player of a shared staff, cue notes, sections on several staves. `make_part.py` takes everything from it, and the other scripts reach it as `make_part.read_score` and so on |
| `make_part.py` | the part as MusicXML: percussion, text, lines, rests, the title block |
| `render_part.py` | MuseScore: trial rendering, planned breaks, then PDF, `.mscz`, `layout.json` |
| `plan_layout.py` | systems and pages of a part: even systems, page turns, room for text |
| `stand.py` | last of all: spreads a page that ends early to its foot, and makes the cover page of a part that turns after its even pages |
| `place_text.py` | heights of dynamics, labels, tempo marks and letters |
| `hairpin_room.py` | room for hairpins that come out too short, and for words that run into what follows |
| `page_check.py` | the finished pages: what runs into what, a label right against the rest beside it |
| `paper.py` | the paper: 10 x 13 in, Letter with a layout of its own, Letter to save paper |
| `check_part.py` | played notes, cue notes and marks against the score, both ways; for a player of a shared staff, where the dynamics and hairpins stand |
| `import_repairs.py` | what MuseScore's MusicXML import loses (accidentals, trill accidentals, wavy glissandi, shared percussion heads, beams over a barline, marks inside tuplets) |
| `run_musescore.py` | starts MuseScore, and keeps one waiting for the next file (named pipes); one start for each file where that does not work |
| `pdf_pages.py` | opens a PDF for reading, quicker than pdfplumber alone, with the same objects |
| `nested_tuplets.py` | a tuplet inside a tuplet, which MuseScore draws and its import cannot read |
| `tuplet_numbers.py` | the number of a tuplet beamed across two staves, set by its beam |
