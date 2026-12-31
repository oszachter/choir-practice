# Which staffs stand together in a system, which two are the piano, and the names in front of the staffs, from the lines on the page.
import re
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from lyrics import clean, flat, line_image, rows


def edges(staff, to_input):
    """Every five lines of a staff: (top line, bottom line) as points of the picture."""
    out = []
    for st in (staff.split() if staff.is_grandstaff else None) or (staff,):
        out.append([np.array([to_input((p.x, p.y[k])) for p in st.grid], np.float32) for k in (0, -1)])
    return out


def page_of(image, staffs, to_input):
    """The picture in grey, on white"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    return flat(gray, float(np.median([np.median(b[:, 1] - t[:, 1]) / 4 for row in staffs for s in row.staffs for t, b in edges(s, to_input)])))


def straight(page, above, below, xs, u):
    """For every x: is there a line all the way from one staff line down to another?"""
    a, b = (np.interp(xs, e[:, 0], e[:, 1]) for e in (above, below))
    n = max(8, int(np.median(b - a)))
    ys = a[None] + (b - a)[None] * np.linspace(0, 1, n)[:, None]
    ink = cv2.remap(page, np.tile(xs, (n, 1)).astype(np.float32), ys.astype(np.float32), cv2.INTER_LINEAR, borderValue=255) < 150
    ink = cv2.dilate(ink.astype(np.uint8), np.ones((1, max(3, int(.25 * u) | 1)), np.uint8))  # a page may lean a little
    return ink.mean(axis=0) > .97


def runs(on, gap):
    """Middles of the stretches that are on."""
    out = []
    for x in np.flatnonzero(on):
        if out and x - out[-1][1] <= gap:
            out[-1][1] = x
        else:
            out.append([x, x])
    return [(a + b) / 2 for a, b in out]


def bond(page, upper, lower):
    """How two neighbours hang together: (a line at the left edge, bar lines they share, how many of these go on between them)"""
    (t1, b1), (t2, b2) = upper, lower
    u = float(np.median(b1[:, 1] - t1[:, 1])) / 4
    left, right = max(b1[0, 0], t2[0, 0]), min(b1[-1, 0], t2[-1, 0])
    if right - left < 10 * u:
        return False, 0, 0
    xs = np.arange(max(0, left - 2.5 * u), min(page.shape[1] - 1, right + 1.5 * u))
    between = straight(page, b1, t2, xs, u)
    near = xs < left + 1.5 * u
    both = straight(page, t1, b1, xs, u) & straight(page, t2, b2, xs, u) & ~near
    bars = runs(both, .5 * u)
    k = int(.4 * u) + 1
    return bool((between & near).any()), len(bars), sum(bool(between[max(0, int(x) - k):int(x) + k + 1].any()) for x in bars)


def whole(staffs):
    """Staffs of one system start and end together: one that was only found from its first note on would lose its clef."""
    for row in staffs:
        if len(row.staffs) < 2:
            continue
        lo, hi = (float(np.median([getattr(s, k) for s in row.staffs])) for k in ('min_x', 'max_x'))
        for i, s in enumerate(row.staffs):
            u = s.average_unit_size
            if s.min_x > lo + 1.2 * u or s.max_x < hi - 1.2 * u:
                new = s.extend_to_x_range(int(min(s.min_x, lo)), int(max(s.max_x, hi)))
                new.symbols, new.is_grandstaff = s.symbols, s.is_grandstaff
                row.staffs[i] = new
    return staffs


def lost(page, staffs, to_input):
    """A staff with little on it is sometimes missed: looks for five lines where there is room for a staff between two others."""
    for row in staffs:
        i = 0
        while i + 1 < len(row.staffs):
            upper, lower = row.staffs[i:i + 2]
            half = (upper.split() or (upper,))[-1] if upper.is_grandstaff else upper
            u = float(half.average_unit_size)
            xs = {round(p.x): p for p in lower.grid}
            room = [xs[round(p.x)].y[0] - p.y[-1] for p in half.grid if round(p.x) in xs]
            best = (0., 0.)
            if room and np.median(room) > 9 * u:
                points = half.grid[::max(1, len(half.grid) // 400)]
                for d in np.arange(5.5 * u, np.median(room) + 4 * u - 1.5 * u, max(.5, .06 * u)):
                    seen = []
                    for k in np.arange(-.5, 4.6, .5):  # lines and the spaces between them
                        c = np.array([to_input((p.x, p.y[0] + d + k * (p.y[-1] - p.y[0]) / 4)) for p in points], np.float32)
                        v = cv2.remap(page, c[None, :, 0], c[None, :, 1], cv2.INTER_LINEAR, borderValue=255)[0] < 170
                        seen.append(float(v.mean()))
                    score = min(seen[1::2]) - max(seen[0::2])
                    best = max(best, (score, float(d)))
            if best[0] > .45:
                grid = [type(p)(p.x, [y + best[1] for y in p.y], p.angle) for p in half.grid]
                row.staffs.insert(i + 1, type(upper)(grid))
            i += 1
    return staffs


def regroup(page, staffs, to_input, make):
    """The systems as their lines show them, or None if the page does not show it clearly. make(staffs) is a system."""
    flat = []
    for r, row in enumerate(staffs):
        for i, s in enumerate(row.staffs):
            halves = s.split() if s.is_grandstaff and i + 1 < len(row.staffs) else None
            if halves:  # a piano in the middle of a choir: rather two singers that a pencil line joined
                a, b = edges(s, to_input)
                _, n, on = bond(page, a, b)
                if n and on < .4 * n:
                    flat += [(r, h) for h in halves]
                    continue
            flat.append((r, s))
    if len(flat) < 2:
        return None
    lines = [edges(s, to_input) for _, s in flat]
    bonds = [bond(page, a[-1], b[0]) for a, b in zip(lines, lines[1:])]
    inside = [b[0] for b, (r, _), (q, _) in zip(bonds, flat, flat[1:]) if r == q]
    if sum(inside) < .6 * len(inside) or not any(inside):
        return None  # no lines at the left edge, or a page where they can't be seen
    rows = [[0]]
    for i, b in enumerate(bonds):
        if b[0]:
            rows[-1].append(i + 1)
        else:
            rows.append([i + 1])
    before = [len(row.staffs) for row in staffs]
    if any(len(r) == 1 for r in rows) and sum(len(r) == 1 for r in rows) > before.count(1):
        return None  # a staff that fell out: rather a line that was missed
    out = []
    for r in rows:
        those = [flat[i][1] for i in r]
        if len(those) > 2 and not those[-1].is_grandstaff and not those[-2].is_grandstaff:
            _, n, on = bonds[r[-1] - 1]
            _, m, over = bonds[r[-1] - 2]
            if n and on >= .6 * n and over < .4 * max(1, m):  # bar lines join the two staffs of the piano, but no singers
                those[-2:] = [those[-2].merge(those[-1])]
        out.append(make(those))
    return out


# ---------- names in front of the staffs
NAMES = {
    'S': 'soprano sopranos soprani sopran soprane soprán sop s cantus canto superius descant treble сопрано סופרן',
    'M': 'mezzo mezzosoprano mezzosopran mez ms',
    'A': 'alto altos alti alt alte contralto contralti altus a альт אלט',
    'T': 'tenor tenors tenore tenori ténor ténors tenöre ten t тенор טנור',
    'R': 'baritone baritones bariton baritono baryton bar',
    'B': 'bass basses basso bassi basse bässe bassus b бас בס',
    'W': 'women frauen femmes donne נשים',
    'G': 'men herren männer hommes uomini גברים',
    'X': 'guitar gitarre guitare chitarra flute flöte flûte flauto violin violine violon violino cello oboe clarinet trumpet drums percussion גיטרה חליל כינור תופים',
}
KIND = {n: k for k, names in NAMES.items() for n in names.split()}
FULL = {'S': 'Soprano', 'M': 'Mezzo-soprano', 'A': 'Alto', 'T': 'Tenor', 'R': 'Baritone', 'B': 'Bass', 'W': 'Women', 'G': 'Men'}
ORDER = 'WSMATRBGX'


def close(word):
    """The name that a word in front of a staff stands for, also with one letter misread"""
    word = re.sub(r'[\W\d_]', '', word).lower()
    if word in KIND or len(word) < 4:
        return word
    for name in KIND:
        if len(name) > 3 and abs(len(name) - len(word)) < 2:
            a = next((i for i, (x, y) in enumerate(zip(name, word)) if x != y), min(len(name), len(word)))
            b = next((i for i, (x, y) in enumerate(zip(name[::-1], word[::-1])) if x != y), min(len(name), len(word)))
            if a + b >= max(len(name), len(word)) - 1:
                return name
    return word


def meaning(text):
    """'T. 2' -> ('T', 2), 'Bass' -> ('B', None), anything else -> None"""
    m = re.fullmatch(r'[\W_]*(?:([1-4])\W*)?([^\W\d_]+(?:-[^\W\d_]+)?)[\W_]*(?:([1-4]|I{1,3}|IV|l{1,2})[\W_]*)?', text.strip())
    if not m:
        last = text.split()[-1:] if len(text.split()) == 2 else []  # "| Tenor": a bit of the bracket
        return meaning(last[0]) if last and len(last[0]) > 2 and len(text.split()[0]) < 3 else None
    word = m[2].replace('-', '').lower()
    kind = KIND.get(close(word))
    if not kind or len(word) == 1 and m[2].islower() and word != 's':
        return None
    n = m[1] or m[3]
    return kind, {'I': 1, 'l': 1, 'II': 2, 'll': 2, 'III': 3, 'IV': 4}.get(n) or (int(n) if n else None)


def labels(page, staffs, to_input, ocr):
    """What is printed in front of every staff of every system"""
    out, jobs = [[None] * len(row.staffs) for row in staffs], []
    for r, row in enumerate(staffs):
        left = min(float(e[0][0, 0]) for s in row.staffs for e in edges(s, to_input))
        for i, s in enumerate(row.staffs):
            if s.is_grandstaff:
                continue
            (top, bottom), = edges(s, to_input)[:1]
            u = (bottom[0, 1] - top[0, 1]) / 4
            a, b, x = int(max(0, top[0, 1] - 1.2 * u)), int(bottom[0, 1] + 1.2 * u), int(left - .2 * u)
            part = page[a:b, max(0, int(left - 18 * u)):max(0, x)]
            if u < 3 or part.shape[1] < 2 * u or part.shape[0] < 4 * u:
                continue
            n, label, box, _ = cv2.connectedComponentsWithStats((part < 150).astype(np.uint8), connectivity=8)
            good = [k for k in range(1, n) if box[k][3] <= 3 * u and box[k][2] <= (9 * u if .7 * u < box[k][3] < 2.4 * u and box[k][4] < .6 * box[k][2] * box[k][3] else 4 * u) and box[k][4] > .02 * u * u and box[k][1] > 0 and box[k][1] + box[k][3] < len(part)]
            tall = [k for k in good if box[k][3] >= .8 * u]
            if not tall:
                continue
            y0, y1 = min(box[k][1] for k in tall), max(box[k][1] + box[k][3] for k in tall)
            if y1 - y0 > 3.4 * u:  # two lines of text
                continue
            good = [k for k in good if y0 - .5 * u <= box[k][1] and box[k][1] + box[k][3] <= y1 + .5 * u]
            x0, x1 = min(box[k][0] for k in good), max(box[k][0] + box[k][2] for k in good)
            keep = cv2.dilate(np.isin(label, good).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            image = np.where(keep, part, 255).astype(np.uint8)[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2]
            f = 36 / (y1 - y0)
            image = cv2.resize(image, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
            jobs.append((r, i, cv2.copyMakeBorder(image, 14, 14, 24, 24, cv2.BORDER_CONSTANT, value=255)))
    if jobs:
        for (r, i, _), words in zip(jobs, ocr([j[2] for j in jobs], 'eng'), strict=True):
            out[r][i] = ' '.join(w[0] for w in words) or None
        rest = [j for j in jobs if not meaning(out[j[0]][j[1]] or '')]
        for (r, i, _), words in zip(rest, ocr([j[2] for j in rest], 'heb') if rest else [], strict=True):
            text = re.sub('[^א-ת]', '', ''.join(w[0] for w in words))
            for t in (text, text[::-1]):  # the letters may come in the order of the page
                if len(t) > 1 and close(t) in KIND:
                    out[r][i] = close(t)
    return out


WORDS = re.compile(r"([^\W\d_]+(?:-[^\W\d_]+)?)\.?\s*([1-4]|I{1,3}|IV|[1Il]{2,3}|l)?(?![^\W_])")
BESIDE = re.compile(r'div|divisi|unis\w*|tutti|all|solo|and|und|et|e|y|m?[fp]|[fp]{2,3}|sf|cresc|dim|dolce|ten|percussion|i|l', re.I)


def singers(text):
    """'Sop./Alto (div.)' -> [('S', None), ('A', None)], 'Bass II p' -> [('B', 2)], words of a song -> []"""
    out = []
    for m in WORDS.finditer(text):
        kind = KIND.get(m[1].replace('-', '').lower()) if len(m[1]) > 2 and m[1][0].isupper() else None
        if kind and m[1].lower() not in ('ten', 'mez', 'bar'):
            n = (m[2] or '').replace('1', 'I').replace('l', 'I')
            out.append((kind, {'I': 1, 'II': 2, 'III': 3, 'IV': 4}.get(n) or (int(n) if n.isdigit() else None)))
        elif not BESIDE.fullmatch(m[1]) and len(m[1]) > 1:
            break  # the words of the song begin
    return out


def written(page, staffs, to_input, ocr):
    """The singers whose names stand over or under the start of a staff: a list for every staff"""
    out, jobs = [[[] for _ in row.staffs] for row in staffs], []
    for r, row in enumerate(staffs):
        lanes = [(i, *edges(s, to_input)[0]) for i, s in enumerate(row.staffs) if not s.is_grandstaff]
        all_of = [e for s in row.staffs for e in edges(s, to_input)]
        for j, (i, top, bottom) in enumerate(lanes):
            u = float(np.median(bottom[:, 1] - top[:, 1])) / 4
            left = float(top[0, 0])
            for side in (0, 1):  # over it, then under the last one: the others share the space with the next staff
                if side and j + 1 < len(lanes):
                    continue
                if side:
                    a = bottom[0, 1] + .4 * u
                    b = min([a + 5 * u, *(e[0][0, 1] - .4 * u for e in all_of if e[0][0, 1] > a)])
                else:
                    b = top[0, 1] - .4 * u
                    a = lanes[j - 1][2][0, 1] + .4 * u if j else b - 7 * u
                a, b, x0, x1 = int(max(0, a)), int(b), int(max(0, left - 5 * u)), int(left + 15 * u)
                strip = page[a:b, x0:x1]
                if u < 3 or b - a < 2 * u:
                    continue
                label, parts, other = clean(strip, u)
                for y in rows(parts, u, len(strip)):
                    line = line_image(strip, label, parts, other, y, u)
                    if line:
                        owner = i
                        if j and not side and (a + y - lanes[j - 1][2][0, 1]) < .75 * (top[0, 1] - (a + y)) + .6 * u:
                            owner = lanes[j - 1][0]  # nearer to the staff above, e.g. "Alto" under the second sopranos
                        jobs.append((r, owner, line[0]))
    if jobs:
        for (r, i, _), words in zip(jobs, ocr([j[2] for j in jobs], 'eng'), strict=True):
            out[r][i] += [v for v in singers(' '.join(w[0] for w in words)) if v not in out[r][i]]
    return out


# ---------- bar numbers, and where the music jumps
def segnos(strip, u):
    """x of every segno sign: it looks the same upside down and has a dot on each side"""
    _, label, box, _ = cv2.connectedComponentsWithStats((strip < 150).astype(np.uint8), connectivity=8)
    out = []
    for k, (x, y, w, h, a) in enumerate(box.tolist()):
        if not k or not (1.5 * u < h < 5 * u and .5 * h < w < 1.15 * h and .2 * w * h < a < .75 * w * h):
            continue
        it = label[y:y + h, x:x + w] == k
        fat = cv2.dilate(it.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        if (it & fat[::-1, ::-1]).sum() < .85 * it.sum():
            continue
        cx, cy = x + w / 2, y + h / 2
        dots = [(p + r / 2 - cx, q + s / 2 - cy) for p, q, r, s, b in box[1:].tolist() if .03 * h < r < .3 * h and .5 < r / max(1, s) < 2 and b > .5 * r * s and abs(p + r / 2 - cx) < .8 * w and abs(q + s / 2 - cy) < .5 * h]
        if any(p < -.1 * w and abs(p + r) < .12 * w and abs(q + s) < .12 * h for p, q in dots for r, s in dots):
            out.append(cx)
    return out


def unring(strip, u):
    """Without the circles and boxes around bar numbers, and what was in them: [(x, picture)]"""
    n, label, box, _ = cv2.connectedComponentsWithStats((strip < 150).astype(np.uint8), connectivity=8)
    strip, inside = strip.copy(), []
    for k in range(1, n):
        x, y, w, h, a = (int(v) for v in box[k])
        if 1.8 * u < h < 5.5 * u and .7 * h < w < 1.5 * h and a < .3 * w * h:
            inner = label[y + int(.22 * h):y + int(.78 * h), x + int(.2 * w):x + int(.8 * w)]
            if not (inner == k).any():
                strip[cv2.dilate((label == k).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = 255
                inside.append((x, alone(strip[y + int(.1 * h):y + int(.9 * h), x + int(.1 * w):x + int(.9 * w)], u)))
    return strip, inside


def alone(part, u):
    """A number by itself, as the OCR likes it"""
    f = 24 / u
    return cv2.copyMakeBorder(cv2.resize(part, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC), 20, 20, 30, 30, cv2.BORDER_CONSTANT, value=255)


def speeds(strip, u):
    """Pictures of the numbers behind an equals sign"""
    n, _, box, _ = cv2.connectedComponentsWithStats((strip < 150).astype(np.uint8), connectivity=8)
    box = [tuple(int(v) for v in b) for b in box[1:]]
    flat = [b for b in box if .35 * u < b[2] < 1.8 * u and b[3] < .4 * u and b[2] > 1.6 * b[3]]
    out = []
    for x, y, w, h, _ in flat:
        if any(abs(p - x) < .35 * u and abs(r - w) < .4 * u and .15 * u < q - y < .8 * u for p, q, r, s, _ in flat):
            end, digits = x + w, []
            for b in sorted(box):
                if b[0] >= end - 1 and b[0] - end < (1.3 if not digits else .6) * u and .8 * u < b[3] < 2.4 * u and b[2] < 2.2 * u and abs(b[1] + b[3] / 2 - y - .3 * u) < .9 * u:
                    digits.append(b)
                    end = b[0] + b[2]
            if digits and end - digits[0][0] > 1 * u:
                a, b = min(d[1] for d in digits), max(d[1] + d[3] for d in digits)
                out.append(alone(strip[max(0, a - 2):b + 2, digits[0][0] - 1:end + 2], u))
    return out

def signs(page, staffs, to_input, ocr):
    """Per system {'numbers': [printed at its start], 'marks': [(what, where: 0 is its left end, 1 its right end)]}"""
    out, jobs, small = [{'numbers': [], 'marks': []} for _ in staffs], [], []
    ends = [[e for s in row.staffs for e in edges(s, to_input)] for row in staffs]
    for r, all_of in enumerate(ends):
        top, last = all_of[0][0], all_of[-1][1]
        u = float(np.median(all_of[0][1][:, 1] - top[:, 1])) / 4
        left, right = float(top[0, 0]), float(top[-1, 0])
        floor = max([e[1][:, 1].max() for q in ends[:r] for e in q] + [0])
        if not r and len(all_of) > 2:  # the tempo stands over the piano too
            a = all_of[-2][0][0, 1] if staffs[r].staffs[-1].is_grandstaff else top[0, 1]
            small += [(r, 'tempo', image) for image in speeds(page[int(max(0, a - 8 * u)):int(a), int(max(0, left - 2 * u)):int(right)], u)]
        spots = [(max(floor + 1.5 * u, top[0, 1] - (13 if not r else 9) * u), top[:, 1].min() - .3 * u, left - 5 * u, right + 2 * u, 1),
                 (last[0, 1] + .4 * u, last[0, 1] + 5 * u, left - 4 * u, left + 4 * u, 0)]
        for a, b, x0, x1, over in spots:
            a, b, x0, x1 = (int(max(0, v)) for v in (a, b, x0, x1))
            strip = page[a:b, x0:x1]
            if u < 3 or strip.shape[0] < 1.5 * u or strip.shape[1] < 4 * u:
                continue
            if over:
                out[r]['marks'] += [('segno', (x0 + x - left) / (right - left)) for x in segnos(strip, u)]
            strip, rings = unring(strip, u)
            small += [(r, 'numbers', image) for x, image in rings if x0 + x < left + 4 * u]
            if over and not r:
                small += [(r, 'tempo', image) for image in speeds(strip, u)]
            label, parts, other = clean(strip, u)
            for y in rows(parts, u, len(strip)):
                line = line_image(strip, label, parts, other, y, u)
                if line:
                    jobs.append((r, over, line[0], line[1], x0, u, left, right))
    for (r, what, _), words in zip(small, ocr([s[2] for s in small], 'eng') if small else [], strict=True):
        text = ''.join(w[0] for w in words).strip(' .,)(')
        if text.isdigit() and what == 'numbers' and int(text) < 1000:
            out[r]['numbers'].append(int(text))
        elif text.isdigit() and what == 'tempo' and 30 <= int(text) <= 240:
            out[r]['tempo'] = int(text)
    if jobs:
        for (r, over, _, back, x0, u, left, right), words in zip(jobs, ocr([j[2] for j in jobs], 'eng'), strict=True):
            text, at = '', []
            for t, _, boxes in words:
                for c, (a, b) in zip(t, boxes):
                    text += c
                    at.append((x0 + (back(a) + back(b)) / 2 - left) / (right - left))
                text += ' '
                at.append(at[-1] if at else 0)
            for m in re.finditer(r'(?<!\w)(\d{1,3})(?!\w)', text):
                if at[m.start()] * (right - left) < 6 * u and not text[:m.start()].strip(' [(|'):
                    out[r]['numbers'].append(int(m[1]))
            if not over:
                continue
            m = re.search(r'[=:]\s*(?:c(?:a|irca)?\.?\s*)?(\d{2,3})(?!\d)', text)
            if m and 30 <= int(m[1]) <= 240 and not r:
                out[r]['tempo'] = int(m[1])
            for what, pattern in (('tocoda', r'\bto\s+(?:the\s+)?co[dp]a'), ('ds', r'\bD\W{1,2}S\b\.|\bD\W*S\W+al\b|\bdal\s+segno\b'), ('dc', r'\bD\.\s?C\.|\bD\W*C\W+al\b|\bda\s+capo\b'), ('coda', r'(?<!to )(?<!al )(?<!the )\bCO[DP]A'), ('fine', r'(?<!al )\bfine\b')):
                for m in re.finditer(pattern, text, re.I):
                    out[r]['marks'].append((what, (at[m.start()] + at[m.end() - 1]) / 2))
    return out


def number(root, found):
    """Puts the printed bar numbers and the jumps into the score. found: per system what signs() gave"""
    parts = root.findall('part')
    measures = parts[0].findall('measure')
    first = [i for i, m in enumerate(measures) if not i or m.find('print') is not None]
    if len(first) != len(found) or not any(found):
        return
    votes = [n - i - 1 for i, f in zip(first, found) if f for n in set(f['numbers'])]
    best = max(set(votes), key=votes.count, default=0)
    if votes.count(best) < max(2, .5 * sum(bool(f and f['numbers']) for f in found)) or not -1 <= best < 400:
        best = 0
    told = [(s, n - i - 1) for s, (i, f) in enumerate(zip(first, found)) if f for n in set(f['numbers'])]
    offset, now = [best] * len(found), None
    for s in range(len(found)):  # where two systems after each other say so, the count goes on from there
        mine = {o for q, o in told if q == s}
        after = min((q for q, _ in told if q > s), default=None)
        sure = mine & ({o for q, o in told if q == after} | {best}) and mine
        if sure:
            now = best if best in sure else min(sure & {o for q, o in told if q == after}, key=abs, default=now)
        offset[s] = best if now is None or best == 0 and not votes else now
    if any(abs(o - best) > 6 for o in offset):
        offset = [best] * len(found)
    for part in parts:
        s = -1
        for i, m in enumerate(part.findall('measure')):
            s += i in first
            m.set('number', str(i + 1 + offset[s]))
    said = {}
    for s, f in enumerate(found):
        size = (first + [len(measures)])[s + 1] - first[s]
        for what, x in (f or {'marks': []})['marks']:
            k = round(x * size) if what in ('segno', 'coda') else int(x * size)
            said.setdefault(what, []).append(first[s] + max(0, min(size - 1, k)))
    jump = [w for w in ('ds', 'dc') if w in said]
    if len(jump) != 1:
        return
    end = max(said[jump[0]])
    to, coda = [i for i in said.get('tocoda', []) if i < end], [i for i in said.get('coda', []) if i > end]
    segno = [i for i in said.get('segno', []) if i < end]
    fine = [i for i in said.get('fine', []) if i <= end]
    if jump[0] == 'ds' and not segno or bool(to) != bool(coda):
        return  # half of a jump would send the player to the wrong place
    marks = [(end, 'D.S.' if jump[0] == 'ds' else 'D.C.', {'dalsegno': 'segno'} if jump[0] == 'ds' else {'dacapo': 'yes'})]
    if jump[0] == 'ds':
        marks.append((segno[0], 'segno', {'segno': 'segno'}))
    if to:
        marks += [(max(to), 'To Coda', {'tocoda': 'coda'}), (coda[0], 'coda', {'coda': 'coda'})]
    elif fine:
        marks.append((fine[0], 'Fine', {'fine': 'yes'}))
    for i, text, sound in marks:
        d = ET.Element('direction', placement='above')
        kind = ET.SubElement(d, 'direction-type')
        if text in ('segno', 'coda'):
            ET.SubElement(kind, text)
        else:
            ET.SubElement(kind, 'words', {'font-weight': 'bold'}).text = text + (' al Coda' if to else ' al Fine' if fine else '') * (text[0] == 'D')
        ET.SubElement(d, 'sound', sound)
        m = measures[i]
        at = next((k for k, e in enumerate(m) if e.tag in ('note', 'direction')), len(m))
        if text not in ('segno', 'coda'):  # these stand at the end of the bar
            at = next((k for k, e in enumerate(m) if e.tag == 'backup' or e.tag == 'barline' and e.get('location') != 'left'), len(m))
        m.insert(at, d)
