"""Where a job stands, read from its files: for a session that was cut short, whose context was
shortened on the way, or that takes over a job another one began.

    python3 job_status.py JOB_DIR

Prints one line for each step of SKILL.md (done, or what is missing), then what to do next. Nothing is
kept for it while the job runs: the piece file, the records of the parts and the dates of the files say
it all, so it cannot be out of date.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_piece
import draft_plan


def when(path):
    return os.path.getmtime(path) if os.path.exists(path) else None


def names(xs, most=8):
    return ", ".join(xs[:most]) + (" and %d more" % (len(xs) - most) if len(xs) > most else "")


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    job = sys.argv[1]
    at = lambda *x: os.path.join(job, *x)
    print("%s. The job in %s" % (check_piece.version(), os.path.abspath(job)))
    if not when(at("survey", "questions.md")):
        sys.exit("1. Survey: not made. NEXT: step 1 (survey_score.py).")
    print("1. Survey: made (survey/questions.md, survey/piece.draft.json).")
    if not when(at("piece.json")):
        sys.exit("2. Piece file: none. NEXT: step 2 (copy survey/piece.draft.json to piece.json and judge the draft).")
    try:
        piece = json.load(open(at("piece.json"), encoding="utf-8"))
    except ValueError as e:
        sys.exit("2. Piece file: piece.json cannot be read (%s). NEXT: mend it; every decision is in it." % e)
    judged = piece.get("judged", [])
    print("2. Piece file: %d decisions with a reason in `judged`, %d of them confirmed by the composer; %d cue lines, %d landmarks; what was seen on the pages (`seen`): %d."
          % (len(judged), sum(bool(j.get("confirmed")) for j in judged), len(piece.get("cue_lines", [])), len(piece.get("landmarks", [])), len(piece.get("seen", []))))

    asked_for = [p["name"] for p in piece["parts"] if "skip" not in p and not p.get("in") and (not piece.get("only") or p["name"] in piece["only"])]
    missing, old, wrong = [], [], []
    for n in asked_for:
        f = draft_plan.file_name(n)
        record = at(f, "record.json")
        if not when(at(f, f + ".pdf")) or not when(record):
            missing.append(n)
            continue
        r = json.load(open(record, encoding="utf-8"))
        if r.get("failed") or r.get("faults"):
            wrong.append(n)
        if when(record) < when(at("piece.json")):
            old.append(n)
    print("   Parts: %d of %d made%s%s%s." % (len(asked_for) - len(missing), len(asked_for), "; not made: " + names(missing) if missing else "",
                                             "; with a fault, see review.md: " + names(wrong) if wrong else "",
                                             "; older than the piece file: " + (names(old) if len(old) < len(asked_for) else "all") if old else ""))

    # which pages have been written as pictures since the parts were made (look.py): whether somebody looked at them is not known
    pictures = lambda n: [when(f) for f in glob.glob(at("look", glob.escape(draft_plan.file_name(n)) + "_*.png"))]
    unseen = [n for n in asked_for if n not in missing and max(pictures(n) or [0]) < when(at(draft_plan.file_name(n), draft_plan.file_name(n) + ".pdf"))]
    print("   Pages as pictures (look.py): %s" % ("none of the parts as they are now." if len(unseen) == len(asked_for) - len(missing) else
                                                  "all parts but %s." % names(unseen) if unseen else "all parts as they are now. Whether each was looked at, only you can know."))
    drafts = glob.glob(at("* - Draft.pdf"))
    draft = max(drafts, key=when) if drafts else None
    print("3. Questions: %s; draft: %s; his answer: %s." % ("%d in `ask`" % len(piece["ask"]) if piece.get("ask") else "none written (`ask`)",
                                                          os.path.basename(draft) if draft else "not made", "\"%s\"" % piece["answered"] if piece.get("answered") else "none in the piece file"))
    zips = glob.glob(at("* - Parts.zip"))
    packed = max(zips, key=when) if zips else None
    print("6. Zip: %s." % ("none" if not packed else os.path.basename(packed) + (", OLDER than the piece file" if when(packed) < when(at("piece.json")) else "")))

    make = "make_parts.py for all parts (what has not changed is not rendered again)"
    if not piece.get("answered"):
        step = (make + ", then look at the pages" if missing or old else "mend what review.md calls a fault" if wrong else
                "look at every page, write the questions into `ask`, then draft_pdf.py (step 3)" if not draft or not piece.get("ask") else
                "the draft again (draft_pdf.py): the parts are newer than it" if any(when(at(draft_plan.file_name(n), draft_plan.file_name(n) + ".pdf")) > when(draft) for n in asked_for) else
                "send him the draft and the questions if he does not have them, and wait for his answer")
    else:
        step = ("step 4, " + make if missing or old else "mend what review.md calls a fault" if wrong else
                "step 5 (look.py: every page that has changed), then step 6 (deliver.py)" if not packed or when(packed) < when(at("piece.json")) else
                "hand over the zip, if he does not have it")
    print("NEXT: %s." % step)


if __name__ == "__main__":
    main()
