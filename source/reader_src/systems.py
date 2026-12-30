# Which staffs stand together in a system, which two are the piano, and the names in front of the staffs, from the lines on the page.
import re

import cv2
import numpy as np

from lyrics import flat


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
    flat = [(r, s) for r, row in enumerate(staffs) for s in row.staffs]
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
}
KIND = {n: k for k, names in NAMES.items() for n in names.split()}
FULL = {'S': 'Soprano', 'M': 'Mezzo-soprano', 'A': 'Alto', 'T': 'Tenor', 'R': 'Baritone', 'B': 'Bass'}
ORDER = 'SMATRB'


def meaning(text):
    """'T. 2' -> ('T', 2), 'Bass' -> ('B', None), anything else -> None"""
    m = re.fullmatch(r'[\W_]*(?:([1-4])\W*)?([^\W\d_]+(?:-[^\W\d_]+)?)[\W_]*(?:([1-4]|I{1,3}|IV|l{1,2})[\W_]*)?', text.strip())
    if not m:
        last = text.split()[-1:] if len(text.split()) == 2 else []  # "| Tenor": a bit of the bracket
        return meaning(last[0]) if last and len(last[0]) > 2 and len(text.split()[0]) < 3 else None
    word = m[2].replace('-', '').lower()
    kind = KIND.get(word)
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
            good = [k for k in range(1, n) if box[k][3] <= 3 * u and box[k][2] <= 4 * u and box[k][4] > .02 * u * u and box[k][1] > 0 and box[k][1] + box[k][3] < len(part)]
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
    return out
