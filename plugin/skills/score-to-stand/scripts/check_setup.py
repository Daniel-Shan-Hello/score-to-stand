"""Check that this machine can make parts: Python, pdfplumber, reportlab, pdftoppm, and MuseScore started
without a window. Run it once before the first part.

Usage:
    python3 check_setup.py --mscore "xvfb-run -a /path/to/squashfs-root/AppRun"

It renders two measures with the house style and reads the result back, the way render_part.py
does. Every line says "ok" or what is missing; the last line is "SETUP OK" or "SETUP NOT READY".
How MuseScore is installed and started without a window: references/rendering-musescore.md.
"""
import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

import check_piece
import run_musescore

HERE = os.path.dirname(os.path.abspath(__file__))
TINY = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key>
<time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
<direction placement="above"><direction-type><words font-weight="bold">Setup check</words></direction-type></direction>
<note><pitch><step>C</step><octave>5</octave></pitch><duration>4</duration><voice>1</voice><type>whole</type></note></measure>
<measure number="2"><note><rest measure="yes"/><duration>4</duration><voice>1</voice></note></measure></part></score-partwise>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mscore", default=os.environ.get("MSCORE"), help="the command that starts MuseScore 4 without a window")
    a = ap.parse_args()
    bad = []

    def say(what, ok, more=""):
        print("%-28s %s%s" % (what, "ok" if ok else "MISSING", (": " + more) if more else ""))
        if not ok:
            bad.append(what)

    print(check_piece.version())
    say("Python 3.8 or later", sys.version_info >= (3, 8), sys.version.split()[0])
    try:
        import pdfplumber
        say("pdfplumber", True, getattr(pdfplumber, "__version__", ""))
    except ImportError:
        pdfplumber = None
        say("pdfplumber", False, "pip install pdfplumber")
    try:
        import reportlab
        say("reportlab", True, reportlab.__version__)
    except ImportError:
        say("reportlab", False, "pip install reportlab; deliver.py writes the record of decisions with it")
    try:
        import pypdf
        say("pypdf", True, pypdf.__version__)
    except ImportError:
        say("pypdf", False, "pip install pypdf; draft_pdf.py puts the parts into one PDF with it")
    say("pdftoppm (poppler)", shutil.which("pdftoppm") is not None, "" if shutil.which("pdftoppm") else "install poppler-utils; needed for footnotes and for the room between systems")
    style = os.path.join(HERE, "..", "styles", "house-style.mss")
    say("house style", os.path.exists(style), os.path.normpath(style))
    if not a.mscore:
        say("MuseScore command", False, "give --mscore \"...\" (see references/rendering-musescore.md)")
    else:
        work = tempfile.mkdtemp(prefix="parts_setup_")
        src, pdf, mpos, mscx = (os.path.join(work, n) for n in ("check.musicxml", "check.pdf", "check.mpos", "check.mscx"))
        with open(src, "w", encoding="utf-8") as f:
            f.write(TINY)
        job = os.path.join(work, "job.json")
        with open(job, "w", encoding="utf-8") as f:
            json.dump([{"in": src, "out": [pdf, mpos, mscx]}], f)
        try:
            r = subprocess.run(shlex.split(a.mscore) + ["-f", "-S", style, "-j", job], capture_output=True, text=True, timeout=180)
            made = os.path.exists(pdf) and os.path.exists(mpos)
            say("MuseScore renders", made, "" if made else "exit %d; %s" % (r.returncode, (r.stderr or "no message").strip()[-300:]))
            if made and os.path.exists(mscx) and "<programVersion>" not in open(mscx, encoding="utf-8").read():
                # not an error: render_part.py sizes the title frame itself in that case (title_frame)
                say("MuseScore's mode", True, "started in test mode (-t): its import leaves the title frame of page 1 unsized and "
                    "render_part.py sizes it by a rule of thumb; without -t is the way that was tested")
        except (OSError, subprocess.TimeoutExpired) as e:
            made = False
            say("MuseScore renders", False, str(e)[:300])
        if made and pdfplumber:
            with pdfplumber.open(pdf) as doc:
                chars = [c for c in doc.pages[0].chars if c["text"].strip()]
            text = "".join(c["text"] for c in chars)
            fonts = sorted({c["fontname"].split("+")[-1] for c in chars if c["text"].isalpha()})
            say("text read back from the PDF", "Setupcheck" in text, "fonts on the page: " + ", ".join(fonts))
            serif = any(("Times" in f or "Liberation" in f or "Tinos" in f) for f in fonts)
            say("a Times-like text font", serif, "" if serif else "install Times New Roman or Liberation Serif; with another font the text takes other widths")
        if made:
            # one MuseScore kept waiting for the next file, or a new one for each (slower, same pages): run_musescore.py
            again = run_musescore.convert(a.mscore, style, src, [pdf])
            waits = again and bool(run_musescore._waiting)
            run_musescore.end_all()
            say("MuseScore kept waiting", True, "yes" if waits else "not possible here: it is started anew for every file, which takes longer")
        shutil.rmtree(work, ignore_errors=True)
    print("SETUP OK" if not bad else "SETUP NOT READY: " + ", ".join(bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
