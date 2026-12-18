"""Second look at a small, dark cursive word on light photographed paper.

Bound the number of reads. Only choose a spelling seen in the OCR views.
No spelling dictionary, math substitutions, or changes to full-page text.
"""

from collections import Counter
import math
import re


def choose(raw, score, trials, count):
    if not (math.isfinite(score) and 0 <= score <= 1 and re.fullmatch('[a-zA-Z0-9]{4,18}', raw)):
        return
    valid = [
        (v, c)
        for v, c in trials
        if math.isfinite(c) and 0.70 <= c <= 1 and re.fullmatch('[a-zA-Z0-9]{4,18}', v)
    ]
    if len(valid) < 5:
        return
    votes = Counter(v for v, c in valid)

    def best(s):
        return max(c for v, c in valid if v == s)

    def result(s):
        if s != raw:
            return s, min(0.89, best(s))

    # A connected pair of capitals can be split into three glyphs.
    code = re.fullmatch(r'([A-Z]{2,5})(\d+)', raw)
    if code:
        if score >= 0.98:
            return
        for s, n in votes.most_common():
            if (
                n >= 4
                and best(s) > 0.965
                and s.startswith(code[1])
                and len(s) == len(raw) - 1
                and count < len(raw)
                and any(raw[:i] + raw[i + 1 :] == s for i in range(len(code[1]), len(raw)))
            ):
                return result(s)
        return
    if not raw.isalpha() or score >= 0.98 and (raw.islower() or raw.istitle() or raw.isupper()):
        return
    if raw[0].isupper() and not raw.isupper():
        # Candidate must preserve a visible initial capital. Do not lower
        # a mathematical identifier that starts with a lowercase letter.
        for s in sorted(votes, key=lambda s: (votes[s], best(s)), reverse=True):
            if not s.istitle() or s[0] != raw[0]:
                continue
            if (
                s != raw
                and s.lower() == raw.lower()
                and sum(n for v, n in votes.items() if v.lower() == s.lower()) >= 5
            ):
                if votes[s] >= 2 or (count == len(s) and best(s) >= 0.75):
                    return result(s)
            if (
                count == 1
                and votes[s] >= 3
                and best(s) >= 0.965
                and (
                    len(s) + 1 == len(raw)
                    and sum(a != b for a, b in zip(s, raw[:-1])) <= 1
                    and (votes[s] >= 4 or best(s) > 0.99)
                    or len(s) == len(raw)
                    and sum(a != b for a, b in zip(s, raw)) == 1
                )
            ):
                return result(s)
    # Stronger thinning sometimes recovers the ascender next to a loop.
    if raw.islower() and count >= 4:
        for s in votes:
            if s != raw and s.islower() and len(s) == len(raw) and s.replace('d', 'o') == raw:
                if sum(v.lower() == s for v, c in valid) >= 3 and best(s) >= 0.76:
                    return result(s)


def reread(image, reading, read, detected=None):
    if not (
        len(reading) == 1
        and getattr(image, 'mode', '') == 'RGB'
        and 96 <= image.height <= 320
        and 2.05 * image.height <= image.width <= min(7 * image.height, 1200)
    ):
        return
    raw, score = reading[0]
    if not re.fullmatch('[A-Za-z0-9]{4,18}', raw):
        return
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    rgb = np.asarray(image)
    # Internal grey glyph views have a uniform white padding. They are not
    # photographs and must not trigger another round of inference.
    if np.min(rgb[0]) == 255 and np.min(rgb[-1]) == 255:
        return
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if np.median(gray) < 188 or np.percentile(np.ptp(rgb, axis=2), 95) > 50:
        return
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    ids = [k for k, p in enumerate(stats[1:], 1) if p[3] >= image.height * 0.23 and p[4] > 0.002 * mask.size]
    if not 1 <= len(ids) <= len(raw) + 1:
        return
    clean = (np.isin(labels, ids) * 255).astype('uint8')
    x, y, w, h = cv2.boundingRect(clean)
    if h < 54 or w < 1.9 * h or not 0.07 < clean.mean() / 255 < 0.32 or w > 8 * h:
        return
    body = clean[y : y + h, x : x + w]
    views = [gray[y : y + h, x : x + w], 255 - body]
    for amount in (0.035, 0.066):
        r = max(2, int(h * amount))
        views.append(255 - cv2.erode(body, np.ones((r, r), 'uint8')))
    trials = []
    for k, ratio, pad in [
        (0, 0.65, 5),
        (0, 0.85, 22),
        (0, 1, 5),
        (0, 1, 22),
        (1, 0.65, 5),
        (1, 1, 5),
        (2, 0.85, 5),
        (2, 1, 5),
        (3, 0.65, 5),
        (3, 0.85, 5),
        (3, 1, 22),
    ]:
        v = Image.fromarray(views[k]).resize((round(96 * w / h * ratio), 96))
        found = read(ImageOps.expand(v, pad, fill=255).convert('RGB'), False)
        if len(found) == 1:
            trials.append(found[0])
    if detected and detected != raw and score >= 0.98 and re.fullmatch(r'[A-Z]{2,5}\d+', raw):
        if (
            re.sub(r'\d+', '', detected) == re.sub(r'\d+', '', raw)
            and len(detected) == len(raw) + 1
            and raw[-1] == detected[-1]
            and sum(s == raw and c >= 0.98 for s, c in trials) >= 7
        ):
            return raw, 0.89
    return choose(raw, score, trials, len(ids))


def _grid(image, line, crop):
    if line.get('text') not in ('+', '十') or line.get('confidence', 1) >= 0.82 or not line.get('region'):
        return False
    import numpy as np
    import cv2

    u, v, r, b = crop or (0, 0, 1, 1)
    left, top, right, bottom = line['region']
    x = ((left + right) / 2 - u) * image.width / (r - u)
    y = ((top + bottom) / 2 - v) * image.height / (b - v)
    if (bottom - top) / (b - v) > 0.15 or (right - left) / (r - u) > 0.08:
        return False
    grey = np.asarray(image.convert('L'))
    _, _, stats, _ = cv2.connectedComponentsWithStats((grey < 208).astype('uint8'), 8)
    dots = []
    for i, j, w, h, area in stats[1:]:
        if (
            5 <= w <= image.height * 0.12
            and 0.75 * w <= h <= 1.25 * w
            and 0.15 * w * h <= area <= 0.48 * w * h
            and grey[j : j + h, i : i + w].min() >= 90
        ):
            dots.append((i + w / 2, j + h / 2, w))
    if len(dots) > 80:
        return False
    for cx, cy, w in dots:
        if abs(x - cx) > w / 2 or abs(y - cy) > w / 2:
            continue
        # At least four regularly spaced marks in the same row or a
        # parallel grid row aligned with this mark.
        for ax, ay, aw in dots:
            if abs(ax - cx) > 0.35 * w:
                continue
            xx = sorted(dx for dx, dy, dw in dots if abs(dy - ay) < 0.35 * w and abs(dw - w) < 0.35 * w)
            for a, c, d, e in zip(xx, xx[1:], xx[2:], xx[3:]):
                if (
                    c - a > 4 * w
                    and abs(d - c - (c - a)) < 0.5 * w
                    and abs(e - d - (c - a)) < 0.5 * w
                    and ax in (a, c, d, e)
                ):
                    return True
    return False


def reconcile(image, lines, read, crop=None):
    """Cross-check a detected short word against the original strip, retaining undo."""
    if not (
        1 <= len(lines) <= 2
        and 96 <= image.height <= 320
        and 2.05 * image.height <= image.width <= min(7 * image.height, 1200)
    ):
        return lines
    words = [line for line in lines if re.fullmatch('[a-zA-Z0-9]{4,18}', line['text'])]
    if len(words) != 1:
        return lines
    word = words[0]
    if len(lines) == 2 and not _grid(image, next(item for item in lines if item is not word), crop):
        return lines
    original = word['text']
    reads = read(image, False)
    if len(reads) != 1:
        return lines
    raw = reads[0][0]
    candidate = reread(image, reads, read, original)
    text, conf = candidate or (original, word['confidence'])
    if original != raw:
        same = original.lower() == raw.lower()
        loops = (
            original.islower()
            and raw.islower()
            and len(raw) == len(original)
            and original.replace('b', 'o') == raw
            and sum(a != b for a, b in zip(raw, original)) == 1
        )
        if not (same or loops or (text == raw and word['confidence'] < 0.89 and candidate)):
            return lines
        if word['confidence'] >= 0.97 and text != original:
            return lines
    if text == original and len(lines) == 1:
        return lines
    return [
        dict(
            word,
            raw_text=' '.join(item['text'] for item in lines),
            text=text,
            uncertain=True,
            confidence=min(conf, 0.89),
        )
    ]
