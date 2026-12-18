"""Opt-in evaluation. Keep real phone, trajectory and ink controls separate."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageOps

from evaluate_public_ocr import prepare, handwritten_cases, matches

# Phone crops in EXIF-corrected preview coordinates. No colour conversion.
PHONES = [
    (
        'SHARP AQUOS S3',
        (770, 578),
        [
            ((451, 118, 518, 156), 'A(0,1)'),
            ((385, 96, 429, 133), '(9,9)'),
            ((377, 282, 438, 324), '(-2,3)'),
            ((388, 196, 424, 230), 'y=3'),
        ],
    ),
    (
        'ONEPLUS A6013',
        (563, 750),
        [
            ((144, 34, 289, 98), r'g^{\prime}(x)=0'),
            ((143, 325, 353, 374), '6x^{5}-15x^{4}=0'),
            ((218, 390, 339, 444), r'x=\frac{15}{6}'),
            ((181, 75, 385, 138), '4x^{3}-5x^{4}=0'),
            ((109, 606, 347, 693), r'f(x)=\frac{x^{2}}{x^{2}+3}'),
        ],
    ),
    (
        'vivo 1935',
        (770, 578),
        [
            ((143, 28, 270, 71), '7x^{2}+3x+4'),
            ((447, 76, 481, 107), r'\frac{7}{2}x'),
            ((590, 416, 631, 468), r'\frac{15}{4}'),
        ],
    ),
]
# Black-ink writing samples, supplied manually for local testing. No redistribution.
PENS = [
    (
        'pi-black-7.jpg',
        'e308682a7e7ac996f8f3a6fa9e6f9601151854b37886561d2a54e708b4830a12',
        346,
        [
            (19, 53, 68, 69, 'TR52'),
            (87, 96, 145, 117, 'Black'),
            (90, 142, 154, 166, 'Black'),
            (14, 170, 85, 192, 'medium'),
            (92, 219, 159, 242, 'Black'),
            (92, 291, 146, 314, 'Black'),
        ],
    ),
    (
        'tws-black-7.jpg',
        'a7e7c20c214042dcba5ffbc1ae53701ad19cf1433414078d25ce0d7607eb6de4',
        351,
        [
            (18, 46, 70, 63, 'TR68'),
            (88, 89, 144, 113, 'Black'),
            (87, 139, 148, 163, 'Black'),
            (12, 163, 80, 188, 'medium'),
            (90, 208, 156, 235, 'Black'),
            (89, 284, 145, 304, 'Black'),
        ],
    ),
]


def region(im, size, rect):
    return im.crop(tuple(round(a * b / c) for a, b, c in zip(rect, im.size * 2, size * 2))).convert('RGB')


def samples(data, pen_dir):
    prepare(data, False)
    for i, (camera, size, points) in enumerate(PHONES):
        with Image.open(data / f'phone-source-{i}.jpg') as src:
            if src.getexif().get(272, '').strip() != camera:
                raise ValueError('Camera model mismatch')
            im = ImageOps.exif_transpose(src)
            for j, (rect, target) in enumerate(points):
                yield f'phone-{i}-{j}', region(im, size, rect), target
    yield from handwritten_cases(
        data / 'mathwriting-2024-excerpt.tgz', split='train', indices=[2, 21, 36, 50, 55, 60, 77, 81, 82, 87]
    )
    if pen_dir:
        for name, checksum, width, points in PENS:
            path = pen_dir / name
            if sha256(path.read_bytes()).hexdigest() != checksum:
                raise ValueError(name)
            with Image.open(path) as im:
                for j, (*rect, word) in enumerate(points):
                    yield f'control-{name}-{j}', region(im, (width, 500), rect), word


def measure(data, pen_dir):
    import tempfile
    from coach.providers import _read_formula_text, recognize
    from coach.formula_images import recognize_formula
    from coach.formula_socket import _FormulaDecoder, worker_image

    model = _FormulaDecoder()
    for key, frame, target in samples(data, pen_dir):
        control = {}
        if key.startswith('control-'):
            # Only character recognition: never count these as formulas.
            raw = _read_formula_text(frame, False)
            value = ''.join(s for s, _ in raw).strip()
            exact = value == target
            review = {}
            with tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / 'word.png'
                frame.save(p)
                detected = recognize(str(p))
            if not detected['needs_confirmation']:
                raise AssertionError(key + ' was not sent for confirmation')
            control = dict(detected=detected['text'], detected_exact=detected['text'] == target)
        else:
            result = recognize_formula(model, worker_image(frame), _read_formula_text, isolated=True)
            review = result.get('review', {})
            if review and (result['text'] or result['steps'] or not result['needs_confirmation']):
                raise ValueError(key + ' was inserted before confirmation')
            value = review.get('candidate') or result['text']
            exact = matches(value, {'latex': target})
        options = review.get('choices', [])
        yield dict(
            id=key,
            sha=sha256(frame.tobytes()).hexdigest(),
            expected=target,
            exact=exact,
            actual=value,
            review=bool(review),
            choices=options,
            choice_match=any(matches(x, {'latex': target}) for x in options),
            **control,
        )


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('data', 'report', 'pen-dir', 'baseline-report'):
        parser.add_argument('--' + name, type=Path, required=name in ('data', 'report'))
    args = parser.parse_args()
    rows = list(measure(args.data, args.pen_dir))
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
    if args.baseline_report:
        for a, b in zip(json.loads(args.baseline_report.read_bytes()), rows, strict=True):
            if any(a[k] != b[k] for k in ('sha', 'id', 'expected')):
                raise AssertionError('Input mismatch')
            if a['exact'] and (not b['exact'] or b['review'] and not a['review']):
                raise AssertionError('Degraded ' + b['id'])
            if a['choice_match'] and not (b['exact'] or b['choice_match']):
                raise AssertionError('Lost choice ' + b['id'])
            if a.get('detected_exact') and not b.get('detected_exact'):
                raise AssertionError('Detection degraded ' + b['id'])
    controls = [r for r in rows if 'detected_exact' in r]
    if controls:
        print('Detected words', sum(c['detected_exact'] for c in controls), '/', len(controls))
    for name in ('phone', 'ink', 'control'):
        subset = [r for r in rows if r['id'].startswith(name)]
        print(
            name,
            len(subset),
            'exact',
            sum(r['exact'] for r in subset),
            'choices',
            sum(r['choice_match'] for r in subset),
        )
