"""Split a score file that holds several movements into one file per movement.

The other scripts need every measure of a file to have a number of its own. A file whose measure
numbers start again (a second movement that begins at 1 again) holds several movements, and the
parts of a piece are made movement by movement (house style, section 8): each movement is a
job of its own, with its own piece file and its own folder of parts.

The exception is the composer's: movements that run on without a break (attacca) belong in ONE
part, so that the player does not change booklets in the middle of the music. The scripts cannot
make such a part yet. This script says what it sees at each join (the barline that ends the
movement, a fermata, the word "attacca"); where the movements run on, tell the composer before
making the parts separately.

Each movement after the first gets, in its first measure, what is in force there (divisions, key,
time signature, clefs, transposition, staves), and the credits of the page it begins on (its
title). With --score-pdf the PDF is cut at the same pages, if the file says where its pages
begin and the PDF has as many pages; otherwise say the pages with --pages.

Usage:
    python3 split_movements.py SCORE.musicxml OUT_PREFIX [--score-pdf SCORE.pdf] [--pages 1-7,8-17]
        ->  OUT_PREFIX.1.musicxml, OUT_PREFIX.2.musicxml, ... (and OUT_PREFIX.1.pdf, ...)
    python3 split_movements.py SCORE.musicxml --look
        only says what the file holds
"""
import argparse
import copy
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ATTR = ["divisions", "key", "time", "staves", "clef", "transpose", "staff-details"]


def number_of(m):
    found = re.match(r"\d+", m.get("number") or "")
    return int(found.group(0)) if found else None


def movements(root):
    """[(index of the first measure, index after the last)] in the first part: a new movement
    begins where the measure numbers start again."""
    first = root.find("part").findall("measure")
    starts, prev = [0], None
    for i, m in enumerate(first):
        n = number_of(m)
        if n is not None and prev is not None and n <= prev and not (n == prev and m.get("implicit") == "yes"):
            starts.append(i)
        if n is not None:
            prev = n
    return list(zip(starts, starts[1:] + [len(first)]))


def pages_of(root):
    """The page each measure of the first part is on, as far as the file marks new pages."""
    out, page = [], 1
    for m in root.find("part").findall("measure"):
        p = m.find("print")
        if p is not None and p.get("new-page") == "yes":
            page += 1
        out.append(page)
    return out


def join_report(root, bounds):
    """What stands at the end of each movement but the last: [text]."""
    out = []
    for k, (a, b) in enumerate(bounds[:-1], 1):
        style, fermata, words = set(), False, []
        for part in root.findall("part"):
            ms = part.findall("measure")
            for m in ms[max(a, b - 2):b]:
                words += [" ".join((w.text or "").split()) for w in m.iter("words") if re.search(r"attacca|segue", w.text or "", re.I)]
            last = ms[b - 1]
            style |= {bl.findtext("bar-style") for bl in last.findall("barline") if bl.get("location", "right") == "right" and bl.findtext("bar-style")}
            fermata = fermata or last.find(".//fermata") is not None
        final = "light-heavy" in style
        seen = ["a final barline" if final else "no final barline (%s)" % (", ".join(sorted(style)) or "a plain barline")]
        if fermata:
            seen.append("a fermata in its last measure")
        if words:
            seen.append("the words \"%s\"" % "\", \"".join(sorted(set(words))))
        runs_on = bool(words) or not final
        out.append("movement %d ends with %s: %s" % (k, ", ".join(seen),
                   "it seems to RUN ON into the next (attacca). Such movements belong in one part, which the scripts cannot make yet: tell the composer"
                   if runs_on else "it ends; the next movement is a job of its own"))
    return out


def state_before(part, idx):
    """The attributes in force at measure idx of a part: the last of each kind (a clef per staff)."""
    st = {}
    for m in part.findall("measure")[:idx]:
        for a in m.findall("attributes"):
            for e in a:
                st[(e.tag, e.get("number") if e.tag in ("clef", "staff-details") else None)] = e
    return st


def split(root, bounds, pages):
    """One score tree per movement, and the first credit words of each (its title)."""
    parts = root.findall("part")
    out = []
    for a, b in bounds:
        new = copy.deepcopy(root)
        for part, orig in zip(new.findall("part"), parts):
            ms = part.findall("measure")
            st = state_before(orig, a)
            for m in ms[:a] + ms[b:]:
                part.remove(m)
            if a and st:
                m0 = part.find("measure")
                at = m0.find("attributes")
                if at is None:
                    at = ET.Element("attributes")
                    m0.insert(next((i for i, e in enumerate(m0) if e.tag != "print"), 0), at)
                have = {(e.tag, e.get("number") if e.tag in ("clef", "staff-details") else None) for e in at}
                for key, e in st.items():
                    if key not in have and e.tag in ATTR:
                        at.append(copy.deepcopy(e))
                items = sorted(list(at), key=lambda e: ATTR.index(e.tag) if e.tag in ATTR else 99)
                for e in list(at):
                    at.remove(e)
                for e in items:
                    at.append(e)
        page0 = pages[a]
        for c in new.findall("credit"):
            if int(c.get("page", "1")) == page0:
                c.set("page", "1")
            else:
                new.remove(c)
        # (what names the movement: not the rights at the foot of the page, its number, or a name)
        words = [w.text.strip() for c in new.findall("credit") if c.findtext("credit-type") in (None, "title", "subtitle", "flow title")
                 for w in c.iter("credit-words") if w.text and w.text.strip() and not w.text.strip().isdigit()]
        if a and words:
            mv = new.find("movement-title")
            if mv is None:                  # its place: after <work> and <movement-number>
                mv = ET.Element("movement-title")
                new.insert(next((i for i, e in enumerate(new) if e.tag not in ("work", "movement-number")), 0), mv)
            mv.text = words[0]
        out.append((new, words))
    return out


def pdf_pages(path):
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return len(pdf.pages)
    except ImportError:
        info = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
        found = re.search(r"Pages:\s+(\d+)", info)
        return int(found.group(1)) if found else 0


def cut_pdf(path, first, last, out):
    """Pages first..last of a PDF into a new file (poppler's pdfseparate and pdfunite)."""
    if not (shutil.which("pdfseparate") and shutil.which("pdfunite")):
        raise SystemExit("pdfseparate and pdfunite (poppler-utils) are needed to cut the PDF")
    work = tempfile.mkdtemp(prefix="split_")
    subprocess.run(["pdfseparate", "-f", str(first), "-l", str(last), path, os.path.join(work, "p%04d.pdf")], check=True)
    pieces = sorted(os.path.join(work, f) for f in os.listdir(work))
    if len(pieces) == 1:
        shutil.copy(pieces[0], out)
    else:
        subprocess.run(["pdfunite"] + pieces + [out], check=True)
    shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("prefix", nargs="?")
    ap.add_argument("--look", action="store_true", help="only say what the file holds")
    ap.add_argument("--score-pdf")
    ap.add_argument("--pages", help="the pages of the PDF for each movement, as 1-7,8-17")
    a = ap.parse_args()
    root = ET.parse(a.score).getroot()
    bounds = movements(root)
    first = root.find("part").findall("measure")
    pages = pages_of(root)
    print("%d movement(s) in %s" % (len(bounds), a.score))
    for k, (x, y) in enumerate(bounds, 1):
        print("  %d: measures %s to %s (%d), beginning on page %d of the file" % (k, first[x].get("number"), first[y - 1].get("number"), y - x, pages[x]))
    for line in join_report(root, bounds):
        print("  " + line)
    if a.look or len(bounds) == 1:
        if len(bounds) == 1:
            print("one movement: nothing to split")
        return
    if not a.prefix:
        sys.exit("give OUT_PREFIX to write the movements, or --look")
    ranges = None
    if a.score_pdf:
        total = pdf_pages(a.score_pdf)
        if a.pages:
            ranges = [tuple(int(v) for v in r.split("-")) for r in a.pages.split(",")]
            if len(ranges) != len(bounds):
                sys.exit("--pages names %d ranges for %d movements" % (len(ranges), len(bounds)))
        elif pages[-1] == total:
            begins = [pages[x] for x, _ in bounds]
            ranges = [(p, (begins[i + 1] - 1) if i + 1 < len(begins) else total) for i, p in enumerate(begins)]
        else:
            print("  the PDF has %d pages and the file marks %d: the PDF is not cut (say the pages with --pages 1-7,8-17)" % (total, pages[-1]))
    for k, ((new, words), (x, y)) in enumerate(zip(split(root, bounds, pages), bounds), 1):
        out = "%s.%d.musicxml" % (a.prefix, k)
        ET.ElementTree(new).write(out, encoding="UTF-8", xml_declaration=True)
        line = "written: %s%s" % (out, (", title on its page: \"%s\"" % words[0]) if words else "")
        if not words and len(bounds) > 1:
            line += ", no heading of its own in the file: see on its page which movement it is, and write that into title_block (\"movement\": \"II\")"
        if ranges:
            pdf = "%s.%d.pdf" % (a.prefix, k)
            cut_pdf(a.score_pdf, ranges[k - 1][0], ranges[k - 1][1], pdf)
            line += "; %s (pages %d-%d)" % (pdf, ranges[k - 1][0], ranges[k - 1][1])
        print(line)
    print("Each movement is now a job of its own: survey_score.py, the composer's answers, make_parts.py.")


if __name__ == "__main__":
    main()
