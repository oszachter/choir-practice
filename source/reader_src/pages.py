# Reads sheet music pages with homr (https://github.com/liebharc/homr, AGPL-3.0 with exceptions, see homr/licenses).
# read() turns one page into symbols, so that pages can be read side by side; finish() makes one score of all of them.
import collections
import gzip
import itertools
import pickle
import sys
import types
import xml.etree.ElementTree as ET
from concurrent.futures import Future
from fractions import Fraction

import cv2
import numpy as np

try:
    import js
    sys.path.insert(0, '/lib/homr_pkg')
except ImportError:  # run outside the browser, for tests
    js = None


def _title(*_):
    f = Future()
    f.set_result('')
    return f


# Not needed in the browser: title reading, downloads, PDF drawing (the page does that)
sys.modules['homr.title_detection'] = types.SimpleNamespace(detect_title=_title, download_ocr_weights=lambda: None)
sys.modules['homr.download_utils'] = types.SimpleNamespace()
sys.modules['homr.pdf_utils'] = types.SimpleNamespace(render_pdf_to_image=None)

import lyrics  # noqa: E402
import fit  # noqa: E402
import mend  # noqa: E402
import systems  # noqa: E402
import voices as singing  # noqa: E402
from homr import main as homr_main  # noqa: E402
from homr.autocrop import autocrop  # noqa: E402
from homr.model import MultiStaff  # noqa: E402

from homr import music_xml_generator as gen  # noqa: E402
from homr import staff_parsing as sp  # noqa: E402
from homr.system_repair import _layout  # noqa: E402
from homr.transformer.vocabulary import (  # noqa: E402
    EncodedSymbol,
    _flatten_chords,
    _flatten_measures,
    _group_into_chords,
    _group_into_measures,
)
from homr.music_xml import builder, tokens, writer  # noqa: E402

homr_main.Debug.write_teaser = lambda *_: None
CONFIG = homr_main.ProcessingConfig(False, False, False, False, -1, False, False, False, False)


def progress(done, total):
    if js:
        js.tellStaff(done, total)


# ---------- layouts: which staffs of a system are which part
# A staff is (grand staff or not, what is printed in front of it: ('T', 2), ('T', None) or None)
def same(a, b):
    return a[0] == b[0] and (a[1] is None or b[1] is None or a[1][0] == b[1][0] and (a[1][1] == b[1][1] or None in (a[1][1], b[1][1])))


def common_layout(layouts):
    """The shortest layout that every layout is a part of."""
    result = ()
    known = lambda x: sum(l is not None for _, l in x)  # noqa: E731
    for b in sorted(set(layouts), key=lambda x: (-len(x), -known(x), repr(x))):
        a, best = result, {}

        def scs(i, j):
            if (i, j) not in best:
                if i == len(a) or j == len(b):
                    best[i, j] = a[i:] + b[j:]
                elif same(a[i], b[j]):
                    best[i, j] = (max(a[i], b[j], key=lambda x: (x[1] is not None, x[1] is not None and x[1][1] is not None)),) + scs(i + 1, j + 1)
                else:
                    best[i, j] = min((a[i],) + scs(i + 1, j), (b[j],) + scs(i, j + 1), key=len)
            return best[i, j]

        result = scs(0, 0)
    return result


def slots(row, layout):
    """Every way in which the staffs of a system can be parts of the layout."""
    return [c for c in itertools.combinations(range(len(layout)), len(row)) if all(same(layout[k], g) for k, g in zip(c, row, strict=True))]


def trusted(systems):
    """The printed names, without those that contradict the clef, as then something else was read."""
    out = []
    for row, names, vs in systems:
        found = []
        for grand, name, v in zip(row, names or [None] * len(row), vs, strict=True):
            clef = (clef_of(v) or [''])[0]
            wrong = name and (grand or name[0] in 'SMA' and clef == 'clef_F4' or name[0] == 'B' and clef.startswith('clef_G2'))
            found.append((grand, None if wrong else name))
        out.append(tuple(found))
    return out


def clef_of(symbols):
    return [s.rhythm for s in sp._leading_signs(symbols, ('clef',)) if s.rhythm != 'chord']


def assign(systems, layout):
    """Which parts each system shows. Where the page leaves it open, the clefs decide, then who sings elsewhere."""
    options = [slots(row, layout) for _, row, _ in systems]
    clef, sings = {}, set()
    for (_, _, vs), o in zip(systems, options, strict=True):
        if len(o) == 1:
            for k, v in zip(o[0], vs, strict=True):
                clef.setdefault(k, clef_of(v))
                if any(s.rhythm.startswith('note') for s in v):
                    sings.add(k)

    out, before = [], set()  # before: who sang in the system above, as a solo usually goes on
    for (_, _, vs), o in zip(systems, options, strict=True):
        best = max(o, key=lambda c: sum(3 * (k in clef and clef[k] == clef_of(v)) + (k in sings) + (k in before) for k, v in zip(c, vs, strict=True)))
        out.append(best)
        before = {k for k, v in zip(best, vs, strict=True) if any(s.rhythm.startswith('note') for s in v)}
    return out


# ---------- one page
class Read(Exception):
    pass


def parse_staffs(debug, staffs, image, config, selected_staff=-1, page_to_input_image=sp.identity):
    """Like homr's own, but keeps the systems apart: one (layout, symbols of each staff) per system."""
    names = printed = signs = None
    try:
        page = systems.page_of(parse_staffs.image, staffs, page_to_input_image)
        staffs = systems.lost(page, systems.whole(staffs), page_to_input_image)
        staffs = systems.regroup(page, staffs, page_to_input_image, lambda s: MultiStaff(s, [])) or repair(debug, staffs)
        if parse_staffs.ocr:
            names = [[systems.meaning(x) if x else None for x in row] for row in systems.labels(page, staffs, page_to_input_image, parse_staffs.ocr)]
            printed = systems.written(page, staffs, page_to_input_image, parse_staffs.ocr)
            signs = systems.signs(page, staffs, page_to_input_image, parse_staffs.ocr)
    except Exception as e:  # homr's own grouping is worth having too
        print('systems:', repr(e), file=sys.stderr)
        staffs = repair(debug, staffs)
    regions = sp.StaffRegions(staffs)
    total, i, out = sum(len(r.staffs) for r in staffs), 0, []
    progress(0, total)
    for r, row in enumerate(staffs):
        voices = []
        for staff in row.staffs:
            voices.append(sp.parse_staff_image(debug, i, staff, image, regions, config, page_to_input_image))
            i += 1
            progress(i, total)
        if any(voices):
            out.append((r, (_layout(row), voices)))
    try:
        words = lyrics.find(parse_staffs.image, staffs, page_to_input_image, parse_staffs.ocr) if parse_staffs.ocr else []
    except Exception as e:  # the notes are worth having without the words
        print('lyrics:', repr(e), file=sys.stderr)
        words = []
    raise Read([(*s, words[r] if words else None, names[r] if names else None, printed[r] if printed else None, signs[r] if signs else None) for r, s in out])


parse_staffs.ocr = None
homr_main.parse_staffs = parse_staffs
repair, homr_main.repair_systems = homr_main.repair_systems, lambda debug, staffs: staffs  # parse_staffs does it, where the picture is at hand


def with_words(make):
    """The words belong to the first note of a chord."""
    def note_chord(self, chord):
        notes = make(self, chord)
        for staff in {n.staff for n in notes}:
            found = [s.words for s in chord.symbols if hasattr(s, 'words') and builder.get_staff(s) == staff]
            first = next((n for n in notes if n.staff == staff and n.pitch is not None), None)
            if found and first:
                first.words = found[0]
        return notes
    return note_chord


def write_words(write):
    def note(parent, n, *more):
        write(parent, n, *more)
        for verse, (text, joined) in sorted((getattr(n, 'words', None) or {}).items()):
            x = ET.SubElement(parent[-1], 'lyric', number=str(verse), name=str(n.staff), more=str(int(joined)))
            ET.SubElement(x, 'syllabic')
            ET.SubElement(x, 'text').text = text
    return note


builder.PartBuilder.note_chord = with_words(builder.PartBuilder.note_chord)
writer._note = write_words(writer._note)


def read_page(image):
    parse_staffs.image = image
    homr_main.cv2 = types.SimpleNamespace(**{k: getattr(cv2, k) for k in dir(cv2)})
    homr_main.cv2.imread = lambda *_: image.copy()
    try:
        homr_main.process_image('/tmp/page.png', CONFIG, gen.XmlGeneratorArguments(False, None, None))
    except Read as r:
        return r.args[0]
    except homr_main.NoStaffDetectedError:
        return []


def js_ocr(images, lang):
    packed = js.languageFile(lang)
    if packed:
        js.addLanguage(lang, js.Uint8Array.new(gzip.decompress(packed.to_py())))
    lines = js.readLine
    out = []
    for m in images:
        out.append(lines(js.Uint8Array.new(b'P5 %d %d 255\n' % (m.shape[1], m.shape[0]) + m.tobytes()), lang).to_py())
    return out


def read(rgba, width, height, is_pdf):
    parse_staffs.ocr = js_ocr
    a = np.frombuffer(rgba.to_py(), np.uint8).reshape(height, width, 4)
    image = cv2.cvtColor(a, cv2.COLOR_RGBA2BGR)
    return js.Uint8Array.new(pickle.dumps(read_page(autocrop(image) if is_pdf else image)))


# ---------- one system: every part must have the same number of bars, or the parts drift apart
def is_end(chord):
    return 'barline' in chord[0].rhythm or 'repeat' in chord[0].rhythm


def bar_length(measure):
    end = Fraction(0)
    for g in tokens.group_into_chords(_flatten_chords([c for c in measure if not is_end(c)])):
        if g.is_notes():
            end = max([end, *(g.start + tokens.length(s) for s in g.timed())])
    return end


def rest_bar(grand):
    return [[EncodedSymbol('measureRest', position=p) for p in (('upper', 'lower') if grand else ('upper',))], [EncodedSymbol('barline')]]


def has_music(measure):
    return any(s.rhythm.startswith(('note', 'rest', 'measureRest')) for c in measure for s in c)


def is_long_rest(s):
    return s.rhythm.startswith('rest_') and s.rhythm.endswith('m')


def join_bars(bars):
    """A stray line cut a bar in two in some voices: most others show how many bars there are, and how long they are."""
    counts = collections.Counter(map(len, bars)).most_common(2)
    if len(counts) < 2 or counts[0][1] == counts[1][1]:
        return
    n = counts[0][0]
    good = [b for b in bars if len(b) == n]
    want = []
    for i in range(n):
        lengths = [bar_length(b[i]) for b in good if has_music(b[i]) and bar_length(b[i])]
        want.append(collections.Counter(lengths).most_common(1)[0][0] if lengths else None)

    def off(b):
        return sum(min(Fraction(1), abs(bar_length(x) - w)) for x, w in zip(b, want) if w and bar_length(x))

    for b in bars:
        while len(b) == n + 1:
            tries = []
            for i in range(n):
                new = b[:i] + [[c for c in b[i] if not is_end(c)] + [c for c in b[i + 1] if not c[0].rhythm.startswith('timeSig')]] + b[i + 2:]
                tries.append((off(new), -i, new))
            cost, _, new = min(tries, key=lambda t: t[:2])
            if cost > Fraction(1, 4):
                break
            b[:] = new


def tidy_system(layout, voices, time=None):
    """Joins bars that a stray line cut in two, and fills up parts where a bar is still missing."""
    bars = []
    for v in voices:
        ms = _group_into_measures(_group_into_chords(v))
        if len(ms) > 1 and not has_music(ms[-1]):  # e.g. a courtesy key after the last barline
            ms[-2:] = [ms[-2] + ms[-1]]
        elif ms and not is_end(ms[-1][-1]):
            ms[-1] = ms[-1] + [[EncodedSymbol('barline')]]
        bars.append(ms)
    calm = {len(b) for v, b in zip(voices, bars) if not any(is_long_rest(s) for s in v)}
    for b in bars:  # a rest over several bars where the others have as many bars without it: only a bar's rest
        if len(b) in calm:
            for c in (c for m in b for c in m):
                c[:] = [EncodedSymbol('rest_1', s.pitch, s.lift, s.articulation, s.slur, s.position) if is_long_rest(s) else s for s in c]
    join_bars(bars)
    long_rest = any(is_long_rest(s) for b in bars for m in b for c in m for s in c)
    if len({len(b) for b in bars}) > 1 and not long_rest:
        usual = collections.Counter(n for b in bars for n in map(bar_length, b) if n).most_common(1)
        usual = usual[0][0] if usual else Fraction(1)
        least = min(map(len, bars))
        for b in bars:
            i = 0
            while len(b) > least and i + 1 < len(b):
                x, y = bar_length(b[i]), bar_length(b[i + 1])
                there = {bar_length(o[i]) for o in bars if len(o) == least and has_music(o[i])} if i < least else set()
                if x and y and (x + y == usual or x + y in there and x not in there):
                    b[i:i + 2] = [[c for c in b[i] if not is_end(c)] + [c for c in b[i + 1] if not c[0].rhythm.startswith('timeSig')]]
                i += 1
        most = max(map(len, bars))
        for b, grand in zip(bars, layout, strict=True):
            i = 0
            while len(b) < most and i < len(b):  # a barline was missed: cut where the bar is full
                if bar_length(b[i]) == 2 * usual:
                    for k in range(1, len(b[i])):
                        if bar_length(b[i][:k]) == usual:
                            b[i:i + 1] = [b[i][:k] + [[EncodedSymbol('barline')]], b[i][k:]]
                            break
                i += 1
            b.extend(rest_bar(grand) for _ in range(most - len(b)))
    for k, b in enumerate(bars):
        fit.apart(c for m in b for c in m)
        signs = [s for m in b for c in m for s in c if s.rhythm.startswith('timeSignature/')]
        for n, s in enumerate(signs):  # 6/8 and then 9/8, both without the upper number, are not the same sign twice
            s.rhythm += f'#{n}'
        clean = _group_into_measures(_group_into_chords(sp._clean_up_voice(_flatten_chords(_flatten_measures(b)))))
        for s in signs:
            s.rhythm = s.rhythm.split('#')[0]
        bars[k] = clean if len(clean) == len(b) else b
    fit.system(bars, layout, {} if time is None else time, bar_length)
    return [_flatten_chords(_flatten_measures(b)) for b in bars]


# ---------- the whole score
def merged_staffs(placed, layout, clef, names):
    """
    Two voices often have a staff each where they differ, e.g. Bass 1 and Bass 2, and one staff where they sing
    together. Lists (system, hidden part, part whose staff it may share, whether that is likely).
    """
    out = []
    for s, (_, at, _) in enumerate(placed):
        singles = [k for k, (grand, _) in enumerate(layout) if not grand]
        hidden, shown, found = [k for k in singles if k not in at], [k for k in singles if k in at], []
        for k in hidden:
            near = []
            for step in (-1, 1):
                j = k + step
                while j in singles and clef.get(j) == clef.get(k):
                    if j in at:
                        near.append((abs(j - k), j))
                        break
                    j += step
            if near:
                j = min(near)[1]
                printed = names[s][at.index(j)][1]
                if not (printed and layout[k][1] and printed[0] != layout[k][1][0]):  # "S." alone is not for the altos
                    found.append((k, j))
        for k, j in found:
            block = [x for x in singles if clef.get(x) == clef.get(k)]
            # A treble staff among three can also be a soloist who rests
            likely = len(found) == len(hidden) and len(shown) > 1 and (clef[k] != ['clef_G2'] or len(block) % 2 == 0)
            out.append((s, k, j, likely))
    return out


def shared_bars(root, merged, systems):
    """The same per part, with the bars counted from 0."""
    of, s = [], 0
    for i, m in enumerate(root.find('part').findall('measure')):
        s += i > 0 and m.find('print') is not None
        of.append(s)
    if s != systems - 1:
        return []
    out = {}
    for s, k, j, likely in merged:
        out.setdefault((k, j, likely), []).extend(i for i, x in enumerate(of) if x == s)
    return [{'part': k, 'with': j, 'on': likely, 'bars': bars} for (k, j, likely), bars in out.items()]


def name_parts(root, layout, clef):
    """Choir names as they are printed, or from the clefs, where they are clear."""
    singles = [k for k, (grand, _) in enumerate(layout) if not grand]
    tags = root.findall('part-list/score-part/part-name')
    printed = [layout[k][1] for k in singles]
    if singles and all(printed):
        for i, (k, (kind, n)) in enumerate(zip(singles, printed, strict=True)):
            alike = [p[0] for p in printed]
            tags[k].text = systems.FULL[kind] + (f' {n or alike[:i + 1].count(kind)}' if alike.count(kind) > 1 else '')
        return
    kinds = [(clef.get(k) or [''])[0] for k in singles]
    treble, tenor, bass = (kinds.count(c) for c in ('clef_G2', 'clef_G2_8vb', 'clef_F4'))
    if len(singles) < 3 or treble + tenor + bass != len(singles) or kinds != sorted(kinds, key=['clef_G2', 'clef_G2_8vb', 'clef_F4'].index):
        return
    if not tenor and bass and treble == 3:
        high = ['Soprano', 'Alto', 'Tenor']
    elif treble <= 4 and (tenor or not bass or treble <= 2):
        high = [[], ['Soprano'], ['Soprano', 'Alto'], ['Soprano', 'Soprano', 'Alto'], ['Soprano', 'Soprano', 'Alto', 'Alto']][treble]
    else:
        return
    names = high + ['Tenor'] * tenor + ['Bass'] * bass
    for i, (k, name) in enumerate(zip(singles, names, strict=True)):
        tags[k].text = name + (f' {names[:i + 1].count(name)}' if names.count(name) > 1 else '')


def without_extra_parts(pages):
    """After the end of a choir score there can be a page for a single instrument, with the same bars again."""
    n = len(pages)
    while n > 1 and pages[n - 1] and all(len(s[0]) == 1 for s in pages[n - 1]):
        n -= 1
    before = pages[n - 1]
    if n < len(pages) and before and len(before[-1][0]) > 1 and any('bold' in x.rhythm for v in before[-1][1] for x in v[-3:]):
        return pages[:n], list(range(n + 1, len(pages) + 1))
    return pages, []


def signs_of(pages):
    return [s[5] if len(s) > 5 else None for page in pages for s in page]


def last_steps(root, pages):
    """Repairs, bar numbers, jumps and the tempo. Returns the numbers of the bars that still don't add up."""
    signs = signs_of(pages)
    mend.everything(root, next((s['tempo'] for s in signs if s and s.get('tempo')), None))
    odd = check(root)
    systems.number(root, signs)
    numbers = [m.get('number') for m in root.find('part').findall('measure')]
    return [int(numbers[i - 1]) for i in odd]


def only_singers(pages):
    """A line for a guitar over the singers is mostly chords, not notes: leaves it out."""
    out = []
    for page in pages:
        rows = []
        for s in page:
            s = [*s, None, None, None, None][:6]
            keep = [i for i in range(len(s[0])) if not (s[3] and s[3][i] and s[3][i][0] == 'X')]
            if keep and len(keep) < len(s[0]):
                s[:5] = tuple(s[0][i] for i in keep), *([x[i] for i in keep] if x else x for x in s[1:5])
            rows.append(tuple(s))
        out.append(rows)
    return out


def plain_clefs(found):
    """An 8 under one bass clef among many was not there."""
    clefs = [s for _, _, vs, *_ in found for v in vs for s in v if s.rhythm.startswith('clef_F4')]
    odd = [s for s in clefs if s.rhythm != 'clef_F4']
    if not odd or len(odd) > .2 * len(clefs):
        return
    for s in odd:  # the pitches are the written ones, the clef alone moves them
        s.rhythm = 'clef_F4'


def by_singer(pages, title):
    """One line for every singer, where the page tells who shares a staff with whom. None if it doesn't."""
    found = [(n, *[*s, None, None, None][:5]) for n, page in enumerate(pages) for s in page]
    rows = []
    for _, row, vs, _, names, printed in found:
        single = [i for i, grand in enumerate(row) if not grand]
        rows.append(([(printed or [[]] * len(row))[i] or [n for n in [(names or [None] * len(row))[i]] if n] for i in single], [(clef_of(vs[i]) or [''])[0] for i in single]))
    kinds = {n[0] for names, _ in rows for name in names for n in name}
    for both, two in (('W', 'SA'), ('G', 'TB')):  # "Women" where they sing together, "Soprano" and "Alto" elsewhere
        if both in kinds and set(two) <= kinds:
            rows = [([[(k, None) for k in two] if name == [(both, None)] else name for name in names], clefs) for names, clefs in rows]
    roles = singing.cast(rows)
    if not roles:
        return None
    people, full = roles
    grands = max(sum(row) for _, row, *_ in found)
    lines = [collections.defaultdict(list) for _ in range(len(people) + grands)]
    clefs, ready, time = {}, [], {}
    for (n, row, vs, words, *_), staffs in zip(found, full, strict=True):
        for v, staff in zip(vs, words or []):
            lyrics.align(v, staff)
        vs = tidy_system(row, vs, time)
        if words:
            lyrics.share(vs, row)
        single, grand = ([v for v, g in zip(vs, row, strict=True) if g == want] for want in (False, True))
        at = {people.index(p): v for group, v in zip(staffs, single, strict=True) for p in group}
        at.update({len(people) + i: v for i, v in enumerate(grand)})
        for k, v in at.items():
            clefs.setdefault(k, sp._leading_signs(v, ('clef',)))
        ready.append((n, at, vs[0]))
    for n, at, other in ready:
        for k in range(len(lines)):
            v = at[k] if k in at else sp._measure_rests_like(other, k >= len(people), clefs.get(k))
            lines[k][n] += [*v, EncodedSymbol('newline')]
    root = gen.generate_xml(gen.XmlGeneratorArguments(False, None, None), [[x for page in v.values() for x in sp._clean_up_voice(page)] for v in lines], title)
    parts = root.findall('part')
    if any(sum(m.find('print') is not None for m in p.findall('measure')[1:]) != len(found) - 1 for p in parts):
        return None  # the bars can't be told apart
    lyrics.write(root)
    singing.divide(root, people, [{p: group for group in staffs for p in group} for staffs in full])
    for (kind, k), tag in zip(people, root.findall('part-list/score-part/part-name')):
        tag.text = systems.FULL[kind] + (f' {k}' if k else '')
    unsure = sorted({*last_steps(root, pages), *time.get('check', ())})
    return ET.tostring(root, encoding='unicode'), {'unsure': unsure, 'shared': [], 'hidden': True}


def finish_pages(pages, title):
    pages, left_out = without_extra_parts(only_singers(pages))
    found = [(n, *s[:2], *[*s[2:], None, None][:2]) for n, page in enumerate(pages) for s in page]
    if not found:
        return '', {}
    plain_clefs(found)
    shared = by_singer(pages, title)
    if shared:
        shared[1]['left_out'] = left_out
        return shared
    names = trusted([(row, name, vs) for _, row, vs, _, name in found])
    layout = common_layout(names)
    if len(layout) > max(map(len, names)) + 2:  # the names were misread
        names = [tuple((grand, None) for grand, _ in row) for row in names]
        layout = common_layout(names)
    voices = [collections.defaultdict(list) for _ in layout]
    clefs, time = {}, {}
    placed = []
    for (n, row, vs, words, _), at in zip(found, assign([(s[0], name, s[2]) for s, name in zip(found, names, strict=True)], layout), strict=True):
        for v, staff in zip(vs, words or []):
            lyrics.align(v, staff)
        vs = tidy_system(row, vs, time)
        if words:
            lyrics.share(vs, row)
        placed.append((n, at, vs))
        for k, v in zip(at, vs, strict=True):
            clefs.setdefault(k, sp._leading_signs(v, ('clef',)))
    merged = merged_staffs(placed, layout, {k: clef_of(v) for k, v in clefs.items()}, names)
    partner = {(s, k): j for s, k, j, _ in merged}
    for s, (n, at, vs) in enumerate(placed):
        for k, (grand, _) in enumerate(layout):
            shown = k if k in at else partner.get((s, k))
            v = vs[at.index(shown)] if shown is not None else sp._measure_rests_like(vs[0], grand, clefs.get(k))
            voices[k][n] += [*v, EncodedSymbol('newline')]
    root = gen.generate_xml(gen.XmlGeneratorArguments(False, None, None), [[x for page in v.values() for x in sp._clean_up_voice(page)] for v in voices], title)
    name_parts(root, layout, {k: clef_of(v) for k, v in clefs.items()})
    lyrics.write(root)
    unsure = sorted({*last_steps(root, pages), *time.get('check', ())})
    return ET.tostring(root, encoding='unicode'), {'unsure': unsure, 'shared': shared_bars(root, merged, len(placed)), 'hidden': len({row for _, row, *_ in found}) > 1, 'left_out': left_out}


def check(root):
    """Drops slurs without an end, and lists the bars in which some voice doesn't fill its time signature."""
    odd = set()
    for part in root.iter('part'):
        measures, div, want = part.findall('measure'), 1, None
        opened, force, lengths = {}, {}, []
        for i, m in enumerate(measures):
            t = longest = Fraction(0)
            for e in m:
                if e.tag == 'attributes':
                    div = int(e.findtext('divisions') or div)
                    for c in [*e.findall('clef'), *e.findall('key'), *e.findall('time')]:  # repeated on every new page
                        k, v = (c.tag, c.get('number')), [(x.tag, x.text) for x in c]
                        if force.get(k) == v:
                            e.remove(c)
                        force[k] = v
                    if e.find('time') is not None:
                        want = Fraction(4 * int(e.findtext('time/beats')), int(e.findtext('time/beat-type')))
                elif e.tag in ('backup', 'forward', 'note') and e.find('chord') is None and e.find('grace') is None:
                    d = Fraction(int(e.findtext('duration')), div)
                    t += -d if e.tag == 'backup' else d
                    longest = max(longest, t)
                for n in e.iter('notations'):
                    for s in n.findall('slur'):
                        k = (e.findtext('staff'), s.get('number'))
                        if s.get('type') == 'start':
                            if k in opened:
                                opened[k][0].remove(opened[k][1])
                            opened[k] = (n, s, i)
                        elif k in opened and i - opened[k][2] < 9:
                            del opened[k]
                        else:
                            n.remove(s)
            lengths.append((longest, want if m.find('note/pitch') is not None else longest))  # the length of an empty bar can't be heard
        for i, (n, want) in enumerate(lengths):
            if want and n != want and not (n < want and i in (0, len(measures) - 1)):
                # A bar may be divided by a double barline: 3 + 1 beats
                if not any(0 <= j < len(lengths) and lengths[j][0] + n == want for j in (i - 1, i + 1)):
                    odd.add(i + 1)
        for n, s, _ in opened.values():
            n.remove(s)
    return sorted(odd)


def finish(pages, title):
    xml, notes = finish_pages([pickle.loads(p.to_py()) for p in pages], title)
    return xml, js.JSON.parse(__import__('json').dumps(notes))
