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


def proof_lines(texts, scores, boxes=None, *, size=None, crop=None):
    """An invalid layout falls back to the original recognizer order."""
    lines = [dict(text=str(t), confidence=float(s), uncertain=float(s) < 0.85) for t, s in zip(texts, scores)]
    if len(lines) != len(texts) or not all(math.isfinite(line['confidence']) for line in lines):
        return [dict(text=str(t), confidence=0.0, uncertain=True) for t in texts]
    try:
        if lines and boxes is not None and len(boxes) == len(lines):
            rects = [_box(box) for box in boxes]
            out = []
            regions = []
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
                    x, y, r, b = regions[-1]
                    u, v, q, w = rects[i]
                    regions[-1] = min(x, u), min(y, v), max(r, q), max(b, w)
                    prev['text'] += ' ' + line['text']
                    prev.update(
                        confidence=min(prev['confidence'], line['confidence']), uncertain=True, joined=True
                    )
                else:
                    first = rects[i]
                    out.append(line.copy())
                    regions.append(first)
            if size and min(size) > 0:
                left, top, right, bottom = crop or (0, 0, 1, 1)
                for line, rect in zip(out, regions):
                    x, y, r, b = (max(0, min(1, v / d)) for v, d in zip(rect, size * 2))
                    if x < r and y < b:
                        line['region'] = [
                            round(a + t * (end - a), 6)
                            for a, t, end in zip((left, top) * 2, (x, y, r, b), (right, bottom) * 2)
                        ]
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
    if size and min(size) >= 760 and len(lines) >= 8:
        _page_review(lines)
    return lines


# Only repair a small set of technical word fragments, inside a matching
# subject and collocation. Never insert a sign, negation or proof direction.
_TERMS = (
    (r'合[回网问国](?=于|变换)', '合同'),
    (r'顺[房序]主(?:就式?|式|子试)', '顺序主子式'),
    (r'(?<=所有)主就(?=全|均|都)', '主子式'),
    (r'非异[降陈](?=[A-Z])', '非异阵'),
    (r'归纳假[没段]', '归纳假设'),
    (r'(?<=列)向[是呈](?![否为])', '向量'),
    (r'(?<=对角)元[来束](?=全|均|都|的)', '元素'),
    (r'(?<=交汇处)元束(?=组成)', '元素'),
    (r'推[治沦](?=\s*\d)', '推论'),
    (r'线[生牲]无关', '线性无关'),
    (r'向[是呈](?=为基的线性组合)', '向量'),
    (r'(?<=线性)构构(?=，|。|\s|$)', '同构'),
    (r'(?<=保持)性组合', '线性组合'),
)
_MIXED = re.compile(r'(?:[Il1O0][=+\-]|[=+\-][Il1O0]|[A-Za-z]\d|[×≤≥⇒⇔∈∀∃]|[上下]标)')


def _page_review(lines):
    """Keep all source words, geometry and order for side-by-side verification."""
    text = '\n'.join(line['text'] for line in lines)
    if len(re.findall(r'正定|特征值|向量|矩阵|线性|子空间|实对称|行列式|主子式', text)) < 2:
        return
    for line in lines:
        s = line['text']
        if _MIXED.search(s):
            line.update(uncertain=True, check_symbols=True)
        corrected = s
        for pattern, word in _TERMS:
            corrected = re.sub(pattern, word, corrected)
        if corrected != s:
            line.setdefault('raw_text', s)
            line.update(text=corrected, uncertain=True)


def _inline_group(box, first):
    return abs(box[1] + box[3] - first[1] - first[3]) <= 0.55 * (first[3] - first[1])
