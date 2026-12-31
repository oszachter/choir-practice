# Finds the words under the staffs and puts each syllable on its note.
# find() works on one page and is told how to read a line of text; align() needs only what find() returned.
import re
from fractions import Fraction

import cv2
import numpy as np

DASH = '-~=–—'
COMMON = {k: set(v.split()) for k, v in {
    'eng': 'the and of my to with that is thy thou his for all be he we you shall from this lord on me',
    'deu': 'der die das und ich nicht ein mein dein zu mit ist dem den es wie auf von du sie mir mich dich im wir uns ihr was als',
    'lat': 'et in qui est nobis dominus domine sanctus gloria te tuam tua nostrum dei deus cum quam non ejus eius pater filius spiritus maria rex tibi',
    'ita': 'che il di non mi per la un del con mio mia amor core io ti si e o al se ma quel della più nel cor',
    'fra': 'le les des et que je mon ma une pas dans est nous vous qui la de du un ton ta sur au il pour mes',
}.items()}
UNIT = 20  # a line is read at this many pixels per staff space
TERMS = re.compile(
    r"^((?:m?[pf]+|e)?(?:cresc\w*|dim\w{0,7}|molto|poco|sub|subito|sostenuto)|meno|mosso|crescen|cendo|scendo|p+|f+|mp|mf|sfz?|sf+|fp|fz|rfz?|cresc\w*|cres|decresc\w*|dim|dimin\w*|rit|riten\w*|rall\w*|accel\w*|string\w*|tempo|poco|molto|sempre|"
    r"dolce|espr\w*|legato|marc\w*|staccato|ten|simile|solo|soli|tutti|unis\w*|div|divisi|ped|sotto|voce|"
    r"sopran\w*|alto|altos|tenor\w*|bass|basses|basso|baritone?|piano|[satb][12]?)$", re.I)


# ---------- finding lines of text
def flat(gray, u):
    """The page on white, also where a photo is darker."""
    k = max(3, int(2.5 * u)) | 1
    small = cv2.resize(gray, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    back = cv2.GaussianBlur(cv2.dilate(small, np.ones((k // 4 + 1,) * 2, np.uint8)), (0, 0), k / 4)
    back = cv2.resize(back, (gray.shape[1], gray.shape[0]))
    return np.clip(gray / np.maximum(back, 1) * 255., 0, 255).astype(np.uint8)


def lanes(staffs, to_input):
    """(system, staff, half, top line, bottom line) of every five lines, in the picture's own coordinates."""
    out = []
    for r, row in enumerate(staffs):
        for i, staff in enumerate(row.staffs):
            halves = staff.split() if staff.is_grandstaff else None
            for h, st in enumerate(halves or (staff,)):
                ends = [np.array([to_input((p.x, p.y[k])) for p in st.grid], np.float32) for k in (0, -1)]
                out.append((r, i, h if halves else None, *ends))
    return out


def clean(strip, u):
    """The ink without long lines, and what is in it: (label, x, y, w, h), first what can be letters, then what can't."""
    ink = (strip < 150).astype(np.uint8)
    long = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, int(1.7 * u)), np.uint8))
    thick = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((max(2, int(.4 * u)), 1), np.uint8))
    ink[(cv2.dilate(long, np.ones((3, 3), np.uint8)) > 0) & (thick == 0)] = 0
    n, label, box, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    parts, other = [], []
    for k in range(1, n):
        x, y, w, h, a = (int(v) for v in box[k])
        if a < .015 * u * u or w > 2.2 * u and a < .22 * w * h:  # dust, a slur
            continue
        odd = h > 3.6 * u or w > 6 * u or y <= .15 * u or y + h >= len(strip) - 1
        (other if odd else parts).append((k, x, y, w, h))
    return label, parts, other


def rows(parts, u, height):
    """The baselines of the lines of text, from the top."""
    letters = [(y + h, min(w, 2 * u)) for _, _, y, w, h in parts if .75 * u <= h and w < 5 * u]
    votes = np.zeros(height + 1)
    for b, w in letters:
        votes[max(0, int(b - .3 * u)):int(b + .3 * u) + 1] += w
    out = []
    while votes.size and votes.max() >= .8 * u and len(out) < 6:
        best = np.flatnonzero(votes == votes.max())
        y = int(best[len(best) // 2])
        out.append(y)
        votes[max(0, int(y - 1.7 * u)):int(y + 1.7 * u) + 1] = 0
    return sorted(out)


def line_image(strip, label, parts, other, y, u):
    """One line of text alone, with wide gaps made narrow; where its columns come from; where it has ink."""
    letters = [p for p in parts if .75 * u <= p[4] and y - 1. * u <= p[2] + p[4] <= y + 1.2 * u and p[2] >= y - 2.9 * u]
    if not letters:
        return None
    keep = np.isin(label, [p[0] for p in letters])
    for k, x, top, w, h in other:  # a letter that touches a note or a pen mark: only what is within the line
        a, b = max(0, int(y - 2.2 * u)), int(y + .3 * u)
        bit = (label[a:b, x:x + w] == k).astype(np.uint8)
        n, lab, box, _ = cv2.connectedComponentsWithStats(bit, connectivity=8)
        for j in range(1, n):
            bx, by, bw, bh, ba = (int(v) for v in box[j])
            near = any(p[1] - .9 * u < x + bx + bw and x + bx < p[1] + p[3] + .9 * u for p in letters)
            if near and .75 * u <= bh and bw <= 2.5 * u and a + by + bh > y - .4 * u and ba > .15 * bw * bh and not (bw < .45 * u and bh > .95 * (b - a)):  # not a barline
                keep[a:b, x:x + w] |= lab == j
    for k, x, top, w, h in parts:
        if h >= .75 * u or not y - 2.6 * u <= top + h / 2 <= y + .7 * u:
            continue
        hyphen = .3 * u <= w <= 1.7 * u and h <= .6 * u and w > 1.2 * h and y - 1.3 * u <= top + h / 2 <= y - .2 * u
        near = any(p[1] - .5 * u < x + w and x < p[1] + p[3] + .5 * u for p in letters)
        if hyphen or near and w <= 1.2 * u:
            keep |= label == k
    ink = keep.any(axis=0)
    tall = np.flatnonzero(keep.any(axis=1))
    top, bottom = max(0, int(tall[0]) - 2), int(tall[-1]) + 3
    around = cv2.dilate(keep[top:bottom].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    image = np.where(around, strip[top:bottom], 255).astype(np.uint8)
    used = cv2.dilate(ink.astype(np.uint8)[None], np.ones((1, int(1.8 * u) | 1), np.uint8))[0] > 0
    cols = np.flatnonzero(used)
    f = UNIT / u
    image = cv2.resize(image[:, cols], None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    return cv2.copyMakeBorder(image, 10, 10, 20, 20, cv2.BORDER_CONSTANT, value=255), lambda x: float(cols[int(np.clip((x - 20) / f, 0, len(cols) - 1))]), ink


def words_of(found, back, ink, u):
    """The words as they stand apart on the page: (text, sureness, [(left, right) of each letter])"""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], ink.astype(np.int8), [0]])))
    blocks = []  # ink without a gap that could be a space
    for a, b in zip(edges[::2], edges[1::2]):
        if blocks and a - blocks[-1][1] <= .3 * u:
            blocks[-1][1] = int(b)
        else:
            blocks.append([int(a), int(b)])
    out, last = [], None
    lefts = [a for _, _, boxes in found for a, _ in boxes] + [1e9]
    for text, sure, boxes in found:
        for i, (c, (a, b)) in enumerate(zip(text, boxes)):
            lefts.pop(0)
            b = max(a + 1, min(b, a + 2 * UNIT, lefts[0] if lefts[0] > a else 1e9))  # some boxes are far too wide
            a, b = back(a), back(b)
            k = max(range(last or 0, len(blocks)), key=lambda j: min(b, blocks[j][1]) - max(a, blocks[j][0]), default=0)
            fresh = last is None or k != last and (i == 0 or blocks[k][0] - blocks[last][1] > .45 * u)
            space = last is not None and blocks[k][0] - blocks[last][1]
            if fresh and out and out[-1][0][-1] not in DASH:
                if not c.isalnum() and c not in DASH and c not in '"“‘(¿¡' and space < 1.2 * u:
                    fresh = False  # "grey !"
                elif c in 'dst' and not text[i + 1:i + 2].isalnum() and space < 1.3 * u and out[-1][0][-2:].isalpha() and len(out[-1][0]) > 1:
                    fresh = False  # "furl d", where the apostrophe was too faint
                    out[-1][0] += "'"
                    out[-1][2].append((a, a))
            if fresh:
                out.append([c, sure, [(a, b)]])
            else:
                out[-1][0] += c
                out[-1][2].append((a, b))
            last = k
    return out


def turned(image):
    """A line of Hebrew under notes: the syllables follow the notes from the left, and the letters in each go from the right.
    Puts the syllables in the order of the language, without the points and hyphens, as that is what an OCR has learned.
    Returns (picture, [(left, right, hyphen after it)] of the syllables, [(left, right, syllable)] in the picture)"""
    n, label, box, _ = cv2.connectedComponentsWithStats((image < 150).astype(np.uint8), connectivity=8)
    bits = [(k, *map(int, box[k])) for k in range(1, n)]
    tall = [b for b in bits if b[4] >= .7 * UNIT and b[3] < 3 * UNIT]
    if not tall:
        return None
    high = float(np.median([b[4] for b in tall]))
    feet = np.array([b[2] + b[4] for b in tall])
    base = float(max(feet, key=lambda y: (abs(feet - y) <= 3).sum()))
    keep, dash = [], []
    for k, x, y, w, h, a in bits:
        if h <= .35 * high and w >= max(1.2 * h, .25 * high) and base - .85 * high < y + h / 2 < base - .15 * high:
            dash.append(x + w / 2)
        elif h >= .35 * high and base - 1.7 * high < y < base - .3 * high and y + h > base - .8 * high and a > .03 * high ** 2:
            if h >= .6 * high or y < base - .75 * high or h >= 1.3 * w:  # a letter, a yod, the leg of a he
                keep.append((x, x + w, k))
    out = []
    for x0, x1, k in sorted(keep):
        if out and x0 - out[-1][1] <= .45 * UNIT and not any(out[-1][1] - 2 < d < x0 + 2 for d in dash):
            out[-1][1] = max(out[-1][1], x1)
            out[-1][2].append(k)
        else:
            out.append([x0, x1, [k]])
    if not out:
        return None
    rows = slice(max(0, int(base - 1.5 * high)), int(base + .55 * high))
    row, spots, at = [np.full((len(image), UNIT), 255, np.uint8)], [], UNIT
    more = [any(a[1] - 2 < d < b + 2 for d in dash) for a, b in zip(out, [o[0] for o in out[1:]] + [1e9])]
    for i in range(len(out) - 1, -1, -1):
        x0, x1, ks = out[i]
        mine = cv2.dilate(np.isin(label[:, x0:x1], ks).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        gap = 5 if i and more[i - 1] else UNIT + 2
        row += [np.where(mine, image[:, x0:x1], 255).astype(np.uint8), np.full((len(image), gap), 255, np.uint8)]
        spots.append((at, at + x1 - x0, i))
        at += x1 - x0 + gap
    picture = cv2.copyMakeBorder(np.hstack(row)[rows], 10, 10, 0, UNIT, cv2.BORDER_CONSTANT, value=255)
    picture = cv2.GaussianBlur(cv2.resize(picture, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC), (0, 0), 1)
    return picture, [(x0, x1, m) for (x0, x1, _), m in zip(out, more)], [(1.5 * a, 1.5 * b, i) for a, b, i in spots]


def words_from_right(found, sylls, spots):
    """What was read in the picture of turned(), put back: [text, sureness, [(left, right) of each letter]] of every syllable, and hyphens"""
    got = [[] for _ in sylls]
    for text, sure, boxes in found:
        for c, (a, b) in zip(text, boxes):
            if 'א' <= c <= 'ת':
                i = max(spots, key=lambda s: min(s[1], b) - max(s[0], a))[2]
                got[i].append((-(a + b) / 2, c, sure))
    out = []
    for (x0, x1, more), letters in zip(sylls, got):
        text = ''.join(c for _, c, _ in sorted(letters))
        if text:
            out.append([text, float(np.mean([s for *_, s in letters])), [(x0, x1)] * len(text)])
        if more:
            out.append(['-', 90., [(x1, x1 + 1)]])
    return out


def language(images, ocr):
    """All lines in the language of the page: told by its script, then by its commonest words. (words, whether they are ready) of each"""
    def sure(lines):
        found = [(len(w[0]), w[1]) for line in lines for w in line if re.search(r'[^\W\d_]', w[0])]
        return sum(n * c for n, c in found) / max(10, sum(n for n, _ in found))

    def letters(line):
        return sum(len(re.findall(r'[^\W\d_]', w[0])) for w in line)

    read = ocr(images, 'eng')
    ready = [False] * len(read)
    doubt = [k for k, line in enumerate(read) if sure([line]) < 55 and not chords(line)]
    pictures = {k: turned(images[k]) for k in doubt}
    pictures = {k: p for k, p in pictures.items() if p}
    said = dict(zip(pictures, ocr([p[0] for p in pictures.values()], 'heb'))) if pictures else {}
    if any(letters(v) > 4 and sure([v]) > max(55, sure([read[k]]) + 10) for k, v in said.items()):
        heb = [k for k, v in said.items() if letters(v) > 1 and sure([v]) >= sure([read[k]]) - 10]
        if sum(letters(said[k]) for k in heb) >= max(8, .2 * sum(letters(line) for k, line in enumerate(read) if k not in heb and not chords(line))):
            other = [k for k, line in enumerate(read) if k not in heb and letters(line) > 1 and not chords(line)]
            if other:  # Hebrew in Latin letters: its open syllables are most like Italian
                for k, line in zip(other, ocr([images[k] for k in other], 'ita')):
                    read[k] = line
            for k in heb:
                read[k], ready[k] = words_from_right(said[k], *pictures[k][1:]), True
            return list(zip(read, ready))
    order = sorted(range(len(images)), key=lambda k: -images[k].shape[1])[:4]
    score = sure([read[k] for k in order])
    if score < 60 and sure(ocr([images[k] for k in order], 'rus')) > score + 15:
        return [(line, False) for line in ocr(images, 'rus')]
    said = [w for line in read for t in line for w in re.findall(r'[^\W\d_]+', t[0].lower())]
    votes = {lang: sum(w in words for w in said) for lang, words in COMMON.items()}
    best = max(votes, key=votes.get)
    return [(line, False) for line in (read if best == 'eng' or votes[best] < 2 else ocr(images, best))]


def heads(staff, to_input):
    """Where the printed notes are: more exact than what the note reader says."""
    return sorted(float(to_input(n.center)[0]) for n in staff.get_notes())


def find(image, staffs, to_input, ocr):
    """Per system and staff: {'unit', 'heads', 'lines': [(half, [(text, sureness, [(left, right) of each letter])])]}"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    all_lanes = lanes(staffs, to_input)
    if not all_lanes:
        return []
    page = flat(gray, float(np.median([np.median(b[:, 1] - t[:, 1]) / 4 for *_, t, b in all_lanes])))
    out = [[{'unit': 1., 'heads': heads(s, to_input), 'lines': []} for s in row.staffs] for row in staffs]
    jobs = []
    for r, i, half, top, bottom in all_lanes:
        u = float(np.median(bottom[:, 1] - top[:, 1])) / 4
        out[r][i]['unit'] = u
        if half is not None and any(not s.is_grandstaff for s in staffs[r].staffs):
            continue  # the piano under a singer
        xs = np.arange(int(max(0, bottom[0, 0] - 2 * u)), int(min(page.shape[1], bottom[-1, 0] + 3 * u)))
        base = np.interp(xs, bottom[:, 0], bottom[:, 1])
        room = [float(np.median(np.interp(xs, t[:, 0], t[:, 1]) - base)) for *_, t, _ in all_lanes]
        height = int(min([16 * u, len(page) - 1 - base.max(), *(d for d in room if d > 0)]))
        if height < 2.5 * u:
            continue
        ys = np.arange(height, dtype=np.float32)[:, None]
        strip = cv2.remap(page, np.tile(xs.astype(np.float32), (height, 1)), (base[None] + ys).astype(np.float32), cv2.INTER_LINEAR, borderValue=255)
        label, parts, other = clean(strip, u)
        for y in rows(parts, u, height):
            line = line_image(strip, label, parts, other, y, u)
            if line:
                jobs.append((r, i, half, u, int(xs[0]), *line[1:], line[0]))
    images = [j[-1] for j in jobs]
    for (r, i, half, u, x0, back, ink, _), (words, ready) in zip(jobs, language(images, ocr) if jobs else [], strict=True):
        words = [(t, c, [(back(a), back(b)) for a, b in at]) for t, c, at in words] if ready else words_of(words, back, ink, u)
        words = [(t, c, [(x0 + a, x0 + b) for a, b in at]) for t, c, at in words]
        if words:
            out[r][i]['lines'].append((half, words))
    return out


# ---------- words into syllables
CHORD = re.compile(r'^[A-G][#b♯♭§i]?(m|maj|min|sus|\W*.?dd|dim|aug|\d|[/()]|[A-G])*\W*$')
ORDERS = re.compile(r'\bto\s+co[dp]a|\bD\W*[SC]\W+al\b|^\W*co[dp]a\W*$|\b(percussion|drums?)\b.*\b(cont|sim)|\bsim\.\s|\bmm?s?\.\s*\d', re.I)  # to the players, not to be sung
VOWELS = 'aeiouyàáâãäåæèéêëìíîïòóôõöøœùúûüýāēīōū'
PAIRS = {'th', 'sh', 'ch', 'ph', 'wh', 'qu', 'gh', *(a + b for a in 'bcdfgkpt' for b in 'rl' if a + b not in ('dl', 'tl'))}


def pieces(word):
    """A guess at the syllables of a word that is printed whole over several notes."""
    low = word.lower()
    if 'א' <= max(low) <= 'ת':
        return [word]
    groups = [[m.start(), m.end()] for m in re.finditer(f'[{VOWELS}]+', low)]
    letters = re.sub(r"\W+$", '', low)
    if len(groups) > 1 and re.search(r"[^aeiouyl]e$|[aeiou]le$|[^aeiouytd]ed$|[^aeiouyscxzgh]es$", letters) and groups[-1][1] >= len(letters) - 1:
        groups.pop()
    m = re.search(r'[^aeiouy]e(?=(?:less|ness|ful|ment|ly)$)', letters)
    if m and len(groups) > 2:
        groups = [g for g in groups if g[0] != m.start() + 1]
    if groups and low[groups[0][0]] == 'y' and groups[0][1] - groups[0][0] > 1:
        groups[0][0] += 1
    split = []
    for g in groups:  # vowels that are said apart
        t = low[g[0]:g[1]]
        m = re.match(r'(i)(?=[aou])', t) if g[1] < len(low) and low[max(0, g[0] - 1)] not in 'tcsg' else None
        split += [[g[0], g[0] + 1], [g[0] + 1, g[1]]] if m else [g]
    out, at = [], 0
    for (_, a), (b, _) in zip(split, split[1:]):
        n = b - a  # letters between two vowels
        cut = a if n == 0 else a if n == 1 or n == 2 and low[a:b] in PAIRS else b - 2 if n > 2 and low[b - 2:b] in PAIRS else b - 1
        for end in ('less', 'ness', 'ful', 'ment'):
            if low.startswith(end, a) or low.startswith(end, a + 1):
                cut = low.index(end, a)
        if cut > at:
            out.append(word[at:cut])
            at = cut
    return [*out, word[at:]]


def chords(words):
    """Is this line names of chords, as G(add9) A Bm over the piano?"""
    those = [bool(CHORD.match(w[0])) for w in words if re.search(r'\w', w[0])]
    return bool(those) and sum(those) >= .6 * len(those) and (len(those) > 1 or len(re.sub(r'\W', '', words[0][0])) > 1)


def syllables(words):
    """[text, letter positions, hyphen after it, whole word] in reading order, without what isn't sung."""
    out = []
    order = ORDERS.search(' '.join(w[0] for w in words))
    if order and order.start() < 3:
        return []
    if order:  # behind the names of the chords
        words = words[:len(' '.join(w[0] for w in words)[:order.start()].split())]
    if chords(words):
        return []
    line = ''.join(w[0] for w in words)
    clear = sum(w[1] > 50 for w in words) > max(2, .25 * len(words)) or len(line) > 15 and len(re.findall(r"[^\W\d_]|[-',.]", line)) > .85 * len(line)
    for w, (text, sure, at) in enumerate(words):
        if text in ('2', 'x2', '®', 'z', 'Z', '@', '&') and [set(x[0]) <= set(DASH) for x in words[w + 1:w + 2]] == [True]:
            text, sure = 'æ', 99  # "æ - ter - nam": no language knows this letter
        text = re.sub(r'(?<=[^\W\d_])[._](?=[^\W\d_])', '-', text).replace('’', "'").replace('‘', "'").replace('`', "'").replace('”', '"').replace('“', '"')
        core = re.sub(r"^\W+|\W+$", '', text.replace('_', ' '))
        if not core:
            if out and set(text) & set(DASH):
                out[-1][2] = True
            continue
        if core in ('l', '1', '|') and any(w[0][0].isupper() for w in words):
            text = core = 'I'
        if sure < (0 if clear else 25) or not re.search(r'[^\W\d_]', core):
            if core != '0':
                continue
        if TERMS.match(core) and (text.endswith('.') or core.isupper() or len(core) < 3 or sure < 60 or len(words) < 3) and core.lower() != 'a':
            continue
        whole = not set(text) & set(DASH)
        for m in re.finditer('[-~=–—]+|[^-~=–—]+', text):
            bit, k = m[0], m.start()
            if bit[0] in DASH:
                if out:
                    out[-1][2] = True
                continue
            tidy = re.sub(r'^[^\w"\'(¡¿]+|[|\[\]{}<>*_\\/©®°•»«]+|\.{2,}', '', bit)
            if re.search(r'\w', tidy):
                k += max(0, bit.find(tidy))
                if tidy == '0':
                    tidy = 'o'
                out.append([tidy, at[k:k + len(tidy)], False, whole])
    i = 0
    while i < len(out):  # a consonant alone belongs to its neighbour
        text, at, more, _ = out[i]
        if len(text) == 1 and re.match(r'[^\W\d_aeiouyàáâãäåæèéêëìíîïòóôõöøœùúûüаеёиоуыэюявксא-ת]', text.lower()):
            before = at[0][0] - out[i - 1][1][-1][1] if i else 1e9
            after = out[i + 1][1][0][0] - at[-1][1] if i + 1 < len(out) else 1e9
            if min(before, after) < 3 * (at[-1][1] - at[0][0]):
                j = i + 1 if after <= before else i
                a, b = out[j - 1:j + 1]
                out[j - 1:j + 1] = [[a[0] + b[0], a[1] + b[1], b[2], False]]
                continue
            del out[i]
            continue
        i += 1
    return out


# ---------- syllables onto notes
def onsets(symbols, half):
    """What can carry a syllable: [note, x, joined to the one before, only held on]"""
    out, slur, last, group = [], False, None, []
    side = 'lower' if half == 1 else 'upper'
    items = []
    for s in symbols:
        if s.rhythm == 'chord':
            group = True
        elif s.rhythm.startswith('note') and (half is None or s.position.startswith(side)):
            if group is True and items:
                items[-1].append(s)
            else:
                items.append([s])
            group = False
        else:
            group = group if group is True and s.rhythm.startswith('rest') else False
    for notes in items:
        s = notes[0]
        xs = [n.image_coordinates[0] for n in notes if n.image_coordinates]
        pitch = {(n.pitch, n.lift) for n in notes}
        ends = any('slurStop' in n.slur for n in notes)
        held = not out and ends or slur and ends and last is not None and {p for p, _ in last} == {p for p, _ in pitch}
        out.append([s, float(np.mean(xs)) if xs else None, slur, held])
        slur = any('slurStart' in n.slur for n in notes) or slur and not ends
        last = pitch
    xs = [o[1] for o in out]
    for k, o in enumerate(out):
        if o[1] is None:
            near = [x for x in xs[max(0, k - 1):k + 2] if x is not None]
            o[1] = float(np.mean(near)) if near else 0.
    return out


def snap(notes, printed, u):
    """Moves the notes to where they are printed."""
    spots = []
    for x in printed:
        if spots and x - spots[-1][-1] < .9 * u:
            spots[-1].append(x)
        else:
            spots.append([x])
    spots = [float(np.mean(s)) for s in spots]
    for a, b, c in zip(notes, notes[1:], notes[2:]):  # one that is out of order
        if a[1] < c[1] and not a[1] <= b[1] <= c[1]:
            b[1] = (a[1] + c[1]) / 2
    if len(notes) == len(spots) and np.median([abs(o[1] - x) for o, x in zip(notes, spots)]) < 2 * u:
        for o, x in zip(notes, spots):
            o[1] = x
        return
    n, m = len(notes), len(spots)
    best = np.full((n + 1, m + 1), 1e9)
    best[0] = np.arange(m + 1) * 2.
    way = {}
    for i in range(1, n + 1):
        best[i, 0], way[i, 0] = best[i - 1, 0] + 10, 1
        for j in range(1, m + 1):
            tries = (best[i - 1, j - 1] + .7 * min(14, abs(notes[i - 1][1] - spots[j - 1]) / u), 0), (best[i - 1, j] + 10, 1), (best[i, j - 1] + 2, 2)
            best[i, j], way[i, j] = min(tries)
    i, j = n, m
    while i:
        w = way[i, j]
        if w == 0:
            notes[i - 1][1] = spots[j - 1]
        i, j = i - (w != 2), j - (w != 1)


def place(sylls, notes, u):
    """The cheapest way to put the syllables on notes, in order. Returns [(note, text, hyphen after it)] and how good it is."""
    n, m = len(sylls), len(notes)
    if not n or not m:
        return [], 0.

    def off(at, j):
        a, b, x = at[0][0], at[-1][1], notes[j][1]
        return min(abs((a + b) / 2 - x), abs(a + .6 * u - x) + .3 * u) / u + 1.5 * notes[j][2]

    skip = [0. if h or s else 1.2 for _, _, s, h in notes]
    best = np.full((n + 1, m + 1), 1e9)
    best[0, 0], way = 0., {}
    for i in range(n + 1):
        for j in range(m + 1):
            if i == j == 0:
                continue
            tries = []
            if j:
                free = i == 0 or sylls[i - 1][2]
                tries.append((best[i, j - 1] + skip[j - 1] * (.4 if free else 1), (0, 1, None)))
            if i:
                tries.append((best[i - 1, j] + (8 if i > 1 and sylls[i - 2][2] else 5), (1, 0, None)))
            if i and j:
                text, at, _, whole = sylls[i - 1]
                if not notes[j - 1][3]:
                    tries.append((best[i - 1, j - 1] + min(8, off(at, j - 1)), (1, 1, [(j - 1, text)])))
                if whole and len(text) > 3:
                    bits = pieces(text)
                    for k in range(2, len(bits) + 1):
                        use = [t for t in range(j - 1, -1, -1) if not notes[t][3] and not notes[t][2]][:k][::-1]
                        if len(use) < k or use[0] < 0:
                            continue
                        parts = bits[:k - 1] + [''.join(bits[k - 1:])]
                        c, cost = 0, .8 + .7 * (len(bits) - k)
                        for t, p in zip(use, parts):
                            cost += .8 * min(8, off(at[c:c + len(p)] or at[-1:], t))
                            c += len(p)
                        tries.append((best[i - 1, use[0]] + cost, (1, j - use[0], list(zip(use, parts)))))
            best[i, j], way[i, j] = min(tries, key=lambda t: t[0])
    steps, i, j = [], n, m
    while i or j:
        di, dj, put = way[i, j]
        if di:
            steps.append((i - 1, put))
        i, j = i - di, j - dj
    out = []
    for i, put in reversed(steps):
        text, at, more, _ = sylls[i]
        for k, (t, bit) in enumerate(put or []):
            out.append((t, bit, k < len(put) - 1 or more))
        if not put and out and at[0][0] - sylls[i - 1][1][-1][1] < 3 * u:  # no note for it: it goes with the one before
            t, bit, joined = out[-1]
            if bit[-1] in ',.;!?' and len(text) < 3 and text.islower():  # not a word
                continue
            out[-1] = (t, bit + ('' if joined else ' ') + text, more)
    near = sum(abs(notes[t][1] - min(max(notes[t][1], s[1][0][0] - u), s[1][-1][1] + u)) < 1.5 * u for t, s in zip([o[0] for o in out], sylls)) if len(out) == n else len(out) - 1
    return out, near / n


def align(symbols, staff):
    """Marks the notes of one staff with .words = {verse: (text, hyphen after it)}"""
    u = staff['unit']
    verse = {}
    lines = [(half, words, syllables(words)) for half, words in staff['lines']]
    size = [sum(len(x[0]) for x in sylls) for *_, sylls in lines]
    for (half, words, sylls), n in zip(lines, size):
        if max(size) > 4 and (n < 3 or n < .4 * max(size) and np.mean([w[1] for w in words]) < 60):  # what is left of a note or a mark
            continue
        notes = onsets(symbols, half)
        if half is None:
            snap(notes, staff['heads'], u)
        put, good = place(sylls, notes, u)
        if not put or good < .5 or len(put) < 3 and np.mean([w[1] for w in words]) < 60:
            continue
        if half is not None and len(put) < max(3, .4 * sum(not o[2] for o in notes)):
            continue  # e.g. "dolce" between the staffs of a piano
        v = verse[half] = verse.get(half, 0) + 1
        for t, text, more in put:
            s = notes[t][0]
            s.words = {**getattr(s, 'words', {}), v: (text, more)}


def share(voices, layout):
    """Two staffs with the same rhythm often have their words printed only once, between them."""
    def lane(v, side):
        out, bar, group, t = {}, 0, [], Fraction(0)
        for c in _chords(v):
            if 'barline' in c[0].rhythm or 'repeat' in c[0].rhythm:
                bar, t = bar + 1, Fraction(0)
                continue
            notes = [s for s in c if s.rhythm.startswith('note') and 'G' not in s.rhythm and (side is None or s.position.startswith(side))]
            if notes:
                out[bar, t] = notes[0]
            timed = [s.get_duration().fraction for s in c if s.rhythm.startswith(('note', 'rest')) and 'G' not in s.rhythm and not s.rhythm.endswith('m')]
            t += min(timed, default=Fraction(0))
        return out

    all_lanes, kind = [], []
    for v, grand in zip(voices, layout):
        lower = any(s.position.startswith('lower') and s.rhythm.startswith('note') for s in v)
        all_lanes += [lane(v, 'upper'), lane(v, 'lower')] if lower else [lane(v, None)]
        kind += [grand] * (len(all_lanes) - len(kind))
    has = [any(hasattr(s, 'words') for s in x.values()) for x in all_lanes]
    for k, mine in enumerate(all_lanes):
        if has[k] or not mine:
            continue
        for j in (k - 1, k + 1):
            if not 0 <= j < len(all_lanes) or not has[j] or kind[j] != kind[k]:
                continue
            theirs = {at: s for at, s in all_lanes[j].items() if hasattr(s, 'words')}
            bars = {b for b, _ in mine} & {b for b, _ in theirs}
            same = [at for at in theirs if at in mine]
            if len(same) >= 2 and len(same) >= .7 * sum(at[0] in bars for at in theirs) and len(same) >= .6 * sum(at[0] in bars for at in mine):
                for at in same:
                    mine[at].words = theirs[at].words
                break


def _chords(symbols):
    out, joined = [], False
    for s in symbols:
        if s.rhythm == 'chord':
            joined = True
        elif joined and out:
            out[-1].append(s)
            joined = False
        else:
            out.append([s])
    return out


def write(root):
    """Begin, middle or end of a word, over the whole part."""
    inside = {}
    for part in root.iter('part'):
        inside.clear()
        for x in part.iter('lyric'):
            k, more = (x.get('name'), x.get('number')), x.attrib.pop('more') == '1'
            x.find('syllabic').text = ('middle' if more else 'end') if inside.get(k) else 'begin' if more else 'single'
            inside[k] = more
            del x.attrib['name']
