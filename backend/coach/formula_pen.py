"""Bounded, review-only parsing of large pen strokes on a light page."""

from collections import Counter
import re

import cv2
import numpy as np
from PIL import ImageOps

from .formula_handwriting import _read_views, _suggest
from .formula_layout import intervals
from .formula_marks import _equal
from .formula_structure import tight_crop


def _mid(box):
    x, y, w, h = box
    return x + w / 2, y + h / 2


def _piece(core, box):
    x, y, w, h = box
    return core.crop((x, y, x + w, y + h))


def glyph(core, box, reader):
    """Read single symbols at multiple sizes. Do not discard case."""
    x, y, w, h = box
    if not 22 <= h <= 340 or w > 1.9 * h:
        return
    crop = _piece(core, box)
    views = _read_views(crop, reader, minimum=0.35)
    if len(views) != 3:
        return
    char, votes = Counter(s for s, _ in views).most_common(1)[0]
    if votes == 3 and re.fullmatch('[a-zA-Z0-9]', char) and min(p for _, p in views) >= 0.62:
        return char
    if all(s in ('0', 'O', 'o') for s, _ in views):
        return 'O'
    if char == '1' and votes >= 2 and w < 0.56 * h:
        # A stem with a short initial hook, not a slanted seven.
        mask = np.asarray(crop) < 118
        lower = np.nonzero(mask[h // 2 :])[1]
        if lower.size and np.ptp(lower) <= 0.17 * h:
            return '1'


def _delimiter(mask, box, side):
    x, y, w, h = box
    if not 0.07 < w / h < 0.48:
        return
    pen = mask[y : y + h, x : x + w]

    def span(band):
        xs = np.nonzero(band)[1]
        return np.ptp(xs) if xs.size else 0

    # Either terminal of a hand-drawn bracket can be shorter than the other.
    ends = [span(pen[: h // 9]), span(pen[-h // 9 :])]
    if min(ends) >= 0.38 * w and max(ends) > 0.58 * w:
        return 'bmatrix'
    edges = np.nonzero(np.vstack([pen[: h // 8], pen[-h // 8 :]]))[1]
    inner = np.nonzero(pen[h // 3 : 2 * h // 3])[1]
    if inner.size and edges.size and (np.median(edges) - np.median(inner)) * side > 0.18 * w:
        return 'pmatrix'


def _equal_marks(pair):
    a, b = pair
    aligned = (
        abs(a[0] - b[0]) <= 0.56 * max(a[2], b[2])
        and min(a[2] / a[3], b[2] / b[3]) > 1.55
        and 0.5 < a[2] / b[2] < 2
        and abs(a[1] - b[1]) >= min(a[3], b[3])
    )
    return (_equal(pair) or aligned) and abs(_mid(pair[0])[1] - _mid(pair[1])[1]) < max(
        b[2] for b in pair
    ) * 1.5


def _row_check(core, row, terms, reader):
    """Use context only for visually related glyphs, never to add a cell."""
    if len(row) < 2 or any(c[3] or c[4] for c in row):
        return terms
    if all(t and t.isdigit() for t in terms):
        return terms
    boxes = [c[2] for c in row]
    crop = core.crop(
        (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[0] + b[2] for b in boxes),
            max(b[1] + b[3] for b in boxes),
        )
    )
    readings = _read_views(crop, reader, minimum=0.40)
    votes = Counter(
        s for s, score in readings if score >= 0.53 and len(s) == len(row) and s.isalnum() and s.isascii()
    )
    if not votes:
        return terms
    value, n = votes.most_common(1)[0]
    if n < 2:
        return terms
    for char, guess, box in zip(value, terms, boxes):
        if guess is None:
            # A short hooked 1 needs a matching row reading as well as a
            # single upper peak followed by one descending stem.
            x, y, w, h = box
            ink = np.asarray(_piece(core, box)) < 118
            bottom = np.nonzero(ink[2 * h // 3 :])[1]
            if (
                char != '1'
                or w >= h
                or not bottom.size
                or np.ptp(bottom) > 0.36 * w
                or np.median(bottom) < 0.6 * w
                or not ink[: h // 3, : w // 2].any()
            ):
                return terms
        elif char.lower() != guess.lower() and {char, guess} not in ({'6', 'b'}, {'0', 'O'}):
            return terms
        elif char != guess and {char, guess} != {'0', 'O'} and (n < 3 or min(p for _, p in readings) < 0.85):
            return terms
    return list(value)


def _dotted_row(core, body, env, reader):
    """Recover two dotted cells above a row of two lower-case letters."""
    if len(body) != 6:
        return
    h = core.height
    dots = [b for b in body if max(b[2:]) < 0.055 * h and b[1] < 0.24 * h]
    lower = [b for b in body if b[1] > 0.60 * h and b[3] > 0.20 * h]
    upper = [b for b in body if b not in dots + lower]
    if len(dots) != 2 or len(upper) != 2 or len(lower) != 2:
        return
    from .pen_expressions import _union

    letters = []
    for dot, stem, bottom in zip(dots, upper, lower):
        x, y, w, t = stem
        if (
            dot[1] + dot[3] >= y
            or y - dot[1] > 0.85 * t
            or y + t >= bottom[1]
            or abs(_mid(stem)[0] - _mid(bottom)[0]) > 0.19 * h
            or not x - 0.4 * t < _mid(dot)[0] < x + w + 0.2 * t
        ):
            return
        tokens = _read_views(_piece(core, _union((dot, stem))), reader, minimum=0.85)
        if len(tokens) != 3 or len({s for s, p in tokens}) != 1:
            return
        char = tokens[0][0]
        if char in ('1', 'i') and w < 0.22 * t:
            char = 'i'
        elif char != 'j' or not 0.26 * t < w < 0.8 * t:
            return
        letters.append(char)
    if 'j' not in letters or _mid(lower[1])[0] - _mid(lower[0])[0] < 0.35 * h:
        return
    tokens = _read_views(_piece(core, _union(lower)), reader, minimum=0.81)
    if len(tokens) != 3 or len({s for s, p in tokens}) != 1:
        return
    pair = tokens[0][0]
    if not re.fullmatch('[a-z]{2}', pair):
        return
    for char, b in zip(pair, lower):
        if glyph(core, b, reader) == char:
            continue
        if char != 'l' or b[2] > 0.38 * b[3]:
            return
        # Require a short, rising terminal for a cursive l.
        ink = np.asarray(_piece(core, b)) < 118
        if not ink[3 * b[3] // 4 :, 3 * b[2] // 4 :].any() or ink[: b[3] // 4, : b[2] // 4].any():
            return
    return _suggest(
        r'\begin{' + env + '}' + '&'.join(letters) + r'\\' + '&'.join(pair) + r'\end{' + env + '}',
        '上排按点和竖笔合并。请检查 i、j 和下排字母，尤其是 l 与 1。',
    )


def _grid(core, mask, boxes, reader):
    height = core.height
    sides = [b for b in boxes if b[3] > height * 0.73]
    if len(sides) != 2 or sides[1] != boxes[-1]:
        return
    left, right = sides
    env = _delimiter(mask, left, 1)
    if not env or env != _delimiter(mask, right, -1):
        return
    before = boxes[: boxes.index(left)]
    prefix = ''
    if before:
        if len(before) != 3 or not _equal_marks(before[1:]) or before[2][0] + before[2][2] >= left[0]:
            return
        name = glyph(core, before[0], reader)
        if not name or not name.isalpha():
            return
        prefix = name + '='
    body = boxes[len(before) + 1 : -1]
    if not 2 <= len(body) <= 26 or any(b[3] > 0.5 * height for b in body):
        return
    if not prefix and any(b[3] < 0.07 * height for b in body):
        dotted = _dotted_row(core, body, env, reader)
        if dotted:
            return dotted
    # Keep each component until it has a single role. A long fraction bar,
    # both of its arguments and a possible minus form just one cell.
    bars = [b for b in body if b[2] > 3 * b[3]]
    stems = [b for b in body if b not in bars]
    if not 2 <= len(stems) <= 16 or any(b[3] < 0.07 * height for b in stems):
        return
    cells = []
    for rule in sorted(bars, key=lambda b: -b[2]):
        if rule not in bars:
            continue
        x, y, w, h = rule
        above = []
        below = []
        for b in stems:
            a, c = _mid(b)
            if x - 0.1 * w < a < x + 1.1 * w and abs(c - y) < 1.25 * w:
                if b[1] + b[3] < y:
                    above.append(b)
                elif b[1] > y + h:
                    below.append(b)
                else:
                    return
        if not above and not below:
            continue
        if len(above) != 1 or len(below) != 1:
            return
        num, den = above[0], below[0]
        signs = [
            b
            for b in bars
            if b != rule
            and b[0] + b[2] < num[0]
            and b[0] + b[2] > x - 0.4 * w
            and num[1] <= _mid(b)[1] <= num[1] + num[3]
        ]
        if len(signs) > 1:
            return
        cells.append((*_mid(rule), num, den, bool(signs)))
        for b in signs + [rule]:
            bars.remove(b)
        stems.remove(num)
        stems.remove(den)
    for stem in stems:
        x, y, w, h = stem
        signs = [b for b in bars if x - h < b[0] + b[2] < x and y + 0.2 * h < _mid(b)[1] < y + 0.8 * h]
        if len(signs) > 1:
            return
        if signs:
            bars.remove(signs[0])
        cells.append((*_mid(stem), stem, None, bool(signs)))
    if bars or len(cells) > 12:
        return
    rows = []
    for cell in sorted(cells, key=lambda c: c[1]):
        if not rows or cell[1] - rows[-1][0][1] > 0.19 * height:
            rows.append([])
        rows[-1].append(cell)
    if not 2 <= len(rows) <= 4 or len({len(r) for r in rows}) != 1:
        return
    width = len(rows[0])
    if not 1 <= width <= 4:
        return
    for row in rows:
        row.sort(key=lambda c: c[0])
        if any(b[0] - a[0] < 0.18 * height for a, b in zip(row, row[1:])):
            return
    for col in zip(*rows):
        xs = [c[0] for c in col]
        if max(xs) - min(xs) > 0.24 * height:
            return
    parts = []
    for row in rows:
        terms = []
        for _, _, num, den, neg in row:
            value = glyph(core, num, reader)
            if not value and (neg or den):
                return
            if neg:
                value = '-' + value
            if den:
                bottom = glyph(core, den, reader)
                if not bottom or bottom == '0':
                    return
                value = r'\frac{' + value + '}{' + bottom + '}'
            terms.append(value)
        terms = _row_check(core, row, terms, reader)
        if not all(terms):
            return
        parts.append('&'.join(terms))
    content = r'\\'.join(parts)
    if width == 1 and not all(p.islower() for p in parts) and not all(p.isupper() for p in parts):
        # No adjacent cell to disambiguate e.g. 0/9 and 1/7 in a vector.
        return
    if 'O' in content:
        if re.search('[a-zA-NP-Z]', content) or not re.search('[1-9]', content):
            return
        content = content.replace('O', '0')
    return _suggest(
        prefix + r'\begin{' + env + '}' + content + r'\end{' + env + '}',
        f'按 {len(rows)} 行 {width} 列拆开识别。请核对括号、负号、分母及 0 与 O、1 与 I。',
    )


def _lines(core, mask, boxes, reader):
    bands = intervals(mask.any(axis=1), gap=14)
    if not 2 <= len(bands) <= 5 or len(boxes) > 55:
        return
    heights = [b - a for a, b in bands]
    if min(heights) < 40 or min(heights) < max(heights) * 0.6:
        return
    values = []
    for top, end in bands:
        ink = [b for b in boxes if b[1] >= top and b[1] + b[3] <= end]
        if len(ink) < 4 or len(ink) > 16:
            return
        line = tight_crop(core.crop((0, top, core.width, end)))
        if not line or line.width < 1.55 * line.height:
            return
        readings = _read_views(line, reader, minimum=0.76)
        if not readings:
            return
        # Reserve lower-case x for a one-variable arithmetic candidate.
        # Capitalisation is always explicitly checked by the writer.
        choices = {s.replace('X', 'x') for s, _ in readings}
        if len(choices) != 1:
            return
        value = choices.pop()
        term = r'-?[0-9x]+(?:[+-][0-9x]+)*'
        if (
            not re.fullmatch(term + '=' + term, value)
            or len(ink) != len(value) + 1
            or re.search('x[0-9x]', value)
        ):
            return
        for c in value:
            b = ink.pop(0)
            if c == '=':
                if not _equal([b, ink.pop(0)]):
                    return
            elif c == '-':
                if b[2] < 3 * b[3] or abs(_mid(b)[1] - (top + end) / 2) > 0.25 * line.height:
                    return
            elif b[3] < (0.36 if c == '+' else 0.56) * line.height:
                return
        values.append(value)
    if not any(c.isdigit() for c in ''.join(values)):
        return
    return _suggest(
        '\n'.join(values),
        f'按空白分出 {len(values)} 行。请逐行核对等号、正负号和 x 的大小写。采用后每行会单独保留。',
    )


def pen_layout(image, reader):
    if min(image.size) < 115 or max(image.size) > 1500:
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    if sum(gray.histogram()[210:]) < 0.80 * gray.width * gray.height:
        return
    core = tight_crop(gray)
    if not core or core.height < 160 or core.width < 130:
        return
    mask = (np.asarray(core) < 118).astype('uint8')
    if not 0.008 < mask.mean() < 0.14:
        return
    stats = cv2.connectedComponentsWithStats(mask, 8)[2][1:]
    boxes = sorted(tuple(map(int, p[:4])) for p in stats if p[4] >= 12)
    if not 4 <= len(boxes) <= 55:
        return
    if any(b[3] > 0.73 * core.height for b in boxes):
        return _grid(core, mask, boxes, reader)
    return _lines(core, mask, boxes, reader)
