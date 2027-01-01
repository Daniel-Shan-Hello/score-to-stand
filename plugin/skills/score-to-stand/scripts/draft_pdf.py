"""The draft the composer looks at while he answers the questions: one PDF with every part.

    python3 scripts/draft_pdf.py SCORE.musicxml JOB/piece.json JOB --style styles/house-style.mss

writes JOB/TITLE - Draft.pdf. A composer cannot judge a question about a measure of a part he has
never seen, so the questions and the parts go to him together (SKILL.md, step 3).

    first pages     what this is, the questions, each with the AI's proposal and the places it is about
                    (part, measure, page of this file), and a table of the parts: where each begins, which
                    of its pages lie side by side, after which it turns and how long the player rests there
    then the parts  as they stand now, with their cover pages. Every page says at its foot that it is a
                    draft, and whose, and whether the player turns after it. A place a question is about
                    is coloured, with the number of the question beside it

The questions stand in the piece file, written by the AI, in the order in which they are asked:

    "ask": [{"text": "Which paper will the parts be printed on?", "proposal": "10 x 13 in"},
            {"text": "Is the English Horn the line to cue here?", "proposal": "yes",
             "places": [["Flute", 88], ["Bassoon", 28, 29]]}]

"places" is left out for a question about no single place: [part, measure] or [part, first, last].
The script prints the questions as text too, with the page numbers, for the message: the numbers in
the message and in the PDF have to be the same. Parts that are not made yet are named as missing;
a part whose notes do not agree with the score, or that is older than the piece file, stops it.
"language" in the piece file: as for the record of decisions (deliver.py).
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_piece
import deliver
import draft_plan
import make_part
import make_parts
import pdf_pages
import score_marks
import score_shape

PHRASES = ["Draft of the parts", "Questions", "Our proposal", "Parts in this file", "Not made yet", "from page {}", "page {}",
           "This is a draft to look at while you answer. It is not for players: nothing in it is final, and the parts are made again after your answer.",
           "Where a question is about a place in a part, that place is coloured on the page, with the number of the question beside it.",
           "Page turns", "Part", "Begins on page", "On the stand", "Rest at the page turns", "after page {}: {} seconds", "after page {}: no rest", "no turn", "cover",
           "Pages with a dash between them lie side by side, and the player turns where there is a comma. \"cover\": the part has a cover page in front, so that its pages lie like "
           "this printed on both sides of the paper, on one side, or bound.",
           "the player turns here: {} seconds of rest", "the player turns here: no rest",
           "DRAFT, not for players", "m. {}", "mm. {}", "Rehearsal letters that are not in your score",
           "The AI has added these letters to the parts, so that long rests can be found and cued: {}. If you keep them, put the same letters into your score. If you do not want them, say so, and the parts are made without."]

LETTERS = next(p for p in PHRASES if p.startswith("The AI has added"))


def systems_on_the_pages(layout):
    """[[(first measure, last measure, [where each printed measure or rest begins])]], page by page."""
    rests = {a: n for a, n in layout.get("multirests", [])}
    pages = []
    for key in sorted(layout["systems"], key=lambda k: int(k.split()[-1])):
        rows = []
        for text in layout["systems"][key]:
            a, z = ([int(x) for x in text.split("-")] * 2)[:2]
            units, m = [], a
            while m <= z:
                units.append(m)
                m += rests.get(m, 1)
            rows.append((a, z, units))
        pages.append(rows)
    return pages


def percussion_systems(page):
    """The systems of a page of a percussion part, whose staff has one line, or five for a while: like
    score_marks.systems_of, which reads scores and takes a line that stands alone for no staff. A
    staff is told by the lines that begin at the left end of the systems; its line is the middle one."""
    pieces = {}
    for o in page.lines + page.rects:
        if o["height"] < 1.2 and o["width"] > 4:
            pieces.setdefault(round(o["top"], 1), []).append((o["x0"], o["x1"]))
    runs = []
    for y, row in pieces.items():
        row.sort()
        x0, x1 = row[0]
        for a, b in row[1:]:
            if a > x1 + 0.5:
                break
            x1 = max(x1, b)
        if x1 - x0 > 60:
            runs.append((y, x0, x1))
    if not runs:
        return []
    left = min(x0 for _, x0, _ in runs)
    at_left = [r for r in runs if r[1] < left + 1]
    above = [r for r in runs if r[0] < min(at_left)[0] - 30]       # the first system of page 1 is indented
    if above:
        at_left += [r for r in above if r[1] < min(x0 for _, x0, _ in above) + 1]
    staves = []
    for y, x0, x1 in sorted(at_left):
        if staves and y - staves[-1][-1][0] < 6:
            staves[-1].append((y, x0, x1))
        else:
            staves.append([(y, x0, x1)])
    out = []
    for lines in staves:
        y, x0, x1 = lines[len(lines) // 2]
        across = sorted(v["height"] for v in score_marks.verticals(page) if abs((v["top"] + v["bottom"]) / 2 - y) < 0.6 and 14 < v["height"] < 30)
        if across:                              # barlines: four staff spaces, half of them over the line
            space = across[len(across) // 2] / 4
            out.append([dict(top=y, bottom=y, x0=x0, x1=x1, lines=1, space=space)])
    return out


def boxes(pdf_path, layout, first, last):
    """Where the measures first to last stand in a part: [(page index, x0, top, x1, bottom)], from the top of
    the page. Where the barlines of a system cannot be read, the whole system is meant."""
    out = []
    with pdf_pages.open(pdf_path) as doc:
        for i, rows in enumerate(systems_on_the_pages(layout)):
            if i >= len(doc.pages) or not any(a <= last and z >= first for a, z, _ in rows):
                continue
            page = doc.pages[i]
            staves, space = score_marks.staves_of(page)
            groups = score_marks.systems_of(page, staves)
            if len(groups) != len(rows) and layout.get("percussion"):
                groups = percussion_systems(page)
                space = groups[0][0]["space"] if groups else space
            if len(groups) != len(rows):
                out.append((i, None, None, None, None))
                continue
            for (a, z, units), g in zip(rows, sorted(groups, key=lambda g: g[0]["top"])):
                if a > last or z < first:
                    continue
                top, bottom, x0, x1 = g[0]["top"] - 8 * space, g[-1]["bottom"] + 5.5 * space, g[0]["x0"], g[0]["x1"]
                bars = score_marks.barlines_of(page, g)
                if len(bars) == len(units) + 1:
                    inside = [k for k, u in enumerate(units) if u <= last and (units[k + 1] - 1 if k + 1 < len(units) else z) >= first]
                    x0, x1 = bars[inside[0]]["right"], bars[inside[-1] + 1]["left"]
                out.append((i, x0, top, x1, bottom))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("piece")
    ap.add_argument("job_dir")
    ap.add_argument("--style", required=True)
    ap.add_argument("--layout", choices=("planned", "greedy"), default="planned", help="as it was given to make_parts.py")
    a = ap.parse_args()
    try:
        from pypdf import PdfReader, PdfWriter
        from reportlab.pdfgen import canvas
    except ImportError as e:
        sys.exit("%s is missing: pip install pypdf reportlab" % e.name)
    root = make_part.read_score(a.score)
    names = deliver.Page.names = score_shape.labels(root)
    own = dict(make_part.structure_of(root)["rehearsal"])       # (now, before the letters of the piece file are put into it)
    piece = json.load(open(a.piece, encoding="utf-8"))
    found, lines = check_piece.report(piece, root)
    if found:
        sys.exit("\n".join(lines) + "\nstopped: correct the piece file first")
    ask = piece.get("ask") or []
    if not ask:
        sys.exit("NO QUESTIONS IN THE PIECE FILE. Write them into \"ask\" first (the top of this script shows the shape, SKILL.md step 3 says what to ask).")
    wanted = piece.get("only") or [p["name"] for p in piece["parts"] if "skip" not in p and not p.get("in")]
    source, made, missing, wrong = make_parts.source_mark(a.score, a.style, a.layout), [], [], []
    for name in wanted:
        folder = os.path.join(a.job_dir, draft_plan.file_name(name))
        pdf = os.path.join(folder, draft_plan.file_name(name) + ".pdf")
        need = [os.path.join(folder, x) for x in ("record.json", "made_from.txt", "layout.json")]
        if not all(os.path.exists(f) for f in need + [pdf]):
            missing.append(name)
        elif json.load(open(need[0], encoding="utf-8")).get("failed"):
            wrong.append("%s: its notes do not agree with the score, or it was not rendered (its check.txt and review.md)" % name)
        elif open(need[1], encoding="utf-8").read().strip() != make_parts.plan_mark(source, draft_plan.draft(root, piece, name)[0]):
            wrong.append("%s: made before the last change of the piece file, the score, the style or the scripts" % name)
        else:
            record = json.load(open(need[0], encoding="utf-8"))
            made.append(dict(name=name, pdf=pdf, layout=json.load(open(need[2], encoding="utf-8")), pages=len(PdfReader(pdf).pages), record=record,
                             lead=1 if record.get("cover") else 0, turns={p: s for p, s in record.get("turns_at") or []}))
    if wrong:
        sys.exit("NO DRAFT IS WRITTEN. Run make_parts.py again (it renders only what has changed):\n  " + "\n  ".join(wrong))
    if not made:
        sys.exit("NO DRAFT IS WRITTEN: no part is made yet (make_parts.py).")
    by_name = {p["name"]: p for p in made}

    used, talk = [], {}

    def say(phrase):
        used.append(phrase)
        return talk.get(phrase) or phrase

    block = piece.get("title_block") or {}
    title = " ".join(x for x in (block.get("title"), block.get("movement")) if x) or os.path.splitext(os.path.basename(a.score))[0]
    measures = lambda x: say("m. {}").format(deliver.spans([x[1]])) if len(x) < 3 or x[2] == x[1] else say("mm. {}").format(deliver.spans(x[1:3]))
    spots = {}                                          # {(part, first, last): boxes}
    for q in ask:
        for x in q.get("places", []):
            if x[0] in by_name:
                p = by_name[x[0]]
                spots[(x[0], x[1], x[-1])] = boxes(p["pdf"], p["layout"], x[1], x[-1])

    def place(x, begins):
        text = "%s, %s" % (x[0], measures(x))
        here = spots.get((x[0], x[1], x[-1]))
        return text + (" (%s)" % say("page {}").format(begins[x[0]] + by_name[x[0]]["lead"] + here[0][0]) if here else "")

    seconds = lambda s: ("%.1f" % s).replace(".0", "")
    added = ", ".join("%s (%s)" % (t, say("m. {}").format(deliver.spans([m]))) for m, t in piece.get("rehearsal_marks") or [] if own.get(m) != t)

    def front(page, begins):
        page.heading(title, 0)
        page.text(say("Draft of the parts") + (". " + block["composer"] if block.get("composer") else ""), 11, gray=0.3, after=8)
        page.text(say(next(p for p in PHRASES if p.startswith("This is a draft"))), 10, after=4)
        if spots:
            page.text(say(next(p for p in PHRASES if p.startswith("Where a question"))), 10, after=4)
        page.heading(say("Questions"))
        for i, q in enumerate(ask, 1):
            page.text("%d. %s" % (i, q["text"]), 10.5, True, after=1, keep=30)
            if q.get("proposal"):
                page.text("%s: %s" % (say("Our proposal"), q["proposal"]), 10, indent=14, after=1)
            if q.get("places"):
                page.text("; ".join(place(x, begins) for x in q["places"]), 10, indent=14, gray=0.3, after=1)
            page.space(5)
        if added:
            page.heading(say("Rehearsal letters that are not in your score"))
            page.text(say(LETTERS).format(added), 10)
            page.space(5)
        page.heading(say("Parts in this file"))
        page.text(say(next(p for p in PHRASES if p.startswith("Pages with a dash"))), 9, gray=0.25, after=3)
        page.table([say("Part"), say("Begins on page"), say("On the stand"), say("Rest at the page turns")],
                   [(p["name"], str(begins[p["name"]]), deliver.on_the_stand(p["record"], say),
                     "; ".join((say("after page {}: {} seconds").format(q, seconds(s)) if s else say("after page {}: no rest").format(q)) for q, s in sorted(p["turns"].items()))
                     or say("no turn")) for p in made], (1.6, 0.9, 1.4, 3))
        if missing:
            page.text("%s: %s" % (say("Not made yet"), ", ".join(missing)), 10)
        page.space(6)
        page.text(check_piece.version(), 8, gray=0.5)
        page.save()

    listener = deliver.Listener()
    front(listener, {p["name"]: 1 for p in made})
    say("DRAFT, not for players")
    for rests in [p["turns"].values() for p in made]:
        for s in rests:
            say("the player turns here: {} seconds of rest" if s else "the player turns here: no rest")
    talk.update(deliver.phrases(piece, a.job_dir, used, talk, "The draft is"))
    listener.chars |= set(json.dumps(talk, ensure_ascii=False)) | set("DRAFT, not for players \u00b7 /") | {c for p in made for c in p["name"]}
    fonts = deliver.Fonts(listener.chars | set("0123456789"))
    box = PdfReader(made[0]["pdf"]).pages[0].mediabox
    size, n = (float(box.width), float(box.height)), 1
    while True:                                         # the front pages name pages that come after them
        begins, at = {}, n + 1
        for p in made:
            begins[p["name"]], at = at, at + p["lead"] + p["pages"]
        buf = io.BytesIO()
        page = deliver.Page(buf, fonts, "%s. %s" % (title, say("Draft of the parts")), size)
        front(page, begins)
        if page.page == n:
            break
        n = page.page
    writer = PdfWriter()
    buf.seek(0)
    for pg in PdfReader(buf).pages:
        writer.add_page(pg)
    writer.add_outline_item(say("Questions"), 0)
    total = at - 1
    for p in made:
        writer_at = begins[p["name"]] - 1 + p["lead"]
        front_page = list(PdfReader(os.path.join(os.path.dirname(p["pdf"]), "cover.pdf")).pages) if p["lead"] else []
        for i, pg in enumerate(front_page + list(PdfReader(p["pdf"]).pages), -p["lead"]):
            w, h = float(pg.mediabox.width), float(pg.mediabox.height)
            marks = {}
            for k, q in enumerate(ask, 1):
                for x in q.get("places", []):
                    for b in spots.get((x[0], x[1], x[-1]), ()) if x[0] == p["name"] else ():
                        if b[0] == i:
                            marks.setdefault(b, []).append(k)
            over = io.BytesIO()                 # (over the page: MuseScore's PDF has a white ground that hides what lies under it)
            c = canvas.Canvas(over, pagesize=(w, h))
            c.saveState()
            c.setFillColorRGB(1.0, 0.85, 0.1)
            c.setFillAlpha(0.28)
            for (_, x0, top, x1, bottom), ks in marks.items():
                if x0 is not None:
                    c.rect(x0 + 1, h - bottom, x1 - x0 - 2, bottom - top, stroke=0, fill=1)
            c.restoreState()
            which = "%d/%d" % (i + 1, p["pages"]) if i >= 0 else say("cover")
            foot = "%s  \u00b7  %s, %s  \u00b7  %d/%d" % (say("DRAFT, not for players"), p["name"], which, writer_at + i + 1, total)
            if i + 1 in p["turns"]:
                s = p["turns"][i + 1]
                foot += "  \u00b7  " + (say("the player turns here: {} seconds of rest").format(seconds(s)) if s else say("the player turns here: no rest"))
            x = (w - sum(page.width(t, f, 8) for f, t in fonts.runs(foot, False))) / 2
            c.setFillColorRGB(0.75, 0.1, 0.1)
            for f, t in fonts.runs(foot, False):
                c.setFont(f, 8)
                c.drawString(x, 12, t)
                x += page.width(t, f, 8)
            taken = []
            for (_, x0, top, x1, bottom), ks in sorted(marks.items(), key=lambda t: (t[0][2] or 0, t[0][1] or 0)):
                cx, cy = (x0 + 7 if x0 is not None else 14, h - (top if top is not None else 40))
                for k in ks:
                    while any(abs(cx - tx) < 15 and abs(cy - ty) < 14 for tx, ty in taken):
                        cx += 15
                    taken.append((cx, cy))
                    c.setFillColorRGB(0.75, 0.1, 0.1)
                    c.circle(cx, cy, 6.5, stroke=0, fill=1)
                    c.setFillGray(1)
                    c.setFont("Helvetica-Bold", 8.5)
                    c.drawCentredString(cx, cy - 3, str(k))
            c.showPage()
            c.save()
            over.seek(0)
            pg.merge_page(PdfReader(over).pages[0])
            writer.add_page(pg)
        writer.add_outline_item(p["name"], writer_at - p["lead"])
    for pg in writer.pages:                             # (MuseScore writes its pages uncompressed: 21 of them take 4 MB, and half a MB so)
        pg.compress_content_streams()
    out = os.path.join(a.job_dir, "%s - Draft.pdf" % deliver.safe_name(title))
    with open(out, "wb") as f:
        writer.write(f)
    print("written: %s (%d pages: %d with the questions, then %d parts)\n" % (out, total, n, len(made)))
    print("THE QUESTIONS, for your message (the same numbers stand in the PDF):\n")
    for i, q in enumerate(ask, 1):
        print(score_shape.relabel("%d. %s%s%s" % (i, q["text"], " %s: %s%s" % (say("Our proposal"), q["proposal"], "." if q["proposal"][-1].isascii() and q["proposal"][-1].isalnum() else "") if q.get("proposal") else "",
                              " [%s]" % "; ".join(place(x, begins) for x in q["places"]) if q.get("places") else ""), names))
    if added:
        print(score_shape.relabel("\n%s: %s" % (say("Rehearsal letters that are not in your score"), say(LETTERS).format(added)), names))
    lost = ["%s m. %d" % (n_, m) for (n_, m, _), b in spots.items() if not b or b[0][1] is None]
    if lost:
        print("\nnot coloured on the page (the systems of the page could not be read): %s" % ", ".join(lost))
    if missing:
        print("\nnot made yet, and not in the draft: %s" % ", ".join(missing))
    print("\nLook at every page of the draft as an image. Then send the composer the message and this PDF, and END YOUR TURN: the parts are handed over "
          "after his answer, not before (SKILL.md, step 3).")


if __name__ == "__main__":
    main()
