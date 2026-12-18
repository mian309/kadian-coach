"""Local cross-checks for pen on ruled paper. Never infer missing arithmetic."""

import re

import cv2
import numpy as np

from .formula_pen import _equal_marks, _mid
from .ink_joined import _vote
from .pen_strokes import _review, _slice


def _raised(base, power):
    x, y, w, h = base
    a, t, u, v = power
    return (
        x + 0.70 * w < _mid(power)[0] < x + 3.4 * w
        and t + v * 0.5 < y + 0.32 * h
        and t + v < y + 0.54 * h
        and 0.25 * h < v < 1.25 * h
    )


def _slash_fraction(ink, ids, readings):
    b = ink.boxes
    match = next((m for s in readings if (m := re.fullmatch(r'([a-zA-Z])=(\d)/(\d)', s))), None)
    if not match or sum(s.endswith(match[0][1:]) for s in readings) < 2:
        return
    var, top, bot = match.groups()
    a, k, c = ids[-3:]
    if not (_mid(b[a])[1] < _mid(b[k])[1] < _mid(b[c])[1] and b[k][3] > 1.45 * max(b[a][3], b[c][3])):
        return
    # A slanted fraction bar's bounding rectangle also covers both digits.
    # Check only the connected stroke spanning the height of that rectangle.
    mask = _slice(ink, k)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype('uint8'), 8)
    spanning = [
        j
        for j, (_, _, w, h, _) in enumerate(stats[1:], 1)
        if h >= 0.92 * mask.shape[0] and w >= 0.75 * mask.shape[1]
    ]
    if len(spanning) != 1:
        return
    y, x = np.nonzero(labels == spanning[0])
    if len(x) < 10 or not np.std(x) or not np.std(y) or np.corrcoef(x, y)[0, 1] > -0.86:
        return
    before = [i for i in ids[:-3] if _mid(b[i])[1] > 0.34 * ink.core.height]
    if len(before) != 3 or any(b[i][2] < 2.4 * b[i][3] for i in before[1:]):
        return
    if (
        ink.words(*before).count(var + '=') >= 2
        and ink.symbol(a) == top
        and ink.symbol(c) == bot
        and ink.read(a, k, c) == top + '/' + bot
    ):
        return _review(
            [var + r'=\frac{' + top + '}{' + bot + '}'],
            '斜线把两个数字分开了。请检查分子、分母以及左侧字母。',
        )


def _factored(ink, ids, readings):
    b = ink.boxes
    left, power, *body = ids
    if not (_raised(b[left], b[power]) and min(b[body[0]][3], b[body[-1]][3]) > 0.62 * ink.core.height):
        return
    term = ink.read(*body)
    m = re.fullmatch(r'\(\d+([a-zA-Z])[-+]\d+\)', term)
    if not m or sum(s.endswith(term) for s in readings) < 2:
        return
    base = m[1]
    digit = ink.symbol(power)
    if not (
        digit
        and digit.isdigit()
        and ink.read(left, power) == base + digit
        and base + digit + term in readings
    ):
        return
    return _review([base + '^{' + digit + '}' + term], '横格线穿过了括号。请检查括号前的小数字是否为指数。')


def _binomial(ink, ids, readings):
    b = ink.boxes
    # Accept a second, clipped line only if all cross-checks on the first
    # line agree. The preview explicitly says which line was recovered.
    s = _vote(readings)
    m = re.fullmatch(r'([a-zA-Z])\(([a-zA-Z])\)=\2(\d)([+-])(\d)\2[°\d]?', s or '')
    if not m or not any(_equal_marks([b[i], b[j]]) for i, j in zip(ids, ids[1:])):
        return
    f, x, first, op, coeff = m.groups()
    h, w = ink.mask.shape
    bases = [
        i
        for i in ids
        if b[i][0] > 0.42 * w
        and 0.35 * h < _mid(b[i])[1] < 0.57 * h
        and 0.19 * h < b[i][3] < 0.31 * h
        and b[i][2] < 1.15 * b[i][3]
        and ink.symbol(i) == x.upper()
    ]
    high = [
        i
        for i in ids
        if b[i][1] < 0.27 * h
        and 0.18 * h < b[i][3] < 0.34 * h
        and b[i][0] > 0.50 * w
        and any(_raised(b[j], b[i]) for j in bases)
    ]
    if len(high) != 2 or len(bases) != 2 or not all(_raised(b[i], b[j]) for i, j in zip(bases, high)):
        return
    middle = [
        i
        for i in ids
        if _mid(b[high[0]])[0] < _mid(b[i])[0] < b[bases[1]][0]
        and _mid(b[i])[1] < 0.54 * h
        and b[i][2] < 2.6 * b[i][3]
    ]
    last = ink.symbol(high[1])
    if (
        middle
        and ink.read(*middle) == coeff
        and ink.symbol(high[0]) == first
        and last
        and last.isdigit()
        and ink.read(bases[1], high[1]) == x + last
        and s[-1] in (x, last, '°')
    ):
        return _review(
            [f + '(' + x + ')=' + x + '^{' + first + '}' + op + coeff + x + '^{' + last + '}'],
            '只读到最上面一行。请核对两个指数，下一行请单独框选。',
        )


def _two_powers(ink, ids, readings):
    # A superscript may disappear from one scale. Require the raised
    # strokes at BOTH positions, including their independently read values.
    b = ink.boxes
    if not any(_equal_marks([b[i], b[j]]) for i, j in zip(ids, ids[1:])):
        return
    for s in readings:
        m = re.fullmatch(r'(\d+)([a-z])(\d)([-+])(\d+)\2(\d)=(\d)', s)
        if not m:
            continue
        a, x, p, op, c, q, z = m.groups()
        last = next((j for j in reversed(ids) if b[j][3] > 0.22 * ink.core.height), None)
        if (
            last is None
            or sum(t in (s, a + x + p + op + c + x + '=' + z) for t in readings) < 2
            or ink.symbol(last) != z
        ):
            continue
        high = [
            i
            for i in ids
            if b[i][1] < 0.38 * ink.core.height
            and 0.22 * ink.core.height < b[i][3] < 0.42 * ink.core.height
            and 0.14 * ink.core.width < b[i][0] < 0.72 * ink.core.width
        ]
        if len(high) != 2 or [ink.symbol(i) for i in high] != [p, q]:
            continue
        if not all(
            any(
                0 < b[j][0] - b[i][0] < 0.16 * ink.core.width
                and _mid(b[i])[1] > _mid(b[j])[1] + 0.21 * ink.core.height
                and b[i][3] > 0.25 * ink.core.height
                for i in ids
            )
            for j in high
        ):
            continue
        return _review(
            [a + x + '^{' + p + '}' + op + c + x + '^{' + q + '}=' + z],
            '请核对两次出现的字母、各自的指数和等号右边的数。',
        )


def ruled(ink):
    h, w = ink.mask.shape
    ids = [
        j
        for j, (_, y, u, v) in enumerate(ink.boxes)
        if u * v > 0.0018 * w * h and y < 0.64 * h and v > 0.05 * h
    ]
    if not 6 <= len(ids) <= 22:
        return
    words = ink.words()
    if not words:
        return
    if any('/' in s for s in words):
        return _slash_fraction(ink, ids, words)
    if any('(' in s and ')' in s for s in words):
        if any('=' in s for s in words):
            return _binomial(ink, ids, words)
        return _factored(ink, ids, words)
    return _two_powers(ink, ids, words)


def separated_coordinate(ink):
    """Single-digit coordinates, including a label separated from the bracket."""
    b = ink.boxes
    h = ink.core.height
    if not 5 <= len(b) <= 8:
        return
    ids = [k for k, (_, _, _, v) in enumerate(b) if v > 0.06 * h]
    if len(ids) not in (5, 6, 7):
        return
    comma = b[ids[-3]]
    if not (
        comma[1] > 0.5 * h
        and comma[1] + comma[3] > 0.72 * h
        and comma[3] > 1.42 * comma[2]
        and b[ids[-1]][3] > 0.69 * h
        and b[ids[-1]][2] < 0.47 * h
    ):
        return
    raw = ink.read()
    m = re.fullmatch(r'([A-Z]?)\((-?)(\d),(\d)\)', raw)
    if not m:
        return
    label, sign, first, last = m.groups()
    if len(ids) != 5 + len(label) + len(sign) or b[ids[len(label)]][3] < 0.68 * h:
        return
    if sign and b[ids[-5]][2] < 2.8 * b[ids[-5]][3]:
        return
    if label and ink.symbol(ids[0]) != label:
        return
    if ink.symbol(ids[-4]) == first and ink.symbol(ids[-2]) == last:
        return _review([raw], '请对照坐标分隔符、负号和点的名称。')


def joined_coordinate(ink):
    b = ink.boxes
    h = ink.core.height
    if not 6 <= len(b) <= 12:
        return
    # Ignore specks and disconnected, low edge strokes outside both brackets.
    ids = [j for j, (x, y, w, v) in enumerate(b) if v > 0.08 * h and y < 0.8 * h]
    if len(ids) < 5 or b[ids[0]][3] <= 0.6 * h or b[ids[-1]][3] < 0.72 * h:
        return
    commas = [
        k
        for k, i in enumerate(ids)
        if 0.14 * h < b[i][3] < 0.36 * h
        and b[i][3] > 1.75 * b[i][2]
        and b[i][1] > 0.52 * h
        and b[i][1] + b[i][3] > 0.71 * h
    ]
    if len(commas) != 1:
        return
    k = commas[0]
    left = ids[0]
    if k == 2 and b[left][2] < 0.73 * b[left][3] and b[ids[1]][0] < b[left][0] + b[left][2]:
        a = _vote(ink.lean(ids[1]), 3)
        c = ink.read(*ids[k + 1 : -1])
        if (
            a
            and re.fullmatch(r'\d', a)
            and re.fullmatch(r'\d{1,2}', c)
            and '(' + a + c + ')' in ink.words()
            and ink.words().count('(' + c + ')') >= 2
        ):
            return _review(
                ['(' + a + ',' + c + ')'], '左括号与数字粘连。请确认下方短笔是逗号，并对照两边的数。'
            )
    if b[left][2] < 0.93 * b[left][3] or k not in (1, 2):
        return
    # A label touching the opening parenthesis can swallow a vertical stroke.
    # Require a second view in which both coordinates are actually present.
    views = ink.lean(*ids, angles=(-28, -20, -15, -10, -5, 0, 5, 10, 15, 20, 28))
    pair = next((m for s in views if (m := re.fullmatch(r'([A-Z])\((\d),(\d)\)', s))), None)
    if not pair:
        return
    name, a, c = pair.groups()
    alternatives = {s[-2] for s in ink.words() + views if re.fullmatch(name + r'\([UIl]?,\d\)', s)}
    if alternatives and c not in alternatives and b[ids[-1]][2] < 0.48 * b[ids[-1]][3]:
        return _review(
            (name + '(' + a + ',' + d + ')' for d in [c, *sorted(alternatives)]),
            '字母与括号连在了一起。末位在不同倾角下读法不同，请对照原稿。',
        )
