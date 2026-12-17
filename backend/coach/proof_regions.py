"""Non-destructive visual aids for checking a photographed proof."""

import math
import re

import cv2
import numpy as np
from PIL import Image, ImageOps

_MATH = re.compile(r'[=±+∈≥≤≠∑∫∀∃→⇔⇒↔⟺⊆⊂∩∪α-ωΑ-Ω^_]|[A-Za-z]\(|[A-Za-z]\s*[-×/]\s*\w')
_CELL = re.compile(r'[()（\[\s]*[A-Za-z](?:[\s.·,，][A-Za-z])*[)\]）\s]*')


def _red(rgb):
    r, g, b = cv2.split(rgb)
    # Saturating subtraction avoids wrapping light blue into red.
    return (cv2.subtract(r, g) > 38) & (cv2.subtract(r, b) > 26) & (r > 110)


def _region(box, size, crop):
    x, y, w, h = box
    left, top, right, bottom = crop
    return [
        round(start + (end - start) * min(1, max(0, value / dim)), 6)
        for start, end, value, dim in zip(
            (left, top) * 2, (right, bottom) * 2, (x, y, x + w, y + h), size * 2
        )
    ]


def _ink_read(image, region, crop, reader):
    """Return a second reading of isolated red ink, never a replacement."""
    left, top, right, bottom = crop
    box = [
        round((t - a) * dim / (b - a))
        for t, a, b, dim in zip(region, (left, top) * 2, (right, bottom) * 2, image.size * 2)
    ]
    part = image.crop(box)
    part.thumbnail((980, 136))
    if min(part.size) < 10:
        return ''
    foreground = _red(np.asarray(part))
    layer = Image.fromarray(np.where(foreground, 0, 255).astype('uint8'))
    results = reader(ImageOps.expand(layer, 4, fill=255).convert('RGB'), False)
    if len(results) != 1:
        return ''
    s, score = results[0]
    if not math.isfinite(float(score)) or float(score) < 0.62 or not 2 <= len(s.strip()) <= 110:
        return ''
    return re.sub(r'(?<=保持)性组合', '线性组合', s.strip())


def _formula_gaps(image, rects, dark, red, crop, reader):
    """Look in uncovered areas only. OCR must see a variable followed by an operator."""
    h, w = dark.shape
    free = dark & ~red
    for (x, y, r, b), _ in rects:
        free[y:b, x:r] = False
    band = cv2.dilate(free.astype('uint8'), np.ones((5, 11), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(band, 8)
    if n > 600:
        return
    possible = []
    for x, y, u, v, count in stats[1:]:
        if not (0.013 * h < v < 0.05 * h and 1.12 * v < u < 6 * v and count > 0.34 * u * v):
            continue
        points = free[y : y + v, x : x + u]
        if points.mean() < 0.025:
            continue
        # Exclude isolated brackets and underlines on the edge of a matrix.
        columns = points.sum(axis=0)
        if columns.max() > 0.75 * v:
            columns = columns[: int(columns.argmax())]
        if columns.size < 0.7 * v or np.count_nonzero(columns) < 0.48 * v:
            continue
        possible.append((int(points.sum()), int(x), int(y), len(columns), int(v)))
    for _, x, y, u, v in sorted(possible, reverse=True)[:3]:
        arr = free[y : y + v, x : x + u]
        yy, xx = np.nonzero(arr)
        if not xx.size:
            continue
        box = x + int(xx.min()), y + int(yy.min()), int(np.ptp(xx)) + 1, int(np.ptp(yy)) + 1
        region = _region(box, (w, h), crop)
        left, top, right, bottom = crop
        bounds = [
            round((t - a) * dim / (b - a))
            for t, a, b, dim in zip(region, (left, top) * 2, (right, bottom) * 2, image.size * 2)
        ]
        read = reader(ImageOps.expand(image.crop(bounds), 6, fill='white'), False)
        if not (len(read) == 1 and 0.52 <= float(read[0][1]) <= 1):
            continue
        text = read[0][0].strip()
        if len(text) > 35 or not re.search(r'[A-Za-zα-ω].{0,6}[=∈±→≠+≤≥]', text):
            continue

        def nearest(row):
            (a, t, r, b), _ = row
            return abs((t + b) - (2 * y + v)) + 0.33 * max(0, x - r, a - x - u)

        line = min(rects, key=nearest)[1]
        line.setdefault('notes', []).append(dict(kind='formula', region=region, text=text))


def mark_page(image, lines, reader, crop=None):
    """Attach optional notes to nearby source lines without changing their text or order."""
    if image.mode != 'RGB' or min(image.size) < 600 or len(lines) < 2:
        return
    crop = crop or (0, 0, 1, 1)
    left, top, right, bottom = crop
    if right <= left or bottom <= top:
        return
    page = (
        image.copy()
        if max(image.size) <= 1200
        else image.resize(
            tuple(round(v * 1200 / max(image.size)) for v in image.size), Image.Resampling.BILINEAR
        )
    )
    rgb = np.asarray(page)
    red = _red(rgb)
    dark = (cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) < 190) | red
    h, w = red.shape
    rects = []
    for line in lines:
        if not line.get('region'):
            continue
        box = [
            min(dim, max(0, round((t - a) * dim / (b - a))))
            for t, a, b, dim in zip(line['region'], (left, top) * 2, (right, bottom) * 2, page.size * 2)
        ]
        x, y, r, b = box
        if x >= r or y >= b:
            continue
        text = line['text'].strip()
        tones = red[y:b, x:r]
        red_count = tones.sum()
        if red_count > max(18, 0.65 * dark[y:b, x:r].sum()) and tones.any(axis=0).sum() > 0.28 * (r - x):
            line.update(kind='margin', uncertain=True)
        elif _MATH.search(text) or (_CELL.fullmatch(text) and len(text) <= 10):
            line.update(kind='formula', check_symbols=True, uncertain=True)
        rects.append((box, line))
    if len(rects) >= 8:
        _formula_gaps(image, rects, dark, red, crop, reader)
    if not rects or red.sum() < 0.00025 * red.size or red.mean() > 0.10:
        return
    # Horizontal dilation groups characters. Exclude thin marks/frames,
    # large diagrams, and notes already found by the full-page detector.
    band = cv2.dilate(red.astype('uint8'), np.ones((3, max(7, w // 55)), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(band, 8)
    if n > 650:
        return
    candidates = []
    for x, y, bw, bh, count in stats[1:]:
        x, y, bw, bh = map(int, (x, y, bw, bh))
        if not (h * 0.008 < bh < h * 0.059 and 1.65 * bh < bw < 0.88 * w and count > 0.32 * bw * bh):
            continue
        ink = red[y : y + bh, x : x + bw]
        if ink.mean() < 0.052 or np.max(ink.sum(axis=1)) > 0.80 * bw:
            continue

        def distance(row):
            (a, t, r, b), line = row
            dy = abs(y + bh * 0.5 - (t + b) * 0.5)
            dx = max(0, a - x - bw, x - r)
            overlap = max(0, min(x + bw, r) - max(x, a)) * max(0, min(y + bh, b) - max(y, t)) / (bw * bh)
            return dy + 0.15 * dx - 20 * overlap

        if any(
            line.get('kind') == 'margin'
            and min(x + bw, r) - max(x, a) > 0.53 * bw
            and min(y + bh, b) - max(y, t) > 0.55 * bh
            for (a, t, r, b), line in rects
        ):
            continue
        anchor = min(rects, key=distance)[1]
        region = _region((x, y, bw, bh), page.size, crop)
        candidates.append((int(ink.sum()), y, x, anchor, region))
    # No second full-page detector or extra model. Bound CPU even on a very
    # busy notebook. A read failure still leaves the original crop available.
    for _, y, x, line, region in sorted(sorted(candidates, key=lambda t: -t[0])[:6], key=lambda t: t[1:3]):
        text = _ink_read(image, region, crop, reader)
        line.setdefault('notes', []).append(dict(kind='margin', region=region, text=text))
