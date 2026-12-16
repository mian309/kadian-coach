"""Read printed math by combining OCR with glyph shape and baseline evidence.

Reference glyphs come from the same KaTeX fonts used for typesetting on the web.
This optional reader never loads sample images, question data or expected answers.
"""
from functools import lru_cache
from pathlib import Path
import math
import re
import string

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .formula_advanced_cells import bounds, mask_of
from .formula_evidence import closed_glyph
from .formula_layout import detect_layout, intervals
from .formula_structure import compact, tight_crop
from .formula_tiny_layout import unsupported_faint_marks


def _vector(image):
    ink = ImageOps.invert(image.convert('L'))
    box = ink.point(lambda v: 255 if v > 91 else 0).getbbox()
    if not box:
        return None
    crop = ink.crop(box)
    array = np.asarray(crop.resize((32, 32), Image.Resampling.BILINEAR), dtype=np.float32)
    return crop.width / crop.height, array / max(1., float(np.linalg.norm(array)))


@lru_cache(maxsize=1)
def _typefaces():
    root = Path(__file__).resolve().parents[2] / 'frontend'
    locations = [root / 'dist/assets', root / 'node_modules/katex/dist/fonts']
    labels, ratios, vectors = [], [], []
    for face, characters in [('Main-Regular', '0123456789O'), ('Math-Italic', string.ascii_letters),
                             ('Main-Bold', '0')]:
        path = next((p for folder in locations for p in sorted(folder.glob('KaTeX_' + face + '*.ttf'))), None)
        if path is None:
            return None
        font = ImageFont.truetype(str(path), 112)
        for char in characters:
            paper = Image.new('L', (186,182), 'white')
            ImageDraw.Draw(paper).text((30,10), char, font=font, fill='black')
            ratio, vector = _vector(paper)
            labels.append('upright' if char == 'O' and face == 'Main-Regular' else
                          'bold-zero' if face == 'Main-Bold' else char)
            ratios.append(ratio)
            vectors.append(vector)
    return labels, np.asarray(ratios), np.asarray(vectors)


def shape_scores(crop):
    feature = _vector(crop)
    fonts = _typefaces()
    if feature is None or fonts is None:
        return {}
    labels, ratios, refs = fonts
    ratio, vector = feature
    scores = (refs * vector).sum((1, 2)) - .16 * np.abs(np.log(ratios / ratio))
    return dict(zip(labels, map(float, scores)))


def _read_token(image, reader):
    values, scores = [], []
    for scale in (1, 2):
        view = image.resize((image.width*scale, image.height*scale), Image.Resampling.BICUBIC)
        result = reader(ImageOps.expand(view, 8, fill='white'), False)
        if len(result) != 1:
            return None
        text, score = result[0]
        if not math.isfinite(score) or not .78 <= score <= 1:
            return None
        values.append(compact(text))
        scores.append(float(score))
    if values[0] != values[1] or max(scores) < .9:
        return None
    return values[0], scores


def _scripted(crop, token):
    # Use connected components: italic letters can overhang the next digit.
    if not re.fullmatch('[a-zA-Z][0-9]{1,3}', token):
        return None
    mask = mask_of(crop)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype('uint8'), connectivity=8)
    if not 2 <= len(stats)-1 <= 10:
        return None
    first = 1 + int(np.argmin(stats[1:,0]))
    x,y,w,h,_ = map(int, stats[first])
    if h < 7 or w < 3:
        return None
    digits = mask & (labels != first)
    box = bounds(digits)
    if not box:
        return None
    left, top, right, bottom = box
    if left < x+.85*w or not .45*h <= bottom-top <= 1.75*h:
        return None
    spans = intervals(digits.any(axis=0))
    if len(spans) < len(token) - 1:
        from .formula_evidence import source_columns
        spans = source_columns(Image.fromarray(np.where(digits, 0, 255).astype('uint8')))
    if len(spans) != len(token)-1:
        return None
    for a,b in spans:
        _,lo,_,hi = bounds(digits[:,a:b])
        if abs(lo-top)>max(1,.15*h) or abs(hi-bottom)>max(1,.15*h):
            return None
    shapes = shape_scores(crop.crop((x,y,x+w,y+h)))
    if not shapes:
        return None
    base = max(shapes, key=shapes.get)
    if base.casefold() != token[0].casefold() or shapes[base]<.8:
        return None
    if base != token[0] and shapes[base] < shapes[token[0]] + .05:
        return None
    offset = (bottom - y - h)/h
    if offset > .11 and top >= y+.09*h:
        return base + '_{' + token[1:] + '}'
    if offset < -.25 and top < y-.15*h:
        return base + '^{' + token[1:] + '}'
    if abs(bottom-y-h) <= max(1,.08*h) and top < y+.18*h:
        return base + token[1:]
    return None


def _lookalikes(crops, tokens):
    if not {'I', '1'}.issubset(tokens) or any(t not in {'O', '0', '1', 'I', 'l'} for t in tokens):
        return None
    if min(c.height for c in crops) < .78 * max(c.height for c in crops):
        return None
    result = []
    for crop, token in zip(crops,tokens):
        shapes = shape_scores(crop)
        if not shapes:
            return None
        ratio = crop.width / crop.height
        if token in ('O','0'):
            if not closed_glyph(crop):
                return None
            # Width alone does not establish O. Require the matching contour,
            # with a separate competing bold-zero and an upright letter class.
            if ratio <= .69 and token == '0' and shapes['0'] >= .85 and shapes['bold-zero'] < shapes['0']+.04:
                result.append('0')
            elif ratio >= .84 and max(shapes['O'], shapes['upright']) >= .86:
                if max(shapes['0'], shapes['bold-zero'])+.045 > max(shapes['O'], shapes['upright']):
                    return None
                if abs(shapes['O']-shapes['upright']) < .03:
                    return None
                result.append('O' if shapes['O']>shapes['upright'] else r'\mathrm{O}')
            else:
                return None
        elif shapes[token] >= .80 and shapes[token] > max(shapes[ch] for ch in 'Il1' if ch!=token) + .06:
            result.append(token)
        else:
            return None
    if '0' not in result or not any(t in result for t in ('l','O',r'\mathrm{O}')):
        return None
    return result


def printed_matrix(image, reader):
    layout = detect_layout(image)
    if not layout or layout['kind'] != 'matrix' or layout['separator'] is not None:
        return None
    if any(tight_crop(image.crop(layout[key])) for key in ('prefix','suffix')):
        return None
    boxes = [b for row in layout['cells'] for b in row]
    if len(boxes) > 16 or unsupported_faint_marks(image) or not _typefaces():
        return None
    crops = [image.crop(b) for b in boxes]
    if any(not 7<=c.height<=84 or c.width>200 for c in crops):
        return None
    tokens, evidence = [], []
    for crop in crops:
        answer = _read_token(crop, reader)
        if not answer:
            # Faint JPEG edges can shift a glyph inside the row. Keep the
            # original coordinates for the baseline and re-read just the ink.
            inner = tight_crop(crop)
            if inner and inner.size != crop.size:
                answer = _read_token(inner, reader)
        if not answer:
            return None
        token, scores = answer
        tokens.append(token)
        evidence.append({'text':token,'scores':scores})
    if all(len(t)==1 for t in tokens):
        values = _lookalikes(crops,tokens)
    else:
        values = [_scripted(c,t) for c,t in zip(crops,tokens)]
    if not values or not all(values):
        return None
    cols = len(layout['cells'][0])
    body = r'\\'.join('&'.join(values[k:k+cols]) for k in range(0,len(values),cols))
    env = layout['environment']
    return {'method':'printed-glyph-matrix','text':r'\begin{'+env+'}'+body+r'\end{'+env+'}',
            'columns':cols,'rows':len(layout['cells']),'readings':evidence}
