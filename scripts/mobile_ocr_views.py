"""Repeatable lighting/JPEG and pen tests. These are synthetic views, not photos of students."""
import io
import json
from pathlib import Path

from PIL import Image


def camera_view(image, direction):
    import numpy as np

    # White paper under an off-centre light. Preserve a dark region and highlights.
    pixels = np.asarray(image.convert('RGB'), dtype=np.float32)
    y, x = np.mgrid[:image.height, :image.width]
    slope = .5 * x / image.width + .5 * y / image.height
    light = .41 + .55 * (slope if direction else 1 - slope)
    shaded = pixels * light[:, :, None] + 6
    buffer = io.BytesIO()
    Image.fromarray(np.clip(shaded, 0, 255).astype('uint8')).save(buffer, 'JPEG', quality=82)
    return Image.open(io.BytesIO(buffer.getvalue())).convert('RGB')


def mobile_views(root):
    folder = Path(root) / 'evaluation/formula-ocr'
    rows = {r['id']: r for r in json.loads((folder / 'manifest.json').read_bytes())}
    names = ['matrix-clean', 'structure-aug4-clean', 'structure-fractions-clean', 'plain-det-clean',
             'advanced-indexed-mixed-clean', 'advanced-superscripts-clean', 'tiny-ambiguous-swapped-clean',
             'advanced-fraction-symbols-clean', 'four-fraction-script-clean', 'four-oi-rect-clean',
             'complex-letters-indexed-small', 'advanced-fraction-values-clean']
    for name in names:
        with Image.open(folder / rows[name]['image']) as im:
            for direction in (0, 1):
                yield f'camera-{direction}-{name}', camera_view(im, direction), rows[name]
    for i, expected in enumerate(('1+2=3', '2+3=4', '2+3=5', '7-1=6', None, '3+2=6', '1+2=4')):
        if expected is None:
            continue
        with Image.open(folder / f'ink/ink-{i}.png') as im:
            yield f'pen-{i}', camera_view(im, i % 2), {'latex': expected}


def freehand_views():
    """Vary size and weight on independent strokes, separate from the font-based corpus."""
    from PIL import ImageDraw
    strokes = {
        'x': [[(4, 8), (22, 26), (55, 68), (68, 88)], [(64, 4), (30, 53), (0, 91)]],
        '1': [[(10, 31), (39, 3), (38, 96)]],
        '2': [[(5, 27), (9, 13), (19, 4), (43, 3), (58, 12), (60, 33),
               (50, 48), (2, 94), (67, 94)]],
        '3': [[(3, 19), (14, 6), (42, 4), (55, 14), (54, 34), (38, 47),
               (17, 48), (42, 47), (61, 61), (59, 79), (47, 91), (29, 96), (6, 88), (2, 80)]],
        '+': [[(0, 50), (68, 51)], [(35, 16), (34, 85)]],
    }
    for w in (5, 7):
        for kind, expected in [('index', 'x_1+x_2'), ('power', 'x^2+2'),
                                ('fraction', r'\frac{1}{2}'), ('sum', r'\frac{1}{2}+\frac{2}{3}')]:
            page = Image.new('RGB', (660, 390), 'white')
            draw = ImageDraw.Draw(page)

            def glyph(char, x, y, scale=1.):
                for line in strokes[char]:
                    draw.line([(x + round(a*scale), y + round(b*scale)) for a, b in line],
                              fill='#182e48', width=max(3, round(w*scale)), joint='curve')

            def fraction(x, num, den):
                glyph(num, x+25, 78)
                draw.line([(x, 190), (x+126, 188)], fill='#182e48', width=w)
                glyph(den, x+27, 210)

            if kind in ('index', 'power'):
                glyph('x', 105, 148)
                glyph('1' if kind == 'index' else '2', 195, 219 if kind == 'index' else 94, .62)
                glyph('+', 288, 145)
                if kind == 'index':
                    glyph('x', 413, 150)
                    glyph('2', 492, 218, .62)
                else:
                    glyph('2', 410, 144)
            elif kind == 'fraction':
                fraction(250, '1', '2')
            else:
                fraction(105, '1', '2')
                glyph('+', 290, 143)
                fraction(402, '2', '3')
            yield f'freehand-{kind}-{w}', page, {'latex': expected}
