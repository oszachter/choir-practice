# Bars that are too long or too short in one staff while the others agree: finds the smallest misreading that explains it.
# Mostly this is a dot of one singer or hand that went to the other, where two of them share a staff with different note lengths.
import collections
import itertools
import re
from fractions import Fraction

import numpy as np
from homr.music_xml import tokens
from homr.transformer.vocabulary import EncodedSymbol

PLAIN = re.compile(r'(note|rest)_(1|2|4|8|16|32)(\.?)$')
TRIPLET = re.compile(r'(note|rest)_(3|6|12|24|48)(?=\.?$)')
NEAR = {'1': '2', '2': '14', '4': '28', '8': ('4', '16'), '16': ('8', '32'), '32': ('16',)}


def timed(s):
    return s.rhythm.startswith(('note', 'rest')) and 'G' not in s.rhythm


def simple(bar):
    """[(where it stands, [(position, rhythm, index)])] of each group that takes time; None if something is not simple"""
    out = []
    for c, chord in enumerate(bar):
        these = [(s.position, s.rhythm, (c, i)) for i, s in enumerate(chord) if timed(s)]
        if these:
            xs = [s.image_coordinates[0] for s in chord if timed(s) and s.image_coordinates]
            out.append((float(np.median(xs)) if xs else None, these, c))
    return out


LENGTH = {}
OTHER = {'upper': ('upper2', 'lower'), 'upper2': ('upper', 'lower'), 'lower': ('lower2', 'upper'), 'lower2': ('lower', 'upper')}


def length(rhythm):
    if rhythm not in LENGTH:
        LENGTH[rhythm] = Fraction(tokens.length(EncodedSymbol(rhythm)))
    return LENGTH[rhythm]


def starts(groups):
    """When each group starts and when the bar ends, by the rule the reader itself follows (tokens._set_start_times)"""
    time, sounding, free, out = Fraction(0), [], {}, []
    for _, these, _ in groups:
        time = max([time, *(free.get(p, 0) for p, _, _ in these)])
        sounding = [e for e in sounding if e > time]
        out.append(time)
        ends = [(length(r), p) for p, r, _ in these]
        for d, p in sorted(ends, reverse=True):
            free[p] = time + d
        sounding += [time + d for d, _ in ends]
        time = min(sounding)
        sounding = [e for e in sounding if e > time]
    return out, max([time, *sounding, *(s + length(r) for s, (_, these, _) in zip(out, groups) for _, r, _ in these)], default=Fraction(0))


def edits(groups, mute, compound):
    """Every single misreading that may have happened: (how unlikely, groups). mute: notes that were read without a pitch"""
    if compound and all(len(t) == 1 for _, t, _ in groups):  # two in the time of three
        size = [0, *(re.sub('^(note|rest)_', '', t[0][1]) in ('8', '12') for _, t, _ in groups), 0]
        for g, (a, b) in enumerate(itertools.pairwise(groups)):
            if size[g:g + 4] == [0, 1, 1, 0]:
                two = [(x, [(p, re.sub('_.*', '_8.', r), i) for p, r, i in these], c) for x, these, c in (a, b)]
                yield .3, [*groups[:g], *two, *groups[g + 2:]]
    plain = [(x, [(p, TRIPLET.sub(lambda m: f'{m[1]}_{int(m[2]) * 2 // 3}', r), i) for p, r, i in these], c) for x, these, c in groups]
    if plain != groups:  # no triplet at all
        yield .8, plain
    for g, (x, these, c) in enumerate(groups):
        def changed(new):
            return [*groups[:g], *([(x, new, c)] if new else []), *groups[g + 1:]]
        kinds = {(p, r) for p, r, _ in these}
        for k, (p, r, i) in enumerate(these):
            m = PLAIN.match(r)
            if i in mute:
                yield 1., changed(these[:k] + these[k + 1:])
                for q in ('upper', 'lower'):
                    yield 1.4, changed(these[:k] + [(q, 'rest_8', i)] + these[k + 1:])
                    yield 1.4, changed(these[:k] + [(q, 'rest_4', i)] + these[k + 1:])
            if g and i and len(these) == 1 and r.startswith('rest') and groups[g - 1][2] is not None:  # it starts with the notes before it
                yield 1.1, [*groups[:g - 1], (groups[g - 1][0], [*groups[g - 1][1], (p, r, i)], groups[g - 1][2]), *groups[g + 1:]]
            if i is not None and len(these) > 1:  # it belongs to the other voice
                for q in OTHER.get(p, ()):
                    if r.startswith('rest') or q[0] == p[0]:
                        yield .9 if q[0] == p[0] else 1.2, changed(these[:k] + [(q, r, i)] + these[k + 1:])
            if not m:
                continue
            swap = lambda new, k=k: these[:k] + [(p, new, i)] + these[k + 1:]  # noqa: E731, B023
            other = r[:-1] if m[3] else r + '.'
            if m[2] != '32':
                yield 1. if int(m[2]) < 8 else 1.5, changed(swap(other))
                if sum(q == (p, r) for q in ((a, b) for a, b, _ in these)) > 1:
                    yield 1., changed([(a, other, n) if (a, b) == (p, r) else (a, b, n) for a, b, n in these])
            for v in NEAR[m[2]]:
                yield 1.7, changed(swap(f'{m[1]}_{v}{m[3]}'))
            if m[1] == 'rest':
                yield 1.2, changed(these[:k] + these[k + 1:])
        for p in {p for p, _ in kinds}:
            for r in ('rest_8', 'rest_4', 'rest_4.'):
                yield 1.6 if r != 'rest_4.' else 1.5, [*groups[:g], (None, [(p, r, None)], None), *groups[g:]]


def mend(bar, want, seen, compound=False):
    """How unlikely, and the bar with the fewest changes that make it as long as the others and put its notes over theirs"""
    groups = simple(bar)
    if not groups or len(groups) > 40 or any(length(r) <= 0 for _, these, _ in groups for _, r, _ in these):
        return None
    mute = {(c, i) for c, chord in enumerate(bar) for i, s in enumerate(chord) if s.rhythm.startswith('note') and s.pitch in ('_', '.')}

    pitch = {(c, i): s.pitch for c, chord in enumerate(bar) for i, s in enumerate(chord) if s.rhythm.startswith('note')}

    def rate(cost, groups):
        at, end = starts([(x, list({(p, pitch.get(i, i)): (p, r, i) for p, r, i in reversed(these)}.values()), c) for x, these, c in groups])  # of two alike, one is kept
        off = 0.
        for t, (x, _, _) in zip(at, groups):
            if t >= want:
                off += 1
            if x is None:
                continue
            near = [abs(x - y) for y, _ in seen]
            if near and min(near) < 28:
                off += t not in {u for (_, u), d in zip(seen, near) if d < 28}
            else:  # between the notes that stand left and right of it
                off += .7 * (any(y < x - 40 and u >= t for y, u in seen) or any(y > x + 40 and u <= t for y, u in seen))
        return cost + 1.3 * off + 12 * float(abs(end - want)), end

    front, best = [(rate(0., groups), 0., groups)], None
    for _ in range(3):
        new = {}
        for _, cost, g in front:
            for more, h in edits(g, mute, compound):
                key = tuple(tuple(these) for _, these, _ in h)
                if key not in new or new[key][0] > cost + more:
                    new[key] = cost + more, h
        front = sorted(((rate(c, h), c, h) for c, h in new.values()), key=lambda n: n[0][0])[:10]
        done = [n for n in front if n[0][1] == want]
        if done and (best is None or done[0][0][0] < best[0][0]):
            best = done[0]
        if best and best[0][0] <= best[1] + .1:
            break
    return (best[0][0], best[2]) if best else None


def rewrite(bar, groups):
    """The bar's symbols again, with the changes made in its groups"""
    now, extra, at = {}, collections.defaultdict(list), len(bar)
    for _, these, c in reversed(groups):
        if c is None:
            extra[at].append([EncodedSymbol(r, position=p) for p, r, _ in these])
        else:
            at = c
            now[c] = these
    out = []
    for c, chord in enumerate(bar):
        out += reversed(extra[c])
        kept = [s for s in chord if not timed(s)]
        for p, r, (c0, i) in now.get(c, ()):
            s = bar[c0][i]
            if s.rhythm[:4] != r[:4]:
                s = EncodedSymbol(r, position=p)
            s.position, s.rhythm, s._duration = p, r, None
            kept.append(s)
        if kept:
            out.append(kept)
    return still_apart(out + extra[len(bar)][::-1])


def meetings(chord):
    """Two voices on one note, each with a length of its own: (the shorter, the longer, the other voice's position)"""
    for a, b in itertools.combinations([s for s in chord if s.rhythm.startswith('note')], 2):
        if (a.pitch, a.position) == (b.pitch, b.position) and a.rhythm != b.rhythm and a.position in OTHER:
            other = OTHER[a.position][0]
            if not any((s.pitch, s.position) == (a.pitch, other) for s in chord):
                yield (*sorted((a, b), key=lambda s: length(s.rhythm)), other)


def apart(chords):
    """Tells two voices that meet on one note apart: otherwise only one of the two is kept"""
    for chord in chords:
        for _, longer, other in meetings(chord):
            longer.position = other


def still_apart(bar):
    """The same after a repair, without moving what comes next"""
    right = starts(simple(bar))
    for chord in bar:
        for a, b, other in meetings(chord):
            for s in (a, b):
                was, s.position = s.position, other
                if starts(simple(bar)) == right:
                    break
                s.position = was
    return bar


def cut(bar, want):
    """Without what goes on after the others have finished: it would hold everybody up"""
    groups, out = simple(bar), []
    for at, (x, these, c) in zip(starts(groups)[0], groups):
        left = []
        for p, r, i in these:
            if at < want and at + length(r) > want:
                r = next((f'{r[:4]}_{n}{dot}' for n in (1, 2, 4, 8, 16, 32) for dot in '. '.split(' ') if at + length(f'{r[:4]}_{n}{dot}') <= want), None)
            if at < want and r:
                left.append((p, r, i))
        out.append((x, left, c))
    return out


def spots(bar):
    groups = simple(bar)
    return [(x, t) for t, (x, _, _) in zip(starts(groups)[0], groups) if x is not None]


def system(bars, layout, force, bar_length):
    """bars: of each staff, all with the same number. force: the time signature so far, kept from system to system"""
    start = force.get('bars', 0)
    force['bars'] = start + max(map(len, bars))
    for i in range(min(map(len, bars))):
        these = [b[i] for b in bars]
        signs = [s for b in these for c in b for s in c if s.rhythm.startswith('timeSignature')]
        if signs:
            told = [m for m in (re.match(r'timeSignature(\d+)/(\d+)$', s.rhythm) for s in signs) if m]
            force['now'] = Fraction(int(told[-1][1]), int(told[-1][2])) if told else None
            force['three'] = int(told[-1][1]) % 3 == 0 and told[-1][2] == '8' if told else signs[0].rhythm.endswith('/8')
            force['last'] = None
            force['open'] = [s for s in signs if '/' in s.rhythm and not told]  # the upper number was not read: the length of the bar tells
        first, force['begun'] = not force.get('begun'), True
        now = force.get('now') or force.get('last')
        long = [bar_length(b) if any(s.rhythm.startswith('note') for c in b for s in c) else None for b in these]
        lengths = {n for n in long if n}
        plays = sum(n is not None for n in long)
        if not lengths:
            continue
        if len(lengths) == 1 and not (now and plays == 1 and max(lengths) > now):
            want = max(lengths)
            if plays > 1:
                force['last'] = want
        else:
            votes = collections.Counter(n for n in long if n)
            could = {n for n in lengths if n.denominator in (1, 2, 4, 8, 16) and (votes[n] > 1 or plays == 2)}
            if now and not first:
                could.add(now)
            best = None
            for want in could:
                seen = [x for b, n in zip(these, long) if n == want for x in spots(b)]
                total, done, before, sure = 0. if want == now or not now else 2., {}, set(), True
                for k, (b, n) in enumerate(zip(these, long)):
                    if n and n != want:
                        new = mend(b, want, seen, force.get('three'))
                        same = str([[(p, r) for p, r, _ in g] for _, g, _ in simple(b)])
                        total += ((min(new[0], 5.) if new else 5.) + 2. * (n == now)) * (.4 if same in before else 1.)
                        before.add(same)
                        done[k] = new[1] if new else cut(b, want) if n > want and (votes[want] > 1 or want == now) else simple(b)
                        sure = sure and new is not None and new[0] < 4
                if best is None or (total, -votes[want]) < best[:2]:
                    best = total, -votes[want], want, done, sure
            if best is None:
                continue
            want = best[2]
            if not best[4]:
                force.setdefault('check', set()).add(start + i + 1)
            for k, groups in best[3].items():
                bars[k][i] = rewrite(these[k], groups)
        beats = {want * int(s.rhythm.split('/')[1]) for s in force.get('open') or ()}
        if beats and not first and all(n.denominator == 1 and n > 1 for n in beats):
            for s in force.pop('open'):
                s.rhythm = f"timeSignature{want * int(s.rhythm.split('/')[1])}/{s.rhythm.split('/')[1]}"
            force['now'] = want
        for b in bars:  # a rest for the whole bar, whatever its length
            rests = [s for c in b[i] for s in c if timed(s)]
            if rests and all(re.fullmatch(r'rest_[124]\.?', s.rhythm) for s in rests) and bar_length(b[i]) != want:
                full = [EncodedSymbol('measureRest', position=p) for p in sorted({s.position.rstrip('2') for s in rests}, reverse=True)]
                kept = [c for c in ([s for s in c if not timed(s)] for c in b[i]) if c]
                b[i] = [*kept[:-1], full, *kept[-1:]]
