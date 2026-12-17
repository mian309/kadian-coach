"""Small camera crops. Corroborate local strokes before proposing notation."""

import re

import cv2
import numpy as np
from PIL import Image, ImageOps

from .formula_handwriting import _read_views, _suggest
from .formula_pen import _equal_marks, _mid, _delimiter
from .formula_structure import tight_crop
from .ink_joined import _vote
from .pen_expressions import _union


def _loop_at_bottom(mask, box):
    x, y, w, h = box
    if min(w, h) < 10:
        return False
    # The open top and low loop of a handwritten gamma distinguish it from r.
    part = mask[y : y + h, x : x + w].astype('uint8')
    part = cv2.morphologyEx(part, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    holes = cv2.connectedComponentsWithStats(1 - np.pad(part, 1), connectivity=4)[2][2:]
    big = [(v + d * 0.5) / h for _, v, _, d, n in holes if n > 0.025 * w * h]
    return len(big) == 1 and big[0] > 0.6 and part[: h // 3].any(axis=0).sum() > 0.65 * w


def _right_arrow(ink, ids):
    x, y, w, h = _union([ink.boxes[k] for k in ids])
    if not 1.9 < w / h < 8:
        return False
    mask = ink.mask[y : y + h, x : x + w]
    return (
        mask.any(axis=0).sum() > 0.8 * w
        and mask[: h // 3, w // 2 :].any()
        and mask[-h // 3 :, w // 2 :].any()
        and not mask[: h // 5, : w // 3].any()
        and not mask[-h // 5 :, : w // 3].any()
    )


def _mapping(ink):
    """Read a colon, domain and arrow even if the tip breaks off the shaft."""
    b = ink.boxes
    h = ink.core.height
    if len(b) < 6 or b[-1][3] < 0.5 * h:
        return
    for i in range(1, min(4, len(b) - 4)):
        a, c = b[i : i + 2]
        if not (
            max(*a[2:], *c[2:]) < 0.15 * h
            and abs(_mid(a)[0] - _mid(c)[0]) < 0.13 * h
            and abs(_mid(a)[1] - _mid(c)[1]) > 0.13 * h
        ):
            continue
        prefix = ink.symbol(*range(i))
        dest = ink.symbol(len(b) - 1)
        if not prefix or not prefix.isalpha() or not dest or not dest.isalpha():
            continue
        for count in (1, 2):
            start = len(b) - count - 1
            if start <= i + 2 or not _right_arrow(ink, list(range(start, len(b) - 1))):
                continue
            domain = list(range(i + 2, start))
            words = ink.words(*domain)
            term = _vote(words)
            if not term or not re.fullmatch(r'[A-Z](?:×[A-Z])?', term):
                continue
            full = ink.words()
            if (
                sum(s[:2].upper() == prefix.upper() + ':' and s[-1:].upper() == dest.upper() for s in full)
                < 2
            ):
                continue
            if len(term) == 1:
                if sum('→' in s for s in full) < 2:
                    continue
                # A short initial descender and a tall terminal capital must
                # both be supported by a second reading of the case.
                if (
                    prefix.isupper()
                    and b[0][3] < 0.8 * b[-1][3]
                    and any(s.startswith(prefix.lower()) for s in full)
                ):
                    prefix = prefix.lower()
                if (
                    dest.islower()
                    and b[-1][3] > 1.35 * _union([b[k] for k in domain])[3]
                    and any(s.endswith(dest.upper()) for s in ink.lean(start, len(b) - 1))
                ):
                    dest = dest.upper()
            else:
                # Do not turn a baseline x or a missing character into ×.
                crosses = [
                    k
                    for k in domain[1:-1]
                    if b[k][3] < 0.38 * b[domain[0]][3] and ink.symbol(k) in ('X', 'x')
                ]
                if len(crosses) != 1 or ink.symbol(domain[0]) != term[0]:
                    continue
            return _suggest(
                prefix + ':' + term.replace('×', r'\times ') + r'\to ' + dest,
                '请确认映射的起点、终点、字母大小写和箭头方向。',
            )


def _script(ink):
    b = ink.boxes
    if (
        len(b) == 5
        and b[1][3] < 0.6 * b[0][3]
        and _mid(b[1])[1] > _mid(b[0])[1]
        and b[1][0] > b[0][0] + b[0][2]
    ):
        hit = re.fullmatch(r'([a-z])∈([A-Z])', ink.read())
        if hit and ink.symbol(4) == hit[2] and ink.symbol(1) == '0' and hit[1] in ink.lean(0):
            return _suggest(
                hit[1] + r'_{0}\in ' + hit[2],
                '局部读到一个下标 0，请检查它是否是句点，以及属于符号两侧的大小写。',
            )
    # Do not convert ordinary r to gamma based on topic or text alone.
    if not 10 <= len(b) <= 16:
        return
    pairs = [
        i for i in range(3, len(b) - 5) if _equal_marks(b[i : i + 2]) and b[i][2] > ink.core.height * 0.20
    ]
    if len(pairs) != 1:
        return
    split = pairs[0]
    a = re.fullmatch(r'([a-zA-Z])\(([a-z])(\d)\)', ink.read(*range(split)))
    z = re.fullmatch(r'[rγ]\((\d)\)', ink.read(*range(split + 2, len(b))))
    if not a or not z or not _loop_at_bottom(ink.mask, b[split + 2]):
        return
    base, sub = b[split - 3 : split - 1]
    if not (
        base[3] * 0.25 < sub[3] < base[3] * 0.7
        and _mid(sub)[1] > base[1] + base[3] * 0.68
        and ink.symbol(split - 3) == a[2].upper()
        and _vote(ink.lean(len(b) - 2), 3) == z[1]
    ):
        return
    name = a[1]
    if name.isupper() and any(s.startswith(name.lower() + '(') for s in ink.lean(*range(split))):
        name = name.lower()
    return _suggest(
        name + '(' + a[2] + '_{' + a[3] + r'})=\gamma(' + z[1] + ')',
        '请确认下标数字、函数名和右侧带下环的希腊字母 γ。',
    )


def _tilted_bar(gray):
    # Work on small crops only. Search the roll of the phone, allowing
    # a numerator to touch a bar. The projection must peak inside the photo.
    w, h = gray.size
    best = None
    for angle in range(20, 43, 3):
        view = gray.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=255)
        mask = (np.asarray(view) < 112).astype('uint8')
        vh, vw = mask.shape
        transform = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        transform[:, 2] += [(vw - w) / 2, (vh - h) / 2]
        inv = cv2.invertAffineTransform(transform)
        # Ignore isolated pinholes in chalk. Use the unmodified view for OCR.
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((1, 3), np.uint8))
        edges = np.diff(np.pad(closed.astype('int8'), ((0, 0), (1, 1))), axis=1)
        rows, left = np.nonzero(edges == 1)
        lengths = np.nonzero(edges == -1)[1] - left
        for i in np.flatnonzero(lengths > 0.29 * w):
            width, x, y = int(lengths[i]), int(left[i]), int(rows[i])
            u, v = inv @ np.array([x + width * 0.5, y, 1])
            if 0.25 * w < u < 0.74 * w and 0.33 * h < v < 0.70 * h and (not best or width > best[0]):
                best = (width, x, y, view, angle)
    return best


def _fraction(gray, reader):
    if not (145 <= gray.width <= 335 and 0.68 < gray.width / gray.height < 1.05):
        return
    bar = _tilted_bar(gray)
    if not bar:
        return
    w, x, y, view, angle = bar
    if w < 50:
        return

    def read(box):
        clip = view.crop((max(0, box[0]), max(0, box[1]), min(view.width, box[2]), min(view.height, box[3])))
        piece = tight_crop(clip)
        if not piece or min(piece.size) < 18:
            return ''
        return _vote([s for s, _ in _read_views(piece, reader, minimum=0.54)], 3) or ''

    gap = max(5, int((0.046 if w < 0.45 * gray.width else 0.11) * w))
    pad = int(0.15 * w)
    a = read((x - pad, round(y - 1.10 * w), x + w + pad, y - gap))
    if not re.fullmatch(r'\d{1,3}(?:[+-]\d{1,3})?', a):
        return
    # Perspective shifts a single denominator on narrow fractions.
    right = 0.70 if w < 0.45 * gray.width else 0.07
    d = read((x - pad, y + gap, x + w + int(right * w), round(y + 1.36 * w)))
    if re.fullmatch('[1-9][0-9]?', d):
        return _suggest(
            r'\frac{' + a + '}{' + d + '}',
            f'已按分数线倾斜约 {angle}° 校正。请核对分子是否有减号及分母数字。',
        )


def coordinates(ink):
    """Cross-check a named point using the bracket pair, not just punctuation."""
    b = ink.boxes
    if not 7 <= len(b) <= 12 or b[-1][3] < ink.core.height * 0.61:
        return
    h = ink.core.height
    opens = [
        i for i in range(1, len(b) - 3) if b[i][3] > 0.62 * h and _delimiter(ink.mask, b[i], 1) == 'pmatrix'
    ]
    if not opens:
        return
    left = opens[0]
    # Allow specks from adjacent text only at the edge of the photograph.
    name_parts = [i for i, p in enumerate(b[:left]) if p[0] > 0 or p[3] > 0.2 * h or p[2] > 0.1 * h]
    if not name_parts or max(b[i][3] for i in name_parts) < 0.5 * h:
        return
    name = ink.symbol(*name_parts)
    if not name or not name.isupper():
        return
    inside = ink.read(*range(left, len(b)))
    hit = re.fullmatch(r'\((-?)([a-z\d])([,.])(\d)\)', inside)
    if hit and len(b) - left >= 5:
        sign, a, sep, d = hit.groups()
        x, y, w, t = b[-3]
        first = left + 1 + bool(sign)
        if (
            first >= len(b) - 3
            or ink.symbol(*range(first, len(b) - 3)) != a.upper()
            or _vote(ink.lean(len(b) - 2), 3) != d
            or not (y > h * 0.55 and w < h * 0.2 and t < h * 0.3)
        ):
            return
        if sign and b[left + 1][2] <= b[left + 1][3]:
            return
        if sep == '.':
            # A decimal point is not a comma. A detached sloping stroke
            # between a variable and a number needs a descending tail.
            v, u = np.nonzero(ink.mask[y : y + t, x : x + w])
            if (
                not a.isalpha()
                or t < h * 0.06
                or not np.std(u)
                or not np.std(v)
                or np.corrcoef(u, v)[0, 1] > -0.55
                or ink.words().count(name + inside) < 2
            ):
                return
        return _suggest(
            name + '(' + sign + a + ',' + d + ')',
            '点名和括号分开读取得到。请确认坐标间的逗号、正负号和变量。',
        )
    # A comma touching a variable can look exactly like multiplication.
    for reading in ink.words():
        fused = re.fullmatch(name + r'\(-(\d)([a-z])\)', reading)
        if not fused or len(b) - left not in (5, 6):
            continue
        a, v = fused.groups()
        x, y, w, t = b[-4]
        if (
            w > 2 * t
            and ink.symbol(len(b) - 3) == a
            and min(b[-3][3], b[-2][3]) > h * 0.50
            and ink.read(len(b) - 3, len(b) - 2) == a + v.upper()
            and (len(b) - left == 5 or b[left + 1][3] < 0.10 * h)
        ):
            return dict(
                kind='handwriting',
                choices=[name + '(-' + a + ',' + v + ')', reading],
                prompt='斜笔可能与逗号相连，请对照原图选择两个坐标或一个乘积。',
            )


def dusty_fraction(ink, image):
    """Recover bright chalk on a dark, heavily erased board via two thresholds."""
    if (
        image.mode != 'RGB'
        or not 160 <= image.width <= 500
        or not 0.68 < image.width / image.height < 1.35
        or not 12 <= len(ink.boxes) <= 55
    ):
        return
    luma = np.asarray(image).min(axis=2)
    back, pale, strong = np.percentile(luma, [50, 92.5, 95])
    if back > 100 or pale - back < 45 or strong - pale < 10:
        return
    weak = (luma > pale).astype('uint8')
    bars = cv2.HoughLinesP(
        cv2.dilate(weak, np.ones((3, 3), np.uint8)),
        1,
        np.pi / 180,
        round(image.width * 0.31),
        minLineLength=round(0.46 * image.width),
        maxLineGap=max(3, image.width // 32),
    )
    if bars is None or not any(
        abs(y1 - y2) < image.height * 0.10 and 0.37 * image.height < 0.5 * (y1 + y2) < 0.64 * image.height
        for x1, y1, x2, y2 in bars[:, 0]
    ):
        return
    kernel = np.ones((5, 5), np.uint8)

    def isolate(mask):
        n, labels, stats, _ = cv2.connectedComponentsWithStats(
            cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel), 8
        )
        ids = [i for i in range(1, n) if stats[i, 4] > 0.0011 * mask.size]
        if not 3 <= len(ids) <= 7:
            return
        page = Image.fromarray(np.where(np.isin(labels, ids), 0, 255).astype('uint8'))
        boxes = sorted([tuple(map(int, stats[i, :4])) for i in ids])
        return type(ink)(page, boxes, ink.reader)

    a = isolate(weak)
    b = isolate((luma > strong).astype('uint8'))
    if not a or not b:
        return

    def characters(view):
        high = [
            i
            for i, p in enumerate(view.boxes)
            if p[3] > image.height * 0.20 and _mid(p)[1] < image.height * 0.42
        ]
        low = [
            i
            for i, p in enumerate(view.boxes)
            if p[3] > image.height * 0.2 and _mid(p)[1] > image.height * 0.63
        ]
        return high, low

    high, low = characters(b)
    above, below = characters(a)
    if not (len(high) == len(low) == len(above) == len(below) == 2):
        return
    num = b.symbol(high[0])
    den = b.symbol(low[0])
    var = a.symbol(above[1])
    arg = b.symbol(low[1])
    if (
        num == den == 'd'
        and a.symbol(below[0]) == den
        and var
        and var.isupper()
        and arg
        and arg.islower()
        and b.symbol(high[1]) == var
        and a.read(*above).lower() == (num + var).lower()
    ):
        return _suggest(
            r'\frac{' + num + var + '}{' + den + arg + '}',
            '分数线与上方笔画相连。请确认上下两处 d、变量大小写和分母。',
        )


def chalk(ink, image, gray):
    if max(image.size) > 520 or image.mode != 'RGB':
        return
    rgb = np.asarray(image)
    if np.mean(rgb[:, :, 1].astype('int16') - rgb[:, :, 0]) < 10:
        return
    return _mapping(ink) or _script(ink) or _fraction(gray, ink.reader)
