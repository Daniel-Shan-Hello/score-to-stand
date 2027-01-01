"""A tuplet inside a tuplet: three sixteenths in the time of one eighth of a triplet.

MuseScore can draw them, and its MusicXML import cannot read them: it closes the outer tuplet at the
inner one and fills what is missing with rests, so the page has other music than the score. (Where
all the notes of both have one length the two are one tuplet: score_shape.tuplets_in_tuplets.)

for_import(root)            in the copy that MuseScore imports, the inner notes become members of the
                            outer tuplet, as many as they are and as long together, in values the
                            import reads (an eighth of three notes: a sixteenth and two thirty-seconds)
put_back(text, part_xml)    in MuseScore's own file, the inner tuplet is put around those notes, with
                            their real values; slurs and hairpins that begin or end on them are
                            measured anew
"""
import re
import xml.etree.ElementTree as ET
from fractions import Fraction as F

QUARTERS = {"breve": F(8), "whole": F(4), "half": F(2), "quarter": F(1), "eighth": F(1, 2), "16th": F(1, 4), "32nd": F(1, 8), "64th": F(1, 16),
            "128th": F(1, 32), "256th": F(1, 64)}
NAMES = {v: k for k, v in QUARTERS.items()}


def notated(n):
    """The length a note is written with, in quarters, without its tuplets."""
    q = QUARTERS.get(n.findtext("type"))
    return None if q is None else q * (2 - F(1, 2 ** len(n.findall("dot"))))


def ratio(n):
    a, b = n.findtext("time-modification/actual-notes"), n.findtext("time-modification/normal-notes")
    return F(int(a), int(b)) if a and b else None


def values(total, n):
    """n plain note values that are `total` together, the longest first, or None."""
    out, left = [], total
    for v in sorted(NAMES, reverse=True):
        while v <= left and len(out) < n:
            out.append(v)
            left -= v
    if left or not out:
        return None
    while len(out) < n:
        last = out.pop()
        if last / 2 not in NAMES:
            return None
        out += [last / 2, last / 2]
    return out


def groups(part):
    """The inner tuplets of a part: [dict(measure: index, staff, voice, at: how many notes and rests of the voice stand before it,
    notes: [[the elements of one chord], ...], fake: [values], ratio, outer: ratio, start: its <tuplet>)]."""
    out = []
    for mi, m in enumerate(part.findall("measure")):
        voices = {}
        for n in m.findall("note"):
            if n.find("grace") is not None:
                continue
            v = voices.setdefault(n.findtext("voice") or "1", [])
            if n.find("chord") is not None and v:
                v[-1].append(n)
            else:
                v.append([n])
        for voice, chords in voices.items():
            open_ = []                                      # [[number, index of its first chord, <tuplet>]]
            for k, ch in enumerate(chords):
                marks = [t for x in ch[0].findall("notations") for t in x.findall("tuplet")]
                open_ += [[t.get("number") or "1", k, t] for t in marks if t.get("type") == "start"]
                for t in marks:
                    hit = next((o for o in reversed(open_) if t.get("type") == "stop" and o[0] == (t.get("number") or "1")), None)
                    if hit is None:
                        continue
                    if len(open_) == 2 and hit is open_[1]:
                        inside, first = chords[hit[1]:k + 1], open_[0]
                        whole = ratio(inside[0][0])
                        a, b = first[2].findtext("tuplet-actual/tuplet-number"), first[2].findtext("tuplet-normal/tuplet-number")
                        plain = next((ratio(c[0]) for c in chords[first[1]:hit[1]]), None)
                        outer = plain or (F(int(a), int(b)) if a and b else None)
                        lengths = [notated(c[0]) for c in inside]
                        if whole and outer and None not in lengths and len({ratio(c[0]) for c in inside}) == 1 and whole != outer:
                            fake = values(sum(lengths) * outer / whole, len(inside))
                            if fake:
                                out.append(dict(measure=mi, staff=int(ch[0].findtext("staff") or 1), voice=voice, at=hit[1], notes=inside, fake=fake,
                                                ratio=whole / outer, outer=outer, start=hit[2]))
                    open_.remove(hit)
    return out


def for_import(root):
    """Writes the inner notes as members of the outer tuplet. Returns the numbers of the measures."""
    done = []
    for part in root.findall("part"):
        div = int(next(part.iter("divisions")).text)
        measures = part.findall("measure")
        for g in groups(part):
            for ch, v in zip(g["notes"], g["fake"]):
                for n in ch:
                    n.find("type").text = NAMES[v]
                    for d in n.findall("dot"):
                        n.remove(d)
                    n.find("duration").text = str(round(v / g["outer"] * div))
                    tm = n.find("time-modification")
                    tm.find("actual-notes").text, tm.find("normal-notes").text = str(g["outer"].numerator), str(g["outer"].denominator)
                    for x in tm.findall("normal-type") + tm.findall("normal-dot"):
                        tm.remove(x)
                    for x in n.findall("notations"):
                        for t in x.findall("tuplet"):
                            if (t.get("number") or "1") == (g["start"].get("number") or "1"):
                                x.remove(t)
            done.append(measures[g["measure"]].get("number"))
    return list(dict.fromkeys(done))


def length_of(el):
    """The length of a Chord or Rest of MuseScore's file, in quarters, without its tuplets (None: a measure's rest)."""
    q = QUARTERS.get(el.findtext("durationType"))
    return None if q is None else q * (2 - F(1, 2 ** int(el.findtext("dots") or 0)))


def is_grace(el):
    return any(c.tag in ("acciaccatura", "appoggiatura") or c.tag.startswith("grace") for c in el)


def walk(voice):
    """[(element, its time in the measure in quarters)] of a <voice>."""
    t, open_, out = F(0), [], []
    for el in voice:
        out.append((el, t))
        if el.tag == "Tuplet":
            open_.append(F(int(el.findtext("normalNotes")), int(el.findtext("actualNotes"))))
        elif el.tag == "endTuplet" and open_:
            open_.pop()
        elif el.tag == "location":
            t += F(el.findtext("fractions") or 0) * 4
        elif el.tag in ("Chord", "Rest") and not is_grace(el) and length_of(el) is not None:
            q = length_of(el)
            for r in open_:
                q *= r
            t += q
    return out


def put_back(text, part_xml):
    """The inner tuplets in MuseScore's own file. Returns (text, [numbers of the measures], [measures where it could not be done])."""
    part = ET.parse(part_xml).getroot().find("part")
    todo = groups(part)
    if not todo:
        return text, [], []
    numbers = [m.get("number") for m in part.findall("measure")]
    root = ET.fromstring(text)
    staves = [s for s in root.iter("Staff") if s.find("Measure") is not None]
    music = [[m for m in s.findall("Measure") if m.find("multiMeasureRest") is None] for s in staves]
    moved, done, failed, wrap = {}, [], [], []
    for g in todo:
        num = numbers[g["measure"]]
        ms = music[g["staff"] - 1] if g["staff"] <= len(music) else []
        names, hit = [NAMES[v] for v in g["fake"]], None
        for voice in ms[g["measure"]].findall("voice") if g["measure"] < len(ms) else []:
            line = [(el, t) for el, t in walk(voice) if el.tag in ("Chord", "Rest") and not is_grace(el)]
            mine = line[g["at"]:g["at"] + len(names)]
            kinds = [el.tag == "Rest" for el, _ in mine] == [ch[0].find("rest") is not None for ch in g["notes"]]
            if kinds and [el.findtext("durationType") for el, _ in mine] == names and not any(el.findtext("dots") for el, _ in mine):
                hit = (voice, mine)
                break
        if hit is None:
            failed.append(num)
            continue
        voice, mine = hit
        at = mine[0][1]
        for (el, t), ch in zip(mine, g["notes"]):
            if t != at:
                moved[(g["staff"] - 1, g["measure"], t)] = at
            at += notated(ch[0]) / g["ratio"] / g["outer"]
        wrap.append((voice, [el for el, _ in mine], g))
        done.append(num)
    # what is tied to a moment by its distance from another (slurs, ties, hairpins): both ends where they are now
    for s, ms in enumerate(music):
        for k, m in enumerate(ms):
            for voice in m.findall("voice"):
                for el, t in walk(voice):
                    for spanner in ([el] if el.tag == "Spanner" else []) + list(el.iter("Spanner") if el.tag != "Spanner" else []):
                        for end in spanner.findall("next") + spanner.findall("prev"):
                            loc = end.find("location")
                            if loc is None:
                                continue
                            to_s, to_m = s + int(loc.findtext("staves") or 0), k + int(loc.findtext("measures") or 0)
                            to_t = t + F(loc.findtext("fractions") or 0) * 4
                            by = moved.get((to_s, to_m, to_t), to_t) - to_t - (moved.get((s, k, t), t) - t)
                            if by:
                                f = loc.find("fractions")
                                f = ET.SubElement(loc, "fractions") if f is None else f
                                now = F(f.text or 0) + by / 4
                                f.text = "%d/%d" % (now.numerator, now.denominator)
    for voice, els, g in wrap:
        for el, ch in zip(els, g["notes"]):
            el.find("durationType").text = ch[0].findtext("type")
            if ch[0].findall("dot"):
                d = ET.Element("dots")
                d.text = str(len(ch[0].findall("dot")))
                el.insert(list(el).index(el.find("durationType")), d)
        total, unit = sum(notated(ch[0]) for ch in g["notes"]), min(notated(ch[0]) for ch in g["notes"])
        unit = max(v for v in NAMES if v <= unit)
        while (total / unit).denominator != 1 or (total / unit / g["ratio"]).denominator != 1:
            unit /= 2
        t = ET.Element("Tuplet")
        hidden = g["start"].get("show-number") == "none"
        for tag, x in (("normalNotes", int(total / unit / g["ratio"])), ("actualNotes", int(total / unit)), ("baseNote", NAMES[unit])) + (
                (("numberType", 2),) if hidden else ()) + ((("bracketType", 2),) if g["start"].get("bracket") == "no" else ()):
            ET.SubElement(t, tag).text = str(x)
        if not hidden:
            n = ET.SubElement(t, "Number")
            ET.SubElement(n, "style").text = "tuplet"
            ET.SubElement(n, "text").text = str(int(total / unit))
        kids = list(voice)
        voice.insert(kids.index(els[0]), t)
        voice.insert(list(voice).index(els[-1]) + 1, ET.Element("endTuplet"))
    head = re.match(r"\s*<\?xml[^>]*\?>\s*", text)
    return (head.group(0) if head else "") + ET.tostring(root, encoding="unicode").replace(" />", "/>"), list(dict.fromkeys(done)), failed
