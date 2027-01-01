# Score to Stand

You finished the score. Now come the parts. Give Claude the full score and get back one part for each player: page turns planned, long rests counted together, cues written in, every note checked against the score. Made by a composer, after the way he engraves his own parts.

## Use it

1. Start a chat and attach your score as **MusicXML** (exported from Finale, Sibelius, Dorico or MuseScore) and the same score as **PDF**.
2. Attach [MuseScore 4.7.8 for Linux](https://github.com/musescore/MuseScore/releases/download/v4.7.8/MuseScore-Studio-4.7.8.261202124-x86_64.AppImage) (190 MB), whatever computer you have: Claude runs it in its own workspace. If it is too large to attach, leave it out and Claude downloads it, where its workspace may reach GitHub.
3. Ask for the parts. You get a draft of all parts with a few questions first. Answer them, and you get one zip: PDF, MuseScore file and MusicXML for each player, and a record of what was decided and why.

Six to eight parts took between 20 and 52 minutes in tests with earlier versions. Look through every part before a player gets it: this is a beta, and it still makes mistakes on a page now and then.

## Things to ask

- *Make me the parts of this piece.*
- *Make only the horn parts, on Letter paper.*
- *In the oboe part, cue the horn at measure 49 instead of the bassoon, and give me the parts again.*

## What it runs, fetches and sends

- It runs its own Python scripts and MuseScore Studio 4 in the workspace of the chat, or on your computer in Claude Code.
- It fetches only what is missing there: MuseScore from its releases on GitHub, the Python packages pdfplumber, reportlab and pypdf, and system packages that MuseScore needs to run without a screen.
- MuseScore Studio is free software made by others. It is not part of this plugin, and the plugin is not connected with its makers.
- It sends nothing anywhere and keeps nothing between chats. The scripts contain no network code, and your score stays in the chat.

## Limits

Paper is 10 x 13 in or Letter, not A4. Conventions of jazz parts are not made. The parts of a whole orchestra in one chat have not been tested yet; the most so far is eight.

## Help

Something looks wrong on a page? [Open an issue](https://github.com/Daniel-Shan-Hello/score-to-stand/issues), or write to the author through [danielshan.com](https://danielshan.com/#contact). The full description, a complete example and the source are on [GitHub](https://github.com/Daniel-Shan-Hello/score-to-stand).
