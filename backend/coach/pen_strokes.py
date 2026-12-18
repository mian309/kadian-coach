"""Review sparse pen marks using their geometry, never the requested answer."""

import re
from itertools import product

import numpy as np

from .formula_handwriting import _read_views, _suggest
from .formula_pen import _equal_marks, _mid
from .ink_joined import _vote


def _review(values, prompt):
    choices = list(dict.fromkeys(values))
    if len(choices) == 1:
        return _suggest(choices[0], prompt)
    if 1 < len(choices) <= 4:
        return dict(kind='handwriting', choices=choices, prompt=prompt)


def _slice(ink, k):
    x, y, w, h = ink.boxes[k]
    return ink.mask[y : y + h, x : x + w]


def _read_box(ink, bounds):
    views = _read_views(ink.core.crop(bounds), ink.reader, minimum=0.65)
    return _vote([s for s, _ in views], 3) or ''


def _wave(mask):
    """Rising and falling strokes. A plain overline must not become a tilde."""
    h, w = mask.shape
    if not 2.0 < w / h < 7 or h < 10:
        return False
    y = np.array([np.median(np.nonzero(t)[0]) for t in np.array_split(mask, 7, axis=1) if t.any()])
    return (
        len(y) == 7
        and np.ptp(y) > 0.40 * h
        and (np.diff(y) > 0.08 * h).any()
        and (np.diff(y) < -0.08 * h).any()
    )


def _accent(ink):
    b = ink.boxes
    if len(b) != 2:
        return
    body, top = sorted(range(2), key=lambda k: -b[k][3])
    x, y, w, h = b[body]
    a, t, u, v = b[top]
    if not (
        h > 60
        and t + v < y
        and y - t < 0.75 * h
        and 0.3 * w < u < 0.95 * w
        and x < a + u / 2 < x + w
        and _wave(_slice(ink, top))
    ):
        return
    part = _slice(ink, body)
    foot = np.nonzero(part[-h // 8 :])[1]
    if not (
        foot.size
        and 0.25 * w < np.median(foot) < 0.8 * w
        and part[: h // 3, : w // 3].any()
        and part[: h // 3, -w // 3 :].any()
    ):
        return
    letters = ink.lean(body)
    if sum(s in ('U', 'V', 'u', 'v') for s in letters) >= 2 or ink.symbol(body) in ('u', 'v', 'U', 'V'):
        return _review(
            (r'\tilde{' + s + '}' for s in 'vuVU'), '波浪线在字母上方。请看底部转弯和大小写，区分 v 与 u。'
        )


def _root(ink, i):
    """Return the radicand options and the next unconsumed mark."""
    b = ink.boxes
    index = ''
    # A small degree sits over the left hook. Do not silently drop it.
    if i + 2 < len(b) and b[i][3] < 0.58 * b[i + 1][3]:
        a, t, u, v = b[i]
        x, y, w, h = b[i + 1]
        if not (
            x - 0.48 * w < a < x + 0.16 * w
            and a + u < x + 0.36 * w
            and y - 0.1 * h < t + v / 2 < y + 0.54 * h
            and u < 0.4 * w
        ):
            return
        d = ink.symbol(i)
        if not d or d not in '23456789':
            return
        index = '[' + d + ']'
        i += 1
    if i + 1 >= len(b):
        return
    x, y, w, h = b[i]
    a, t, u, v = b[i + 1]
    if not (
        0.68 < w / h < 2.9
        and h > 0.42 * ink.core.height
        and x + 0.28 * w <= a
        and a + u <= x + 1.05 * w
        and y + 0.19 * h < t
        and t + v < y + 1.13 * h
        and 0.23 * h < v < 0.84 * h
        and 0.08 * w < u < 0.68 * w
    ):
        return
    mark = _slice(ink, i)
    # A descending hook, deep cusp and roof extending across the argument.
    roof = mark[: round(h * 0.32), round(0.36 * w) :]
    if not (
        roof.any(axis=0).mean() > 0.84
        and mark[int(0.32 * h) : int(0.84 * h), : w // 8].any()
        and mark[-h // 9 :, : int(0.36 * w)].any()
        and mark[: h // 3, w // 8 : w // 2].any()
    ):
        return
    glyph = ink.symbol(i + 1)
    if not glyph:
        return
    choices = [glyph]
    if glyph.isdigit():
        # Re-read under the roof to include a detached digit cap touching the radical.
        full = _read_box(ink, (max(x, a - w // 22), y + round(0.30 * h), x + w, t + v))
        if full and len(full) == 1 and full.isdigit() and full != glyph:
            return
    elif glyph == 'G':
        part = _slice(ink, i + 1)
        # The lower hook crosses the baseline, unlike the bar on a printed G.
        if (
            part[-v // 5 :, -u // 3 :].any()
            and not part[v // 3 : v // 2, -u // 3 :].any()
            and part[: v // 4, -u // 2 :].any()
        ):
            choices.append('6')
    elif glyph.isupper():
        local = ink.words(i, i + 1)
        if sum(glyph.lower() in s for s in local) >= 2:
            choices = [glyph.lower()]
        else:
            choices.append(glyph.lower())
    return [r'\sqrt' + index + '{' + c + '}' for c in choices], i + 2


def _radicals(ink):
    b = ink.boxes
    n = len(b)
    # Filter before any glyph recognition. Also prevents scanning mathematical pages.
    if not 2 <= n <= 16 or not any(
        0.68 < w / h < 2.9 and h > 0.42 * ink.core.height and a >= x + 0.28 * w and a + u <= x + 1.05 * w
        for (x, _, w, h), (a, _, u, _) in zip(b, b[1:])
    ):
        return
    i = 0
    terms = []
    if n >= 5 and _equal_marks(b[1:3]):
        lhs = ink.read(0, 1, 2)
        if not re.fullmatch(r'[A-Za-z]=', lhs) or (ink.symbol(0) or '').lower() != lhs[0].lower():
            return
        terms.append([lhs])
        i = 3
    roots = 0
    while i < n:
        found = _root(ink, i)
        if found:
            values, i = found
            roots += 1
            terms.append(values)
        else:
            if i and terms[-1] != [',']:
                return
            digit = ink.symbol(i)
            if not digit or not digit.isdigit():
                return
            terms.append([digit])
            i += 1
        if i == n:
            break
        _, y, w, h = b[i]
        if i + 1 == n:
            return
        if y > 0.62 * ink.core.height and h < 0.28 * ink.core.height and w < 0.11 * ink.core.height:
            terms.append([','])
        elif 0.35 < w / h < 2 and h > 0.24 * ink.core.height and '+' in ink.words(i):
            terms.append(['+'])
        else:
            return
        i += 1
    if roots:
        return _review(
            (''.join(row) for row in product(*terms)),
            '请核对根号左上角的次数、横线覆盖范围、根号内的字母或数字，以及各项之间的符号。',
        )


def _stem(box, height):
    return box[3] > 0.53 * height and box[2] < 0.21 * box[3]


def _split_last(ink, i):
    """A digit touches the closing bar. Require a continuous right stem and a low bridge."""
    x, y, w, h = ink.boxes[i]
    if not (0.34 < w / h < 1.24 and h > 0.66 * ink.core.height):
        return
    part = _slice(ink, i)
    stem = part[:, -max(1, w // 7) :]
    if stem.any(axis=1).mean() < 0.89:
        return
    cut = round(0.84 * w)
    bridge = np.flatnonzero(part[:, cut])
    if not (bridge.size and bridge.min() > 0.65 * h and np.ptp(bridge) < 0.17 * h):
        return
    ys = np.flatnonzero(part[:, :cut].any(axis=1))
    if not ys.size or np.ptp(ys) < 0.4 * h:
        return
    digit = _read_box(ink, (x, y + int(ys.min()), x + cut, y + int(ys.max()) + 1))
    if re.fullmatch(r'\d', digit):
        return digit


def _absolute(ink):
    b = ink.boxes
    height = ink.core.height
    if not 2 <= len(b) <= 15 or not _stem(b[0], height):
        return
    i = 0
    out = ''
    joined = False
    while i < len(b):
        if not _stem(b[i], height) or i + 1 >= len(b):
            return
        i += 1
        x, y, w, h = b[i]
        sign = ''
        if w > 2.2 * h and 0.23 * height < y < 0.71 * height:
            sign = '-'
            i += 1
            if i == len(b):
                return
        if i + 1 < len(b) and _stem(b[i + 1], height):
            value = _vote(ink.words(i))
            if (
                not value
                or not re.fullmatch(r'\d', value)
                or b[i][3] > min(b[i - 1][3] if not sign else b[i - 2][3], b[i + 1][3])
            ):
                return
            i += 2
        else:
            value = _split_last(ink, i)
            if not value:
                return
            i += 1
            joined = True
        out += '|' + sign + value + '|'
        if i == len(b):
            break
        x, y, w, h = b[i]
        if i + 1 == len(b) or not 0.44 < w / h < 1.75 or not 0.26 * height < y + h / 2 < 0.74 * height:
            return
        op = _vote(ink.words(i))
        if op not in ('+', '<', '>'):
            part = _slice(ink, i)
            ends = np.nonzero(np.vstack((part[: h // 6], part[-h // 6 :])))[1]
            mid = np.nonzero(part[h * 2 // 5 : h * 3 // 5])[1]
            if not (ends.size and mid.size and abs(np.median(ends) - np.median(mid)) > 0.43 * w):
                return
            op = '<' if np.median(ends) > np.median(mid) else '>'
            if sum(op in s for s in ink.words()) < 2:
                return
        out += op
        i += 1
    if joined:
        return _suggest(out, '末尾的竖线与数字粘连。请核对每一对绝对值线、负号以及中间的 1。')


def small_power(ink):
    b = ink.boxes
    if len(b) not in (2, 3):
        return
    x, y, w, h = b[0]
    tops = b[1:]
    if not (
        h > 0.42 * ink.core.height
        and min(a[0] for a in tops) > x + 0.75 * w
        and max(a[1] + a[3] for a in tops) < y - 0.05 * h
        and max(a[3] for a in tops) < 0.82 * h
        and max(a[3] for a in tops) > 0.24 * h
    ):
        return
    base = ink.symbol(0)
    d = ink.symbol(*range(1, len(b)))
    if base and base.isalpha() and d and d.isdigit():
        return _review(
            [c + '^{' + d + '}' for c in (base.lower(), base.upper())],
            '底字和右上角分开读了。请放大原图，确认字母大小写和指数。',
        )


def _slashed(ink):
    if len(ink.boxes) == 2:
        body, hat = sorted(ink.boxes, key=lambda b: -b[3])
        x, y, w, h = body
        a, t, u, v = hat
        if not (
            t + v < y
            and x + 0.25 * w < a + u / 2 < x + 0.75 * w
            and 0.25 * w < u < 0.85 * w
            and 0.09 * h < v < 0.39 * h
        ):
            return
        ys, xs = np.nonzero(ink.mask[t : t + v, a : a + u])
        if not (
            len(xs)
            and (xs[ys > v * 0.76] < 0.22 * u).any()
            and (xs[ys > v * 0.76] > 0.78 * u).any()
            and np.all((xs[ys < v * 0.16] > 0.26 * u) & (xs[ys < v * 0.16] < 0.74 * u))
        ):
            return
        sub = type(ink)(ink.core.crop((x, y, x + w, y + h)), [(0, 0, w, h)], ink.reader)
        if item := _slashed(sub):
            return _review(
                [r'\hat{' + c + '}' for c in item['choices']],
                '上方看到了独立的尖帽。请检查底下的字符。若还有等式右边，请重新框选完整一行。',
            )
        return
    if len(ink.boxes) != 1:
        return
    mask = _slice(ink, 0)
    h, w = mask.shape
    if not (150 <= h <= 385 and 0.75 < w / h < 1.25 and 0.018 < mask.mean() < 0.15):
        return
    # Check a diagonal through the centre, distinct from the two curved sides.
    ys, xs = np.nonzero(mask[round(0.25 * h) : round(0.76 * h), round(0.29 * w) : round(0.76 * w)])
    if (
        xs.size < 0.45 * w
        or np.ptp(xs) < 0.32 * w
        or np.ptp(ys) < 0.16 * h
        or np.std(xs) < 1
        or np.std(ys) < 1
        or np.corrcoef(xs, ys)[0, 1] > -0.90
    ):
        return
    if (
        mask[: h // 6].any(axis=0).sum() > 0.34 * w
        and mask[-h // 6 :].any(axis=0).sum() > 0.34 * w
        and mask[:, -w // 8 :].any(axis=1).sum() > 0.38 * h
        and ink.read() in ('O', '0', 'θ', '∅')
    ):
        return _review(
            [r'\varnothing', r'\theta', r'\phi', '0'],
            '只读到带斜划的圆形。若原稿还有上方的尖帽或等号右侧，请把取景框向上、向右扩大后重新识别。也可选字符后手动补写。',
        )


def _chalk_fraction(ink):
    b = ink.boxes
    if len(b) != 8 or not _equal_marks(b[1:3]) or b[0][3] < 0.48 * ink.core.height:
        return
    x, y, w, h = b[3]
    if not (
        w > 4 * h
        and b[5][1] + b[5][3] <= y
        and all(y + h <= b[i][1] and x < _mid(b[i])[0] < x + w for i in (4, 6, 7))
        and b[6][1] < min(b[4][1], b[7][1])
        and b[6][2] < 0.15 * w
        and x < _mid(b[5])[0] < x + w
    ):
        return
    var = ink.read(0)
    den = ink.read(4, 6, 7)
    num = ink.read(3, 5)
    if (
        var in ('μ', 'λ', 'σ', 'π', 'γ')
        and ink.read(0, 1, 2) == var + '='
        and re.fullmatch(r"\d'\d", den)
        and ink.symbol(4) == den[0]
        and ink.symbol(7) == den[-1]
        and num.isdigit()
        and num in ink.lean(5)
    ):
        return _suggest(
            '\\'
            + {'μ': 'mu', 'λ': 'lambda', 'σ': 'sigma', 'π': 'pi', 'γ': 'gamma'}[var]
            + r'=\frac{'
            + num
            + '}{'
            + den
            + '}',
            '请核对分子和分母。分母中间的小撇保留原样，注意它是否表示小数点。',
        )


def _dots(ink):
    """Centre dots can disappear entirely from a word transcription."""
    b = ink.boxes
    if len(b) != 11 or max(max(b[i][2:]) for i in (1, 9)) > 0.09 * ink.core.height:
        return
    if (
        not all(0.17 * ink.core.height < _mid(b[i])[1] < 0.7 * ink.core.height for i in (1, 9))
        or abs(b[1][1] - b[9][1]) > 0.16 * ink.core.height
        or not (b[0][0] + b[0][2] < b[1][0] < b[2][0] and b[8][0] + b[8][2] < b[9][0] < b[10][0])
    ):
        return
    op = ink.read(6)
    left = ink.read(2, 3, 4, 5)
    right = ink.read(7, 8)
    a, c = ink.symbol(0), ink.symbol(10)
    if not (
        op in ('≠', '=')
        and a
        and c
        and re.fullmatch(r'\([a-zA-Z]{2}\)', left)
        and re.fullmatch('[a-zA-Z]{2}', right)
        and ink.symbol(4) == left[2]
        and ink.symbol(8) == right[1]
    ):
        return
    if sum(s.replace('.', '').replace('·', '') == a + left + op + right + c for s in ink.words()) >= 2:
        return _suggest(
            a + r'\cdot' + left + (r'\ne ' if op == '≠' else '=') + right + r'\cdot ' + c,
            '两处居中小点按乘号显示。请核对括号与等号上的斜线。',
        )


def _accented_set(ink):
    b = ink.boxes
    if not (
        len(b) == 9
        and b[1][1] + b[1][3] < b[0][1]
        and b[1][2] > 2.6 * b[1][3]
        and b[1][0] < _mid(b[0])[0] < _mid(b[1])[0]
        and b[2][0] > _mid(b[0])[0]
        and b[5][1] > b[4][1] + 0.18 * b[4][3]
        and b[5][3] < 0.78 * b[4][3]
    ):
        return
    # A rounded E and an accent straddling the gap both need human confirmation.
    sym, op, base, sub, last = (
        ink.symbol(0),
        ink.symbol(2),
        ink.symbol(3, 4),
        ink.symbol(5),
        ink.symbol(6, 7, 8),
    )
    if not (
        sym
        and sym.isalpha()
        and op == 'E'
        and base
        and sub
        and last
        and ink.read() == sym + op + base + sub + last
    ):
        return
    bracket = _slice(ink, 2)
    if not (
        bracket[: bracket.shape[0] // 5, : bracket.shape[1] // 5].mean() < 0.065
        and bracket[:, : bracket.shape[1] // 4].any(axis=1).mean() > 0.42
    ):
        return
    return _review(
        (
            mark + '{' + sym + '}' + relation + base + '_{' + sub + '}' + last
            for mark in (r'\overline', r'\tilde')
            for relation in (r'\in ', 'E')
        ),
        '横线跨过相邻字符。请区分上划线和波浪线，确认弧形笔画是属于号还是 E，并核对下标。',
    )


def _differentials(ink):
    b = ink.boxes
    if not (
        len(b) == 12
        and b[1][1] > _mid(b[0])[1]
        and b[1][3] < 0.64 * b[0][3]
        and b[4][2] > 3 * b[4][3]
        and b[5][2] > 2 * b[5][3]
        and b[5][1] > b[4][1] + b[4][3]
        and abs(b[4][0] - b[5][0]) < 0.28 * b[4][2]
        and b[7][3] > b[8][3] * 1.5
        and b[9][3] > b[8][3] * 1.5
    ):
        return
    head = ink.read(0, 1)
    lhs, rhs = ink.read(2, 3), ink.read(10, 11)
    name = ink.symbol(6)
    if not (
        re.fullmatch('[A-Za-z]{2}', head)
        and ink.symbol(0) == head[0]
        and ink.symbol(1) == head[1].upper()
        and ink.symbol(2) == ink.symbol(10) == 'd'
        and {lhs, rhs} == {'d2', 'dz'}
        and name
        and name.isalpha()
        and ink.symbol(8) == '2'
        and ink.lean(6, 7, 8, 9).count(name + '(2)') >= 2
    ):
        return
    return _review(
        (
            head[0] + '_{' + s + '}' + d + '=' + name + '(' + d[-1] + ')' + rhs
            for s in dict.fromkeys((head[1], head[1].upper()))
            for d in ('dz', 'd2')
        ),
        '几处 z 的笔迹很像 2。请逐个确认微分符号、括号中的变量与下标大小写。',
    )


def _open_cross(ink):
    b = ink.boxes
    if not (
        len(b) == 11
        and b[3][3] > b[4][3] * 2
        and b[10][3] > b[9][3] * 2
        and 0 < b[5][0] - b[4][0] - b[4][2] < 0.35 * b[4][3]
        and b[8][3] > max(b[7][3], b[9][3]) * 1.3
    ):
        return
    head = ink.read(0, 1, 2, 3)
    tail = ink.read(7, 8, 9)
    if not (
        re.fullmatch(r'[A-Za-z]>>\(', head)
        and head[0] == ink.symbol(0)
        and re.fullmatch('[A-Za-z]/[0-9]', tail)
        and ink.symbol(7) == tail[0]
        and ink.symbol(9) == tail[-1]
        and '+' in ink.words(6)
        and sum(s.startswith(head) and s.endswith(')') and '+' in s for s in ink.words()) >= 2
    ):
        return
    for i, direction in ((4, 1), (5, -1)):
        part = _slice(ink, i)
        h, w = part.shape
        ends = np.nonzero(np.vstack([part[: h // 5], part[-h // 5 :]]))[1]
        bend = np.nonzero(part[h // 5 : 4 * h // 5])[1]
        if not (
            ends.size
            and bend.size
            and np.percentile(bend * direction, 90) - direction * np.median(ends) > 0.26 * w
        ):
            return
    return _review(
        (head + c + '+' + tail + ')' for c in ('x', 'X')),
        '括号内的两笔相向但未相交，请确认是否为 x。还要核对两个大于号及斜分数。',
    )


def _quotient(ink):
    b = ink.boxes
    if not (
        len(b) == 17
        and _equal_marks(b[14:16])
        and b[13][1] + b[13][3] < b[14][1]
        and _wave(_slice(ink, 13))
        and b[7][3] > 0.8 * ink.core.height
    ):
        return
    # The diagonal separates two groups. Compare the variable names independently.
    diagonal = _slice(ink, 7)
    h, w = diagonal.shape
    if not (diagonal[: h // 6, -w // 4 :].any() and diagonal[-h // 6 :, : w // 4].any()):
        return
    left = ink.symbol(0)
    right = ink.symbol(16)
    pair = ink.read(8, 9, 10, 11, 12)
    if not (
        left
        and right
        and re.fullmatch(r'\([A-Za-z],[A-Za-z]\)', pair)
        and ink.symbol(2) == ink.symbol(9)
        and (ink.symbol(2) or '').lower() == pair[1].lower()
        and ink.symbol(4) == ink.symbol(11) == pair[3]
    ):
        return
    num = left + '[' + pair[1:4] + ']'
    if num in ink.words(*range(7)):
        return _suggest(
            num + '/' + pair + r'\cong ' + right,
            '请核对两组括号、逗号、斜线，以及等号上方的波浪线是否表示同构。',
        )


def _tuple(ink):
    """A real comma below the centre line distinguishes a pair from a decimal."""
    if not 5 <= len(ink.boxes) <= 12:
        return
    height = ink.core.height
    ids = [j for j, b in enumerate(ink.boxes) if b[3] > 0.058 * height]
    if len(ids) >= 6:
        # A short mark below and to the right of the closing parenthesis.
        a, t, w, h = ink.boxes[ids[-2]]
        x, y, u, v = ink.boxes[ids[-1]]
        if (
            h > 0.67 * height
            and w < 0.38 * h
            and y >= t + h
            and x > a + 0.65 * w
            and u < v * 1.5
            and v < 0.23 * height
        ):
            ids.pop()
    if not 5 <= len(ids) <= 9:
        return
    b = [ink.boxes[j] for j in ids]
    if not (
        b[0][3] > 0.45 * height
        and b[-1][3] > 0.45 * height
        and b[-1][2] < 0.55 * b[-1][3]
        and b[0][2] < 0.6 * b[0][3]
    ):
        return
    commas = [
        j
        for j, (x, y, w, h) in enumerate(b[1:-1], 1)
        if h < 0.36 * height and h > 1.32 * w and y + h > 0.69 * height and _mid(b[0])[0] < x < _mid(b[-1])[0]
    ]
    if len(commas) != 1:
        return
    k = commas[0]
    if not (2 <= k < len(b) - 2):
        return
    words = ink.words(*ids)
    full = _vote(words)
    if not full or not re.fullmatch(r'\(-?\d{1,2},-?\d{1,2}\)', full):
        full = _vote(ink.lean(*ids), 3)
    match = re.fullmatch(r'\((-?\d{1,2}),(-?\d{1,2})\)', full or '')
    if not match:
        return
    a, c = match.groups()
    right = ink.read(*ids[k + 1 : -1])
    if not right:
        right = _vote(ink.lean(*ids[k + 1 : -1]), 3)
    if right != c or (a.startswith('-') and b[1][2] < 2 * b[1][3]):
        return
    if not (
        a in ink.read(*ids[1:k])
        or any(a in word for word in [*ink.words(), *words])
        and (words.count(full) >= 2 or ink.lean(*ids).count(full) >= 3)
    ):
        return
    return _suggest(full, '请核对圆括号、逗号和两侧数字。小数点与坐标分隔符容易混淆。')


def board_arithmetic(ink):
    b = ink.boxes
    n = len(b)
    # Keep a blank left side blank, even when the right side can be evaluated.
    if 5 <= n <= 9 and _equal_marks(b[:2]):
        tokens = []
        for i in range(2, n):
            if b[i][2] > 2.7 * b[i][3] and 0.26 * ink.core.height < _mid(b[i])[1] < 0.84 * ink.core.height:
                tokens.append('-')
            elif (value := ink.symbol(i)) and value.isdigit():
                tokens.append(value)
            else:
                return
        term = ''.join(tokens)
        if re.fullmatch(r'[0-9]+-[0-9]+', term) and ink.read() == '=' + term:
            return _suggest('=' + term, '等号左侧没有读到内容，请确认这是一行续算。')
    if (
        7 <= n <= 8
        and _equal_marks(b[3:5])
        and max(max(box[2:]) for box in b[5:]) < 0.24 * ink.core.height
        and all(box[0] > b[4][0] + b[4][2] for box in b[5:])
    ):
        term = ink.read(0, 1, 2)
        if re.fullmatch(r'[a-zA-Z][+-][0-9]', term) and ink.read() == term + '=...':
            return _suggest(term + r'=\ldots', '等号后是省略号，未补入任何计算结果。')


def _long_roof(ink, i, j):
    """Require an actual hook and ink above the enclosed terms."""
    x, y, w, h = ink.boxes[i]
    a, t, u, v = ink.boxes[j]
    if not (
        0.4 < w / h < 3
        and h > 0.40 * ink.core.height
        and a + u <= x + 1.42 * w
        and a > x + 0.14 * w
        and t > y + 0.14 * h
    ):
        return False
    part = _slice(ink, i)
    return (
        part[-h // 6 :, : w // 2].any()
        and part[: h // 3, w // 3 :].any(axis=0).mean() > 0.53
        and part[h // 3 :, : w // 6].any()
    )


def _grouped_root(ink):
    b = ink.boxes
    n = len(b)
    if n == 9 and _long_roof(ink, 0, 7) and b[5][1] + b[5][3] < _mid(b[4])[1] and b[6][3] < 0.74 * b[4][3]:
        name = ink.read(1, 2)
        arg = ink.read(*range(3, 9))
        if (
            name == 'tr'
            and re.fullmatch(r'\([A-Z]T[A-Z]\)', arg)
            and ink.read(5, 6) == 'T'
            and ink.symbol(4) == arg[1]
            and ink.symbol(7) == arg[3]
            and any(name + arg in v for v in ink.words())
        ):
            return _review(
                (r'\sqrt{tr(' + arg[1] + s + arg[3] + ')}' for s in (r'^{\top}', '^{T}')),
                '横线覆盖迹运算，右上角的 T 可能表示转置。请核对根号范围和括号。',
            )
    if n == 11 and _long_roof(ink, 2, 10) and all(max(b[k][2:]) < 0.06 * b[2][3] for k in (4, 7, 9)):
        value = ink.read(*range(3, 11))
        var = _vote(ink.lean(0))
        if (
            var
            and re.fullmatch('[a-zA-Z]', var)
            and var in ink.words(0)
            and re.fullmatch(r'\d(?:\.[a-zA-Z]){3}', value)
            and ink.symbol(3) == value[0]
            and ink.symbol(8) == value[4]
            and ink.symbol(10) == value[6]
            and '√' in ''.join(ink.words())
        ):
            body = r'\sqrt{' + value.replace('.', r'\cdot ') + '}'
            return _review(
                (var + op + body for op in (r'\approx', '=')),
                '根号内有多个小圆点。请确认它们表示乘法，并检查左边的关系符号。',
            )
    if n == 14 and _long_roof(ink, 2, 3) and b[7][1] + b[7][3] < b[8][1] and b[8][0] < b[7][0] + b[7][2]:
        left = ink.read(*range(7))
        right = ink.read(*range(9, n))
        if (
            re.fullmatch(r'\d\(√\d[-+]\d\)', left)
            and re.fullmatch(r'\d\.\d+', right)
            and ink.symbol(0) == left[0]
            and ink.symbol(3) == left[3]
            and ink.symbol(5) == left[5]
            and any('=' + right in v for v in ink.words())
        ):
            term = left.replace('√' + left[3], r'\sqrt{' + left[3] + '}')
            return _review(
                (term + op + right for op in (r'\approx ', '=')),
                '请检查是约等于还是等于，特别注意根号是否只盖住第一个数。',
            )
    if n == 12 and _long_roof(ink, 5, 7) and _equal_marks(b[1:3]) and b[6][2] > 2.4 * b[6][3]:
        arg = _vote(ink.words(*range(3, 9)))
        symbol = ink.symbol(0)
        if (
            arg
            and re.fullmatch(r'[A-Z]\(√-[a-z]\)', arg)
            and symbol
            and symbol.isalpha()
            and ink.symbol(3) == arg[0]
            and ink.symbol(7) == ink.symbol(9) == arg[4]
            and _vote(ink.words(6, 7)) == arg[3:5]
        ):
            number = _vote(ink.words(11))
            if number and number.isdigit() and ink.read().endswith(')' + arg[4] + '>' + number):
                return _suggest(
                    symbol + '=' + arg[0] + r'(\sqrt{-' + arg[4] + '})' + arg[4] + '>' + number,
                    '请核对负号在根号内，以及括号后的附加条件。',
                )
    if n == 15 and _long_roof(ink, 6, 7) and _equal_marks(b[8:10]):
        name = ink.read(*range(6))
        number = ink.symbol(7)
        if name in ('sin', 'cos', 'tan', 'arcsin', 'arccos', 'arctan') and number and number.isdigit():
            prefix = name + '√' + number + '='
            for full in ink.words():
                value = full[len(prefix) :]
                if (
                    full.startswith(prefix)
                    and re.fullmatch(r'\d+\.\d°', value)
                    and value in ink.lean(*range(10, n))
                    and b[-1][1] + b[-1][3] < b[-2][1]
                ):
                    return _suggest(
                        name + r'\sqrt{' + number + '}=' + value[:-1] + r'^{\circ}',
                        '请核对函数名、根号内数字、小数点和右上角的角度符号。',
                    )


def _hat(ink):
    b = ink.boxes
    if not (
        len(b) == 6
        and b[1][1] + b[1][3] < b[0][1]
        and b[0][0] < _mid(b[1])[0] < b[2][0]
        and b[1][3] < 0.42 * b[0][3]
        and b[2][3] > 0.6 * ink.core.height
        and b[-1][3] > 0.6 * ink.core.height
    ):
        return
    mark = _slice(ink, 1)
    h, w = mark.shape
    if not (
        mark[: h // 4, w // 4 : w * 3 // 4].any()
        and mark[-h // 3 :, : w // 4].any()
        and mark[-h // 3 :, -w // 4 :].any()
    ):
        return
    sym = ink.symbol(0)
    if not sym or not sym.isalpha():
        return
    for s in ink.words():
        if re.fullmatch(sym + r'\([a-zA-Z]\)', s) and ink.symbol(0, 1) == sym:
            return _suggest(r'\hat{' + sym + '}' + s[1:], '请确认尖角标记的位置和括号内的字母。')


def pen_marks(ink):
    return (
        _accent(ink)
        or _slashed(ink)
        or _chalk_fraction(ink)
        or _dots(ink)
        or _accented_set(ink)
        or _differentials(ink)
        or _open_cross(ink)
        or _quotient(ink)
        or _radicals(ink)
        or _absolute(ink)
        or _tuple(ink)
        or _grouped_root(ink)
        or _hat(ink)
    )
