# Repairs in the finished MusicXML: what one voice or one place says clearly helps where another was misread.
import collections
import re
import xml.etree.ElementTree as ET
from fractions import Fraction

STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def events(part):
    """Per bar: [(start, length, note)] in quarters, the length of the bar, and divisions"""
    out, div = [], 1
    for m in part.findall('measure'):
        t = end = Fraction(0)
        those, start = [], Fraction(0)
        for e in m:
            if e.tag == 'attributes':
                div = int(e.findtext('divisions') or div)
            elif e.tag in ('backup', 'forward'):
                t += Fraction(int(e.findtext('duration')), div) * (-1 if e.tag == 'backup' else 1)
            elif e.tag == 'note' and e.find('grace') is None:
                d = Fraction(int(e.findtext('duration')), div)
                if e.find('chord') is None:
                    start = t
                    t += d
                those.append((start, d, e))
            end = max(end, t)
        out.append((those, end, div))
    return out


def rests_only(those):
    return all(n.find('pitch') is None for _, _, n in those)


def usual(values):
    values = [v for v in values if v]
    return collections.Counter(values).most_common(1)[0][0] if values else None


def bars(root):
    """The length each bar should have: what most voices have that sing or play there."""
    all_of = [events(p) for p in root.findall('part')]
    n = min(map(len, all_of))
    sound = [[v[i][1] for v in all_of if not rests_only(v[i][0])] for i in range(n)]
    return all_of, [usual(s) if s else usual([v[i][1] for v in all_of]) for i, s in enumerate(sound)]


def dots(root):
    """A dot that was missed, or seen where there is none: a bar is then half a note short or long, and out of step with the others."""
    all_of, want = bars(root)
    for k, mine in enumerate(all_of):
        for i, w in enumerate(want):
            those, have, div = mine[i]
            others = [v[i] for j, v in enumerate(all_of) if j != k and not rests_only(v[i][0]) and v[i][1] == w]
            m = root.findall('part')[k].findall('measure')[i]
            if not others or not w or have == w or rests_only(those) or m.find('backup') is not None:
                continue
            beats = collections.Counter(t for o in others for t in {t for t, _, _ in o[0]})
            score = lambda e: sum(beats[t] for t, _ in e)  # noqa: E731
            now = sorted({(t, d) for t, d, _ in those})
            best = []
            for at, d in now:
                notes = [n for t, _, n in those if t == at]
                dotted = notes[0].find('dot') is not None
                change = w - have
                if notes[0].find('time-modification') is not None or change != (d / 2 if not dotted else -d / 3):
                    continue
                after = [(t + (change if t > at else 0), x) for t, x in now]
                best.append((score(after), -at, notes, d + change, dotted))
            best.sort(key=lambda b: b[:2], reverse=True)
            if best and best[0][0] > score(now):
                _, _, notes, d, dotted = best[0]
                if (d * div).denominator != 1:
                    continue
                for n in notes:
                    n.find('duration').text = str(int(d * div))
                    if dotted:
                        n.remove(n.find('dot'))
                    elif n.find('type') is not None:
                        n.insert(list(n).index(n.find('type')) + 1, ET.Element('dot'))


def late(root):
    """A rest that was missed: the notes of the bar come too early, and moved to its end they fit the others."""
    all_of, want = bars(root)
    for k, mine in enumerate(all_of):
        for i, w in enumerate(want):
            those, have, div = mine[i]
            others = [v[i] for j, v in enumerate(all_of) if j != k and not rests_only(v[i][0]) and v[i][1] == w]
            m = root.findall('part')[k].findall('measure')[i]
            if not others or not w or not 0 < have < w or rests_only(those) or m.find('backup') is not None or ((w - have) * div).denominator != 1:
                continue
            beats = collections.Counter(t for o in others for t in {t for t, _, n in o[0] if n.find('rest') is None})
            starts = {t for t, _, n in those if n.find('rest') is None}
            if sum(beats[t + w - have] for t in starts) > sum(beats[t] for t in starts):
                n = ET.Element('note')
                ET.SubElement(n, 'rest')
                ET.SubElement(n, 'duration').text = str(int((w - have) * div))
                ET.SubElement(n, 'voice').text = those[0][2].findtext('voice') or '1'
                ET.SubElement(n, 'type').text = 'quarter'
                size = {Fraction(1, 4): ('16th', 0), Fraction(1, 2): ('eighth', 0), Fraction(3, 4): ('eighth', 1), Fraction(1): ('quarter', 0),
                        Fraction(3, 2): ('quarter', 1), Fraction(2): ('half', 0), Fraction(3): ('half', 1), Fraction(4): ('whole', 0)}.get(w - have)
                if not size:
                    continue
                n.find('type').text = size[0]
                if size[1]:
                    ET.SubElement(n, 'dot')
                if those[0][2].find('staff') is not None:
                    ET.SubElement(n, 'staff').text = those[0][2].findtext('staff')
                m.insert(list(m).index(those[0][2]), n)


def agree(root):
    """All parts have the same time signature, and a bar's rest is as long as the bar of the others."""
    parts = root.findall('part')
    all_of, want = bars(root)
    said = [{} for _ in want]  # bar -> part -> (beats, beat type)
    for k, p in enumerate(parts):
        for i, m in enumerate(p.findall('measure')[:len(want)]):
            for a in m.findall('attributes'):
                for t in a.findall('time'):
                    said[i][k] = int(t.findtext('beats')), int(t.findtext('beat-type')), t.get('symbol')
    now = None
    every = collections.Counter(v[1] for s in said for v in s.values())
    fits = lambda w, kind: w * kind / 4 in {2: (2, 3, 4), 4: (2, 3, 4, 5, 6), 8: (3, 5, 6, 7, 9, 12)}.get(kind, ())  # noqa: E731
    same = lambda j, w: sum(not rests_only(v[j][0]) and v[j][1] == w for v in all_of) >= max(2, .7 * sum(not rests_only(v[j][0]) for v in all_of))  # noqa: E731
    for i, w in enumerate(want):
        votes = collections.Counter(said[i].values())
        new = None
        if votes and sum(votes.values()) * 2 >= len(parts):
            kinds = collections.Counter(v[1] for v in said[i].values())
            kind = kinds.most_common(1)[0][0]
            new = votes.most_common(1)[0][0]
            if w and i and (w * kind / 4).denominator == 1 and Fraction(4 * new[0], new[1]) != w and w >= 1:
                new = int(w * kind / 4), kind, None
            if not i and len(want) > 3 and want[1] and want[1] == want[2] != Fraction(4 * new[0], new[1]) and fits(want[1], kind):
                new = int(want[1] * kind / 4), kind, None  # the piece starts with a part of a bar
            if every[new[1]] * 4 < sum(every.values()):  # 6/8, then 12/16: rather a misread 8
                usual_kind = every.most_common(1)[0][0]
                if fits(Fraction(4 * new[0], new[1]), usual_kind):
                    new = int(Fraction(new[0], new[1]) * usual_kind), usual_kind, None
        if not new and now and w and w != Fraction(4 * now[0], now[1]) and fits(w, now[1]) and same(i, w):
            sounding = [v[i] for v in all_of if not rests_only(v[i][0])]
            known = w in {Fraction(4 * v[0], v[1]) for s in said for v in s.values()} and len(sounding) > 2 and all(v[1] == w for v in sounding)
            if votes or known or i + 1 < len(want) and want[i + 1] == w and same(i + 1, w):
                new = int(w * now[1] / 4), now[1], None  # a time signature that was missed, but one voice or two bars say it
        fresh = new and (now is None or new[:2] != now[:2])
        for p in parts:
            m = p.findall('measure')[i]
            for a in m.findall('attributes'):
                for t in a.findall('time'):
                    a.remove(t)
            if fresh:
                a = m.find('attributes')
                if a is None:
                    a = ET.Element('attributes')
                    m.insert(next((j for j, e in enumerate(m) if e.tag not in ('print', 'barline')), len(m)), a)
                t = ET.Element('time', {'symbol': new[2]} if new[2] else {})
                ET.SubElement(t, 'beats').text, ET.SubElement(t, 'beat-type').text = map(str, new[:2])
                before = [j for j, e in enumerate(a) if e.tag in ('footnote', 'level', 'divisions', 'key')]
                a.insert(before[-1] + 1 if before else 0, t)
        now = new if fresh else now
    for p, mine in zip(parts, all_of):
        for i, w in enumerate(want):
            those, have, div = mine[i]
            if not w or not those or not rests_only(those) or have == w or (w * div).denominator != 1:
                continue
            m = p.findall('measure')[i]
            for e in [*m.findall('note'), *m.findall('backup'), *m.findall('forward')]:
                m.remove(e)
            end = next((j for j, e in enumerate(m) if e.tag == 'barline' and e.get('location') != 'left'), len(m))
            new = []
            for s in sorted({n.findtext('staff') or '1' for _, _, n in those}):
                if new:
                    b = ET.Element('backup')
                    ET.SubElement(b, 'duration').text = str(int(w * div))
                    new.append(b)
                n = ET.Element('note')
                ET.SubElement(n, 'rest', measure='yes')
                ET.SubElement(n, 'duration').text = str(int(w * div))
                ET.SubElement(n, 'voice').text = str(4 * int(s) - 3)
                ET.SubElement(n, 'staff').text = s
                new.append(n)
            m[end:end] = new


def low_men(root):
    """Older scores print the tenors in a plain treble clef. They sing an octave lower."""
    for p, tag in zip(root.findall('part'), root.findall('part-list/score-part/part-name')):
        if not re.match('Tenor|Baritone|Bass|Men', tag.text or ''):
            continue
        plain = {}
        for e in p.iter():
            if e.tag == 'clef':
                plain[e.get('number') or '1'] = e.findtext('sign') == 'G' and e.find('clef-octave-change') is None
                if plain[e.get('number') or '1']:
                    ET.SubElement(e, 'clef-octave-change').text = '-1'
            elif e.tag == 'note' and e.find('pitch') is not None and plain.get(e.findtext('staff') or '1'):
                o = e.find('pitch/octave')
                o.text = str(int(o.text) - 1)


def tempo(root, bpm):
    """'= 80' at the start. In 9/8 the beat is a dotted quarter."""
    m = root.find('part/measure')
    if not bpm or m is None:
        return
    beats, kind = int(root.findtext('.//time/beats') or 4), int(root.findtext('.//time/beat-type') or 4)
    dotted = kind == 8 and beats % 3 == 0 and beats > 3
    d = ET.Element('direction', placement='above')
    k = ET.SubElement(ET.SubElement(d, 'direction-type'), 'metronome')
    ET.SubElement(k, 'beat-unit').text = 'quarter'
    if dotted:
        ET.SubElement(k, 'beat-unit-dot')
    ET.SubElement(k, 'per-minute').text = str(bpm)
    ET.SubElement(d, 'sound', tempo=str(bpm * 1.5 if dotted else bpm))
    m.insert(next((j for j, e in enumerate(m) if e.tag in ('note', 'direction')), len(m)), d)


# ---------- words
def plain(text):
    return re.sub(r'[^\w]|[\d_]', '', text or '').lower()


def apart(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def put(tag, text):
    old = tag.text or ''
    if plain(old) == plain(text):
        return
    if old[:1].isupper() and text[:1].lower() == old[:1].lower():
        text = text[:1].upper() + text[1:]
    tag.text = text


def words(root):
    """A syllable read differently from what the other voices sing at that moment, or a word that comes right many other times."""
    parts = root.findall('part')
    for x in root.iter('lyric'):  # "we Il", "dont"
        t = x.find('text')
        t.text = re.sub(r"(?<=[a-z])[ ']*(?:I[lI]|[lI]I)\b", "'ll", t.text or '')
        if t.text[:1].islower() and not t.text.islower():
            t.text = t.text.lower()
        t.text = re.sub(r'\b([Dd]o)nt\b', r"\1n't", t.text)
    at = collections.defaultdict(list)
    for k, p in enumerate(parts):
        for i, (those, _, _) in enumerate(events(p)):
            for t, _, n in those:
                for x in n.findall('lyric'):
                    at[i, t, x.get('number')].append((k, x))
    for xs in at.values():
        said = collections.Counter(plain(x.findtext('text')) for _, x in xs)
        (best, n), = said.most_common(1)
        if n < 2 or not best:
            continue
        model = next(x for _, x in xs if plain(x.findtext('text')) == best)
        for _, x in xs:
            mine = plain(x.findtext('text'))
            if mine != best and said[mine] == 1 and apart(mine, best) <= max(1, len(best) // 2) and (n > 2 or len(best) > 2 or 'א' <= best[0] <= 'ת'):
                put(x.find('text'), model.findtext('text'))
    chains = []
    for p in parts:
        open_ = {}
        for x in p.iter('lyric'):
            k, s = x.get('number'), x.findtext('syllabic')
            if s in ('begin', 'single') or k not in open_:
                open_[k] = []
                chains.append(open_[k])
            open_[k].append(x)
    chains = [c for c in chains if 1 < len(c) < 7]
    key = lambda c: tuple(plain(x.findtext('text')) for x in c)  # noqa: E731
    count = collections.Counter(map(key, chains))
    for c in chains:
        mine = key(c)
        whole = ''.join(mine)
        if len(whole) < 3 or count[mine] > 1:
            continue
        near = [(n, k) for k, n in count.items() if n > 2 and len(k) == len(mine) and k != mine and
                (apart(''.join(k), whole) <= max(1, len(whole) // 4) or sum(a != b for a, b in zip(k, mine)) == 1 and len(whole) > 4 and apart(''.join(k), whole) < 3)]
        if near:
            _, best = max(near)
            model = next(d for d in chains if key(d) == best)
            for x, y in zip(c, model):
                put(x.find('text'), y.findtext('text'))


def tie(a, b):
    """Joins the same pitches of two chords."""
    pitch = lambda n: ET.tostring(n.find('pitch')).strip()  # noqa: E731
    for x in a:
        for y in b:
            if pitch(x) != pitch(y):
                continue
            for n, kind in ((x, 'start'), (y, 'stop')):
                if any(t.get('type') == kind for t in n.findall('tie')):
                    continue
                n.insert(list(n).index(n.find('duration')) + 1, ET.Element('tie', type=kind))
                notations = n.find('notations')
                if notations is None:
                    notations = ET.Element('notations')
                    at = next((i for i, e in enumerate(n) if e.tag in ('lyric', 'play')), len(n))
                    n.insert(at, notations)
                notations.insert(0, ET.Element('tied', type=kind))


def held(root):
    """A bow between two notes on the same pitch is a tie, and so is one that was missed where a word is held over the bar line."""
    parts = root.findall('part')
    all_of = [events(p) for p in parts]
    word = lambda c: any(n.find('lyric') is not None for n in c)  # noqa: E731
    lines = []
    for p, mine in zip(parts, all_of):
        line = []  # (bar, start, end, notes) or None for a rest
        if p.find('.//staves') is None:
            for i, (those, _, _) in enumerate(mine):
                for t, d, n in those:
                    if n.find('chord') is not None and line and line[-1]:
                        line[-1][3].append(n)
                    else:
                        line.append((i, t, t + d, [n]) if n.find('pitch') is not None else None)
        lines.append(line)
    said = [{(c[0], c[1]) for c in line if c and word(c[3])} for line in lines]
    for k, line in enumerate(lines):
        bars_said = {i for i, _ in said[k]}
        for x, y in zip(line, line[1:]):
            if not x or not y or word(y[3]) or len({n.findtext('voice') for n in x[3] + y[3]}) > 1:
                continue
            a, b = ({tuple(n.findtext('pitch/' + s) for s in ('step', 'alter', 'octave')) for n in c[3]} for c in (x, y))
            if a != b or any(t.get('type') == 'stop' for n in y[3] for t in n.findall('tie')):
                continue
            begin = [(n, s) for n in x[3] for s in n.iter('slur') if s.get('type') == 'start']
            end = [(n, s) for n in y[3] for s in n.iter('slur') if s.get('type') == 'stop']
            over = y[0] == x[0] + 1 and y[1] == 0 and x[2] == all_of[k][x[0]][1]
            bow = len(begin) == len(end) == 1
            if bow or over and bars_said and (not word(x[3]) and not {x[0], y[0]} & bars_said or not any((y[0], y[1]) in s for s in said)):
                if bow:
                    for n, s in begin + end:
                        for e in n.findall('notations'):
                            if s in list(e):
                                e.remove(s)
                tie(x[3], y[3])


def everything(root, bpm):
    for f in (dots, late, agree, low_men, words, held):
        try:
            f(root)
        except Exception as e:  # what is left is still a score
            print('mend:', f.__name__, repr(e))
    tempo(root, bpm)
