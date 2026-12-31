"""Plan the systems and pages of a part before MuseScore lays it out.

Left alone, MuseScore fills every system as far as it goes and every page likewise. That gives
full systems, a last system of whatever is left over, and page ends wherever they happen to
fall. A part needs more than that (house style, section 8): the player must be able to turn the
page, so a page that is turned has to end where there is time, and the systems around that
place must still look even. So the breaks are planned here, all of them at once, and handed to
MuseScore as system breaks and page breaks.

What the plan is made from
    units     what MuseScore sets side by side: a measure, or a multi-measure rest
    natural   the width of each unit when nothing stretches it, read from a trial rendering on
              one very wide system (render_part.natural_widths)
    kind      whether the player plays in a unit, has a cue there, or rests
    seconds   how long a unit lasts, from the metronome marks
    marks     rehearsal letters, tempo marks and key changes: where a system likes to start
    texts     the width of each tempo mark and other text, so that none runs out of its system

Which page ends need a turn (stated by the composer): two pages lie open on the stand, so a part of
one or two pages needs none; a part of three pages needs one, after page 1 or after page 2; a
longer part needs one after every second page. Both ways of pairing the pages are tried (turns
after the even pages, turns after the odd pages) and the cheaper one is kept. A part of three pages or
more that turns after the even pages gets a cover page in front.

What a turn is: measures of rest on both sides of the page end, at the bottom of the page, at
the top of the next, or both. A cue is not rest here: the player reads it. Five seconds are a
full turn (about three measures at a fast tempo, two or one at a slow one); less is a poorer
one, and it is taken where the music gives nothing better. Nothing here is a hard rule. A page end that
needs a turn and has no rest at all is the worst case: pages end early, and more pages are used, before
the plan accepts it.

How the plan is found: every way of cutting the units into systems and the systems into pages
gets a cost, and the cheapest is taken (dynamic programming over unit, page and system). The
cost is a sum of
    loose systems      LOOSE x (1 - fill) squared for every system; fill is natural width over
                       available width. The square makes even systems cheaper than one empty
                       system among full ones
    system starts      a small reward for a system that starts at a mark
    pages              7 systems on a page; 6 cost little on page 1 (the title takes room there)
                       and much on a later page (the last resort). A last page with one or two
                       systems costs more than 6 on page 1: the systems it lacks come from page
                       1 first (6, 7, 3 for 7, 7, 2), then from one later page (6, 6, 3 for 6, 7,
                       2), and only as long as no page turn gets much worse for it
    turns              TURN x (1 - quality) squared, and a little by the second, at every page end that needs a turn; a turn
                       with its rest at the bottom of the page is slightly cheaper than one
                       with the rest at the top of the next. A page with a turn after it may end
                       early for it, at a small cost for each system
    letters            a little for a rehearsal letter over a rest that the words of an earlier
                       tempo mark reach (it goes by the staff, the tempo mark one line higher)
    widened rests      a little for every rest that is made wider than it is by itself
    cue passages       a little for a cue passage that goes on into the next system; that is
                       allowed only where a rehearsal letter, tempo mark or key change inside
                       the passage starts the system (a letter and its tempo mark start a
                       system in the middle of a two-measure cue in one hand-made part)
    held notes         a little for a system that ends inside a note: one that is tied over the
                       barline. More when a trill line runs over that barline too (a roll or a
                       trill of two measures is then printed in two halves). A long held note
                       has to be cut somewhere, and every barline inside it costs the same
    glissandi          more for a system that ends between the two notes of a glissando: the
                       line then ends at the margin and begins again on the next system, which
                       the composer finds odd to read
    idle staves        in a part made of several staves of a section: a little for a staff that a
                       system shows without notes for part of its width (a system shows every
                       staff that has notes anywhere in it), so that a system begins where a
                       divided passage begins and ends where it ends
    crowded pages      a page that held the full number of systems and came out crowded (two
                       of its systems closer together than the composer accepts:
                       render_part.py measures it on the page)
                       costs something with that many systems and nothing with one fewer
and a system is not allowed at all when it is wider than the page, splits a cue passage
anywhere else, or crosses a break that was asked for.

Room for text. A tempo mark has to end before the next tempo mark of its system begins, before
a rehearsal letter that stands over notes (over a rest the letter can go under it), and before
the right margin. Italic text above the staff ("rit.", "a tempo", "poco a poco accelerando")
stands on one line: each has to end before the next begins and before the next rehearsal letter.
All other text has to end before the margin. Where the measures under a text
are narrower than the text, the plan widens the rests among them (`widen` in the result;
render_part.py writes it as MuseScore's measure stretch). That is how it is done by hand
("Molto lento, quasi senza tempo" and "Tempo I" side by side over a widened rest), and it keeps
a part from getting a system of two multi-measure rests only because a long tempo mark stands
over a short rest. The widths are counted into the system, so a system with much text holds
fewer measures.

The plan is checked on the rendered page by render_part.py. What MuseScore does differently
(a system that did not fit after all, a page that holds fewer systems, a text that sticks out)
comes back as `limits` and the plan is made again.
"""
import functools


SYSTEMS = 7                 # systems on a page
SYSTEMS_TWO_STAVES = 5      # in a part on two staves (harp, piano)
# A section on several staves of the score (a solo staff, staves for a divided passage): a system
# shows the staves that have notes in it, so the systems of one part are not equally tall. A page
# is then counted in hundredths of a system on one staff: every further staff of a system takes
# STAFF_EXTRA of one (4 staff spaces and the 8 between two staves, against the 4 and 18.5 that a
# system on one staff takes with the least room the house style leaves between systems), and a
# page holds PAGE_SLACK more than its full number of systems on one staff (7 systems stand 21.3
# staff spaces apart, and can come as close as 18.5). So a page takes 7 systems of which one is
# on two staves, or 5 on two staves, or 2 on four staves and 2 on one. Worked out on the house
# style's page for staves with nothing between them. Marks between the staves push them apart,
# so render_part.py measures what a further staff takes on the trial rendering and raises it
# when a page comes out too full (`staff_extra` in limits; `page_slack` likewise).
STAFF_EXTRA = 0.53
PAGE_SLACK = 0.74
SYSTEM_SP = 22.5            # staff spaces a system on one staff takes at the least distance (4 and 18.5)
WEIGHTS = dict(
    loose=100.0,            # x (1 - fill)^2 per system: 1 at 90% full, 4 at 80%, 9 at 70%
    mark=0.5,               # off for a system that starts at a rehearsal letter, tempo mark or key change
    six_first=10.0,         # page 1 with 6 systems (when MuseScore cannot fit 7 there it costs nothing: limits)
    six_later=30.0,         # a later page with 6 systems: the last resort before giving up a turn
    last_one=40.0,          # a last page with a single system: worse than one page of 6 systems
    last_two=18.0,          # a last page with two systems: more than page 1 with 6 (the composer would have 6, 7, 3 for 7, 7, 2, but not
                            # pay for it with a page turn: what is won pays for a turn of 3.6 seconds in place of 5, not for less)
    six_even=15.0,          # a later page with 6 systems where that gives the last page its second or third system (page 1 has 6 already,
                            # or needs its 7 for the turn)
    turn=400.0,             # x (1 - quality)^2 at a page end that needs a turn: 400 when there is no rest at all, 77 for a rest of
                            # 2.8 seconds, 10 for one of 4.2. A player who cannot turn in time loses notes; a page that ends early costs nobody anything
    turn_less=60.0,         # added, x (1 - quality): the last second counts too (12 for a rest of 4 seconds in place of 5)
    turn_page=15.0,         # a page with a turn after it that ends one system early for it (as much as a rest of 4.2 seconds in place of 5)
    turn_page_more=25.0,    # and for each further system it ends early: with less, pages of 4 or 5 systems came up that bought no better
                            # turn, only tighter systems. A page keeps two fifths of its systems at the least
    cover=5.0,              # the turns come after the even pages: the part gets a cover page, a sheet more
    turn_top=2.0,           # x the share of the turn's time that lies at the top of the next page
    widen=3.0,              # x the share of the system's width that rests are widened by to make room for text
    split_cue=3.0,          # a cue passage that goes on into the next system (only where a mark starts that system)
    split_tie=0.5,          # a system that ends inside a note tied over the barline: as much as a mark at a system start is worth
    split_trill=1.5,        # added to it when a trill line runs over that barline too: together as much as a system 86% full instead of 100%
    split_gliss=4.0,        # a system that ends between the two notes of a glissando: as much as a system 80% full instead of 100%
    crowded=20.0,           # a page that came out crowded, with the full number of systems again (one fewer costs nothing there):
                            # less than a last page with a single system, more than a last page with two
    letter_under=1.0,       # a rehearsal letter under the words of a tempo mark, over a rest: it goes by the staff, the tempo mark above it
    idle_staff=10.0,        # x the share of a system's width in which a further staff of a section is shown without notes
                            # (the staff of a divided passage that ends early in the system, or begins late): for one such
                            # staff empty through nine tenths of its system, as much as a system 70% full instead of 100%
    thin_system=300.0,      # in a part whose systems are not equally tall: a system less than two fifths full that is not
                            # the last (one or two measures on a line). Such a part can fill a page with a few tall
                            # systems, and without this a plan pays for a page turn with two systems of one measure each
    short_page=100.0,       # on a page without a turn, in a part whose systems are not equally tall: for every system on one staff, beyond the first,
                            # that a page could still take when it ends (as much as a turn without any rest: only where the
                            # next system is too tall for what the page already holds)
)
CROWD_STEEP = 0.0           # how much more a crowded page costs the closer its two nearest systems stand: weight x (1 + this) where they
                            # touch, hardly more where they are only a little near (it goes by the square). 0 on 10 x 13 in, where systems stand far enough apart that it has not been needed (paper.py)
TURN_SECONDS = 5.0          # a full turn: this long without playing around the page end
FIT = 0.99                  # a system may be filled this far with natural widths; what does not fit after all comes back in `limits`
HEADER_SP, KEY_SP = 5.1, 1.1            # clef and margins at the start of a system; each sharp or flat (staff spaces)
TEXT_SLACK_PT = 6.0         # a text may end this far past the margin
PULL_BACK_PT = 40.0         # text in the last unit of a system is moved left by place_text.py up to this far
MARK_GAP_PT = 6.0           # a tempo mark ends this far before the next tempo mark
LETTER_LEFT_PT = 6.0        # a rehearsal letter and its frame begin this far left of their barline
TEXT_GAP_PT = 8.0           # between two italic texts on one line (1.5 staff spaces, as place_text.py sets them)


def seconds_per_measure(part):
    """{measure number: seconds} for the part as built, from <sound tempo> and the time signature.
    Before the first metronome mark, and when there is none, a measure counts two seconds."""
    out, tempo, quarters = {}, None, 4.0
    for m in part.findall("measure"):
        t = m.find("attributes/time")
        if t is not None and t.findtext("beats") and t.findtext("beat-type"):
            try:
                quarters = sum(float(x) for x in t.findtext("beats").split("+")) * 4.0 / float(t.findtext("beat-type"))
            except ValueError:
                pass
        for s in m.iter("sound"):
            if s.get("tempo"):
                tempo = float(s.get("tempo"))
        out[int(m.get("number"))] = quarters * 60.0 / tempo if tempo else 2.0
    return out


def held_over(part):
    """{measure: "tie", "trill" or "gliss"}: the measures that begin inside something a system
    break would cut. "tie": inside a note, one tied from the measure before; "trill": a trill
    line runs over that barline as well; "gliss": the measure begins with the note a glissando
    from the measure before leads to. Cue notes do not count (a cue passage has its own rule)."""
    out, line_open, glide_from = {}, False, None
    for m in part.findall("measure"):
        num = int(m.get("number"))
        pos, tied, line_in, glide = 0, False, line_open, False
        for el in m:
            if el.tag == "note":
                played = el.find("cue") is None and el.find("grace") is None and el.find("rest") is None
                if played:
                    if pos == 0 and any(t.get("type") == "stop" for t in el.findall("tie")):
                        tied = True
                    for wavy in el.iter("wavy-line"):
                        if wavy.get("type") == "start":
                            line_open = True
                        elif wavy.get("type") == "stop":
                            line_open = False
                    # (a note in the middle of a run of glissandi carries the end of one and the beginning of the next)
                    marks = [g for tag in ("glissando", "slide") for g in el.iter(tag)]
                    if any(g.get("type") == "stop" for g in marks):
                        if glide_from is not None and glide_from != num:
                            glide = True
                        glide_from = None
                    if any(g.get("type") == "start" for g in marks):
                        glide_from = num
                if el.find("chord") is None and el.find("grace") is None:
                    pos += int(float(el.findtext("duration") or 0))
            elif el.tag == "backup":
                pos -= int(float(el.findtext("duration") or 0))
            elif el.tag == "forward":
                pos += int(float(el.findtext("duration") or 0))
        if glide:
            out[num] = "gliss"
        elif tied:
            out[num] = "trill" if line_in else "tie"
    return out


def rest_at_the_ends(notes, seconds):
    """How long a measure that is played is silent before its first note and after its last one."""
    lengths, clock, first, last = 0, 0, None, 0
    for el in notes:
        if el.find("chord") is not None or el.find("grace") is not None or el.findtext("voice", "1") != notes[0].findtext("voice", "1"):
            continue
        length = int(el.findtext("duration") or 0)
        if el.find("rest") is None:
            first, last = clock if first is None else first, clock + length
        clock += length
    if not clock or first is None or any(x.findtext("voice", "1") != notes[0].findtext("voice", "1") for x in notes):
        return 0.0, 0.0                         # (two voices: one of them may play while the other rests)
    return seconds * first / clock, seconds * (clock - last) / clock


def build_units(part, report):
    """The layout units of a part: [dict(first, last, kind, seconds, fifths, key_change, held, head, tail)].
    head, tail: the seconds of rest at the two ends of a measure that is played; they count for a turn too.
    kind is 'play', 'cue' or 'rest'; held: see held_over. In a part made of several staves of a
    section each unit also has staves: the numbers of the staves that have notes in it (the
    section's own staff always): a system shows the staves its units name."""
    starts = dict(tuple(x) for x in report["multirests"])
    cue = set(report["cue_measures"])
    secs = seconds_per_measure(part)
    held = held_over(part)
    by_number = {int(m.get("number")): m for m in part.findall("measure")}
    plays, fifths, changes, cur = set(), {}, set(), 0
    for num in sorted(by_number):
        m = by_number[num]
        k = m.find("attributes/key/fifths")
        if k is not None:
            if num > 1:
                changes.add(num)
            cur = int(k.text)
        fifths[num] = cur
        if any(n.find("rest") is None and n.find("cue") is None and n.find("grace") is None for n in m.findall("note")):
            plays.add(num)
    # A section on several staves: the staves a measure makes its system show. MuseScore shows a
    # staff that is hidden when empty wherever it has a note, a word, a dynamic or a line, so a
    # mark counts like a note (make_part.home_section_marks leaves a further staff no mark
    # without notes where it can; a tempo mark or rehearsal mark names no staff). The cue
    # stands on the section's own staff, which every system shows.
    own = next((s["staff"] for s in report.get("section") or [] if s["main"]), None)
    shown, in_line, open_since = {}, set(), None
    if own is not None:
        # measures that begin inside a line of the tempo ("rit. - - -"): see system_cost
        for num, m in sorted(by_number.items()):
            if open_since is not None:
                in_line.add(num)
            for x in m.iter("dashes"):
                open_since = num if x.get("type") == "start" else None if x.get("type") == "stop" else open_since
        for num, m in by_number.items():
            shown[num] = ({own} | {int(x.findtext("staff") or 1) for x in m.findall("note") if x.find("rest") is None}
                          | {int(d.findtext("staff")) for d in m.findall("direction") if d.findtext("staff")})
    units, num, n = [], report.get("first_measure", 1), report["measures"]
    sections = (report.get("percussion") or {}).get("sections") or []
    one_line = lambda x: bool(sections) and [s for s in sections if s["measure"] <= x][-1]["lines"] == 1
    while num <= n:
        length = starts.get(num, 1)
        kind = "play" if num in plays else "cue" if num in cue else "rest"
        # low: a rhythm cue on the one line of a percussion staff. Nothing of it stands high, so a
        # rehearsal letter over it can go by the staff, under a tempo mark, as over a rest.
        units.append(dict(first=num, last=num + length - 1, kind=kind, fifths=fifths[num], key_change=num in changes,
                          low=kind == "cue" and one_line(num), held=held.get(num),
                          seconds=sum(secs.get(x, 2.0) for x in range(num, num + length))))
        if kind == "play":
            units[-1]["head"], units[-1]["tail"] = rest_at_the_ends(by_number[num].findall("note"), secs.get(num, 2.0))
        if own is not None:
            units[-1]["staves"] = sorted(set().union(*(shown.get(x, {own}) for x in range(num, num + length))))
            units[-1]["own_staff"], units[-1]["inside_line"] = own, num in in_line
        num += length
    return units


def turn_at(units, j):
    """The turn at a page end that falls before unit j: measures and seconds without playing
    before and after it, and its quality from 0 (none) to 1 (five seconds or more). The time is
    what the hand needs. At a fast tempo five seconds are about three measures; at a slow one
    two measures, or one, are as long (two measures at quarter = 85 are 5.6 seconds).
    A cue is read, not turned through: on both sides the count stops at a cue as it stops at
    playing. A turn right after a cue would leave the player the choice of turning before the
    cue (and losing it) or after it (with no time left), so the turn goes in the rests before
    the cue, and the cue begins the next page."""
    bm = bs = am = az = 0
    k = j - 1
    while k >= 0 and units[k]["kind"] == "rest":
        bm += units[k]["last"] - units[k]["first"] + 1
        bs += units[k]["seconds"]
        k -= 1
    k = j
    while k < len(units) and units[k]["kind"] == "rest":
        am += units[k]["last"] - units[k]["first"] + 1
        az += units[k]["seconds"]
        k += 1
    if j > 0 and k < len(units):                # the rest inside the measures next to it
        before = j - 1
        while before >= 0 and units[before]["kind"] == "rest":
            before -= 1
        bs += units[before].get("tail", 0.0) if before >= 0 else 0.0
        az += units[k].get("head", 0.0)
    quality = min(1.0, (bs + az) / TURN_SECONDS)
    return dict(measures_before=bm, measures_after=am, seconds_before=round(bs, 1), seconds_after=round(az, 1), quality=round(quality, 2))


def plan(units, natural, width_pt, sp_pt, indent_pt=0.0, marks=(), cues=(), texts=(), forced_systems=(), forced_pages=(),
         limits=None, weights=None, systems_per_page=SYSTEMS, explain=(), letters=(), grow=None, odd_only=False):
    """Where the systems and pages start.

    natural   {first measure of a unit: width in points}; the first unit's width includes clef,
              key and time signature
    width_pt  width of a system from margin to margin; indent_pt: how far the first one is indented
    marks     measures with a rehearsal letter, tempo mark or key change
    cues      cue passages as lists of measure numbers: kept on one system, unless a rehearsal
              letter, tempo mark or key change inside the passage starts the next one
    texts     [dict(measure, width, offset, tempo, line)]: text that has to end inside its system;
              tempo: a tempo mark; line: italic text above the staff, which shares one line
    letters   measures with a rehearsal letter
    grow      {first measure of a unit: points it gains per unit of MuseScore's measure stretch};
              a unit that is missing or gains nothing cannot be widened. None: every unit can
    forced_systems, forced_pages   measures that must start a system or a page
    odd_only  the turns come after pages 1, 3, 5, whatever the part's length. Otherwise after the odd
              pages or the even ones, whichever is cheaper: a part that turns after the even pages
              gets a cover page (render_part.py), so that its pages 1 and 2 lie open side by side
              also where the sheets are printed on both sides
    explain   [(first measure, last measure)]: systems to say of why they may or may not be
    limits    what earlier renderings taught: dict(too_wide={first measure: last measure that
              still fits}, page_cap={page: systems that fit; in a part made of several staves of
              a section, what the systems that fit count (see STAFF_EXTRA)}, text_wider={measure: points the
              text of that measure needs beyond its own width}, letter_clear=[measures whose
              rehearsal letter found no room under a tempo mark], crowded={page: ...} pages
              that came out crowded with the full number of systems, key_sp, header_sp)

    Returns dict(system_starts, page_starts, systems, pages, turns, pairing, cost, widen) or None.
    widen = {first measure of a unit: points}: rests (or measures) that have to be that much wider
    than they are by themselves, so that the text over them has room.
    """
    w = {**WEIGHTS, **(weights or {})}
    limits = limits or {}
    n = len(units)
    index = {u["first"]: i for i, u in enumerate(units)}
    end_index = {u["last"]: i for i, u in enumerate(units)}
    nat = [natural[u["first"]] for u in units]
    pre = [0.0]
    for x in nat:
        pre.append(pre[-1] + x)
    header_sp, key_sp = limits.get("header_sp", HEADER_SP), limits.get("key_sp", KEY_SP)
    header = lambda i: 0.0 if i == 0 else (header_sp + key_sp * abs(units[i]["fifths"])) * sp_pt
    # a key change at the start of the next system is announced at the end of this one: the new
    # signature (MuseScore prints naturals only where the new key has no signature of its own)
    courtesy = lambda j: ((abs(units[j]["fifths"]) or abs(units[j - 1]["fifths"])) * key_sp + 1.0) * sp_pt if j < n and units[j]["key_change"] else 0.0
    is_mark = [u["first"] in set(marks) for u in units]
    for t in texts:                             # a tempo mark is a mark even if the list of marks leaves it out
        if t["tempo"] and t["measure"] in index:
            is_mark[index[t["measure"]]] = True
    letter_units = {index[m] for m in letters if m in index}
    can_grow = [grow is None or grow.get(u["first"], 0.0) > 1.0 for u in units]
    in_cue = set()                              # unit indexes inside a cue passage, after its first measure
    for ms in cues:
        inside = sorted(index[m] for m in ms if m in index)
        in_cue.update(inside[1:])
    no_break = {k for k in in_cue if not is_mark[k]}    # these may not start a system; a mark inside a cue passage may, at a cost
    must = {index[m] for m in forced_systems if m in index} | {index[m] for m in forced_pages if m in index}
    must_page = {index[m] for m in forced_pages if m in index}
    too_wide = {index[a]: index[b] for a, b in limits.get("too_wide", {}).items() if a in index and b in index}
    clear = set(limits.get("letter_clear", ()))
    text_at = {}
    for t in texts:
        if t["measure"] in index:
            wider = limits.get("text_wider", {}).get(t["measure"], 0.0)
            text_at.setdefault(index[t["measure"]], []).append(dict(t, width=t["width"] + wider))
    for k, here in text_at.items():             # two italic texts of one unit (both over the same rest): the second after the first
        end = None
        for t in sorted((t for t in here if t.get("line")), key=lambda t: t["offset"]):
            if end is not None and t["offset"] < end + TEXT_GAP_PT:
                t["offset"], t["chained"] = end + TEXT_GAP_PT, True
            end = t["offset"] + t["width"]

    why, widened = {}, {}

    names_pt = float(limits.get("names_pt", 0.0))

    def indent_of(i, j):
        """How far the system of units i to j-1 stands in from the margin: the first system of a
        part by indent_pt, and, in a part made of several staves of a section, a system that
        shows more than one staff by limits["names_pt"], the room of the names of its staves."""
        first = indent_pt if i == 0 else 0.0
        if names_pt and "staves" in units[i] and len(set().union(*(units[k]["staves"] for k in range(i, j)))) > 1:
            return max(first, names_pt)
        return first

    @functools.lru_cache(maxsize=None)          # (asked for again from every state of a page that reaches unit i)
    def system_cost(i, j):
        """Cost of a system holding units i to j-1, or None when it may not be (why[(i, j)] says why).
        widened[(i, j)] = {unit index: points} is the width the rests of the system have to gain
        so that its texts have room."""
        if j in no_break and j < n:
            why[(i, j)] = "the next system would start inside a cue passage"
            return None
        if any(i < k < j for k in must):
            why[(i, j)] = "a break was asked for inside it"
            return None
        # A line of the tempo ("rit. - - -") stands over the top staff its system shows. Where that is a
        # solo staff and the line goes on into a system without it, MuseScore shows the staff there for
        # the end of the line alone: an empty staff without a name, and the marks over it out of place.
        if j < n and units[j].get("inside_line"):
            tops = [min(st for k in span_ for st in units[k]["staves"]) for span_ in (range(i, j), [j])]
            if tops[0] < units[j]["own_staff"] and tops[1] != tops[0]:
                why[(i, j)] = "a line of the tempo over a staff the next system does not show would go on there"
                return None
        if i in too_wide and j - 1 > too_wide[i]:
            why[(i, j)] = "MuseScore did not fit it"
            return None
        avail = width_pt - indent_of(i, j)
        fixed = header(i) + courtesy(j)
        music = pre[j] - pre[i]
        if music + fixed > avail * FIT and j - i > 1:
            why[(i, j)] = "too wide: %.0f of %.0f pt" % (music + fixed, avail)
            return None
        # Room for text. Every text needs a stretch of music under it that is as wide as itself.
        # This is worked out with the natural widths, as if the system were not stretched at all:
        # what the stretching adds is not known beforehand (MuseScore gives most of it to rests and
        # little to measures full of notes), and it can only add room. Where the music is too
        # narrow, the rests under the text are widened, the way it is done by hand; with no rest
        # there, the measures themselves.
        extra, reasons = {}, []
        span = lambda a, b: pre[b] - pre[a] + sum(e for k, e in extra.items() if a <= k < b)

        def make_room(a, b, need, what):
            lack = need - span(a, b)
            if lack <= 0:
                return 0.0
            where = [k for k in range(a, b) if units[k]["kind"] == "rest" and can_grow[k]] or [k for k in range(a, b) if can_grow[k]]
            if not where:
                return lack
            total = sum(nat[k] for k in where)
            for k in where:
                extra[k] = extra.get(k, 0.0) + lack * nat[k] / total
            reasons.append((lack, what))
            return 0.0

        tempo = [(k, t) for k in range(i, j) for t in sorted(text_at.get(k, []), key=lambda t: t["offset"]) if t["tempo"]]
        for (ka, ta), (kb, tb) in zip(tempo, tempo[1:]):    # a tempo mark ends before the next one begins
            if kb > ka:
                make_room(ka, kb, ta["offset"] + ta["width"] + MARK_GAP_PT - tb["offset"],
                          "the tempo mark of m. %d before the one of m. %d" % (units[ka]["first"], units[kb]["first"]))
        under = 0.0
        for ka, ta in tempo:                    # rehearsal letters that the words of an earlier tempo mark reach
            for k in range(ka + 1, j):
                if k not in letter_units:
                    continue
                need = ta["offset"] + ta["width"] + MARK_GAP_PT + LETTER_LEFT_PT
                if (units[k]["kind"] != "rest" and not units[k].get("low")) or units[k]["first"] in clear:
                    # over notes there is no room for it by the staff: the tempo mark has to end before it
                    make_room(ka, k, need, "the tempo mark of m. %d before the letter of m. %d" % (units[ka]["first"], units[k]["first"]))
                elif span(ka, k) < need:
                    under += w["letter_under"]  # over a rest it goes by the staff, the tempo mark one line higher
        # italic text above the staff stands on one line by the staff, where a rehearsal letter
        # stands too: each ends before the next text of that line and before the next letter
        line = [(k, t) for k in range(i, j) for t in sorted(text_at.get(k, []), key=lambda t: t["offset"]) if t.get("line")]
        for (ka, ta), (kb, tb) in zip(line, line[1:]):
            if kb > ka:
                make_room(ka, kb, ta["offset"] + ta["width"] + TEXT_GAP_PT - tb["offset"],
                          "'%s' (m. %d) before '%s'" % (ta.get("text", ""), units[ka]["first"], tb.get("text", "")))
        for ka, ta in line:
            if ta.get("chained"):               # the second text over one rest ends inside that rest
                make_room(ka, ka + 1, ta["offset"] + ta["width"] + TEXT_GAP_PT, "'%s' after the text before it, over the rest of m. %d" % (ta.get("text", ""), units[ka]["first"]))
            k = next((k for k in range(ka + 1, j) if k in letter_units), None)
            if k is not None:
                make_room(ka, k, ta["offset"] + ta["width"] + TEXT_GAP_PT + LETTER_LEFT_PT,
                          "'%s' (m. %d) before the letter of m. %d" % (ta.get("text", ""), units[ka]["first"], units[k]["first"]))
        for k in range(i + 1, j):               # every text ends inside its system
            for t in text_at.get(k, []):
                # (text in the last measure of a system is moved left onto the page by place_text.py,
                # but not in a measure with a rehearsal letter or tempo mark)
                slack = TEXT_SLACK_PT if t["tempo"] or k < j - 1 or is_mark[k] else PULL_BACK_PT
                # (the signature that announces a key change at the end of the system is not counted as
                # room: with it counted, "L'istesso tempo" ended 20 pt past the margin in five parts)
                make_room(k, j, t["offset"] + t["width"] - slack, "'%s' (m. %d) before the end of the system" % (t.get("text", ""), units[k]["first"]))
        more = sum(extra.values())
        if music + more + fixed > avail * FIT and j - i > 1:
            why[(i, j)] = "too wide with the room its text needs: %.0f of %.0f pt (%s)" % (
                music + more + fixed, avail, "; ".join("%.0f pt for %s" % r for r in sorted(reasons, reverse=True)[:2]))
            return None
        widened[(i, j)] = extra
        fill = min(1.0, (music + fixed) / avail)
        cut = units[j].get("held") if j < n else None      # the next system would begin inside a note, or at the end of a glissando
        # a further staff of a section is shown through the whole system once it has notes anywhere
        # in it: a system likes to begin where such a staff begins and to end where it ends
        idle = 0.0
        if "staves" in units[i] and music > 0:
            shown = set().union(*(units[k]["staves"] for k in range(i, j)))
            if len(shown) > 1:
                idle = sum(nat[k] for k in range(i, j) for st in shown if st not in units[k]["staves"]) / music
        thin = w["thin_system"] if "staves" in units[i] and fill < 0.4 and j < n else 0.0
        return (w["loose"] * (1.0 - fill) ** 2 - (w["mark"] if i and is_mark[i] else 0.0) + under + w["widen"] * more / avail
                + w["idle_staff"] * idle + thin
                + (w["split_cue"] if j < n and j in in_cue else 0.0)
                + {None: 0.0, "tie": w["split_tie"], "trill": w["split_tie"] + w["split_trill"], "gliss": w["split_gliss"]}[cut])

    def explained(a, b):
        if a not in index or b not in end_index:
            return dict(first=a, last=b, cost=None, why="no system can start or end there (inside a multi-measure rest)")
        c = system_cost(index[a], end_index[b] + 1)
        return dict(first=a, last=b, cost=None if c is None else round(c, 2), why="" if c is not None else why.get((index[a], end_index[b] + 1), ""))

    @functools.lru_cache(maxsize=None)
    def turn_cost(j):
        t = turn_at(units, j)
        total = t["seconds_before"] + t["seconds_after"]
        return w["turn"] * (1.0 - t["quality"]) ** 2 + w["turn_less"] * (1.0 - t["quality"]) + (w["turn_top"] * t["seconds_after"] / total if total else 0.0)

    # A page is counted in hundredths of a system on one staff (ONE). In a part on one staff, or
    # on two that every system shows, every system counts ONE and a page holds systems_per_page of
    # them. In a part made of several staves of a section a system counts more for every further
    # staff it shows, and a page holds a little more than its full number (STAFF_EXTRA, PAGE_SLACK).
    ONE = 100
    varied = any("staves" in u for u in units)
    extra = int(round(ONE * limits.get("staff_extra", STAFF_EXTRA)))
    fewest = max(2, -(-2 * systems_per_page // 5))         # systems on a page that ends early for a turn: 3 of 7, 2 of 5
    full = int(round(ONE * (systems_per_page + (limits.get("page_slack", PAGE_SLACK) if varied else 0.0))))

    def staves_of(i, j):
        return sorted(set().union(*(units[k].get("staves", ()) for k in range(i, j)))) if varied else []

    def solve(turn_after, short=0):
        """Cheapest plan when page p needs a turn after it for turn_after(p). short: the plan found first has
        only so many systems on its last page (one or two); then among the plans with more there, up to three,
        and with a later page of 6 systems at the price of six_even, because its system goes to the last page."""
        six_later = min(w["six_even"], w["six_later"]) if short else w["six_later"]
        # (what a rendering taught about a page comes back in systems on one staff: page_cap)
        cap = functools.lru_cache(maxsize=None)(lambda p: int(round(ONE * limits["page_cap"][p])) if p in limits.get("page_cap", {}) else full)
        # a page that came out crowded with the full number of systems: that number costs, one fewer does not
        # (and the more, the closer its two nearest systems stand: limits["crowded"][page][2], of limits["crowded_under"] points)
        near = lambda t: max(0.0, 1.0 - t[2] / limits["crowded_under"]) ** 2 if CROWD_STEEP and limits.get("crowded_under") else 0.0
        crowded = {int(p): w["crowded"] * (1.0 + CROWD_STEEP * near(t)) for p, t in limits.get("crowded", {}).items() if cap(int(p)) == full}
        INF = float("inf")
        best = {(0, 1, 0, 0): (0.0, None)}      # (unit, page, systems on the page so far, what they count)
        layers = [set() for _ in range(n + 1)]  # the states that start at each unit
        layers[0].add((0, 1, 0, 0))
        done = (INF, None)
        for i in range(n):
            for state in sorted(layers[i]):
                _, p, s, load = state
                here = best[state][0]
                shown, count, holds, turns_here = set(), 0, cap(p), turn_after(p)
                for j in range(i + 1, n + 1):
                    if varied:
                        shown.update(units[j - 1].get("staves", ()))
                        count = len(shown)
                    load2 = load + ONE + extra * max(0, count - 1)
                    if load2 > holds and s:
                        break                   # the page has no room for a system this tall, nor for a longer one, which shows no fewer staves
                    c = system_cost(i, j)
                    if c is None:
                        if pre[j] - pre[i] + header(i) > width_pt and j - i > 1:
                            break               # wider than the page: nothing longer fits either
                        continue
                    total, s2 = here + c, s + 1
                    room = (holds - load2) // ONE          # systems on one staff the page could still take
                    if j == n:
                        if short and not short < s2 <= 3:
                            continue
                        total += w["last_one"] if s2 == 1 and p > 1 else w["last_two"] if s2 == 2 and p > 1 else 0.0
                        total += crowded[p] if p in crowded and room <= 0 else 0.0
                        if total < done[0]:
                            done = (total, state)
                        continue
                    steps = []
                    if room >= 1 and j not in must_page:
                        steps.append(((j, p, s2, load2), total))
                    ends_page = None
                    if j in must_page:
                        ends_page = 0.0
                    elif room <= 0:
                        ends_page = crowded.get(p, 0.0)
                    elif turns_here and s2 >= fewest:
                        # it may end early for the turn: so far and no farther
                        ends_page = 0.0 if room == 1 and p in crowded else min(w["turn_page"], w["six_first"] if p == 1 else w["turn_page"]) + w["turn_page_more"] * (room - 1)
                    elif room == 1 and holds == full:
                        ends_page = 0.0 if p in crowded else w["six_first"] if p == 1 else six_later
                    elif varied:
                        # A page that ends with room for two systems or more: only in a part whose
                        # systems are not equally tall, where the next system (one on three or
                        # four staves) may not fit under what the page already holds
                        ends_page = (w["six_first"] if p == 1 else w["six_later"]) + w["short_page"] * (room - 1)
                    if ends_page is not None:
                        steps.append(((j, p + 1, 0, 0), total + ends_page + (turn_cost(j) if turns_here else 0.0)))
                    for nxt, cost in steps:
                        if cost < best.get(nxt, (INF,))[0]:
                            best[nxt] = (cost, state)
                            layers[j].add(nxt)
        if done[1] is None:
            return None
        chain, state = [], done[1]
        while state is not None:
            chain.append(state)
            state = best[state][1]
        chain.reverse()                         # the state before each system
        starts = [c[0] for c in chain]
        page_of = [c[1] for c in chain]
        return dict(cost=done[0], starts=starts, page_of=page_of)

    tries = []
    odd = ("turns after the odd pages", lambda p: p % 2 == 1)
    for name, need in ((odd,) if odd_only else (("turns after the even pages", lambda p: p % 2 == 0), odd)):
        got = solve(need)
        if got is None:
            continue
        last = sum(1 for p in got["page_of"] if p == max(got["page_of"]))
        if last < 3 and max(got["page_of"]) > 1:
            fuller = solve(need, last)
            if fuller and fuller["cost"] < got["cost"]:
                got = fuller
        pages = max(got["page_of"])
        if name.endswith("odd pages") and pages < 3 and not odd_only:
            continue                            # two pages lie open: no turn to plan for
        if name.endswith("even pages") and pages > 2:
            got["cost"] += w["cover"]
        tries.append((got["cost"], name, need, got))
    if not tries:
        return None
    cost, name, need, got = min(tries, key=lambda t: t[0])
    starts, page_of = got["starts"], got["page_of"]
    ends = starts[1:] + [n]
    systems, widen = [], {}
    for a, b, p in zip(starts, ends, page_of):
        avail = width_pt - indent_of(a, b)
        system_cost(a, b)                       # (again, for the room its text needs)
        room = {units[k]["first"]: round(e, 1) for k, e in sorted(widened.get((a, b), {}).items()) if e >= 1.0}
        widen.update(room)
        systems.append(dict(first=units[a]["first"], last=units[b - 1]["last"], page=p,
                            fill=round(min(1.0, (pre[b] - pre[a] + header(a) + courtesy(b)) / avail), 2)))
        if varied:                              # the staves the system shows, and what it counts on its page
            systems[-1]["staves"] = staves_of(a, b)
            systems[-1]["counts"] = round(1.0 + extra / ONE * max(0, len(systems[-1]["staves"]) - 1), 2)
        if room:
            systems[-1]["widened"] = round(sum(room.values()))
        if b < n and units[b].get("held"):              # the system ends inside a note (the review names a trill cut in two)
            systems[-1]["ends_inside"] = units[b]["held"]
        if b < n and system_cost(a, b + 1) is None:     # what kept the next measures out of this system
            systems[-1]["not_longer"] = why.get((a, b + 1), "")
    page_starts = [units[starts[k]]["first"] for k in range(1, len(starts)) if page_of[k] != page_of[k - 1]]
    pages = max(page_of)
    turns = []
    for k in range(1, len(starts)):
        if page_of[k] != page_of[k - 1]:
            t = turn_at(units, starts[k])
            t.update(after_page=page_of[k - 1], before_measure=units[starts[k]]["first"], needed=bool(need(page_of[k - 1])) and (pages > 2 or odd_only))
            turns.append(t)
    return dict(system_starts=[units[i]["first"] for i in starts[1:]], page_starts=page_starts, systems=systems,
                pages=[sum(1 for p in page_of if p == q) for q in range(1, pages + 1)], turns=turns,
                pairing=name if pages > 2 or odd_only else "one or two pages: no turn needed", cost=round(cost, 1), widen=widen,
                other=[dict(pairing=nm, cost=round(c, 1)) for c, nm, _, _ in tries if nm != name],
                explained=[explained(a, b) for a, b in explain])
