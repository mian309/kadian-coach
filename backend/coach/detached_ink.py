"""Read detached subscripts, marks crossing an operator and short stacked terms."""

import re

import cv2
import numpy as np

from .formula_handwriting import _suggest
from .formula_pen import _delimiter, _equal_marks, _mid, _piece
from .formula_handwriting import _read_views
from .pen_expressions import _union
from .ink_joined import _vote


def _holes(ink, i):
    x, y, w, h = ink.boxes[i]
    part = ink.mask[y : y + h, x : x + w].astype('uint8')
    holes = cv2.connectedComponentsWithStats(1 - np.pad(part, 1), connectivity=4)[2][2:]
    return [((a + c / 2) / w, (b + d / 2) / h) for a, b, c, d, n in holes if n > 0.008 * w * h]


def _two_levels(b, top, low):
    return max(b[i][1] + b[i][3] for i in top) < min(b[i][1] for i in low)


def _indexed_symbol(ink):
    b = ink.boxes
    if not (
        len(b) == 5
        and 0.18 < b[1][3] / b[0][3] < 0.65
        and _mid(b[1])[1] > b[0][1] + b[0][3] * 0.75
        and b[0][0] + b[0][2] < b[1][0] < b[2][0]
    ):
        return
    hit = re.fullmatch(r'([Oo])([a-z])(\([A-Z]\))', ink.read())
    if (
        hit
        and ink.symbol(1) == hit[2]
        and ink.read(2, 3, 4) == hit[3]
        and ink.symbol(3) == hit[3][1]
        and len(_holes(ink, 0)) == 1
    ):
        tail = '_{' + hit[2] + '}' + hit[3]
        return dict(
            kind='handwriting',
            choices=[x + tail for x in ('o', 'O', r'\theta')],
            prompt='首字符有回环，请确认是小写 o、大写 O 还是 θ，并核对下标。',
        )


def loop_function(ink, name, top, low, stack):
    # A cursive theta has an open left arm, a low rounded trough, and
    # one closed loop above the right shoulder. It can still be ambiguous.
    b = ink.boxes
    x, y, w, h = b[0]
    part = ink.mask[y : y + h, x : x + w]
    holes = _holes(ink, 0)
    if not (
        len(holes) == 1
        and holes[0][0] > 0.58
        and holes[0][1] < 0.35
        and part[h // 4 : 3 * h // 4, : w // 5].any()
        and part[-h // 8 :, w // 4 : 3 * w // 4].any()
        and _delimiter(ink.mask, b[1], 1) == _delimiter(ink.mask, b[9], -1) == 'pmatrix'
        and min(_mid(b[i])[1] for i in (6, 8)) > b[5][1] + b[5][3]
        and b[7][1] > _mid(b[6])[1]
        and b[7][3] < 0.45 * b[6][3]
        and _two_levels(b, (13, 16, 18), (14, 15, 17))
        and top[0].lower() in ('m', 'n')
    ):
        return
    values = [
        r'\vartheta(' + name + '_{' + v + ',' + low[0] + '})=' + stack(v + top[1:], low) for v in ('m', 'n')
    ]
    return dict(
        kind='handwriting',
        choices=values,
        prompt='左端的上环像 ϑ，右边上行和下标中的字母都可能是 m 或 n。如果两处不同，请分别修改。',
    )


def _crossed_member(ink):
    b = ink.boxes
    if (
        len(b) != 3
        or not 0.45 < b[0][3] / b[2][3] < 0.8
        or not b[0][0] + b[0][2] < b[1][0] < b[2][0] - b[1][2]
    ):
        return
    x, y, w, h = b[1]
    if h < b[2][3] or w < 0.4 * h:
        return
    # A diagonal through ∈ closes two bays to its left. Requiring the
    # descending stroke and both pockets rules out $, ∈ and ≠.
    loops = _holes(ink, 1)
    if not (len(loops) == 2 and all(a < 0.55 and 0.2 < c < 0.8 for a, c in loops)):
        return
    mask = ink.mask[y : y + h, x : x + w]
    a = np.nonzero(mask[: h // 8])[1]
    z = np.nonzero(mask[-h // 8 :])[1]
    if not (a.size and z.size and np.min(a) > 0.53 * w and np.max(z) < 0.4 * w):
        return
    hit = re.fullmatch(r'([A-Z])[$∉]([A-Z])', ink.read())
    if hit and ink.symbol(0) == hit[1] and ink.symbol(2) == hit[2]:
        return _suggest(
            hit[1].lower() + r'\notin ' + hit[2], '检测到穿过属于符号的长斜线，请确认 ∉ 和两侧字母大小写。'
        )


def _shifted_column(ink, stack, cross):
    b = ink.boxes
    if not (
        len(b) == 8
        and min(b[0][3], b[5][3]) > 0.80 * ink.core.height
        and _delimiter(ink.mask, b[5], -1) == 'pmatrix'
        and '(' in ink.words(0)
        and _two_levels(b, (1, 3, 4), (2,))
        and b[1][0] < _mid(b[2])[0] < b[4][0]
        and b[5][0] + b[5][2] < b[6][0]
        and cross(ink.mask, b[3])
        and cross(ink.mask, b[6])
    ):
        return
    upper = ink.read(1, 3, 4)
    bottom = ink.symbol(2)
    shift = ink.read(6, 7)
    if (
        not re.fullmatch(r'[A-Z]\+\d', upper)
        or not bottom
        or not bottom.isdigit()
        or not re.fullmatch(r'\+\d', shift)
        or ink.symbol(4) != upper[-1]
        or ink.symbol(7) != shift[-1]
    ):
        return
    if ink.lean(1, 3, 4, angles=(10, 14, 18, 22)).count(upper.lower()) >= 2:
        return dict(
            kind='handwriting',
            choices=[stack(t, bottom) + shift for t in (upper.lower(), upper)],
            prompt='括号外还有一项。上行字母有大小写两种读法，请核对后选择。',
        )


def _radical_ratio(ink, stack):
    b = ink.boxes
    if not (
        len(b) == 15
        and _equal_marks(b[8:10])
        and b[3][3] > 0.7 * ink.core.height
        and _delimiter(ink.mask, b[7], -1) == 'pmatrix'
        and ink.read(3) == '('
        and _two_levels(b, (4, 6), (5,))
        and _mid(b[2])[1] < _mid(b[0])[1] - 0.35 * b[0][3]
        and b[1][2] > 2.4 * b[1][3]
        and _mid(b[1])[1] < _mid(b[0])[1]
    ):
        return
    base = ink.symbol(0)
    var = ink.symbol(2)
    digits = ink.symbol(4)
    if not (
        base
        and base.isdigit()
        and var
        and var.isupper()
        and digits
        and digits.isdigit()
        and var == ink.symbol(5) == ink.symbol(6) == ink.symbol(14)
        and ink.read(4, 6) == digits + var
    ):
        return
    left = base + '^{-' + var + '}' + stack(digits + var, var)
    x, y, w, h = b[10]
    bar = b[11]
    # The radical and the crossbar of π sometimes touch. Check each arm
    # and the detached second stem inside the radical before suggesting π.
    part = ink.mask[y : y + h, x : x + w]
    stem = b[13]
    if (
        bar[2] > 5 * bar[3]
        and _two_levels(b, (12,), (11,))
        and _two_levels(b, (11,), (10,))
        and bar[0] < _mid(b[12])[0] < bar[0] + bar[2]
        and _mid(stem)[0] < b[14][0] < x + w
        and stem[3] > h * 0.35
        and stem[2] < 0.2 * stem[3]
        and part[: h // 6, w // 3 :].any(axis=0).sum() > 0.50 * w
        and part[-h // 8 :, : w // 3].any()
        and part[h // 3 : 2 * h // 3, w // 4 : w // 2].any(axis=0).sum() > 0.21 * w
        and part[-h // 5 :, w // 3 - 4 : w // 2].any()
        and ink.lean(12, angles=(-24, -18, -12, -6, 0, 6, 12, 18, 24)).count('1') >= 3
    ):
        right = r'\frac{1}{\sqrt{\pi ' + var + '}}'
        return dict(
            kind='handwriting',
            choices=[
                left + op + right
                for op in (
                    r'\approx',
                    '=',
                )
            ],
            prompt='右侧的分子像 1，也可能是 Λ。请检查根号内是否为 π，确认中间是近似还是相等；不符请修改。',
        )
    return dict(
        kind='handwriting',
        fragment=left,
        prompt='已读到负指数和两行括号。请补上右侧关系符、分子和根号内的内容。',
    )


def _left_bend(ink, i):
    """A light left-pointing angle can have a much shorter lower arm."""
    x, y, w, h = ink.boxes[i]
    patch = ink.mask[y : y + h, x : x + w]
    if w < 6 or h < 10:
        return False
    bands = [np.nonzero(p)[1] for p in np.array_split(patch, 6)]
    if any(not a.size for a in bands):
        return False
    return (
        np.median(bands[0]) > 0.5 * w
        and np.median(bands[3]) < 0.38 * w
        and np.median(bands[-1]) - np.median(bands[3]) > 0.07 * w
    )


def _split_k(ink, stem, arm):
    s, a = ink.boxes[stem], ink.boxes[arm]
    return (
        s[3] > 3 * s[2]
        and 0 < a[0] - s[0] < s[3]
        and abs(_mid(s)[1] - _mid(a)[1]) < 0.38 * s[3]
        and _left_bend(ink, arm)
    )


def _lower_sum(ink, stack):
    """Distinguish an E on the baseline from a sum with its own lower row."""
    b = ink.boxes
    if not (
        len(b) == 18
        and _delimiter(ink.mask, b[9], 1) == _delimiter(ink.mask, b[13], -1) == 'pmatrix'
        and _two_levels(b, (3,), (0, 1, 2, 4, 5, 6, 7, 8))
        and _two_levels(b, (11,), (10, 12))
        and b[0][0] < _mid(b[3])[0] < b[8][0] < b[9][0]
        and _split_k(ink, 4, 5)
        and _split_k(ink, 10, 12)
    ):
        return
    # Both underlines must be visible. Do not add the equality by applying
    # a binomial identity or deciding which bound would make it true.
    for bar, angle in ((1, 2), (6, 7)):
        if not (
            _left_bend(ink, angle)
            and b[bar][2] > 1.8 * b[bar][3]
            and b[angle][1] + b[angle][3] <= b[bar][1]
            and abs(b[bar][0] - b[angle][0]) < b[angle][2]
        ):
            return
    if (
        not _two_levels(b, (14,), (15,))
        or min(b[14][2] / b[14][3], b[15][2] / b[15][3]) < 1.6
        or not b[14][0] < _mid(b[15])[0] < b[14][0] + b[14][2]
        or b[17][1] + b[17][3] > _mid(b[16])[1]
        or b[17][0] < b[16][0] + b[16][2]
    ):
        return
    base = ink.symbol(16)
    digits = _vote(ink.lean(0, angles=(-30, -24, -18, -12, -6, 0, 6, 12, 18, 24, 30)), 3)
    if not (base and base.isdigit() and digits and digits.isdigit() and ink.symbol(3) == 'E'):
        return
    # Look for a common variable in the limit, upper cell and exponent.
    upper = [
        set(ink.lean(i, angles=(-30, -24, -18, -12, -6, 0, 6, 8, 12, 16, 18, 22, 24, 28, 30)))
        for i in (8, 11, 17)
    ]
    variables = {s for s in set.intersection(*upper) if re.fullmatch('[a-z]', s)}
    if len(variables) != 1:
        return
    var = variables.pop()
    bounds = ink.lean(0, 1, 2, 4, 5, 6, 7, 8, angles=(-32, -24, -18, -12, -5, 8, 12, 16, 22, 28))
    if sum('k' in s and s.endswith(var) for s in bounds) < 2:
        return
    prefix = r'\sum_{' + digits + r'\le k\le ' + var + '}' + stack(var, 'k') + '=' + base
    return dict(
        kind='handwriting',
        choices=[
            prefix + '^{' + v + '}' for v in sorted({var, 'r'}, key=lambda s: s != var) if v in upper[-1]
        ],
        prompt='下方两处短横可能是 ≤ 的一部分。请核对求和下限、括号内的 k 和末尾指数，特别留意 n 与 r。',
    )


def nested_index(ink, stack):
    """Paired arguments and a tiny column raised above the second factor."""
    b = ink.boxes
    if not (
        len(b) == 22
        and _delimiter(ink.mask, b[3], 1) == 'pmatrix'
        and _delimiter(ink.mask, b[12], 1) == _delimiter(ink.mask, b[15], -1) == 'pmatrix'
        and _two_levels(b, (19,), (21,))
        and b[18][3] > 1.4 * b[19][3]
        and b[20][3] > 1.6 * b[21][3]
        and b[19][2] < b[19][3] * 0.3
        and _mid(b[19])[0] < _mid(b[20])[0]
        and _mid(b[21])[0] < _mid(b[20])[0] + 0.25 * b[20][2]
        and b[16][1] + b[16][3] < b[17][1]
        and _mid(b[20])[1] < _mid(b[17])[1]
        and b[6][3] > 2 * b[6][2]
        and b[6][1] > _mid(b[4])[1]
        and b[11][2] > 3 * b[11][3]
    ):
        return
    # Require two low indices and the same base read independently twice.
    a = ink.symbol(4)
    index = ink.symbol(1, 2)
    digits = [ink.symbol(i) for i in (5, 9)]
    if not (
        a
        and a.isupper()
        and a == ink.symbol(7, 8)
        and index
        and index.isupper()
        and all(s and s.isdigit() for s in digits)
        and _mid(b[5])[1] > _mid(b[4])[1] + b[4][3] * 0.4
        and _mid(b[9])[1] > _mid(b[8])[1] + b[8][3] * 0.4
        and ink.symbol(0) == 'M'
        and ink.read(18) == '('
        and ink.symbol(19) == '1'
    ):
        return
    # One horizontal stroke of the equality touches the closing parenthesis.
    x, y, w, h = b[10]
    if not ink.mask[y : y + h, x + w // 2 : x + w].any(axis=0).all() or not any(
        '=(' in s or ')=' in s for s in ink.words()
    ):
        return
    base = ink.read(12, 13, 14, 15)
    complete = _vote(
        [
            s
            for s, _ in _read_views(
                _piece(ink.core, _union(b[12:18])), ink.reader, heights=(32, 46, 54, 63, 72), minimum=0.55
            )
        ],
        3,
    )
    lower = _vote(ink.lean(21, angles=(-24, -18, -10, 0, 8, 12, 16, 22, 28)), 4)
    if not (
        re.fullmatch(r'\(-\d\)', base)
        and complete
        and complete.startswith(base)
        and re.fullmatch(r'[a-z]{2}', complete[len(base) :])
        and lower
        and lower.isdigit()
    ):
        return
    k, p = complete[len(base) :]
    if ink.symbol(16) != k.upper() or ink.symbol(17) != p.upper():
        return
    # The top digit may instead be a detached k. Require a left-facing
    # return stroke inside the closing bracket before offering that reading.
    x, y, w, h = b[20]
    part = ink.mask[y : y + b[19][3], x : x + w]
    if not (part[:, : w // 3].any() and part[:, w // 2 :].any() and b[19][0] < x and k == 'k'):
        return
    middle = (
        '_{'
        + index
        + '}('
        + ','.join(a + '_{' + d + '}' for d in digits)
        + ')='
        + base
        + '^{'
        + k
        + '}'
        + p
        + '^{'
    )
    return dict(
        kind='handwriting',
        choices=[name + middle + stack(v, lower) + '}' for name in ('M', r'\mu') for v in ('1', k)],
        prompt='首字母可能是 M 或 μ。右上角还有两层小字，请放大确认上格是 1 还是 k，并逐一核对下标。',
    )


def _root_bar(ink, rad, base):
    x, y, w, h = ink.boxes[rad]
    a, t, u, v = ink.boxes[base]
    if not (x < a and a + u <= x + w and y + h * 0.26 < t and t + v <= y + h and w > 24 and h > 30):
        return False
    p = ink.mask[y : y + h, x : x + w]
    return p[: h // 3, w // 4 :].any(axis=0).sum() > 0.47 * w and p[-h // 4 :, : w // 3].any()


def short_board(ink):
    b = ink.boxes
    if not (3 <= len(b) <= 9 and ink.core.height < 110):
        return
    if len(b) == 4 and min(x[3] for x in b) > ink.core.height * 0.5:
        hit = re.fullmatch(r'([a-z])([<>])(\d)(\d)', ink.read())
        if hit and all(ink.read(i) == c for i, c in enumerate(hit.groups())):
            return _suggest(hit[0], '请核对不等号的方向和右侧数字。')
    if len(b) == 5 and _equal_marks(b[1:3]) and _root_bar(ink, 3, 4):
        hit = re.fullmatch(r'([a-z])(?:=)(?:1|√)([a-z])', ink.read())
        if hit and ink.symbol(4) == hit[2] and ink.lean(0).count(hit[1]) >= 2:
            return _suggest(
                hit[1] + r'=\sqrt{' + hit[2] + '}', '右边的长横延伸到了字母上方，请确认根号范围。'
            )
    if len(b) in (6, 8) and _equal_marks(b[3:5]):
        expr = ink.read()
        if not re.fullmatch(r'(?:-\d\d|\d\+\d)=\d(?:-\d)?', expr) or len(expr) + 1 != len(b):
            return
        for i, symbol in enumerate(expr):
            j = i + (i > 3)
            if symbol.isdigit() and (ink.symbol(j) != symbol or b[j][3] < 0.43 * ink.core.height):
                return
            if symbol == '-' and b[j][2] < 2.8 * b[j][3]:
                return
            if symbol == '+' and ink.read(j) not in ('+', '十'):
                return
        return _suggest(expr, '已逐个读数，请特别检查白板反光处的运算符、负号和等号。')


def _mixed_radical(ink):
    b = ink.boxes
    if len(b) != 8 or b[3][2] < 4 * b[3][3] or not _root_bar(ink, 6, 7):
        return
    x, y, w, h = b[3]
    if not (
        b[5][1] + b[5][3] < y < y + h < b[4][1]
        and all(x < _mid(b[i])[0] < x + w for i in (4, 5))
        and b[2][0] + b[2][2] < x
        and b[6][0] > x + w
        and b[1][3] < 0.14 * b[0][3]
        and b[1][1] > _mid(b[0])[1]
    ):
        return
    a, d, p = [ink.symbol(i) for i in (5, 4, 7)]
    head = ink.read(0, 1, 2)
    if (
        all(v and v.isalpha() for v in (a, d, p))
        and re.fullmatch(r'\d\.\d', head)
        and head[0] == ink.symbol(0)
        and head[2] == ink.symbol(2)
        and ink.read(6) == '√' + p
    ):
        return _suggest(
            head + r'\frac{' + a + '}{' + d + r'}\sqrt{' + p + '}',
            '已拆开小数、分数和根号，请确认小数点及三个变量。',
        )


def _power_prime(ink):
    b = ink.boxes
    if not (
        len(b) == 12
        and _equal_marks(b[5:7])
        and b[8][1] + b[8][3] < _mid(b[7])[1]
        and b[11][1] + b[11][3] < _mid(b[9])[1]
        and b[11][2] < 0.4 * b[11][3]
    ):
        return
    hit = re.fullmatch(r"(\d)([a-z])\+(\d)=(\d)\2[′']", ink.read())
    exponent = ink.symbol(8)
    if (
        hit
        and exponent
        and exponent.isalpha()
        and ink.read(3) == '+'
        and all(ink.symbol(i) == s for i, s in zip((0, 4, 7), (hit[1], hit[3], hit[4])))
    ):
        return _suggest(
            hit[0].split('=')[0] + '=' + hit[4] + '^{' + exponent + '}' + hit[2] + r'^{\prime}',
            '等号右侧有一个上标和一个独立的撇号，请核对它们分别属于哪个变量。',
        )


def detached(ink, stack, cross):
    return (
        _indexed_symbol(ink)
        or _crossed_member(ink)
        or _shifted_column(ink, stack, cross)
        or _radical_ratio(ink, stack)
        or _lower_sum(ink, stack)
        or _mixed_radical(ink)
        or _power_prime(ink)
    )
