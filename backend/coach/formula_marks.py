"""Check a short handwritten reading against individual marks, before accepting it."""
import re

import cv2
import numpy as np
from PIL import ImageFilter

from .formula_structure import tight_crop


def _crop(core, box):
    x, y, w, h = box
    return core.crop((x, y, x+w, y+h))


def _loop(core, box):
    mask = (np.asarray(_crop(core, box)) < 118).astype('uint8')
    outlines, tree = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    return tree is not None and sum(
        .28 < cv2.contourArea(c)/mask.size < .85
        for c, t in zip(outlines, tree[0]) if t[3] != -1
    ) == 1


def _glyph(core, box, read, threshold=.90):
    views = read(_crop(core, box), (48, 68), minimum=threshold)
    if len(views) == 2 and views[0][0] == views[1][0] and min(v[1] for v in views) >= threshold:
        return views[0][0]


def _equal(pair):
    (x, y, w, h), (a, b, c, d) = pair
    return (w >= 1.5*h and c >= 1.5*d and abs(x-a) < max(w, c)*.5
            and abs(y-b) >= min(h, d) and .45 < w/c < 2.2)


def _review(value, prompt):
    return dict(kind='handwriting', candidate=value, prompt=prompt)


def _ruled_zero(core, boxes, readings, read):
    # A horizontal page ruling may intersect the bottom of the letter.
    # Only ignore small marginal marks, never an interior dot or minus.
    if not readings or min(p for _, p in readings) < .97 or len({s for s, _ in readings}) != 1:
        return
    text = readings[0][0]
    if not re.fullmatch('[a-z]=0', text):
        return
    height = core.height
    inside = [b for b in boxes if not (b[3] < .15*height and
              (b[1] == 0 or b[1]+b[3] >= .88*height or (b[3]<.04*height and b[1] >= .8*height)))]
    if len(inside) != 4 or not _equal(inside[1:3]):
        return
    left, top, bottom, zero = inside
    if not (left[2]+left[0] <= min(top[0], bottom[0])+height*.03
            and max(b[0]+b[2] for b in (top, bottom)) < zero[0]
            and min(left[3], zero[3]) > .35*height and _loop(core, zero)):
        return
    letter = _glyph(core, left, read)
    digit = _glyph(core, zero, read)
    if letter and letter.lower() == text[0] and digit == '0':
        return dict(method='handwritten-line', text=text)


def _possible_sign(core, boxes, read):
    # Three short parallel slanted strokes between two stems can be an
    # equals sign and a lost minus. A detached digit cap is not a sign.
    tall = [b for b in boxes if b[3] > .32*core.height]
    if not 2 <= len(tall) <= 3:
        return
    left, right = tall[-2:]
    bars = [b for b in boxes if b[0] >= left[0]+left[2] and b[0]+b[2]*.5 < right[0]]
    if len(bars) != 3 or not _equal(bars[:2]):
        return
    x, y, w, h = bars[2]
    if (x < max(a+c for a, _, c, _ in bars[:2]) or w < 1.45*h or
            not right[1] <= y+h <= right[1]+right[3]):
        return
    slopes = []
    for box in bars:
        points = np.argwhere(np.asarray(_crop(core, box)) < 118)[:, ::-1].astype('float32')
        vx, vy, *_ = cv2.fitLine(points, cv2.DIST_L2, 0, .01, .01).ravel()
        if abs(vx) < .78:
            return
        slopes.append(vy/vx)
    if max(slopes)-min(slopes) > .35:
        return
    bold = core.filter(ImageFilter.MinFilter(5))
    views = read(bold)
    if not views or len({s for s, _ in views}) != 1 or min(p for _, p in views) < .88:
        return
    match = re.fullmatch(r'([a-zA-Z])=-?(\d)', views[0][0])
    if match and _glyph(core, right, read) == match[2]:
        return _review(match[1]+'=-'+match[2], '等号后还有一笔，可能是负号。请核对正负号和数字。')


def _slash_fraction(core, boxes, read):
    # Inline slash fractions with a leading equals sign. Require the numerator
    # and denominator to agree independently with a tilted view of the line.
    height = core.height
    large = [b for b in boxes if b[3] > .27*height]
    if len(large) != 3:
        return
    a, slash, b = large
    bars = [r for r in boxes if r[0]+r[2] < a[0] and r[2] > height*.12 and r[1] < .85*height]
    if len(bars) != 2 or not _equal(bars):
        return
    x, y, w, h = slash
    if not (h > .7*height and .22 < w/h < .95 and a[1] < b[1] and
            a[0]+a[2] < x+w*.5 < b[0]):
        return
    points = np.argwhere(np.asarray(_crop(core, slash)) < 118)[:, ::-1].astype('float32')
    vx, vy, *_ = cv2.fitLine(points, cv2.DIST_L2, 0, .01, .01).ravel()
    if vx*vy >= 0:
        return
    first, last = _glyph(core, a, read), _glyph(core, b, read)
    if not first or not last or not re.fullmatch('[0-9][1-9]', first+last):
        return
    text = '='+first+'/'+last
    tilted = tight_crop(core.rotate(9, expand=True, fillcolor=255))
    views = read(tilted) if tilted else []
    if views and all(s == text for s, _ in views):
        return _review(text, '斜线两边分别读到了数字。请核对分子、分母和等号左侧是否完整。')


def _indices(core, boxes, read):
    # Repeated one-digit subscripts in a sum. A slim 1 can resemble a comma
    # in line OCR. Require agreement on its isolated glyph and its baseline.
    if not (8 <= len(boxes) <= 14 and len(boxes) % 3 == 2 and _equal(boxes[-3:-1])):
        return
    pairs = list(zip(boxes[:-3:3], boxes[1:-3:3]))
    for (x, y, w, h), (a, b, c, d) in pairs:
        if not (a >= x+w and b > y+.62*h and b+d > y+h and .30 < d/h < .72):
            return
    views = read(core, minimum=.65)
    if not views:
        return
    values = [s.lower() for s, _ in views]
    if (len(set(values)) != 1 or not re.fullmatch(r'[a-z][0-9,](?:[+-][a-z][0-9,])+=[0-9]', values[0])
            or len(values[0]) != len(boxes)-1):
        return
    value = list(values[0])
    for i, (base, sub) in enumerate(pairs):
        name = _glyph(core, base, read, .85)
        if not name or name.lower() != value[3*i]:
            return
        digit = value[3*i+1]
        if digit == ',':
            if sub[2] > sub[3]*.5 or _glyph(core, sub, read, .5) != '1':
                return
            digit = '1'
        elif digit == '0':
            if not _loop(core, sub):
                return
        elif _glyph(core, sub, read) != digit:
            return
        value[3*i+1] = '_{'+digit+'}'
        if i and (boxes[3*i-1][2] > 3*boxes[3*i-1][3]) != (value[3*i-1] == '-'):
            return
    if _glyph(core, boxes[-1], read) == value[-1]:
        return _review(''.join(value), '小数字的位置偏低，已按下标排列。请核对字母大小写、下标和正负号。')


def _powers(core, boxes, read):
    # A raised mark just before '=' is often absent from the line transcript.
    # Only restore a single digit independently read at two scales. Check every
    # token on the right against its own position, including baseline letters.
    if not 7 <= len(boxes) <= 14 or not _equal(boxes[2:4]):
        return

    def raised(base, small):
        x, y, w, h = base
        a, b, c, d = small
        return (x+.85*w <= a <= x+w+.6*h and b+d <= y+.25*h and
                .22*h <= d < h and c < 2*d and d < .35*core.height)

    if not raised(*boxes[:2]):
        return
    views = read(core, minimum=.72)
    values = [s.replace('×', 'x') for s, _ in views]
    if len(values) != 3 or len(set(values)) != 1:
        return
    match = re.fullmatch(r'([a-zA-Z])=([a-zA-Z][0-9a-zA-Z+-]+)', values[0])
    if not match or len(match[2]) != len(boxes)-4:
        return
    letter, expression = match.groups()
    exponent = _glyph(core, boxes[1], read, .95)
    if not exponent or not re.fullmatch('[0-9]', exponent) or _glyph(core, boxes[0], read, .7) != letter:
        return
    result = letter+'^{'+exponent+'}='
    checked = False
    for i, token in enumerate(expression, 4):
        x, y, w, h = box = boxes[i]
        if token.isdigit():
            if not result[-1].isalpha() or not raised(boxes[i-1], box):
                return
            if not checked:
                if _glyph(core, box, read) != token:
                    return
                checked = True
            result += '^{'+token+'}'
        else:
            if token in '+-':
                if (w > 2*h) != (token == '-') or result[-1] in '+-':
                    return
            elif h < .20*core.height:
                return
            result += token
    if checked and result[-1] not in '+-':
        return _review(result, '发现高于字母的独立小数字。请逐项核对指数、字母大小写和乘号。')


def notation(core, boxes, readings, read):
    if len(boxes) < 6:
        return
    if readings:
        return _ruled_zero(core, boxes, readings, read)
    if len(boxes) <= 8:
        result = _possible_sign(core, boxes, read)
        if result:
            return result
    return _indices(core, boxes, read) or _powers(core, boxes, read) or _slash_fraction(core, boxes, read)
