# Score to Stand

**Orchestral parts from your full score.** Give an AI the score and get back one part for each player: page turns planned, long rests counted together, cues written in, every note checked against the score.

**Tested with a whole orchestra:** all 29 parts in one chat, in about 40 minutes or less.

![A full score on the left, three finished parts on the right](docs/images/score-to-parts.png)

### [⬇ Download score-to-stand.skill](https://github.com/Daniel-Shan-Hello/score-to-stand/releases/latest/download/score-to-stand.skill)

One file, always the newest version. This is a *skill*: a folder of instructions and Python scripts for AI apps that can run programs, such as Claude and ChatGPT. It renders with [MuseScore Studio 4](https://musescore.org).

> **Beta, version 2027-01-01.2.** It works, and it still makes mistakes on a page now and then. Look through every part before a player gets it.

## What it does

![One line of a part, with a cue, a long rest and the tempo marks pointed out](docs/images/inside-a-part.png)

- **Parts**: PDF, MuseScore file and MusicXML for each player, laid out in one house style.
- **Page turns**: each part turns after its odd or its even pages, whichever gives the player more time to turn. A part that turns after the even ones gets a cover page, so it lies right on the stand printed on both sides, on one side, or bound.
- **One round of questions**: you see a draft of all parts first, then answer what only you can know.
- **A record**: a PDF that says what was decided, by whom (you, the AI or a rule) and why.

![The draft with its questions, a page with a marked place, and the record of decisions](docs/images/draft-and-record.png)

A complete example, input and output: [`examples/matin-de-printemps`](examples/matin-de-printemps).

## Quick start

You need four files:

| File | Where it comes from |
|---|---|
| **The skill** | [`score-to-stand.skill`](https://github.com/Daniel-Shan-Hello/score-to-stand/releases/latest/download/score-to-stand.skill) |
| **Your score as MusicXML** | exported from your notation program, not made from MIDI or a scan |
| **The same score as PDF** | exported from the same file, on the same day |
| **MuseScore Studio 4 for Linux** | [version 4.7.8](https://github.com/musescore/MuseScore/releases/download/v4.7.8/MuseScore-Studio-4.7.8.261202124-x86_64.AppImage), 190 MB, the one this was tested with. Take the Linux file whatever computer you have: the AI runs it in its own workspace |

1. Start a chat and attach the four files.
2. Write: *Make me the parts of this piece.*
3. Look at the draft it sends, answer its questions, and wait for the zip.

If it hands you finished parts without asking anything, it has not followed the skill. Tell it to go back to step 3 of `SKILL.md`. If your app remembers other chats, switch its memory off for this one: it can mix old wishes into the rules.

**MuseScore is too large for your app, or the link is dead?** Leave the file out: the AI can download it itself if its workspace reaches GitHub. By hand it is on the [page of version 4.7.8](https://github.com/musescore/MuseScore/releases/tag/v4.7.8) under "Assets" (the name ends in `x86_64.AppImage`), and the newest version is on [musescore.org](https://musescore.org/en/download).

**Claude: install it once**

1. Open [claude.ai/plugins](https://claude.ai/plugins) in your browser and choose **Add**, **Add marketplace**, **Add from a repository**.
2. Enter `Daniel-Shan-Hello/score-to-stand`, leave **Sync automatically** on, and press **Sync**. This only adds the source; the skill is not installed yet.
3. Find **Score to Stand** on the Plugins page, open it, and press **Add**.
4. Reload the page and start a new chat. Attach your score and MuseScore, and type `/score`, or simply ask for the parts.

If the desktop app does not show it yet, quit the app completely and open it again.

**For a newer version**, open the Plugins page and press **Check for updates** on this marketplace. Please do this now and then, also with **Sync automatically** on: in our own test it had not brought a new version after half a day. The first page of every draft names the version you have.

**To keep the skill in your app** instead of attaching it each time, upload the same file once, or its [zip](https://github.com/Daniel-Shan-Hello/score-to-stand/releases/latest/download/score-to-stand.zip) if the app asks for one ([Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude), [ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)). It does not update itself. The first page of every draft names its version; for a newer one, download the file again and upload it in place of the old one.

**Claude Code, Codex and other coding agents**: install it with one line, and ask in the same way. It uses the MuseScore 4 on your computer. `npx skills update` brings the newest version.

```bash
npx skills add Daniel-Shan-Hello/score-to-stand
```

**An app without skills**: take [the same package as a zip](https://github.com/Daniel-Shan-Hello/score-to-stand/releases/latest/download/score-to-stand.zip), unpack it, upload the folder, and begin with: *All files of the skill are in the folder score-to-stand. Read its SKILL.md completely, then work by it.*

## How it works

**Scripts do what can be checked. The AI does what needs judgment. The composer has the last word.**

```mermaid
flowchart LR
    A["<b>Survey</b><br/>scripts read the score"] --> B["<b>Judge</b><br/>AI chooses the cues"]
    B --> C["<b>Draft</b><br/>all parts, with questions"]
    C --> D["<b>Answer</b><br/>composer"]
    D --> E["<b>Finish</b><br/>zip and record"]
```

| Who | Decides | Example |
|---|---|---|
| Scripts | everything that follows from the score and the house style | which rests are joined, where a page turns, whether two marks collide |
| AI | what needs an ear | which instrument a resting player would recognize, where that cue begins |
| Composer | what only he or she knows, and anything else on request | how many percussionists there are, which paper, "cue the horn here instead" |

All decisions about a piece live in one file, `piece.json`. The parts are made from it, so a correction is a change in that file and never a change on a page. A part whose plan stays the same is not made again.

## How well it works

**Time**, from the first message to the finished zip, timed by the author in December 2026 and January 2027:

| | Claude Opus 5.5 / 5.6 | GPT Astra 6.3 | Gemini Neon |
|---|---|---|---|
| 6 parts of an orchestral piece (older version, December 20) | 44 min | 22 min | 31 min |
| 8 parts of a wind octet (older version, December 21) | 52 min | 20 min | 26 min |
| **all 29 parts of a piece for piano and orchestra**, in one chat (version 2027-01-01) | 40 min | under 25 min | not run |

The first two rows are from before December 29, 2026, when the scripts became four to five times as fast. They have not been timed again since.

By hand, one part takes the author about one to two hours. Most of the AI's time runs without you: your share is to answer its questions once and to look through the parts. The slowest run so far took a tester two hours, for the five parts of a quintet; its main cause, waiting for MuseScore, has since been repaired.

**Quality**, and how far you can trust it:

| | How it is checked | Where it stands |
|---|---|---|
| **Notes and rhythms** | each part is compared with the score, note by note, in both directions; where they differ, nothing is delivered | the strongest point: they agreed in all of the more than 300 parts of the test set (scores from Finale, MuseScore, Sibelius and Dorico). What an export has lost, a clef change or a tempo mark, only the score's PDF can show: give it along with the MusicXML |
| **Marks and layout** | the finished page is read back; collisions are repaired or named | good, not perfect: the AI has to look at every page, and so do you |
| **Cues** | nothing can check taste; every choice has a reason in the record | before the AI has looked, the scripts pick the line listeners hear as the main one in about 76 of 100 cue measures |

**A whole orchestra in one chat** works: 165 measures, 26 staves, 29 parts, 77 pages, every note right in both runs. Two things to know. Both models reached the end of their context once on the way and went on from the files; since version 2027-01-01.2 the skill helps them with that. And the cues are good, not final. Against four parts the composer had made by hand: about 86 of 100 cue measures stand where he wants one, in 83 of 100 of these with the instrument he would cue, and about 12 of 100 that he needs are missing.

## Running the scripts yourself

Needs Python 3.8 or later, poppler (`pdftoppm`, `pdftocairo`) and a MuseScore 4 that starts without a window. On Linux: [`rendering-musescore.md`](plugin/skills/score-to-stand/references/rendering-musescore.md), first section.

```bash
pip install pdfplumber reportlab pypdf
S=plugin/skills/score-to-stand
E=examples/matin-de-printemps
MSCORE="xvfb-run -a /path/to/squashfs-root/AppRun"

# must end with SETUP OK
python3 $S/scripts/check_setup.py --mscore "$MSCORE"

# study the score; writes the questions and a draft of all decisions
python3 $S/scripts/survey_score.py $E/input/score.musicxml job/survey --score-pdf $E/input/score.pdf
cp job/survey/piece.draft.json job/piece.json

# make a part
python3 $S/scripts/make_parts.py $E/input/score.musicxml job/piece.json job \
    --style $S/styles/house-style.mss --mscore "$MSCORE" --only "Tuba"
```

Six parts of the example take three to four minutes on two processors. What each script does: [`scripts/README.md`](plugin/skills/score-to-stand/scripts/README.md).

## Making it yours

The house style was laid down by the author of this skill, who is a composer himself, after the way he engraves his own parts. [`house-style.md`](plugin/skills/score-to-stand/references/house-style.md) holds every rule and says where it comes from: `[stated]` by him, `[measured]` on parts he made by hand, or `[default]`, a guess you should feel free to change.

If you would rather have your own style:

- **For one piece**, say it in the chat ("no cover pages", "the second violins are Vln. II in cues"). It goes into `piece.json`.
- **For good**, change `house-style.md`. Fonts, sizes and the systems on a page are also set where the scripts read them (mostly `styles/house-style.mss` and the top of `scripts/plan_layout.py`), so change both. An AI can do it for you: *Change the house style to six systems on a page, in the rules and in the scripts.*

## Limits

- Only MuseScore renders. Tested with 4.7.8 on Linux, tried once on a Mac.
- Paper: 10 x 13 in and Letter. No A4.
- Movements that run on without a break get one part; the conventions of jazz parts are not made.
- Slurs, octave signs, ties and rests are not compared with the score PDF.
- A percussion part that begins on a pitched instrument has not been tried.

The full list is in [`SKILL.md`](plugin/skills/score-to-stand/SKILL.md), "What is not supported".

## What is in this repository

```
plugin/                      the plugin for the Claude directory: what people install
    skills/score-to-stand/   the skill: this folder is all an AI needs
        SKILL.md             the seven steps, from the score to the zip
        references/          the rules: cues, house style, special cases, MuseScore
        scripts/             the pipeline
        styles/              MuseScore style and distances for text
examples/                    one piece, from the score to the finished parts
tools/pack.sh                makes the package for a release (.skill, and the same as .zip)
```

## Reporting a problem

[Open an issue](https://github.com/Daniel-Shan-Hello/score-to-stand/issues), or, without a GitHub account, write to the author: the address is on [danielshan.com](https://danielshan.com/#contact). What helps:

- the version (first page of the draft and of the record),
- the page as a PDF or a picture, and what you expected,
- the MusicXML of the passage, if you can share it,
- `review.md` from the folder "For the AI" in your zip, which often names the cause.

## Credits and license

Made by [Daniel Shan](https://danielshan.com), composer. The scripts were written with Claude.

**Thanks** to the composers Zeting (Benson) Chen and Jason H. Wells, who made parts of their own music with early versions. The draft that comes with the questions, and the record of every decision, go back to their tests.

- **Example score**: Lili Boulanger, *D'un matin de printemps*, transcription from the [Hauptstimme corpus](https://github.com/MarkGotham/Hauptstimme) (score: CC0). The corpus's annotations are not included here. How the scripts guess the main line was fitted to them (annotations: CC BY-SA).
- **MuseScore Studio** is a separate program under the GPL. It is not part of this repository.
- **Python libraries**: pdfplumber, pypdf, reportlab.

The skill, its scripts and its documents are under the [MIT License](LICENSE): use them, change them, share them, and keep the notice.
