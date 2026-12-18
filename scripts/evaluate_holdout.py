"""Fixed, opt-in holdout for real camera photos and whole proof pages.

Download sources separately as documented. No access to the network, no
expected strings supplied to the recognizer. Preserve the first reports.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageOps

from evaluate_formula_ocr import matches

# Crops in upright preview coordinates. Exclude the answer blanks.
CAMERA = {
    'nx2': (
        '0340f446cd99ddd3335e7a4cfe5c274cc5853f2092c0b0b6baede18391d25fb1',
        'iPhone 12 Pro Max',
        (510, 680),
        [
            ((237, 40, 367, 123), '7-3'),
            ((247, 145, 366, 224), '8-4'),
            ((262, 240, 378, 323), '5+2'),
            ((81, 335, 227, 418), '11+13'),
            ((85, 420, 226, 500), '15+16'),
            ((85, 512, 228, 597), '17+13'),
        ],
    ),
    'nx3': (
        '64f544943b8c9412e391d06bedee40f3152ddc50c92de85a2b1aec35eb72783e',
        'iPhone 12 Pro Max',
        (740, 555),
        [
            ((33, 211, 185, 321), r'9\times\frac{8}{27}'),
            ((30, 319, 179, 403), r'\frac{4}{5}\times\frac{1}{2}'),
            ((25, 400, 199, 491), r'\frac{2}{3}\times\frac{9}{10}'),
            ((449, 219, 631, 318), r'\frac{27}{40}\div36'),
            ((449, 316, 632, 408), r'\frac{2}{9}\times\frac{6}{7}'),
            ((462, 408, 634, 495), r'14\div\frac{7}{15}'),
        ],
    ),
    'nx4': (
        '823edc380bca04457c8d79e30dcf48622a2bf56b9e0dc3de97a20ce0150ff25d',
        'iPhone 12 Pro Max',
        (740, 555),
        [
            ((240, 354, 280, 424), r'\frac{8}{7}'),
            ((347, 347, 389, 415), r'\frac{4}{5}'),
            ((453, 320, 492, 389), r'\frac{5}{10}'),
            ((492, 390, 535, 457), r'\frac{10}{9}'),
            ((579, 323, 617, 401), r'\frac{8}{7}'),
        ],
    ),
    'nx5': (
        '4b31586d39cf650b19136dc8cedce98d473add7ccc3d1547f8abd8b66b0e5f8c',
        'iQOO Z5',
        (510, 680),
        [
            ((69, 331, 254, 438), r'10\div4'),
            ((82, 444, 242, 533), r'11\div4'),
            ((76, 543, 240, 634), r'12\div5'),
        ],
    ),
    'Mathnote894462': (
        'a0ddfb8ce2a92f8a5fb48bc30bfebaa7cb7ed257437a9b2cb846a560564d3162',
        'GT-I9301I',
        (551, 980),
        [
            ((137, 144, 247, 237), r'\frac{\partial f}{\partial x}(0,0)'),
            ((168, 431, 328, 546), r'\frac{\partial f}{\partial y}(0,0)=0'),
            ((139, 514, 193, 608), r'\frac{\partial f}{\partial x}'),
            ((82, 770, 149, 866), r'\frac{\partial f}{\partial x}'),
            ((323, 860, 410, 917), '(x,y)=(0,0)'),
        ],
    ),
}
PAGES = {
    'mapping': (
        'c1de896fd5d1d60902bfc9ce51b0f4ab2b19fc563987f85f3bfce9efe549c9ab',
        {
            6: ['线性映射的矩阵表示', '唯一线性映射', '保持加法', '保持数乘'],
            9: ['表示矩阵', '线性同构', '线性映射的复合', '矩阵乘法'],
            12: ['限制映射', '映射法则', '保持加法', '保持数乘'],
            15: ['线性同构', '表示矩阵可逆', '线性组合表示', '基础解系'],
        },
    ),
    'quad': (
        '2c008684f075a1716d6243c1071e120396ed4657ce837c0542444042c847866d',
        {
            10: ['惯性定理', '可逆线性替换', '规范标准型', '非异矩阵'],
            11: ['系数矩阵', '规范标准型', '正惯性指数', '负惯性指数'],
        },
    ),
}


def checked(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path)
    return path


def inputs(root):
    for key, (digest, camera, size, blocks) in CAMERA.items():
        with Image.open(checked(root / (key + '.jpg'), digest)) as src:
            if src.getexif().get(272) != camera:
                raise ValueError(key)
            im = ImageOps.exif_transpose(src)
            if key == 'Mathnote894462':
                im = im.transpose(Image.Transpose.ROTATE_90)
            for i, (box, target) in enumerate(blocks):
                crop = tuple(round(x * b / a) for x, a, b in zip(box, size * 2, im.size * 2, strict=True))
                yield f'{key}-{i + 1}', im.crop(crop).convert('RGB'), target


def run(root):
    from coach.providers import _read_formula_text, recognize
    from coach.formula_socket import _FormulaDecoder, worker_image
    from coach.formula_images import recognize_formula
    import tempfile

    model = _FormulaDecoder()
    for name, frame, target in inputs(root):
        ans = recognize_formula(model, worker_image(frame), _read_formula_text, isolated=True)
        review = ans.get('review', {})
        actual = review.get('candidate') or ans['text']
        if review and (ans['text'] or ans['steps'] or not ans['needs_confirmation']):
            raise AssertionError(name)
        options = review.get('choices', [])
        score = 0
        if matches(actual, {'latex': target}):
            score = 2 if review else 3
        elif any(matches(x, {'latex': target}) for x in options):
            score = 1
        yield dict(
            id=name,
            sha=sha256(frame.tobytes()).hexdigest(),
            target=target,
            score=score,
            actual=actual,
            choices=options,
            review=bool(review),
        )
    del model
    with tempfile.TemporaryDirectory() as tmp:
        for key, (digest, pages) in PAGES.items():
            path = checked(root / (key + '-source.pdf'), digest)
            for n, labels in pages.items():
                f = Path(tmp) / 'page'
                subprocess.run(
                    [
                        'pdftoppm',
                        '-png',
                        '-scale-to',
                        '2140',
                        '-singlefile',
                        '-f',
                        str(n),
                        '-l',
                        str(n),
                        str(path),
                        str(f),
                    ],
                    check=True,
                )
                with Image.open(f.with_suffix('.png')) as frame:
                    fingerprint = sha256(frame.convert('RGB').tobytes()).hexdigest()
                content = recognize(str(f.with_suffix('.png')))['text']
                text = ''.join(content.split())
                pos = 0
                flags = []
                for anchor in labels:
                    p = text.find(anchor, pos)
                    flags.append(p >= 0)
                    if p >= 0:
                        pos = p + len(anchor)
                yield dict(
                    id=f'{key}-{n}',
                    sha=fingerprint,
                    target=labels,
                    hits=flags,
                    score=sum(flags),
                    text_sha=sha256(content.encode()).hexdigest(),
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', required=True, type=Path)
    p.add_argument('--report', required=True, type=Path)
    p.add_argument('--baseline-report', type=Path)
    args = p.parse_args()
    if args.report.exists():
        raise SystemExit('Choose a fresh output file')
    rows = list(run(args.data))
    with args.report.open('x', encoding='utf8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    images = [x for x in rows if 'hits' not in x]
    pages = [x for x in rows if 'hits' in x]
    print(
        'Photos by level (miss, choice, single, direct)',
        [sum(x['score'] == i for x in images) for i in range(4)],
    )
    print('Whole-page anchors', sum(x['score'] for x in pages), '/', sum(len(x['hits']) for x in pages))
    if args.baseline_report:
        for a, b in zip(json.loads(args.baseline_report.read_bytes()), rows, strict=True):
            if any(a[k] != b[k] for k in ('id', 'sha', 'target')):
                raise AssertionError('Changed case')
            if a['score'] > b['score'] or any(
                i and not j for i, j in zip(a.get('hits', ()), b.get('hits', ()), strict=True)
            ):
                raise AssertionError('Regression ' + b['id'])


if __name__ == '__main__':
    main()
