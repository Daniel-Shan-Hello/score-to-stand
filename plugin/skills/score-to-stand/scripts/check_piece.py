"""Check a piece file before anything is made from it: the shape of every field the scripts read
(survey_score.py describes them), the part names it uses, the staves of the score it names, and
its measure numbers. A field of the wrong shape used to fail late, in the middle of a rendering,
and a part name with a typo changed nothing without a word.

Usage:
    python3 check_piece.py PIECE.json [SCORE.musicxml]

Prints every problem, then the fields that no script reads (they are left alone; named so that a
misspelt field is seen). Exit status 1 when there is a problem. make_parts.py, draft_plan.py and
survey_score.py --piece run the same check first and stop on a problem.

Requires: nothing beyond the Python standard library.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

import paper
import page_clefs

KNOWN = {"score", "rehearsal_marks", "tempo_marks", "measures_counted_as_one", "general_pauses", "title_block", "parts", "text_replace",
         "text_remove", "text_move", "text_shift", "dynamics_add", "words_add", "hairpin_shift", "arpeggio_through", "clef_time", "clefs_add", "grace_after_remove", "tacet",
         "harp_pedals", "percussion", "footnotes", "balance", "full_pages", "page_turns", "cover_page", "text_for_all", "cue_lines", "landmarks", "cues",
         "rest_breaks", "system_breaks", "page_breaks", "adjust", "judged", "answered", "delegated", "source_cues", "conventions",
         "metronome_in_brackets", "played_together", "paper", "only", "answer", "language", "checked_against", "seen", "ask"}
# what the composer can leave to the AI ("delegated"), and the fields of the piece file it covers
DELEGABLE = {"cues": ("cue_lines", "landmarks", "cues", "adjust")}
ADJUST = {"octaves", "stems", "label_side", "pick", "leave_out", "label", "pitched", "staff", "voice", "dest_staff"}


def version():
    """The version of the skill, from the file VERSION beside SKILL.md: printed in what the composer gets, so that a remark
    about a page can be matched to the scripts that made it."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VERSION"), encoding="utf-8") as f:
            return "Score to Stand " + f.read().strip()
    except OSError:
        return "Score to Stand, version unknown"


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def about(record):
    """The field of the piece file a record of "judged" is about: its "about", or what its "part"
    says (none: the cue line of every part; "landmarks"; "text": a word for everyone; or the name of
    a field). None for a record of one part without "about"."""
    if record.get("about"):
        return record["about"]
    part = record.get("part")
    if not part:
        return "cue_lines"
    if part in ("landmarks", "text"):
        return "landmarks" if part == "landmarks" else "text_for_all"
    return part if part in KNOWN else None


def reasons_for_line(piece, first, last, source, staff=None, parts=None, label=None):
    """The records of "judged" that say why this line is cued in measures first to last: records of
    a cue line (without a part) that touch these measures and are about this line. Two passages can
    overlap and have different lines (mm. 60-61 from the bassoon for one part, mm. 61-62 from the
    English horn for others): a record belongs to the entry of "cue_lines" with its measures, or
    else to the entries it touches, and only a record whose entry has this source counts; where
    there is none, one whose decision names this line by its label ("Vln. I; Vc. for the double basses"). parts:
    the names of the parts it is asked for; an entry written for other parts does not count. A
    record that no entry can be found for is given as it is."""
    touch = lambda a, b, c, d: a <= d and c <= b
    lines = [l for l in piece.get("cue_lines", [])]
    out, by_label, of_the_part = [], [], []
    # a line for some parts only: its reason stands in a record of one of them ("part": the part's name), about the line or about its cue there
    own = {p for l in lines if l.get("parts") and l["source"] == source and touch(l["measures"][0], l["measures"][1], first, last) for p in l["parts"]} & set(parts or ())
    for j in piece.get("judged", []):
        a, b = min(j["measures"]), max(j["measures"])
        if not touch(a, b, first, last):
            continue
        if j.get("part") in own and about(j) in ("cue_lines", "cues", None):
            of_the_part.append(j)
        if j.get("part") or about(j) != "cue_lines":
            continue
        its = [l for l in lines if l["measures"] == [a, b]] or [l for l in lines if touch(l["measures"][0], l["measures"][1], a, b)]
        if parts:
            its = [l for l in its if "parts" not in l or set(l["parts"]) & set(parts)] or ([None] if its else [])
        named = label and re.search(r"(?<!\bnot )(?<!in place of )(?<!instead of )(?<!\w)%s(?!\w)" % re.escape(label), j["decision"])
        if named:
            by_label.append(j)
        if not its or any(l and l["source"] == source and (staff is None or l.get("staff") in (None, staff)) for l in its):
            out.append(j)
    found = {}                                          # (one reason once: two records can say the same of overlapping measures)
    for j in out or by_label or [j for j in of_the_part if about(j) == "cue_lines"] or of_the_part:
        if j["reason"] not in found or j.get("confirmed") and not found[j["reason"]].get("confirmed"):
            found[j["reason"]] = j
    return list(found.values())


def together_settled(piece, name):
    """What the composer said of notes that one player cannot play together ("played_together"), for this part, or None."""
    said = piece.get("played_together")
    return said.get(name) if isinstance(said, dict) else said


def long_rest_settled(piece, name, first, last):
    """Whether a long rest without a cue (plan_rests.too_long) is no question
    any more for this part: a record of "judged" for the part is about it, or the part has its own
    list of cues and nothing says that the list is the AI's (it is the composer's then)."""
    mine = [j for j in piece.get("judged", []) if j.get("part") == name and about(j) in ("cues", "landmarks", None)]
    if any(min(j["measures"]) <= last and first <= max(j["measures"]) for j in mine):
        return True
    return name in piece.get("cues", {}) and not mine


def left_to_ai(piece, field):
    """Whether the composer left the decisions of this field of the piece file to the AI."""
    return any(field in DELEGABLE.get(topic, ()) for topic in (piece.get("delegated") or {}))


def score_facts(root):
    """{part id: number of staves} and the measure numbers of the score."""
    staves, numbers = {}, set()
    for part in root.findall("part"):
        staves[part.get("id")] = max([int(s.text) for s in part.iter("staves") if (s.text or "").isdigit()] or [1])
        if not numbers:
            numbers = {int(m.get("number")) for m in part.findall("measure") if (m.get("number") or "").isdigit()}
    return staves, numbers


def problems(piece, root=None):
    """(problems, fields no script reads) of a piece file; root: the score, for its staves and measures."""
    out = []
    if not isinstance(piece, dict):
        return ["the piece file is not a JSON object"], []
    staves, numbers = score_facts(root) if root is not None else ({}, set())
    parts = piece.get("parts")
    names = set()
    if not isinstance(parts, list) or not parts:
        out.append('"parts": a list of the parts is needed')
        parts = []
    for i, p in enumerate(parts):
        if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not isinstance(p.get("part_id"), str):
            out.append('"parts" [%d]: each part needs "name" and "part_id" (text)' % i)
            continue
        if p["name"] in names:
            out.append('"parts": "%s" is named twice' % p["name"])
        names.add(p["name"])
        if staves and p["part_id"] not in staves:
            out.append('"parts": "%s" has the part_id "%s", which the score does not have' % (p["name"], p["part_id"]))
        for k, ok in (("player", is_int), ("label", lambda v: isinstance(v, str)), ("soloist", lambda v: isinstance(v, bool)),
                      ("key_signature", lambda v: isinstance(v, bool)), ("skip", lambda v: isinstance(v, str)),
                      ("section", lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)), ("in", lambda v: isinstance(v, str)),
                      ("staff_labels", lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)),
                      ("same_player", lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v))):
            if k in p and not ok(p[k]):
                out.append('"parts": "%s" has a "%s" of the wrong kind' % (p["name"], k))
    # A section on several staves of the score: "section" of its part lists the other staves (by
    # their part_id), and each of those staves says "in": the name of that part. The two agree.
    listed = [p for p in parts if isinstance(p, dict) and isinstance(p.get("name"), str)]
    # (the same holds for one player whose instruments each have a staff: "same_player" of the
    # part lists the other staves, and each of them says "in")
    for key, what in (("section", "section"), ("same_player", "player")):
        for p in listed:
            for x in p[key] if isinstance(p.get(key), list) else []:
                if staves and x not in staves:
                    out.append('"parts": the "%s" of "%s" names the staff "%s", which the score does not have' % (key, p["name"], x))
                homes = [q["name"] for q in listed for k in ("section", "same_player") if isinstance(q.get(k), list) and x in q[k]]
                if len(homes) > 1:
                    out.append('"parts": the staff "%s" is in the "section" or "same_player" of more than one part (%s)' % (x, ", ".join(homes)))
                if x == p.get("part_id"):
                    out.append('"parts": the "%s" of "%s" lists its own staff; it lists the other staves only' % (key, p["name"]))
                for q in listed:
                    if q.get("part_id") == x and q.get("in") != p["name"]:
                        out.append('"parts": "%s" (staff %s) is in the "%s" of "%s" and must say "in": "%s"' % (q["name"], x, key, p["name"], p["name"]))
    for p in listed:
        if isinstance(p.get("section"), list) and p.get("same_player"):
            out.append('"parts": "%s" has both "section" and "same_player"; a part is one or the other' % p["name"])
        if isinstance(p.get("in"), str):
            owner = next((q for q in listed if q["name"] == p["in"]), None)
            if owner is None or not any(isinstance(owner.get(k), list) and p.get("part_id") in owner[k] for k in ("section", "same_player")):
                out.append('"parts": "%s" says "in": "%s", but that part does not list the staff "%s" in its "section" or "same_player"'
                           % (p["name"], p["in"], p.get("part_id")))
            if p.get("player") is not None:
                out.append('"parts": "%s" is a staff of another part ("in") and cannot be a player of a shared staff as well' % p["name"])

    def measure(x):
        return is_int(x) and (x in numbers if numbers else x >= 0)

    def span(x):
        return isinstance(x, list) and len(x) == 2 and measure(x[0]) and measure(x[1]) and x[0] <= x[1]

    def text(x):
        return isinstance(x, str) and x != ""

    def part_names(where, xs):
        if not isinstance(xs, list) or not all(isinstance(x, str) for x in xs):
            out.append("%s: a list of part names is needed" % where)
            return
        for x in xs:
            if x not in names:
                out.append('%s: no part called "%s" (a misspelt name changes nothing)' % (where, x))

    def per_part(key, item, shape):
        """{"part name": [item, ...]}"""
        v = piece.get(key)
        if v is None:
            return
        if not isinstance(v, dict):
            out.append('"%s": {"part name": [...]} is needed' % key)
            return
        for name, items in v.items():
            if name not in names:
                out.append('"%s": no part called "%s"' % (key, name))
            if not isinstance(items, list):
                out.append('"%s" of %s: a list is needed' % (key, name))
                continue
            for x in items:
                if not item(x):
                    out.append('"%s" of %s: %s is not %s' % (key, name, json.dumps(x, ensure_ascii=False), shape))

    def records(key, required, optional=None):
        """[{...}, ...] with the fields `required` (name: check) and maybe `optional`."""
        v = piece.get(key)
        if v is None:
            return []
        if not isinstance(v, list):
            out.append('"%s": a list of records is needed' % key)
            return []
        good = []
        for i, r in enumerate(v):
            if not isinstance(r, dict):
                out.append('"%s" [%d]: a record {...} is needed' % (key, i))
                continue
            bad = [k for k, ok in required.items() if k not in r or not ok(r[k])]
            bad += [k for k, ok in (optional or {}).items() if k in r and not ok(r[k])]
            if bad:
                out.append('"%s" [%d] %s: %s missing or of the wrong kind' % (key, i, json.dumps(r, ensure_ascii=False)[:80], ", ".join(bad)))
            else:
                good.append(r)
        return good

    if "score" in piece and not text(piece["score"]):
        out.append('"score": the file name of the score is needed')
    if "answered" in piece and piece["answered"] not in ("defaults", "partly", "all"):
        out.append('"answered": "defaults", "partly" or "all"')
    for key in ("answer", "language", "checked_against"):       # for the record of decisions (deliver.py)
        if key in piece and not (isinstance(piece[key], str) and piece[key].strip()):
            out.append('"%s": a text is needed' % key)
    if piece.get("answer") and not piece.get("answered"):
        out.append('"answer" is there and "answered" is not: "defaults", "partly" or "all"')
    records("ask", {"text": text}, {"proposal": text, "places": lambda v: isinstance(v, list) and all(
        isinstance(x, list) and len(x) in (2, 3) and x[0] in names and measure(x[1]) and measure(x[-1]) and x[1] <= x[-1] for x in v)})
    records("seen", {"text": text}, {"part": lambda x: x in names, "measures": span})
    dl = piece.get("delegated")
    if dl is not None and not (isinstance(dl, dict) and all(k in DELEGABLE and isinstance(v, str) and v for k, v in dl.items())):
        out.append('"delegated": {"%s": "the composer\'s words"} is needed (what he left to the AI)' % '" or "'.join(DELEGABLE))
    if "measures_counted_as_one" in piece and not (is_int(piece["measures_counted_as_one"]) and piece["measures_counted_as_one"] >= 1):
        out.append('"measures_counted_as_one": a whole number, 1 or more')
    if piece.get("source_cues", "keep") not in ("keep", "rules"):
        out.append('"source_cues": "keep" (the parts keep the cues the file holds for them) or "rules" (the rules place every cue)')
    if piece.get("metronome_in_brackets", "keep") not in ("keep", "leave out"):
        out.append('"metronome_in_brackets": "keep" (the parts print them as the score does) or "leave out"')
    if piece.get("paper", "10x13") not in paper.NAMES:
        out.append('"paper": %s (paper.py)' % ", ".join('"%s"' % p for p in paper.NAMES))
    if piece.get("conventions", "house") not in ("house", "jazz"):
        out.append('"conventions": "house" or "jazz" (the composer\'s choice for a jazz chart; only "house" is made so far)')
    if "rehearsal_marks" in piece and not (isinstance(piece["rehearsal_marks"], list) and all(
            isinstance(x, list) and len(x) == 2 and measure(x[0]) and text(x[1]) for x in piece["rehearsal_marks"])):
        out.append('"rehearsal_marks": [[measure, "A"], ...] is needed')
    if "tempo_marks" in piece and not (isinstance(piece["tempo_marks"], list) and all(
            isinstance(x, list) and len(x) == 3 and measure(x[0]) and is_num(x[1]) and text(x[2]) for x in piece["tempo_marks"])):
        out.append('"tempo_marks": [[measure, beat, "Allegro giusto (quarter. = 144)"], ...] is needed (beat from 0; whole, half, quarter, eighth, 16th)')
    if "title_block" in piece and not (isinstance(piece["title_block"], dict) and all(isinstance(x, str) for x in piece["title_block"].values())):
        out.append('"title_block": {"title": "...", ...} with text values is needed')
    gp = piece.get("general_pauses")
    if gp is not None and not (isinstance(gp, list) and all(span(g) or isinstance(g, dict) and span(g.get("measures")) for g in gp)):
        out.append('"general_pauses": [{"measures": [first, last]}, ...] is needed')

    tr = piece.get("text_replace")
    if tr is not None:
        if not isinstance(tr, dict):
            out.append('"text_replace": {"text in the score": "text in the parts"} is needed')
        else:
            for old, new in tr.items():
                if isinstance(new, dict):
                    if not isinstance(new.get("text"), str):
                        out.append('"text_replace" of "%s": "text" is needed' % old)
                    part_names('"text_replace" of "%s", "except"' % old, new.get("except", []))
                elif not isinstance(new, str):
                    out.append('"text_replace" of "%s": text, or {"text": ..., "except": [...]}, is needed' % old)

    per_part("text_remove", lambda x: isinstance(x, list) and len(x) == 2 and measure(x[0]) and text(x[1]), "[measure, \"text\"]")
    per_part("text_shift", lambda x: isinstance(x, list) and len(x) == 4 and measure(x[0]) and text(x[1]) and measure(x[2]) and is_num(x[3]),
             "[measure, \"text\", to measure, to beat]")
    per_part("dynamics_add", lambda x: isinstance(x, list) and len(x) == 3 and measure(x[0]) and is_num(x[1]) and isinstance(x[2], str)
             and re.fullmatch(r"[pfmszrn]+", x[2]), "[measure, beat, \"mp\"]")
    per_part("words_add", lambda x: isinstance(x, list) and len(x) == 3 and measure(x[0]) and is_num(x[1]) and text(x[2]),
             "[measure, beat, \"text\"]")
    per_part("hairpin_shift", lambda x: isinstance(x, list) and len(x) == 5 and measure(x[0]) and is_num(x[1]) and x[2] in ("start", "stop")
             and measure(x[3]) and is_num(x[4]), "[measure, beat, \"start\" or \"stop\", to measure, to beat]")
    per_part("arpeggio_through", lambda x: isinstance(x, list) and len(x) == 2 and measure(x[0]) and is_num(x[1]), "[measure, beat]")
    per_part("clef_time", lambda x: isinstance(x, list) and len(x) == 4 and measure(x[0]) and is_int(x[1]) and is_num(x[2]) and is_num(x[3]),
             "[measure, staff, beat, to beat]")
    per_part("clefs_add", lambda x: isinstance(x, list) and len(x) == 4 and measure(x[0]) and is_int(x[1]) and is_num(x[2]) and page_clefs.unspell(x[3]),
             "[measure, staff, beat, \"C3\"] (G2, C3, C4, F4, G2-1)")
    per_part("grace_after_remove", measure, "a measure of the score")
    per_part("cues", span, "[first, last] (measures of the score)")
    for key in ("rest_breaks", "system_breaks", "page_breaks"):
        per_part(key, measure, "a measure of the score")

    for r in records("text_move", dict(measure=measure, text=text, **{"from": lambda v: isinstance(v, list), "to": lambda v: isinstance(v, list)})):
        part_names('"text_move" at m. %d, "from"' % r["measure"], r["from"])
        part_names('"text_move" at m. %d, "to"' % r["measure"], r["to"])
    for key, req in (("tacet", dict(part=text, measure=measure)), ("footnotes", dict(part=text, measure=measure, text=text))):
        for r in records(key, req, dict(proposed=lambda v: isinstance(v, bool))):
            part_names('"%s"' % key, [r["part"]])
    records("text_for_all", dict(measure=measure, text=text), dict(proposed=lambda v: isinstance(v, bool)))
    records("landmarks", dict(measures=span), dict(proposed=lambda v: isinstance(v, bool)))
    lines = records("cue_lines", dict(measures=span, source=text),
                    dict(staff=lambda v: v is None or is_int(v) and v >= 1, voice=lambda v: isinstance(v, str), proposed=lambda v: isinstance(v, bool), player=is_int,
                         label=lambda v: isinstance(v, str), missing=lambda v: isinstance(v, bool), parts=lambda v: isinstance(v, list)))
    for r in lines:
        if staves and r["source"] not in staves:
            out.append('"cue_lines" at mm. %d-%d: the score has no part "%s"' % (r["measures"][0], r["measures"][1], r["source"]))
        elif staves and r.get("staff") and r["staff"] > staves[r["source"]]:
            out.append('"cue_lines" at mm. %d-%d: part "%s" has no staff %d' % (r["measures"][0], r["measures"][1], r["source"], r["staff"]))
        if "parts" in r:
            part_names('"cue_lines" at mm. %d-%d, "parts"' % tuple(r["measures"]), r["parts"])
    for r in records("judged", dict(measures=lambda v: isinstance(v, list) and v != [] and all(measure(m) for m in v),
                                    decision=text, reason=text),
                     dict(part=text, confirmed=lambda v: isinstance(v, str), text=lambda v: isinstance(v, str),
                          about=lambda v: v in KNOWN)):
        # "part": a part, "landmarks", "text", or a field of the piece file the decision is about
        if r.get("part") not in (None, "landmarks", "text") and r["part"] not in names and r["part"] not in KNOWN:
            out.append('"judged" at mm. %s: no part called "%s" (nor is it "landmarks", "text" or a field of the piece file)'
                       % ("-".join(map(str, sorted(set(r["measures"])))), r["part"]))

    b = piece.get("balance")
    if b is not None and not isinstance(b, bool):
        part_names('"balance"', b)
    if "only" in piece:
        part_names('"only"', piece["only"])
    if piece.get("page_turns") not in (None, "either", "odd-pages", "both-sides"):
        out.append('"page_turns": "odd-pages" (every part turns after pages 1, 3, 5) or "either" (as good as left out: each part turns where it goes best)')
    if piece.get("cover_page") not in (None, True, False):
        out.append('"cover_page": false (no cover page for the parts that turn after their even pages) or left out')
    pt = piece.get("played_together")
    if pt is not None and not text(pt):
        if isinstance(pt, dict) and all(text(v) for v in pt.values()):
            part_names('"played_together"', list(pt))
        else:
            out.append('"played_together": what the composer answered ("as the score has them"), or {"part name": "..."}')
    if "full_pages" in piece:
        part_names('"full_pages"', piece["full_pages"])

    hp = piece.get("harp_pedals")
    if hp is not None:
        if not isinstance(hp, dict):
            out.append('"harp_pedals": {"Harp": [seven pedals]} is needed')
        else:
            for name, v in hp.items():
                pedals = v.get("pedals") if isinstance(v, dict) else v
                if name not in names:
                    out.append('"harp_pedals": no part called "%s"' % name)
                if not (isinstance(pedals, list) and len(pedals) == 7 and all(x in (-1, 0, 1) and is_int(x) for x in pedals)):
                    out.append('"harp_pedals" of %s: seven pedals (D C B E F G A), each -1, 0 or 1, are needed' % name)

    pc = piece.get("percussion")
    if pc is not None:
        if not isinstance(pc, dict):
            out.append('"percussion": {"part name": {...}} is needed')
        else:
            for name, v in pc.items():
                if name not in names:
                    out.append('"percussion": no part called "%s"' % name)
                if not isinstance(v, dict):
                    out.append('"percussion" of %s: a record {...} is needed' % name)
                    continue
                if not (isinstance(v.get("positions", {}), dict) and all(is_int(x) for x in v.get("positions", {}).values())):
                    out.append('"percussion" of %s: "positions" is {"instrument id": steps above the line}' % name)
                if not (isinstance(v.get("instruments", []), list) and all(
                        isinstance(x, list) and len(x) == 2 and measure(x[0]) and text(x[1]) for x in v.get("instruments", []))):
                    out.append('"percussion" of %s: "instruments" is [[measure, "name"], ...]' % name)
                if v.get("header") is not None and not isinstance(v["header"], str):
                    out.append('"percussion" of %s: "header" is text' % name)
                if "to" in v and not (isinstance(v["to"], dict) and all(isinstance(x, str) for x in v["to"].values())):
                    out.append('"percussion" of %s: "to" is {"name": "text"}' % name)

    adj = piece.get("adjust")
    if adj is not None:
        if not isinstance(adj, dict):
            out.append('"adjust": {"part name": {"first measure of the cue": {...}}} is needed')
        else:
            for name, cues in adj.items():
                if name not in names:
                    out.append('"adjust": no part called "%s"' % name)
                if not isinstance(cues, dict):
                    out.append('"adjust" of %s: {"first measure of the cue": {...}} is needed' % name)
                    continue
                for m, ch in cues.items():
                    where = '"adjust" of %s, m. %s' % (name, m)
                    if not (m.isdigit() and measure(int(m))):
                        out.append("%s: the key is the first measure of a cue, as text (\"83\")" % where)
                    if not isinstance(ch, dict):
                        out.append("%s: a record {...} is needed" % where)
                        continue
                    other = sorted(set(ch) - ADJUST)
                    if other:
                        out.append("%s: %s not read (it reads %s)" % (where, ", ".join(other), ", ".join(sorted(ADJUST))))
                    checks = dict(octaves=is_int, stems=lambda v: v in ("up", "down"), label_side=lambda v: v in ("above", "below"),
                                  pick=lambda v: v in ("top", "bottom", "all"), label=lambda v: v is None or isinstance(v, str),
                                  pitched=lambda v: isinstance(v, bool), staff=lambda v: v is None or is_int(v),
                                  voice=lambda v: v is None or isinstance(v, str), dest_staff=lambda v: v in (1, 2),
                                  leave_out=lambda v: isinstance(v, dict) and all(k.isdigit() and isinstance(x, list) and all(is_int(i) and i >= 1 for i in x)
                                                                               for k, x in v.items()))
                    bad = [k for k, ok in checks.items() if k in ch and not ok(ch[k])]
                    if bad:
                        out.append("%s: %s of the wrong kind" % (where, ", ".join(bad)))
    return out, sorted(set(piece) - KNOWN)


def report(piece, root=None):
    """The problems and the fields not read, as lines of text (empty when all is well)."""
    found, other = problems(piece, root)
    lines = ["the piece file has %d problem(s):" % len(found)] + ["  - " + x for x in found] if found else []
    if other:
        lines.append("fields of the piece file that no script reads (left alone): %s" % ", ".join(other))
    return found, lines


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    piece = json.load(open(sys.argv[1], encoding="utf-8"))
    root = ET.parse(sys.argv[2]).getroot() if len(sys.argv) == 3 else None
    found, lines = report(piece, root)
    print("\n".join(lines) or "the piece file is in order")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
