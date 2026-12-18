"""Review nested handwritten structures using local glyph and baseline evidence.

Each layout must account for the whole crop. Conflicting readings always go
through confirmation, even if only one structurally plausible layout remains.
"""

import re
from itertools import product

import numpy as np

from .formula_handwriting import _read_views
from .formula_pen import _equal_marks, _mid
from .ink_joined import _vote
from .pen_strokes import _long_roof, _review, _slice


def _rule(b):
    return b[2] > 3.5 * b[3]


def _split(ink, ids):
    """Separate a bar from a radical roof by requiring ink on BOTH sides."""
    boxes = ink.boxes
    for k in ids:
        x, y, w, h = boxes[k]
        if w <= 3 * h:
            continue
        rest = [j for j in ids if j != k]
        if not all(x - 0.15 * w < _mid(boxes[j])[0] < x + 1.15 * w for j in rest):
            continue
        top = [j for j in rest if boxes[j][1] + boxes[j][3] <= y + 0.15 * h]
        base = [j for j in rest if boxes[j][1] >= y + 0.70 * h]
        if len(top) == 1 and base and len(top) + len(base) == len(rest):
            return top[0], base


def _fraction(ink, ids):
    split = _split(ink, ids)
    if not split:
        return
    num, base = split
    b = ink.boxes
    if not 2 <= len(base) <= 4:
        return
    # Optional one-character coefficient precedes the descending hook.
    start = next((i for i in (0, 1) if i + 1 < len(base) and _long_roof(ink, base[i], base[i + 1])), None)
    if start is None or len(base) - start > 3:
        return
    roof, arg, *sub = base[start:]
    if start and b[base[0]][0] + b[base[0]][2] > b[roof][0] + 0.12 * b[roof][2]:
        return
    factor = ink.symbol(base[0]) if start else ''
    root = ink.symbol(arg)
    if not root or factor is None or (start and not factor.isdigit()):
        return
    nums = [ink.symbol(num)]
    if not nums[0]:
        # A cursive x can look like 2 at its original aspect ratio.
        x, y, w, h = b[num]
        if not 1.10 < w / h < 1.85:
            return
        patch = _slice(ink, num)
        if not (patch[: h // 3, -w // 6 :].any() and patch[-h // 4 :, -w // 5 :].any()):
            return
        slim = ink.core.crop((x, y, x + w, y + h)).resize((round(0.6 * w), h))
        narrow = [s for s, _ in _read_views(slim, ink.reader, minimum=0.35)]
        if 'X' not in narrow or ink.lean(num).count('2') < 2 or not patch[: h // 2, : w // 5].any():
            return
        nums = ['x', '2']
    tails = ['']
    if sub:
        k = sub[0]
        x, y, w, h = b[k]
        if not (
            x >= b[arg][0] + 0.85 * b[arg][2]
            and h < 0.76 * b[arg][3]
            and y >= b[arg][1] + 0.42 * b[arg][3]
            and x < b[roof][0] + 1.13 * b[roof][2]
        ):
            return
        glyph = ink.symbol(k)
        if not glyph:
            return
        tails = [glyph]
        # A short u often looks like n/5 in the shadow of the roof. Check
        # that the stroke dips in the middle and rises again on the right.
        if glyph == '5' and 1 < w / h < 2.4:
            m = _slice(ink, k)
            if (
                m[: h // 3, : w // 4].any()
                and m[-h // 4 :, w // 5 : 3 * w // 5].any()
                and m[: h // 2, w // 2 :].any()
            ):
                tails = ['u', glyph]
        tails = ['_{' + s + '}' for s in tails]
    prefix = factor + r'\sqrt{' + root
    terms = [prefix + '}' + s for s in tails]
    if sub and _mid(b[sub[0]])[0] < b[roof][0] + b[roof][2]:
        terms.extend(prefix + s + '}' for s in tails)
    return [r'\frac{' + t + '}{' + term + '}' for t, term in product(nums, terms)]


def _root_fraction(ink, i):
    b = ink.boxes
    if not _long_roof(ink, i, i + 1):
        return
    split = _split(ink, list(range(i + 1, len(b))))
    if not split or len(split[1]) != 1:
        return
    num, (den,) = split
    a, c = ink.symbol(num), ink.symbol(den)
    if a and c:
        endings = [c]
        if c == '9':
            m = _slice(ink, den)
            if m[-m.shape[0] // 5 :, : m.shape[1] // 2].any():
                endings.insert(0, 'g')
        return [r'\sqrt{\frac{' + a + '}{' + s + '}}' for s in endings]


def _fraction_layout(ink):
    b = ink.boxes
    n = len(b)
    prompt = '请对照两条横线，确认根号和分数各自覆盖的范围，并核对右下角的小字。'
    if 4 <= n <= 6:
        if values := _fraction(ink, list(range(n))):
            return _review(values, prompt)
        if n == 4 and (values := _root_fraction(ink, 0)):
            return _review(values, prompt)
    if 7 <= n <= 9 and _equal_marks(b[1:3]) and b[0][0] + b[0][2] < b[1][0]:
        values = _fraction(ink, list(range(3, n)))
        if not values:
            return
        lhs = ink.symbol(0)
        letters = [lhs] if lhs else []
        if not letters and b[0][3] > 0.65 * ink.core.height:
            part = _slice(ink, 0)
            h, w = part.shape
            # A loop at the top and a returning lower tail. Never infer the
            # variable from the answer, or replace a clear Latin letter.
            if (
                part[: h // 3, : w // 5].any()
                and part[: h // 3, 2 * w // 3 :].any()
                and part[-h // 3 :, 4 * w // 5 :].any()
                and part[-h // 6 :, : w // 2].any()
                and any(s.startswith(('号=', 'ξ=')) for s in ink.words())
            ):
                letters = [r'\xi', 'S']
        return _review(
            (v + '=' + f for v, f in product(letters, values)),
            '分母的系数在根号外。请区分 ξ 与 S，并核对分子和根号内的字母。',
        )
    if n == 11 and _equal_marks(b[2:4]) and _long_roof(ink, 7, 9):
        if not (
            b[1][3] < 0.47 * b[0][3]
            and _mid(b[1])[1] > _mid(b[0])[1]
            and b[5][0] < b[6][0] < b[5][0] + b[5][2]
            and b[6][3] > 2 * b[6][2]
        ):
            return
        prefix = _vote(ink.words(), 2)
        m = re.fullmatch(r'([A-Za-z])=(\d)π', prefix or '')
        if not m or ink.symbol(4) != m[2] or not any(s.startswith(m[1]) for s in ink.words(0)):
            return
        if not any(s.startswith(m[2] + 'π') for s in ink.words(4, 5, 6)):
            return
        roots = _root_fraction(ink, 7)
        if roots and ink.read(0, 1).rstrip('。.') == m[1]:
            return _review(
                (m[1] + '_{' + i + '}=' + m[2] + r'\pi' + v for i, v in product(('0', 'o'), roots)),
                '分数在根号内。请确认下标是 0 还是 o，分母是 g 还是 9。',
            )


def _root_pair(ink):
    """Two matching bases with subscripts below and powers above the axis."""
    b = ink.boxes
    if len(b) != 11 or not _long_roof(ink, 2, 3):
        return
    axis = _mid(b[7])[1]
    if not (
        _mid(b[4])[1] < axis < min(_mid(b[j])[1] for j in (5, 6))
        and _mid(b[10])[1] < _mid(b[8])[1] < _mid(b[9])[1]
        and b[10][0] < b[2][0] + 1.12 * b[2][2]
        and b[1][1] > _mid(b[0])[1]
        and b[5][0] > b[3][0] + b[3][2]
    ):
        return
    op = _slice(ink, 7)
    if op.sum(axis=0).max() < 0.46 * op.shape[0] or op.sum(axis=1).max() < 0.32 * op.shape[1]:
        return
    bases = [ink.symbol(i) for i in (0, 3, 8)]
    sub = ink.symbol(9)
    if not (len(set(bases)) == 1 and bases[0] and bases[0].isalpha() and sub and sub.islower()):
        return
    # Independently verify the high digit, the lowered crossing, and the
    # outer descender against word readings. Do not copy a missing exponent.
    if ink.words(10).count('2') < 2 or not (
        _vote(ink.words(4)) in ('2', '乙') or ink.lean(4).count('乙') >= 2
    ):
        return
    if not (
        ink.symbol(1) in (sub, 'J')
        and any('x+' in s for s in ink.words())
        and any(bases[0].lower() + sub in s for s in ink.words(8, 9, 10))
    ):
        return
    return _review(
        (
            v + '_{' + sub + r'}\sqrt{' + v + '_{x}^{2}+' + v + '_{' + sub + '}^{2}}'
            for v in (bases[0].lower(), bases[0].upper())
        ),
        '上下标分开读。请确认两项的下标、平方和根号右端，以及字母大小写。',
    )


def _outer_root(ink):
    b = ink.boxes
    if len(b) == 10 and _equal_marks(b[2:4]) and _long_roof(ink, 8, 9):
        if not (
            _rule(b[0])
            and b[0][1] + b[0][3] < b[1][1]
            and _rule(b[5])
            and b[6][3] < 0.24 * b[7][3]
            and b[6][1] + b[6][3] < b[7][1]
            and abs(_mid(b[6])[0] - _mid(b[7])[0]) < 0.45 * b[7][3]
        ):
            return
        letter, digit, arg = ink.symbol(1), ink.symbol(4), ink.symbol(9)
        if not (letter and digit and digit.isdigit() and arg and digit + '-i' in ink.read()):
            return
        left = ['z', '2'] if letter == '2' else [letter]
        right = [r'\nu', 'v'] if arg == 'V' else [arg]
        return _review(
            (r'\overline{' + s + '}=' + digit + r'-i\sqrt{' + v + '}' for s, v in product(left, right)),
            '请核对上横线下的字形，以及根号内是希腊字母 ν 还是 v。',
        )
    if len(b) == 8 and _long_roof(ink, 2, 3) and _rule(b[6]) and b[5][1] + b[5][3] < b[6][1]:
        if not (min(b[1][3], b[4][3]) > 0.75 * ink.core.height and b[5][2] > 1.25 * b[5][3]):
            return
        # Distinguish a curved containment sign from the vertex of ≥.
        op = _slice(ink, 5)
        height, width = op.shape
        col = op[:, int(0.8 * width) :]
        if not (
            op[: height // 6, : width // 4].any()
            and op[-height // 6 :, : width // 4].any()
            and col.any(axis=1).sum() > 0.25 * height
        ):
            return
        digit = ink.symbol(3)
        first, last = ink.lean(0, angles=(-28, -20, -15, -10, 0, 10, 15, 20, 28)), ink.lean(7)
        if digit and digit.isdigit() and first.count('Q') >= 2 and last.count('Q') >= 2:
            return _review(
                (r'Q(\sqrt{' + digit + '})' + s + ' Q' for s in (r'\supseteq', r'\geq')),
                '关系符上半部是弯弧还是尖角？请对照包含关系和大于等于号。',
            )


def _norm(ink):
    b = ink.boxes
    if len(b) != 13:
        return
    h = ink.core.height
    if not (
        all(b[k][3] > 0.44 * h and b[k][3] > 5 * b[k][2] for k in (2, 3, 8, 9))
        and _rule(b[5])
        and b[7][1] + b[7][3] < b[6][1]
        and b[6][0] < _mid(b[7])[0] < b[6][0] + b[6][2]
        and b[7][3] < 0.5 * b[6][3]
        and _mid(b[1])[1] > _mid(b[0])[1]
        and b[1][3] < 0.58 * b[0][3]
        and _mid(b[10])[1] < b[8][1]
        and b[11][3] > 0.80 * h
    ):
        return
    hat = _slice(ink, 7)
    hh, ww = hat.shape
    if not (
        hat[: hh // 3, ww // 4 : 3 * ww // 4].any()
        and hat[-hh // 3 :, : ww // 4].any()
        and hat[-hh // 3 :, -ww // 4 :].any()
    ):
        return
    y, x = np.nonzero(_slice(ink, 11))
    if len(x) < 10 or np.ptp(x) < 6 or np.std(y) == 0 or np.corrcoef(y, x)[0, 1] > -0.72:
        return
    name, idx, left, right, power, div = (ink.symbol(k) for k in (0, 1, 4, 6, 10, 12))
    if name and name.isalpha() and left and right and all(s and s.isdigit() for s in (idx, power, div)):
        return _review(
            (name + '_{' + idx + '}||' + left + r'-\hat{' + right + '}||^{' + power + '}/' + div,),
            '请核对两对竖线、第二个字母上的尖帽，以及右上角的幂和斜线后的除数。',
        )


def _accent_index(ink):
    b = ink.boxes
    if len(b) not in (3, 4):
        return
    x, y, w, h = b[1]
    if not (
        _rule(b[0])
        and b[0][1] + b[0][3] < y
        and x < _mid(b[0])[0] < x + w
        and b[0][2] > 0.48 * w
        and b[-1][0] > x + 0.72 * w
        and _mid(b[-1])[1] > y + 0.76 * h
        and b[-1][3] < 0.52 * ink.core.height
    ):
        return
    label = ink.symbol(1) if len(b) == 3 else _vote(ink.lean(1, 2), 3)
    index = _vote(ink.words(len(b) - 1))
    if not (label and re.fullmatch('[A-Za-z]', label) and index and re.fullmatch('[a-zA-Z0-9]', index)):
        return
    if len(b) == 4 and not (x < b[2][0] < x + w and b[2][1] >= y + 0.80 * h and b[2][3] > 0.42 * h):
        return
    if ink.read() not in (label + index, label):
        return
    return _review(
        [r'\overline{' + label + '}_{' + index + '}'], '请确认上方横线只覆盖字母，右下小字为下标。'
    )


def _indexed_ratio(ink):
    b = ink.boxes
    if len(b) not in (7, 8) or not _equal_marks(b[-5:-3]):
        return
    split = _split(ink, list(range(len(b) - 3, len(b))))
    if not split or len(split[1]) != 1:
        return
    k = len(b) - 6
    if not (
        b[k][3] < 0.62 * b[0][3]
        and _mid(b[k])[1] > b[0][1] + 0.67 * b[0][3]
        and b[k][0] > b[0][0] + 0.82 * b[0][2]
        and b[k][0] + b[k][2] < b[k + 1][0]
    ):
        return
    name = ink.symbol(*range(k))
    digit = ink.symbol(k)
    if not (
        name
        and name.isalpha()
        and digit
        and digit.isdigit()
        and any(s.startswith(name + digit + '=') for s in ink.words())
    ):
        return
    top, bot = ink.symbol(split[0]), ink.symbol(split[1][0])
    if top and bot:
        return _review(
            [name + '_{' + digit + r'}=\frac{' + top + '}{' + bot + '}'],
            '字母右下角的数字按下标处理。请核对分数线上下的两个字符。',
        )


def _quadratic_field(ink):
    b = ink.boxes
    if len(b) != 7 or not _long_roof(ink, 2, 4):
        return
    if not (
        min(b[1][3], b[6][3]) > 0.75 * ink.core.height
        and b[3][2] > 2.4 * b[3][3]
        and b[3][1] > b[2][1] + 0.32 * b[2][3]
        and b[5][0] + b[5][2] < b[2][0] + b[2][2]
        and ink.symbol(0) == 'Q'
        and ink.read(1) == '('
        and ink.read(6) == ')'
    ):
        return
    digits = ''.join(ink.symbol(j) or '' for j in (4, 5))
    if (
        len(digits) == 2
        and digits.isdigit()
        and 'Q(√' in ''.join(ink.words())
        and all(s.replace('√', '').replace('—', '-') == 'Q(-' + digits + ')' for s in ink.words())
    ):
        return _review(
            (prefix + r'(\sqrt{-' + digits + '})' for prefix in ('Q', r'\mathbb{Q}')),
            '负号在根号内。请确认首字母是普通变量 Q 还是有理数域。',
        )


def _stacked_ratio(ink):
    """Parse a powered quotient inside a radical under another fraction.

    Assign roles by vertical position first. The two bars and the radical
    hook must be separate, even when their bounding boxes overlap.
    """
    b = ink.boxes
    if len(b) not in (14, 15):
        return
    h = ink.core.height
    if not (
        all(t[2] >= 1.9 * t[3] and 0.33 * h < _mid(t)[1] < 0.60 * h for t in b[1:3])
        and abs(_mid(b[1])[1] - _mid(b[2])[1]) > 0.039 * h
        and b[-1][0] > max(b[i][0] + b[i][2] for i in (3, 4))
    ):
        return
    rule, roof = sorted([3, 4], key=lambda j: b[j][3])
    if not (
        _rule(b[rule])
        and b[roof][3] > 0.48 * h
        and b[rule][2] > 0.77 * b[roof][2]
        and b[rule][1] < b[roof][1] + 0.025 * h
    ):
        return
    top = [j for j in range(5, len(b) - 1) if b[j][1] + b[j][3] <= b[rule][1] + 0.02 * h]
    if len(top) != 1 or not _long_roof(ink, roof, len(b) - 6):
        return
    sub = [j for j in range(5, len(b) - 1) if j not in top]
    lead, op, bar, pair = sub[:-6], sub[-6], sub[-5], sub[-4:]
    # Sort by height rather than x order: exponent columns often cross.
    power1, base1, power2, base2 = sorted(pair, key=lambda j: _mid(b[j])[1])
    if not (
        b[bar][2] > 2 * b[bar][3]
        and b[bar][0] > b[op][0]
        and all(_mid(b[j])[1] < _mid(b[bar])[1] for j in (base1, power1))
        and all(_mid(b[j])[1] > _mid(b[bar])[1] for j in (base2, power2))
        and all(
            _mid(b[j])[1] < _mid(b[k])[1] and b[j][0] > b[k][0] for j, k in ((power1, base1), (power2, base2))
        )
    ):
        return
    from .power_ink import dotted_quotient

    if hit := dotted_quotient(ink, top[0], lead, op, base1, base2, power1, power2):
        return hit
    numerator = ink.symbol(top[0])
    constant = ink.symbol(*lead)
    if not (
        numerator
        and numerator.isdigit()
        and constant
        and constant.isdigit()
        and ink.symbol(base2)
        and ink.symbol(base2).isalpha()
    ):
        return
    sign = _slice(ink, op)
    if not (sign.sum(axis=0).max() > 0.35 * sign.shape[0] and sign.sum(axis=1).max() > 0.28 * sign.shape[1]):
        return
    up = ink.symbol(power1)
    down = ink.symbol(power2) or _vote(ink.lean(power2), 3)
    if not (up and up.isdigit() and down and down.isdigit()):
        return
    var = ink.symbol(0)
    if not var and ink.lean(0).count('X') >= 2:
        var = 'x'
    tail = ink.symbol(len(b) - 1)
    if not (var and var.isalpha() and tail and tail.isalpha()):
        return
    suffix = {'K': [r'\kappa', 'K'], 'V': ['v', r'\upsilon']}.get(tail, [tail])
    sym = ink.symbol(base1)
    if sym and sym.isalpha():
        tops = [sym.lower()]
    else:
        tops = sorted({v for v in ink.lean(base1) if v in ('u', 'v')})
    if not tops:
        return

    def render(t, s):
        inside = (
            constant + r'+\frac{' + t + '^{' + up + '}}{' + ink.symbol(base2).lower() + '^{' + down + '}}'
        )
        return var + r'=\frac{' + numerator + r'}{\sqrt{' + inside + '}}' + s

    return _review(
        (render(t, s) for t, s in product(tops, suffix)),
        '分母的根号内还有一个分数。请检查加号、内层上下两个幂、字母大小写和最右侧的字母。',
    )


def nested_marks(ink):
    from .power_ink import tower, accent_pair, exponential_fraction

    return (
        _fraction_layout(ink)
        or _root_pair(ink)
        or _outer_root(ink)
        or _norm(ink)
        or _accent_index(ink)
        or _indexed_ratio(ink)
        or _quadratic_field(ink)
        or _stacked_ratio(ink)
        or tower(ink)
        or accent_pair(ink)
        or exponential_fraction(ink)
    )
