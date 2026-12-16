"""Large separated pen strokes. No question, reference solution or arithmetic."""
import math
import re

import cv2
from PIL import Image, ImageOps

from .formula_advanced_cells import mask_of
from .formula_layout import intervals
from .formula_structure import compact, read_consensus, tight_crop
from .formula_tiny_layout import operator_matches


def _char(crop, reader):
    if not 38 <= crop.height <= 260 or not .17 <= crop.width/crop.height <= 1.3:
        return None
    if cv2.connectedComponents(mask_of(crop).astype('uint8'))[0] != 2:
        return None
    votes = []
    for height in (32, 38):
        size = round(height*crop.width/crop.height), height
        scaled = crop.resize(size, Image.Resampling.LANCZOS)
        readings = reader(ImageOps.expand(scaled, 8, fill='white'), False)
        if len(readings) != 1:
            return None
        token, score = readings[0]
        if not math.isfinite(score) or not .90 <= score <= 1:
            return None
        votes.append(compact(token))
    if votes[0] == votes[1] and re.fullmatch('[0-9Xx]', votes[0]):
        return votes[0]
    return None


def _rule(crop):
    # A slightly tilted rule still crosses every column exactly once.
    mask = mask_of(crop)
    if crop.width < 64 or crop.height > .14*crop.width or mask.mean() < .42:
        return False
    for column in mask.T:
        if len(intervals(column)) != 1:
            return False
    return True


def _fractions(columns, reader):
    if len(columns) not in (1, 3, 5):
        return None
    parts, heights, axes = [], [], []
    for i, rows in enumerate(columns):
        if i % 2:
            if len(rows) != 1:
                return None
            a, b, op = rows[0]
            sign = next((s for s in ('+', '-') if operator_matches(op, s)), None)
            if not sign:
                return None
            axes.append((a+b)/2)
            parts.append(sign)
            continue
        if len(rows) != 3:
            return None
        (_, top, num), (a, b, bar), (bottom, _, den) = rows
        if not _rule(bar) or min(a-top, bottom-b) < 3:
            return None
        if max(num.width, den.width) > bar.width or abs(a-top - (bottom-b)) > .3*num.height:
            return None
        axes.append((a+b)/2)
        heights.extend((num.height, den.height))
        n, d = _char(num, reader), _char(den, reader)
        if not n or not n.isdigit() or not d or not d.isdigit():
            return None
        parts.append(r'\frac{' + n + '}{' + d + '}')
    if min(heights) < .72*max(heights) or max(axes)-min(axes) > .25*min(heights):
        return None
    return {'method': 'ink-fractions', 'text': ''.join(parts)}


def _scripts(image, columns, reader):
    if len(columns) not in (4, 5) or any(len(c) != 1 for c in columns):
        return None
    reading = read_consensus(image, reader, minimum=.78)
    if not reading or not re.fullmatch(r'[xX][0-9][+-](?:[xX])?[0-9]', reading[0]):
        return None
    text = reading[0]
    if 'x' in text and 'X' in text:
        return None  # A global case switch cannot resolve a mixed pair.
    cells = [c[0] for c in columns]
    if len(text) != len(cells) or not operator_matches(cells[2][2], text[2]):
        return None
    base_y, base_t, _ = cells[0]
    if not base_y < (cells[2][0]+cells[2][1])/2 < base_t:
        return None
    parts = []
    for i in (0, 3):
        y, t, base = cells[i]
        h = t-y
        if h < 65 or abs(y-base_y) + abs(t-base_t) > .35*h:
            return None
        char = _char(base, reader)
        if not char or char.casefold() != text[i].casefold():
            return None
        if text[i].isdigit():
            parts.append(char)
            continue
        a, b, script = cells[i+1]
        if not .38*h <= b-a <= .83*h:
            return None
        if a > y+.55*h and b > t+.15*h:
            mark = '_'
        elif b < y+.25*h and a < y-.20*h:
            mark = '^'
        else:
            return None
        digit = _char(script, reader)
        if digit != text[i+1]:
            return None
        parts.append(text[i] + mark + '{' + digit + '}')
    candidate = text[2].join(parts)
    return {'method': 'ink-scripts', 'text': candidate, 'case_alternative': candidate.swapcase()}


def large_ink(image, reader):
    if min(image.size) < 115:
        return None
    ink = tight_crop(image)
    if not ink or ink.height < 115 or ink.width < 64:
        return None
    mask = mask_of(ink)
    spans = intervals(mask.any(axis=0))
    if not 1 <= len(spans) <= 5:
        return None
    columns = []
    for left, right in spans:
        bands = intervals(mask[:, left:right].any(axis=1))
        if len(bands) > 3:
            return None
        columns.append([(y, t, tight_crop(ink.crop((left, y, right, t)))) for y, t in bands])
    return _fractions(columns, reader) or _scripts(ink, columns, reader)
