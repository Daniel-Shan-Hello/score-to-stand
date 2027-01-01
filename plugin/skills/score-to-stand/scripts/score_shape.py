"""The shape of a score file, set right before anything else is read from it (part_from_score.read_score):

  - measures whose numbers are not one sequence (count_measures): the scripts count 1, 2, 3 ..., and the
    score's own numbers are kept and printed (labels, relabel, number_marks)
  - winds or brass of one name on several staves that the file writes as one instrument, as a piano is
    written (staves_apart): each staff is a staff of its own again
"""
import copy
import re
import xml.etree.ElementTree as ET

_LABELS = {}            # id(root) -> (root, {measure as counted: number as the score has it}): only where they differ
_JOINED = {}              # id(root) -> (root, what tuplets_in_tuplets has made one)
_APART = {}             # id(root) -> (root, [dict(name, staves, parts)]): what staves_apart took apart


# ---------------------------------------------------------------- measure numbers

def count_measures(root):
    """Give every measure the number the scripts count by, where the score's own numbers are not one sequence
    from 0 or 1: a measure that is not counted ("X1": the second half of a divided measure, a free passage), numbers
    that jump (an excerpt, a cut), a piece that begins at m. 50. The numbers of the score are kept (labels).
    A file whose numbers start again at 0 or 1 holds several movements and is left as it is."""
    parts = root.findall("part")
    nums = [m.get("number") or "" for m in parts[0].findall("measure")] if parts else []
    if not nums or any(len(p.findall("measure")) != len(nums) for p in parts):
        return
    whole = [int(x) for x in nums if x.isdigit()]
    if any(b <= a and b in (0, 1) for a, b in zip(whole, whole[1:])):
        return
    first = 0 if nums[0] == "0" else 1
    if nums == [str(first + k) for k in range(len(nums))]:
        return
    for p in parts:
        for k, m in enumerate(p.findall("measure")):
            m.set("number", str(first + k))
    _LABELS[id(root)] = (root, {first + k: x for k, x in enumerate(nums)})


def labels(root):
    """{measure as the scripts count: number as the score has it}; empty where the two are the same."""
    return _LABELS.get(id(root), (None, {}))[1]


def label_of(names, m):
    """The score's own number of a measure, for a reader: "197", "after 56" for one the score does not count."""
    x = names.get(m, str(m))
    if x.isdigit():
        return x
    before = next((names[k] for k in range(m - 1, min(names) - 1, -1) if names.get(k, "").isdigit()), None)
    return "after %s" % before if before else x


MARK = "\x02"            # stands before a measure number that a script writes without "m." (a column of a table)
_NUMBERS = r"\d+(?:\s?[-\u2013]\s?\d+)?(?:(?:, | and | & )\d+(?:\s?[-\u2013]\s?\d+)?)*"
_MEASURES = re.compile(r"(?P<mark>\x02)(?P<a>%s)|(?P<word>\b(?:mm?\.|[Mm]easures?|[Bb]ars?|Takte?|T\.|mesures?|mes\.|comp[a\u00e1]s(?:es)?|battut[ae])\s?)(?P<b>%s)(?![\d.]*\d)"
                       r"|(?P<nth>\u7b2c\s?)(?P<c>%s)(?=\s?(?:\u5c0f|[-\u2013\u81f3\u5230]))" % (_NUMBERS, _NUMBERS, _NUMBERS))


def relabel(text, names):
    """What the composer reads, with the numbers of his score: "m. 17", "mm. 15-20, 24", "\u7b2c 17 \u5c0f\u8282", and a number that a
    script has marked (MARK). The marks are taken out."""
    if not isinstance(text, str):
        return text
    if names:
        own = lambda t: re.sub(r"\d+", lambda x: label_of(names, int(x.group(0))), t)
        text = _MEASURES.sub(lambda m: own(m.group("a")) if m.group("mark") else m.group("word") + own(m.group("b")) if m.group("word")
                             else m.group("nth") + own(m.group("c")), text)
    return text.replace(MARK, "")


def table(names):
    """How the two ways of counting stand to each other: "1-14 are 1-14, 15-43 are 196-224 in the score"."""
    runs = []
    for k in sorted(names):
        x = names[k]
        if runs and x.isdigit() and runs[-1][3].isdigit() and int(x) - k == int(runs[-1][3]) - runs[-1][1]:
            runs[-1][1], runs[-1][3] = k, x
        else:
            runs.append([k, k, x, x])
    say = lambda a, b: str(a) if a == b else "%s-%s" % (a, b)
    return "; ".join("%s: %s" % (say(a, b), "m. %s in the score" % x if x == y and x.isdigit() else "mm. %s in the score" % say(x, y) if x.isdigit()
                                 else "not counted in the score (\"%s\" in the file)" % x) for a, b, x, y in runs)


def two_counts(names):
    """What an AI has to know where the score's numbers are not 1, 2, 3 ...; "" for every other score."""
    if not names:
        return ""
    return ("**Measure numbers.** The score's own numbers do not run 1, 2, 3 ... through this file. `piece.json`, this list, the plans and the "
            "reviews count the measures of the file from 1: %s. The parts, the draft and the record print the score's own numbers, and so does every "
            "message to the composer: write the score's numbers to him, and turn the numbers of his answer into the count before they go into `piece.json`."
            % table(names))


def number_marks(names):
    """{measure as counted: XML for MuseScore's measure}, so that the page shows the score's own numbers: what to
    add to the count ("Add to measure number") and the measures that are not counted."""
    out, at = {}, min(names) - 1 if names else 0
    for k in sorted(names):
        if not names[k].isdigit():
            out[k] = "<irregular>1</irregular>"
            continue
        want = int(names[k])
        if want != at + 1:
            out[k] = "<noOffset>%d</noOffset>" % (want - at - 1)
        at = want
    return out


def as_in_the_score(xml, names):
    """A part's MusicXML (bytes) with the score's own measure numbers."""
    if not names:
        return xml
    def own(m):
        x = names.get(int(m.group(2)), m.group(2).decode()).encode()
        return m.group(1) + x + m.group(3) + (b"" if x.isdigit() or b"implicit=" in m.group(0) else b' implicit="yes"')
    return re.sub(rb'(<measure\b[^>]*?\bnumber=")(\d+)(")', own, xml)


# ---------------------------------------------------------------- staves of one name, written as one instrument

TWO_MARKS = re.compile(r"^(a\s*2|a\s*due|1\.|2\.|I\.|II\.|1\.\s*solo|I\.\s*solo)$", re.I)


def two_at_once(part):
    """Two players on this staff? Two notes at once in more than a few measures, or a mark that says who plays."""
    if any(TWO_MARKS.match(" ".join((w.text or "").split())) for w in part.iter("words")):
        return True
    notes = lambda m: [n for n in m.findall("note") if n.find("rest") is None and n.find("cue") is None]
    double = sum(1 for m in part.findall("measure") if any(n.find("chord") is not None for n in notes(m)))
    return double > max(2, 0.1 * sum(1 for m in part.findall("measure") if notes(m)))


def one_staff(part, staff, new_id):
    """One staff of a part that has several, as a part of its own."""
    out, voices, s = ET.Element("part", id=new_id), {}, str(staff)
    for m in part.findall("measure"):
        new = ET.SubElement(out, "measure", dict(m.attrib))
        t = at = 0
        mine = False

        def go(to):
            nonlocal at
            if to != at:
                ET.SubElement(ET.SubElement(new, "forward" if to > at else "backup"), "duration").text = str(abs(to - at))
            at = to
        for el in m:
            if el.tag in ("backup", "forward"):
                t += int(el.findtext("duration") or 0) * (1 if el.tag == "forward" else -1)
                continue
            if el.tag == "note":
                chord = el.find("chord") is not None
                if not chord:
                    mine = (el.findtext("staff") or "1") == s
                length = 0 if chord or el.find("grace") is not None else int(el.findtext("duration") or 0)
                if mine:
                    if not chord:
                        go(t)
                    c = copy.deepcopy(el)
                    for x in c.findall("staff"):
                        c.remove(x)
                    v = c.find("voice")
                    if v is not None:
                        v.text = voices.setdefault(v.text, str(len(voices) + 1))
                    new.append(c)
                    at += length
                t += length
                continue
            if el.tag in ("direction", "harmony", "figured-bass") and (el.findtext("staff") or "1") != s:
                continue
            c = copy.deepcopy(el)
            for x in c.findall("staff"):
                c.remove(x)
            for x in c.findall("voice"):
                c.remove(x)
            if el.tag == "attributes":
                for x in list(c):
                    if x.tag == "staves" or (x.get("number") or "1") != s and x.tag in ("clef", "staff-details", "measure-style") \
                            or x.get("number") not in (None, s) and x.tag in ("key", "time", "transpose"):
                        c.remove(x)
                    elif x.tag != "divisions":
                        x.attrib.pop("number", None)
                if not len(c):
                    continue
            elif el.tag == "print":
                for x in c.findall("staff-layout"):
                    c.remove(x)
            go(t)
            new.append(c)
        # (a staff that has nothing in this measure: the measure stays as long as it was)
        if not any(x.tag == "note" for x in new) and t > at:
            go(t)
    return out


def numbered(name, players):
    """"Clarinet in Bb" and [2, 3]: "Clarinet 2-3 in Bb"."""
    head, sep, tail = name.partition(" in ")
    return "%s %s%s%s" % (head, "-".join(map(str, players)), sep, tail)


def staves_apart(root, one_note_instrument):
    """A wind or brass instrument on several staves is several staves of players: nobody reads two at once. Sibelius
    writes staves of one name that stand under each other ("Clarinet in Bb": 1 on one, 2 and 3 on the next) as one
    instrument, as a piano is written, and leaves their numbers out. Each staff becomes a part of its own, and the
    players are numbered through: two on a staff that has two notes at once or "a 2". The numbers are a guess from
    the order, for the score's first page to confirm."""
    plist, done = root.find("part-list"), []
    for part in root.findall("part"):
        staves = max([int(x.text) for x in part.iter("staves") if (x.text or "").isdigit()] or [1])
        sp = plist.find("score-part[@id='%s']" % part.get("id")) if plist is not None else None
        if staves < 2 or sp is None or not one_note_instrument(root, part.get("id")):
            continue
        name = " ".join((sp.findtext("part-name") or "").split())
        short = " ".join((sp.findtext("part-abbreviation") or "").split())
        if re.search(r"\d", name.partition(" in ")[0]):
            continue                            # it has its numbers: whoever wrote it knows what the staves are
        new = [one_staff(part, k, part.get("id") if k == 1 else "%s-%d" % (part.get("id"), k)) for k in range(1, staves + 1)]
        at, place, player = list(root).index(part), list(plist).index(sp), 1
        root.remove(part)
        plist.remove(sp)
        said = dict(name=name, staves=staves, parts=[], slurs=[sum(1 for x in p.iter("slur") if x.get("type") == "start") for p in new])
        for k, p in enumerate(new):
            players = [player, player + 1] if two_at_once(p) else [player]
            player += len(players)
            own = copy.deepcopy(sp)
            own.set("id", p.get("id"))
            for tag in ("part-name-display", "part-abbreviation-display"):
                for x in own.findall(tag):
                    own.remove(x)
            own.find("part-name").text = numbered(name, players)
            if short:
                own.find("part-abbreviation").text = numbered(short, players)
            root.insert(at + k, p)
            plist.insert(place + k, own)
            said["parts"].append(numbered(name, players))
        done.append(said)
    if done:
        _APART[id(root)] = (root, done)


def taken_apart(root):
    """What staves_apart did: [dict(name, staves, parts=[the names given], slurs=[how many on each])]."""
    return _APART.get(id(root), (None, []))[1]


# ---------------------------------------------------------------- notes a program writes in a way MuseScore reads otherwise

QUARTERS = {"breve": 8, "whole": 4, "half": 2, "quarter": 1, "eighth": .5, "16th": .25, "32nd": .125, "64th": .0625, "128th": .03125}


def grace_chords(root):
    """Sibelius writes the second note of a chord of grace notes as an ordinary note with a length of its own, which
    only its <chord/> ties to the grace note before it. It becomes a grace note like the first. Returns how many."""
    done = 0
    for m in root.iter("measure"):
        grace = None
        for n in m.findall("note"):
            if n.find("chord") is None:
                grace = n if n.find("grace") is not None else None
            elif grace is not None and n.find("grace") is None:
                n.insert(0, copy.deepcopy(grace.find("grace")))
                for d in n.findall("duration"):
                    n.remove(d)
                if n.find("voice") is None and grace.find("voice") is not None:
                    at = next((i for i, e in enumerate(n) if e.tag in ("type", "dot", "accidental", "stem", "notehead", "staff", "beam", "notations")), len(n))
                    n.insert(at, copy.deepcopy(grace.find("voice")))
                done += 1
    return done


def tempo_inside(root):
    """Two tempo marks in one measure, the second over no note of the part: it is written at the head of the measure with an
    <offset>, and MuseScore's import keeps only the first mark it finds there ("Adagio" stayed, "Allegro" was gone from three of
    four parts). In the copy for the import the second stands at its time. Returns the numbers of the measures."""
    done = []
    for part in root.findall("part"):
        for m in part.findall("measure"):
            marks = [d for d in m.findall("direction") if d.find(".//metronome") is not None or any(s.get("tempo") for s in d.findall("sound"))
                     or any(w.get("font-weight") == "bold" for w in d.iter("words"))]
            late = [d for d in marks if int(d.findtext("offset") or 0) > 0]
            if len(marks) < 2 or not late:
                continue
            pos = end = 0
            for e in m:
                if e.tag in ("forward", "backup"):
                    pos += int(e.findtext("duration") or 0) * (1 if e.tag == "forward" else -1)
                elif e.tag == "note" and e.find("chord") is None and e.find("grace") is None:
                    pos += int(e.findtext("duration") or 0)
                end = max(end, pos)
            now = pos                               # (where the measure's last voice stops)
            for d in late:
                at, t = 0, 0
                for e in m:
                    if e is d:
                        t = at + int(d.findtext("offset"))
                        break
                    if e.tag in ("forward", "backup"):
                        at += int(e.findtext("duration") or 0) * (1 if e.tag == "forward" else -1)
                    elif e.tag == "note" and e.find("chord") is None and e.find("grace") is None:
                        at += int(e.findtext("duration") or 0)
                if t >= end:
                    continue
                m.remove(d)
                d.remove(d.find("offset"))
                last = next((i for i in range(len(m), 0, -1) if m[i - 1].tag != "barline"), 0)
                new = []
                if t != now:
                    new.append(ET.Element("backup" if t < now else "forward"))
                    ET.SubElement(new[-1], "duration").text = str(abs(now - t))
                new.append(d)
                if t != now:
                    new.append(ET.Element("forward" if t < now else "backup"))
                    ET.SubElement(new[-1], "duration").text = str(abs(now - t))
                for k, e in enumerate(new):
                    m.insert(last + k, e)
                done.append(m.get("number"))
    return list(dict.fromkeys(done))


def a_tick_early(root):
    """Sibelius can end a hairpin one tick before the barline (<backup> of 1, the stop, <backup> of the rest). MuseScore has no such
    moment: its import made the measure a hair longer, with an empty measure on the page after it, and called its file damaged. The stop
    goes to the barline. Returns how many."""
    done, div = 0, 1
    for m in root.iter("measure"):
        kids = list(m)
        for i, e in enumerate(kids):
            if e.tag == "attributes":
                div = int(e.findtext("divisions") or div)
            if e.tag != "backup" or int(e.findtext("duration") or 0) * 32 >= div:
                continue
            after = next((x for x in kids[i + 1:] if x.tag in ("note", "forward", "backup")), None)
            if after is not None and after.tag != "backup":
                continue                        # (a note begins there: it is meant)
            if after is not None:
                after.find("duration").text = str(int(after.findtext("duration")) + int(e.findtext("duration")))
            m.remove(e)
            done += 1
    return done


def of_dorico(root):
    """Two things in a file of Dorico. A courtesy accidental says only that it is one: its page shows it plain, and the import
    would put it in parentheses. Two playing instructions at one note stand in one direction with nothing between them
    ("flautando", "col legno"): they get a space."""
    if not any("Dorico" in (x.text or "") for x in root.findall("identification/encoding/software")):
        return
    for a in root.iter("accidental"):
        if a.get("cautionary") == "yes" and not any(a.get(k) for k in ("parentheses", "bracket", "editorial")):
            a.set("parentheses", "no")
    for t in root.iter("direction-type"):
        words = t.findall("words")
        for a, b in zip(words, words[1:]):
            if re.search(r"[^\W\d_]{3}$", a.text or "") and re.match(r"[^\W\d_]{3}", b.text or ""):
                b.text = " " + b.text


def hidden_tuplets(root):
    """A tuplet whose number the score does not show can be written with print-object="no" on its <notations>, which
    the import passes over: the tuplet itself says it then."""
    for x in root.iter("notations"):
        if x.get("print-object") == "no":
            for t in x.findall("tuplet"):
                if t.get("type") == "start":
                    t.set("show-number", "none")
                    t.set("bracket", "no")


def tuplets_in_tuplets(root):
    """Three sixteenths in a triplet of a triplet: a tuplet inside a tuplet, which MuseScore's import takes apart wrongly
    (it filled seven measures of a quartet with rests). Where all notes of the outer tuplet are played in one ratio, both are
    one: nine sixteenths in the time of four. Returns [(part id, measure, [the numbers the score shows], the number of the one
    tuplet)]; joined_tuplets(root) says it again."""
    done = []
    for part in root.findall("part"):
        for m in part.findall("measure"):
            voices = {}
            for n in m.findall("note"):
                if n.find("grace") is None:
                    voices.setdefault((n.findtext("staff") or "1", n.findtext("voice") or "1"), []).append(n)
            for notes in voices.values():
                open_, groups = [], []                  # (the outer tuplet's first note, its number)
                for k, n in enumerate(notes):
                    if n.find("chord") is not None:     # (Sibelius writes the marks of a tuplet on every note of a chord)
                        continue
                    marks = [(x, t) for x in n.findall("notations") for t in x.findall("tuplet")]
                    for x, t in marks:
                        if t.get("type") == "start":
                            open_.append([k, t.get("number") or "1", False])
                            if len(open_) > 1:
                                open_[0][2] = True
                    for x, t in marks:
                        if t.get("type") == "stop":
                            hit = next((o for o in reversed(open_) if o[1] == (t.get("number") or "1")), None)
                            if hit is not None:
                                if hit is open_[0] and hit[2]:
                                    groups.append((hit[0], k))
                                open_.remove(hit)
                for a, z in groups:
                    while z + 1 < len(notes) and notes[z + 1].find("chord") is not None:
                        z += 1
                    inside = notes[a:z + 1]
                    ratio = {(n.findtext("time-modification/actual-notes"), n.findtext("time-modification/normal-notes")) for n in inside}
                    single = [n for n in inside if n.find("chord") is None]
                    if len(ratio) != 1 or None in next(iter(ratio)) or any(n.findtext("type") not in QUARTERS for n in single):
                        continue
                    actual, normal = (int(x) for x in next(iter(ratio)))
                    unit = min((n.findtext("type") for n in single), key=QUARTERS.get)
                    units = sum(QUARTERS[n.findtext("type")] * (2 - .5 ** len(n.findall("dot"))) for n in single) / QUARTERS[unit]
                    time = units * normal / actual
                    smaller = [k for k, v in QUARTERS.items() if v < QUARTERS[unit]][:3]
                    while abs(time - round(time)) > 1e-6 and smaller:       # (two quarters in the time of five eighths: four in the time of five)
                        unit, units, time = smaller.pop(0), units * 2, time * 2
                    if abs(units - round(units)) > 1e-6 or abs(time - round(time)) > 1e-6:
                        continue
                    shown, bracket = [], "no"
                    for n in inside:
                        tm = n.find("time-modification")
                        tm.find("actual-notes").text, tm.find("normal-notes").text = str(round(units)), str(round(time))
                        for x in tm.findall("normal-type") + tm.findall("normal-dot"):
                            tm.remove(x)
                        ET.SubElement(tm, "normal-type").text = unit
                        for x in n.findall("notations"):
                            for t in x.findall("tuplet"):
                                if t.get("type") == "start" and t.get("show-number") != "none":
                                    shown.append(t.findtext("tuplet-actual/tuplet-number") or "")
                                    bracket = t.get("bracket") or bracket
                                x.remove(t)
                    for n, kind in ((inside[0], "start"), (single[-1], "stop")):
                        x = n.find("notations")
                        if x is None:
                            x = ET.SubElement(n, "notations")
                        t = ET.Element("tuplet", type=kind, number="1")
                        if kind == "start":
                            t.set("bracket", bracket)
                            if not shown:
                                t.set("show-number", "none")
                            for what, count in (("tuplet-actual", units), ("tuplet-normal", time)):
                                e = ET.SubElement(t, what)
                                ET.SubElement(e, "tuplet-number").text = str(round(count))
                                ET.SubElement(e, "tuplet-type").text = unit
                        x.insert(0, t)
                    done.append((part.get("id"), int(m.get("number")), shown, str(round(units))))
    if done:
        _JOINED[id(root)] = (root, done)
    return done


def joined_tuplets(root, part_id):
    """[[measure, number the score shows, number the part has]] of a staff, where the two are not the same."""
    found = {(m, ", ".join(dict.fromkeys(shown)), new) for pid, m, shown, new in _JOINED.get(id(root), (None, []))[1]
             if pid == part_id and shown and set(shown) != {new}}
    return sorted(list(x) for x in found)
