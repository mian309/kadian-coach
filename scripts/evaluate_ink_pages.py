"""Local holdout: independent pen traces, new photo regions, handwritten pages."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote
from urllib.request import Request, urlopen
from PIL import Image, ImageOps

from evaluate_public_ocr import handwritten_cases, matches, prepare
from evaluate_proof_ocr import photo, SOURCES

REVISION = 'd64472260be9b5500bf5eda805c3a81608e9152a'
PAGES = {
    'positive': ('正定型与正定矩阵', '92985f9edb349271ccd69fa47fcf98a026bf92b3654c89769be44a331cef35f2'),
    'subspace': ('子空间', 'd5423b330f27ab8f5ddd683ba735390a6201deb44381ca459cdd2ad8e426585c'),
}
# Short visible spans in page order. These are *not* whole-page transcriptions.
SPANS = {
    'positive': [
        ['正定型', '正定阵', '半正定', '负定型', '不定型', '惯性指数'],
        ['必要性', '合同', '负定', '顺序主子式', '实对称阵', '正定型'],
        ['正定性', '正定阵', '归纳', '顺序主子式', '正惯性指数'],
        ['正定', '主子式', '主对角', '绝对值', '对角线', '反证', '矛盾', '特征值'],
        ['实对称阵', '合同', '非异阵', '主子式', '特征值', '推论'],
    ],
    'subspace': [
        ['欧氏空间', '子空间', '加法', '数乘', '线性空间', '封闭', '平凡子空间'],
        ['线性无关', '一组基', '子空间', '定义', '子空间', '平面'],
        ['子空间', '非空', '所有可能', '线性组合', '生成', '线性无关', '极大无关组'],
        ['不是子空间', '子空间', '维数公式', '一组基', '线性组合'],
        ['子空间', '直和', '不是直和', '等价', '基', '表示'],
        ['⇒', 'i', 'm'],
    ],
}


def examples(root):
    # Additional low contrast chalk photo, not used in the previous suites.
    with Image.open(root / 'proof-source-3.jpg') as im:
        for i, (box, target) in enumerate(
            [
                ((406, 365, 541, 425), r'p:X\to Y'),
                ((405, 425, 474, 467), r'x_{0}\in X'),
                ((200, 426, 341, 472), r'p(x_{0})=\gamma(0)'),
                ((404, 34, 602, 99), r'F:W\times I\to Y'),
            ]
        ):
            bounds = tuple(round(v * 1192 / 620 + offset) for v, offset in zip(box, (80, 364) * 2))
            yield f'faint-{i}', im.crop(bounds).convert('RGB'), [target]
    for i, (n, box, target) in enumerate(
        [
            (0, (476, 126, 545, 160), 'A(0,1)'),
            (0, (469, 163, 551, 197), 'D(-3,x)'),
            (0, (242, 339, 303, 371), 'C(-2,0)'),
            (0, (557, 132, 618, 164), 'B(x,3)'),
            (2, (417, 272, 460, 315), r'\frac{6-7}{2}'),
            (2, (572, 172, 611, 210), r'-\frac{1}{4}'),
            (2, (627, 439, 665, 488), r'\frac{15}{4}'),
            (2, (570, 388, 621, 450), r'\frac{16-1}{4}'),
        ]
    ):
        with Image.open(root / f'phone-source-{n}.jpg') as f:
            im = ImageOps.exif_transpose(f)
            region = im.crop(tuple(round(t * k) for t, k in zip(box, (im.width / 810, im.height / 608) * 2)))
            yield f'crop-{i}', region.convert('RGB'), [target]
    for i, (box, target) in enumerate(
        [
            ((168, 469, 309, 547), ['2x+5=7', '2x=']),
            ((390, 464, 558, 540), ['3x-3=11', '3x=']),
            ((166, 512, 281, 548), ['2x=']),
            ((401, 507, 540, 542), ['3x=']),
        ]
    ):
        yield f'board-context-{i}', photo(root, 5, box), target
    for name, im, target in handwritten_cases(
        root / 'mathwriting-2024-excerpt.tgz', split='valid', indices=[0, 22, 31, 34, 51, 58, 62, 63, 69, 70]
    ):
        for op, cl, p in [('(', ')', 'p'), ('[', ']', 'b')]:
            target = target.replace(op + r'\begin{matrix}', r'\begin{' + p + 'matrix}').replace(
                r'\end{matrix}' + cl, r'\end{' + p + 'matrix}'
            )
        yield name, im, [target]


def pages(root, download):
    root.mkdir(parents=True, exist_ok=True)
    for topic, (title, digest) in PAGES.items():
        path = root / (topic + '.pdf')
        if not path.exists() and download:
            url = (
                f'https://raw.githubusercontent.com/liigoQi/FDU_QihongXie_Advanced_Algebra/{REVISION}/'
                + quote('xqh-' + title + '.pdf')
            )
            with urlopen(
                Request(url, headers={'User-Agent': 'KadianCoach/1.23 OCR evaluation'}), timeout=45
            ) as f:
                data = f.read(45000000)
            if sha256(data).hexdigest() != digest:
                raise ValueError(topic)
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(topic)
        if not all((root / f'raw-{topic}-{k + 1}.png').is_file() for k in range(len(SPANS[topic]))):
            subprocess.run(
                ['pdftoppm', '-png', '-scale-to', '2140', str(path), str(root / f'raw-{topic}')], check=True
            )
        for i, targets in enumerate(SPANS[topic], 1):
            yield root / f'raw-{topic}-{i}.png', targets


def hits(text, targets):
    text = re.sub(r'\s+', '', text)
    offset = 0
    for t in targets:
        k = text.find(t, offset)
        yield k >= 0
        if k >= 0:
            offset = k + len(t)


def run(args):
    from coach.providers import recognize, _read_formula_text
    from coach.formula_socket import _FormulaDecoder, worker_image
    from coach.formula_images import recognize_formula

    prepare(args.data, args.download)
    board = args.data / 'proof-source-3.jpg'
    checksum = 'c604800281ade743e2a6e3c9b5045465ff9365c8be3792c588d6e177cdd6a039'
    if not board.exists() and args.download:
        req = Request(
            'https://upload.wikimedia.org/wikipedia/commons/b/b5/Math01.jpg',
            headers={'User-Agent': 'KadianCoach/1.23 OCR evaluation'},
        )
        with urlopen(req, timeout=45) as response:
            data = response.read(12 * 1024**2)
        if sha256(data).hexdigest() != checksum:
            raise ValueError('Unexpected blackboard file')
        board.write_bytes(data)
    if sha256(board.read_bytes()).hexdigest() != checksum:
        raise ValueError('Invalid blackboard file')
    if (
        sha256((args.data / 'proof-source-5.jpg').read_bytes()).hexdigest()
        != SOURCES['proof-source-5.jpg'][1]
    ):
        raise ValueError('Run evaluate_proof_ocr.py first')
    if args.browser_inputs:
        args.pages.mkdir(exist_ok=True, parents=True)
        _, sample, _ = next(handwritten_cases(args.data / 'mathwriting-2024-excerpt.tgz', indices=[72]))
        sample.save(args.pages / 'exponent-review.png')
    decoder = _FormulaDecoder()
    for name, im, target in examples(args.data):
        result = recognize_formula(decoder, worker_image(im), _read_formula_text, isolated=True)
        review = result.get('review', {})
        if review and (result['text'] or result['steps'] or not result['needs_confirmation']):
            raise ValueError('Unsafe: ' + name)
        actual = review.get('candidate', '').splitlines() or result['steps']
        exact = len(actual) == len(target) and all(matches(a, {'latex': b}) for a, b in zip(actual, target))
        yield dict(
            id=name,
            sha=sha256(im.tobytes()).hexdigest(),
            expected=target,
            actual=actual,
            exact=exact,
            choices=review.get('choices', []),
            choice_match=any(
                len(target) == 1 and matches(c, {'latex': target[0]}) for c in review.get('choices', [])
            ),
            fragment=review.get('fragment', ''),
            review=bool(review),
        )
    for path, targets in pages(args.pages, args.download):
        data = recognize(str(path))
        with Image.open(path) as im:
            digest = sha256(im.tobytes()).hexdigest()
        yield dict(
            id=path.stem,
            sha=digest,
            expected=targets,
            actual=data['text'],
            spans=list(hits(data['text'], targets)),
            regions=sum(bool(line.get('region')) for line in data['lines']),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'pages', 'report'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--browser-inputs', action='store_true')
    parser.add_argument('--baseline-report', type=Path)
    args = parser.parse_args()
    rows = list(run(args))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
    spans = [ok for row in rows for ok in row.get('spans', [])]
    print(
        'Complete formulas',
        sum(r.get('exact', False) for r in rows),
        '/',
        sum('exact' in r for r in rows),
        'Ordered page excerpts',
        sum(spans),
        '/',
        len(spans),
    )
    if args.baseline_report:
        old = json.loads(args.baseline_report.read_bytes())
        for a, b in zip(old, rows, strict=True):
            if (a['id'], a['sha'], a['expected']) != (b['id'], b['sha'], b['expected']):
                raise ValueError('Input changed')
            if a.get('exact') and (not b['exact'] or b['review'] and not a['review']):
                raise ValueError('Regression: ' + a['id'])
            if a.get('choice_match') and not (b['exact'] or b['choice_match']):
                raise ValueError('Choice lost: ' + a['id'])
            if 'spans' in a and any(x and not y for x, y in zip(a['spans'], b['spans'], strict=True)):
                raise ValueError('Page excerpt lost: ' + a['id'])
    if any(row.get('review') and row['actual'] and not row['exact'] for row in rows):
        raise ValueError('Incorrect suggestion')


if __name__ == '__main__':
    main()
