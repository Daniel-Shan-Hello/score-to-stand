# Example: Lili Boulanger, *D'un matin de printemps*

Six parts of an orchestral score, from the first draft to the finished pages. The piece was chosen because it is not easy: changes of meter, transposing instruments, a celesta on two staves, one percussionist on two staves of the score, and first violins that divide onto four staves.

| | |
|---|---|
| `input/score.musicxml`, `input/score.pdf` | what you would give the AI |
| `output/Draft.pdf` | what you would get first: seven questions, then every part with the places they are about marked |
| `piece.json` | all decisions, with the reasons. The scripts make the parts from this file and the score |
| `output/PDF`, `output/MuseScore` | the finished parts |
| `output/Record of decisions.pdf` | who decided what, and why |

The questions, the cues and their reasons are those of an AI (Claude) in a test. The answers were written for that test. The pages were made again with the scripts of version 2026-12-30.2 (the versions since then make the same pages), so the draft shows the final cues. (The first question then also asked how the parts are printed. That is no longer a question: Violin 1 turns after its even pages and has a cover page, the others turn after page 1.)

To make the parts again:

```bash
mkdir -p job && cp examples/matin-de-printemps/piece.json job/piece.json
python3 plugin/skills/score-to-stand/scripts/make_parts.py examples/matin-de-printemps/input/score.musicxml job/piece.json job \
    --style plugin/skills/score-to-stand/styles/house-style.mss --mscore "$MSCORE"
```

The score is a CC0 transcription from the [Hauptstimme corpus](https://github.com/MarkGotham/Hauptstimme), without the annotations of that corpus (its footer still names their license).
