"""Rename a part of a piece file, or make one part of several percussion staves, everywhere in the
file at once. The name of a part stands in many fields (cues, percussion, tacet, the records of
"judged"...), and an old name left in one of them stops the scripts.

Usage:
    python3 change_parts.py PIECE.json SCORE.musicxml --rename "Triangle" "Percussionist 2"
    python3 change_parts.py PIECE.json SCORE.musicxml --join "Percussionist 1" "Cymbal" "Tambourine"
    (both may stand in one call, and more than once)

--rename OLD NEW     the part gets its new printed name. Its label when it is cued stays.
--join NEW A B ...   one player has the staves A, B, ...: A becomes the part NEW ("same_player"
                     lists the other staves, and each of those says "in"). Where the staves have
                     notes in the same measure, nothing is changed and the measures are named.
                     What was settled for the rests of A and B alone (their lists of cues, breaks,
                     "adjust", and the records of those decisions) is taken out and printed: the
                     joined part rests elsewhere.

After --join run survey_score.py --piece again: it shows where the joined part gets its cues, and
which passages have no line yet.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET

import check_piece

BY_PART = ("text_remove", "text_shift", "dynamics_add", "words_add", "hairpin_shift", "arpeggio_through", "clef_time", "clefs_add", "grace_after_remove",
           "harp_pedals", "percussion", "cues", "rest_breaks", "system_breaks", "page_breaks", "adjust")
OF_ITS_RESTS = ("cues", "rest_breaks", "system_breaks", "page_breaks", "adjust")    # what depends on where the part rests


def unique(names):
    return list(dict.fromkeys(names))


def rename(piece, old, new):
    """The part `old` is called `new` in every field."""
    swap = lambda xs: unique(new if x == old else x for x in xs)
    for p in piece["parts"]:
        for k in ("name", "in"):
            if p.get(k) == old:
                p[k] = new
    for key in BY_PART:
        if old in (piece.get(key) or {}):
            piece[key] = {new if k == old else k: v for k, v in piece[key].items()}
    for key in ("tacet", "footnotes", "judged"):
        for r in piece.get(key) or []:
            if r.get("part") == old:
                r["part"] = new
    for q in piece.get("ask") or []:
        for x in q.get("places") or []:
            x[0] = new if x[0] == old else x[0]
    for line in piece.get("cue_lines") or []:
        if "parts" in line:
            line["parts"] = swap(line["parts"])
    for r in piece.get("text_move") or []:
        r["from"], r["to"] = swap(r["from"]), swap(r["to"])
    for v in (piece.get("text_replace") or {}).values():
        if isinstance(v, dict) and "except" in v:
            v["except"] = swap(v["except"])
    for key in ("only", "balance", "full_pages"):
        if isinstance(piece.get(key), list):
            piece[key] = swap(piece[key])


def plays(root, part_id):
    """The measures in which a staff of the score has a note."""
    return {int(m.get("number")) for m in root.find("part[@id='%s']" % part_id).findall("measure")
            if any(n.find("rest") is None for n in m.findall("note"))}


def join(piece, root, new, names):
    """The staves `names` are one player's part, called `new`. Returns what was taken out."""
    entries = [next(p for p in piece["parts"] if p["name"] == n) for n in names]
    own, others = entries[0], entries[1:]
    lines = {p["name"]: plays(root, p["part_id"]) for p in entries}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if lines[a] & lines[b]:
                sys.exit('"%s" and "%s" have notes in the same measure (%s): not one player. Nothing was changed.'
                         % (a, b, ", ".join(map(str, sorted(lines[a] & lines[b])[:12]))))
    gone = []
    for key in OF_ITS_RESTS:
        for n in names:
            if (piece.get(key) or {}).pop(n, None):
                gone.append('"%s" of %s' % (key, n))
    judged = piece.get("judged") or []
    dropped = [j for j in judged if j.get("part") in names and check_piece.about(j) in (None,) + OF_ITS_RESTS]
    if dropped:
        piece["judged"] = [j for j in judged if not any(j is d for d in dropped)]
        gone += ["the decision on %s, mm. %d-%d: %s" % (j["part"], min(j["measures"]), max(j["measures"]), j["decision"]) for j in dropped]
    # the last rest of the joined part begins after the last note of all its staves
    tacet = {t["part"]: t for t in piece.get("tacet") or [] if t["part"] in names}
    if tacet:
        piece["tacet"] = [t for t in piece["tacet"] if t["part"] not in names]
        if len(tacet) == len(names):
            piece["tacet"].append(max(tacet.values(), key=lambda t: t["measure"]))
    # what the player strikes: the entries of all staves in one list
    said = piece.get("percussion") or {}
    mine = [said[n] for n in names if n in said]
    if mine:
        whole = dict(mine[0], positions={k: v for x in mine for k, v in (x.get("positions") or {}).items()},
                     instruments=sorted(i for x in mine for i in x.get("instruments") or []),
                     header=", ".join(unique(x["header"] for x in mine if x.get("header"))))
        for n in names[1:]:
            said.pop(n, None)
        said[names[0]] = whole
    for key in ("text_remove", "text_shift", "dynamics_add", "words_add", "hairpin_shift"):
        have = piece.get(key) or {}
        items = [x for n in names for x in have.pop(n, [])]
        if items:
            have[names[0]] = items
    for p in others:
        p["in"] = names[0]
    own["same_player"] = [p["part_id"] for p in others]
    keep_label = {p["part_id"]: p.get("label") for p in entries}
    for n in names[1:]:                         # the lists that name a part name the joined one
        for line in piece.get("cue_lines") or []:
            if "parts" in line:
                line["parts"] = unique(names[0] if x == n else x for x in line["parts"])
        for r in (piece.get("footnotes") or []) + (piece.get("judged") or []):
            if r.get("part") == n:
                r["part"] = names[0]
        for key in ("only", "balance", "full_pages"):
            if isinstance(piece.get(key), list):
                piece[key] = unique(names[0] if x == n else x for x in piece[key])
    staff_name = own["name"]
    rename(piece, names[0], new)
    if keep_label[own["part_id"]] is None:
        own["label"] = staff_name               # (what a cue from this staff is called does not change with the part's name)
    # two lines for the same measures, one for each of the staves before: the first stays
    seen, lines_left = set(), []
    for line in piece.get("cue_lines") or []:
        if new in line.get("parts", ()):
            ms = set(range(line["measures"][0], line["measures"][1] + 1))
            if ms & seen:
                gone.append("a cue line for %s at mm. %d-%d (another is there for the same measures)" % (new, *line["measures"]))
                line["parts"] = [x for x in line["parts"] if x != new]
                if not line["parts"]:
                    continue
            seen |= ms
        lines_left.append(line)
    if "cue_lines" in piece:
        piece["cue_lines"] = lines_left
    return gone


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("piece")
    ap.add_argument("score")
    ap.add_argument("--rename", nargs=2, action="append", default=[], metavar=("OLD", "NEW"))
    ap.add_argument("--join", nargs="+", action="append", default=[], metavar="NAME")
    a = ap.parse_args()
    piece = json.load(open(a.piece, encoding="utf-8"))
    root = ET.parse(a.score).getroot()
    names = lambda: [p["name"] for p in piece["parts"] if not p.get("in")]
    if not a.rename and not a.join:
        sys.exit(__doc__)
    for new, *staves in a.join:
        for n in staves:
            if n not in names():
                sys.exit('no part called "%s"; the parts are: %s' % (n, ", ".join(names())))
        if len(set(staves)) < 2:
            sys.exit("--join NEW A B ...: the new name, then two or more parts")
        if new in names() and new not in staves:
            sys.exit('there is a part called "%s" already' % new)
        gone = join(piece, root, new, staves)
        print('"%s": one part for %s' % (new, ", ".join(staves)))
        for g in gone:
            print("   taken out, to be settled again: " + g)
    for old, new in a.rename:
        if old not in names():
            sys.exit('no part called "%s"; the parts are: %s' % (old, ", ".join(names())))
        if new in [p["name"] for p in piece["parts"]]:
            sys.exit('there is a part called "%s" already' % new)
        entry = next(p for p in piece["parts"] if p["name"] == old)
        entry.setdefault("label", old)
        rename(piece, old, new)
        print('"%s" is called "%s"' % (old, new))
    found, lines = check_piece.report(piece, root)
    if lines:
        print("\n".join(lines))
    if found:
        sys.exit("not written: the piece file would not pass the check")
    with open(a.piece, "w", encoding="utf-8") as f:
        json.dump(piece, f, ensure_ascii=False, indent=1)
    print("written: %s%s" % (a.piece, "; run survey_score.py --piece to see where the joined part gets its cues" if a.join else ""))


if __name__ == "__main__":
    main()
