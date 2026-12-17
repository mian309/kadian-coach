"""Join adjacent OCR fragments on one baseline without reordering proofs."""

import math
import re


def _box(points):
    if len(points) != 4:
        raise ValueError
    xs, ys = zip(*points)
    x, y, r, b = map(float, (min(xs), min(ys), max(xs), max(ys)))
    if not all(map(math.isfinite, (x, y, r, b))) or r <= x or b <= y:
        raise ValueError
    return x, y, r, b


def _inline(previous, current):
    x, y, r, b = previous
    u, v, q, w = current
    h = min(b - y, w - v)
    return (
        0 < h
        and max(b - y, w - v) <= 1.55 * h
        and -0.08 * h <= u - r <= 1.45 * h
        and min(b, w) - max(y, v) >= 0.68 * h
        and abs(v + w - y - b) < 0.55 * h
    )


def proof_lines(texts, scores, boxes=None):
    """An invalid layout falls back to the original recognizer order."""
    lines = [dict(text=str(t), confidence=float(s), uncertain=float(s) < 0.85) for t, s in zip(texts, scores)]
    if len(lines) != len(texts) or not all(math.isfinite(line['confidence']) for line in lines):
        return [dict(text=str(t), confidence=0.0, uncertain=True) for t in texts]
    try:
        if lines and boxes is not None and len(boxes) == len(lines):
            rects = [_box(box) for box in boxes]
            out = []
            first = rects[0]
            for i, line in enumerate(lines):
                if (
                    i
                    and _inline(rects[i - 1], rects[i])
                    and _inline_group(rects[i], first)
                    and min(out[-1]['confidence'], line['confidence']) >= 0.8
                    and not re.match(r'^(?:第\d+步|\d+[、)]|[(（]\d+[)）])', line['text'])
                    and len(out[-1]['text']) + len(line['text']) < 799
                ):
                    prev = out[-1]
                    prev['text'] += ' ' + line['text']
                    prev.update(
                        confidence=min(prev['confidence'], line['confidence']), uncertain=True, joined=True
                    )
                else:
                    first = rects[i]
                    out.append(line.copy())
            lines = out
    except (TypeError, ValueError, OverflowError):
        pass
    # A declaration is the only place a multiplication sign may suggest x.
    # Require independent evidence from a subsequent line and keep both reads.
    for i, line in enumerate(lines):
        s = line['text']
        if re.match(r'^(?:设|令|取)\s*×\s*为\s*(?:非零|单位)?向量', s) and any(
            re.search(r'(?<![a-z])x(?![a-z])', t['text']) for t in lines[i + 1 :]
        ):
            line.update(raw_text=s, text=s.replace('×', 'x', 1), uncertain=True)
    return lines


def _inline_group(box, first):
    return abs(box[1] + box[3] - first[1] - first[3]) <= 0.55 * (first[3] - first[1])
