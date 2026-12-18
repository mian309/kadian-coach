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


def _placement(bounds, rects, width, typical):
    """Use neighbouring lines and page position. Never infer a comment from colour alone."""
    x, y, r, b = bounds
    u, v = r - x, b - y
    if not (0.28 * typical < v <= 1.22 * typical and 1.55 * v < u < 0.32 * width):
        return
    cy = (y + b) / 2
    above, below = [], []
    for (a, t, c, d), line in rects:
        h = d - t
        if line.get('kind') == 'margin' or h < 0.72 * typical or c - a < 0.13 * width:
            continue
        dy = (t + d) / 2 - cy
        gap = max(x - c, a - r)
        on_edge = (x > 0.55 * width and c < x) or (x < 0.135 * width and r < 0.22 * width and r < a)
        if (
            on_edge
            and c - a > 0.80 * u
            and gap > 0.018 * width
            and abs(dy) < 1.06 * typical
            and (gap > 0.043 * width or v <= h or x > 0.66 * width)
        ):
            return 'side'
        overlap = min(c, r) - max(a, x)
        # A compact, indented line squeezed immediately above a much wider row.
        if (
            0.13 * width < x < 0.6 * width
            and 0.035 * width < x - a
            and u < 0.61 * (c - a)
            and overlap > 0.88 * u
            and -0.20 * typical <= t - b < 0.12 * typical
            and v < 1.1 * typical
        ):
            return 'between'
        if c - a < 0.70 * u or abs(dy) < 0.53 * typical or abs(dy) > 2.6 * typical or overlap < 0.33 * u:
            continue
        (above if dy < 0 else below).append((abs(dy), h))
    if not above or not below:
        return
    (da, ha), (db, hb) = min(above), min(below)
    # A squeezed baseline between two wider strokes or a noticeably smaller hand.
    compressed = min(da, db) < 0.82 * typical and da + db < 1.79 * typical and v <= 1.04 * min(ha, hb)
    crowded = (
        da + db < 2.34 * typical and min(da, db) < 0.99 * typical and v < 1.025 * typical and u < 0.24 * width
    )
    if (
        crowded
        or compressed
        or v < 0.82 * min(ha, hb)
        or (min(da, db) < 0.88 * typical and v < 0.92 * max(ha, hb) and da + db < 2.5 * typical)
    ):
        return 'between'


def _offset_placement(box, rects, width, typical, text):
    """Check near-touching baselines, including a gap splitting one long row."""
    x, y, r, b = box
    u, v = r - x, b - y
    if not (0.46 * typical < v < 1.9 * typical and 1.9 * v < u < 0.35 * width):
        return
    rows = [
        (a, t, c, d)
        for (a, t, c, d), other in rects
        if other.get('kind') != 'margin' and 0.69 * typical < d - t < 1.6 * typical and c - a > 0.12 * width
    ]
    if x > 0.55 * width and u < 0.24 * width:
        # An emphatic aside at the end of a line may overlap the rightmost glyphs.
        if re.search(r'[！!？?]', text) and any(
            a + 0.23 * width < x < c and -0.38 * typical < y - d < 0.16 * typical and c - a > 1.9 * u
            for a, t, c, d in rows
        ):
            return 'side'
        if (
            x > 0.62 * width
            and any(
                a + 0.14 * width < x and abs(c - x) < 0.04 * width and 0.32 * typical < y - d < 0.96 * typical
                for a, t, c, d in rows
            )
            and any(a > x and d < y and y - d < 1.28 * typical for (a, t, c, d), _ in rects)
        ):
            return 'side'
    if (
        r < 0.208 * width
        and x < 0.13 * width
        and any(a - r > 0.06 * width and abs(t - y) < 0.5 * typical for a, t, c, d in rows)
    ):
        return 'side'
    if not (0.13 * width < x < 0.62 * width and v < 1.08 * typical):
        return
    below = [
        (a, c) for a, t, c, d in rows if -0.72 * typical < t - b < 0.13 * typical and t - y > 0.26 * typical
    ]
    left = any(a < x and x < c < x + 0.38 * u for a, c in below)
    right = any(r - 0.38 * u < a < r + 0.07 * u and c > r for a, c in below)
    if left and right:
        return 'between'
    for a, c in below:
        if 0.11 * width < x - a and u < 0.61 * (c - a) and 0 < r - c < 0.31 * u:
            return 'between'
        # An indented explanatory parenthesis ending just above a section label.
        if (
            0.02 * width < x - a < 0.10 * width
            and 0.35 * u < c - x < 0.92 * u
            and u < 0.23 * width
            and re.search(r'[(（].+[)）]', text)
            and _MATH.search(text)
        ):
            return 'between'


def _dark_notes(image, rects, dark, red, crop, reader, gray=None):
    """Label existing text in place. Only re-read uncovered strokes in small windows."""
    h, w = dark.shape
    heights = [b - y for (x, y, r, b), line in rects if r - x > 0.13 * w and line.get('kind') != 'margin']
    if len(heights) < 3 or len(rects) > 200:
        return
    typical = float(np.median(heights))
    if not 0.008 * h < typical < 0.078 * h:
        return
    black = dark & ~red
    # Faint strokes can be read by the page detector even below the ink threshold.
    # Allow lower ink coverage only for those existing boxes.
    free = black.copy()
    cjk = re.compile(r'[\u3400-\u9fff]')
    for box, line in rects:
        x, y, r, b = box
        free[y:b, x:r] = False
        if (
            line.get('kind') == 'margin'
            or len(cjk.findall(line['text'])) < 2
            or re.match(r'^(?:[（(]?\d[）).、]|定理|推论|断言|证明|故|所以|因此|[∴])', line['text'].strip())
        ):
            continue
        tone = black[y:b, x:r]
        if red[y:b, x:r].sum() > 0.17 * tone.sum():
            continue
        if tone.mean() < 0.006:
            # Faded strokes in a side column can disappear at the page
            # threshold. Require distinct local ink against light paper.
            if gray is None or not (r < 0.21 * w or x > 0.6 * w):
                continue
            patch = gray[y:b, x:r]
            low, high = np.percentile(patch, [5, 80])
            if high - low < 28 or high < 234 or not 0.028 < (patch < high - 22).mean() < 0.43:
                continue
        placement = _placement(box, rects, w, typical) or _offset_placement(
            box, rects, w, typical, line['text']
        )
        if placement:
            # Some notes are formulas. Preserve the formula filter and all input text.
            line.update(placement=placement, uncertain=True)
    # Ignore table rules, bars, individual symbols and dark backgrounds.
    if not 0.0001 < free.mean() < 0.10:
        return
    level = max(5, round(0.52 * typical))
    joined = cv2.dilate(free.astype('uint8'), np.ones((3, level), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(joined, 8)
    if n > 650:
        return
    candidates = []
    for x, y, bw, bh, area in stats[1:]:
        x, y, bw, bh = map(int, (x, y, bw, bh))
        if not (0.33 * typical < bh < 1.16 * typical and 2.45 * bh < bw < 0.31 * w and area > 0.35 * bh * bw):
            continue
        mask = free[y : y + bh, x : x + bw]
        if not 0.04 < mask.mean() < 0.58 or mask.sum(axis=1).max() > 0.74 * bw:
            continue
        if red[y : y + bh, x : x + bw].any():
            continue
        placement = _placement((x, y, x + bw, y + bh), rects, w, typical)
        if placement:
            candidates.append((int(mask.sum()), x, y, bw, bh, placement))
    left, top, right, bottom = crop
    for _, x, y, bw, bh, placement in sorted(candidates, reverse=True)[:3]:
        region = _region((x, y, bw, bh), (w, h), crop)
        box = [
            round((t - a) * dim / (b - a))
            for t, a, b, dim in zip(region, (left, top) * 2, (right, bottom) * 2, image.size * 2)
        ]
        part = image.crop(box)
        part.thumbnail((940, 122))
        if min(part.size) < 10:
            continue
        read = reader(ImageOps.expand(part, 5, fill='white'), False)
        if len(read) != 1 or not 0.68 <= float(read[0][1]) <= 1:
            continue
        text = read[0][0].strip()
        if len(text) > 60 or len(cjk.findall(text)) < 2:
            continue

        def distance(row):
            (a, t, c, d), _ = row
            return abs(t + d - 2 * y - bh) + 0.54 * max(0, x - c, a - x - bw)

        anchor = min(rects, key=distance)[1]
        anchor.setdefault('notes', []).append(
            dict(kind='margin', placement=placement, region=region, text=text)
        )
        anchor['uncertain'] = True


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
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    dark = (gray < 190) | red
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
        _dark_notes(image, rects, dark, red, crop, reader, gray)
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
