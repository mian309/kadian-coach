"""Small, opt-in research evaluation. No image is distributed or sent to a service."""
import argparse
from hashlib import sha256
from itertools import chain
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageOps

from evaluate_formula_ocr import matches, ROOT

# See evaluation/formula-ocr/public-samples.md for the credits and terms.
SOURCES = {
    'phone-source-0.jpg': (
        'https://upload.wikimedia.org/wikipedia/commons/5/5f/Calculation_paper_with_the_process_of_math_problem.jpg',
        '2f343a8749f14fa0206772935d26059989a7401c9f7491bd2100f001093648d4'),
    'phone-source-1.jpg': (
        'https://upload.wikimedia.org/wikipedia/commons/2/22/Algebra_Homework_and_Review.jpg',
        '499c388cb98d667752248782c3ab763a3065b3eb9c51c763285c49d36a28e002'),
    'phone-source-2.jpg': (
        'https://upload.wikimedia.org/wikipedia/commons/2/2d/Theory_math_IMG_20220509_121508.jpg',
        '487c8f463ca09625e0be20611052beb45ba971d5ad30bcbbcbaa36f39abec26f'),
    'mathwriting-2024-excerpt.tgz': (
        'https://storage.googleapis.com/mathwriting_data/mathwriting-2024-excerpt.tgz',
        'cba038def001480a89962b25cb20a60df4c4145e94c86ef9d2af65f192cb82bc'),
}


def prepare(root, download):
    root.mkdir(exist_ok=True, parents=True)
    for name, (url, checksum) in SOURCES.items():
        path = root/name
        if not path.exists():
            if not download:
                raise SystemExit(f'Missing {name}. Read public-samples.md before using --download.')
            request = urllib.request.Request(url, headers={
                'User-Agent': 'KadianCoach/1.16.3 (https://github.com/mian309/kadian-coach; OCR evaluation)'})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(24 * 1024**2)
            if sha256(data).hexdigest() != checksum:
                raise SystemExit('Unexpected public file: ' + name)
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest() != checksum:
            raise SystemExit('Invalid checksum: ' + name)


def handwritten_cases(archive, *, split='test', indices=None):
    with tarfile.open(archive) as dataset:
        test = sorted(item for item in dataset.getnames() if '/'+split+'/' in item and item.endswith('.inkml'))
        if indices is None:
            indices = [3,10,12,21,31,48,54,55,58,59,66,68,69,71,72,74,76,77,81,83,85,90,98,99]
        for index in indices:
            key = test[index]
            ink = ET.fromstring(dataset.extractfile(key).read())
            meta = {n.attrib['type']: n.text for n in ink.findall('{*}annotation')}
            if meta['inkCreationMethod'] != 'human':
                raise ValueError('Expected a human trace')
            traces = [[tuple(float(v) for v in pt.split()[:2]) for pt in node.text.split(',')]
                      for node in ink.findall('{*}trace')]
            xs, ys = zip(*(pt for line in traces for pt in line))
            left, top = min(xs), min(ys)
            width, height = max(xs)-left, max(ys)-top
            scale = min(850/width, 300/height)
            paper = Image.new('RGB', (round(width*scale)+48, round(height*scale)+48), 'white')
            draw = ImageDraw.Draw(paper)
            for trace in traces:
                points = [(24+round((x-left)*scale),24+round((y-top)*scale)) for x,y in trace]
                draw.line(points, fill='#17283f', width=5, joint='curve')
                for x, y in (points[0], points[-1]):
                    draw.ellipse([x-2,y-2,x+2,y+2], fill='#17283f')
            yield 'ink-'+Path(key).stem, paper, meta['normalizedLabel']


# Crop coordinates measured on EXIF-oriented 810x608 or 570x760 previews.
PHOTO_CASES = [
    (0, (372, 143, 427, 185), '3y=21'),
    (0, (426, 144, 464, 186), 'y=7'),
    (0, (509, 286, 571, 316), 'x=10'),
    (0, (505, 407, 546, 442), 'x=5'),
    (0, (496, 439, 551, 496), 'y=-3'),
    (1, (174, 158, 267, 204), 'x^3=0'),
    (1, (88, 410, 166, 459), 'x=0'),
    (1, (73, 596, 143, 636), 'x=0'),
    (1, (318, 200, 398, 255), '=4/5'),
    (2, (160, 70, 228, 99), '2x+1'),
    (2, (198, 318, 269, 387), r'\frac{15}{4}'),
    (2, (420, 66, 516, 112), r'\frac{7x^2}{2x}=\frac{7}{2}x'),
]


def camera_cases(root):
    for n, (i, rect, target) in enumerate(PHOTO_CASES):
        with Image.open(root/f'phone-source-{i}.jpg') as source:
            im = ImageOps.exif_transpose(source)
            w, h = [(810, 608), (570, 760), (810, 608)][i]
            box = tuple(round(v * scale) for v, scale in zip(rect, (im.width/w, im.height/h)*2))
            yield f'phone-{i}-{n}', im.crop(box).convert('RGB'), target


def evaluate(root, isolated):
    from coach import providers
    if isolated:
        from coach.formula_socket import _FormulaDecoder, worker_image
        from coach.formula_images import recognize_formula
        model = _FormulaDecoder()

    sources = chain(camera_cases(root), handwritten_cases(root/'mathwriting-2024-excerpt.tgz'))
    results = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/'sample.png'
        for name, image, reference in sources:
            image.save(path)
            start = time.perf_counter()
            if isolated:
                result = recognize_formula(model, worker_image(image), providers._read_formula_text, isolated=True)
            else:
                result = providers.recognize(str(path), 'formula')
            suggestion = result.get('review', {}).get('candidate', '')
            choices = result.get('review', {}).get('choices', [])
            if result.get('review') and (result['text'] or result['steps'] or not result['needs_confirmation']):
                raise RuntimeError('A suggestion was silently promoted: ' + name)
            results.append({
                'id': name, 'expected': reference, 'actual': result['text'],
                'input_sha256': sha256(image.tobytes()).hexdigest(),
                'seconds': round(time.perf_counter()-start, 3),
                'match': matches(result['text'], {'latex': reference}),
                'choices': choices, 'choice_match': any(matches(s, {'latex': reference}) for s in choices),
                'candidate': suggestion, 'review_match': bool(suggestion and matches(suggestion, {'latex': reference})),
            })
            print(name, 'match' if results[-1]['match'] else 'review' if results[-1]['review_match'] else 'miss',
                  flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT/'output/public-ocr')
    parser.add_argument('--report', type=Path, default=ROOT/'output/public-ocr/report.json')
    parser.add_argument('--download', action='store_true', help='Fetch only the four fixed public originals')
    parser.add_argument('--isolated', action='store_true', help='Use the one-shot inference strategy with warm weights')
    parser.add_argument('--baseline-report', type=Path, help='Check every prior success on identical inputs')
    args = parser.parse_args()
    if os.getenv('KADIAN_FORMULA_SOCKET'):
        raise SystemExit('Run locally without a configured production worker')
    prepare(args.data, args.download)
    rows = evaluate(args.data, args.isolated)
    report = {'results': rows, 'isolated': args.isolated, 'regressions': []}
    for group, count in [('phone', 12), ('ink', 24)]:
        selected = [r for r in rows if r['id'].startswith(group+'-')]
        if len(selected) != count or len({r['id'] for r in selected}) != count:
            raise ValueError('Unexpected sample set')
        report[group] = {'samples': count, 'matches': sum(r['match'] for r in selected),
                         'review_matches': sum(r['review_match'] for r in selected),
                         'choice_matches': sum(r['choice_match'] for r in selected),
                         'wrong_candidates': sum(bool(r['candidate']) and not r['review_match'] for r in selected)}
    if args.baseline_report:
        previous = json.loads(args.baseline_report.read_bytes())['results']
        def identity(items):
            return [(r['id'], r['input_sha256'], r['expected']) for r in items]
        if identity(previous) != identity(rows):
            raise ValueError('Inputs or annotations changed')
        report['regressions'] = [b['id'] for a, b in zip(previous, rows)
                                 if not b['match'] and (a['match'] or (a['review_match'] and not b['review_match'])
                                     or (a.get('choice_match') and not b['review_match'] and not b['choice_match']))]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'results'}))
    if report['regressions'] or any(report[k]['wrong_candidates'] for k in ('phone', 'ink')):
        sys.exit('Review regressions or incorrect suggestions')


if __name__ == '__main__':
    main()
