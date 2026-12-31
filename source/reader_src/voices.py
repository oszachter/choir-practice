# Singers who share a staff on one page and have their own on the next: gives each of them one line from start to end.
# cast() finds out who sings from which staff, divide() deals out the notes afterwards, in the finished MusicXML.
import copy
import xml.etree.ElementTree as ET
from fractions import Fraction

ORDER = 'WSMATRBG'


def rank(v):
    return ORDER.index(v[0]), v[1] or 0


def cast(rows):
    """
    rows: per system (names printed at each singer's staff, clef of each). Returns (all singers, per system the singers
    of every staff), or None if the names don't settle it or nobody shares a staff.
    """
    told = []
    for names, clefs in rows:
        names = [list(n) for n in names]
        for kind in ORDER:  # "Bass I" and "Bass" over each other are 1 and 2
            alone = [n for n in names if len(n) == 1 and n[0][0] == kind]
            if len(alone) > 1 and None in [n[0][1] for n in alone] or len(alone) > 1 and len({n[0][1] for n in alone}) < len(alone):
                for i, n in enumerate(alone):
                    n[0] = (kind, i + 1)
        told.append(names)
    kin = lambda c: c[:7]  # noqa: E731
    for step in (1, -1):  # names stand where something changes, and hold until then
        last = {}
        order = range(len(rows)) if step > 0 else range(len(rows) - 1, -1, -1)
        for s in order:
            names, shape = told[s], tuple(map(kin, rows[s][1]))
            before = last.get(shape)
            if before and not all(names) and all(not n or n == b for n, b in zip(names, before)):
                told[s] = names = [n or list(b) for n, b in zip(names, before)]
            if all(names):
                last[shape] = names
    if not told or not all(n for names in told for n in names):
        return None
    numbers = {}
    for names in told:
        for n in names:
            for kind, k in n:
                numbers.setdefault(kind, set()).add(k)
    numbers = {kind: sorted(k - {None}) or [None] for kind, k in numbers.items()}
    if [1] in numbers.values():
        return None
    full = [[sorted({(kind, x) for kind, k in n for x in ([k] if k else numbers[kind])}, key=rank) for n in names] for names in told]
    if any(len({v for n in names for v in n}) < sum(map(len, names)) for names in full):
        return None  # somebody would sing from two staffs
    if all(len(n) == 1 for names in full for n in names):
        return None
    return sorted({v for names in full for n in names for v in n}, key=rank), full


def deal(n, group):
    """Which of n notes, counted from the top, each of the group sings."""
    kinds = list(dict.fromkeys(k for k, _ in group))
    size = [sum(g[0] == k for g in group) for k in kinds]
    if n < len(kinds):
        count = None
        of = [[n * i // len(kinds)] for i in range(len(kinds))]
    else:
        count = [1] * len(kinds)
        for _ in range(n - len(kinds)):
            room = [i for i in range(len(kinds)) if count[i] < size[i]]
            i = max(room, key=lambda i: (size[i] - count[i], -i)) if room else min(range(len(kinds)), key=lambda i: (count[i], i))
            count[i] += 1
        of = [list(range(sum(count[:i]), sum(count[:i + 1]))) for i in range(len(kinds))]
    out = []
    for notes, m in zip(of, size):
        for j in range(m):
            out.append(notes[j:j + 1] if j < m - 1 and j < len(notes) else notes[j:] or notes[-1:])
    return out


def height(note):
    p = note.find('pitch')
    return 12 * int(p.findtext('octave')) + dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)[p.findtext('step')] + float(p.findtext('alter') or 0)


def sung(measure, group):
    """[(start, length, notes)] for each of the group"""
    t, events, lead, start, end = 0, [], None, 0, 0
    for e in measure:
        if e.tag in ('backup', 'forward'):
            t += int(e.findtext('duration')) * (-1 if e.tag == 'backup' else 1)
        elif e.tag == 'note':
            d = int(e.findtext('duration') or 0)
            if e.find('chord') is None:
                start, lead = t, e
                t += d
            if e.find('pitch') is not None and d:
                events.append((start, d, e, lead))
        end = max(end, t)
    line, hold = [[] for _ in group], [None] * len(group)
    for at in sorted({x[0] for x in events}):
        hold = [h if h and h[0] + h[1] > at else None for h in hold]
        new = sorted((x for x in events if x[0] == at), key=lambda x: -height(x[2]))
        held = {id(h[2]): h for h in hold if h}
        all_now = sorted([*new, *held.values()], key=lambda x: -height(x[2]))
        want, taken = deal(len(all_now), group), set()
        for i, w in enumerate(want):
            if hold[i]:
                continue
            mine = [all_now[k] for k in w if all_now[k][0] == at]
            if not mine:  # what this voice should sing is held by another one
                mine = [min(new, key=lambda x: abs(all_now.index(x) - w[0]))]
            line[i] += [mine]
            taken |= {id(x[2]) for x in mine}
            hold[i] = max(mine, key=lambda x: x[1])
        for x in new:
            if id(x[2]) in taken:
                continue
            k = all_now.index(x)
            i = min(range(len(group)), key=lambda i: (hold[i] is not None and hold[i][0] < at, min(abs(k - w) for w in want[i])))
            if hold[i] and hold[i][0] == at:
                line[i][-1].append(x)
            else:
                line[i].append([x])
            hold[i] = x
    return line, end


TYPES = [(Fraction(4), 'whole'), (Fraction(2), 'half'), (Fraction(1), 'quarter'), (Fraction(1, 2), 'eighth'), (Fraction(1, 4), '16th'), (Fraction(1, 8), '32nd')]


def rests(length, div, staff):
    """A pause as rests that can be written"""
    out = []
    while length > 0:
        for q, name in TYPES:
            for dots, f in ((1, Fraction(3, 2)), (0, 1)):
                d = q * f * div
                if d <= length and d.denominator == 1:
                    break
            else:
                continue
            break
        else:
            x = ET.Element('forward')
            ET.SubElement(x, 'duration').text = str(length)
            return [*out, x]
        x = ET.Element('note')
        ET.SubElement(x, 'rest')
        ET.SubElement(x, 'duration').text = str(int(d))
        ET.SubElement(x, 'voice').text = '1'
        ET.SubElement(x, 'type').text = name
        if dots:
            ET.SubElement(x, 'dot')
        ET.SubElement(x, 'staff').text = staff
        out.append(x)
        length -= int(d)
    return out


def put(note, tag, element):
    """Adds an element where MusicXML wants it"""
    order = 'grace chord pitch rest duration tie voice type dot accidental time-modification stem notehead staff beam notations lyric'.split()
    k = order.index(tag)
    i = next((i for i, e in enumerate(note) if e.tag in order and order.index(e.tag) > k), len(note))
    note.insert(i, element)


def beams(notes, div):
    """Joins the eighths and shorter notes of a beat: notes is [(start, first note of the chord)]"""
    level = {'eighth': 1, '16th': 2, '32nd': 3}
    groups = []
    for at, d, e in notes:
        n = level.get(e.findtext('type'), 0) if e.find('rest') is None else 0
        if not n:
            groups.append([])
        else:
            if not groups or not groups[-1] or groups[-1][-1][0] // div != at // div or groups[-1][-1][0] + groups[-1][-1][1] != at:
                groups.append([])
            groups[-1].append((at, d, e, n))
    for g in groups:
        if len(g) < 2:
            continue
        for lv in range(1, 4):
            for i, (at, _, e, n) in enumerate(g):
                if n < lv:
                    continue
                left, right = i > 0 and g[i - 1][3] >= lv, i + 1 < len(g) and g[i + 1][3] >= lv
                b = ET.Element('beam', number=str(lv))
                b.text = 'continue' if left and right else 'end' if left else 'begin' if right else 'backward hook' if i else 'forward hook'
                put(e, 'beam', b)


def rewrite(measure, line, end, div):
    """The bar with only the notes of one singer"""
    staff = next((e.findtext('staff') for e in measure.iter('note')), '1') or '1'
    keep = [e for e in measure if e.tag not in ('note', 'backup', 'forward')]
    for e in list(measure):
        measure.remove(e)
    layers = []
    for notes in line:
        for d in sorted({x[1] for x in notes}, reverse=True):
            same = [x for x in notes if x[1] == d]
            at = same[0][0]
            for layer in layers:
                if layer[-1][0] + layer[-1][1] <= at:
                    break
            else:
                layers.append(layer := [])
            layer.append((at, d, same))
    first = [e for e in keep if e.tag != 'barline' or e.get('location') == 'left']
    for e in first:
        measure.append(e)
    if not layers:
        x = ET.SubElement(measure, 'note')
        ET.SubElement(x, 'rest', measure='yes')
        ET.SubElement(x, 'duration').text = str(end)
        ET.SubElement(x, 'voice').text = '1'
        ET.SubElement(x, 'staff').text = staff
    for v, layer in enumerate(layers):
        if v:
            x = ET.SubElement(measure, 'backup')
            ET.SubElement(x, 'duration').text = str(end)
        t, heads = 0, []
        for at, d, notes in layer:
            if at > t:
                gap = rests(at - t, div, staff) if not v else [ET.Element('forward')]
                if v:
                    ET.SubElement(gap[0], 'duration').text = str(at - t)
                measure.extend(gap)
            for i, (_, _, e, lead) in enumerate(notes):
                n = copy.deepcopy(e)
                for x in [x for x in n if x.tag in ('chord', 'beam', 'stem') or i and x.tag == 'lyric']:
                    n.remove(x)
                if i:
                    n.insert(0, ET.Element('chord'))
                n.find('voice').text = str(v + 1)
                if not i:
                    heads.append((at, d, n))
                    if e is not lead:  # what stood at the first note of the chord is for all of them
                        if n.find('lyric') is None:
                            for x in lead.findall('lyric'):
                                n.append(copy.deepcopy(x))
                        for x in lead.findall('notations/*'):
                            if x.tag not in ('tied', 'ornaments') and n.find('notations/' + x.tag) is None:
                                if n.find('notations') is None:
                                    put(n, 'notations', ET.Element('notations'))
                                n.find('notations').append(copy.deepcopy(x))
                measure.append(n)
            t = at + d
        if t < end:
            if v:
                x = ET.SubElement(measure, 'forward')
                ET.SubElement(x, 'duration').text = str(end - t)
            else:
                measure.extend(rests(end - t, div, staff))
        beams(heads, div)
    for e in keep:
        if e not in first:
            measure.append(e)


def divide(root, singers, plan):
    """plan: per system {singer: the group on the staff}. The bars of a system end where the next one begins."""
    for p, part in enumerate(root.findall('part')[:len(singers)]):
        s, div = 0, 1
        for i, m in enumerate(part.findall('measure')):
            s += i > 0 and m.find('print') is not None
            div = int(m.findtext('attributes/divisions') or div)
            group = plan[s].get(singers[p]) if s < len(plan) else None
            if group and len(group) > 1 and m.find('note/pitch') is not None:
                line, end = sung(m, group)
                rewrite(m, line[group.index(singers[p])], end, div)
