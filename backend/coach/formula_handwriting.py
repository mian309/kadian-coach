"""Conservative reading of isolated, large handwritten lines and chalk fractions."""
import math
import re

import cv2
import numpy as np
from PIL import Image, ImageOps

from .formula_structure import compact, tight_crop


def _read_views(crop, reader, heights=(48, 68, 86), minimum=.75):
    readings = []
    for height in heights:
        width = round(height * crop.width / crop.height)
        if not 4 <= width <= 1024:
            return []
        view = crop.resize((width, height), Image.Resampling.LANCZOS).convert('RGB')
        found = reader(ImageOps.expand(view, 8, fill='white'), False)
        if len(found) != 1:
            return []
        text, score = found[0]
        if not math.isfinite(score) or not minimum <= score <= 1:
            return []
        readings.append((compact(text), float(score)))
    return readings


def _suggest(value, prompt):
    return {'kind': 'handwriting', 'candidate': value, 'prompt': prompt}


def _board_fraction(gray, reader):
    # Fit the slope of a single detached chalk rule. Reject multiple possible
    # fractions, a missing side, or additional ink anywhere inside the crop.
    mask = (np.asarray(gray) < 110).astype('uint8')
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if not 4 <= n <= 80:
        return None
    rules = [i for i, (x, y, w, h, area) in enumerate(stats[1:], 1)
             if w >= .35*gray.width and h < .36*w and y >= .27*gray.height
             and y+h <= .73*gray.height and area >= 2*w]
    if len(rules) != 1:
        return None
    points = np.argwhere(labels == rules[0])[:, ::-1].astype('float32')
    vx, vy, _, _ = cv2.fitLine(points, cv2.DIST_L2, 0, .01, .01).reshape(-1)
    angle = math.degrees(math.atan2(vy, vx))
    if abs(angle) > 20:
        return None
    view = gray.rotate(angle, expand=True, fillcolor=255)
    mask = (np.asarray(view) < 110).astype('uint8')
    boxes = [tuple(map(int, part)) for part in cv2.connectedComponentsWithStats(mask, 8)[2][1:]
             if part[4] >= .0008*mask.size]
    bars = [(x, y, w, h) for x, y, w, h, _ in boxes if w > .34*gray.width and w > 9*h
            and .3*view.height <= y <= .7*view.height]
    if len(bars) != 1:
        return None
    x, y, w, h = bars[0]
    parts = [[], []]
    for a, b, c, e, area in boxes:
        if (a, b, c, e) == bars[0]:
            continue
        if b+e < y-.8*w and c > 6*e:
            continue  # Distant, separate line above the expression.
        if a < x-2 or a+c > x+w+2 or not .25*w <= e <= .85*w:
            return None
        if b+e > y-3 and b < y+h+3:
            return None
        parts[int(b > y)].append((a, b, a+c, b+e))
    values = []
    for group in parts:
        if not 1 <= len(group) <= 3:
            return None
        left, top, right, bottom = zip(*group)
        crop = view.crop((min(left)-3, min(top)-3, max(right)+3, max(bottom)+3))
        readings = _read_views(tight_crop(crop) or crop, reader, (40, 64))
        if (not readings or readings[0][0] != readings[1][0]
                or not re.fullmatch('[0-9]{%d}' % len(group), readings[0][0])):
            return None
        values.append(readings[0][0])
    return _suggest(r'\frac{' + values[0] + '}{' + values[1] + '}',
                    '已按倾斜的分数线分开读数。请核对分子、分母和附近的笔画。')


def _paired_bars(texts, boxes, height):
    forms = [re.fullmatch(r'([A-Za-z])=[1Il|]([A-Za-z])[1Il|]', s) for s in texts]
    if not all(forms) or len({m.groups() for m in forms}) != 1 or len(boxes) != 6:
        return None
    left, right = boxes[3], boxes[5]
    if not all(h > .76*height and h > 4*w for x, y, w, h in (left, right)):
        return None
    if not left[0]+left[2] < boxes[4][0] < right[0]:
        return None
    a, b = forms[0].groups()
    return _suggest(a + '=|' + b + '|', '两侧长竖线可能是绝对值符号，也可能是 1 或 I。请核对。')


def _line_geometry(value, boxes, height):
    # A detached crossbar / foot may occupy the same column as its stem.
    # Don't discard dots, free-standing minus signs or raised/lowered digits.
    if not re.fullmatch(r'[0-9A-Za-z+]+=[0-9A-Za-z+]+', value):
        return False
    stems = [(x, y, w, h) for x, y, w, h in boxes if h > .31*height]
    if len(stems) != len(value)-1:
        return False
    pos = value.index('=')
    a = stems[pos-1][0] + stems[pos-1][2]
    b = stems[pos][0]
    equal = []
    for x, y, w, h in boxes:
        if h > .31*height:
            continue
        if w >= 1.5*h and a <= x and x+w <= b:
            equal.append((x, y, w, h))
        elif not (w > h and any(s <= x+w/2 <= s+u or x <= s+u/2 <= x+w
                                for s, _, u, _ in stems)):
            return False
    return len(equal) == 2 and abs(equal[0][0]-equal[1][0]) < max(equal[0][2], equal[1][2])/2


def handwritten_line(image, reader):
    if min(image.size) < 115 or max(image.size) > 1500:
        return None
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    dark = gray.histogram()
    light_ink = sum(dark[:128]) > gray.width*gray.height/2
    if light_ink:
        gray = ImageOps.invert(gray)
    core = tight_crop(gray)
    if not core or core.height < 70:
        return None
    if light_ink and .65 < core.width/core.height < 1.45:
        return _board_fraction(gray, reader)
    if not .90 <= core.width/core.height <= 8:
        return None
    mask = (np.asarray(core) < 118).astype('uint8')
    if not .012 < mask.mean() < .30:
        return None
    stats = cv2.connectedComponentsWithStats(mask, 8)[2][1:]
    boxes = sorted(tuple(map(int, part[:4])) for part in stats if part[4] >= max(25, .0004*mask.size))
    if not 4 <= len(boxes) <= 16:
        return None
    if len(boxes) >= 6:
        # Never flatten a bracketed matrix or equation system into a line.
        from .formula_layout import detect_layout
        if detect_layout(image):
            return None
    if core.width/core.height < 1.15 and not 6 <= len(boxes) <= 8:
        return None
    readings = _read_views(core, reader)
    if len(boxes) >= 6:
        from .formula_marks import notation

        def read(crop, heights=(48, 68, 86), minimum=.75):
            return _read_views(crop, reader, heights, minimum)

        checked = notation(core, boxes, readings, read)
        if checked:
            return checked
    if not readings or core.width/core.height < 1.15:
        return None
    texts, scores = zip(*readings)
    bars = _paired_bars(texts, boxes, core.height)
    if bars:
        return bars
    if len(set(texts)) != 1:
        return None
    value = texts[0]
    if not 3 <= len(value) <= 13 or not re.search('[A-Za-z]', value):
        return None
    if '×' in value and 'x' in value and re.fullmatch(r'[0-9x/]+=([0-9]+),×/[0-9x]+=[0-9]+', value):
        if len(boxes) == len(value)+2 and min(scores) >= .90:
            return _suggest(value.replace('×', 'x'), '分子里的交叉笔画可能是字母 x 或乘号。请对照原稿核对。')
        return None
    if not re.fullmatch(r'[A-Za-z0-9]+(?:[+/\-][A-Za-z0-9]+)*(?:[=≈]-?[A-Za-z0-9]+(?:[+/\-][A-Za-z0-9]+)*)?', value):
        return None
    # Never flatten x² or an index into x2. Retain a raised digit only
    # when a separate source component is above its base.
    if re.search('[A-Za-z][0-9]', value):
        if not re.fullmatch('[A-Za-z][0-9]=[0-9]', value):
            return None
        interior = [(x,y,w,h) for x,y,w,h in boxes if y > 0 and h > .21*core.height]
        if len(interior) != 3:
            return None
        (x,y,w,h), (a,b,c,e), (u,_,_,_) = interior
        if (a < x+.9*w or a+c >= u or b+e > y+.2*h or not .35*h <= e <= .76*h
                or min(scores) < .78 or len(boxes) < 5):
            return None
        return _suggest(value[0]+'^'+value[1:], '数字位置高于字母，可能是指数。请核对指数、负号和图片边缘。')
    # Check for unaccounted strokes (especially a dropped minus, dot or
    # superscript). Edge clutter on ruled paper is review-only.
    expected = len(value) + value.count('=') + value.count('≈')
    edge = len(boxes) > expected
    if edge and _line_geometry(value, boxes, core.height):
        if min(scores) >= .95:
            return {'method': 'handwritten-line', 'text': value}
        if re.fullmatch('[A-Za-z]=[0-9]', value):
            return _suggest(value, '有些笔画断开了。请核对字母、负号和数字。')
    if edge:
        interior = [(x,y,w,h) for x,y,w,h in boxes if y > 0 and y+h < core.height]
        if (not re.fullmatch('[A-Za-z]=[0-9]', value) or min(scores) < .96
                or not any(y == 0 and h <= .2*core.height for x,y,w,h in boxes)
                or sum(h > .3*core.height for x,y,w,h in boxes) != 2
                or len(interior) > expected+3):
            return None
        return _suggest(value, '图片边缘还有笔迹。请核对是否漏掉负号、小数点或相邻数字。')
    if len(boxes) != expected or not any(c in value for c in '=≈+-'):
        return None
    if '≈' in value:
        return _suggest(value.replace('≈', r'\approx '), '请确认中间是约等号，并核对斜线和正负号。')
    if '=' in value and not _line_geometry(value, boxes, core.height):
        return None
    if min(scores) < .93:
        return None
    return {'method': 'handwritten-line', 'text': value}
