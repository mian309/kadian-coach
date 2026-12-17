"""Opt-in public OCR evaluation. Raw photographs and pen traces stay local."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageOps

from evaluate_public_ocr import handwritten_cases, matches, prepare
from evaluate_board_notes import source
from evaluate_proof_ocr import SOURCES


def examples(root, download):
    prepare(root, download)
    name = 'proof-source-5.jpg'
    source(root / name, *SOURCES[name], download)
    photos = [
        (
            'phone-source-0.jpg',
            (810, 608),
            [
                ((117, 232, 178, 272), '(6,12)'),
                ((199, 248, 261, 287), 'A(1,1)'),
                ((289, 95, 353, 134), '(-4,3)'),
                ((564, 386, 610, 424), '(5,3)'),
            ],
        ),
        (
            'phone-source-1.jpg',
            (570, 760),
            [
                ((335, 137, 440, 193), r'x=\frac{4}{5}'),
                ((104, 370, 282, 421), r'x^{4}(6x-15)'),
                ((92, 290, 334, 363), r'g(x)=x^{6}-3x^{5}'),
            ],
        ),
        (
            name,
            (698, 579),
            [
                ((471, 323, 583, 364), '=10-8'),
                ((401, 400, 540, 435), r'x+3=\ldots'),
            ],
        ),
    ]
    for i, (file, dims, crops) in enumerate(photos):
        with Image.open(root / file) as raw:
            im = ImageOps.exif_transpose(raw)
            for k, (box, ref) in enumerate(crops):
                bounds = tuple(round(a * b / c) for a, b, c in zip(box, im.size * 2, dims * 2))
                yield f'camera-{i}-{k}', im.crop(bounds).convert('RGB'), ref
    for split, indices in [('valid', [2, 5, 32, 35, 47, 49, 64]), ('train', [16, 24, 35, 51, 53, 58, 86])]:
        yield from handwritten_cases(root / 'mathwriting-2024-excerpt.tgz', split=split, indices=indices)


def run(root, download):
    from coach.providers import _read_formula_text
    from coach.formula_images import recognize_formula
    from coach.formula_socket import worker_image, _FormulaDecoder

    decoder = _FormulaDecoder()
    for name, im, expected in examples(root, download):
        result = recognize_formula(decoder, worker_image(im), _read_formula_text, isolated=True)
        review = result.get('review', {})
        if review and (result['text'] or result['steps'] or not result['needs_confirmation']):
            raise AssertionError('Unconfirmed result ' + name)
        actual = review.get('candidate') or result['text']
        choices = review.get('choices', [])
        yield dict(
            id=name,
            sha=sha256(im.tobytes()).hexdigest(),
            expected=expected,
            actual=actual,
            exact=matches(actual, {'latex': expected}),
            choices=choices,
            review=bool(review),
            choice_match=any(matches(v, {'latex': expected}) for v in choices),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--baseline-report', type=Path)
    args = parser.parse_args()
    rows = list(run(args.data, args.download))
    args.report.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
    for subset in ('camera', 'ink'):
        group = [r for r in rows if r['id'].startswith(subset)]
        print(subset, len(group), sum(r['exact'] for r in group), sum(r['choice_match'] for r in group))
    if args.baseline_report:
        for old, new in zip(json.loads(args.baseline_report.read_bytes()), rows, strict=True):
            if any(old[k] != new[k] for k in ('sha', 'id', 'expected')):
                raise ValueError('Different input')
            if old['exact'] and (not new['exact'] or new['review'] and not old['review']):
                raise ValueError('Lost transcription ' + old['id'])
            if old['choice_match'] and not (new['exact'] or new['choice_match']):
                raise ValueError('Lost choice ' + old['id'])
    if any(r['actual'] and r['review'] and not r['exact'] for r in rows):
        raise ValueError('Incorrect single suggestion')


if __name__ == '__main__':
    main()
