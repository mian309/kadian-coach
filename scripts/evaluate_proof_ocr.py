"""Separate OCR stress set. No photos or font files in the repository."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import urllib.request

from PIL import Image, ImageOps, ImageDraw, ImageFont
from evaluate_public_ocr import ROOT, prepare, handwritten_cases
from evaluate_formula_ocr import matches

SOURCES = {
    'proof-source-0.jpg': [
        'https://upload.wikimedia.org/wikipedia/commons/8/87/Formulas_on_an_old_blackboard_(Unsplash).jpg',
        '41bd4791e93c5bbf9fa49907c66c30a714eb391329539c794c7ba0557ba2cdf5',
    ],
    'proof-source-1.jpg': [
        'https://upload.wikimedia.org/wikipedia/commons/3/37/P11-10-17_13.36Matem%C3%A1tica,o_saber_do_pensar..jpg',
        '1c8eaacfc6397fed4275e75ea4e319010c5fadd1eb861aa0eb4434c97c1e0ea1',
    ],
    'proof-source-5.jpg': [
        'https://upload.wikimedia.org/wikipedia/commons/3/3e/%C3%89quations-modifications.jpg',
        '256f5a896a941d02905af300de94eaef8f9894b7fee192a2a7ef6cce0120b945',
    ],
}

# All eight first rows, in reading order. The second lines are deliberately unfinished.
WHITEBOARD = [
    ((151, 196, 329, 235), '5x+10=20'),
    ((369, 197, 552, 234), '2x+7=14'),
    ((147, 291, 340, 328), '2x+10=7+5x'),
    ((396, 289, 564, 326), '3x+8=10'),
    ((165, 374, 309, 411), 'x-5=1'),
    ((394, 376, 546, 413), '4x+3=7'),
    ((167, 465, 309, 506), '2x+5=7'),
    ((392, 464, 556, 504), '3x-3=11'),
]
PROOFS = [
    ['已知 A 为实对称矩阵', '设 A 的特征值为实数', '由定义可得下列结论'],
    ['设 x 为非零向量', '因为 A 的列向量线性无关', '所以 Ax 不等于零', '故原命题成立'],
    ['假设存在非零向量 x', '满足 Ax=0', '与列向量线性无关矛盾'],
    ['设 A 可逆', '由 AB=AC 得 A(B-C)=0', '两边左乘 A 的逆矩阵', '所以 B=C'],
    ['2x+3=11', '2x=11-3', '2x=8', 'x=4'],
    ['3x-2=10', '3x=10+2', '3x=12', 'x=5'],
    [
        '设 A 为方阵',
        '假设 A 不可逆',
        '则存在非零向量 x',
        '使得 Ax=0',
        '这与列向量线性无关矛盾',
        '所以 A 可逆',
    ],
    ['设 A 可逆，且 AB=AC', '令 D=B-C', '由分配律得 AD=0', '等式两边左乘 A 的逆矩阵', '可得 D=0', '因此 B=C'],
]


def images(root, font):
    for j, (box, ref) in enumerate(WHITEBOARD):
        yield 'board-' + str(j), 'formula', photo(root, 5, box), [ref]
    for j, (n, box, ref) in enumerate(
        [
            (1, (507, 274, 554, 325), r'\frac{C}{D}'),
            (1, (582, 276, 648, 343), r'\frac{2205}{700}'),
            (0, (149, 128, 216, 199), r'\frac{dS}{dt}'),
        ]
    ):
        yield 'mobile-' + str(j), 'formula', photo(root, n, box), [ref]
    for i, box in enumerate([(151, 236, 289, 277), (399, 235, 517, 272)]):
        yield 'unfinished-' + str(i), 'formula', photo(root, 5, box), [['5x=', '2x='][i]]
    for split, indices in [('train', [7, 20, 38, 41, 45, 47, 48, 75, 78]), ('test', [2, 22, 23])]:
        for name, im, label in handwritten_cases(
            root / 'mathwriting-2024-excerpt.tgz', split=split, indices=indices
        ):
            label = label.replace(r'(\begin{matrix}', r'\begin{pmatrix}').replace(
                r'\end{matrix})', r'\end{pmatrix}'
            )
            label = label.replace(r'[\begin{matrix}', r'\begin{bmatrix}').replace(
                r'\end{matrix}]', r'\end{bmatrix}'
            )
            yield name, 'formula', im, [label]
    if font:
        for i, lines in enumerate(PROOFS):
            im = Image.new('RGB', (1100, 100 * len(lines) + 60), 'white')
            draw = ImageDraw.Draw(im)
            face = ImageFont.truetype(str(font), 46)
            for k, row in enumerate(lines):
                draw.text((48 + 35 * (k % 2), 30 + k * 100), row, font=face, fill='#192537')
            yield 'typeset-' + str(i), 'formula' if i in (4, 5) else 'text', im, lines
    # Larger overlapping crops evaluate the original second line in context.
    for i, box in enumerate(((155, 196, 329, 277), (373, 197, 552, 272))):
        yield 'context-' + str(i), 'formula', photo(root, 5, box), [WHITEBOARD[i][1], ('5x=', '2x=')[i]]


def photo(root, n, box):
    with Image.open(root / f'proof-source-{n}.jpg') as f:
        im = ImageOps.exif_transpose(f)
        w, h = (724, 600) if n == 5 else (730, 548)
        return im.crop(tuple(round(p * t) for p, t in zip(box, (im.width / w, im.height / h) * 2))).convert(
            'RGB'
        )


def main():
    from coach.providers import recognize, _read_formula_text
    from coach.formula_socket import _FormulaDecoder, worker_image
    from coach.formula_images import recognize_formula

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', type=Path, default=ROOT / 'output/public-ocr')
    ap.add_argument('--report', type=Path, required=True)
    ap.add_argument('--baseline-report', type=Path)
    ap.add_argument('--font', type=Path)
    ap.add_argument('--download', action='store_true')
    ap.add_argument(
        '--browser-inputs',
        action='store_true',
        help='Save the three local browser fixtures under the data directory',
    )
    args = ap.parse_args()
    prepare(args.data, args.download)
    for name, (url, digest) in SOURCES.items():
        p = args.data / name
        if not p.exists() and args.download:
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'KadianCoach/1.22.0 (https://github.com/mian309/kadian-coach; OCR evaluation)'
                },
            )
            with urllib.request.urlopen(req, timeout=45) as f:
                data = f.read(12 * 1024**2)
            if sha256(data).hexdigest() != digest:
                raise ValueError(name)
            p.write_bytes(data)
        if sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    rows = []
    decoder = _FormulaDecoder()
    with tempfile.TemporaryDirectory(dir=args.data) as folder:
        for name, mode, im, lines in images(args.data, args.font):
            if args.browser_inputs and name in ('typeset-1', 'typeset-5', 'context-0'):
                im.save(args.data / (name + '.png'))
            if mode == 'formula':
                r = recognize_formula(decoder, worker_image(im), _read_formula_text, isolated=True)
            else:
                pic = Path(folder) / 'proof.png'
                im.save(pic)
                r = recognize(str(pic))
            candidate = r.get('review', {}).get('candidate', '')
            if r.get('review') and (r['text'] or r['steps'] or not r['needs_confirmation']):
                raise RuntimeError('Unconfirmed candidate promoted')
            actual = candidate.splitlines() if candidate else r['steps']

            def same(a, b):
                if mode == 'text':
                    return re.sub(r'\s+', '', a) == re.sub(r'\s+', '', b)
                return matches(a, {'latex': b})

            exact = len(lines) == len(actual) and all(same(a, b) for a, b in zip(actual, lines))
            rows.append(
                dict(
                    id=name,
                    sha=sha256(im.tobytes()).hexdigest(),
                    expected=lines,
                    actual=actual,
                    review=bool(candidate),
                    exact=exact,
                    choices=r.get('review', {}).get('choices', []),
                    choice_match=any(
                        len(lines) == 1 and matches(c, {'latex': lines[0]})
                        for c in r.get('review', {}).get('choices', [])
                    ),
                    fragment=r.get('review', {}).get('fragment', ''),
                )
            )
            print(name, exact, flush=True)
    print(
        'Complete',
        sum(r['exact'] for r in rows),
        '/',
        len(rows),
        'including review only',
        sum(r['review'] and r['exact'] for r in rows),
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.baseline_report:
        old = json.loads(args.baseline_report.read_bytes())
        for a, b in zip(old, rows, strict=True):
            if (a['id'], a['sha'], a['expected']) != (b['id'], b['sha'], b['expected']):
                raise RuntimeError('Input changed')
            if a['exact'] and (not b['exact'] or b['review'] and not a['review']):
                raise RuntimeError('Regression: ' + a['id'])
            if a.get('choice_match') and not (b['exact'] or b['choice_match']):
                raise RuntimeError('Choice lost: ' + a['id'])
    if any(r['review'] and not r['exact'] for r in rows):
        raise RuntimeError('Incorrect candidate')


if __name__ == '__main__':
    main()
