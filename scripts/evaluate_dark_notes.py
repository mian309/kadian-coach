"""Reproducible layout checks on grayscale copies of public handwritten notes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.parse import quote

from PIL import Image

from evaluate_board_notes import source
from evaluate_ink_pages import REVISION

DOCUMENTS = {
    'quad': ('二次型的化简与矩阵的合同', '2c008684f075a1716d6243c1071e120396ed4657ce837c0542444042c847866d'),
    'space': (
        '线性空间 向量间的线性关系',
        '7e7b96b42b0dff3470f63cc385bf7b49902c285e4871f5b8e70af9e3bf7d8022',
    ),
}
# Visible centres and snippets on 411 x 532 previews. A hit requires the correct placement.
# Controls are body text or formula locations, not additional positive markers.
MARKS = {
    'quad-1': [
        ('side', 303, 88, '双曲线'),
        ('side', 302, 95, '抛物线'),
        ('between', 156, 90, '最高次'),
        ('body', 118, 99, ''),
    ],
    'quad-2': [('side', 270, 167, '二次'), ('body', 151, 78, '')],
    'quad-3': [
        ('side', 290, 146, '对角阵'),
        ('between', 225, 315, '基变换'),
        ('between', 168, 376, '旧'),
        ('body', 129, 307, ''),
    ],
    'quad-4': [('side', 298, 384, '对角'), ('body', 107, 130, '')],
    'quad-5': [('side', 321, 412, '其中'), ('body', 122, 325, '')],
    'quad-6': [('side', 290, 287, '分块'), ('between', 119, 239, '分块'), ('body', 158, 270, '')],
    'quad-7': [('body', 152, 160, '')],
    'quad-8': [('side', 311, 367, '对称'), ('body', 146, 283, '')],
    'space-1': [('side', 62, 204, '向量'), ('body', 179, 198, '')],
    'space-2': [
        ('side', 314, 80, '线性空间'),
        ('between', 229, 183, '有改动'),
        ('between', 132, 266, '次数'),
        ('body', 212, 197, ''),
    ],
    'space-3': [('side', 289, 214, '行'), ('body', 146, 254, '')],
    'space-4': [('between', 196, 428, '列分块'), ('body', 141, 340, '')],
    'space-5': [('side', 260, 195, '非'), ('between', 100, 149, '常数'), ('body', 148, 270, '')],
    'space-6': [('side', 318, 303, '线性无关'), ('body', 192, 303, '')],
    'space-7': [('side', 302, 442, '线性'), ('between', 223, 208, '向量'), ('body', 172, 221, '')],
    'space-8': [('body', 193, 132, '')],
}


def run(folder, download):
    from coach.providers import recognize

    for key, (title, digest) in DOCUMENTS.items():
        path = folder / (key + '-source.pdf')
        url = f'https://raw.githubusercontent.com/liigoQi/FDU_QihongXie_Advanced_Algebra/{REVISION}/' + quote(
            'xqh-' + title + '.pdf'
        )
        source(path, url, digest, download)
        subprocess.run(
            [
                'pdftoppm',
                '-png',
                '-scale-to',
                '2140',
                '-f',
                '1',
                '-l',
                '8',
                str(path),
                str(folder / ('page-' + key)),
            ],
            check=True,
        )
        for number in range(1, 9):
            name = key + '-' + str(number)
            (page,) = [
                p for p in folder.glob('page-' + key + '-*.png') if int(p.stem.split('-')[-1]) == number
            ]
            dest = folder / ('mono-' + page.name)
            with Image.open(page) as im:
                mono = im.convert('L').convert('RGB')
                mono.save(dest)
                fingerprint = sha256(mono.tobytes()).hexdigest()
            result = recognize(str(dest))
            areas = [a for row in result['lines'] for a in (row, *row.get('notes', ())) if a.get('placement')]
            points = []
            for kind, x, y, expected in MARKS[name]:
                found = []
                for item in areas:
                    l, t, r, b = item['region']
                    if (
                        l <= x / 411 <= r
                        and t <= y / 532 <= b
                        and (kind == 'body' or item['placement'] == kind)
                    ):
                        found.append(item['text'])
                points.append(
                    (kind, x, y, expected, bool(found), any(expected in s.replace(' ', '') for s in found))
                )
            yield dict(id=name, sha=fingerprint, points=points, actual=result['text'], areas=areas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--baseline-report', type=Path)
    args = parser.parse_args()
    args.pages.mkdir(parents=True, exist_ok=True)
    rows = list(run(args.pages, args.download))
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    for kind in ('side', 'between', 'body'):
        subset = [p for row in rows for p in row['points'] if p[0] == kind]
        print(kind, len(subset), 'marked', sum(p[4] for p in subset), 'anchors', sum(p[5] for p in subset))
    if args.baseline_report:
        for before, after in zip(json.loads(args.baseline_report.read_bytes()), rows, strict=True):
            if any(before[k] != after[k] for k in ('id', 'sha', 'actual')):
                raise AssertionError('Source or main text changed ' + before['id'])
            for a, b in zip(before['points'], after['points'], strict=True):
                if (
                    tuple(a[:4]) != b[:4]
                    or (a[0] == 'body' and b[4] and not a[4])
                    or (a[0] != 'body' and ((a[4] and not b[4]) or (a[5] and not b[5])))
                ):
                    raise AssertionError((before['id'], a, b))


if __name__ == '__main__':
    main()
