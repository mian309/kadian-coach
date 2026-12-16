"""Separate hand-drawn matrix and multi-line checks. No model access to labels."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageDraw

from evaluate_formula_ocr import matches, ROOT
from evaluate_public_ocr import handwritten_cases, prepare


def matrices(root):
    archive = root / 'mathwriting-2024-excerpt.tgz'
    # All 2x2 test and validation matrices, plus two column vectors.
    for split, indices in [('test', [37]), ('valid', [12, 14, 23, 24, 29, 40, 50, 90])]:
        for name, image, label in handwritten_cases(archive, split=split, indices=indices):
            label = label.replace(r'\\ \end{matrix}', r'\end{matrix}')
            for left, right, env in [('(', ')', 'pmatrix'), ('[', ']', 'bmatrix')]:
                label = label.replace(left + r'\begin{matrix}', r'\begin{' + env + '}')
                label = label.replace(r'\end{matrix}' + right, r'\end{' + env + '}')
            yield 'matrix-' + name, image, [label]


def pen_cases(include_large=True):
    marks = {
        '1': [[(6, 20), (25, 3), (24, 68)]],
        '2': [[(2, 18), (9, 7), (23, 2), (38, 6), (40, 20), (34, 31), (2, 67), (47, 67)]],
        '3': [
            [
                (2, 13),
                (10, 4),
                (31, 3),
                (39, 10),
                (39, 23),
                (28, 32),
                (13, 34),
                (31, 34),
                (43, 46),
                (37, 63),
                (24, 69),
                (9, 65),
                (3, 56),
            ]
        ],
        '0': [
            [
                (22, 1),
                (9, 6),
                (2, 26),
                (3, 48),
                (9, 64),
                (25, 69),
                (39, 61),
                (45, 35),
                (42, 14),
                (32, 3),
                (21, 1),
            ]
        ],
        'x': [[(1, 6), (22, 31), (46, 63)], [(44, 2), (24, 31), (0, 64)]],
        '-': [[(0, 34), (41, 33)]],
        '+': [[(0, 34), (42, 33)], [(21, 13), (21, 55)]],
        '=': [[(1, 23), (43, 22)], [(2, 46), (41, 46)]],
    }
    for weight in (4, 6):

        def line(points):
            draw.line(points, width=weight, fill='#17283f', joint='curve')

        def write(text, x, y):
            for i, c in enumerate(text):
                for stroke in marks[c]:
                    line([(x + i * 68 + a, y + b + (i % 3) * 2) for a, b in stroke])

        for i, rows in enumerate(
            [['x+1=3', 'x=2'], ['2+1=3', '3-1=2', '2-1=1'], ['x=1+2', 'x=2'], ['1+1=2', '2+1=3']]
        ):
            page = Image.new('RGB', (456, 134 * len(rows)), 'white')
            draw = ImageDraw.Draw(page)
            for j, row in enumerate(rows):
                write(row, 36 + j * 13, 25 + j * 134)
            yield f'lines-{weight}-{i}', page, rows
        for i, cells in enumerate([['1', '0', '1', '2'], ['1/2', '0', '1', '2/3'], ['1', '-1', '2', '3']]):
            page = Image.new('RGB', (550, 560), 'white')
            draw = ImageDraw.Draw(page)
            for x, side in [(42, 1), (510, -1)]:
                line([(x + side * 52, 28), (x, 30), (x + 3, 528), (x + side * 50, 530)])
            values = []
            for j, cell in enumerate(cells):
                a, b = 157 + 217 * (j % 2), 151 + 250 * (j // 2)
                if '/' in cell:
                    write(cell[0], a - 24, b - 96)
                    line([(a - 58, b), (a + 61, b - 2)])
                    write(cell[2], a - 24, b + 22)
                    values.append(r'\frac{' + cell[0] + '}{' + cell[2] + '}')
                else:
                    write(cell, a - 28 - (len(cell) - 1) * 34, b - 36)
                    values.append(cell)
            yield (
                f'grid-{weight}-{i}',
                page,
                [r'\begin{bmatrix}' + '&'.join(values[:2]) + r'\\' + '&'.join(values[2:]) + r'\end{bmatrix}'],
            )

        if include_large:
            for i, rows in enumerate([['102', '231', '013'], ['321', '123', '210', '012']]):
                page = Image.new('RGB', (656, 212 * len(rows) + 72), 'white')
                draw = ImageDraw.Draw(page)
                for x, side in [(38, 1), (614, -1)]:
                    end = page.height - 28
                    line([(x + side * 76, 28), (x, 30), (x + 3, end), (x + side * 76, end + 2)])
                for r, row in enumerate(rows):
                    for col, c in enumerate(row):
                        write(c, 127 + 176 * col + r * 4, 104 + 212 * r - col * 5)
                yield (
                    f'large-{weight}-{i}',
                    page,
                    [r'\begin{bmatrix}' + r'\\'.join('&'.join(row) for row in rows) + r'\end{bmatrix}'],
                )


def main():
    from coach.providers import _read_formula_text
    from coach.formula_images import recognize_formula
    from coach.formula_socket import _FormulaDecoder, worker_image

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'output/public-ocr')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--baseline-report', type=Path)
    args = parser.parse_args()
    prepare(args.data, False)
    decoder = _FormulaDecoder()
    rows = []
    for name, image, answers in [*matrices(args.data), *pen_cases()]:
        result = recognize_formula(decoder, worker_image(image), _read_formula_text, isolated=True)
        review = result.get('review', {}).get('candidate', '')
        if review and (result['steps'] or result['text'] or not result['needs_confirmation']):
            raise RuntimeError('unconfirmed candidate promoted')
        actual = review.splitlines() if review else result['steps']
        exact = len(actual) == len(answers) and all(matches(a, {'latex': b}) for a, b in zip(actual, answers))
        rows.append(
            dict(
                id=name,
                sha=sha256(image.tobytes()).hexdigest(),
                expected=answers,
                actual=actual,
                review=bool(review),
                exact=exact,
            )
        )
        print(name, exact, flush=True)
    if args.baseline_report:
        old = json.loads(args.baseline_report.read_bytes())
        new = {r['id']: r for r in rows}
        assert len(new) == len(rows) and set(new) - {r['id'] for r in old} <= {
            f'large-{weight}-{index}' for index in (0, 1) for weight in (4, 6)
        }
        for a in old:
            b = new[a['id']]
            assert (a['id'], a['sha'], a['expected']) == (b['id'], b['sha'], b['expected'])
            assert not a['exact'] or b['exact'] and (a['review'] or not b['review']), b['id']
    args.report.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
    print('exact', sum(r['exact'] for r in rows), '/', len(rows))
    if any(r['review'] and not r['exact'] for r in rows):
        raise SystemExit('incorrect review candidate')


if __name__ == '__main__':
    main()
