"""Fresh photographs, human ink and annotated page regions. Keep raw sources local."""

import argparse
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from PIL import Image

from evaluate_ink_pages import REVISION
from evaluate_public_ocr import handwritten_cases, matches, prepare

PHOTOS = [
    (
        '7/77/Central_limit_theorem_problem_blackboard_001.JPG',
        '1bfc753fa227aa4e3d211df59b15a2c113cc21b7a91b4dbf3482f245736bf9de',
    ),
    ('f/fe/White_board_with_math.jpg', '3456367efb20da17bb5214b26659bf5d610ddf162a0275e0ca769a7a3ab5688b'),
]
PROOFS = {
    'basis': ('基变换与过渡矩阵', '3450b0ac663128483ffb251bf3bd3020331165968372a4bd2126953e4c72dd93'),
    'mapping': ('线性映射', 'c1de896fd5d1d60902bfc9ce51b0f4ab2b19fc563987f85f3bfce9efe549c9ab'),
}
# Markers on 411x532 thumbnails. One point inside each hand-selected
# phrase. Count region detection separately from exact text recall.
MARKERS = {
    'basis-1': [('formula', 234, 106, 'A'), ('margin', 82, 116, '旧基'), ('margin', 306, 156, '线性映射')],
    'basis-2': [('formula', 139, 195, 'A'), ('margin', 159, 393, '过渡'), ('margin', 262, 412, 'B')],
    'basis-3': [('formula', 190, 292, 'B'), ('margin', 303, 160, 'g'), ('margin', 308, 285, 'B')],
    'basis-4': [('formula', 155, 360, 'A'), ('margin', 289, 97, '向量'), ('margin', 297, 270, 'U')],
    'basis-5': [('margin', 206, 79, '旧基')],
    'mapping-1': [('formula', 181, 170, 'f'), ('margin', 298, 155, '没有'), ('margin', 196, 270, '线性变换')],
    'mapping-2': [('formula', 144, 199, '+'), ('margin', 253, 199, '加法'), ('margin', 321, 225, '封闭')],
    'mapping-3': [('formula', 197, 269, '0'), ('margin', 171, 254, '线性'), ('margin', 294, 287, '线性组合')],
    'mapping-4': [('formula', 163, 218, 'U'), ('margin', 316, 151, 'V'), ('margin', 338, 374, '还有')],
    'mapping-5': [('formula', 190, 201, '='), ('margin', 279, 67, 'V'), ('margin', 305, 105, 'V')],
}


def source(path, url, digest, download):
    if not path.exists() and download:
        data = b''
        for _ in range(20):
            if sha256(data).hexdigest() == digest:
                break
            headers = {
                'User-Agent': 'KadianCoach/1.24 public OCR evaluation',
                'Range': f'bytes={len(data)}-{len(data) + 3145727}',
            }
            with urlopen(Request(url, headers=headers), timeout=50) as response:
                if response.status == 206:
                    if not response.headers.get('Content-Range', '').startswith(f'bytes {len(data)}-'):
                        raise ValueError('Unexpected range')
                    data += response.read(3145728)
                else:
                    data = response.read(42000000)
                    break
        if sha256(data).hexdigest() != digest:
            raise ValueError(path)
        path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path)


def samples(root, pages, download):
    prepare(root, download)
    for index, (suffix, digest) in enumerate(PHOTOS):
        path = pages / f'board-{index}.jpg'
        source(path, 'https://upload.wikimedia.org/wikipedia/commons/' + suffix, digest, download)
        with Image.open(path) as im:
            if index:
                yield 'whiteboard', im.crop((458, 257, 676, 324)).convert('RGB'), '1+1=3-1'
            else:
                for i, (box, target) in enumerate(
                    [
                        ((1136, 905, 1354, 970), 'n>30'),
                        ((2957, 2060, 3187, 2171), r'x=\sqrt{n}'),
                        ((3406, 1930, 3705, 2040), '-80=0'),
                        ((2833, 2198, 2915, 2308), 'x^{2}'),
                        ((2880, 1199, 3146, 1347), r"\mu=\frac{1}{1'4}"),
                    ]
                ):
                    yield f'chalk-{i}', im.crop(box).convert('RGB'), target
    yield from handwritten_cases(
        root / 'mathwriting-2024-excerpt.tgz',
        split='valid',
        indices=[76, 77, 78, 79, 80, 83, 87, 88, 94, 96, 97, 99],
    )


def page_files(root, download):
    for name, (title, digest) in PROOFS.items():
        path = root / (name + '-source.pdf')
        source(
            path,
            f'https://raw.githubusercontent.com/liigoQi/FDU_QihongXie_Advanced_Algebra/{REVISION}/'
            + quote('xqh-' + title + '.pdf'),
            digest,
            download,
        )
        if len(list(root.glob('page-' + name + '-*.png'))) < 5:
            subprocess.run(
                [
                    'pdftoppm',
                    '-png',
                    '-scale-to',
                    '2140',
                    '-f',
                    '1',
                    '-l',
                    '5',
                    str(path),
                    str(root / ('page-' + name)),
                ],
                check=True,
            )
        for path in sorted(root.glob('page-' + name + '-*.png')):
            yield path, name + '-' + str(int(path.stem.split('-')[-1]))


def scan(args):
    from coach.providers import recognize, _read_formula_text
    from coach.formula_socket import _FormulaDecoder, worker_image
    from coach.formula_images import recognize_formula

    decoder = _FormulaDecoder()
    for name, im, target in samples(args.data, args.pages, args.download):
        result = recognize_formula(decoder, worker_image(im), _read_formula_text, isolated=True)
        review = result.get('review', {})
        if review and (result['text'] or result['steps'] or not result['needs_confirmation']):
            raise ValueError('Unconfirmed transcription')
        actual = review.get('candidate') or result['text']
        choices = review.get('choices', [])
        exact = matches(actual, {'latex': target})
        yield dict(
            id=name,
            sha=sha256(im.tobytes()).hexdigest(),
            expected=target,
            actual=actual,
            exact=exact,
            review=bool(review),
            choices=choices,
            choice_match=any(matches(t, {'latex': target}) for t in choices),
        )
    for path, name in page_files(args.pages, args.download):
        result = recognize(str(path))
        with Image.open(path) as im:
            digest = sha256(im.tobytes()).hexdigest()
        yield dict(id=name, sha=digest, expected=MARKERS[name], lines=result['lines'], actual=result['text'])


def assess(rows):
    for row in rows:
        if 'lines' not in row:
            continue
        regions = []
        for line in row['lines']:
            regions.append(line)
            regions.extend(line.get('notes', []))
        row['points'] = []
        for kind, x, y, s in row['expected']:
            found = []
            for r in regions:
                if not r.get('region') or r.get('kind') != kind:
                    continue
                l, t, a, b = r['region']
                if l <= x / 411 <= a and t <= y / 532 <= b and b - t < 0.10:
                    found.append(r.get('text', ''))
            row['points'].append((kind, bool(found), any(s in re.sub(r'\s+', '', v) for v in found)))


def browser_inputs(data, pages):
    from evaluate_ink_pages import examples
    name, image, _ = next(handwritten_cases(data / 'mathwriting-2024-excerpt.tgz', indices=[83]))
    if name != 'ink-02b7060b95d998eb':
        raise ValueError('Unexpected sample')
    image.save(pages / 'partial.png')
    # Only export a previously measured human trace, never the expected string.
    image = next(im for key, im, _ in examples(data) if key == 'ink-013f565c7a547d0b')
    image.save(pages / 'nested.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'pages', 'report'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--baseline-report', type=Path)
    parser.add_argument('--browser-inputs', action='store_true', help='Also requires evaluate_ink_pages data')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    args.pages.mkdir(exist_ok=True, parents=True)
    rows = list(scan(args))
    assess(rows)
    if args.browser_inputs:
        browser_inputs(args.data, args.pages)
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
    print(
        'Full',
        sum(bool(r.get('exact')) for r in rows),
        'choices',
        sum(bool(r.get('choice_match')) for r in rows),
    )
    for kind in ('formula', 'margin'):
        points = [p for r in rows for p in r.get('points', []) if p[0] == kind]
        print(
            kind,
            'regions',
            sum(p[1] for p in points),
            'text anchors',
            sum(p[2] for p in points),
            'of',
            len(points),
        )
    if args.baseline_report:
        for a, b in zip(json.loads(args.baseline_report.read_bytes()), rows, strict=True):
            if (a['id'], a['sha'], a['expected']) != (
                b['id'],
                b['sha'],
                json.loads(json.dumps(b['expected'])),
            ):
                raise ValueError('Input changed')
            if a.get('exact') and (not b['exact'] or b['review'] and not a['review']):
                raise ValueError('Lost transcription ' + a['id'])
            if a.get('choice_match') and not (b['choice_match'] or b['exact']):
                raise ValueError('Lost choice ' + a['id'])
            if any(
                x and not y
                for p, q in zip(a.get('points', []), b.get('points', []), strict=True)
                for x, y in zip(p[1:], q[1:])
            ):
                raise ValueError('Lost page marker ' + a['id'])
    if any(r.get('review') and r['actual'] and not r['exact'] for r in rows):
        raise ValueError('Incorrect single suggestion')


if __name__ == '__main__':
    main()
