"""Plan the rests of one part: multi-measure rests, bar rests and cue positions.

This is the house style of references/house-style.md (sections 6 and 7.1) written as code.
It decides WHERE things go. It does not choose which instrument to cue and writes no notation.

Input
    play       set of measure numbers in which the player has notes
    n          number of measures in the piece
    ev         structural events of the score, from score_events.structure()
    shows_key  False for a part without key signatures (unpitched percussion)

Output of plan()
    kinds      {measure: 'P' plays | 'C' cue | 'M' inside a multi-measure rest | 'R' bar rest}
    multirests [(first measure, length)]
    cues       [(first measure, length, role)]   role: 'entry' | 'anchor' | 'anchor at a letter' |
                                                 'anchor by count' | 'opening' | 'cadenza end'
    long       [(first measure, length)]         stretches left without a cue that are longer than the limit
    form       [text]                            what rule 5 changed, for the review

Rules
    1. A rest of one measure is a bar rest. A rest of two measures or more becomes a multi-measure
       rest, but a new one starts at every rehearsal letter, tempo mark, "a tempo" and key change
       (key changes only if the part shows key signatures), at a repeat barline and at the
       bracket of a first or second ending, and a general pause ("G.P.") is a rest of its own,
       from its first measure to its last. A measure of rest over which the score gives this
       part a fermata stands by itself, a bar rest under its fermata (make_part.py sees to that:
       it is the one break that differs from part to part). A key change inside a solo cadenza
       does not start a new rest: it means nothing to a player who rests through the cadenza,
       and make_part.py writes the new key signature where that rest begins.
    2. A rest of more than two measures before an entrance ends with a cue: one measure after 3
       or 4 measures, two measures after 5 or more. The measures are counted from the last thing
       the player had, playing or an earlier cue in the same rest: four measures after the cue at
       the end of a cadenza get one measure, however long the whole rest is.
       Before the first entrance of the piece there is a cue also after a rest of one or two
       measures: one measure, the last before the entrance.
    3. Landmark cues. A piece has a list of passages where a landmark cue can stand, the same
       for all parts (landmark_pool: on a rehearsal letter, a new tempo or a key change; the
       composer or whoever judges the draft replaces it by the passages a player would
       recognize). A part takes from the list only where it would
       otherwise rest for more than `limit` measures without a cue (ten or more, and never more
       than twelve written measures: see limit_for), counted from the last fermata or general
       pause, which every player hears: the last passage the limit allows, or else the first
       one there is if it comes within twelve written measures, provided `before` measures of
       rest lie before it and `after` measures after it, before the part plays or its entrance
       cue begins. Where measures are
       counted two or more as one and these counts do not fit into the stretch, the counts of
       one written measure are tried (three before, two after, two measures long).
       Where the list has nothing within twelve measures for a stretch that is too long, the
       cue goes on the last rehearsal letter the limit allows (role 'anchor at a letter': two
       measures from the letter). The composer: sixteen measures of rest that run through a
       letter get a cue at the beginning of the letter; and a cue that the count put one
       measure after a letter belongs on the letter's first two measures. Where there is no
       such letter, the cue is the first passage of the list further on (measures counted one
       by one), or else it goes to the measure where the limit is reached, with the role
       'anchor by count'; a rehearsal letter that would stand inside that cue takes it. The
       place of a cue at a letter or by count is not chosen by ear: whoever reviews the plan
       looks whether something a player would recognize is near.
       A stretch only a little over the limit in which neither a passage of the list nor the
       count fits (ten to twelve measures) keeps no landmark, with or without a letter in it.
    3a. A rest that opens the piece and has a landmark by rule 3 has a cue on the first
       measures of the piece as well (role 'opening'): the passage of the list that starts in
       m. 1, or else the first two measures. It is added to the landmarks of rule 3, which
       stay where they are; it is left out where fewer than `before` measures of rest would
       lie between it and the next cue. A rest too short to hold a landmark (ten to about
       thirteen measures before the cue of the first entrance) gets none.
    4. A solo cadenza gets no landmark inside it. Its last two measures are in the list.
    5. Rules 1 to 4 read the measures as they are written. Where the music is played otherwise
       (a repeat, first and second endings, "D.S. al Coda": ev["order"], the measures as they
       are played), a cue shows what the player hears before he comes in (follow_form): the cue
       before a coda that is reached from "To Coda" stands before "To Coda"; no cue runs from
       one ending into the next or across a jump; an entrance that is reached by going back
       after a rest gets its cue from the measures before the repeat barline or the "D.S.".
       The rests are still counted as written.

Rules 2 to 4 give a first draft of decisions the composer makes by ear. references/cue-decisions.md
says how the draft is judged afterwards, and how far the draft reproduces hand-made parts.
"""

ENTRY_SHORT, ENTRY_LONG = 1, 2      # cue measures before an entrance after a short / long rest
LONG_REST = 5                       # this many measures or more without anything count as long
ANCHOR_LEN = 2
LIMIT = 9                           # ten measures or more without a cue call for a landmark ("about ten", house style 7.1)
WRITTEN_LIMIT = 12                  # and never more than twelve written measures, however short they are: a long
                                    # count of fast measures is easily miscounted (the composer; house style 7.1)
BEFORE, AFTER = 3, 2                # measures of rest a landmark cue needs before it and after it
# All of these are counts of measures as the composer's own pieces have them, about two seconds
# each. Where a piece goes in one beat to the measure (a fast 2/4 or 3/8), the piece file says how
# many written measures are counted as one ("measures_counted_as_one"), and every count here is
# multiplied by that number: `unit` below.


def break_points(ev, shows_key=True):
    """Measures at which a multi-measure rest may not continue."""
    b = set(ev["rehearsal"]) | set(ev["tempo"]) | set(ev["other"])
    b |= set(ev.get("repeat", ()))               # a repeat barline or the bracket of an ending is not hidden inside a rest
    b |= {x for first, last in ev.get("pause", ()) for x in (first, last + 1)}     # a general pause is a rest of its own
    b |= set(ev.get("time", ()))                 # a new time signature is printed: MuseScore ends the rest there
    b |= set(ev.get("double", ()))               # so it does after a double barline of the part
    b |= {x for m in ev.get("jump", ()) for x in (m, m + 1)}       # a segno, a coda, "D.S. al Coda": never inside a rest
    b |= {x for m in ev.get("irregular", ()) for x in (m, m + 1)}  # so it does at a measure of another length, and after it
    b |= set(ev.get("renumbered", ()))           # the score's own numbers jump there: a cut, the next excerpt
    if shows_key:
        b |= set(ev["key"]) - cadenza_keys(ev)
    return b


def segment_rests(rest_measures, breaks):
    """Split rest measures into ([(first, length) multi-measure rests], [bar-rest measures])."""
    multi, single = [], []
    chunk = []

    def flush():
        if len(chunk) == 1:
            single.append(chunk[0])
        elif chunk:
            multi.append((chunk[0], len(chunk)))

    for m in sorted(rest_measures):
        if chunk and (m != chunk[-1] + 1 or m in breaks):
            flush()
            chunk = []
        chunk.append(m)
    flush()
    return multi, single


def limit_for(unit=1):
    """The most measures a part rests without a cue: ten counted measures less one, at most twelve written."""
    return min((LIMIT + 1) * unit - 1, WRITTEN_LIMIT)


def resets_for(ev, unit=1):
    """Measures after which the count of a rest starts again: a fermata, the end of a general
    pause. Only where the twelve written measures are the limit (see plan)."""
    if limit_for(unit) >= (LIMIT + 1) * unit - 1:
        return []
    return sorted(set(ev.get("fermata", ())) | {last for first, last in ev.get("pause", ())})


def entry_cue_len(run_len, unit=1):
    if run_len <= 2 * unit:
        return 0
    return (ENTRY_SHORT if run_len < LONG_REST * unit else ENTRY_LONG) * unit


def cadenzas(ev, n):
    """[(first, last)] measure ranges announced by system text containing 'cadenza'."""
    out = []
    marks = sorted(set(ev["rehearsal"]) | set(ev["tempo"]))
    for m, text in sorted(ev["tempo"].items()):
        if "cadenza" in text.lower():
            later = [x for x in marks if x > m]
            out.append((m, later[0] - 1 if later else n))
    return out


def too_long(play, cued, n, ev, unit=1):
    """[(first, last)]: rests of 14 measures or more (13, where measures are counted two or more as
    one) before the last note of the part in which it has no cue. The count starts again as in plan() (a fermata, a general pause); a
    solo cadenza is left out (rule 4). Rule 3 leaves such a rest where the next passage of the
    list stands further on. The composer called 15, 16 and 19 measures too many, and has left 11
    and 13 in parts of his own, so it is named for whoever judges the cues."""
    most = WRITTEN_LIMIT if unit > 1 else WRITTEN_LIMIT + 1
    cads, resets = cadenzas(ev, n), resets_for(ev, unit)
    out, a = [], None
    end = max(play, default=0)
    for m in range(1, end + 1):
        free = m not in play and m not in cued and not any(x <= m <= y for x, y in cads)
        if a is not None and (not free or m - 1 in resets):
            if m - a > most:
                out.append((a, m - 1))
            a = None
        if free and a is None:
            a = m
    return out


def cadenza_keys(ev):
    """Key changes inside a solo cadenza, after its first measure. They do not break a rest."""
    n = ev.get("measures") or max([0] + list(ev["rehearsal"]) + list(ev["tempo"]) + list(ev["key"]))
    return {m for m in ev["key"] if any(a < m <= b for a, b in cadenzas(ev, n))}


def landmark_pool(ev, n, unit=1):
    """The passages where a landmark cue can stand, drafted from the marks of the score:
    [(first, last)]. On a rehearsal letter, a tempo mark, an "a tempo" or a key change, from its
    first measure: there the new music begins, and the measures before it are often only the end
    of an accompaniment. The last two measures of a cadenza; nothing inside a cadenza. Where two
    marks stand so close that their passages would overlap, the letter goes first, then the new
    tempo. (Two measures: times `unit`.)"""
    length = ANCHOR_LEN * unit
    cads = cadenzas(ev, n)
    pool = [(b - length + 1, b) for a, b in cads if b < n]
    for marks in (ev["rehearsal"], ev["tempo"], ev["other"], ev["key"]):
        for m in sorted(marks):
            if m <= length or any(a <= m <= b for a, b in cads):
                continue
            p = (m, min(m + length - 1, n))
            if not any(p[0] <= q[1] and q[0] <= p[1] for q in pool):
                pool.append(p)
    return sorted(pool)


def performance_order(form, first, n):
    """The measures in the order they are played: [measure numbers], with a repeated section twice
    (or as often as its barline says), the first ending the first time and the second the second
    time, and "D.S." or "D.C." followed back, to "Fine" or by "To Coda" into the coda. After a
    "D.S." or "D.C." repeats are not taken again and the last ending is played, as is usual.
    form: make_part.form_of. If the form cannot be followed (a jump with nowhere to go, a loop),
    the measures come as they are written."""
    plain = list(range(first, n + 1))
    if not form:
        return plain
    start, end = set(form.get("start", ())), {int(k): v for k, v in form.get("end", {}).items()}
    endings = [(set(nums), a, b) for nums, a, b in form.get("endings", ())]
    back = form.get("back")
    if not (end or endings or back):
        return plain
    bracket_at = {a: (nums, a, b) for nums, a, b in endings}
    groups = []                                 # brackets that follow one another: one set of endings
    for nums, a, b in sorted(endings, key=lambda e: e[1]):
        if groups and groups[-1][-1][2] + 1 == a:
            groups[-1].append((nums, a, b))
        else:
            groups.append([(nums, a, b)])
    group_of = {a: g for g in groups for _, a, _ in g}
    passes_of = {}                              # {measure of an end barline: how often its section is played}
    for g in groups:
        for nums, a, b in g:
            for x in range(a, b + 1):
                if x in end:
                    passes_of[x] = max(end[x], max(max(k) for k, _, _ in g))
    order, m, section, passes, jumped = [], first, first, {}, False
    to_coda = to_fine = False
    for _ in range(40 * (n - first + 2)):
        if m > n:
            return order
        if m in start:
            section = m
        if m in bracket_at:
            nums, a, b = bracket_at[m]
            g = group_of[a]
            take = (a == g[-1][1]) if jumped else passes.get(section, 1) in nums
            if not take:
                m = b + 1
                if a == g[-1][1]:               # past the last ending without playing it: nothing more of this section
                    section = m
                continue
        order.append(m)
        if to_coda and form.get("tocoda") == m and form.get("coda") is not None:
            m, to_coda = form["coda"], False
            section = m
            continue
        if to_fine and form.get("fine") == m:
            return order
        if m in end and not jumped and passes.get(section, 1) < passes_of.get(m, end[m]):
            passes[section] = passes.get(section, 1) + 1
            m = section
            continue
        if m in group_of and m == group_of[m][-1][2] or any(m == g[-1][2] for g in groups):
            section = m + 1                     # after the last ending a new section begins
        elif m in end:
            section = m + 1
        if back and back[0] == m and not jumped:
            target = form.get("segno") if back[1] == "ds" else first
            if target is None:
                return plain
            jumped, to_coda, to_fine = True, back[2] == "coda", back[2] == "fine"
            m = section = target
            continue
        m += 1
    return plain


def follow_form(cues, play, order, unit=1):
    """Rule 5: a cue shows what the player hears, in the order it is played.
    cues: [(first, length, role)] as planned from the page. Returns them changed where the page and
    the performance differ (a repeat, an ending, a jump), and the notes of what was changed.
      - A cue before an entrance that is never reached from the measure before it on the page (the
        coda after "D.S. al Coda": it is reached from "To Coda") goes; the entrance gets its cue
        from the measures that lead to it when it is played.
      - No cue runs from one ending into the next, or across a jump: it keeps the measures that are
        played one after the other (before an entrance, those that lead to it).
      - An entrance that is reached by going back (the beginning of a repeat, the segno) or by a
        jump, after a rest that was not counted on the page, gets a cue by rule 2 where the
        measures before it, as played, are rest."""
    after = {}                                  # measure -> the measures played straight before it
    for a, b in zip(order, order[1:]):
        after.setdefault(b, set()).add(a)
    joined = lambda a, b: a in after.get(b, ())
    out, notes = [], []
    for first, length, role in sorted(cues):
        e = first + length
        if role == "entry" and e - 1 not in after.get(e, ()) and e in after:
            notes.append("the cue at mm. %d-%d does not lead to m. %d when the music is played; it is taken out" % (first, e - 1, e))
            continue
        ms = list(range(first, e))
        runs = [[ms[0]]]
        for x in ms[1:]:
            if joined(x - 1, x):
                runs[-1].append(x)
            else:
                runs.append([x])
        keep = runs[-1] if role == "entry" else max(runs, key=lambda r: (len(r), r[0]))
        if len(keep) < length:
            notes.append("the cue at mm. %d-%d is cut to m. %s: its measures are not played one after the other" %
                         (first, e - 1, "%d" % keep[0] if len(keep) == 1 else "%d-%d" % (keep[0], keep[-1])))
        out.append((keep[0], len(keep), role))
    cued = {x for first, length, _ in out for x in range(first, first + length)}
    for i in range(1, len(order)):
        e = order[i]
        if e not in play or order[i - 1] in play or order[i - 1] in cued:
            continue
        j = i
        while j > 0 and order[j - 1] not in play and order[j - 1] not in cued:
            j -= 1
        heard = order[j:i]                      # the rest before this entrance, as it is played
        if heard == list(range(e - len(heard), e)):
            continue                            # as on the page: planned there
        k = entry_cue_len(len(heard), unit)
        if not k and j == 0:
            k = min(ENTRY_SHORT * unit, len(heard))
        if not k:
            continue
        keep = [heard[-1]]
        while len(keep) < k and len(heard) > len(keep) and heard[-len(keep) - 1] == keep[0] - 1:
            keep.insert(0, heard[-len(keep) - 1])
        out.append((keep[0], len(keep), "entry"))
        cued |= set(keep)
        notes.append("m. %d is reached from m. %d when the music is played: its cue stands in m. %s" %
                     (e, heard[-1], "%d" % keep[0] if len(keep) == 1 else "%d-%d" % (keep[0], keep[-1])))
    # a landmark that a cue before an entrance now covers gives way
    entry = {x for first, length, role in out if role == "entry" for x in range(first, first + length)}
    out = [c for c in out if c[2] == "entry" or not any(x in entry for x in range(c[0], c[0] + c[1]))]
    return sorted(set(out)), notes


def plan(play, n, ev, shows_key=True, pool=None, limit=None, before=None, after=None, unit=1):
    """pool: the landmark passages of the piece, [(first, last)]; None for the draft made from the marks.
    unit: how many written measures are counted as one (see the constants above)."""
    limit = limit_for(unit) if limit is None else limit
    # Where the twelve written measures are the limit (measures counted two or more as one), a
    # fermata or a general pause starts the count again, a landmark is tried with the counts of
    # one written measure where the others do not fit, and a passage of the list that comes
    # later than twelve written measures gives way to a landmark at a letter or by count. Counted
    # measure by measure (the composer's own pieces) such a passage gives way to a letter only.
    capped = limit < (LIMIT + 1) * unit - 1
    before = BEFORE * unit if before is None else before
    after = AFTER * unit if after is None else after
    anchor = ANCHOR_LEN * unit
    breaks = break_points(ev, shows_key)
    resets = resets_for(ev, unit)
    cads = cadenzas(ev, n)
    in_cadenza = lambda m: any(a <= m <= b for a, b in cads)
    pool = sorted(tuple(p) for p in (landmark_pool(ev, n, unit) if pool is None else pool))
    letters = sorted(ev["rehearsal"])
    kinds = {m: "P" for m in play}
    cues = []

    m = 1
    while m <= n:
        if m in play:
            m += 1
            continue
        a = m
        while m + 1 <= n and m + 1 not in play:
            m += 1
        b = m                                   # the run of rest is a..b
        m += 1
        if b == n:                              # the player never comes back: no cues
            continue
        k = entry_cue_len(b - a + 1, unit)
        if a == 1 and not k:                    # before the first entrance of the piece: always a cue
            k = min(ENTRY_SHORT * unit, b)
        own = len(cues)                         # the cues of this rest start here
        if k:
            cues.append((b - k + 1, k, "entry"))
        last = b - k                            # last measure still open for landmarks
        # The last two measures of a cadenza are always cued (rule 4); between such cues, and
        # outside a cadenza, the limit decides.
        fixed = [(cb - anchor + 1, cb) for ca, cb in cads if a <= cb - anchor + 1 and cb <= last]
        for f in fixed:
            cues.append((f[0], anchor, "cadenza end"))
        edges = [a] + [x for f in fixed for x in (f[0] - 1, f[1] + 1)] + [last]
        opening = False
        for quiet, end in zip(edges[0::2], edges[1::2]):
            if in_cadenza(quiet):
                continue                        # the stretch lies inside the cadenza
            ahead = [ca for ca, cb in cads if quiet < ca <= end]
            bound = end - after                 # a landmark needs rest after it, before the next cue or the entrance
            if ahead:                           # the stretch runs into a cadenza: it ends where that begins
                end = bound = min(ahead) - 1
            # A fermata or a general pause is heard by everyone, also by a player who rests: the
            # count starts again after it.
            for stop in [r for r in resets if quiet <= r < end] + [end]:
                if quiet == 1 and stop - quiet + 1 > limit:
                    opening = True              # the piece begins with a rest that calls for a landmark (rule 3a)
                while stop - quiet + 1 > limit:
                    found = None
                    # the counts of the piece first; where measures are counted two or more as one
                    # and those do not fit, the counts of one written measure
                    for bef, aft, anc in dict.fromkeys(((before, after, anchor),) + (((BEFORE, AFTER, ANCHOR_LEN),) if capped else ())):
                        edge = (bound if ahead else end - aft) if stop == end else stop - aft
                        ok = [p for p in pool if p[0] >= quiet + bef and p[1] <= edge and not in_cadenza(p[0])]
                        within = [p for p in ok if p[0] - quiet <= limit]
                        if within or ok and ok[0][0] - quiet <= WRITTEN_LIMIT:
                            p = within[-1] if within else ok[0]
                            found = (p[0], p[1] - p[0] + 1, "anchor")
                            break
                        # Nothing of the list within twelve measures. A landmark is due where the list
                        # has a passage further on (measures counted one by one) or the count fits;
                        # it goes on the last rehearsal letter the limit allows, if there is one:
                        # the player sees the letter in his part, and the cue lets him hear it.
                        y = quiet + limit                   # where the count runs out
                        if capped:
                            y = min(y, edge - anc + 1)      # or, so that it fits, before that
                        far = bool(ok) and not capped
                        counted = y >= quiet + bef and y + anc - 1 <= edge
                        at_letter = [r for r in letters if quiet + bef <= r and r + anc - 1 <= edge
                                     and r - quiet <= limit and not in_cadenza(r)]
                        if at_letter and (far or counted):
                            found = (at_letter[-1], anc, "anchor at a letter")
                            break
                        if far:                             # no letter: the first passage of the list, however far
                            found = (ok[0][0], ok[0][1] - ok[0][0] + 1, "anchor")
                            break
                        if counted:                         # by count; a letter that would stand inside this cue takes it
                            inside = [r for r in letters if y < r <= y + anc - 1 and r + anc - 1 <= edge and not in_cadenza(r)]
                            found = (inside[0], anc, "anchor at a letter") if inside else (y, anc, "anchor by count")
                            break
                    if not found:
                        break
                    cues.append(found)
                    quiet = found[0] + found[1]
                quiet = max(quiet, stop + 1)
        # Rule 3a: the beginning of the piece is a landmark too, in addition to the others: where
        # this rest has a landmark at all (a rest that only just passes the limit has none, and
        # gets no cue at its beginning either), and where the player then still rests `before`
        # measures until the next cue.
        if opening and any(role != "entry" for _, _, role in cues[own:]):
            p = next((q for q in pool if q[0] == 1), (1, anchor))
            if min([first for first, _, _ in cues[own:]] + [b + 1]) - p[1] - 1 >= before:
                cues.append((1, p[1], "opening"))
        # the length of the entrance cue goes by what the player has had last: an earlier cue of this rest
        earlier = [first + length - 1 for first, length, role in cues[own:] if role != "entry"]
        if k and earlier and b - max(earlier) <= 2 * unit:
            del cues[own]                       # two measures after a cue: no cue of its own
        elif k == ENTRY_LONG * unit and earlier and entry_cue_len(b - max(earlier), unit) == ENTRY_SHORT * unit:
            cues[own] = (b - ENTRY_SHORT * unit + 1, ENTRY_SHORT * unit, "entry")

    form_notes = []
    order = ev.get("order")
    if order and order != list(range(order[0], order[0] + len(order))):
        cues, form_notes = follow_form(cues, set(play), order, unit)
    for first, length, _ in cues:
        for x in range(first, first + length):
            kinds[x] = "C"
    rest = [x for x in range(1, n + 1) if x not in kinds]
    multi, single = segment_rests(rest, breaks)
    for first, length in multi:
        for x in range(first, first + length):
            kinds[x] = "M"
    for x in single:
        kinds[x] = "R"

    long, run = [], []                          # stretches without a cue that are longer than the limit
    for x in range(1, n + 2):
        if x <= n and kinds[x] in "MR":
            if x - 1 in resets and run:         # the count starts again after a fermata or a general pause
                if len(run) > limit:
                    long.append((run[0], len(run)))
                run = []
            run.append(x)
        else:
            if len(run) > limit:
                long.append((run[0], len(run)))
            run = []
    return dict(kinds=kinds, multirests=multi, cues=sorted(cues), long=long, form=form_notes)
