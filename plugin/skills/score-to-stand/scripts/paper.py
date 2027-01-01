"""The paper the parts are laid out for: `"paper"` in the piece file.

"10x13"         the house style: 10 x 13 inches (styles/house-style.mss, the constants of make_part.py,
                render_part.py and plan_layout.py). This is what a piece file without the key gets.
"letter"        a layout of its own for Letter (8.5 x 11 inches), with staves of the same height as on
                10 x 13: fewer measures on a line, systems closer together, smaller text.
"letter-small"  to save paper: the finished 10 x 13 page printed smaller on Letter (11/13). The same
                pages, a staff of 6.1 mm. Only the PDF: the .mscz and the MusicXML keep the 10 x 13 page.

The text sizes, margins and number of systems of "letter" are those of the one hand-made part of the
composer that is laid out on Letter with a staff of 7.2 mm (five pages, 7 and 8 systems). Three
sizes stand a little beside his, because the scripts tell texts apart by their size: rehearsal
letters 11.6 (his 12, the size of his tempo marks), part name and composer 13 (his 12, the size of
his cue labels), page number and header 11.5 (his 12).
"""
import json
import os
import re
import sys
import subprocess

NAMES = ("10x13", "letter", "letter-small")
PAPERS = {
    "letter": dict(
        inches=(8.5, 11.0),
        title_block=(("title", "center", 4.25, 0.32, 24), ("subtitle", "center", 4.25, 0.75, 18),
                     ("composer", "right", 8.0, 0.86, 13), ("part name", "left", 0.5, 0.50, 13)),
        tempo="12", cue_label="12", tempo_min=11.9, title_min=12.9, staff_name=10.6,
        systems=7, systems_two_staves=4, system_sp=18.5, crowd_steep=6.0,
        style={"pageWidth": 8.5, "pageHeight": 11, "pagePrintableWidth": 7.5,
               "minSystemDistance": 14, "maxSystemDistance": 24, "minSystemSpread": 14, "maxSystemSpread": 24,
               "titleFontSize": 24, "subTitleFontSize": 18, "composerFontSize": 13, "partInstrumentFontSize": 13,
               "tempoFontSize": 12, "metronomeFontSize": 10.2, "expressionFontSize": 10.2, "hairpinFontSize": 10.2,
               "staffFontSize": 10.2, "systemFontSize": 12, "rehearsalMarkFontSize": 11.6, "headerFontSize": 11.5,
               "pageNumberFontSize": 11.5, "defaultFontSize": 10.2},
        subtitle_offset=9.0,
        placement={"one_line": {"minSystemDistance": 18, "maxSystemDistance": 28, "minSystemSpread": 18, "maxSystemSpread": 28},
                   "two_staves": {"staffTextMusicalSymbolSize": 30}}),
}


def use(name, *modules):
    """Set the measures of this paper in the modules that hold those of the house style."""
    if name and name not in NAMES:
        raise SystemExit('"paper": "%s" is not known; there is %s' % (name, ", ".join('"%s"' % p for p in NAMES)))
    if name not in PAPERS:
        return
    p = PAPERS[name]
    by = {("render_part" if m.__name__ == "__main__" else m.__name__): m for m in modules}
    mp, rp, pl = by.get("make_part"), by.get("render_part"), by.get("plan_layout")
    if mp:
        # make_part.py is in two files, and each reads the sizes under its own name for them
        for m in (mp, sys.modules["part_from_score"]):
            m.PAGE_W, m.PAGE_H = (x * mp.TENTHS_PER_INCH for x in p["inches"])
            m.TITLE_BLOCK, m.TEMPO_SIZE, m.CUE_LABEL_SIZE = p["title_block"], p["tempo"], p["cue_label"]
    if rp:
        rp.TEMPO_MIN_PT, rp.TITLE_MIN_PT = p["tempo_min"], p["title_min"]
        rp.SUBTITLE_MM = p["subtitle_offset"]
        rp.NAME_LIST_SIZE = rp.FOOTNOTE_SIZE = int(p["cue_label"])
        rp.STAFF_NAME["size"] = p["staff_name"]
    if pl:
        pl.SYSTEMS, pl.SYSTEMS_TWO_STAVES, pl.SYSTEM_SP, pl.CROWD_STEEP = p["systems"], p["systems_two_staves"], p["system_sp"], p["crowd_steep"]


def style_file(style, name, work_dir):
    """The style file for this paper: the house style with the values above, written with its
    placement file into work_dir. The house style itself for the 10 x 13 page, printed smaller or not."""
    if name not in PAPERS:
        return style
    p = PAPERS[name]
    mss = open(style, encoding="utf-8").read()
    for tag, value in p["style"].items():
        mss, n = re.subn(r"<%s>[^<]*</%s>" % (tag, tag), "<%s>%s</%s>" % (tag, value, tag), mss)
        assert n == 1, tag
    mss, n = re.subn(r'<subTitleOffset x="0" y="[^"]*"/>', '<subTitleOffset x="0" y="%s"/>' % p["subtitle_offset"], mss)
    assert n == 1
    os.makedirs(work_dir, exist_ok=True)
    out = os.path.join(work_dir, "house-style.%s.mss" % name)
    with open(out, "w", encoding="utf-8") as f:
        f.write(mss)
    placement = json.load(open(os.path.splitext(style)[0] + ".placement.json", encoding="utf-8"))
    for key, values in p["placement"].items():
        placement[key]["style"].update(values)
    with open(os.path.splitext(out)[0] + ".placement.json", "w", encoding="utf-8") as f:
        json.dump(placement, f, ensure_ascii=False, indent=1)
    return out


def print_smaller(pdf, name):
    """For "letter-small": the finished PDF on Letter, every page made smaller as a whole and set in
    the middle (pdftocairo, from poppler, beside the pdftoppm the scripts need anyway)."""
    if name != "letter-small":
        return
    small = pdf + ".small"
    subprocess.run(["pdftocairo", "-pdf", "-paper", "letter", pdf, small], check=True)
    os.replace(small, pdf)
