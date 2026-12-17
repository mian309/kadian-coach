"""Reconstruct sparse pen notation only when layout and OCR support it.

These are transcription candidates, not algebraic rewrites. In particular a
fraction is never inferred by solving an equation or completing a sequence.
"""

from collections import Counter
import re

import cv2
import numpy as np
from PIL import ImageOps

from .formula_handwriting import _read_views, _suggest
from .formula_marks import _loop
from .formula_pen import _equal_marks, _mid, _piece, glyph
from .formula_structure import tight_crop


def _union(boxes):
    x = min(b[0] for b in boxes)
    y = min(b[1] for b in boxes)
    return x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y


def _inverse(base, minus, one, *, confirmed_stem=False):
    x, y, w, h = base
    return (
        minus[0] >= x + 0.72 * w
        and minus[2] >= 1.35 * minus[3]
        and minus[0] + minus[2] < one[0]
        and one[2] <= (0.45 if confirmed_stem else 0.32) * one[3]
        and one[1] <= _mid(minus)[1] <= one[1] + one[3]
        and 0.15 * h < one[3] < 0.76 * h
        and _mid(one)[1] < y + 0.27 * h
    )


def _calls(boxes, char, words, views):
    # A raised dash and a distinct vertical mark precede the argument.
    if len(boxes) < 9 or not _equal_marks(boxes[6:8]) or not _inverse(*boxes[:3]):
        return
    base, _, _, left, arg, right = boxes[:6]
    if not (min(left[3], right[3]) > arg[3] and min(left[3], right[3]) > base[3] * 0.45):
        return
    names = [m.groups() for s in words if (m := re.match(r"([A-Za-z])['′]?\(([a-z])\)=", s))]
    if len(names) < 2 or len(set(names)) != 1:
        return
    name, letter = names[0]
    if views([base], 0.70).count(name) < 2 or (char(arg) or '').lower() != letter:
        return
    lhs = name + '^{-1}(' + letter + ')='
    rhs = boxes[8:]
    if len(rhs) == 2:
        root, radicand = rhs
        if (
            not any('√' + letter in s for s in words)
            or char(radicand) != letter
            or not root[0] < radicand[0] < root[0] + root[2]
            or root[1] >= radicand[1]
            or root[3] < 1.25 * radicand[3]
        ):
            return
        return lhs + r'\sqrt{' + letter + '}'
    rules = [b for b in rhs if b[2] > 5 * b[3]]
    if len(rules) != 1:
        return
    (rule,) = rules
    x, y, w, h = rule
    above = [b for b in rhs if b[1] + b[3] < y]
    below = [b for b in rhs if b[1] > y + h]
    if len(above) != 1 or len(below) != 4 or len(rhs) != 6:
        return
    if any(not x - 0.1 * w <= _mid(b)[0] <= x + 1.1 * w for b in above + below):
        return
    top = char(above[0])
    denom = [s.split('=')[-1] for s in words if '=' in s]
    readings = [s for s in denom if re.fullmatch(r'[a-zA-Z]\([a-z]\)', s)]
    if not top or len(readings) < 2 or len(set(readings)) != 1:
        return
    bottom = readings[0]
    if (
        char(below[0]) == bottom[0]
        and (char(below[2]) or '').lower() == bottom[2]
        and min(below[1][3], below[3][3]) > below[2][3]
    ):
        return lhs + r'\frac{' + top + '}{' + bottom + '}'


def _powers(boxes, char, words):
    # Match a parenthesised product to the actual bases. Merge disconnected
    # pen strokes only when they substantially overlap on the horizontal axis.
    names = [
        s[1:-1] for word in words if re.fullmatch(r'\([A-Z]{2,8}\)', s := re.sub(r"['′²0-9⁻]", '', word))
    ]
    if len(names) < 2 or len(set(names)) != 1:
        return
    height = min(boxes[0][3], boxes[-1][3])
    bases = []
    for b in boxes[1:-1]:
        if b[3] >= 0.63 * height:
            if bases and b[0] < bases[-1][0][0] + bases[-1][0][2] + 0.04 * height and not bases[-1][1]:
                bases[-1][0] = _union([bases[-1][0], b])
            else:
                bases.append([b, []])
        elif bases:
            bases[-1][1].append(b)
        else:
            return
    if len(bases) != len(names[0]) or not any(s for _, s in bases):
        return
    result = '('
    for letter, (b, sup) in zip(names[0], bases):
        if char(b) != letter:
            return
        result += letter
        if not sup:
            continue
        if len(sup) == 2 and _inverse(b, *sup):
            result += '^{-1}'
        elif len(sup) == 1 and _mid(sup[0])[1] < b[1] + 0.2 * b[3] and sup[0][0] >= b[0] + b[2]:
            exponent = char(sup[0])
            if not exponent or not exponent.isdigit():
                return
            result += '^{' + exponent + '}'
        else:
            return
    return result + ')'


def _operator(core, boxes, char, words):
    if len(boxes) < 8 or not _equal_marks(boxes[-3:-1]) or len(set(words)) != 1:
        return
    match = re.fullmatch(r'([A-Z])\[([a-z])\]=([a-z])', words[0])
    if not match:
        return
    base = _union(boxes[:-7])
    power, left, arg, right = boxes[-7:-3]
    if (
        power[0] >= base[0] + base[2]
        and _mid(power)[1] < base[1] + 0.21 * base[3]
        and power[3] < 0.45 * base[3]
        and min(left[3], right[3]) > arg[3]
        and _loop(core, power)
        and (char(base), char(arg), char(boxes[-1])) == match.groups()
    ):
        return match[1] + '^{0}' + words[0][1:]


def _indexed_sum(core, boxes, views, char):
    first = views(boxes[:4], 0.78)
    if len(set(first)) != 1 or not (m := re.fullmatch(r'([a-z])=([a-z])', first[0])):
        return
    terms = []
    i = 3
    while i < len(boxes):
        if i == 3:
            name = m[2]
        else:
            if i + 2 >= len(boxes):
                return
            op = boxes[i]
            if not 0.7 < op[2] / op[3] < 1.5:
                return
            readings = views(boxes[i : i + 2], 0.45)
            if not readings or not any(s.startswith('⊕') for s in readings):
                return
            name = readings[0][-1]
            if not name.islower() or any(s not in ('⊕' + name, '#' + name) for s in readings):
                return
            mask = (np.asarray(_piece(core, op)) < 118).astype('uint8')
            outlines, tree = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
            if (
                tree is None
                or sum(
                    cv2.contourArea(c) > 0.05 * mask.size and t[3] != -1 for c, t in zip(outlines, tree[0])
                )
                < 2
            ):
                return
            i += 1
        base = boxes[i]
        i += 1
        if i == len(boxes) or base[3] < core.height * 0.58:
            return
        sign = ''
        if boxes[i][2] > 3 * boxes[i][3]:
            if (
                i + 1 == len(boxes)
                or not boxes[i + 1][1] <= _mid(boxes[i])[1] <= boxes[i + 1][1] + boxes[i + 1][3]
            ):
                return
            sign = '-'
            i += 1
        digit = boxes[i]
        i += 1
        if not (0.17 * base[3] < digit[3] < 0.46 * base[3] and _mid(digit)[1] > base[1] + 0.55 * base[3]):
            return
        value = char(digit)
        if not value or not value.isdigit():
            # Open oval with a small gap: require a loop after closing the gap.
            ink = (np.asarray(_piece(core, digit)) < 118).astype('uint8')
            size = int(0.36 * digit[3]) | 1
            filled = cv2.morphologyEx(np.pad(ink, size), cv2.MORPH_CLOSE, np.ones((size, size), 'uint8'))
            contours, tree = cv2.findContours(filled, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
            if tree is None or not any(
                t[3] != -1 and cv2.contourArea(c) > 0.27 * ink.size for c, t in zip(contours, tree[0])
            ):
                return
            value = '0'
        terms.append(name + '_{' + sign + value + '}')
    if len(terms) >= 2:
        return m[1] + '=' + r'\oplus '.join(terms)


def _scaled_group(boxes, views, char, words):
    """A detached scalar fraction followed by a parenthesised indexed sum."""
    if len(boxes) < 13 or not any(re.search(r'\([a-z].*\+[a-z].*\)', s) for s in words):
        return
    left, right = boxes[-7], boxes[-1]
    a, i, plus, b, j = boxes[-6:-1]
    if min(left[3], right[3]) < 1.2 * max(a[3], b[3]) or min(a[3], b[3]) <= plus[3]:
        return
    if any(d[3] > 0.6 * x[3] or _mid(d)[1] < _mid(x)[1] + 0.35 * x[3] for x, d in ((a, i), (b, j))):
        return
    before = boxes[:-7]
    x, y, w, h = max(before[-3:], key=lambda p: p[2] / p[3])
    if w < 2.5 * h or not _equal_marks(before[-5:-3]):
        return
    top = [p for p in before[-3:] if p[1] + p[3] < y]
    bottom = [p for p in before[-3:] if p[1] > y + h]
    if len(top) != 1 or len(bottom) != 1 or not all(x < _mid(p)[0] < x + 1.1 * w for p in top + bottom):
        return
    if before[-6][3] > 0.58 * before[0][3] or _mid(before[-6])[1] < _mid(before[0])[1] + 0.25 * before[0][3]:
        return
    lhs = [s for s, n in Counter(views(before[:-5], 0.7)).items() if n >= 2 and re.fullmatch('[A-Z][a-z]', s)]
    if not lhs or sum(s.startswith(lhs[0] + '=') for s in words) < 2 or char(before[-6]) != lhs[0][1]:
        return
    numerator = char(top[0])
    den = views(bottom, 0.6)
    if not numerator or not numerator.isdigit() or len(set(den)) != 1 or den[0] not in list('123456789'):
        return
    first, second = char(a), char(b)
    if not first or not second or not first.islower() or not second.islower():
        return
    index = char(i)
    tail = [m[1] for s in words if (m := re.search(r'\+' + second + r'([0-9])\)$', s))]
    if not index or not index.isdigit() or len(tail) < 2 or len(set(tail)) != 1:
        return
    return (
        lhs[0][0]
        + '_{'
        + lhs[0][1]
        + r'}=\frac{'
        + numerator
        + '}{'
        + den[0]
        + '}('
        + first
        + '_{'
        + index
        + '}+'
        + second
        + '_{'
        + tail[0]
        + '})'
    )


def _polynomial_fraction(boxes, views, char, words):
    # A term with a raised power can extend past the end of a short bar.
    if len(boxes) != 8 or not any(s.startswith('1+') for s in words):
        return
    one, plus, letter, another = boxes[:4]
    if one[2] > 0.2 * one[3] or not all(b[3] > 0.55 * letter[3] for b in (plus, another)):
        return
    prefix = [s.replace('|', '1') for s in views(boxes[:4], 0.75)]
    head = [s for s, n in Counter(prefix).items() if n >= 2 and re.fullmatch(r'1\+[a-z]\+', s)]
    if not head or (char(letter) or '').lower() != head[0][2]:
        return
    rules = [b for b in boxes[4:] if b[2] > 5 * b[3]]
    if len(rules) != 1:
        return
    x, y, w, h = rules[0]
    above = [b for b in boxes[4:] if b[1] + b[3] < y]
    below = [b for b in boxes[4:] if b[1] > y + h]
    if len(above) != 2 or len(below) != 1 or not x < _mid(below[0])[0] < x + w:
        return
    var, power = above
    if not (
        x < _mid(var)[0] < x + w
        and power[0] > var[0] + 0.8 * var[2]
        and _mid(power)[1] < var[1] + 0.25 * var[3]
        and power[3] < var[3] * 0.6
    ):
        return
    numerator = [s for s in views(above, 0.4) if re.fullmatch(r'[A-Za-z][0-9]', s)]
    den = char(below[0])
    if (
        len(numerator) >= 2
        and len(set(numerator)) == 1
        and den
        and den in '123456789'
        and char(var) == numerator[0][0]
        and numerator[0][0].lower() == head[0][2]
    ):
        return head[0] + r'\frac{' + head[0][2] + '^{' + numerator[0][1] + '}}{' + den + '}'


def _dotted(pair):
    """A short mark over a narrow stem. Size and alignment separate i/j from 1."""
    dot, stem = sorted(pair, key=lambda b: b[1])
    if (
        dot[1] + dot[3] >= stem[1]
        or dot[3] > 0.3 * stem[3]
        or dot[2] > 0.65 * stem[3]
        or stem[1] - dot[1] > 1.7 * stem[3]
        or abs(_mid(dot)[0] - _mid(stem)[0]) > 0.32 * stem[3]
    ):
        return
    if stem[2] < 0.5 * stem[3]:
        return 'i'
    if stem[2] < 0.86 * stem[3]:
        return 'j'


def _dotted_indices(core, boxes, views, words, reader):
    # Reconstruct two depths of subscripts, provided the same stem is
    # corroborated on each side. Preserve the case of all main symbols.
    if len(boxes) < 12:
        return
    full = [
        m.groups()
        for s in words
        if (m := re.fullmatch(r'([A-Za-z])([ij])\(([A-Za-z])\)=([A-Za-z])([A-Za-z])([ij])', s))
    ]
    if len(full) >= 2 and len(set(full)) == 1:
        name, left, arg, base, sub, right = full[0]
        eq = next((j for j in range(6, len(boxes) - 5) if _equal_marks(boxes[j : j + 2])), None)
        if eq is None or _dotted(boxes[1:3]) != left or _dotted(boxes[-2:]) != right:
            return
        main = _union(boxes[eq + 2 : -3])
        lower = boxes[-3]
        if (
            _mid(_union(boxes[1:3]))[1] <= _mid(boxes[0])[1] + 0.28 * boxes[0][3]
            or not 0.25 < lower[3] / main[3] < 0.7
            or lower[1] < main[1] + 0.32 * main[3]
            or _mid(_union(boxes[-2:]))[1] < lower[1] + 0.81 * lower[3]
        ):
            return
        if (
            views(boxes[:eq], 0.6).count(name + left + '(' + arg + ')') >= 2
            and views(boxes[eq:], 0.6).count('=' + base + sub + right) >= 2
        ):
            return name + '_{' + left + '}(' + arg + ')=' + base + '_{' + sub + '_{' + right + '}}'
    # Paired indices on the left, two distinct raised marks on the right.
    # Require the separator and the multiplication dot to be separate ink.
    if len(boxes) != 15 or not _equal_marks(boxes[6:8]):
        return
    first, second = boxes[8], boxes[12]
    sep = boxes[11]
    if not (
        max(sep[2:]) < 0.28 * min(first[3], second[3])
        and 0.5 < sep[2] / sep[3] < 1.9
        and abs(_mid(sep)[1] - _mid(first)[1]) < first[3] * 0.25
    ):
        return
    mark = max(boxes[1:6], key=lambda b: b[2])
    parts = [b for b in boxes[1:6] if b != mark]
    if mark[1] < boxes[0][1] + boxes[0][3] or mark[3] > 0.25 * boxes[0][3]:
        return
    u, v = _dotted(parts[:2]), _dotted(parts[2:])
    if not u or not v or _dotted(boxes[9:11]) != u or _dotted(boxes[13:]) != v:
        return
    if any(_mid(_union(group))[1] >= base[1] for base, group in [(first, boxes[9:11]), (second, boxes[13:])]):
        return
    if views(boxes[1:6], 0.60).count(u + v) < 2:
        return
    extra = _read_views(core, reader, heights=(56, 120, 170, 192), minimum=0.60)
    evidence = [s for s, _ in extra] + words
    bases = [s[0] for s in evidence if re.match(r'[a-z]' + u + v + '=', s)]
    if len(bases) < 2 or len(set(bases)) != 1:
        return
    factors = []
    for b in [first, second]:
        guesses = views([b], 0.8)
        if len(set(guesses)) != 1 or not re.fullmatch('[a-zA-Z]', guesses[0]):
            return
        factors.append(guesses[0].lower())
    a, b = factors
    if not any(re.search('=' + a + r"['′i]?\." + b, s) for s in evidence):
        return
    return bases[0] + '_{' + u + ',' + v + '}=' + a + '^{' + u + r'}\cdot ' + b + '^{' + v + '}'


def ink_expressions(image, reader):
    if not (380 <= image.width <= 1500 and 120 <= image.height <= 700 and image.width > 1.35 * image.height):
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    if sum(gray.histogram()[210:]) < 0.87 * gray.width * gray.height:
        return
    core = tight_crop(gray)
    if not core or core.height < 120:
        return
    mask = (np.asarray(core) < 118).astype('uint8')
    stats = cv2.connectedComponentsWithStats(mask, 8)[2][1:]
    if not 3 <= len(stats) <= 35 or not 0.012 < mask.mean() < 0.11:
        return
    boxes = sorted(tuple(map(int, p[:4])) for p in stats if p[4] >= 12)
    if len(boxes) != 3 and (
        image.width <= 1.8 * image.height
        or not 5 <= len(boxes) <= 20
        or (
            min(b[3] for b in boxes) > 0.32 * core.height
            and not (boxes[1][3] > 0.75 * core.height and boxes[-1][3] > 0.75 * core.height)
        )
    ):
        return

    def views(parts, threshold):
        crop = _piece(core, _union(parts))
        return [s for s, _ in _read_views(crop, reader, minimum=threshold)]

    def char(box):
        return glyph(core, box, reader)

    words = views(boxes, 0.50)
    if not words:
        return
    result = None
    if any('⊕' in s for s in words) and _equal_marks(boxes[1:3]):
        result = _indexed_sum(core, boxes, views, char)
    elif any('[' in s for s in words):
        result = _operator(core, boxes, char, words)
    elif any(s.startswith('(') for s in words):
        result = _powers(boxes, char, words)
    elif any('=' in s for s in words):
        result = (
            _calls(boxes, char, words, views)
            or _scaled_group(boxes, views, char, words)
            or _dotted_indices(core, boxes, views, words, reader)
        )
    elif any('+' in s for s in words):
        result = _polynomial_fraction(boxes, views, char, words)
    if not result:
        from .ink_joined import recover

        result = recover(core, boxes, views, words, reader)
    if result:
        if any(name in result for name in ('sin', 'cos', 'tan', 'log', 'ln')):
            return _suggest(result, '已保留函数和括号，请核对字母、数字以及函数的作用范围。')
        if r'\beta' in result:
            return _suggest(result, '符号下方有延伸笔画，请对照原图核对 β 和 B，以及不等号的方向。')
        if r'\epsilon' in result:
            return _suggest(result, '请按原稿确认 ε、∈ 或 E，以及 R 与 B。点和竖笔暂按下标处理。')
        return _suggest(result, '已按笔画位置拆出上下标和分式。请检查指数的负号、大小写和分数线覆盖范围。')
