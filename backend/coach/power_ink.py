"""Geometry of repeated superscripts and detached upper and lower marks.

All results are drafts. No expression is inferred from a lesson or an answer.
"""

import re

import cv2
import numpy as np

from .formula_pen import _equal_marks, _mid
from .pen_strokes import _slice, _review


def number(values):
    if len(values) >= 3 and len(set(values)) == 1 and re.fullmatch('[0-9]', values[0]):
        return values[0]


def loop(ink, i, upper):
    mask = _slice(ink, i)
    h, w = mask.shape
    holes = cv2.connectedComponentsWithStats((~mask).astype('uint8'), 8)[2][1:]
    return any(
        x > 0
        and y > 0
        and x + u < w
        and y + v < h
        and area > 0.018 * h * w
        and (y + v / 2 < h * 0.47 if upper else y + v / 2 > h * 0.61)
        for x, y, u, v, area in holes
    )


def _lambda(ink, group):
    # A descending long stroke and a short left leg. The leg can be detached.
    x, y, w, h = ink.boxes[group[-1]]
    if not 0.52 < w / h < 1.16:
        return False
    if len(group) == 2:
        a, t, u, v = ink.boxes[group[0]]
        if not (
            x - 0.20 * w < a < x + 0.25 * w
            and a + u < x + 0.54 * w
            and t > y + 0.21 * h
            and t + v > y + 0.75 * h
        ):
            return False
    patch = _slice(ink, group[-1])
    # The next superscript can reach back into this crop. Test only
    # the component spanning the glyph, including the lower left leg.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(patch.astype('uint8'), 8)
    main = [i for i, (_, _, u, v, _) in enumerate(stats[1:], 1) if u > 0.9 * w and v > 0.9 * h]
    if len(main) != 1:
        return False
    yy, xx = np.nonzero(labels == main[0])
    middle = xx[(yy > 0.68 * h) & (yy < 0.87 * h)]
    if not (
        len(xx)
        and len(middle)
        and np.any(yy > h * 0.9)
        and np.mean(xx[yy < h * 0.16]) < 0.32 * w
        and np.mean(xx[yy > h * 0.9]) > 0.66 * w
        and (len(group) == 2 or np.ptp(middle) > 0.39 * w)
    ):
        return False
    return any(s in ('λ', '入', 'X', 'Y') for s in ink.words(*group) + ink.words(group[-1]))


def tower(ink):
    boxes = ink.boxes
    h = ink.core.height
    if not 10 <= len(boxes) <= 17 or not _equal_marks(boxes[2:4]):
        return
    a, j = boxes[:2]
    if not (
        a[3] > 0.31 * h
        and 0.14 * a[3] < j[3] < 0.55 * a[3]
        and j[0] >= 0.68 * a[2]
        and _mid(j)[1] > a[1] + 0.65 * a[3]
        and boxes[4][0] > boxes[3][0] + boxes[3][2]
    ):
        return
    # Dots must be visible and climb in the same direction as the exponents.
    dots = boxes[-3:]
    if not (
        all(max(p[2:]) < 0.07 * h and 0.42 < p[2] / p[3] < 2.1 for p in dots)
        and all(q[0] > p[0] + p[2] and q[1] < p[1] for p, q in zip(dots, dots[1:]))
    ):
        return
    groups = []
    loose = []
    for k in range(4, len(boxes) - 3):
        b = boxes[k]
        if b[3] < 0.28 * h:
            loose.append(k)
        else:
            if len(loose) > 1:
                return
            groups.append([*loose, k])
            loose = []
    if loose or not 3 <= len(groups) <= 5:
        return
    main = [boxes[g[-1]] for g in groups]
    if not (
        main[0][1] > 0.32 * h
        and dots[0][0] > _mid(main[-1])[0]
        and dots[0][1] < main[-1][1] + 0.38 * main[-1][3]
        and all(
            0.28 * p[3] < p[1] - q[1] < p[3]
            and 0.5 * p[2] < q[0] - p[0] < 1.65 * p[2]
            and 0.55 * p[3] < q[3] < 1.22 * p[3]
            for p, q in zip(main, main[1:])
        )
    ):
        return
    base = ink.symbol(0)
    sub = number(ink.words(1))
    if not base or not base.isalpha() or not sub or not all(_lambda(ink, g) for g in groups):
        return
    bases = [base]
    if base == 'E' and not loop(ink, 0, True) and any('λ' in s for s in ink.words()):
        bases.insert(0, r'\epsilon')
    rhs = r'\cdot^{\cdot^{\cdot}}'
    for _ in reversed(groups):
        rhs = r'\lambda^{' + rhs + '}'
    return _review(
        [v + '_{' + sub + '}=' + rhs for v in bases],
        '右侧是逐层抬高的幂，末尾有三个点。请从最高层往下核对层数、底数和左边的下标。',
    )


def accent_pair(ink):
    b = ink.boxes
    if len(b) != 6:
        return
    main, roof, high, low, sep, tail = b
    x, y, w, h = main
    if not (
        h > 0.55 * ink.core.height
        and roof[1] + roof[3] < y
        and x < _mid(roof)[0] < x + w
        and 0.24 * w < roof[2] < 0.93 * w
        and 0.09 * h < roof[3] < 0.45 * h
        and high[0] > x + 0.88 * w
        and high[1] < y
        and high[1] + high[3] < low[1]
        and low[1] > y + 0.39 * h
        and high[3] > low[3]
        and sep[2] < 0.35 * sep[3]
        and low[0] + low[2] < sep[0] < tail[0]
        and abs(_mid(low)[1] - _mid(tail)[1]) < 0.20 * h
        and _mid(sep)[1] > _mid(low)[1]
        and loop(ink, 5, False)
    ):
        return
    cap = _slice(ink, 1)
    sy, sx = np.nonzero(cap)
    cross = _slice(ink, 2)
    widest = cross.sum(axis=1)
    if not (
        len(sy)
        and np.ptp(sx[sy > cap.shape[0] * 0.73]) > 0.61 * cap.shape[1]
        and widest.max() > 0.63 * high[2]
        and 0.12 * high[3] < widest.argmax() < 0.42 * high[3]
        and high[3] > 1.7 * high[2]
    ):
        return
    base = ink.symbol(0)
    if not base or not base.isalpha():
        return
    letters = ink.lean(3)
    if 'n' not in letters or not any(s.startswith(base) and 'n' in s for s in ink.words()):
        return
    # A low loop and rising right stroke may be alpha or a cursive a.
    return _review(
        [
            r'\hat{' + base + '}_{n,' + t + '}^{' + s + '}'
            for t in (r'\alpha', 'a')
            for s in (r'\dagger', '+')
        ],
        '上方有尖帽和十字形高标，下方有两个小字。请分清 † 和加号、α 和连笔 a。',
    )


def dotted_quotient(ink, top, lead, op, base1, base2, power1, power2):
    # Used only after checking both fraction bars and both raised positions.
    b = ink.boxes
    dot = _slice(ink, op)
    if len(lead) != 1 or not (
        0.55 < dot.shape[0] / dot.shape[1] < 1.85
        and dot.mean() > 0.50
        and max(dot.shape) < 0.46 * b[lead[0]][3]
        and 0.14 < b[lead[0]][2] / b[lead[0]][3] < 0.53
    ):
        return
    if not (loop(ink, 0, True) and loop(ink, len(b) - 1, True)):
        return
    suffix = _slice(ink, len(b) - 1)
    r, c = np.nonzero(suffix)
    if np.mean(c[r > 0.86 * len(suffix)]) < 0.69 * suffix.shape[1] or b[-1][3] < 0.33 * ink.core.height:
        return
    # A sloping '1' with a short foot, followed by a small solid dot.
    one = _slice(ink, lead[0])
    if (
        one.sum(axis=0).max() < 0.54 * one.shape[0]
        or not one[-one.shape[0] // 4 :, -one.shape[1] // 3 :].any()
    ):
        return
    num = number(ink.words(top))
    down = ink.symbol(base2)
    u, v = number(ink.words(power1)), number(ink.words(power2))
    if not (num and down and down.isalpha() and u and v and ink.lean(0).count('9') >= 2):
        return
    # A joined loop can look like a small number. Do not equate it to an
    # exponent merely because the superscript is the same digit.
    mid = _slice(ink, base1)
    if not (
        0.7 < mid.shape[1] / mid.shape[0] < 1.6
        and mid[: len(mid) // 2, : mid.shape[1] // 2].any()
        and mid[-len(mid) // 4 :].any()
        and ink.words(base1)
    ):
        return

    def render(t, s):
        ratio = r'\frac{' + t + '^{' + u + '}}{' + down.lower() + '^{' + v + '}}'
        return 'q=' + r'\frac{' + num + r'}{\sqrt{1\cdot' + ratio + '}}' + s

    return _review(
        [render(t, s) for t in ('v', 'u') for s in (r'\xi', r'\zeta')],
        '核对开头是否为 q、根号里的 1 与乘点、分数上下的幂，以及末尾的希腊字母。',
    )


def exponential_fraction(ink):
    """Look for a fraction in an exponent touching the main fraction rule.

    The exponent's denominator touches the long rule. Split it at the
    lower envelope before reading it. The radicand has a number and a
    two-legged glyph, not a plus sign followed by a missing expression.
    """
    from .formula_handwriting import _read_views

    b = ink.boxes
    if len(b) != 16:
        return
    h, w = ink.mask.shape
    # Require three separate centred horizontal strokes (capital xi),
    # a parenthesised argument, and an equals sign.
    strokes = sorted(b[:3], key=lambda t: t[1])
    if not (
        all(u > 2.5 * v for _, _, u, v in strokes)
        and np.ptp([_mid(t)[0] for t in strokes]) < 0.08 * strokes[0][2]
        and all(a[1] + a[3] < c[1] for a, c in zip(strokes, strokes[1:]))
        and strokes[1][2] < min(strokes[0][2], strokes[2][2])
        and b[3][3] > 0.55 * h
        and b[4][3] > 0.4 * h
        and _equal_marks(b[5:7])
    ):
        return
    main, roof = b[8], b[9]
    if not (
        main[2] > 4 * main[3]
        and main[2] > 0.31 * w
        and roof[2] > 0.8 * main[2]
        and roof[1] > main[1] + main[3]
        and abs(roof[0] - main[0]) < 0.25 * main[2]
        and _mid(b[7])[1] < main[1]
        and b[7][0] < main[0]
        and b[10][0] > b[7][0] + b[7][2]
    ):
        return
    # A raised short minus, a variable sharing a stroke with a high bar,
    # and a small displaced digit. No cancellation or simplification.
    sign, inner, pow_box = b[10], b[12], b[15]
    if not (
        sign[2] > 1.7 * sign[3]
        and sign[1] + sign[3] < _mid(b[7])[1]
        and inner[1] + inner[3] < main[1]
        and inner[2] > 0.36 * main[2]
        and pow_box[0] > _mid(inner)[0]
        and pow_box[1] + pow_box[3] < _mid(inner)[1]
    ):
        return
    roof_mask = _slice(ink, 9)
    if not (
        roof_mask[: roof[3] // 3].any(axis=0).mean() > 0.68
        and roof_mask[-roof[3] // 5 :, : roof[2] // 6].any()
        and all(_mid(b[k])[1] > roof[1] + roof[3] * 0.42 for k in (11, 13, 14))
    ):
        return
    cap, leg = b[13:15]
    if not (
        cap[0] < leg[0] < _mid(cap)[0]
        and leg[1] > cap[1]
        and leg[3] > leg[2] * 1.6
        and cap[2] > 1.5 * cap[3]
        and _slice(ink, 13).sum(axis=0).max() > 0.65 * cap[3]
    ):
        return
    arg = next((s[1] for s in ink.words(3, 4) + ink.lean(3, 4) if re.fullmatch(r'\([a-z]\)', s)), None)
    if not arg or not any(arg.upper() in s for s in ink.lean(12)):
        return
    exponent = number(ink.words(15))
    radicand = number(ink.words(11))
    x, y, u, v = main
    # The long rule spans the width, while the small numeral occupies the
    # band below the exponent's bar and above the outer line.
    region = ink.core.crop((inner[0] + inner[2] // 3, y, inner[0] + inner[2], y + round(0.74 * v)))
    divisor = number([s for s, _ in _read_views(region, ink.reader, minimum=0.54)])
    if not (exponent and radicand and divisor and divisor != '0' and ink.symbol(7) in ('C', 'e')):
        return
    base = _slice(ink, 7)
    if not (
        base[: len(base) // 3, -base.shape[1] // 4 :].any()
        and base[-len(base) // 4 :, -base.shape[1] // 4 :].any()
        and not base[len(base) // 3 : len(base) * 2 // 3, -base.shape[1] // 4 :].any()
    ):
        return
    power = r'-\frac{' + arg + '^{' + exponent + '}}{' + divisor + '}'
    radical = r'\sqrt{' + radicand + r'\pi}'
    return _review(
        [r'\Xi(' + arg + r')=\frac{' + v + '^{' + power + '}}{' + radical + '}' for v in ('e', 'C')],
        '指数中的分数贴着主分数线。请检查 e 和 C、指数里的负号和分母、根号内的 π。',
    )
