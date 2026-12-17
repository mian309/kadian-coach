"""Spatial checks for touching stems. Never infer an answer from an equation."""

from collections import Counter
import re

import cv2
import numpy as np
from PIL import Image, ImageOps

from .formula_handwriting import _read_views
from .formula_pen import _equal_marks, _mid, _piece
from .formula_structure import tight_crop


def _vote(words, count=2):
    if words:
        text, n = Counter(words).most_common(1)[0]
        if n >= count:
            return text


def _slants(core, box, angles, reader):
    # Only try lean compensation on isolated script components.
    if not 12 <= min(box[2:]) <= 220 or max(box[2:]) > 300:
        return []
    crop = _piece(core, box)
    out = []
    for angle in angles:
        turn = crop.rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        hit = reader(ImageOps.expand(turn.convert('RGB'), 8, fill='white'), False)
        if len(hit) == 1 and 0.45 <= hit[0][1] <= 1:
            out.append(hit[0][0])
    return out


def _detached(core, box, reader):
    piece = tight_crop(_piece(core, box))
    if piece:
        return _vote([s for s, _ in _read_views(piece, reader, minimum=0.85)], 3)


def _split_power(core, box, reader):
    """Find the narrow neck between a base on the left and a high digit."""
    x, y, w, h = box
    if h < 65 or not 0.35 < w / h < 1.6:
        return
    mask = np.asarray(_piece(core, box)) < 118
    # A thin arm joins the two shapes; require ink to switch sides at the
    # junction. Check two cuts so a single aliased pixel cannot select a power.
    cuts = []
    for frac in (0.32, 0.36, 0.40, 0.44, 0.48):
        j = int(h * frac)
        lower = np.nonzero(mask[j + int(h * 0.08) :])[1]
        upper = np.nonzero(mask[: j - int(h * 0.09)])[1]
        if not lower.size or not upper.size:
            continue
        if np.min(upper) < 0.23 * w or np.max(lower) > 0.76 * w:
            continue
        cuts.append(j)
    if len(cuts) < 2:
        return
    j = cuts[len(cuts) // 2]
    base = _detached(core, (x, y + j, int(w * 0.54), h - j), reader)
    exp = _detached(core, (x + int(w * 0.35), y, w - int(w * 0.35), j), reader)
    if base and exp and re.fullmatch('[A-Za-z]', base) and re.fullmatch('[0-9]', exp):
        return base, exp


def _call(core, boxes, views, words, reader):
    # Missing closing parenthesis attached to the argument. Verify the
    # curved stroke, the variable cropped away from it, and the call prefix.
    if len(boxes) < 9 or not _equal_marks(boxes[3:5]):
        return
    name, opening, joined = boxes[:3]
    if min(name[3], opening[3], joined[3]) < 0.62 * core.height:
        return
    x, y, w, h = joined
    # Neighbouring brackets often overlap the bounding box.
    pen = _largest(core, joined)
    if not (
        pen[: h // 3, 2 * w // 3 :].any()
        and not pen[: h // 3, : w // 2].any()
        and pen[h // 2 :, : w // 2].any()
    ):
        return
    func = _vote(views([name], 0.65))
    arg = _detached(core, (x, y, int(0.75 * w), h), reader)
    if not func or not re.fullmatch('[a-zA-Z]', func) or not arg or not re.fullmatch('[a-z]', arg):
        return
    if not any(s.startswith(func) and arg in s.split('=')[0] for s in words):
        return
    rhs = boxes[5:]
    power = _split_power(core, rhs[-1], reader)
    if not power or power[0] != arg:
        return
    # A joined power often reads as a single unrelated character. Require a
    # second reading with its neighbouring term before using either piece.
    tail = views(rhs[-3:], 0.56)
    ending = ''.join(power)
    if sum(s.endswith('+' + ending) for s in tail) < 2:
        return
    first = _vote(
        [
            s.split('=')[1].split(arg + '+')[0] + arg
            for s in words
            if s.count('=') == 1 and arg + '+' in s.split('=')[1]
        ]
    )
    if not first or not re.fullmatch(r'[0-9]+(?:\+[0-9]+)*[a-z]', first) or len(first) != len(rhs) - 2:
        return
    for token, b in zip(first, rhs[:-2]):
        if token == '+':
            if b[3] > 0.56 * core.height or b[3] < 0.12 * core.height:
                return
        elif _vote(views([b], 0.6)) != token:
            return
    return func + '(' + arg + ')=' + first + '+' + power[0] + '^{' + power[1] + '}'


def _largest(core, box):
    roi = (np.asarray(_piece(core, box)) < 118).astype('uint8')
    _, labels, stats, _ = cv2.connectedComponentsWithStats(roi, 8)
    return labels == (np.argmax(stats[1:, 4]) + 1) if len(stats) > 1 else roi.astype(bool)


def _joined_slash(core, b):
    """A descending division stroke with a separate upright start to its left."""
    x, y, w, h = b
    if not 0.38 < w / h < 1.25:
        return False
    m = _largest(core, b)
    top = np.nonzero(m[: h // 4])[1]
    bottom = np.nonzero(m[3 * h // 4 :])[1]
    if not top.size or not bottom.size or not np.any(top > 0.8 * w) or not np.any(top < 0.53 * w):
        return False
    if np.median(bottom) > 0.34 * w:
        return False
    # Require a near-vertical upper stem and a continuous oblique stroke.
    return (
        np.any(m[: h // 2, : w // 2], axis=1).mean() > 0.8
        and np.mean(
            [
                np.any(m[k, max(0, int(w * (1 - k / h - 0.23))) : int(w * (1 - k / h + 0.25)) + 1])
                for k in range(h // 5, h)
            ]
        )
        > 0.90
    )


def _decay(core, boxes, views, words):
    # A function, a subscripted coefficient, and a power containing a
    # subscripted ratio. All letter names come from the image.
    if len(boxes) < 14 or len(boxes) > 18:
        return
    call = _vote(views(boxes[:4], 0.85))
    if not call or not (m := re.fullmatch(r'([a-zA-Z])\(([a-z])\)', call)):
        return
    func, arg = m.groups()
    if sum(s.startswith(call + '=') for s in words) < 2:
        return
    e = boxes[4:6]
    if any(b[2] < 1.8 * b[3] for b in e) or abs(e[0][0] - e[1][0]) > max(b[2] for b in e) * 0.6:
        return
    coefficient = boxes[6:-8]
    if not 1 <= len(coefficient) <= 3 or max(b[3] for b in coefficient) < 0.52 * core.height:
        return
    c = _vote(views(coefficient, 0.7))
    if c and c.endswith('.') and boxes[-8][0] < max(b[0] + b[2] for b in coefficient):
        c = c[:-1]
    index, base, minus, num, slash, den, joint, last = boxes[-8:]
    if not c or not re.fullmatch('[A-Za-z]', c) or not any(call + '=' + c in s for s in words):
        return
    if (
        _mid(index)[1] < _mid(base)[1] + 0.28 * base[3]
        or index[3] > 0.58 * base[3]
        or minus[2] < 3 * minus[3]
        or _mid(minus)[1] > base[1]
        or max(_mid(b)[1] for b in [num, den, slash]) >= _mid(base)[1]
        or last[1] < den[1] + den[3]
        or joint[1] <= den[1]
        or not _joined_slash(core, joint)
    ):
        return
    ratio = _vote(views(boxes[-5:], 0.65))
    if not ratio or not re.fullmatch('[a-z]/[a-z]', ratio) or _vote(views([num], 0.62)) != ratio[0]:
        return
    digits = [_vote(views([b], 0.78)) for b in (index, base, last)]
    if not all(t and re.fullmatch('[0-9]', t) for t in digits) or digits[-1] == '0':
        return
    return call + '=' + c + '_{' + digits[0] + '}' + digits[1] + '^{-' + ratio + '_{1/' + digits[-1] + '}}'


def _script_pair(core, boxes, views, reader):
    # Matching signed powers on a base and a parenthesised expression.
    from .pen_expressions import _inverse, _union

    if len(boxes) < 12 or len(boxes) > 15:
        return
    before = boxes[:-8]
    if len(before) < 5:
        return
    mark = before[-3]
    wide = 0.32 * mark[3] < mark[2] < 0.45 * mark[3] and _vote(views([mark], 0.9)) == '1'
    if not _inverse(_union(before[:-4]), before[-4], mark, confirmed_stem=wide):
        return
    eq = before[-2:]
    if not _equal_marks(eq):
        return
    left, base, stem, lo, hi, right, dash, one = boxes[-8:]
    if not _inverse(right, dash, one) or min(left[3], right[3]) < core.height * 0.7:
        return
    if _mid(lo)[1] < _mid(stem)[1] + 0.36 * stem[3] or _mid(hi)[1] >= stem[1] or hi[1] + hi[3] >= lo[1]:
        return
    if abs(_mid(lo)[0] - _mid(hi)[0]) > max(lo[2], hi[2]) * 0.45:
        return
    a = _vote(views(before[:-4], 0.75))
    b = _vote(views([base, stem], 0.75))
    if not a or not b or not a.isalpha() or len(a) != 1 or not b.isalpha() or len(b) != 1:
        return
    bottom = _vote(_slants(core, lo, (0, 8, 16), reader))
    top = _vote(views([hi], 0.8))
    if not top or not bottom or not re.fullmatch('[a-z]', bottom):
        return
    if top == 'G':
        # A cursive lower-case a has a vertical terminal below the bowl.
        # A G has no isolated descender. Don't flip case on context alone.
        ink = np.asarray(_piece(core, hi)) < 118
        end = np.nonzero(ink[4 * hi[3] // 5 :])[1]
        if (
            not end.size
            or np.ptp(end) > 0.24 * hi[2]
            or np.median(end) < 0.5 * hi[2]
            or 'a' not in _slants(core, hi, (26, 30), reader)
        ):
            return
        top = 'a'
    if re.fullmatch('[a-z]', top):
        return a + '^{-1}=(' + b + '_{' + bottom + '}^{' + top + '})^{-1}'


def _indexed_symbol(core, boxes, views, words, reader):
    """Separate a dotted index, a curved epsilon and a raised letter.
    Ambiguous pen shapes must agree with both the full line and local views.
    """
    from .pen_expressions import _dotted, _union

    if len(boxes) != 8:
        return
    variable, number, dot, stem, symbol, bowl, upright, raised = boxes
    dotted = _dotted((dot, stem))
    if (
        not dotted
        or _mid(number)[1] < _mid(variable)[1] + 0.38 * variable[3]
        or _mid(stem)[1] < _mid(variable)[1] + 0.35 * variable[3]
        or max(number[3], stem[3]) > 0.65 * variable[3]
        or _mid(raised)[1] > _mid(bowl)[1] - 0.12 * bowl[3]
        or raised[3] > 0.85 * bowl[3]
    ):
        return
    head = _vote(views(boxes[:4], 0.8))
    power = _vote(views([raised], 0.92))
    if not (
        head
        and power
        and re.fullmatch('[A-Za-z][0-9]' + dotted, head)
        and re.fullmatch('[A-Za-z]', power)
        and _vote(views([variable], 0.88)) == head[0]
        and _vote(views([number], 0.88)) == head[1]
    ):
        return
    if _vote(views([symbol], 0.8)) != 'E':
        return
    # Cursive epsilon has two arcs meeting inside the glyph, unlike a straight E.
    arc = _largest(core, symbol)
    h, w = arc.shape
    if (
        arc[: h // 10, : w // 6].any()
        or arc[h * 2 // 5 : h // 2, : w // 8].any()
        or not arc[h // 3 : h // 2, w // 3 : 2 * w // 3].any()
        or not arc[2 * h // 3 :, : w // 6].any()
        or not arc[3 * h // 4 :, 3 * w // 4 :].any()
    ):
        return
    # A detached stem with an open leg cannot close the lower bowl of B.
    if upright[2] > 0.18 * bowl[2] or upright[3] < 0.65 * bowl[3]:
        return
    pen = _largest(core, bowl)
    end = np.nonzero(pen[4 * bowl[3] // 5 :])[1]
    if not end.size or end.min() < 0.6 * bowl[2]:
        return
    base = _vote(_slants(core, _union([bowl, upright]), (12, 18, 24), reader), 3)
    if base != 'R' or sum(s in (head + 'EB' + power, head + 'ER' + power) for s in words) < 2:
        return
    return head[0] + '_{' + head[1:] + '}\\epsilon ' + base + '^{' + power + '}'


def _continuous(core, boxes, views, words, reader):
    # A joined function such as f(xlogx). Do not invent a missing closing
    # bracket, or guess letters in the absence of two agreeing crops.
    if not 5 <= len(boxes) <= 12:
        return
    value = _vote(words, 3)
    if (
        value
        and re.fullmatch(r'[A-Za-z]\([a-z]?(?:log|ln|sin|cos|tan)[a-z]\)', value)
        and min(boxes[1][3], boxes[-1][3]) > 0.72 * core.height
        and _vote(views([boxes[0]], 0.75), 3) == value[0]
        and _vote(views(boxes[1:], 0.88), 3) == value[1:]
    ):
        return value
    # Handwritten beta has a descender below the two lobes. Ask the reader
    # for a second view before distinguishing this from Latin B.
    first = boxes[0]
    if (
        not 5 <= len(boxes) <= 10
        or first[3] < core.height * 0.88
        or sum(bool(re.fullmatch(r'B[<>]-?\d\.\d+', s)) for s in words) < 2
    ):
        return
    rhs = _vote(views(boxes[1:], 0.93), 3)
    if not rhs or words.count('B' + rhs) < 2 or _vote(views([first], 0.65)) != 'B':
        return
    glyph = _largest(core, first)
    h, w = glyph.shape
    if (
        not glyph[2 * h // 3 :, : w // 4].any()
        or glyph[2 * h // 3 :, w // 4 :].any()
        or not glyph[h // 2 : 2 * h // 3, 3 * w // 4 :].any()
    ):
        return
    if 'β' in _slants(core, first, (-24, -20, -16), reader):
        return r'\beta' + rhs


def _short_index(boxes, views, words):
    if len(boxes) != 3:
        return
    first, second, low = boxes
    if (
        not 0.8 < first[3] / second[3] < 1.25
        or _mid(low)[1] < _mid(second)[1] + 0.44 * second[3]
        or low[3] > 0.78 * second[3]
        or low[0] < second[0] + second[2]
        or low[1] >= second[1] + second[3]
    ):
        return
    parts = [_vote(views([part], 0.8)) for part in boxes]
    if any(not v for v in parts):
        return
    value = ''.join(parts)
    if re.fullmatch('[A-Z]{2}[a-z]', value) and words.count(value) >= 2:
        return value[:2] + '_{' + value[2] + '}'


def _trig(core, boxes, views, words):
    if not 9 <= len(boxes) <= 12:
        return
    line = _vote(words)
    if not line or not (m := re.fullmatch(r'(\d)(sin|cos|tan)\(([a-z])/(\d)\)', line)):
        return
    multiple, func, arg, den = m.groups()
    left, var, slash, digit, right = boxes[-5:]
    if (
        min(left[3], right[3]) < core.height * 0.82
        or slash[3] < core.height * 0.6
        or _vote(views([digit], 0.92)) != den
        or _vote(views([boxes[0]], 0.92)) != multiple
    ):
        return
    # Disambiguate 2 vs z using the isolated denominator. Check for an
    # oblique division mark, not a horizontal fraction or two rows.
    m = _largest(core, slash)
    h, w = m.shape
    if not m[: h // 3, 2 * w // 3 :].any() or not m[2 * h // 3 :, : w // 3].any():
        return
    if sum(s.startswith(multiple + func + '(' + arg + '/') for s in words) >= 3:
        return line


def recover(core, boxes, views, words, reader):
    if len(boxes) == 3:
        return _short_index(boxes, views, words)
    if not any('=' in word for word in words):
        if answer := _continuous(core, boxes, views, words, reader):
            return answer
        if answer := _trig(core, boxes, views, words):
            return answer
        return _indexed_symbol(core, boxes, views, words, reader)
    if len(boxes) >= 9 and _equal_marks(boxes[3:5]):
        return _call(core, boxes, views, words, reader)
    if len(boxes) >= 12:
        return _decay(core, boxes, views, words) or _script_pair(core, boxes, views, reader)
