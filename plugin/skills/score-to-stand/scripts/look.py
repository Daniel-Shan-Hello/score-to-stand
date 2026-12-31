"""The pages of the parts as pictures, two side by side, for step 5 (every page has to be looked at).

    python3 look.py JOB_DIR [--only "Tuba"] [--all] [--dpi 100]

Writes JOB_DIR/look/PART_1-2.png, PART_3-4.png ... and prints their names: only of the parts whose PDF has
changed since it was last written there (--all: every part), so that after a correction only what changed is
looked at again. "Record of decisions.pdf" and the draft are taken along when they are there.

Requires: pdftoppm (poppler) and Pillow, which pdfplumber brings with it.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image


def sheets(pdf, out, name, dpi):
    """Write the pages of a PDF two by two; returns the files."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", pdf, os.path.join(tmp, "p")], check=True)
        pages = sorted(glob.glob(os.path.join(tmp, "p-*.png")), key=lambda f: int(re.findall(r"(\d+)\.png$", f)[0]))
        made = []
        for i in range(0, len(pages), 2):
            two = [Image.open(f).convert("RGB") for f in pages[i:i + 2]]
            sheet = Image.new("RGB", (sum(p.width for p in two) + 8 * (len(two) - 1), max(p.height for p in two)), (90, 90, 90))
            x = 0
            for p in two:
                sheet.paste(p, (x, 0))
                x += p.width + 8
            made.append(os.path.join(out, "%s_%s.png" % (name, "%d-%d" % (i + 1, i + 2) if len(two) > 1 else str(i + 1))))
            sheet.save(made[-1])
        return made


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job_dir")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dpi", type=int, default=100)
    a = ap.parse_args()
    out = os.path.join(a.job_dir, "look")
    os.makedirs(out, exist_ok=True)
    kept = os.path.join(out, "seen.json")
    seen = json.load(open(kept, encoding="utf-8")) if os.path.exists(kept) else {}
    plain = lambda n: re.sub(r"[^\w]+", "_", n).strip("_")
    pdfs = [(os.path.basename(os.path.dirname(f)), f) for f in sorted(glob.glob(os.path.join(a.job_dir, "*", "*.pdf")))
            if os.path.splitext(os.path.basename(f))[0] == os.path.basename(os.path.dirname(f))]
    pdfs += [(plain(os.path.splitext(os.path.basename(f))[0]), f) for f in sorted(glob.glob(os.path.join(a.job_dir, "*.pdf")))]
    wanted = {plain(n) for n in a.only}
    if wanted - {plain(n) for n, _ in pdfs}:
        sys.exit("no PDF for: %s" % ", ".join(sorted(wanted - {plain(n) for n, _ in pdfs})))
    same = []
    for name, pdf in pdfs:
        if wanted and plain(name) not in wanted:
            continue
        with open(pdf, "rb") as f:                      # (the dates in the file change with every rendering)
            mark = "%d %s" % (a.dpi, hashlib.md5(re.sub(rb"/(CreationDate|ModDate) ?\([^)]*\)|/ID ?\[[^\]]*\]", b"", f.read())).hexdigest())
        if seen.get(name) == mark and not a.all and not wanted:
            same.append(name)
            continue
        for old in glob.glob(os.path.join(out, name + "_*.png")):
            if re.match(r"_\d+(-\d+)?\.png$", os.path.basename(old)[len(name):]):
                os.remove(old)
        for f in sheets(pdf, out, name, a.dpi):
            print(f)
        seen[name] = mark
    with open(kept, "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=1)
    if same:
        print("as you saw them before: %s" % ", ".join(same))


if __name__ == "__main__":
    main()
