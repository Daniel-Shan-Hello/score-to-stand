"""Pack the finished parts for the composer: one zip, with a record of every decision as a PDF.

This is the last step (SKILL.md, step 6). It writes

    JOB_DIR/Record of decisions.pdf     for the composer, who need not know what a piece file is: what to look
                                        at first, what was decided for all parts, then part by part. Every
                                        decision says who made it (the composer, the AI, a rule) and why
    JOB_DIR/TITLE - Parts.zip           that record, and the folders PDF, MuseScore and MusicXML with a file
                                        for each part, and "For the AI" (the piece file, the questions, the
                                        reviews): what a later session needs to change something

Nothing in the record is written by hand here: it is taken from the piece file, the plans and the records
make_parts.py leaves, so no decision can be forgotten or told otherwise than it was made. The AI's share is
in the piece file: the reasons in "judged", and what it saw on the pages in "seen".

It stops, and says what to do, when
    - the composer has not answered yet: "answered" and "answer" (his own words) are needed;
    - a part is missing, or was made from another piece file, score or style than the ones there now;
    - the notes of a part do not agree with the score.

The record is in English. Where "language" in the piece file names another one, the headings and phrases
are taken from JOB_DIR/phrases.json: the first run writes that file and stops, the AI fills in the
translations, and the next run goes on. Decisions and reasons stand as the piece file has them, so write
"judged" and "seen" in the composer's language from the beginning.

Usage:
    python3 deliver.py SCORE.musicxml PIECE.json JOB_DIR --style STYLE.mss [--layout greedy]

Requires: reportlab (pip install reportlab); for languages whose fonts are OpenType with PostScript outlines
also fontTools (pip install fonttools).
"""
import argparse
import datetime
import glob
import io
import json
import os
import re
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_piece
import draft_plan
import make_part
import make_parts
import score_shape

PAPERS = {"10x13": "10 x 13 in", "letter": "Letter", "letter-small": "Letter, the 10 x 13 in page printed smaller"}
# What the scripts report, told to somebody who knows music and not the scripts: (pattern, the sentence, how one
# case is written). Cases of one kind stand together behind one sentence. The first pattern that fits counts.
SETTLE = [
    (r'text inside a rest: "(.+?)" \((m\. \d+)\)', "Text that is printed although the player rests. Is it needed?", '"{0}" ({1})'),
    (r"(mm?\. [\d-]+): \d+ measures of rest without a cue", "Long rests without a cue. Is there something in them the player would recognize?", "{0}"),
    (r"(mm?\. [\d-]+): landmark cue (?:by count|on the first measures)",
     "Cues that stand where a count or a letter fell. Does something recognizable begin there, or a few measures away?", "{0}"),
    (r"(mm?\. [\d-]+): the (.+?) cue only holds a note", "Cues that only hold a note. Is there a line in the same measures the player can count by?", "{1}, {0}"),
    (r"words that stand on the staff of an instrument .*?not printed: (.+?)\. If the player",
     "Words over rests that are not printed. Do they name something the player has to have ready?", "{0}"),
    (r"check\.txt, line \d+\. notes played together: (.+) \(look at these",
     "Notes that one player cannot play together. A mistake in the score, or meant for two players?", "{0}"),
    (r"(mm?\. [\d, -]+): (.+?) has no notes of its own there; the cue is (mm?\. [\d-]+)", "Cues made shorter, because the cued instrument rests in part of them", "{1}, {2}"),
    (r"(mm?\. [\d, -]+): (.+?) has no notes there; the cue shows rests", "Cues that show rests, because the cued instrument rests there", "{1}, {0}"),
    (r"(mm?\. [\d-]+): (.+?), the line of the piece file, rests there", "Cues taken from another instrument than planned, because the planned one rests there", "{0} ({1})"),
    (r"(m\. \d+): no line to cue from", "Measures where a cue is needed and no instrument could be cued", "{0}"),
    (r"(mm?\. [\d-]+): the (.+?) line does not stay on one staff", "Cues from a keyboard line that changes staff or voice: does the cue show the right notes?", "{1}, {0}"),
    (r"(mm?\. [\d-]+): no single line of (.+?) fills", "Cues for which another instrument should be chosen", "{0} ({1})"),
    (r"shared staff, not clear who plays: (.+)", "Two players on one staff: it is not clear who plays", "{0}"),
]
BY_EYE = [
    (r"(mm?\. [\d-]+): the (.+?) cue (?:crosses the middle|spans more)", "Cues whose notes cross the middle of the staff. Can they be mistaken for notes to play?", "{1}, {0}"),
    (r"(m\. \d+): the first note of the (.+?) cue ends the gesture before", "Cues that begin with a rest, because the first note there only ends the phrase before", "{1}, {0}"),
    (r"cues from a line with chords keep the top notes: (.+)", "Cues taken from chords, with the top notes only", "{0}"),
    (r"page turn after page (\d+), [\d.]+ seconds: no rest", "Page turns with no rest at the end of the page", "page {0}"),
    (r"page turn after page (\d+), ([\d.]+) seconds", "Page turns with less than five seconds of rest", "page {0} ({1} s)"),
    (r"text that ends past the right margin.*?: '(.+?)' on (page \d+)", "Text that runs a little past the right margin", '"{0}" ({1})'),
    (r"not fixed by a system break: (.+)", "Text that runs past the right margin", "{0}"),
    (r"ON THE PAGE, (.+?): (.+?) overlap", "Marks that touch each other", "{0}: {1}"),
    (r"two dynamics stand so close that they can be read as one: (.+)", "Two dynamics so close that they can be read as one", "{0}"),
    (r"text: (.+?)(?:: \d+ in the file.*|: the marks push each other.*|: stands over another.*|$)", "Text and marks whose place the scripts could not settle", "{0}"),
    (r"text (?:was not placed|placement did not settle)(.*)", "The height of the text on the lines", "{0}"),
    (r"page (\d+) is crowded", "Crowded pages", "page {0}"),
    (r"\d+ pages are crowded.*?\(pages ([\d, ]+)\)", "Crowded pages", "{0}"),
    (r"m\. (\S+) stands alone on its line", "Lines with a single measure", "m. {0}"),
    (r"a glissando is cut by the system break after (m\. [\d, ]+)", "Glissandos cut by the end of a line", "{0}"),
    (r"(m\. \d+): a hairpin is only", "Very short hairpins", "{0}"),
    (r"(m\. \d+): (?:the tie|a slur) ", "Ties and slurs that touch something", "{0}"),
    (r'(m\. \d+): the score has "(.+?)" and beside it, in square brackets, "(.+?)"', "Dynamics in square brackets that were left out", "{0} [{2}]"),
    (r"the multi-measure rest ends before (m\. \d+)", "Long rests divided so that a text has its place", "{0}"),
    (r"the key change of (m\. \d+), inside the cadenza, is written at (m\. \d+)", "Key changes written where the rest begins, not inside the cadenza", "{0} at {1}"),
    (r"check\.txt, line 5.*?in the score: (.+?) \(look at these", "Dynamics and hairpins that stand at another moment than in the score", "{0}"),
    (r"check\.txt.*?octave changes inside a cue in (.+?) \(look", "Cues that change their octave inside", "{0}"),
    (r"shared staff, (?:a|the) .*?: (.+)", "Two players on one staff: marks taken to be the other player's", "{0}"),
]
MOVED = "the PDF of the score has it at"                 # (a text the file attaches to the wrong staff)
HEAD = ["Record of decisions", "Parts", "Pages", "Paper", "Made from", "Checked against", "How you answered", "The cues were left to the AI",
        "Decided by", "You", "AI", "Rule", "Reason", "Measures", "Decision", "Cue from", "For the parts", "all", "Topic", "Look at this first",
        "Printing and page turns", "Made with", "Part", "On the stand", "Rest at the page turns, in seconds", "after page", "no turn", "none",
        "Pages with a dash between them lie side by side.", "cover",
        "\"cover\": the PDF begins with a cover page, so that the pages lie like this printed on both sides of the paper, on one side, or bound. Print it with the rest. "
        "Pages are counted without it: page 2 of such a part is the third page of its PDF. (The MuseScore file begins with the music.)",
        "A part of two pages goes on two sheets, or on the inside of a folded one, not on the two sides of one sheet.",
        "Decided for all parts", "Which instrument is cued", "Where long rests get a cue", "Cues", "Decided for this part", "Look at these places on the page",
        "Seen on the pages by the AI", "Nothing is open.", "No cues.", "cover pages", "all but", MOVED,
        "\"You\": you said it or agreed to it. \"AI\": the AI decided it by reading the music, and nobody has confirmed it. \"Rule\": it follows from a rule of the house style, "
        "and the AI has noted nothing about it. Anything can still be changed: name the part, the measure and what you want.",
        "Faults the scripts found. They have to be repaired or explained before the parts are used", "Other remarks of the scripts",
        "Name in cues", "Rehearsal letters added", "General pauses", "Tacet to the end", "Words for everyone", "Words changed in every part",
        "Metronome marks in square brackets", "left out", "kept", "Notes one player cannot play together", "Percussion", "Harp pedals", "Footnotes", "Measures counted as one", "Text left out", "Words added", "Tempo marks from the page of the score", "Clef from the PDF of the score, missing in its file",
        "The rest is divided", "New line", "New page", "Cue written otherwise", "Not made", "Text over rests", "Other decisions"]


def spans(measures):
    """The measures in a column of a table (marked, so that Page.wrap can write the score's own numbers there)."""
    a, b = min(measures), max(measures)
    return score_shape.MARK + (str(a) if a == b else "%d-%d" % (a, b))


def at(measures):
    return ("m. " if min(measures) == max(measures) else "mm. ") + spans(measures)


def told(sentence, cases):
    """A sentence and what it is about: "Crowded pages: page 2", "Is it needed? "rit." (m. 63)"."""
    return "%s%s %s" % (sentence, "" if sentence[-1:] in "?\uff1f" else ":", cases)


class Fonts:
    """The fonts of the record: for every character the first font of the machine that has it."""
    FOLDERS = ["/usr/share/fonts", "/usr/local/share/fonts", "~/.fonts", "~/.local/share/fonts", "/System/Library/Fonts", "/Library/Fonts", "~/Library/Fonts",
               "C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts"]
    LATIN = [("LiberationSans-Regular", "LiberationSans-Bold"), ("Arial", "Arial Bold"), ("arial", "arialbd"), ("DejaVuSans", "DejaVuSans-Bold")]
    MORE = [("DejaVuSans", "DejaVuSans-Bold"), ("NotoSansCJK-Regular", "NotoSansCJK-Bold"), ("NotoSansSC-Regular", "NotoSansSC-Bold"), ("NotoSerifCJK-Regular", "NotoSerifCJK-Bold"),
            ("msyh", "msyhbd"), ("simhei", "simhei"), ("Hiragino Sans GB", "Hiragino Sans GB"), ("STHeiti Medium", "STHeiti Medium"), ("STHeiti Light", "STHeiti Medium"), ("Songti", "Songti"),
            ("PingFang", "PingFang"), ("wqy-microhei", "wqy-microhei"), ("wqy-zenhei", "wqy-zenhei"), ("YuGothM", "YuGothB"), ("malgun", "malgunbd"), ("AppleSDGothicNeo", "AppleSDGothicNeo"),
            ("ipag", "ipag"), ("Arial Unicode", "Arial Unicode"), ("unifont", "unifont")]

    def __init__(self, wanted):
        files = {}
        for folder in self.FOLDERS:
            for f in glob.glob(os.path.join(os.path.expanduser(folder), "**", "*.*"), recursive=True):
                stem, ext = os.path.splitext(os.path.basename(f))
                if ext.lower() in (".ttf", ".ttc", ".otf"):
                    files.setdefault(stem, f)
        self.chain = {False: [], True: []}              # {bold: [(name of the font, the characters it has)]}
        left = {c for c in wanted if not c.isspace() and not "\ue000" <= c <= "\uf8ff"}
        latin = next((p for p in self.LATIN if p[0] in files), None)
        for regular, bold in ([latin] if latin else []) + [p for p in self.MORE if p != latin]:
            if not left:
                break
            if regular not in files:
                continue
            has = self.add(files[regular], False, left)
            if has:
                if not (bold in files and self.add(files[bold], True, has)):
                    self.chain[True].append(self.chain[False][-1])
                left -= has
        if not latin and not self.chain[False]:
            for b, n in ((False, "Helvetica"), (True, "Helvetica-Bold")):
                self.chain[b].append((n, {chr(i) for i in range(32, 127)}))
        self.missing = left

    def add(self, path, bold, wanted):
        """Embed the font for these characters; gives those it has. TrueType outlines go in as they are; a
        font with PostScript outlines (Noto CJK, PingFang) is first made into a small TrueType font."""
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFError, TTFont
        name = "record%d%s" % (len(self.chain[bold]), "b" if bold else "")
        try:
            try:
                font = TTFont(name, path)
            except TTFError as e:
                if "postscript outlines" not in str(e).lower():
                    return set()
                small = self.to_truetype(path, wanted)
                if small is None:
                    return set()
                font = TTFont(name, small)
            has = {c for c in wanted if font.face.charToGlyph.get(ord(c))}      # (glyph 0 is the empty box: some Liberation Sans give it for a flat sign)
            if has:
                pdfmetrics.registerFont(font)
                self.chain[bold].append((name, has))
            return has
        except Exception as e:                          # (a font file that cannot be read is no reason to stop)
            print("   font %s not used: %s" % (os.path.basename(path), str(e)[:120]))
            return set()

    @staticmethod
    def to_truetype(path, wanted):
        try:
            from fontTools import subset
            from fontTools.pens.cu2quPen import Cu2QuPen
            from fontTools.pens.ttGlyphPen import TTGlyphPen
            from fontTools.ttLib import TTFont as FT, newTable
        except ImportError:
            print("   fontTools is missing (pip install fonttools): %s cannot be used" % os.path.basename(path))
            return None
        font = FT(path, fontNumber=0) if path.lower().endswith((".ttc", ".otc")) else FT(path)
        if not {ord(c) for c in wanted} & set(font.getBestCmap()):
            return None
        options = subset.Options()
        options.layout_features, options.notdef_outline, options.name_IDs = [], True, [1, 2, 4, 6]
        cut = subset.Subsetter(options)
        cut.populate(unicodes=[ord(c) for c in wanted] + [32])
        cut.subset(font)
        glyphs, order, drawn = font.getGlyphSet(), font.getGlyphOrder(), {}
        for g in order:
            pen = TTGlyphPen(glyphs)
            glyphs[g].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
            drawn[g] = pen.glyph()
        font["loca"], font["glyf"] = newTable("loca"), newTable("glyf")
        font["glyf"].glyphOrder, font["glyf"].glyphs = order, drawn
        m = font["maxp"]
        m.tableVersion = 0x00010000
        m.maxZones, m.maxTwilightPoints, m.maxStorage, m.maxFunctionDefs, m.maxInstructionDefs = 1, 0, 0, 0, 0
        m.maxStackElements, m.maxSizeOfInstructions, m.maxComponentElements = 0, 0, 0
        for t in ("CFF ", "CFF2", "VORG"):
            if t in font:
                del font[t]
        font.sfntVersion, font.flavor = "\000\001\000\000", None
        font["glyf"].compile(font)
        out = tempfile.NamedTemporaryFile(prefix="record_", suffix=".ttf", delete=False).name
        font.save(out)
        return out

    def runs(self, text, bold):
        """[(font name, a piece of the text)]: each character in the first font that has it."""
        out = []
        # (the note of a metronome mark is a character of a music font: left out)
        for c in re.sub(r" ?[\ue000-\uf8ff]+", "", text).replace("\u00a0", " "):
            f = out[-1][0] if c.isspace() and out else next((n for n, has in self.chain[bold] if c in has), None)
            if f is None:
                f, c = (self.chain[bold] or [("Helvetica", None)])[0][0], c if c.isspace() else "?"
            if out and out[-1][0] == f:
                out[-1][1] += c
            else:
                out.append([f, c])
        return out


class Page:
    """Text and simple tables on Letter pages, from top to bottom."""
    W, H, SIDE, TOP, FOOT = 612, 792, 54, 54, 50
    names = {}                          # the score's own measure numbers, where they are not 1, 2, 3 ... (score_shape.labels)
    NO_START = set(",.;:!?)]}\u3001\u3002\uff0c\uff1b\uff1a\uff1f\uff01\uff09\u201d\u2019\u300b\u300d")

    def __init__(self, path, fonts, title, size=None):
        from reportlab.pdfgen import canvas
        self.W, self.H = size or (self.W, self.H)
        from reportlab.pdfbase.pdfmetrics import stringWidth
        self.c, self.width, self.fonts, self.title, self.page = canvas.Canvas(path, pagesize=(self.W, self.H)), stringWidth, fonts, title, 1
        self.c.setTitle(title)
        self.y = self.H - self.TOP
        self.held = []                              # headings that wait for what stands under them, so that none ends a page

    def measure(self, text, size, bold):
        return sum(self.width(t, f, size) for f, t in self.fonts.runs(text, bold))

    def wrap(self, text, width, size, bold=False):
        """Lines no wider than this. A line breaks at a space, and between two characters of a script without spaces.
        The measures are named as the score numbers them."""
        lines, text = [], score_shape.relabel(str(text), self.names)
        for row in str(text).split("\n"):
            row = re.sub(r"\b(mm?\.) (?=\d)", "\\1\u00a0", row)      # ("mm. 12-13" stays on one line)
            units = re.findall(r"[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]| +|[^ \u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]+", row)
            line = ""
            for i, u in enumerate(units):
                after = units[i + 1] if i + 1 < len(units) and units[i + 1][0] in self.NO_START else ""
                if line and self.measure((line + u).rstrip() + after, size, bold) > width and u[0] not in self.NO_START:
                    lines.append(line.rstrip())
                    line = ""
                while self.measure(u, size, bold) > width and len(u) > 1:      # (a word wider than the column)
                    n = next(k for k in range(len(u) - 1, 0, -1) if k == 1 or self.measure(u[:k], size, bold) <= width)
                    lines.append(u[:n])
                    u = u[n:]
                line += u if line or not u.isspace() else ""
            lines.append(line.rstrip())
        return lines

    def put(self, x, y, text, size, bold=False, gray=0.0):
        self.c.setFillGray(gray)
        for f, t in self.fonts.runs(text, bold):
            self.c.setFont(f, size)
            self.c.drawString(x, y, t)
            x += self.width(t, f, size)

    def foot(self):
        self.put(self.SIDE, 30, self.title, 8, gray=0.45)
        n = str(self.page)
        self.put(self.W - self.SIDE - self.measure(n, 8, False), 30, n, 8, gray=0.45)

    def new_page(self):
        self.foot()
        self.c.showPage()
        self.page += 1
        self.y = self.H - self.TOP

    def room(self, height):
        if self.y - height < self.FOOT:
            self.new_page()
            return True
        return False

    def space(self, h):
        self.y -= h

    def text(self, text, size=9.5, bold=False, indent=0, gray=0.0, after=3, keep=0):
        lead = size * 1.35
        lines = self.wrap(text, self.W - 2 * self.SIDE - indent, size, bold)
        self.begin(min(len(lines), 3) * lead + keep)
        self.room(min(len(lines), 3) * lead + keep)
        for l in lines:
            self.room(lead)
            self.y -= lead
            self.put(self.SIDE + indent, self.y + 0.3 * size, l, size, bold, gray)
        self.y -= after

    def heading(self, text, level=1):
        self.held.append((text, level))

    def begin(self, height):
        """Before anything is printed: the headings that wait, on the next page with it where the first `height` points of it
        have no room under them here."""
        held, self.held = self.held, []
        if held and self.y - height - sum({0: 31, 1: 42, 2: 24}[level] for _, level in held) < self.FOOT:
            self.new_page()
        for text, level in held:
            self.draw_heading(text, level)

    def draw_heading(self, text, level):
        size = {0: 20, 1: 14, 2: 11}[level]
        self.y -= {0: 0, 1: 16, 2: 7}[level]
        self.text(text, size, True, after=2 if level else 4)
        if level == 1:
            self.c.setStrokeGray(0.55)
            self.c.setLineWidth(0.7)
            self.c.line(self.SIDE, self.y, self.W - self.SIDE, self.y)
            self.y -= 5

    def bullet(self, text, size=9.5):
        lead = size * 1.35
        lines = self.wrap(text, self.W - 2 * self.SIDE - 12, size)
        self.begin(min(len(lines), 2) * lead)
        self.room(min(len(lines), 2) * lead)
        for i, l in enumerate(lines):
            self.room(lead)
            self.y -= lead
            if not i:
                self.c.setFillGray(0.25)
                self.c.circle(self.SIDE + 4, self.y + 0.62 * size, 1.4, stroke=0, fill=1)
            self.put(self.SIDE + 12, self.y + 0.3 * size, l, size)
        self.y -= 2

    def table(self, head, rows, shares, size=9):
        """rows of texts; shares: the widths of the columns, as parts of the page's width."""
        full, lead, pad = self.W - 2 * self.SIDE, size * 1.3, 4
        widths = [full * s / float(sum(shares)) for s in shares]
        xs = [self.SIDE + sum(widths[:i]) for i in range(len(widths))]

        def row(cells, bold, shade):
            wrapped = [self.wrap(t, w - 2 * pad, size, bold) for t, w in zip(cells, widths)]
            while wrapped:
                fits = int((self.y - self.FOOT - 2 * pad) // lead)
                n = max(len(w) for w in wrapped)
                if n > fits and (n <= 12 or fits < 4):              # (a longer row is divided between two pages)
                    self.new_page()
                    if not bold and head:
                        row(head, True, True)
                    continue
                now, wrapped = [w[:fits] for w in wrapped], [w[fits:] for w in wrapped] if n > fits else []
                h = min(n, fits) * lead + 2 * pad - 2
                if shade:
                    self.c.setFillGray(0.92)
                    self.c.rect(self.SIDE, self.y - h, full, h, stroke=0, fill=1)
                for x, w in zip(xs, now):
                    for i, l in enumerate(w):
                        self.put(x + pad, self.y - pad - (i + 1) * lead + 0.36 * size, l, size, bold)
                self.y -= h
                self.c.setStrokeGray(0.8)
                self.c.setLineWidth(0.4)
                self.c.line(self.SIDE, self.y, self.W - self.SIDE, self.y)
        # (the head of a table, and a heading before it, stand with the first row: all of it, or four lines of a long one)
        first = max([len(self.wrap(str(t), w - 2 * pad, size)) for t, w in zip(rows[0], widths)] or [1]) if rows else 0
        height = ((first if first <= 12 else 4) * lead + 2 * pad) + (2 * lead + 2 * pad if head else 0)
        self.begin(height)
        if head:
            self.room(max(5 * lead, height))
            row(head, True, True)
        for r in rows:
            row([str(x) for x in r], False, False)
        self.y -= 6

    def save(self):
        self.begin(0)
        self.foot()
        self.c.save()


class Listener:
    """Takes everything a page is given and keeps its characters: which ones the fonts have to have."""
    def __init__(self):
        self.chars = set()

    def __getattr__(self, _):
        def note(*args, **kw):
            for x in args:
                self.chars |= set(json.dumps(x, ensure_ascii=False)) if isinstance(x, (str, list, tuple)) else set()
        return note


def phrases(piece, job_dir, used, talk, what):
    """The fixed phrases in the composer's language, from JOB/phrases.json: {} for English. Those that
    have no translation yet are written there, and the script stops until they are filled in."""
    language = (piece.get("language") or "English").strip()
    if language.lower() in ("english", "en"):
        return {}
    path = os.path.join(job_dir, "phrases.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    empty = [p for p in dict.fromkeys(used) if not str(have.get(p) or "").strip()]
    if empty:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(have, **{p: "" for p in empty}), f, ensure_ascii=False, indent=1)
        sys.exit("%s to be in %s: %d phrases in %s have no translation yet. Fill each in (short, as a musician says it), and run this again."
                 % (what, language, len(empty), path))
    return have


def safe_name(title):
    return re.sub(r"\s+", " ", re.sub(r"[^\w .()-]", "", title.replace("\u2019", "").replace("'", ""))).strip() or "Score"


def in_kinds(lines, rules):
    """The scripts' lines by kind: [(sentence, [cases])], and the lines no pattern fits."""
    kinds, other = {}, []
    for l in lines:
        for pattern, sentence, case in rules:
            m = re.match(pattern, l)
            if m:
                said = case.format(*[(g or "").strip() for g in m.groups()])
                kinds.setdefault(sentence, []).append(re.sub(r"\bmm\. (\d+)(?![\d, -])", r"m. \1", re.sub(r"(?:(?:italic|bold) )*[\d.]+ pt text", "text", said)))
                break
        else:
            other.append(l)
    order = {r[1]: i for i, r in enumerate(rules)}
    return sorted(((s, list(dict.fromkeys(c))) for s, c in kinds.items()), key=lambda k: order[k[0]]), other


def decisions(piece, parts, plans):
    """What the piece file decides, as rows for the record: (the cue lines in use, the landmarks, {part: rows}).
    who: "You", "AI" or "Rule"."""
    judged = piece.get("judged", [])
    touch = lambda j, a, b: min(j["measures"]) <= b and a <= max(j["measures"])
    say = lambda j: (j["decision"].rstrip(". "), "You" if j.get("confirmed") else "AI", j["reason"])
    lines = {}
    for name in parts:
        for c in plans[name].get("cues", []):
            a, b = min(c["measures"]), max(c["measures"])
            fits = [l for l in piece.get("cue_lines", []) if l["source"] == c["source"] and l["measures"][0] <= b and a <= l["measures"][1] and ("parts" not in l or name in l["parts"])]
            l = next((l for l in fits if "parts" in l), fits[0] if fits else None)
            key = (tuple(l["measures"]) if l else (a, b), c["label"], bool(l) and "parts" in l)
            if key not in lines:
                why = check_piece.reasons_for_line(piece, a, b, c["source"], c.get("staff"), [name], c["label"])
                who = ("You" if any(j.get("confirmed") for j in why) or l and not l.get("proposed") else "AI" if why else "Rule")
                lines[key] = dict(measures=key[0], label=c["label"], who=who, why="; ".join(dict.fromkeys(j["reason"] for j in why)), parts=[])
            if name not in lines[key]["parts"]:
                lines[key]["parts"].append(name)
    marks = []
    for l in piece.get("landmarks", []):
        a, b = l["measures"]
        why = [j for j in judged if j.get("part") == "landmarks" and touch(j, a, b)]
        marks.append((l["measures"], "You" if not l.get("proposed") or any(j.get("confirmed") for j in why) else "AI" if why else "Rule",
                      "; ".join(dict.fromkeys(j["reason"] for j in why))))
    own = {}
    for name in parts:
        rows = own.setdefault(name, [])
        mine = [j for j in judged if j.get("part") == name]
        for j in mine:
            rows.append((min(j["measures"]), "%s" % spans(j["measures"])) + say(j))
        told = lambda field, m: any(check_piece.about(j) == field and touch(j, m, m) for j in mine)
        for m, t in piece.get("text_remove", {}).get(name, []):
            if not told("text_remove", m):
                to = next((mv["to"] for mv in piece.get("text_move", []) if (mv["measure"], mv["text"]) == (m, t) and name in mv["from"]), None)
                rows.append((m, spans([m]), "Text left out", '"%s"' % t, "", (MOVED, ", ".join(to)) if to else ""))
        for m, beat, t in piece.get("dynamics_add", {}).get(name, []):
            if not told("dynamics_add", m):
                rows.append((m, spans([m]), "Dynamic from the PDF of the score, missing in its file", t, "", ""))
        for m, staff, beat, t in piece.get("clefs_add", {}).get(name, []):
            if not told("clefs_add", m):
                rows.append((m, spans([m]), "Clef from the PDF of the score, missing in its file", t, "", ""))
        for m, beat, t in piece.get("words_add", {}).get(name, []):
            if not told("words_add", m):
                rows.append((m, spans([m]), "Words added", '"%s"' % t, "", ""))
        for field, what in (("rest_breaks", "The rest is divided"), ("system_breaks", "New line"), ("page_breaks", "New page")):
            for m in piece.get(field, {}).get(name, []):
                if not told(field, m):
                    rows.append((m, spans([m]), what, "", "", ""))
        for m, change in piece.get("adjust", {}).get(name, {}).items():
            if not told("adjust", int(m)):
                rows.append((int(m), spans([int(m)]), "Cue written otherwise", ", ".join("%s %s" % (k, v) for k, v in change.items()), "", ""))
        rows.sort(key=lambda r: r[0])
    return sorted(lines.values(), key=lambda l: (l["measures"], l["label"])), marks, own


def on_the_stand(record, say=lambda phrase: phrase):
    """How the pages lie side by side: "1, 2-3, 4-5" where the turns come after the odd pages, "1-2, 3-4" where after the even ones."""
    n = record["pages"]
    if n < 3:
        return "1" if n == 1 else "1-2"
    first = 1 if record.get("odd_turns") else 2
    opens = [(1, first)] + [(p, min(p + 1, n)) for p in range(first + 1, n + 1, 2)]
    return ", ".join(([say("cover")] if record.get("cover") else []) + [str(a) if a == b else "%d-%d" % (a, b) for a, b in opens])


def with_cover(folder, name, record):
    """The PDF of a part as a player gets it, as bytes: with its cover page in front where it has one."""
    pdf = os.path.join(folder, name + ".pdf")
    if not record.get("cover"):
        with open(pdf, "rb") as f:
            return f.read()
    from pypdf import PdfReader, PdfWriter
    out, both = PdfWriter(), io.BytesIO()
    for f in (os.path.join(folder, "cover.pdf"), pdf):
        for page in PdfReader(f).pages:
            out.add_page(page)
    out.write(both)
    return both.getvalue()


def general_rows(piece, parts, say):
    """What holds for every part and is no cue: (topic, decision, who)."""
    who = lambda x: "Rule" if isinstance(x, dict) and x.get("proposed") else "You"
    asked = lambda key: "You" if key in piece and not (isinstance(piece[key], dict) and piece[key].get("proposed")) else "Rule"
    rows = []
    if piece.get("tempo_marks"):
        rows.append(("Tempo marks from the page of the score", ", ".join('"%s" (m. %d)' % (t, m) for m, _, t in piece["tempo_marks"]), "AI"))
    if piece.get("rehearsal_marks"):
        rows.append(("Rehearsal letters added", ", ".join("%s (m. %d)" % (t, m) for m, t in piece["rehearsal_marks"]), "AI"))
    if piece.get("page_turns") in ("odd-pages", "both-sides"):
        rows.append(("Page turns", say("after pages 1, 3, 5 in every part"), who(piece)))
    if piece.get("measures_counted_as_one", 1) != 1:
        rows.append(("Measures counted as one", str(piece["measures_counted_as_one"]), ""))
    pauses = [(g["measures"] if isinstance(g, dict) else g, who(g)) for g in piece.get("general_pauses", [])]
    for w in ("You", "Rule"):
        if [1 for _, x in pauses if x == w]:
            rows.append(("General pauses", "G.P. " + ", ".join(at(m) for m, x in pauses if x == w), w))
    for t in piece.get("tacet", []):
        if t["part"] in parts:
            rows.append(("Tacet to the end", "%s, m. %d" % (t["part"], t["measure"]), who(t)))
    for t in piece.get("text_for_all", []):
        why = next((j for j in piece.get("judged", []) if j.get("part") == "text" and min(j["measures"]) <= t["measure"] <= max(j["measures"])), None)
        rows.append(("Words for everyone", '"%s" (m. %d)%s' % (t["text"], t["measure"], ". " + why["reason"] if why else ""), "AI" if why and t.get("proposed") and not why.get("confirmed") else who(t)))
    for old, new in piece.get("text_replace", {}).items():
        text = new if isinstance(new, str) else new["text"]
        rows.append(("Words changed in every part", '"%s" > "%s"%s' % (old, text, "" if isinstance(new, str) or not new.get("except") else " (- %s)" % ", ".join(new["except"])), "You"))
    if piece.get("metronome_in_brackets"):
        rows.append(("Metronome marks in square brackets", say("left out" if piece["metronome_in_brackets"] == "leave out" else "kept"), "You"))
    together = piece.get("played_together")             # (what he answered: check_piece.together_settled)
    for text in sorted({together} if isinstance(together, str) else set((together or {}).values())):
        rows.append(("Notes one player cannot play together", text if isinstance(together, str) else "%s: %s" % (", ".join(n for n in together if together[n] == text), text), "You"))
    for name, v in piece.get("percussion", {}).items():
        if name in parts and v.get("header"):
            rows.append(("Percussion", "%s: %s" % (name, v["header"]), who(v)))
    for name, v in (piece.get("harp_pedals") or {}).items():
        if name in parts:
            rows.append(("Harp pedals", "%s: %s" % (name, draft_plan.pedal_words(v["pedals"] if isinstance(v, dict) else v)), who(v)))
    for f in piece.get("footnotes", []):
        if f.get("part") in parts:
            rows.append(("Footnotes", "%s, m. %d: %s" % (f["part"], f["measure"], f["text"]), ""))
    for j in piece.get("judged", []):                   # what the AI decided on anything else for all parts
        if check_piece.about(j) not in ("cue_lines", "landmarks", "text") and j.get("part") not in [p["name"] for p in piece["parts"]]:
            what = ('"%s" (%s): ' % (j["text"], at(j["measures"])) if j.get("text") else at(j["measures"]) + ": ") + j["decision"]
            rows.append(("Text over rests" if check_piece.about(j) == "text_remove" else "Other decisions", "%s. %s" % (what.rstrip(". "), j["reason"]), "You" if j.get("confirmed") else "AI"))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("piece")
    ap.add_argument("job_dir")
    ap.add_argument("--style", required=True)
    ap.add_argument("--layout", choices=("planned", "greedy"), default="planned", help="as it was given to make_parts.py")
    a = ap.parse_args()
    try:
        import reportlab                                                                                            # noqa: F401
    except ImportError:
        sys.exit("reportlab is missing: pip install reportlab")
    root = make_part.read_score(a.score)
    Page.names = score_shape.labels(root)
    piece = json.load(open(a.piece, encoding="utf-8"))
    found, lines = check_piece.report(piece, root)
    if found:
        sys.exit("\n".join(lines) + "\nstopped: correct the piece file first")
    if not piece.get("answered") or not (piece.get("answer") or "").strip():
        sys.exit("NOTHING IS PACKED: the composer has not answered yet.\n"
                 "Send him the draft of the parts (draft_pdf.py) and the questions in one message (SKILL.md, step 3) and end your turn there. When he has answered, "
                 "record it in the piece file: \"answered\" (\"defaults\", \"partly\" or \"all\") and \"answer\" (his own words, copied from his message, not yours). "
                 "The order to make the parts is no answer: it came before the questions.")
    wanted = piece.get("only") or [p["name"] for p in piece["parts"] if "skip" not in p and not p.get("in")]
    source, records, plans, wrong = make_parts.source_mark(a.score, a.style, a.layout), {}, {}, []
    for name in wanted:                                 # every part is there, made from what the piece file says now, its notes checked
        folder = os.path.join(a.job_dir, draft_plan.file_name(name))
        base = os.path.join(folder, draft_plan.file_name(name))
        need = [os.path.join(folder, x) for x in ("record.json", "made_from.txt", "plan.json")] + [base + e for e in (".pdf", ".mscz", ".musicxml")]
        if not all(os.path.exists(f) for f in need):
            wrong.append("%s: not made yet" % name)
            continue
        plan, _ = draft_plan.draft(root, piece, name)
        if open(need[1], encoding="utf-8").read().strip() != make_parts.plan_mark(source, plan):
            wrong.append("%s: made before the last change of the piece file, the score, the style or the scripts" % name)
            continue
        records[name], plans[name] = json.load(open(need[0], encoding="utf-8")), json.load(open(need[2], encoding="utf-8"))
        if records[name].get("failed"):
            wrong.append("%s: its notes do not agree with the score, or it was not rendered (its check.txt and review.md)" % name)
        elif os.path.getmtime(need[0]) < os.path.getmtime(a.piece):
            wrong.append("%s: its record is older than the piece file" % name)
    if wrong:
        sys.exit("NOTHING IS PACKED. Run make_parts.py again (it renders only what has changed):\n  " + "\n  ".join(wrong))

    talk, used = {}, []

    def say(phrase):
        used.append(phrase)
        return talk.get(phrase) or phrase

    block = piece.get("title_block") or {}
    title = " ".join(x for x in (block.get("title"), block.get("movement")) if x) or os.path.splitext(os.path.basename(a.score))[0]
    cue_lines, marks, own = decisions(piece, wanted, plans)
    seen = piece.get("seen", [])

    def everyone(names):
        """The parts a row is about: "all", "all but ..." where that is shorter, or their names."""
        others = [n for n in wanted if n not in names]
        if not others and len(wanted) > 1:
            return say("all")
        return "%s %s" % (say("all but"), ", ".join(others)) if 0 < len(others) < len(names) / 2 and len(names) > 3 else ", ".join(names)

    def write(page):
        rows = general_rows(piece, wanted, say)
        page.heading(title, 0)
        page.text("%s%s" % (say("Record of decisions"), ". " + block["composer"] if block.get("composer") else ""), 11, gray=0.3, after=8)
        covers = sum(bool(records[n].get("cover")) for n in wanted)
        facts = [(say("Parts"), "%d. %s: %d%s" % (len(wanted), say("Pages"), sum(records[n]["pages"] for n in wanted), " + %d (%s)" % (covers, say("cover pages")) if covers else "")),
                 (say("Paper"), PAPERS[piece.get("paper", "10x13")]), (say("Made from"), os.path.basename(a.score))]
        facts.append((say("Made with"), check_piece.version()))
        if piece.get("checked_against"):
            facts.append((say("Checked against"), piece["checked_against"]))
        facts.append((say("How you answered"), "\u201c%s\u201d" % piece["answer"].strip()))
        if piece.get("delegated"):
            facts.append((say("The cues were left to the AI"), "; ".join("\u201c%s\u201d" % v for v in piece["delegated"].values())))
        page.table(None, facts, (1, 3.6))
        page.text(say(next(p for p in HEAD if p.startswith('"You"'))), 9, gray=0.25, after=4)

        page.heading(say("Printing and page turns"))
        page.text(" ".join([say("Pages with a dash between them lie side by side.")]
                           + [say(next(p for p in HEAD if p.startswith('"cover"')))] * any(records[n].get("cover") for n in wanted)
                           + [say(next(p for p in HEAD if p.startswith("A part of two pages")))] * any(records[n]["pages"] == 2 for n in wanted)), 9, gray=0.25, after=3)
        page.table([say("Part"), say("Pages"), say("On the stand"), say("Rest at the page turns, in seconds")],
                   [(n, str(records[n]["pages"]), on_the_stand(records[n], say),
                     "; ".join("%s %d: %s" % (say("after page"), p, ("%.1f" % s).replace(".0", "") if s else say("none")) for p, s in records[n].get("turns_at") or []) or say("no turn")) for n in wanted],
                   (1.6, 0.6, 1.5, 3))

        page.heading(say("Look at this first"))
        asked = {}                                      # {(sentence, the cases): the parts}
        for n in wanted:
            kinds, other = in_kinds(records[n]["settle"], SETTLE)
            other = [l for l in other if "not confirmed" not in l]
            for s, cases in ([(HEAD_FAULTS, records[n]["faults"])] if records[n]["faults"] else []) + kinds + ([(HEAD_OTHER, other)] if other else []):
                asked.setdefault((s, "; ".join(cases)), []).append(n)
        order = {s: i for i, s in enumerate([HEAD_FAULTS] + [r[1] for r in SETTLE] + [HEAD_OTHER])}
        last = None
        for (s, cases), names in sorted(asked.items(), key=lambda k: order[k[0][0]]):
            if s != last:
                page.space(3)
                page.text(say(s), 9.5, True, after=1, keep=16)
                last = s
            page.bullet("%s: %s" % (everyone(names), cases))
        if not asked and not [x for x in seen if not x.get("part")]:
            page.text(say("Nothing is open."))
        for x in [x for x in seen if not x.get("part")]:
            page.bullet((at(x["measures"]) + ": " if x.get("measures") else "") + x["text"])

        page.heading(say("Decided for all parts"))
        cued = {l["label"] for l in cue_lines}          # (only the names that stand in a cue of these parts)
        names = [(p["name"], p["label"]) for p in piece["parts"] if p.get("label") in cued and p["label"] != p["name"]]
        page.table([say("Topic"), say("Decision"), say("Decided by")],
                   ([(say("Name in cues"), ", ".join("%s = %s" % (l, n) for n, l in names), "")] if names else []) + [(say(t), d, say(w) if w else "") for t, d, w in rows], (1.3, 4, 0.8))
        page.heading(say("Which instrument is cued"), 2)
        if cue_lines:
            page.table([say("Measures"), say("Cue from"), say("Decided by"), say("Reason"), say("For the parts")],
                       [(spans(l["measures"]), l["label"], say(l["who"]), l["why"], everyone(l["parts"])) for l in cue_lines], (0.8, 0.95, 0.95, 2.9, 1.6))
        else:
            page.text(say("No cues."))
        if marks:
            page.heading(say("Where long rests get a cue"), 2)
            plain = [spans(m) for m, w, why in marks if not why]
            if plain:
                page.text("%s: %s" % (say("Measures"), ", ".join(plain)))
            if [1 for _, _, why in marks if why]:
                page.table([say("Measures"), say("Decided by"), say("Reason")], [(spans(m), say(w), why) for m, w, why in marks if why], (0.8, 0.8, 4.4))

        for n in wanted:
            r = records[n]
            page.heading("%s (%s: %d)" % (n, say("Pages"), r["pages"]))
            page.text("%s %s" % (say("Cues") + ":", "; ".join("%s %s" % (at(c["measures"]), c["label"]) for c in plans[n].get("cues", [])) or say("No cues.")))
            if own[n]:
                page.text(say("Decided for this part"), 9.5, True, after=2, keep=90)
                page.table([say("Measures"), say("Decision"), say("Decided by"), say("Reason")],
                           [(x[1], x[2] if len(x) == 5 else "%s: %s" % (say(x[2]), x[3]) if x[3] else say(x[2])) + ((say(x[3]), x[4]) if len(x) == 5 else ("", "")) for x in own[n]],
                           (0.8, 2.3, 0.95, 2.95))
            kinds, other = in_kinds([l for l in r["look"] if not l.startswith("one player on ")], BY_EYE)
            mine = [x for x in seen if x.get("part") == n]
            if kinds or other or mine:
                page.text(say("Look at these places on the page"), 9.5, True, after=2, keep=16)
                for s, cases in kinds + ([(HEAD_OTHER, other)] if other else []):
                    page.bullet(told(say(s), "; ".join(cases)))
                for x in mine:
                    page.bullet("%s: %s%s" % (say("Seen on the pages by the AI"), at(x["measures"]) + ": " if x.get("measures") else "", x["text"]))
        left = [n for n in [p["name"] for p in piece["parts"] if not p.get("in")] if n not in wanted]
        if left:
            page.heading(say("Not made"))
            page.text(", ".join(left))
        page.save()

    # the fonts have to cover what the record says: it is written once to collect its characters
    listener = Listener()
    write(listener)
    talk.update(phrases(piece, a.job_dir, used, talk, "The record is"))
    listener.chars |= set(json.dumps(talk, ensure_ascii=False))
    fonts = Fonts(listener.chars | set("0123456789"))
    if fonts.missing:
        print("no font on this machine has these characters, they are printed as \"?\": %s" % " ".join(sorted(fonts.missing)))
    record = os.path.join(a.job_dir, "Record of decisions.pdf")
    page = Page(record, fonts, "%s. %s, %s" % (title, say("Record of decisions"), datetime.date.today().isoformat()))
    write(page)

    top = "%s - Parts" % safe_name(title)
    out = os.path.join(a.job_dir, top + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(record, "%s/Record of decisions.pdf" % top)
        for n in wanted:
            f = draft_plan.file_name(n)
            for ext, folder in ((".pdf", "PDF"), (".mscz", "MuseScore"), (".musicxml", "MusicXML")):
                inside = "%s/%s/%s%s" % (top, folder, re.sub(r'[\\/:*?"<>|]', "", n).strip(), ext)
                if ext == ".pdf":
                    z.writestr(inside, with_cover(os.path.join(a.job_dir, f), f, records[n]), zipfile.ZIP_DEFLATED)
                elif ext == ".musicxml" and Page.names:
                    with open(os.path.join(a.job_dir, f, f + ext), "rb") as x:
                        z.writestr(inside, score_shape.as_in_the_score(x.read(), Page.names), zipfile.ZIP_DEFLATED)
                else:
                    z.write(os.path.join(a.job_dir, f, f + ext), inside)
            for x in ("review.md", "record.json", "check.txt", "plan.json", "made_from.txt", "layout.json"):
                z.write(os.path.join(a.job_dir, f, x), "%s/For the AI/%s/%s" % (top, f, x))
        for x in (a.piece, os.path.join(a.job_dir, "review.md"), os.path.join(a.job_dir, "phrases.json"), os.path.join(a.job_dir, "survey", "questions.md")):
            if os.path.exists(x):
                z.write(x, "%s/For the AI/%s" % (top, os.path.basename(x)))
        z.writestr("%s/For the AI/README.txt" % top, "To change something in these parts later: give an AI the skill \"Score to Stand\" (score-to-stand), the score and this zip, "
                   "and say what you want changed. piece.json holds every decision; the parts are made from it.\nMade with %s.\n" % check_piece.version())
    print("written: %s (%d pages)\nwritten: %s (%d parts)" % (record, page.page, out, len(wanted)))
    print("Look at the record once (every page as an image), then give the composer the zip: it holds every part, also those that have not changed since he saw them.")


HEAD_FAULTS = next(p for p in HEAD if p.startswith("Faults the scripts"))
HEAD_OTHER = "Other remarks of the scripts"
if __name__ == "__main__":
    main()
