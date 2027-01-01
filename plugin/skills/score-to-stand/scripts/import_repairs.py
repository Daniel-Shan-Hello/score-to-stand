"""What MuseScore's MusicXML import (4.7.8) loses or draws otherwise than the score, put back into
its file. Called by render_part.polish_mscx with the MusicXML of the part.

Written by a test run (Dec 20, 2026) after it compared its pages with the composer's score PDF, and
taken into the skill after a review: every repair is checked on the rendered part by reading the part
back out of MuseScore (render_part.read_back).

    trill accidentals   Finale writes <accidental-mark> beside <ornaments>, not inside it, and the
                        import does not read it. The trill gets the interval it asks for, and
                        MuseScore prints the accidental over "tr" always (as the score does, also
                        where the key would make it unneeded). A trill with a wavy line loses its
                        accidental in the import wherever the file writes it (inside <ornaments>
                        too, as MuseScore's own export does): to MuseScore the two are one line
                        that begins before the chord, and the interval goes into that line.
    accidentals         a printed accidental that repeats what is in force (a courtesy accidental
                        in another octave) is dropped by the import. It is written into the note
                        again, as an accidental of the user (role 1): MusicXML's cautionary="yes"
                        would keep it too, but in parentheses. Two voices on one pitch at one
                        moment on one staff get it once.
    glissando lines     line-type="wavy" is drawn as a straight line.
    barline inside a    a repeat sign before an upbeat (<barline location="middle">) is read as a repeat
    measure             at the two ends of the measure. render_part.py lets a word stand in its place
                        through the import, and MuseScore's own barline is put there.
    tempo words         words that follow the metronome mark ("[note] = 215 - 192") are set before
                        the note by the import. They go back behind the number.
    percussion hands    two voices on the one line that strike together, one dotted and one not, are
                        drawn as two heads side by side; the score has one head with two stems. The
                        head of the lower voice is hidden (only where both heads look the same). Visible rests of the upper voice, moved up
                        to make room for rests of the lower voice that are not printed, go back.

    marks inside a      a hairpin or dynamic that begins at a note inside a tuplet is set to a whole number
    tuplet              of ticks by the import, a hair beside its note; when the file is opened again
                        MuseScore takes the hair for a gap and fills it with rests that nobody wrote
                        (a run of 32nds with a quarter rest in it). The mark goes to the note.

    beams               the last note of a beam is left to MuseScore's own beaming, which cuts it off
                        where a beat begins (three eighths from the second beat of 3/4 on), and a
                        beam over a barline is lost. Every beam is told note by note.

The notes of the .mscx are found by comparing, measure by measure and voice by voice, the pitch
classes of their chords with the voices of the MusicXML: no positions in time are needed, and a
voice that does not match is named ("NOT COMPARED") instead of guessed at. Grace notes are left
out on both sides, so that a measure with a grace note is compared like any other (an
accidental said again after a grace note that has it is one the import drops).
"""
import re
import xml.etree.ElementTree as ET
from collections import Counter
from fractions import Fraction

STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SIGN = {"flat": -1, "natural": 0, "sharp": 1, "flat-flat": -2, "double-sharp": 2, "sharp-sharp": 2}
SUBTYPE = {"flat": "accidentalFlat", "natural": "accidentalNatural", "sharp": "accidentalSharp",
           "flat-flat": "accidentalDoubleFlat", "double-sharp": "accidentalDoubleSharp", "sharp-sharp": "accidentalDoubleSharp"}
LENGTH = {"whole": 4.0, "half": 2.0, "quarter": 1.0, "eighth": .5, "16th": .25, "32nd": .125, "64th": .0625}
CHORD = re.compile(r"<Chord>.*?</Chord>", re.S)
NOTE = re.compile(r"<Note>.*?</Note>", re.S)


def midi(p):
    return 12 * (int(p.findtext("octave")) + 1) + STEP[p.findtext("step")] + int(float(p.findtext("alter") or 0))


GRACE = re.compile(r"<(?:acciaccatura|appoggiatura|grace\d+(?:after)?)/>")


def part_chords(measure):
    """{voice: [chord, ...]} of a MusicXML measure, a chord being the list of its notes. Without
    the grace notes: MuseScore's file has them on either side of their note, and the notes of
    a measure are paired with MuseScore's by the notes that have a length (what the import
    did with the grace notes themselves, the page read back at the end tells)."""
    voices = {}
    for n in measure.findall("note"):
        if n.find("rest") is not None or n.find("pitch") is None or n.find("grace") is not None:
            continue
        v = voices.setdefault(n.findtext("voice") or "1", [])
        if n.find("chord") is not None and v:
            v[-1].append(n)
        else:
            v.append([n])
    return voices


def staff_number(tag):
    """1 for '<Staff id="1">', the staff of the music that follows it in MuseScore's file; 0 for a staff of the part list."""
    found = re.search(r'id="(\d+)"', tag)
    return int(found.group(1)) if found else 0


def on_staff(voices, staff):
    """The voices of a measure, those that begin on this staff first: two staves of one part can
    hold the same notes in a measure (a solo player and the section in unison), and a voice of
    MuseScore's file is compared with the voice of its own staff before any other."""
    own = lambda v: (v[0][0].findtext("staff") or "1") == str(staff)
    return [v for v in voices.values() if own(v)] + [v for v in voices.values() if not own(v)]


def upper_second(note, mark):
    """'second,minor' and the like for a trill with this accidental over it."""
    p = note.find("pitch")
    step, octave = p.findtext("step"), int(p.findtext("octave"))
    up = "CDEFGAB"["CDEFGAB".index(step) + 1] if step != "B" else "C"
    semitones = STEP[up] + SIGN[mark] + (12 if step == "B" else 0) - STEP[step] - int(float(p.findtext("alter") or 0))
    return "second,%s" % {0: "diminished", 1: "minor", 2: "major", 3: "augmented"}[semitones] if 0 <= semitones <= 3 else None


def repair(s, part_xml, real_measure, one_line=False):
    """(text of the .mscx, what was done)."""
    root = ET.parse(part_xml).getroot()
    part = root.find("part")
    chrom, want, done = 0, [], []
    for m in part.findall("measure"):
        t = m.find("attributes/transpose")
        if t is not None:
            chrom = int(t.findtext("chromatic") or 0) + 12 * int(t.findtext("octave-change") or 0)
        # (in the order of the part: MuseScore's measures are counted, and a part that begins
        # with an upbeat numbered 0 would otherwise be compared one measure off)
        want.append((int(m.get("number")), part_chords(m), chrom))
    trills, signs, unmatched, heads, rests = [], [], [], [], []
    head, rest_of_file = s.split("<Score>", 1)
    pieces = re.split(r"(<Staff id=\"\d+\">|<Staff>)", rest_of_file)
    # Which notes have their accidental in MuseScore's file already: two voices on one pitch at
    # one moment on one staff need the sign once, and which of the two the import gave it to
    # (or neither) is only known from the whole file, both staves of a part on two staves.
    has, given = {}, set()
    for k in range(2, len(pieces), 2):
        parts = re.split(r"(<Measure(?: [^>]*)?>)", pieces[k])
        at = -1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            at += 1
            num, voices, chrom = want[at] if at < len(want) else (at + 1, {}, 0)
            for block in re.split(r"(?=<voice>)", parts[i + 1])[1:]:
                found = [c for c in CHORD.finditer(block) if not GRACE.search(c.group(0))]
                pitches = [sorted(int(x) % 12 for x in re.findall(r"<pitch>(\d+)</pitch>", c.group(0))) for c in found]
                match = next((v for v in on_staff(voices, staff_number(pieces[k - 1])) if [sorted((midi(n.find("pitch")) + chrom) % 12 for n in ch) for ch in v] == pitches), None)
                for c, ch in zip(found, match or []):
                    order = sorted(NOTE.finditer(c.group(0)), key=lambda q: int(re.search(r"<pitch>(\d+)</pitch>", q.group(0)).group(1)))
                    if len(order) == len(ch):
                        for q, n in zip(order, sorted(ch, key=lambda q: midi(q.find("pitch")))):
                            has[id(n)] = has.get(id(n)) or "<Accidental>" in q.group(0)
    # the staves of the music are those that hold measures; the measures of each count from 1
    for k in range(2, len(pieces), 2):
        parts = re.split(r"(<Measure(?: [^>]*)?>)", pieces[k])
        at = -1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            at += 1
            num, voices, chrom = want[at] if at < len(want) else (at + 1, {}, 0)
            blocks = re.split(r"(?=<voice>)", parts[i + 1])
            for b in range(1, len(blocks)):
                found = [c for c in CHORD.finditer(blocks[b]) if not GRACE.search(c.group(0))]
                pitches = [sorted(int(x) % 12 for x in re.findall(r"<pitch>(\d+)</pitch>", c.group(0))) for c in found]
                match = next((v for v in on_staff(voices, staff_number(pieces[k - 1])) if [sorted((midi(n.find("pitch")) + chrom) % 12 for n in ch) for ch in v] == pitches), None)
                if match is None:
                    if found and "<head>" not in blocks[b] and not one_line:
                        unmatched.append(num)
                    continue
                out, pos = [], 0
                over = set()                        # the upper notes of the trills so far (step, octave)
                for c, ch in zip(found, match):
                    text = c.group(0)
                    lead = ch[0]
                    before = blocks[b][pos:c.start()]   # what stands before the chord: a trill line begins there
                    if len(ch) == 1 and ch[0].find("accidental") is None and "<Accidental>" not in text \
                            and (ch[0].findtext("pitch/step"), ch[0].findtext("pitch/octave")) in over:
                        # a trill to D flat makes MuseScore write a natural before the next D, which
                        # the score does not have: it is there, but not printed
                        text = re.sub(r"(<Note>\s*(?:<eid>[^<]*</eid>)?)", r"\1<Accidental><role>1</role><subtype>%s</subtype><visible>0</visible></Accidental>"
                                      % {-1: "accidentalFlat", 0: "accidentalNatural", 1: "accidentalSharp"}[int(float(ch[0].findtext("pitch/alter") or 0))], text, count=1)
                    mark = next((x.text for x in lead.iter("accidental-mark")), None)
                    if mark in SUBTYPE and lead.find("notations/ornaments/trill-mark") is not None and "<intervalAbove>" not in text:
                        interval = upper_second(lead, mark)
                        sign = ("<Accidental><subtype>%s</subtype><visible>1</visible><placement>above</placement></Accidental>"
                                "<intervalAbove>%s</intervalAbove><ornamentShowAccidental>2</ornamentShowAccidental>" % (SUBTYPE[mark], interval))
                        # A trill with its wavy line is one line to MuseScore, which begins before
                        # the chord and carries the "tr" itself (an ornament without a sign of its
                        # own); a trill without a line is an ornament of the chord.
                        line = [x for x in re.finditer(r'<Spanner type="Trill">\s*<Trill>.*?</Spanner>', before, re.S)]
                        if interval and "<subtype>ornamentTrill</subtype>" in text:
                            text = text.replace("<subtype>ornamentTrill</subtype>", sign + "<subtype>ornamentTrill</subtype>", 1)
                            trills.append(num)
                        elif interval and line and "<intervalAbove>" not in line[-1].group(0) and "<Ornament>" in line[-1].group(0):
                            # (the ornament of the line named as the trill it is, as MuseScore's own files
                            # have it: left without a sign, the accidental is not drawn)
                            mended = line[-1].group(0).replace("<Ornament>", "<Ornament>" + sign, 1).replace("<subtype>noSym</subtype>", "<subtype>ornamentTrill</subtype>", 1)
                            before = before[:line[-1].start()] + mended + before[line[-1].end():]
                            trills.append(num)
                        if interval:
                            step, octave = lead.findtext("pitch/step"), int(lead.findtext("pitch/octave"))
                            over.add(("CDEFGABC"["CDEFGAB".index(step) + 1], str(octave + (step == "B"))))
                    printed = [n for n in ch if n.find("accidental") is not None and n.find("cue") is None and n.findtext("accidental") in SUBTYPE]
                    for n in printed:
                        twins = [x for v in voices.values() for y in v for x in y
                                 if x.find("accidental") is not None and x is not n and x.find("pitch") is not None and midi(x.find("pitch")) == midi(n.find("pitch"))
                                 and (x.findtext("staff") or "1") == (n.findtext("staff") or "1") and onset(part, num, x) == onset(part, num, n)]
                        if any(has.get(id(x)) or id(x) in given for x in twins):
                            continue                # a unison of two voices: one head, one accidental, and it is there

                        # the notes of a chord are paired from the lowest up
                        rank = sorted(ch, key=lambda q: midi(q.find("pitch"))).index(n)
                        order = sorted(NOTE.finditer(text), key=lambda q: int(re.search(r"<pitch>(\d+)</pitch>", q.group(0)).group(1)))
                        if len(order) != len(ch) or "<Accidental>" in order[rank].group(0):
                            continue
                        it = order[rank]
                        signs.append(num)
                        given.add(id(n))
                        text = text[:it.start()] + re.sub(r"(<Note>\s*(?:<eid>[^<]*</eid>)?)", r"\1<Accidental><role>1</role><subtype>%s</subtype></Accidental>"
                                                          % SUBTYPE[n.findtext("accidental")], it.group(0), count=1) + text[it.end():]
                    out.append(before + text)
                    pos = c.end()
                blocks[b] = "".join(out) + blocks[b][pos:]
            if one_line and len(blocks) == 3 and "<small>" not in parts[i + 1]:
                blocks, h, r = two_hands(blocks)
                heads += [num] * h
                rests += [num] * r
            parts[i + 1] = "".join(blocks)
        pieces[k] = "".join(parts)
    s = head + "<Score>" + "".join(pieces)
    lines = [g.get("line-type") for g in part.iter("glissando") if g.get("type") == "start"]
    if lines and all(x == "wavy" for x in lines):
        s, k = re.subn(r"<Glissando>(?!\s*<subtype>)", "<Glissando><subtype>1</subtype>", s)
        if k:
            done.append("%d glissando line(s) drawn wavy, as in the score" % k)
    # a barline inside a measure, which went through the import as a word (render_part.for_import)
    def barline(m):
        return "<BarLine>\n<subtype>%s</subtype>\n</BarLine>" % m.group(1)
    s, k = re.subn(r"<StaffText>(?:(?!</StaffText>).)*?@@barline inside the measure: ([\w-]+)@@(?:(?!</StaffText>).)*?</StaffText>", barline, s, flags=re.S)
    if k:
        done.append("%d barline(s) inside a measure (a repeat sign before an upbeat) drawn where the score has them" % k)
    # words that follow the metronome mark in the score ("[note] = 215" and then " - 192"): the
    # import sets all words of a tempo mark before the note. They go back behind the number, in
    # the weight of the number they continue.
    for d in part.iter("direction"):
        kinds = [x for dt in d.findall("direction-type") for x in dt]
        tags = [x.tag for x in kinds]
        if "metronome" not in tags or tags[-1] != "words":
            continue
        tail = "".join(x.text or "" for x in kinds[tags.index("metronome") + 1:] if x.tag == "words")
        if not tail.strip():
            continue
        esc = tail.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        pat = re.compile(r"(<text>(?:(?!</text>).)*?)(<b>|<i>)?" + r"\s*".join(re.escape(w) for w in [""] + esc.split())
                         + r"\s*(</b>|</i>)?\s*(<sym>met\w+</sym>(?:<font [^>]*/>)* = [\d.]+)(</text>)", re.S)
        s, k = pat.subn(lambda m: m.group(1) + (" " if re.search(r"[^>\s]$", m.group(1)) else "") + ("" if m.group(2) else m.group(3) or "")
                        + m.group(4) + ("" if esc.strip()[:1] in ")],.;:" else " ") + esc.strip() + m.group(5), s, count=1)
        if k:
            done.append("words after the metronome mark put back behind it, where the score has them: \"%s\"" % tail.strip())
    said = lambda ms: ", ".join("m. %d" % m for m in sorted(set(ms)))
    if trills:
        done.append("accidental over the trill put back, lost by the import: %d (%s)" % (len(trills), said(trills)))
    if signs:
        done.append("printed accidentals put back, lost by the import: %d (%s)" % (len(signs), said(signs)))
    if heads:
        done.append("one head with two stems where both hands strike together: %s" % said(heads))
    if rests:
        done.append("rests set back on the line: %s" % said(rests))
    if unmatched:
        done.append("NOT COMPARED for lost accidentals: %s" % said(unmatched))
    return s, done


def onset(part, num, note):
    """Where in its measure a note begins, in the units of the part."""
    cache = onset.cache.setdefault(id(part), {})
    if num not in cache:
        at = last = 0
        where = {}
        for e in part.find("measure[@number='%d']" % num):
            d = int(e.findtext("duration") or 0)
            if e.tag == "backup":
                at -= d
            elif e.tag == "forward":
                at += d
            elif e.tag == "note":
                where[id(e)] = last if e.find("chord") is not None else at
                if e.find("chord") is None:
                    last = at
                    at += d
        cache[num] = where
    return cache[num].get(id(note))


onset.cache = {}


def two_hands(blocks):
    """The two voices of a measure on one line: one head for both where they strike together."""
    def events(v):
        out, t = [], 0.0
        for c in re.finditer(r"<(Chord|Rest)>.*?</\1>", v, re.S):
            text = c.group(0)
            dots, kind = re.search(r"<dots>(\d)</dots>", text), re.search(r"<durationType>(\w+)</durationType>", text)
            if not kind or kind.group(1) not in LENGTH:
                return []
            n = int(dots.group(1)) if dots else 0
            out.append((t, c.group(1), text, n, c.start(), c.end()))
            t += LENGTH[kind.group(1)] * (2 - 0.5 ** n)
        return out
    up, down = events(blocks[1]), events(blocks[2])
    # (one head can stand for both only where the two look the same: an eighth note over a dotted
    # half note keeps its two heads, as the score has them)
    open_head = lambda text: re.search(r"<durationType>(\w+)<", text).group(1) if re.search(r"<durationType>(half|whole|breve)<", text) else "filled"
    at = {t: (kind, n, open_head(text)) for t, kind, text, n, _, _ in up}
    heads = rests = 0
    for t, kind, text, n, a, b in reversed(down):
        if kind == "Chord" and at.get(t, ("", 0))[0] == "Chord" and at[t][1] != n and at[t][2] == open_head(text) and "<visible>0</visible>" not in text:
            blocks[2] = blocks[2][:a] + text.replace("<pitch>", "<visible>0</visible><pitch>", 1) + blocks[2][b:]
            heads += 1
    hidden = {t for t, kind, text, *_ in down if kind == "Rest" and "<visible>0</visible>" in text}
    for t, kind, text, n, a, b in reversed(up):
        if kind == "Rest" and t in hidden and "<offset" in text:
            blocks[1] = blocks[1][:a] + re.sub(r"\s*<offset [^>]*/>", "", text) + blocks[1][b:]
            rests += 1
    return blocks, heads, rests


# ---- marks inside tuplets, and the notes and rests of MuseScore's own file ----------------------
LENGTHS = {"longa": Fraction(4), "breve": Fraction(2), "whole": Fraction(1), "half": Fraction(1, 2), "quarter": Fraction(1, 4), "eighth": Fraction(1, 8),
           "16th": Fraction(1, 16), "32nd": Fraction(1, 32), "64th": Fraction(1, 64), "128th": Fraction(1, 128), "256th": Fraction(1, 256),
           "512th": Fraction(1, 512), "1024th": Fraction(1, 1024)}
GRACE = re.compile(r"<(acciaccatura|appoggiatura|grace\d+(after)?)/>")
A_HAIR = Fraction(1, 1900)      # of a whole note: MuseScore counts 1920 ticks in it


def fraction_in(tag, text):
    x = re.search(r"<%s>\s*(-?\d+)/(\d+)\s*</%s>" % (tag, tag), text)
    return Fraction(int(x.group(1)), int(x.group(2))) if x else Fraction(0)


def pieces_of(voice):
    """The elements of a <voice> of an .mscx in order: [(name, start in the text, end)]."""
    out, at = [], 0
    for x in iter(lambda: re.compile(r"<(\w+)([^>]*?)(/?)>").search(voice, at), None):
        name, begin = x.group(1), x.start()
        if x.group(3):
            at = x.end()
        else:
            depth, at = 1, x.end()
            for y in re.compile(r"<(/?)%s\b[^>]*?(/?)>" % name).finditer(voice, x.end()):
                depth += -1 if y.group(1) else 0 if y.group(2) else 1
                if not depth:
                    at = y.end()
                    break
        out.append((name, begin, at))
    return out


def timed(voice):
    """[(name, start in the text, end, moment in whole notes from the beginning of the measure)]"""
    t, ratios, out = Fraction(0), [Fraction(1)], []
    for name, a, b in pieces_of(voice):
        text = voice[a:b]
        out.append((name, a, b, t))
        if name == "location":
            t += fraction_in("fractions", text)
        elif name == "Tuplet":
            normal, actual = (int(re.search(r"<%sNotes>(\d+)" % k, text).group(1)) for k in ("normal", "actual"))
            ratios.append(ratios[-1] * Fraction(normal, actual))
        elif name == "endTuplet":
            ratios.pop()
        elif name in ("Chord", "Rest") and not GRACE.search(text):
            kind = re.search(r"<durationType>(\w+)</durationType>", text)
            if kind and kind.group(1) in LENGTHS:
                dots = int((re.search(r"<dots>(\d)</dots>", text) or [0, 0])[1])
                t += LENGTHS[kind.group(1)] * (2 - Fraction(1, 2 ** dots)) * ratios[-1]
            else:
                t += fraction_in("duration", text)
    return out


def marks_to_their_notes(s, real_measure):
    """Marks that the import set a hair beside a note of a tuplet: at the note. Returns
    (text, [numbers of the measures in the file, counted from 1])."""
    if "<timeTick>" not in s and "<Tuplet>" not in s:
        return s, []
    blocks, moved_in = re.split(r'(<Staff id="\d+">)', s), set()
    for b in range(1, len(blocks), 2):
        parts = re.split(r"(<Measure(?: [^>]*)?>)", blocks[b + 1])
        moments = {}                            # (measure, moment the import wrote) -> the moment of the note
        voices = {}
        num = 0
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1
            for v in re.finditer(r"(<voice>)(.*?)(</voice>)", parts[i + 1], re.S):
                seq = timed(v.group(2))
                if not any(name == "location" for name, *_ in seq):
                    continue
                notes = {t for name, a, e, t in seq if name in ("Chord", "Rest")}
                last = seq[-1]
                notes.add(last[3] if last[0] not in ("Chord", "Rest") else max(notes))
                for k, (name, a, e, t) in enumerate(seq):
                    if name != "location":
                        continue
                    at = t + fraction_in("fractions", v.group(2)[a:e])
                    near = min(notes, key=lambda n: abs(n - at)) if notes else at
                    if near != at and abs(near - at) < A_HAIR:
                        moments[(num, at)] = near
                voices[(i, v.start())] = num
        if not moments:
            continue
        shift = lambda n, at: moments.get((n, at), at)
        num = 0
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1

            def voice_again(v):
                text, out, at = v.group(2), [], 0
                real = Fraction(0)              # what the steps written so far differ from those of the import by
                for name, a, e, t in timed(text):
                    piece = text[a:e]
                    out.append(text[at:a])
                    at = e
                    if name == "location":
                        step = fraction_in("fractions", piece)
                        to = shift(num, t + step)
                        new = step + (to - (t + step)) - real
                        real = to - (t + step)
                        if new != step:
                            moved_in.add(num)
                            piece = "" if not new else "<location>\n<fractions>%d/%d</fractions>\n</location>" % (new.numerator, new.denominator)
                    elif name == "Spanner":
                        def far(x):             # the way to the other end, from one true moment to the other
                            n = num + int((re.search(r"<measures>(-?\d+)</measures>", x.group(0)) or [0, 0])[1])
                            way = fraction_in("fractions", x.group(0))
                            new = shift(n, t + way) - shift(num, t)
                            if new == way:
                                return x.group(0)
                            moved_in.add(num)
                            measures = re.search(r"<measures>-?\d+</measures>", x.group(0))
                            return "<location>\n%s%s</location>" % (measures.group(0) + "\n" if measures else "",
                                                                   "<fractions>%d/%d</fractions>\n" % (new.numerator, new.denominator) if new else "")
                        head = re.search(r"<(next|prev)>\s*(<location>.*?</location>)", piece, re.S)
                        if head:
                            piece = piece[:head.start(2)] + far(re.compile(r"<location>.*?</location>", re.S).search(piece, head.start(2))) + piece[head.end(2):]
                    out.append(piece)
                out.append(text[at:])
                return v.group(1) + "".join(out) + v.group(3)
            parts[i + 1] = re.sub(r"(<voice>)(.*?)(</voice>)", voice_again, parts[i + 1], flags=re.S)
        blocks[b + 1] = "".join(parts)
    return "".join(blocks), sorted(moved_in)


def other_notes(mscx, part, real_measure, first_measure=1):
    """The measures in which MuseScore's own file, after its last layout, has other notes or rests
    than the part: [(measure, what the page misses, what it has besides)]. check_part.py reads the
    MusicXML the part was made as; this reads what is on the page. Staves are counted together
    (MuseScore keeps notes beamed across two staves on one of them)."""
    def name(kind, rest, dots):
        return "%s%s%s" % ("dotted " * dots, kind, " rest" if rest else "")
    want, got = {}, {}
    for m in part.findall("measure"):
        for x in m.findall("note"):
            if x.find("chord") is not None or x.find("grace") is not None or (x.find("rest") is not None and x.get("print-object") == "no"):
                continue
            rest = x.find("rest") is not None
            whole = rest and (x.find("rest").get("measure") == "yes" or x.findtext("type") in (None, "whole"))
            want.setdefault(int(m.get("number")), Counter())["bar rest" if whole else name(x.findtext("type"), rest, len(x.findall("dot")))] += 1
    blocks = re.split(r'(<Staff id="\d+">)', mscx)
    for b in range(1, len(blocks), 2):
        parts, num = re.split(r"(<Measure(?: [^>]*)?>)", blocks[b + 1]), first_measure - 1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            num += 1
            for x in re.finditer(r"<(Chord|Rest)>.*?</\1>", parts[i + 1], re.S):
                rest = x.group(1) == "Rest"
                if GRACE.search(x.group(0)) or (rest and "<visible>0</visible>" in x.group(0)):
                    continue
                kind = re.search(r"<durationType>(\w+)</durationType>", x.group(0)).group(1)
                dots = int((re.search(r"<dots>(\d)</dots>", x.group(0)) or [0, 0])[1])
                got.setdefault(num, Counter())["bar rest" if rest and kind in ("measure", "whole") else name(kind, rest, dots)] += 1
    out = []
    for m in sorted(set(want) | set(got)):
        a, b = want.get(m, Counter()), got.get(m, Counter())
        if a != b:
            out.append((m, dict(a - b), dict(b - a)))
    return out


def tuplets_without_number(s):
    """A tuplet whose number the score does not show (show-number="none"): the import leaves the number out, and
    MuseScore puts one in again when it reads its own file. So the file says that there is none. Returns (text, how many)."""
    return re.subn(r"(<Tuplet>(?:(?!</Tuplet>|<Number>|<numberType>).)*?</baseNote>)(?=(?:(?!</Tuplet>|<Number>|<numberType>).)*</Tuplet>)",
                   r"\1\n<numberType>2</numberType>", s, flags=re.S)


def tuplets_without_bracket(s, part_xml, real_measure):
    """A tuplet whose bracket the score has taken away (`<tuplet bracket="no">` on notes MuseScore would
    put one over: a rest at an end, or no beam). The import does not read it. Returns (text,
    [measures]). Only where every tuplet of the staff in that measure says so."""
    part = ET.parse(part_xml).getroot().find("part")
    want = []
    for m in part.findall("measure"):
        staves = {}
        for n in m.findall("note"):
            for t in n.iter("tuplet"):
                if t.get("type") == "start":
                    staves.setdefault(n.findtext("staff") or "1", []).append((t.get("bracket"), n.find("rest") is not None or n.find("beam") is None))
        want.append((int(m.get("number")), staves))
    done = set()
    blocks = re.split(r'(<Staff id="\d+">|<Staff>)', s)
    for k in range(2, len(blocks), 2):
        if "<Measure" not in blocks[k]:
            continue
        parts, at = re.split(r"(<Measure(?: [^>]*)?>)", blocks[k]), -1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            at += 1
            if at >= len(want):
                break
            num, staves = want[at]
            mine = staves.get(str(staff_number(blocks[k - 1]) or 1), [])
            if not mine or any(b != "no" for b, _ in mine) or not any(plain for _, plain in mine) or parts[i + 1].count("<Tuplet>") != len(mine):
                continue
            parts[i + 1] = re.sub(r"(<Tuplet>)", r"\1\n<bracketType>2</bracketType>", parts[i + 1])
            done.add(num)
        blocks[k] = "".join(parts)
    return "".join(blocks), sorted(done)


def beams_as_written(s, part_xml, real_measure):
    """Every beam of the part told to MuseScore note by note. Returns (text, [measures changed where
    a beam runs over the barline])."""
    part = ET.parse(part_xml).getroot().find("part")
    chrom, want = 0, []
    for m in part.findall("measure"):
        t = m.find("attributes/transpose")
        if t is not None:
            chrom = int(t.findtext("chromatic") or 0) + 12 * int(t.findtext("octave-change") or 0)
        voices = {}
        for n in m.findall("note"):
            if n.find("grace") is not None:
                continue
            v = voices.setdefault(n.findtext("voice") or "1", [])
            pitch = n.find("pitch")
            tone = [(midi(pitch) + chrom) % 12] if pitch is not None else []
            if n.find("chord") is not None and v:
                v[-1][2].extend(tone)
            elif n.find("rest") is None or n.get("print-object") != "no":
                v.append([n.find("rest") is not None, n.findtext("type"), tone, next((b.text for b in n.findall("beam") if b.get("number", "1") == "1"), None),
                          n.find("rest") is not None and (n.find("rest").get("measure") == "yes" or n.findtext("type") is None), n.findtext("staff") or "1"])
        want.append((int(m.get("number")), voices))
    over = set()
    blocks = re.split(r'(<Staff id="\d+">|<Staff>)', s)
    for k in range(2, len(blocks), 2):
        if "<Measure" not in blocks[k]:
            continue
        parts, at = re.split(r"(<Measure(?: [^>]*)?>)", blocks[k]), -1
        for i in range(1, len(parts), 2):
            if not real_measure(parts, i):
                continue
            at += 1
            if at >= len(want):
                break
            num, voices = want[at]
            staff = str(staff_number(blocks[k - 1]) or 1)
            order = [v for v in voices.values() if v and v[0][5] == staff] + [v for v in voices.values() if v and v[0][5] != staff]

            def one_voice(x):
                text = x.group(2)
                seq = [(name, a, b) for name, a, b in pieces_of(text) if name in ("Chord", "Rest") and not GRACE.search(text[a:b])
                       and not (name == "Rest" and "<visible>0</visible>" in text[a:b])]
                look = [(name == "Rest", (re.search(r"<durationType>(\w+)<", text[a:b]) or [0, None])[1],
                         sorted(int(p) % 12 for p in re.findall(r"<pitch>(\d+)</pitch>", text[a:b]))) for name, a, b in seq]
                same = lambda v: len(v) == len(look) and all(
                    w[0] == l[0] and (w[1] == l[1] or w[4]) and (w[0] or not w[2] or sorted(w[2]) == l[2]) for w, l in zip(v, look))
                match = next((v for v in order if same(v)), None)
                if match is None or not any(w[3] for w in match):
                    return x.group(0)
                out, pos = [], 0
                for (name, a, b), w in zip(seq, match):
                    mode = {"begin": "begin", "continue": "mid", "end": "mid"}.get(w[3])
                    piece = text[a:b]
                    now = (re.search(r"<BeamMode>(\w+)</BeamMode>", piece) or [0, None])[1]
                    if mode and now != mode:
                        if now == "no":
                            over.add(num)
                        piece = re.sub(r"\s*<BeamMode>\w+</BeamMode>", "", piece)
                        piece = re.sub(r"(<staffMove>|<dots>|<durationType>)", r"<BeamMode>%s</BeamMode>\n\1" % mode, piece, count=1)
                    out += [text[pos:a], piece]
                    pos = b
                return x.group(1) + "".join(out) + text[pos:] + x.group(3)
            parts[i + 1] = re.sub(r"(<voice>)(.*?)(</voice>)", one_voice, parts[i + 1], flags=re.S)
        blocks[k] = "".join(parts)
    return "".join(blocks), sorted(over)
