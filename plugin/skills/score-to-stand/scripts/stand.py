"""What a finished part still needs for the stand: pages that end early, and the cover page.

render_part.py calls this last of all, when every mark has its place and no break changes any more.

A page that ends early. The plan lets a page end with a system or two fewer where that gives the
player time to turn (plan_layout.py). MuseScore moves the systems of such a page apart, but only
to `maxSystemSpread`, and leaves the rest of the page white. With one or two systems fewer than a
full page the systems are spread down to the foot of the page, where the pages beside it end as
well. With three fewer they would stand so far apart that the page falls to pieces and the eye
has a long way from line to line: there they keep MuseScore's distance, and the foot stays white.
So does the last page, where white means that the music is over.

The cover page. A part that turns after its even pages has pages 1 and 2 side by side. Printed on
both sides of the sheets, or bound, it has them so only with a page in front: the cover, with the
title, the composer and the part's name. It is a PDF of its own (cover.pdf beside the part);
deliver.py and draft_pdf.py put it in front. The pages of music keep their numbers, 1 for the
first, and the numbers change their corners, so that they stand at the outer edge.
"""
import os
import re

WIDEST = 1.4                # a page is spread to its foot where its systems then stand no farther apart than this times MuseScore's limit
FOOT_NEAR = 1.0             # staff spaces: a page that ends this near to the foot is left alone
COVER = (("title", 36), ("subtitle", 24), ("composer", 18), ("name", 24))      # the lines of the cover, and their size on 10 x 13 in
COVER_TOP, NAME_AT = 0.27, 0.5                  # where the title begins and where the part's name stands, in parts of the page's height
LINE_AFTER = {"title": 1.4, "subtitle": 1.6, "composer": 1.6}                  # a line and the white under it, in parts of its size
MM = 25.4


def value(mss, tag, otherwise=0.0):
    found = re.search(r"<%s>([-\d.]+)</%s>" % (tag, tag), mss)
    return float(found.group(1)) if found else otherwise


def pages_of(systems):
    pages = {}
    for s in systems:
        pages.setdefault(s[0]["page"], []).append(s)
    return pages


def foot_of(systems, mss, per_page):
    """Where the lowest staff of a full page ends, in points from the top: read from the full pages of
    the part; without one, worked out from the page and its margin as MuseScore does it."""
    full = [g[-1][0]["y1"] for p, g in pages_of(systems).items() if len(g) >= per_page]
    space = value(mss, "Spatium", 1.75) / MM * 72
    return max(full) if full else (value(mss, "pageHeight", 13.0) - value(mss, "pageOddBottomMargin", 0.5)) * 72 - value(mss, "staffLowerBorder", 7.0) * space


def spread(text, render, set_spacers, systems, mss, sp, per_page, held=None):
    """Spread the pages that end early to the foot. held: {page: how far its last system stays above the
    foot, because a footnote has its place under it}. render(text) -> (pdf, systems) and set_spacers are
    render_part.py's. Returns (the text, the systems, [pages spread]); where anything but the
    distances changes, the part as it was."""
    pages, foot = pages_of(systems), foot_of(systems, mss, per_page)
    most, target = WIDEST * value(mss, "maxSystemSpread", 28.0) * sp, {}
    done = []
    for page, group in sorted(pages.items()):
        lack = foot - (held or {}).get(page, 0.0) - group[-1][0]["y1"]
        if page == max(pages) or len(group) < 2 or lack < FOOT_NEAR * sp:
            continue
        steps = [b[0]["y"] - a[0]["y"] + lack / (len(group) - 1) for a, b in zip(group, group[1:])]
        if max(d - (a[0]["y1"] - a[0]["y"]) for d, a in zip(steps, group)) > most:
            continue
        target.update({a[0]["first"]: d for a, d in zip(group, steps)})
        done.append(page)
    if not target:
        return text, systems, []
    order = [(s[0]["first"], s[0]["page"]) for s in systems]
    height = {s[0]["first"]: s[0]["y1"] - s[0]["y"] for s in systems}
    gaps, now = {m: (d - height[m]) / sp for m, d in target.items()}, systems
    for _ in range(3):                          # (a staff of one line has no height to MuseScore: the first distance can be off)
        out = set_spacers(text, gaps)
        _, now = render(out)
        if [(s[0]["first"], s[0]["page"]) for s in now] != order:
            _, now = render(text)
            return text, now, []
        off = 0.0
        for a, b in zip(now, now[1:]):
            if a[0]["first"] in target:
                err = target[a[0]["first"]] - (b[0]["y"] - a[0]["y"])
                gaps[a[0]["first"]] += err / sp
                off = max(off, abs(err))
        if off < 0.8:
            break
    if off > 3:                                 # the distances did not take: the page as MuseScore made it
        _, now = render(text)
        return text, now, []
    return out, now, done


def turned_corners(style, folder):
    """The style with the page numbers in the other corners: page 2 then lies on the right."""
    mss = open(style, encoding="utf-8").read()
    for a, b in (("evenHeaderL", "evenHeaderR"), ("oddHeaderL", "oddHeaderR")):
        x, y = (re.search(r"<%s>(.*?)</%s>" % (t, t), mss, re.S) for t in (a, b))
        if not x or not y:
            return style
        for tag, what in ((a, y.group(1)), (b, x.group(1))):
            mss = re.sub(r"<%s>.*?</%s>" % (tag, tag), lambda m: "<%s>%s</%s>" % (tag, what, tag), mss, flags=re.S)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, os.path.splitext(os.path.basename(style))[0] + ".cover.mss")
    with open(path, "w", encoding="utf-8") as f:
        f.write(mss)
    return path


def cover(text, style, run, work, pdf):
    """The cover page as `pdf`, set by MuseScore in the fonts of the part. text: the finished .mscx, whose
    title block it repeats; run(style, source, [output]) starts MuseScore. Returns the lines it shows."""
    start = text.index('<Staff id="', text.rindex("</Part>"))
    block = re.search(r"<VBox>.*?</VBox>", text[start:], re.S)
    lines = {}
    for style_name, words in re.findall(r"<Text>.*?<style>(\w+)</style>.*?<text>(.*?)</text>", block.group(0) if block else "", re.S):
        words = re.sub(r"<font size=\"[^\"]*\"/>", "", words)
        if style_name == "poet":                # the part's name; a percussion part has the list of its instruments under it
            lines["name"] = re.split(r"<br/>|\n", words)[0].rstrip(": ")
        else:
            lines.setdefault(style_name, words)
    mss = open(style, encoding="utf-8").read()
    tall = value(mss, "pageHeight", 13.0)
    smaller = min(1.0, value(mss, "titleFontSize", 36.0) / 36.0)
    box, at, wide = "", COVER_TOP * tall, value(mss, "pagePrintableWidth", 9.0) * 72
    for key, size in COVER:
        if not lines.get(key):
            continue
        rows = re.split(r"<br/>|\n", lines[key])
        longest = max(len(re.sub(r"<[^>]*>|&\w+;", "x", row)) for row in rows)
        size = max(12, round(min(size * smaller, wide / (0.55 * longest))))            # (0.55: the width of a letter in parts of its size, on the wide side)
        at = max(at, NAME_AT * tall) if key == "name" else at
        box += ('<Text><style>title</style><align>center,top</align><offset x="0" y="%.1f"/><size>%g</size><text><font size="%g"/>%s</text></Text>'
                % ((at - value(mss, "pageOddTopMargin", 0.5)) * MM, size, size, "<br/>".join(rows)))
        at += size * (1.2 * (len(rows) - 1) + LINE_AFTER.get(key, 1.4)) / 72
    # one page with the frame alone; the measure a score has to have goes to the next page, which is dropped
    page = ('<VBox><height>%.0f</height><LayoutBreak><subtype>page</subtype></LayoutBreak>%s</VBox>' % ((tall - 2) * MM / value(mss, "Spatium", 1.75), box)
            + "<Measure><voice><Rest><durationType>measure</durationType><duration>4/4</duration></Rest></voice></Measure>")
    head = text[:start] + '<Staff id="1">' + page
    for n in range(2, text[start:].count('<Staff id="') + 1):
        head += '</Staff><Staff id="%d"><Measure><voice><Rest><durationType>measure</durationType><duration>4/4</duration></Rest></voice></Measure>' % n
    os.makedirs(work, exist_ok=True)
    source, both = os.path.join(work, "cover.mscx"), os.path.join(work, "cover.pdf")
    with open(source, "w", encoding="utf-8") as f:
        f.write(head + "</Staff></Score></museScore>\n")
    run(style, source, [both])
    from pypdf import PdfReader, PdfWriter
    out = PdfWriter()
    out.add_page(PdfReader(both).pages[0])
    with open(pdf, "wb") as f:
        out.write(f)
    return [re.sub(r"<[^>]*>", "", lines[key]) for key, _ in COVER if lines.get(key)]
