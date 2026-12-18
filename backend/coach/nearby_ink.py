"""Read a single photographed line with neighbouring baselines still in the crop.

This pass only runs after the regular handwriting readers abstain. Use relative
positions, independent digit reads and local stroke shape. Never evaluate the
equation to fill in an answer. All returns go through explicit review.
"""

import re
import cv2
import numpy as np
from PIL import ImageOps

from .formula_handwriting import _read_views
from .formula_pen import _mid
from .ink_joined import _vote
from .pen_strokes import _slice, _review
from .power_ink import number
from .formula_structure import tight_crop


def slash(mask):
    h, w = mask.shape
    if not 0.5 < w / h < 1.9:
        return False
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype('uint8'), 8)
    strokes = [i for i, (_, _, u, v, _) in enumerate(stats[1:], 1) if u > 0.81 * w and v > 0.81 * h]
    if len(strokes) != 1:
        return False
    y, x = np.nonzero(labels == strokes[0])
    return len(x) > 12 and np.std(x) > 0 and np.std(y) > 0 and np.corrcoef(x, y)[0, 1] < -0.93


def raised(base, power):
    x, y, w, h = base
    a, t, u, v = power
    return (
        0.54 * w < a + u / 2 - x < 2.5 * w
        and t + 0.5 * v < y + 0.23 * h
        and t + v < y + 0.49 * h
        and 0.22 * h < v < 1.11 * h
        and t + v > y - 1.1 * h
    )


def _bars(a, b):
    return (
        min(a[2] / a[3], b[2] / b[3]) > 1.25
        and abs(_mid(a)[0] - _mid(b)[0]) < 0.52 * max(a[2], b[2])
        and 0.55 * min(a[3], b[3]) < abs(_mid(a)[1] - _mid(b)[1]) < 1.28 * max(a[2], b[2])
    )


def _partial(ink):
    b = ink.boxes
    if not 4 <= len(b) <= 7:
        return
    ids = [k for k, (_, _, w, h) in enumerate(b) if w * h > 0.004 * ink.mask.size]
    if len(ids) not in (4, 5) or not _bars(*[b[i] for i in ids[-3:-1]]):
        return
    read = ink.read()
    if not re.fullmatch(r'[a-zA-Z]=\d', read):
        return
    if ink.lean(*ids[:-3]).count(read[0]) < 3 or number(ink.words(ids[-1])) != read[-1]:
        return
    return _review([read], '已按两条短横分开左右两边。请检查字母的下伸笔画，以及等号右边的数字。')


def _sloped(ink, ids):
    b = ink.boxes
    rules = [j for j in ids if b[j][3] > 0.58 * ink.core.height and b[j][2] > 0.24 * ink.core.width]
    if len(rules) != 1 or not slash(_slice(ink, rules[0])):
        return
    rule = rules[0]
    x, y, w, h = b[rule]
    # A two-digit numerator can start a little before the slash.
    rhs = [k for k in ids if k != rule and b[k][0] >= x - 0.26 * w and b[k][1] < y + 0.91 * h]
    top = [k for k in rhs if _mid(b[k])[0] < x + 0.51 * w and _mid(b[k])[1] < y + 0.56 * h]
    bot = [k for k in rhs if _mid(b[k])[0] > x + 0.57 * w and _mid(b[k])[1] > y + 0.56 * h]
    if not (1 <= len(top) <= 3 and len(bot) == 1 and len(top) + len(bot) == len(rhs)):
        return
    left = [
        k
        for k in ids
        if b[k][0] < x - 0.26 * w
        and b[k][1] + b[k][3] > 0.31 * ink.core.height
        and b[k][1] < 0.74 * ink.core.height
    ]
    if len(left) != 3 or not _bars(b[left[1]], b[left[2]]):
        return
    prefix = _vote([s for s in ink.lean(*left) if re.fullmatch('[a-zA-Z]=', s)], 2)
    if not prefix or ink.symbol(left[0]) not in (prefix[0], prefix[0].upper()):
        return
    num = ink.read(*top)
    den = number(ink.words(bot[0]))
    if den and num.isdigit() and den != '0' and num == ''.join(number(ink.words(k)) or '?' for k in top):
        return _review(
            [prefix + r'\frac{' + num + '}{' + den + '}'],
            '斜线两边分别读出了数字。已忽略相邻行的边缘笔画，请核对分子有没有漏位。',
        )


def _derivative(ink, ids):
    b = ink.boxes
    h = ink.core.height
    ids = [j for j in ids if not (b[j][1] < 0.03 * h and b[j][3] < 0.2 * h)]
    if len(ids) != 8:
        return
    f, prime, left, x, right, e, t, digit = ids
    if not (
        _bars(b[e], b[t])
        and b[f][3] > 0.39 * h
        and b[left][3] > 0.38 * h
        and b[right][3] > 0.38 * h
        and 0.07 * h < b[prime][3] < 0.26 * h
        and b[prime][2] < b[prime][3]
        and b[prime][1] + b[prime][3] < b[f][1] + 0.04 * h
        and b[x][3] < 0.84 * b[left][3]
    ):
        return
    y, u = np.nonzero(_slice(ink, prime))
    if len(u) < 10 or np.std(u) == 0 or np.std(y) == 0 or np.corrcoef(y, u)[0, 1] > -0.53:
        return
    fn = ink.symbol(f)
    v = ink.symbol(x)
    if not (fn and fn.isalpha() and v and v.isalpha()):
        return
    values = [s for s in ink.words() if re.fullmatch(r'[a-zA-Z].?\([a-zA-Z]\)=.?\d', s)]
    rhs = ink.lean(digit)
    if len(values) < 2 or not all(
        s[0] == fn and '(' + v.lower() + ')' in s and s[-1] == values[0][-1] for s in values
    ):
        return
    if rhs.count(values[0][-1]) >= 2:
        return _review(
            [fn + r'^{\prime}(' + v.lower() + ')=' + values[0][-1]],
            '左上方有一笔斜短线。请确认它是导数撇号，并核对右边的数字。',
        )


def _powers(ink, ids):
    b = ink.boxes
    h = ink.core.height
    if not 11 <= len(ids) <= 19:
        return
    words = ink.words()
    m = next((v for s in words if (v := re.fullmatch(r'(\d)([a-z])(\d)-(\d)\2=(\d)', s))), None)
    if not m:
        return
    a, x, u, v, minus, c, z, p = ids[:8]
    eq = [j for j in ids[8:] if b[j][1] < 0.57 * h and b[j][2] > 2 * b[j][3]]
    right = [j for j in ids[8:] if b[j][3] > 0.41 * h and b[j][1] < 0.36 * h]
    exp = (b[u][0], b[u][1], b[u][2], b[v][1] + b[v][3] - b[u][1])
    if not (
        len(eq) == 2
        and _bars(*(b[k] for k in eq))
        and len(right) == 1
        and right[0] > eq[-1]
        and raised(b[x], exp)
        and raised(b[z], b[p])
        and b[minus][2] > 3.3 * b[minus][3]
        and b[u][0] < b[v][0] + b[v][2]
        and abs(_mid(b[u])[0] - _mid(b[v])[0]) < 0.55 * b[u][2]
        and _mid(b[v])[1] > _mid(b[u])[1]
    ):
        return
    if not (
        ink.symbol(a) == m[1]
        and number(ink.words(u, v)) == m[3]
        and ink.symbol(c) == m[4]
        and ink.lean(right[0]).count(m[5]) >= 2
    ):
        return
    power = number(ink.words(p))
    if power:
        val = m[1] + m[2] + '^{' + m[3] + '}-' + m[4] + m[2] + '^{' + power + '}=' + m[5]
        return _review([val], '下方有相邻行笔迹。请检查两项的上标，以及右侧等号和数字。')


def _function(ink, ids):
    # When horizontal ink touches the denominator, look at the region
    # below the long rule independently and require a repeated raised mark.
    b = ink.boxes
    h, w = ink.mask.shape
    spans = [k for k in ids if b[k][2] > 0.44 * w and b[k][0] > 0.30 * w and b[k][1] > 0.40 * h]
    if len(spans) != 1:
        return
    s = spans[0]
    left = [j for j in ids if b[j][0] < b[s][0] and b[j][1] > 0.20 * h and b[j][3] > 0.23 * h]
    right = [j for j in ids if b[j][0] > b[s][0]]
    if not (len(left) == 4 and len(right) == 4 and _bars(b[right[0]], b[right[1]])):
        return
    e, t, var, p = right
    if not raised(b[var], b[p]):
        return
    prefix = ink.read(*left)
    power = number(ink.words(p))
    v = ink.symbol(var)
    if not (re.fullmatch(r'[a-zA-Z]\([a-z]\)', prefix) and power and v and v.lower() == prefix[2]):
        return
    x = round(b[var][0] - 0.83 * b[var][2])
    y = b[s][1]

    # Independent views with small shifts below the touching stroke.
    def part(d):
        return ink.core.crop((x, y + round(d * h), round(0.935 * w), round(0.93 * h)))

    below = part(0.067)
    reads = [
        s for offset in (0.06, 0.067, 0.073) for s, _ in _read_views(part(offset), ink.reader, minimum=0.42)
    ]
    denom = _vote([s for s in reads if re.fullmatch(r'[a-z]\+\d', s)], 2)
    if not denom or denom[0] != prefix[2]:
        return
    # Check the operated sign and a glyph above the baseline, even when
    # its upper stroke joins the line. Keep the plain reading as an option.
    piece = np.asarray(below) < 118
    hh, ww = piece.shape
    mid = piece[:, int(0.44 * ww) : int(0.68 * ww)]
    if not (mid.sum(axis=0).max() > 0.34 * hh and mid.sum(axis=1).max() > 0.26 * mid.shape[1]):
        return
    top = piece[: round(0.36 * hh), round(0.255 * ww) : round(0.485 * ww)]
    contours = cv2.findContours(top.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    if not contours or max(cv2.boundingRect(c)[2] for c in contours) < 0.45 * top.shape[1]:
        return
    exponent = prefix[2] + '^{' + power + '}'
    return _review(
        [prefix + r'=\frac{' + exponent + '}{' + bottom + '}' for bottom in (exponent + denom[1:], denom)],
        '分数线附近有粘连。分母可能也有上标，请放大核对。两种读法都不合适时可手改。',
    )


def _green(ink, ids):
    b = ink.boxes
    if len(ids) == 4:
        bar, num, den, sym = ids
        if not (
            b[bar][2] > 3.7 * b[bar][3]
            and _mid(b[num])[1] < b[bar][1] < _mid(b[den])[1]
            and b[sym][0] > b[bar][0] + b[bar][2]
            and _mid(b[sym])[1] < b[bar][1] + b[bar][3]
            and b[bar][0] < _mid(b[num])[0] < b[bar][0] + b[bar][2]
            and b[bar][0] < _mid(b[den])[0] < b[bar][0] + b[bar][2]
        ):
            return
        top, bottom = number(ink.words(num)), number(ink.words(den))
        if not top or not bottom or bottom == '0':
            return
        # Two arms and an extended downstroke distinguish a cursive letter
        # from a second digit. Do not accept the whole crop as a lone number.
        tail = _slice(ink, sym)
        h, w = tail.shape
        if w < 0.58 * h or tail.sum(axis=0).max() < 0.60 * h or tail[-h // 4 :, : w // 2].any():
            return
        if (
            tail[: h // 4, : w // 4].any()
            and tail[: h // 4, -w // 4 :].any()
            and tail[h // 3 : 2 * h // 3, w // 3 : 2 * w // 3].any()
        ):
            return _review(
                [r'\frac{' + top + '}{' + bottom + '}' + c for c in ('x', 'n', r'\eta')],
                '分数右侧有连笔字母，请对照板书核对是 x、n 还是 η。',
            )
        return
    if len(ids) != 8:
        return
    a, x, s, op, c, v, q, d = ids
    if not (
        raised(b[x], b[s])
        and b[v][3] > 0.23 * ink.core.height
        and all(
            _slice(ink, k).sum(axis=1).max() > 0.55 * b[k][2]
            and _slice(ink, k).sum(axis=0).max() > 0.37 * b[k][3]
            for k in (op, q)
        )
    ):
        return
    first, power, second, last = [number(ink.words(k)) for k in (a, s, c, d)]
    if not all([first, power, second, last]):
        return
    # Retain a conflicting second letter rather than silently making the
    # two variables equal.
    choices = []
    for word in ink.words():
        m = re.fullmatch(r'(\d)([a-z])\+(\d)([a-z])\+(\d)', word)
        if (
            m
            and (m[1], m[3], m[5]) == (first, second, last)
            and ink.words(a, x, s).count(first + m[2] + power) >= 2
        ):
            choices.append(first + m[2] + '^{' + power + '}+' + second + m[4] + '+' + last)
    if choices:
        return _review(choices, '上标可能混入正文。请核对幂次和两个字母的写法。')


def nearby(image, reader):
    from .ink_details import _Ink

    if not (100 <= image.height <= 540 and 150 <= image.width <= 1440):
        return
    rgb = np.asarray(image.convert('RGB').resize((64, 32))).astype(int)
    if np.mean(np.ptp(rgb, axis=2) > 17) < 0.3:
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    dark = np.median(np.asarray(gray)) < 128
    core = tight_crop(ImageOps.invert(gray) if dark else gray)
    if core is None or core.height < 60:
        return
    raw = (np.asarray(core) < 118).astype('uint8')
    if not 0.012 < raw.mean() < 0.22:
        return
    n, _, stats, _ = cv2.connectedComponentsWithStats(raw, 8)
    if n > 1200:
        return
    b = sorted(tuple(map(int, p[:4])) for p in stats[1:] if p[4] >= 12)
    if not 4 <= len(b) <= 145:
        return
    h, w = raw.shape
    ink = _Ink(core, b, reader)
    if dark:
        ids = [
            k for k, (x, y, u, v) in enumerate(b) if u * v > 0.003 * h * w and v > 0.07 * h and u < 0.55 * w
        ]
        if rgb[:, :, 1].mean() > rgb[:, :, 0].mean() + 10:
            return _green(ink, ids)
        return
    if n <= 80:
        return _partial(ink)
    ids = [
        k
        for k, (x, y, u, v) in enumerate(b)
        if u * v > 0.0017 * w * h
        and max(u, v) > 0.076 * h
        and not (y < 0.018 * h and v < 0.26 * h or y + v > 0.972 * h and v < 0.19 * h)
        and (v > 0.04 * h or u > 0.068 * w)
    ]
    if not 6 <= len(ids) <= 22:
        return
    return _sloped(ink, ids) or _derivative(ink, ids) or _powers(ink, ids) or _function(ink, ids)
