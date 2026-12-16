"""Suggestions that must never be promoted to recognized steps automatically."""
import re

import numpy as np

from .formula_advanced_cells import mask_of
from .formula_advanced_layout import advanced_matrix_layout
from .formula_evidence import closed_glyph, source_columns
from .formula_layout import detect_layout, intervals
from .formula_print import _read_token, shape_scores
from .formula_scripts import _digit, _glyph, _parts
from .formula_structure import tight_crop
from .formula_tiny_layout import local_equation_sides, operator_matches, profile_bars, unsupported_faint_marks


def _bare_grid(image, layout):
    return (layout and layout['kind'] == 'matrix' and layout['separator'] is None
            and len(layout['cells']) * len(layout['cells'][0]) <= 16
            and not any(tight_crop(image.crop(layout[k])) for k in ('prefix', 'suffix')))


def missing_denominator(image):
    layout = advanced_matrix_layout(image) or advanced_matrix_layout(image, bar_detector=profile_bars)
    if not _bare_grid(image, layout):
        return None
    for i, row in enumerate(layout['cells'], 1):
        for j, box in enumerate(row, 1):
            crop = image.crop(box)
            ink = np.asarray(crop.convert('L')) < 210
            spans = intervals(ink.any(axis=1))
            if len(spans) < 2:
                continue
            a, b = spans[-1]
            # The last *detached* stroke must be a continuous rule with a
            # separate numerator and real whitespace below it, inside a cell.
            if b-a > 2 or crop.height-b < .16*crop.height or a < .36*crop.height:
                continue
            runs = intervals(ink[a:b].any(axis=0))
            if len(runs) != 1 or runs[0][1]-runs[0][0] < max(5, .46*crop.width):
                continue
            if not any(t-y >= 5 for y, t in spans[:-1]):
                continue
            nested = any(ink[y].sum() >= .8*crop.width and not ink[y-1].any()
                         for y in range(1, a-3))
            if not nested and runs[0][1]-runs[0][0] < .72*crop.width:
                continue
            level = '内层' if nested else ''
            return {'kind': 'missing-denominator',
                    'prompt': f'第 {i} 行第 {j} 列的{level}分数线下方没有看清分母。请补写分母或重新拍下完整分数。'}
    return None


def _round_or_stem(crop, reader):
    token = _read_token(crop, reader)
    if not token or token[0] not in ('I', '1', 'O', '0'):
        return None
    scores = shape_scores(crop)
    if not scores:
        return None
    if token[0] in ('I', '1'):
        if max(scores, key=scores.get) == token[0] and scores[token[0]] >= .80:
            return token[0]
        return None
    if not closed_glyph(crop):
        return None
    ratio = crop.width/crop.height
    fill = mask_of(crop).mean()
    if .5 <= ratio <= .67 and scores['0'] >= .87 and .30 < fill < .52:
        return '0'
    if (.84 <= ratio <= 1.08 and scores['O'] >= .88 and fill < .42
            and scores['O'] > max(scores['0'], scores['bold-zero'])):
        return 'O'
    if (.68 <= ratio < .82 and scores['bold-zero'] >= .92 and fill >= .52
            and scores['bold-zero'] - scores['0'] > .065):
        return r'\mathbf{0}'
    return None


def lookalikes(image, reader):
    layout = detect_layout(image)
    if not _bare_grid(image, layout):
        return None
    crops = [tight_crop(image.crop(b)) for row in layout['cells'] for b in row]
    if any(c is None or not 10 <= c.height <= 42 or c.width > 1.1*c.height for c in crops):
        return None
    if min(c.height for c in crops) < .82*max(c.height for c in crops) or unsupported_faint_marks(image):
        return None
    if not any(c.width >= .68*c.height for c in crops):
        return None
    values = []
    for crop in crops:
        symbol = _round_or_stem(crop, reader)
        if not symbol:
            return None
        values.append(symbol)
    # Complete anchors belong to the stricter existing matrix recognizer.
    # Bold zero needs separate evidence for its weight and a normal zero.
    bold = r'\mathbf{0}' in values
    anchors = {'I', '1'}.intersection(values)
    if '0' not in values or bold != (len(anchors) == 2) or ('O' in values) == bold:
        return None
    if not bold and not anchors and min(values.count('O'), values.count('0')) < 2:
        return None
    env = layout['environment']
    cols = len(layout['cells'][0])
    body = r'\\'.join('&'.join(values[i:i+cols]) for i in range(0, len(values), cols))
    prompt = ('疑似粗体零。请核对粗体、普通数字 0、字母 I 和数字 1。' if bold else
              '字母 O 和数字 0 的外形接近。请逐格核对圆形字符，以及字母 I 和数字 1。')
    return {'kind': 'lookalikes', 'candidate': r'\begin{' + env + '}' + body + r'\end{' + env + '}',
            'prompt': prompt}


def _pair(rhs, left, right, top, bottom, reader):
    # The one-pixel halo often carries the thin foot of a 2px wide "1".
    # Keep both digits and require agreement across margins AND scales.
    if left < 1 or top < 2 or right >= rhs.width or bottom+2 > rhs.height:
        return None
    digits = []
    for margin in (0, 1):
        crop = rhs.crop((left-margin, top-2, right+margin, bottom+2))
        answer = _read_token(crop, reader)
        if not answer or min(answer[1]) < .94 or not re.fullmatch('[0-9]{2}', answer[0]):
            return None
        digits.append(answer[0])
    return digits[0] if digits[0] == digits[1] else None


def double_index(image, reader):
    sides = local_equation_sides(image)
    if not sides:
        return None
    rhs = image.crop(sides[1])
    columns = source_columns(rhs)
    if not 7 <= len(columns) <= 19 or len(columns) % 4 != 3:
        return None
    parts = _parts(rhs)
    if not parts or any(len(p) != (2 if i % 4 == 1 else 1) for i, p in enumerate(parts)):
        return None
    if unsupported_faint_marks(image):
        return None
    label = _read_token(tight_crop(image.crop(sides[0])), reader)
    match = label and re.fullmatch(r'[A-Za-z]\(([A-Za-z])\)', label[0])
    if not match:
        return None
    var = match.group(1)
    pieces = [label[0], '=']
    for i in range(0, len(parts), 4):
        if i:
            op = next((s for s in ('+', '-') if operator_matches(parts[i-1][0][2], s)), None)
            if not op:
                return None
            pieces.append(op)
        y, t, base = parts[i][0]
        (top, end, power), (a, b, _) = parts[i+1]
        c, d, _ = parts[i+2][0]
        h = t-y
        if (not 8 <= h <= 45 or max(abs(a-c), abs(b-d)) > max(1, .10*h)
                or top >= y-.20*h or end+2 > min(a, c) or min(a, c) <= y+.1*h
                or min(b, d) < t-.15*h or columns[i+2][0]-columns[i+1][1] > .55*h
                or not all(.45*h <= height <= .95*h for height in (end-top, b-a, d-c))):
            return None
        if _glyph(base, .79) != var:
            return None
        token = _read_token(base, reader)
        if not token or token[0] != var:
            return None
        exponent = _digit(power, reader)
        if not exponent:
            return None
        pair = _pair(rhs, columns[i+1][0], columns[i+2][1], min(a, c), max(b, d), reader)
        if not pair:
            return None
        pieces.append(var + '_{' + pair + '}^' + exponent)
    return {'kind': 'double-index', 'candidate': ''.join(pieces),
            'prompt': '下标很小。请对照原图核对每个下标的两位数字，以及右上角的指数。'}


def review_result(review):
    return {'text': '', 'steps': [], 'raw_text': '', 'lines': [], 'alternatives': [],
            'engine': 'RapidOCR (review)', 'needs_confirmation': True, 'review': review,
            'note': review['prompt'], 'preprocessing': {'review_only': True}, 'warnings': []}


def review_formula(image, reader):
    if image.width > 1000 or image.height > 530:
        return None
    review = missing_denominator(image) or lookalikes(image, reader) or double_index(image, reader)
    return review_result(review) if review else None
