"""Make the parts of a piece from its piece file: plan, render and check each one, and collect
what the composer should look at.

This is the step after the conversation with the composer (survey_score.py writes the questions,
the answers are recorded in the piece file). For every part of the piece file ("only" in it: for
the parts listed there), or for the parts named with --only, it

    1. drafts the plan from the piece file              (draft_plan.py)
    2. builds the part and renders it with MuseScore    (render_part.py)
    3. checks the notes against the score               (check_part.py)

and writes into JOB_DIR:

    Part_name/plan.json, Part_name.musicxml, .mscz, .pdf, layout.json, check.txt
    Part_name/review.md   for that part: pages, page turns, what the checks found, and every
                    place where a script made a choice nobody confirmed or could not solve something, in two
                    lists: "To settle" (faults, open questions, proposals nobody has confirmed) and "To
                    check by eye" (on the page, or against the score)
    Part_name/record.json   the same record as data, for deliver.py (the zip and the record of decisions as PDF)
    review.md       the records of all parts of the piece file joined, in its order. A run with
                    --only makes only the parts named, and joins their new records with those that
                    earlier runs left in the other part folders, each marked with the time it was
                    made (and as older than the piece file where the file has changed since)

Every run starts again from the piece file. A correction therefore goes into the piece file
("cue_lines", "cues", "adjust", "text_remove", "text_for_all", "rest_breaks", "system_breaks"), never into a
plan.json, which the next run overwrites.

A part whose plan comes out as it was, from the same score, style and scripts, is not rendered again
(--again: render it all the same): only its check and its record are written anew. So the run after the
composer's answers takes time only for the parts his answers changed.

Usage:
    python3 make_parts.py SCORE.musicxml PIECE.json JOB_DIR --style STYLE.mss --mscore "CMD"
                          [--only "Horn 3 in F" --only "Bassoon 1"] [--jobs N] [--minutes N] [--layout greedy] [--again]

Several parts are made side by side (--jobs; by itself one for each processor, six at most). Where a command
is cut off after some minutes, --minutes makes the run end by itself in time; the same command again goes on
with the parts that are left. A run that was cut off keeps every part it had finished.

Requires: MuseScore 4 (see references/rendering-musescore.md) and pdfplumber.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
LEFT_WORDS = {"cues": "where the cues go and which instrument is cued"}     # the keys of "delegated"
BY_AI = "- Decided by the AI, as the composer asked"
sys.path.insert(0, HERE)
import check_piece
import make_part
import page_clefs
import draft_plan
import score_shape

LEFT = draft_plan.LEFT_TO_AI
IN_REVIEW = re.compile(r"not confirmed|was chosen by the AI|Decided by the AI|keeps the top notes|crosses the middle line|spans more than the staff|ends the gesture before")
# lines that several parts have word for word: the joined review gives them once, with the parts
SHARED = re.compile(r"  - (?:not confirmed: |mm?\. [\d, -]+: the .+ cue (?:crosses|spans|only holds|ends the gesture)|the key change of )")
SETTLE = "- To settle (%d; faults first, then open questions, then proposals nobody has confirmed):"
BY_EYE = "- To check by eye (%d; on the page, or against the score):"
# what render_part.py leaves unresolved and is a fault (something is not on the page as the part has it); the rest is layout
FAULTS = ("NOTES ON THE PAGE", "MUSESCORE CALLS", "not on the page (read back", "note heads: ", "the page read back", "is not on page 1")


# the scripts that have no part in what a page looks like: a change in them makes no part old
NOT_ON_THE_PAGE = {"make_parts.py", "check_part.py", "check_piece.py", "check_setup.py", "survey_score.py", "show_passage.py",
                   "change_parts.py", "split_movements.py", "look.py", "deliver.py", "draft_pdf.py", "score_marks.py"}
ASK_FIRST = ("DRAFTS, NOT TO BE HANDED OVER: the composer has not answered yet (the piece file has no \"answered\"). Next: read the review, then "
             "step 3 of SKILL.md: write the questions into \"ask\", run draft_pdf.py, send him that one PDF and the questions in one message, with "
             "choices A, B and C, and end your turn there. deliver.py makes the zip after his answer.")
THEN_THE_ZIP = ("Next: steps 5 and 6 of SKILL.md, without another question. Look at the pages (look.py), then deliver.py packs EVERY part into one zip, also those "
                "that have not changed. The composer gets that zip, not single PDFs and not only the parts his answer was about.")


def source_mark(score, style, layout):
    """One mark for everything a page is made from besides the plan: the score, the style with its distances, the scripts."""
    h = hashlib.md5(layout.encode())
    placement = os.path.splitext(style)[0] + ".placement.json"
    files = [score, style] + ([placement] if os.path.exists(placement) else [])
    files += sorted(f for f in glob.glob(os.path.join(HERE, "*.py")) if os.path.basename(f) not in NOT_ON_THE_PAGE)
    for f in files:
        with open(f, "rb") as g:
            h.update(hashlib.md5(g.read()).digest())
    return h.hexdigest()


def plan_mark(source, plan):
    return hashlib.md5((source + json.dumps(plan, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()


def turn_lines(layout):
    """What review.md says about the page turns of a part: (lines, things to look at)."""
    planned, pages = layout.get("planned"), len(layout["systems_per_page"])
    if pages < 3 and not any(t["needed"] for t in (planned or {}).get("turns", [])):
        return ["- Page turns: none needed (%s)." % ("one page" if pages == 1 else "two pages lie open on the stand")], []
    if not planned:
        return ["- Page turns: not planned (the systems were not planned: --layout greedy, or the trial rendering failed). Look at every page end."], []
    measures = lambda n: "%d measure%s" % (n, "" if n == 1 else "s")

    secs = lambda x: "%.0f" % x if x >= 10 else ("%.1f" % x).replace(".0", "")
    long = lambda x: "%s second%s" % (secs(x), "" if secs(x) == "1" else "s")

    def rest(t):
        bits = []
        if t["measures_before"]:
            bits.append("%s of rest (about %s) at the bottom of the page" % (measures(t["measures_before"]), long(t["seconds_before"])))
        elif t["seconds_before"]:
            bits.append("a rest of about %s in the last measure of the page" % long(t["seconds_before"]))
        if t["measures_after"]:
            bits.append("%s of rest (about %s) at the top of the next" % (measures(t["measures_after"]), long(t["seconds_after"])))
        elif t["seconds_after"]:
            bits.append("a rest of about %s in the first measure of the next" % long(t["seconds_after"]))
        return " and ".join(bits) or "no rest on either side of the page end (the player plays there, or reads a cue)"

    lines, look = [], []
    for t in planned["turns"]:
        if not t["needed"]:
            continue
        lines.append("- Page turn after page %d (before m. %d): %s." % (t["after_page"], t["before_measure"], rest(t)))
        if t["quality"] < 1:
            within = ("(`page_turns`: the turns come after pages 1, 3, 5)" if planned.get("odd_only") else
                      "with every page full (`full_pages`)" if planned.get("full_pages") else
                      "after the odd pages or the even ones (house style, section 8)")
            look.append("page turn after page %d, %s seconds: %s. That is less than five seconds; the plan found nothing better %s" % (
                t["after_page"], secs(t["seconds_before"] + t["seconds_after"]), rest(t), within))
    other = [t for t in planned["turns"] if not t["needed"] and t["quality"] >= 1]
    if pages == 3 and other:
        lines.append("- The other page end (after page %d) can be turned as well: %s." % (other[0]["after_page"], rest(other[0])))
    if layout.get("cover"):
        lines.append("- Cover page: the turns come after the even pages, so the part gets a page in front (cover.pdf; deliver.py and draft_pdf.py put it there).")
    if layout.get("pages_spread"):
        lines.append("- Ends early, and is spread to the foot: page %s." % ", ".join(map(str, layout["pages_spread"])))
    return lines, look


def room_for():
    """How many parts can be made side by side: one for each processor, and about 1 GB of memory for each."""
    n = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            n = min(n, int(next(l.split()[1] for l in f if l.startswith("MemAvailable"))) // 1000000)
    except (OSError, StopIteration, ValueError):
        n = min(n, 2)
    return max(1, min(n, 6))


ON_THE_PAGE = re.compile(r"ON THE PAGE|crowded|past the right margin|stand so close|did not settle|was not placed|glissando is cut|stands alone on its line|no rest|, [\d.]+ seconds")


def in_short(job_dir, names):
    """The first lines of the joined review, from the records of the parts: what is wrong, what is open, which places of the
    pages need a look. Whoever comes back to the job reads this and not the whole file."""
    records = {}
    for n in names:
        f = os.path.join(job_dir, draft_plan.file_name(n), "record.json")
        if os.path.exists(f):
            r = json.load(open(f, encoding="utf-8"))
            if "pages" in r:                            # (a part that was not made has no more than its name)
                records[n] = r
    agree = [n for n, r in records.items() if r.get("notes", "").startswith("notes agree")]

    def rows(pick):
        """One line for what several parts have: a text over a rest stands in many of them, over rests of different lengths."""
        found = {}
        for n, r in records.items():
            for l in pick(r):
                l = re.sub(r" stands over the rest of mm?\. [\d-]+; does this part need it\? \(cue-decisions\.md 7\)", "", l)
                l = re.sub(r" \(look at these: [^()]*\)| \(cue-decisions\.md [\d.]+\)", "", l)
                found.setdefault(l if len(l) < 220 else l[:215].rsplit(" ", 1)[0] + " ...", []).append(n)
        return ["  - %s: %s" % (", ".join(ns), l) for l, ns in found.items()]
    lists = [("Faults", rows(lambda r: r.get("faults", []))),
             ("Open questions", rows(lambda r: [l for l in r.get("settle", []) if not l.startswith("not confirmed")])),
             ("Places to look at on the pages", rows(lambda r: [l for l in r.get("look", []) if ON_THE_PAGE.search(l)]))]
    out = ["## In short", "", "- %d of %d parts made, %d pages. The notes agree with the score in %s." % (
        len(records), len(names), sum(r["pages"] for r in records.values()), "all of them" if len(agree) == len(records) else
        "%d; NOT in %s" % (len(agree), ", ".join(n for n in records if n not in agree)))]
    for what, found in lists:
        out += ["- %s: %s" % (what, "%d" % len(found) if found else "none.")] + found
    return out + [""]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("piece")
    ap.add_argument("job_dir")
    ap.add_argument("--style", required=True)
    ap.add_argument("--mscore", required=True)
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--layout", choices=("planned", "greedy"), default="planned", help="passed on to render_part.py")
    ap.add_argument("--jobs", type=int, default=0, help="how many parts are made side by side (default: by the processors and the memory there are)")
    ap.add_argument("--minutes", type=float, default=0, help="start no part after this many minutes; the same command again makes the rest")
    ap.add_argument("--again", action="store_true", help="render every part, also one whose plan has not changed")
    a = ap.parse_args()
    root = make_part.read_score(a.score)
    piece = json.load(open(a.piece, encoding="utf-8"))
    found, checked = check_piece.report(piece, root)       # the shape of the piece file, before anything is made
    if checked:
        print("\n".join(checked))
    if found:
        sys.exit("stopped: correct the piece file first")
    names = [p["name"] for p in piece["parts"]]
    for n in a.only:
        if n not in names:
            sys.exit("no part called '%s' in the piece file; it has: %s" % (n, ", ".join(names)))
        owner = next((p.get("in") for p in piece["parts"] if p["name"] == n), None)
        if owner:
            sys.exit("'%s' is a staff of the part '%s' and is made with it: ask for that part" % (n, owner))
    wanted = a.only or piece.get("only") or []             # ("only" of the piece file: the parts that are asked for)
    os.makedirs(a.job_dir, exist_ok=True)
    how = {"defaults": "The composer took every proposal as it stood: nothing below was confirmed one by one.",
           "partly": "The composer answered part of the questions. What is listed under \"not confirmed\" was left as proposed.",
           "all": "The composer went through all the questions."}.get(piece.get("answered"),
           "The piece file does not say how the composer answered (\"answered\"). If nobody has asked yet, these parts are drafts.")
    out = ["# Review", "", "Score: %s. Made from %s. %s." % (os.path.basename(a.score), os.path.basename(a.piece), check_piece.version()), "", how, ""]
    if score_shape.labels(root):
        out += [score_shape.two_counts(score_shape.labels(root)), ""]
    left = piece.get("delegated") or {}
    if left:
        out += ["Left to the AI by the composer: %s. The AI's decisions on this are no questions to him: each is listed once under "
                "\"Left to the AI\" at the end, with its reason and the parts that have it, and any of them can still be changed in the piece file."
                % "; ".join("%s (\"%s\")" % (LEFT_WORDS.get(k, k), v) for k, v in left.items()), ""]
    if piece.get("paper", "10x13") != "10x13":
        out += [{"letter": "Laid out for Letter (8.5 x 11 in), with staves of the height they have on 10 x 13 in.",
                 "letter-small": "The PDFs are the 10 x 13 in pages printed smaller on Letter, with a staff of 6.1 mm, to save paper. The .mscz and the MusicXML keep the 10 x 13 in page."}[piece["paper"]], ""]
    unread = check_piece.problems(piece)[1]
    if unread:
        out += ["Fields of the piece file that no script reads (left alone): %s." % ", ".join(unread), ""]
    head = len(out)
    skipped = [(p["name"], p["skip"]) for p in piece["parts"] if "skip" in p]
    failed = 0
    sections, pending = {}, None
    source, record, unchanged = source_mark(a.score, a.style, a.layout), {}, []

    def keep(pending):
        """Write the record of the part just made into its folder: Part_name/review.md and record.json."""
        if pending:
            name, folder, start = pending
            sections[name] = out[start:]
            with open(os.path.join(folder, "review.md"), "w", encoding="utf-8") as f:
                f.write("\n".join(sections[name]))
            with open(os.path.join(folder, "record.json"), "w", encoding="utf-8") as f:
                json.dump(record, f, ensure_ascii=False, indent=1)
    made = [p["name"] for p in piece["parts"] if not ("skip" in p or p.get("in") or wanted and p["name"] not in wanted)]
    # (a staff of a section, "in", is made with the part of its section)
    # First the plans, one after the other; every part whose plan is not the one it was made from is rendered at
    # once, as many side by side as there is room for. Then the records, in the order of the score.
    began, jobs = time.monotonic(), a.jobs or room_for()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=jobs)

    def check(plan_path, base):
        return subprocess.run([sys.executable, os.path.join(HERE, "check_part.py"), a.score, plan_path, base + ".musicxml"], capture_output=True, text=True)

    def render(plan_path, folder, base, mark, mark_path):
        """Make one part and check it: (what went wrong or None, the check). "later" when the time is over."""
        if a.minutes and time.monotonic() - began > 60 * a.minutes:
            return "later", None
        command = [sys.executable, os.path.join(HERE, "render_part.py"), a.score, plan_path, folder, "--style", a.style, "--mscore", a.mscore, "--layout", a.layout]
        for careful in (False, True):
            with tempfile.TemporaryDirectory(prefix="parts-run-") as own:       # two MuseScores with one runtime folder can fail without a word
                env = dict(os.environ, XDG_RUNTIME_DIR=own)
                if careful:                                     # once more, with a MuseScore of its own for every file
                    env["SCORE_TO_STAND_ONE_BY_ONE"] = "1"
                try:
                    r = subprocess.run(command, capture_output=True, text=True, env=env)
                except OSError as e:
                    return str(e), None
            if not r.returncode:
                with open(mark_path, "w", encoding="utf-8") as f:       # (here, so that a run that is cut off keeps what it has made)
                    f.write(mark + "\n")
                return None, check(plan_path, base)
        return (r.stdout + r.stderr).strip().split("\n")[-1], None
    ready = {}
    for name in made:
        folder = os.path.join(a.job_dir, draft_plan.file_name(name))
        os.makedirs(folder, exist_ok=True)
        plan_path, new_path, mark_path = (os.path.join(folder, x) for x in ("plan.json", "plan.new.json", "made_from.txt"))
        base = os.path.join(folder, draft_plan.file_name(name))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            plan, remarks = draft_plan.write(a.score, root, piece, name, new_path)
        mark = plan_mark(source, plan)
        same = (not a.again and os.path.exists(mark_path) and open(mark_path, encoding="utf-8").read().strip() == mark
                and all(os.path.exists(f) for f in (plan_path, os.path.join(folder, "layout.json"), base + ".pdf", base + ".mscz", base + ".musicxml")))
        if same:
            os.remove(new_path)                         # (plan.json has what render_part.py added to it)
            unchanged.append(name)
        else:
            os.replace(new_path, plan_path)
            if os.path.exists(mark_path):
                os.remove(mark_path)
        builds = not any(r.startswith("DOES NOT BUILD") for r in remarks)
        work = None if not builds else pool.submit(lambda *x: (None, check(*x)), plan_path, base) if same else pool.submit(render, plan_path, folder, base, mark, mark_path)
        ready[name] = (folder, base, remarks, same, said.getvalue(), work)
    later = []
    for name in made:
        folder, base, remarks, same, said, work = ready[name]
        wrong, c = work.result() if work else (None, None)
        if wrong == "later":
            later.append(name)
            continue
        keep(pending)
        pending = (name, folder, len(out))
        lines = said.splitlines(keepends=True)
        told = [l for l in lines if not IN_REVIEW.search(l)]     # (what review.md lists anyway is counted here, not printed: 29 parts printed 48,000 characters)
        print("== %s\n%s" % (name, "".join(told)) + ("   %d remarks on cues and proposals: in review.md\n" % (len(lines) - len(told)) if len(told) < len(lines) else ""), end="", flush=True)
        record = dict(name=name, failed=True)           # (until the part is made and its notes agree)
        out += ["## %s" % name, ""]
        if any(r.startswith("DOES NOT BUILD") for r in remarks):
            out += ["- NOT MADE. " + r for r in remarks if r.startswith("DOES NOT BUILD")] + [""]
            failed += 1
            continue
        if wrong:
            out += ["- NOT RENDERED: %s" % wrong, ""]
            print("   not rendered: %s" % wrong)
            failed += 1
            continue
        with open(os.path.join(folder, "check.txt"), "w", encoding="utf-8") as f:
            f.write(c.stdout)
        failed += c.returncode != 0
        layout = json.load(open(os.path.join(folder, "layout.json"), encoding="utf-8"))
        placed = layout.get("text_placement") or {}
        print("   pages %s; %s%s" % (layout["systems_per_page"], c.stdout.strip().split("\n")[-1], "; nothing on it has changed, not rendered again" if same else ""))
        out += ["- Pages: %d, systems per page %s. File: `%s`" % (len(layout["systems_per_page"]), layout["systems_per_page"],
                                                                 os.path.relpath(base + ".pdf", a.job_dir).replace(os.sep, "/")),
                "- Notes: %s" % c.stdout.strip().split("\n")[-1].replace("RESULT: ", "")]
        # two lists for whoever reads the review: what has to be settled (faults, then what a person decides), and what
        # is to be looked at on the page or compared with the score. What the piece file has settled is in neither.
        faults, settle, look = [], [], []
        for l in (l.strip() for l in c.stdout.split("\n")):
            if "NOT " in l or "MISSING" in l:
                faults.append("check.txt, line " + l if l[:1].isdigit() else "check.txt: " + l)
            elif "A question for the composer" in l:
                said = check_piece.together_settled(piece, name)
                if said:                        # (he has answered it: "played_together" of the piece file)
                    out.append("- Notes that one player cannot play together, settled by the composer (\"%s\"): %s." % (said, l.split(": ", 1)[-1].split(" (look at these")[0]))
                else:
                    settle.append("check.txt, line " + l)
            elif "look at these" in l:
                look.append(("check.txt, line " if l[:1].isdigit() else "check.txt: ") + l)
        if layout.get("section"):
            # a part made of several staves of a section: which staves, and where more than one is shown
            label_of = lambda pid: next((q["label"] for q in piece["parts"] if q["part_id"] == pid and q.get("label")), pid)
            names = [label_of(st["part_id"]) + (" (staff %d)" % st["source_staff"] if st["source_staff"] > 1 else "") for st in layout["section"]]
            several = [x for x in ((layout.get("planned") or {}).get("systems") or []) if len(x.get("staves") or []) > 1]
            out += ["- One part for the section, of the %d staves the score gives it (%s). Each is shown in the systems where it has notes, "
                    "the section's own staff in every system%s." % (len(names), ", ".join(names),
                    ": %d of %d systems show more than one staff (%s)" % (len(several), len(layout["planned"]["systems"]), ", ".join(
                        "mm. %d-%d: %d" % (x["first"], x["last"], len(x["staves"])) for x in several)) if several else "")]
            homed = layout.get("section_marks") or {}
            if homed.get("to_own_staff") or homed.get("to_entrance"):
                out += ["- So that no staff is shown for a mark alone: %s." % "; ".join(x for x in (
                    "%d mark(s) taken from other staves of the score (words, \"rit.\" and its dashes) stand over the section's own staff"
                    % homed["to_own_staff"] if homed.get("to_own_staff") else "",
                    "written a measure ahead of the entrance of its staff, and printed at the entrance: %s" % ", ".join(
                        "\"%s\" (m. %d)" % (t, m) for m, t in homed["to_entrance"]) if homed.get("to_entrance") else "") if x)]
        marks = layout.get("players_marks") or []
        if marks:
            plain = sorted({x["measure"] for x in marks if x["what"] == "left out"})
            rest = [x for x in marks if x["what"] != "left out"]
            out += ["- The score file gives every player a staff and kept marks of a staff shared by two (house style 5): %s." % "; ".join(x for x in (
                "marks that only name players, left out in mm. %s" % ", ".join(map(str, plain)) if plain else "",
                "; ".join('m. %d "%s": %s' % (x["measure"], x["text"], x["what"]) for x in rest)) if x)]
        silent = layout.get("words_of_a_resting_instrument") or []
        if silent and not (piece.get("percussion", {}).get(name) or {}).get("proposed", True):
            out += ["- Words that stand on the staff of an instrument while the player has another or rests, not printed there: %s. The list under the name "
                    "and the names over the entrances are confirmed." % "; ".join('"%s" (%s, m. %d)' % (x["text"], x["staff"], x["measure"]) for x in silent)]
        elif silent:
            settle += ["words that stand on the staff of an instrument while the player has another or rests, not printed: %s. If the player "
                     "needs them (an instrument to have ready, sticks), they go into the list under the name (`\"header\"` of `percussion`)" % "; ".join('"%s" (%s, m. %d)' % (x["text"], x["staff"], x["measure"]) for x in silent)]
        if layout.get("filling_rests_not_printed"):
            out += ["- Rests that only fill a staff while the other hand's notes stand on it, not printed: mm. %s." % ", ".join(map(str, layout["filling_rests_not_printed"]))]
        if layout.get("stems_turned"):
            out += ["- The played notes have their stems down where the score has them up, against the cues with stems up, in mm. %s."
                    % ", ".join(map(str, layout["stems_turned"]))]
        named = layout.get("staff_names")
        if named:
            out += ["- A system that shows more than one staff names its staves at its start (%s) and stands %.0f pt in from the margin for them, "
                    "as in the composer's hand-made first violin part. The names are the labels of the staves in the piece file "
                    "(\"staff_labels\" of this part names them otherwise)." % (", ".join('"%s"' % x for x in named.get("labels", []) if x), named.get("indent_pt", 0))]
            if named.get("not_found") or (named.get("off_by_pt") or 0) > 1.5:
                look += ["the names of the staves: %s" % ("not found on the page: " + "; ".join(named["not_found"]) if named.get("not_found")
                                                               else "one stands %.1f pt from its place" % named["off_by_pt"])]
        turns, poor = turn_lines(layout)
        out += turns
        look += poor
        wide = sorted((int(m), e) for m, e in ((layout.get("planned") or {}).get("widen") or {}).items() if e >= 15)
        if wide:
            rest_at = dict(layout["multirests"])
            out += ["- Made wider so that the text there has room: %s." % ", ".join(
                "%s (by %.0f pt)" % ("the rest of mm. %d-%d" % (m, m + rest_at[m] - 1) if m in rest_at else "m. %d" % m, e) for m, e in wide)]
        halves = [x["last"] for x in ((layout.get("planned") or {}).get("systems") or []) if x.get("ends_inside") == "trill"]
        if halves:
            out += ["- A trill held over the barline is cut by the system break after m. %s (no cheaper plan keeps it on one system)." % ", ".join(map(str, halves))]
        glides = [x["last"] for x in ((layout.get("planned") or {}).get("systems") or []) if x.get("ends_inside") == "gliss"]
        if glides:
            look.append("a glissando is cut by the system break after m. %s: its two notes stand on two systems (no cheaper plan keeps them on one)"
                        % ", ".join(map(str, glides)))
        crowd = layout.get("crowded_pages") or {}
        for pg, (m1, m2, pt) in sorted((crowd.get("planned_again") or {}).items()):
            out += ["- Page %s was crowded with the full number of systems (the systems at mm. %d and %d came within %.0f pt of each other): "
                    "it has one system fewer." % (pg, m1, m2, pt)]
        full = (layout.get("planned") or {}).get("full_pages")
        why_left = ("the piece file asks for full pages in this part (`full_pages`)" if full else
                    "a part whose systems show different staves of a section is not planned again for it" if layout.get("section") else
                    "a part on two staves keeps its number of systems" if layout.get("staves", 1) > 1 else
                    "one system fewer on that page would cost more elsewhere (a last page with a single system, or a turn without rest)")
        left = sorted((int(pg), v) for pg, v in (crowd.get("left") or {}).items())
        if len(left) > 3:                           # a long part on two staves: one line for all of them
            look.append("%d pages are crowded, two systems within %.0f pt of each other on each (pages %s), and %s. Look at the pages; "
                        "`balance` in the piece file evens out the room between the systems of a page"
                        % (len(left), crowd.get("nearer_than_pt", 10), ", ".join(str(pg) for pg, _ in left), why_left))
        else:
            for pg, (m1, m2, pt) in left:
                look.append("page %d is crowded: the systems at mm. %d and %d come within %.0f pt of each other, and %s. Look at the page; "
                            "`balance` in the piece file evens out the room between its systems" % (pg, m1, m2, pt, why_left))
        pc = layout.get("percussion")
        look_later = []
        if pc:
            lines5 = [sec["measure"] for sec in pc["sections"][1:] if sec["lines"] == 5]
            out += ["- Percussion staff: begins on %s; %s." % (
                "one line" if pc["sections"][0]["lines"] == 1 else "five lines",
                "five lines from m. %s (a pitched instrument, or a cue written with its pitches)" % ", ".join(map(str, lines5)) if lines5 else "no change of staff")]
            out += ["- Instruments named over the staff: %s." % (", ".join("m. %d %s" % (m, t) for m, t in pc["names"]) or "none")]
            if pc["changes"]:
                out += ["- Changes announced: %s." % ", ".join("m. %d \"%s\"" % (m, t) for m, t in pc["changes"])]
            if pc.get("header"):
                out += ["- Under the part name: %s." % pc["header"]]
            after = layout.get("names_after_letters")
            if after:
                out += ["- Set right after their rehearsal letter, on its line: %s." % ", ".join(after["names"])]
                for m, (ex, ey) in (after.get("not_in_place") or {}).items():
                    look_later.append("the name at the letter of m. %s is %.1f pt off its place sideways and %.1f pt in height" % (m, ex, ey))
        if placed.get("dynamics_moved_left_of_a_line"):
            out += ["- Moved to the left of a bracket, an arpeggio line, a stem through both staves, an accidental or a raised slur: %s." % ", ".join(placed["dynamics_moved_left_of_a_line"])]
        if placed.get("hairpins_started_later"):
            out += ["- Hairpins that start later, clear of the dynamic before them: %s." % ", ".join(placed["hairpins_started_later"])]
        if placed.get("hairpins_cut_by_dynamics"):
            out += ["- Hairpins cut by the dynamics that stand inside them, all on one line: %s." % ", ".join(placed["hairpins_cut_by_dynamics"])]
        if placed.get("hairpins_under_dynamics"):
            out += ["- Hairpins one line under the dynamics that stand inside them: %s." % ", ".join(placed["hairpins_under_dynamics"])]
        if layout.get("hairpins_given_room"):
            out += ["- Hairpins that came out shorter than 4 staff spaces have room now (house style 5), in mm. %s." % ", ".join(sorted(layout["hairpins_given_room"], key=int))]
        look += ["m. %d: a hairpin is only %g staff spaces long, and more room did not help" % (m, n) for m, n in layout.get("hairpins_short", [])]
        if layout.get("text_given_room"):
            out += ["- A little room made for text, or between a rest and an accidental, in %s." % ", ".join("m. %s" % m for m in layout["text_given_room"])]
        look += ["ON THE PAGE, %s" % c for c in layout.get("collisions", [])]
        look += ["m. %d: the score has \"%s\" and beside it, in square brackets, \"%s\" (what its editor would play); the part has \"%s\"" % (
            x["measure"], x["beside"], x["text"], x["beside"]) for x in layout.get("dynamics_in_brackets_left_out", [])]
        for m in layout.get("ties_left_touching", []):
            look.append("m. %d: the tie that begins there runs through a note of another voice, and no place for it was found" % m)
        for m in layout.get("slurs_left_touching", []):
            look.append("m. %d: a slur touches a rest or a tuplet and has no room to rise (what stands above it would be in the way)" % m)
        if placed.get("moved_right_of_the_barline"):
            out += ["- A dynamic with a word before it, moved right so that the word clears the barline and the marks before it: %s."
                    % ", ".join(placed["moved_right_of_the_barline"])]
        if placed.get("room_made_before_a_dynamic"):
            out += ["- Room made at the start of the measure for a dynamic left of a stem through both staves or a raised slur, as the score has it: %s."
                    % ", ".join(placed["room_made_before_a_dynamic"])]
        look += look_later
        by_ai = [r.replace(", " + LEFT, "") for r in remarks if LEFT in r]     # decisions he left to the AI: no questions
        settle += ["not confirmed: %s" % r.replace(", not confirmed", "") for r in remarks if "not confirmed" in r]
        agreed = [r for r in remarks if "confirmed by the composer (" in r]   # settled: no longer to look at
        for r in remarks:
            if "not confirmed" in r or LEFT in r or r in agreed or "keeps the top notes" in r:
                continue
            (look if any(x in r for x in draft_plan.BY_RULE) else settle).append(r)
        # (what a system break did not mend is text past the right margin; the other items say what they are)
        for u in layout["unresolved"]:
            (faults if any(x in u for x in FAULTS) else look).append(("not fixed by a system break: %s" % u) if "past the right margin" in u else u)
        look += ["text that ends past the right margin by less than the %s pt that are let stand: %s" % (layout["right_tolerance_pt"], t)
                 for t in layout.get("text_just_past_the_margin", [])]
        look += ["text: %s" % t for t in placed.get("left_alone", [])]
        look += ["two dynamics stand so close that they can be read as one: %s" % t for t in placed.get("dynamics_as_one", [])]
        if "skipped" in placed:
            look.append("text was not placed: %s" % placed["skipped"])
        if placed and not placed.get("settled", True):
            look.append("text placement did not settle; compare the heights of the text on the page")
        for num in layout.get("rests_split_for_text", []):
            look.append("the multi-measure rest ends before m. %d so that the text of that measure has a place of its own" % num)
        for num in layout.get("rests_divided", []):
            look.append("MuseScore ends a multi-measure rest before m. %d, where neither the house style nor the piece file does, so the rest is printed in two: look what the score has there" % num)
        for num, mark, to in layout.get("dynamics_over_rests", []):
            if to:
                out.append("- A dynamic over a rest: \"%s\" of m. %d goes to the next entrance, m. %d, which has none of its own." % (mark, num, to))
            else:
                look.append("m. %d: the score has \"%s\" over a rest. Left out (the next entrance has a dynamic of its own, or there is none, or it is an accent): a slip in the score?" % (num, mark))
        for t in layout.get("text_removed", []):
            out.append("- Left out of the part, as the piece file says: m. %d \"%s\"." % (t[0], t[1]))
        for num, beat, text in layout.get("dynamics_added", []):
            out.append("- A dynamic the score's PDF has and its file does not, as the piece file says: m. %d, beat %g, \"%s\"." % (num, beat + 1, text))
        for num, beat, text in layout.get("words_added", []):
            out.append("- Printed though the score does not say it, as the piece file says: m. %d%s \"%s\"." % (
                num, "" if not beat else ", beat %g" % (beat + 1), text))
        for t in layout.get("marks_after_last_note_moved", []):
            if not (t[1] or "").strip():            # a direction that only sounds (a jump without words)
                continue
            out.append("- \"%s\", attached after the last note of m. %d, stands at the start of m. %d." % (t[1], t[0], t[0] + 1))
        middle = layout.get("hairpins_from_the_middle", [])
        if middle:
            out.append("- Hairpins at the end of a long note, drawn from the middle of the note, as wide as they look in a score where other staves move "
                       "under them: %s." % ", ".join("m. %d (the file: beat %g)" % (x[0], x[1] + 1) for x in middle))
        signs = layout.get("footnote_signs_left_out", [])
        if signs:
            out.append("- Signs of a footnote whose text is not in the file, left out: %s." % ", ".join('"%s" m. %d' % (x[1], x[0]) for x in signs))
        moved = layout.get("hairpins_shifted", [])
        if moved:
            out.append("- Hairpins drawn as the score PDF has them (piece file, `hairpin_shift`): %s." % ", ".join(
                "m. %d %s %s" % (m, "stops at" if end == "stop" else "starts at", "the barline" if at_end else "beat %g" % (to_b + 1))
                if to_m == m else "m. %d %s moved to m. %d beat %g" % (m, end, to_m, to_b + 1)
                for m, b, end, to_m, to_b, at_end in moved))
        joined = [r for r in layout.get("repairs_after_import", []) if r.startswith("word written before its dynamic")]
        if joined:
            out.append("- A %s." % joined[0])
        # what the copy for the import has otherwise than the file, said so that the reader can compare with the score:
        # a grace note after its note without its slash, a slur over grace notes alone led to their note
        out += ["- %s%s." % (r[0].upper(), r[1:]) for r in layout.get("repairs_after_import", [])
                if r.startswith(("grace note(s) after their note", "slur over grace notes alone"))]
        if placed.get("text_over_raised_slurs"):
            out.append("- Over a raised slur: %s." % ", ".join(placed["text_over_raised_slurs"]))
        if layout.get("ties_moved"):
            out += ["- Ties moved off a note of another voice that they ran through: %s." % ", ".join("m. %d (%g staff spaces)" % tuple(t) for t in layout["ties_moved"])]
        if layout.get("slurs_raised"):
            out.append("- Slurs raised over what they ran into: notes beamed across the staves, a rest of the other voice, a tuplet "
                       "(MuseScore keeps a slur clear of its own staff's notes only): %s."
                       % ", ".join("m. %d" % m for m in sorted({m for m, _ in layout["slurs_raised"]})))
        for m, was, now in layout.get("tuplets_joined", []):
            look.append("m. %d: a tuplet inside a tuplet is written as one, and its number is %s; the score shows %s there" % (m, now, was))
        if layout.get("clefs_added"):
            out.append("- Clef changes that the score PDF shows and its file has lost (piece file, `clefs_add`): %s." % ", ".join(
                "m. %d%s %s" % (m, " beat %g" % (b + 1) if b else "", page_clefs.words(c)) for m, st, b, c in layout["clefs_added"]))
        for m, st, b, c, why in layout.get("clefs_not_added", []):
            faults.append("clef change of m. %d (%s) not added: %s" % (m, page_clefs.words(c), why))
        if layout.get("clefs_timed"):
            out.append("- Clef changes drawn where the score PDF has them (piece file, `clef_time`): %s." % ", ".join(
                "m. %d, %s staff, before beat %g (the file: beat %g)" % (m, "upper" if st == 1 else "lower", to + 1, b + 1)
                for m, st, b, to in layout["clefs_timed"]))
        for m, st, b, to, why in layout.get("clefs_not_timed", []):
            faults.append("clef change of m. %d (staff %d) not moved to beat %g: %s" % (m, st, to + 1, why))
        if layout.get("grace_notes_after_left_out"):
            out.append("- Grace notes after the last note of their measure not printed (piece file, `grace_after_remove`: the score does not "
                       "show them): %s." % ", ".join("m. %d" % m for m in layout["grace_notes_after_left_out"]))
        for m in layout.get("grace_notes_after_not_found", []):
            faults.append("`grace_after_remove` names m. %d, and the part has no grace note after the last note there" % m)
        clefs = layout.get("clefs_moved_to_entrance", [])
        if clefs:
            out.append("- Clef changes inside a rest, printed where the part plays again (house style, section 6): %s." % "; ".join(
                ["m. %d to m. %d" % (m, to) for m, to in clefs if to] +
                ["m. %d left out (the entrance has a clef of its own, or the part does not play again)" % m for m, to in clefs if not to]))
        if layout.get("arpeggios_through"):
            out.append("- One arpeggio through both staves, as the score PDF has it (piece file, `arpeggio_through`): %s." % ", ".join(
                "m. %d beat %g" % (m, b + 1) for m, b in layout["arpeggios_through"]))
        for m, b, why in layout.get("arpeggios_not_through", []):
            faults.append("arpeggio of m. %d beat %g not joined through both staves: %s" % (m, b + 1, why))
        for m, b, end, to_m, to_b, why in layout.get("hairpins_not_shifted", []):
            faults.append("hairpin of m. %d (%s at beat %g) not moved to m. %d beat %g: %s" % (m, end, b + 1, to_m, to_b + 1, why))
        for t in layout.get("text_for_all", []):
            if t["printed_at"] is None:
                out.append("- \"%s\" (m. %d, for everyone) is not printed in this part: %s." % (t["text"], t["measure"], t.get("why", "")))
            elif t["printed_at"] != t["measure"]:
                out.append("- \"%s\" (m. %d, for everyone) is printed at this part's entrance in m. %d." % (t["text"], t["measure"], t["printed_at"]))
        open_words = [t for t in piece.get("text_for_all", []) if t.get("proposed")]
        if open_words:
            settle.append("not confirmed: taken as style indications for everyone: %s" % ", ".join("\"%s\" (m. %d)" % (t["text"], t["measure"]) for t in open_words))
        two = layout.get("two_staves") or {}
        spans = lambda ms: ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in draft_plan.survey_score.ranges(ms))
        if two.get("chords_split_between_staves"):
            out.append("- Chords written across both staves (one stem in the score) are printed as two chords, one on each staff: mm. %s."
                       % spans(two["chords_split_between_staves"]))
        if two.get("brackets_from_lines"):
            look.append("a vertical line in front of a chord in the score (exported as a pedal line or bracket of no length) is printed "
                        "as a bracket on the chord: mm. %s" % spans(two["brackets_from_lines"]))
        if two.get("chords_across_staves_left"):
            look.append("a chord across both staves could not be divided (the other staff has notes of its own there): mm. %s"
                        % spans(two["chords_across_staves_left"]))
        if two.get("dynamics_moved_between_staves"):
            out.append("- %d dynamic(s) or hairpin(s) of the lower staff are printed between the staves." % two["dynamics_moved_between_staves"])
        if two.get("tacet_from"):
            out.append("- \"Tacet al fine\" over the rest that begins in m. %d." % two["tacet_from"])
        for page, rows in (layout.get("systems") or {}).items():
            for row in rows:
                if len(set(row.split("-"))) == 1 and int(row.split("-")[0]) not in {r[0] for r in layout.get("multirests", [])} and row != list(layout["systems"].values())[-1][-1]:
                    look.append("m. %s stands alone on its line (%s)" % (row.split("-")[0], page))
        kept_text = {}                          # {reason: the texts somebody decided to leave in the rests}
        for t in layout.get("text_over_rests", []):
            said = next((j for j in piece.get("judged", []) if check_piece.about(j) == "text_remove" and j.get("part") in ("text_remove", name)
                         and (j.get("text") or "").strip().lower() == t["text"].strip().lower() and min(j["measures"]) <= t["measure"] <= max(j["measures"])), None)
            if said:
                kept_text.setdefault((said["reason"], said.get("confirmed")), []).append("\"%s\" (m. %d)" % (t["text"], t["measure"]))
                continue
            settle.append("text inside a rest: \"%s\" (m. %d) stands over the rest of mm. %d-%d; does this part need it? (cue-decisions.md 7)"
                        % (t["text"], t["measure"], t["rest_start"], t["rest_start"] + t["rest_length"] - 1))
        for (reason, agreed_on), texts in kept_text.items():
            out.append("- Text inside a rest that stays: %s. %s (%s)" % (", ".join(texts), reason[:1].upper() + reason[1:],
                                                                         "confirmed by the composer, %s" % agreed_on if agreed_on else "decided by the AI, not confirmed"))
        if layout.get("playback_notes_left_out"):
            look.append("notes without heads beside the real notes, taken as notes for playback whose stems the score hides, left out: mm. %s; "
                        "check that the score prints nothing there" % ", ".join(map(str, layout["playback_notes_left_out"])))
        for k in layout.get("keys_moved", []):
            look.append("the key change of m. %d, inside the cadenza, is written at m. %d, where the rest begins" % (k["measure"], k["to"]))
        if layout.get("player"):
            pl = layout["player"]
            for key, what in (("unclear", "shared staff, not clear who plays"), ("partly_silent", "shared staff, the player rests for part of the measure"),
                              ("marks_of_other_player", "shared staff, a dynamic or hairpin taken to be the other player's (above the staff, or while this player rests) and left out"),
                              ("slurs_left_out", "shared staff, a slur with one end in the other player's line left out"),
                              ("trill_lines_ended_with_the_player", "shared staff, the wavy line of a trill ends with this player's last note "
                                                                    "under it (the score's file ends it on a note of the other player)")):
                if pl.get(key):
                    (settle if key == "unclear" else look).append("%s: mm. %s" % (what, ", ".join(map(str, pl[key]))))
            if pl.get("words_of_other_player"):
                look.append("shared staff, a word under the staff taken to be the other player's (this player rests through the measure) and left out: %s"
                            % ", ".join("\"%s\" (m. %d)" % (t, n) for n, t in pl["words_of_other_player"]))
        chords = [r for r in remarks if "keeps the top notes" in r]
        if chords:
            look.append("cues from a line with chords keep the top notes: %s" % ", ".join(r.split(":")[0] for r in chords))
        if agreed:
            out += ["- Decided by the AI and confirmed by the composer:"] + ["  - " + r for r in agreed]
        if by_ai:
            out += ["%s (%d):" % (BY_AI, len(by_ai))] + ["  - " + r for r in by_ai]
        settle = faults + sorted(settle, key=lambda l: l.startswith("not confirmed"))
        out += [SETTLE % len(settle)] + ["  - " + l for l in settle] if settle else ["- To settle: nothing."]
        out += [BY_EYE % len(look)] + ["  - " + l for l in look] if look else ["- To check by eye: nothing reported by the scripts."]
        out += [""]
        record = dict(name=name, failed=c.returncode != 0, notes=c.stdout.strip().split("\n")[-1].replace("RESULT: ", ""), pages=len(layout["systems_per_page"]),
                      systems_per_page=layout["systems_per_page"], turns=[l[2:] for l in turns], faults=faults,
                      turns_at=[[t["after_page"], round(t["seconds_before"] + t["seconds_after"], 1)] for t in (layout.get("planned") or {}).get("turns", []) if t["needed"]],
                      odd_turns=(layout.get("planned") or {}).get("pairing") == "turns after the odd pages", cover=bool(layout.get("cover")),
                      settle=[l for l in settle if l not in faults], look=look,
                      done=[l[2:] for l in out[pending[2] + 2:] if l.startswith("- ") and not l.startswith(("- Pages: ", "- Notes: ", "- To ", BY_AI)) and l not in turns])
    keep(pending)

    def gather(lines, name):
        """A part's record with its decisions left to the AI taken out into `by_the_ai`, and one line
        in their place that says where they are."""
        if BY_AI + " (" not in "\n".join(lines):
            return lines
        i = next(k for k, l in enumerate(lines) if l.startswith(BY_AI + " ("))
        j = i + 1
        while j < len(lines) and lines[j].startswith("  - "):
            by_the_ai.setdefault(lines[j][4:], []).append(name)
            j += 1
        return lines[:i] + ["%s: %d, listed under \"Left to the AI\" at the end." % (BY_AI, j - i - 1)] + lines[j:]

    def once(lines, name):
        """A part's record with the lines taken out into `shared` that other parts have as well, word for word."""
        mine = [l for l in lines if l in several]
        for l in mine:
            shared.setdefault(l[4:], []).append(name)
        if not mine:
            return lines
        k = max(i for i, l in enumerate(lines) if l in several)
        rest = [l for l in lines[:k + 1] if l not in several]
        return rest + ["  - %d that other parts have as well: under \"The same in several parts\" at the end" % len(mine)] + lines[k + 1:]
    by_the_ai, shared, several = {}, {}, set()
    # review.md: the records of all parts, the new ones and those earlier runs left
    out = out[:head]
    piece_time = os.path.getmtime(a.piece)
    not_made, not_asked = [], []
    texts = {}
    for p in piece["parts"]:
        if not ("skip" in p or p.get("in")):
            earlier = os.path.join(a.job_dir, draft_plan.file_name(p["name"]), "review.md")
            texts[p["name"]] = (sections[p["name"]] if p["name"] in sections else
                                open(earlier, encoding="utf-8").read().split("\n") if os.path.exists(earlier) else [])
    count = collections.Counter(l for t in texts.values() for l in set(t) if SHARED.match(l))
    several = {l for l, n in count.items() if n > 1}
    out += in_short(a.job_dir, list(texts))
    for p in piece["parts"]:
        if "skip" in p or p.get("in"):
            continue
        if p["name"] in sections:
            out += gather(once(sections[p["name"]], p["name"]), p["name"])
            continue
        folder = os.path.join(a.job_dir, draft_plan.file_name(p["name"]))
        earlier = os.path.join(folder, "review.md")
        if os.path.exists(earlier):
            lines = once(texts[p["name"]], p["name"])
            made = os.path.getmtime(earlier)
            out += gather(lines[:2] + ["- Made by an earlier run (%s)%s." % (time.strftime("%Y-%m-%d %H:%M", time.localtime(made)),
                                       "; the piece file has changed since: make the part again" if made < piece_time else "")] + lines[2:], p["name"])
        elif os.path.exists(os.path.join(folder, draft_plan.file_name(p["name"]) + ".pdf")):
            out += ["## %s" % p["name"], "", "- Made by an earlier run that kept no record of the part: make it again to see its review.", ""]
        else:
            (not_asked if piece.get("only") and p["name"] not in piece["only"] else not_made).append(p["name"])
    if not_made:
        out += ["## Not made yet", "", "- " + ", ".join(not_made) + ".", ""]
    if not_asked:
        out += ["## Not asked for", "", "- " + ", ".join(not_asked) + " (`only` in the piece file).", ""]
    if by_the_ai:
        # each decision once, in the order of the music, with the parts that have it
        first = lambda t: int(re.match(r"mm?\. (\d+)", t).group(1)) if re.match(r"mm?\. (\d+)", t) else 0
        out += ["## Left to the AI", "", "What the composer left to the AI (see the top), decided by the AI: each decision once, with its reason "
                "and the parts that have it. %d decisions in %d parts." % (len(by_the_ai), len({n for v in by_the_ai.values() for n in v})), ""]
        out += ["- %s (%s)" % (t, ", ".join(by_the_ai[t])) for t in sorted(by_the_ai, key=lambda t: (first(t), t))] + [""]
    if shared:
        first = lambda t: int((re.search(r"mm?\. (\d+)", t) or [0, 0])[1])
        out += ["## The same in several parts", "", "Each once, with the parts that have it.", ""]
        out += ["- %s (%s)" % (t, ", ".join(shared[t])) for t in sorted(shared, key=lambda t: (not t.startswith("not confirmed"), first(t), t))] + [""]
    if skipped:
        out += ["## Not made", ""] + ["- %s: %s" % s for s in skipped] + [""]
    out += ["The scripts do not see the page. Read every PDF once for collisions, spacing and page turns.", ""]
    with open(os.path.join(a.job_dir, "review.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("written: %s" % os.path.join(a.job_dir, "review.md"))
    if unchanged:
        print("not rendered again, since nothing on their pages has changed: %s" % ", ".join(unchanged))
    if later:
        print("\nNOT MADE YET, the %g minutes were over: %s. The same command again makes them; what is made is kept." % (a.minutes, ", ".join(later)))
        sys.exit(3)
    print("\n" + (THEN_THE_ZIP if piece.get("answered") else ASK_FIRST))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
