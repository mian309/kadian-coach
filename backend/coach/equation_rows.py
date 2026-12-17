"""Strict consensus for photographed equations and separate lines of work."""

import re

import cv2
import numpy as np
from PIL import Image, ImageOps

from .formula_handwriting import _read_views, _suggest
from .formula_layout import intervals
from .formula_structure import tight_crop


def _expression(value):
    # Keep grouping and operators as read. Never evaluate, repair or complete.
    if not value or len(value) > 42 or not re.fullmatch(r'[a-zA-Z0-9()+*/\-]+', value):
        return False
    if re.search(r'[+*/\-][+*/\-)]|[(][+*/)]|^[+*/]|[+*/\- (]$|[A-Za-z]\d', value):
        return False
    depth = 0
    for ch in value:
        depth += (ch == '(') - (ch == ')')
        if not 0 <= depth <= 4:
            return False
    return depth == 0


def _line(crop, reader, *, single, final=False):
    if not 1.35 < crop.width / crop.height < 11.6 or crop.height < 28:
        return

    def plain(view, det):
        hits = reader(view, det)
        # Normalising a superscript to a plain digit changes its meaning.
        if any(re.search('[⁰¹²³⁴⁵⁶⁷⁸⁹₀-₉]', s) for s, _ in hits):
            return []
        return hits

    hits = _read_views(crop, plain, minimum=0.84)
    if not hits:
        return
    valid = []
    for word, score in hits:
        sides = word.split('=')
        if len(sides) != 2 or not _expression(sides[0]):
            continue
        if not sides[1] and not (single or final):
            continue
        if sides[1] and not _expression(sides[1]):
            continue
        if not re.search('[0-9]', word):
            continue
        valid.append((word, score))
    strong = [w for w, p in valid if p >= 0.91]
    if (
        (single or final)
        and len(valid) >= 3
        and len(set(w for w, _ in valid)) == 1
        and valid[0][0].endswith('=')
        and min(s for _, s in valid) >= 0.9
    ):
        return valid[0][0]
    if len(strong) < 2 or len(set(strong)) != 1:
        return
    if any(s != strong[0] and p >= 0.9 for s, p in hits):
        return
    if len(strong) < 3 and min(p for s, p in valid if s == strong[0]) < 0.975:
        return
    word = strong[0]
    if single and not (re.search('[A-Za-z]', word) and re.search('[+-]', word) or word.endswith('=')):
        return
    return word


def _small_ratio(image, reader):
    """Find a single slanted bar in a low-resolution photograph."""
    if not 0.64 < image.width / image.height < 1.75 or max(image.size) > 335:
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    # Avoid offering plain text in place of typeset Greek or subscripts.
    light = np.asarray(gray)
    if np.mean(light > 245) > 0.54 or np.median(light) < 145:
        return
    core = tight_crop(gray)
    if not core or min(core.size) < 72:
        return
    mask = (np.asarray(core) < 115).astype('uint8')
    if not 0.12 < mask.mean() < 0.42:
        return
    # Maximise horizontal ink projection near the centre. Only inspect
    # digit strings and isolated Latin capitals, with two rotation checks.
    angles = []
    for angle in range(-16, 17, 2):
        view = core.rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BILINEAR)
        sums = (np.asarray(view) < 110).sum(1)
        k = int(np.argmax(sums))
        if sums[k] > 0.78 * core.width and 0.34 * view.height < k < 0.66 * view.height:
            angles.append((int(sums[k]), angle, k, view))
    if len(angles) < 2:
        return
    results = []
    for _, angle, k, view in sorted(angles, reverse=True)[:2]:
        ink = np.asarray(view) < 118
        lo = hi = k
        while lo > 0 and ink[lo - 1].sum() > 0.29 * core.width:
            lo -= 1
        while hi + 1 < view.height and ink[hi + 1].sum() > 0.29 * core.width:
            hi += 1
        if hi - lo + 1 > 0.16 * core.height or min(lo, view.height - hi) < 25:
            return
        parts = []
        for start, end in ((0, lo - 1), (hi + 2, view.height)):
            part = tight_crop(view.crop((0, start, view.width, end)))
            if not part or part.height < 20 or part.width > 5 * part.height:
                return
            tokens = [t for t, p in _read_views(part, reader, minimum=0.94)]
            if len(tokens) != 3 or len(set(tokens)) != 1 or not re.fullmatch(r'[A-Z]|\d{1,6}', tokens[0]):
                return
            parts.append(tokens[0])
        results.append(parts)
    if results[0] != results[1]:
        return
    a, b = results[0]
    if a.isdigit() != b.isdigit():
        return
    return _suggest(r'\frac{' + a + '}{' + b + '}', '请检查分子、分母和字母大小写。分数按原稿保留，未约分。')


def equation_rows(image, reader):
    if image.width < 260 or image.height < 160:
        value = _small_ratio(image, reader)
        if value:
            return value
    if image.width < 260 or image.height < 76 or max(image.size) > 1500:
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    core = tight_crop(gray)
    if not core:
        return
    mask = (np.asarray(core) < 115).astype('uint8')
    if not 0.008 < mask.mean() < 0.23:
        return
    if image.height < 160 and image.width > 2.6 * image.height:
        # Avoid changing the existing printed-expression path. Check for
        # coloured ink and a moderately bright background in camera crops.
        colour = np.asarray(image.convert('RGB'))
        if np.mean(np.ptp(colour, axis=2) > 20) < 0.07:
            return
        value = _line(core, reader, single=True)
        if value:
            hint = (
                '等号右边没有读到内容，请按原稿补写。'
                if value.endswith('=')
                else '请核对每个系数、变量和运算符。'
            )
            return _suggest(value, hint)
        return
    if core.height < 138 or np.mean(np.asarray(gray) > 215) < 0.68:
        return
    bands = intervals(mask.any(axis=1), gap=max(6, round(core.height * 0.016)))
    if not 2 <= len(bands) <= 8:
        return
    heights = [end - start for start, end in bands]
    if min(heights) < 0.55 * max(heights) or min(heights) < 28:
        return
    readings = []
    for start, end in bands:
        crop = tight_crop(core.crop((0, start, core.width, end)))
        if not crop:
            return
        # Whiteboard reflections interrupt faint strokes. Use a wider ink
        # threshold for geometry only, leaving the reader's pixels unchanged.
        ink = (np.asarray(crop) < 155).astype('uint8')
        stats = cv2.connectedComponentsWithStats(ink, 8)[2][1:]
        parts = [(x, y, w, h) for x, y, w, h, n in stats if n >= 8]
        if not 4 <= len(parts) <= 44:
            return
        # Detached horizontal rules above or below the baseline are
        # fraction bars or nested expressions, not simple line separators.
        if any(w > 4 * h and (y + h < crop.height * 0.16 or y > crop.height * 0.86) for x, y, w, h in parts):
            return
        if any(
            h < crop.height * 0.38 and w < 2 * h and (y + h < crop.height * 0.38 or y > crop.height * 0.62)
            for x, y, w, h in parts
        ):
            return
        value = _line(crop, reader, single=False, final=end == bands[-1][1])
        if not value:
            return
        readings.append(value)
    hint = '末行等号后没有读到内容，已留空。' if readings[-1].endswith('=') else '请核对括号、等号与正负号。'
    return _suggest('\n'.join(readings), f'识别出 {len(readings)} 行推导，按书写顺序保留。' + hint)
