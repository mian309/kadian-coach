"""Conservative recovery for crowded fractions and short, scripted equations."""
import re

import cv2
import numpy as np

from .formula_advanced_cells import bounds, mask_of
from .formula_advanced_layout import advanced_matrix_layout
from .formula_evidence import source_columns
from .formula_layout import intervals
from .formula_print import _read_token, shape_scores
from .formula_structure import compact, tight_crop
from .formula_tiny_layout import operator_matches, unsupported_faint_marks


def _glyph(image, threshold):
    scores = shape_scores(image)
    if scores:
        char = max(scores, key=scores.get)
        if scores[char] >= threshold:
            return char
    return None


def _digit(image, reader, threshold=.74):
    if image is None or not 6 <= image.height <= 64:
        return None
    char = _glyph(image, threshold)
    if not char or not char.isdigit():
        return None
    answer = _read_token(image, reader)
    return char if answer and answer[0] == char else None


def packed_fractions(image, reader):
    """Split a grid of simple fractions halfway between consecutive rules."""
    layout = advanced_matrix_layout(image)
    if not layout or any(tight_crop(image.crop(layout[k])) for k in ('prefix', 'suffix')):
        return None
    grid = layout['cells']
    nr, nc = len(grid), len(grid[0])
    if nr * nc > 12 or unsupported_faint_marks(image):
        return None
    mask = np.asarray(image.convert('L')) < 200
    columns = [(box[0], box[2]) for box in grid[0]]
    bars = []
    for a, b in columns:
        col = mask[:, a:b]
        # Exclude a 4's crossbar or the top of a 7, attached to other ink.
        lines = intervals(col.sum(axis=1) >= .88 * (b-a))
        bars.append([(y, t) for y, t in lines if y > 0 and t < image.height
                     and not col[y-1].any() and not col[t].any()])
    if any(len(lines) != nr or any(t-y > max(2, .13*(b-a)) for y, t in lines)
           for (a, b), lines in zip(columns, bars)):
        return None
    centers = np.asarray(bars).mean(axis=2)
    if np.ptp(centers, axis=0).max() > 2:
        return None
    axes = centers.mean(axis=0)
    edges = [0] + [int((a+b)/2) for a, b in zip(axes, axes[1:])] + [image.height]
    body, heights = [], []
    for r in range(nr):
        row = []
        for (a, b), lines in zip(columns, bars):
            upper, lower = lines[r]
            children = [tight_crop(image.crop((a, y, b, t)))
                        for y, t in [(edges[r], upper), (lower, edges[r+1])]]
            if any(c is None for c in children):
                return None
            top, bottom = children
            heights.extend([top.height, bottom.height])
            if min(heights) < .85*max(heights):
                return None
            num, den = (_digit(c, reader, .86) for c in children)
            if not num or not den:
                return None
            row.append(r'\frac{' + num + '}{' + den + '}')
        body.append('&'.join(row))
    env = layout['environment']
    return {'method': 'aligned-fraction-matrix', 'rows': nr, 'columns': nc,
            'text': r'\begin{' + env + '}' + r'\\'.join(body) + r'\end{' + env + '}'}


def _parts(image):
    """Keep overlapping sub- and superscripts together, preserving y positions."""
    result = []
    for a, b in source_columns(image):
        column = image.crop((a, 0, b, image.height))
        spans = intervals(mask_of(column).any(axis=1), gap=1)
        leaves = [(y, t, tight_crop(column.crop((0, y, b-a, t)))) for y, t in spans]
        if not 1 <= len(leaves) <= 2:
            return []
        result.append(leaves)
    return result


def _expression(parts, variable, reader, *, index_reader=_digit):
    # Require every source column to be consumed. Never trim an unmatched
    # trailing digit (e.g. a second index) or an incomplete product.
    values = []
    prior = 'start'
    i = 0
    while i < len(parts):
        if len(parts[i]) != 1:
            return None
        y, t, crop = parts[i][0]
        i += 1
        op = next((s for s in ('+', '-') if operator_matches(crop, s)), None)
        if op:
            if prior == 'start':
                return None
            values.append(op)
            prior = 'start'
        elif _glyph(crop, .78) == variable:
            if i == len(parts):
                return None
            scripts = parts[i]
            i += 1
            h = t-y
            if any(not .45*h <= b-a <= 1.23*h for a, b, _ in scripts):
                return None
            lo, bottom, sub = scripts[-1]
            if lo <= y+.10*h or bottom < t-.15*h:
                return None
            index = index_reader(sub, reader)
            if not index:
                return None
            term = variable + '_{' + index + '}'
            if len(scripts) == 2:
                top, hi, sup = scripts[0]
                if top >= y-.20*h or hi >= lo:
                    return None
                power = _digit(sup, reader)
                if not power:
                    return None
                term += '^{' + power + '}'
            values.append(term)
            prior = 'variable'
        elif prior == 'start':
            digit = _digit(crop, reader)
            if not digit:
                return None
            values.append(digit)
            prior = 'digit'
        else:
            return None
    return ''.join(values) if prior != 'start' else None



def _verified_index(image, reader):
    from .formula_evidence import source_digit
    digit = _digit(image, reader)
    if digit or image.height > 12:
        return digit
    # A narrow index can lose its serifs. Require independent nearest-neighbour
    # and bicubic readings before checking the full expression at other sizes.
    a, b = source_digit(image, reader), _read_token(image, reader)
    if a and b and a[0] == b[0] and min(b[1]) >= .94:
        return a[0]
    return None


def column_polynomial(image, sides, reader):
    """Read a fully segmented assignment without loading the LaTeX decoder."""
    from PIL import Image
    from .formula_polynomial import text_supports_polynomial, polynomial_ink_support
    from .formula_structure import read_consensus
    from .formula_tiny import polynomial_expression

    left, right = (tight_crop(image.crop(b)) for b in sides)
    if left is None or right is None or unsupported_faint_marks(image):
        return None
    parts = _parts(right)
    if not 5 <= len(parts) <= 24 or not any(len(col) == 2 for col in parts):
        return None
    label = _read_token(left, reader)
    if not label or min(label[1]) < .94 or not re.fullmatch(r'[A-Za-z]\([A-Za-z]\)', label[0]):
        return None
    # Text OCR cannot distinguish a bold vector from an italic variable.
    # Only bypass the full decoder for positively matched italic glyphs.
    heading_parts = _parts(left)
    if len(heading_parts) != 4 or any(len(p) != 1 for p in heading_parts):
        return None
    if _glyph(heading_parts[2][0][2], .78) != label[0][2]:
        return None
    sign = ''
    if len(parts[0]) == 1 and operator_matches(parts[0][0][2], '-'):
        sign, parts = '-', parts[1:]
    expression = _expression(parts, label[0][2], reader, index_reader=_verified_index)
    if not expression or not polynomial_expression(sign + expression):
        return None
    value = sign + expression
    for scale in (2, 3):
        lhs, rhs = (crop.resize((crop.width*scale, crop.height*scale), Image.Resampling.LANCZOS)
                    for crop in (left, right))
        heading = read_consensus(lhs, reader, minimum=.9)
        reading = read_consensus(rhs, reader, minimum=.9)
        if not heading or heading[0] != label[0] or not reading or not text_supports_polynomial(reading[0], value):
            return None
        if not polynomial_ink_support(rhs, value, reader, verify_symbols=True,
                                      allow_cubic=True, original_image=right):
            return None
    return {'text': label[0] + '=' + value, 'method': 'column-polynomial', 'scales': [2, 3]}

def _powered_fraction(rhs, bar, variable, reader):
    left, y, width, height, _ = map(int, bar)
    right = left + width
    if mask_of(rhs)[:, :left].any():
        return None
    top = rhs.crop((left, 0, right, y))
    box = bounds(mask_of(top))
    bottom = tight_crop(rhs.crop((left, y+height, right, rhs.height)))
    tail = _parts(rhs.crop((right, 0, rhs.width, rhs.height)))
    if not box or bottom is None or len(tail) < 3 or len(tail[0]) != 1 or len(tail[1]) != 1:
        return None
    start, end, power_crop = tail[0][0]
    a, b, op_crop = tail[1][0]
    if start >= box[1] or end >= a or not a < y < b or power_crop.height >= bottom.height:
        return None
    op = next((s for s in ('+', '-') if operator_matches(op_crop, s)), None)
    if not op:
        return None
    numerator = _expression(_parts(top), variable, reader)
    denominator = _digit(bottom, reader)
    power = _digit(power_crop, reader)
    suffix = _expression(tail[2:], variable, reader)
    if not all((numerator, denominator, power, suffix)):
        return None
    return r'{\frac{' + numerator + '}{' + denominator + '}}^{' + power + '}' + op + suffix


def scripted_equation(image, reader, candidates):
    # Restrict to a function assignment already seen by the formula decoder.
    texts = [compact(s) for s in candidates if re.match(r'^[A-Za-z]\([A-Za-z]\)\s*=', s)]
    if not texts or image.width > 1200:
        return None
    gray = np.asarray(image.convert('L'))
    ink = gray < 210
    equals = []
    for x, z in intervals(ink.any(axis=0)):
        if not 5 <= z-x or z > image.width*.55:
            continue
        rows = intervals(ink[:, x:z].any(axis=1))
        if (len(rows) == 2 and all((b-a)*3 < z-x and ink[a:b, x:z].mean() > .67 for a, b in rows)
                and 0 < rows[1][0]-rows[0][1] < .6*(z-x)):
            equals.append((x, z))
    if len(equals) != 1:
        return None
    x, z = equals[0]
    label = tight_crop(image.crop((0, 0, x, image.height)))
    read = label and _read_token(label, reader)
    if not read or not re.fullmatch(r'[A-Za-z]\([A-Za-z]\)', read[0]):
        return None
    prefix = read[0] + '='
    texts = [s for s in texts if s.startswith(prefix)]
    if not texts:
        return None
    variable = prefix[2]
    rhs = image.crop((z, 0, image.width, image.height))
    stats = cv2.connectedComponentsWithStats(ink[:, z:].astype('uint8'), 8)[2][1:]
    rules = [part for part in stats if part[2] > 4*part[3] and part[2] > .30*rhs.width]
    if len(rules) == 1 and any(r'\frac' in s for s in texts):
        expr = _powered_fraction(rhs, rules[0], variable, reader)
        if expr:
            return {'method': 'outer-fraction-power', 'text': prefix + expr}
    elif not rules:
        parts = _parts(rhs)
        if 5 <= len(parts) <= 24:
            expr = _expression(parts, variable, reader)
            if expr and '^' in expr and any(s.startswith(prefix + expr) for s in texts):
                return {'method': 'verified-script-columns', 'text': prefix + expr}
    return None
