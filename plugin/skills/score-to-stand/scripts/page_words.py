"""Words that stand on the pages of a score PDF and nowhere in its MusicXML.

score_marks.py lays page and file side by side mark by mark, but only where it can read the music
font of the PDF. Words can be read in every vector PDF. An export loses some of them (Sibelius left
out "Allegro giusto" and the number of the metronome mark at the head of a score, Dorico a metronome
mark), and every part needs those. This says which words the file does not have at all, and on which
page they stand; where they belong is for whoever looks at the page.

    missing(score_xml_root, pdf_path)   [dict(page, text)]
"""
import collections
import re
import unicodedata

import pdf_pages
import score_marks

MOST = 24                       # so many are listed
SIGNS = set("\u0153\u0152\u2030\u02d9\u2122\u00d3\u2211\u00e6\u0178\u02d8\u221e\u222b\u2039\u203a\u02c6\u2260\u2248\u0192\u03c0\u220f")        # what the notes, rests and signs of the older music fonts read as


def plain(text):
    """Letters and digits of a word, small, without accents."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text.lower() if c.isalnum())


def of_file(root):
    """Every text of the file: its words, all of it run together (a program cuts a word into pieces), and the words
    and numbers of its tempo marks."""
    texts = []
    for e in root.iter():
        if e.tag in ("words", "rehearsal", "credit-words", "part-name", "part-abbreviation", "display-text", "text", "creator", "rights", "work-title",
                     "movement-title", "group-name", "group-abbreviation", "instrument-name", "per-minute", "other-dynamics", "encoding-date", "fret", "other-notation"):
            texts.append(e.text or "")
        elif e.tag == "sound" and e.get("tempo"):
            continue
    split = lambda ts: {plain(w) for t in ts for w in re.split(r"[\s\-\u2013/=]+", t)}
    numbers = split([e.text or "" for tag in ("words", "per-minute") for e in root.iter(tag)])
    return split(texts), "".join(plain(t) for t in texts), numbers


def name_of(char):
    """The name of a character's font without the mark of its subset (Finale's PDFs have one subset for every page)."""
    return char["fontname"].split("+")[-1]


def music_fonts(pages):
    """The names of the fonts that draw the music: known ones, and those of which a good part of the characters is no letter
    a text would use. Counted over the whole score: its first pages may be a cover and a list of instruments."""
    odd, all_ = collections.Counter(), collections.Counter()
    for page in pages:
        for c in page.chars:
            f = name_of(c)
            all_[f] += 1
            if c["text"][:1] in SIGNS or "\uE000" <= (c["text"][:1] or " ") <= "\uF8FF":
                odd[f] += 1
    known = score_marks.MUSIC_FONTS + score_marks.SMUFL_FONTS
    return {f for f in all_ if odd[f] > 0.15 * all_[f] or f.startswith(known) and "Text" not in f and odd[f]}


def missing(root, pdf_path):
    """[dict(page, text)]: the words of the page, line by line, that the file has nowhere. What stands on most pages (the
    running head, the foot), single letters and the numbers of measures are left out; a page of text is one entry."""
    words, run, numbers = of_file(root)
    found, on = [], collections.defaultdict(set)
    with pdf_pages.open_own(pdf_path) as pdf:
        pages = list(pdf.pages)
        music = music_fonts(pages)
        for n, page in enumerate(pages, 1):
            lines, here = {}, []
            for w in page.filter(lambda o: o.get("object_type") != "char" or name_of(o) not in music).extract_words():
                lines.setdefault(round(w["bottom"] / 2), []).append((w["x0"], w["x1"], w["text"]))
            for _, ws in sorted(lines.items()):
                group = []
                for x0, x1, text in sorted(ws) + [(float("inf"), float("inf"), "")]:
                    if group and x0 - group[-1][1] > 12:
                        said = [t for _, _, t in group]
                        if any(unknown(t, said, words, run, numbers) for t in said):
                            line = " ".join(said)
                            if n not in on[line]:
                                here.append(dict(page=n, text=line))
                            on[line].add(n)
                        group = []
                    group.append((x0, x1, text))
            found += here if len(here) <= 8 else [dict(page=n, text="%s ... (%d lines of text)" % (here[0]["text"][:60], len(here)), lines=len(here))]
    out, seen = [], set()
    for f in found:
        if f["text"] not in seen and not (len(on.get(f["text"], ())) > 2 and len(on[f["text"]]) > len(pages) / 2):
            out.append(f)
        seen.add(f["text"])
    return out[:MOST]


def unknown(text, line, words, run, numbers):
    """Whether a word of the page is one the file does not have."""
    key = plain(text)
    if key.isdigit():                           # the number of a metronome mark; no other number
        return bool(re.search(r"=\s*(?:c\.?\s*|ca\.?\s*)?%s\b" % key, " ".join(line))) and 2 <= len(key) <= 3 and key not in numbers
    letters = [c for c in key if c.isalpha()]
    if len(letters) < 4 or len(letters) < len(key):
        return False
    return key not in words and key not in run
