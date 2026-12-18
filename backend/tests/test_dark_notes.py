"""A short line alone is not enough to classify a proof annotation."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')
from coach.proof_regions import mark_page


def sheet():
    image = Image.new('RGB', (940, 1200), 'white')
    draw = ImageDraw.Draw(image)
    rows = []

    def add(x, y, w, h, text):
        for a in range(x + 3, x + w - 12, 14):
            draw.rectangle((a, y + 3, a + 8, y + h - 4), outline='black', width=2)
            draw.line((a, y + 4, a + 8, y + h - 5), fill='black', width=2)
        line = dict(region=[x / 940, y / 1200, (x + w) / 940, (y + h) / 1200], text=text)
        rows.append(line)
        return line

    for i in range(9):
        add(100, 105 + 80 * i, 550, 38, '根据定义可推出结论')
    return image, rows, add


def test_separate_side_and_between_but_never_remove_original_rows():
    image, rows, add = sheet()
    side = add(730, 108, 151, 32, '补充条件')
    small = add(240, 150, 160, 24, '需非零')
    before = [(r['text'], list(r['region'])) for r in rows]
    mark_page(image, rows, lambda *_: [])
    assert side.get('placement') == 'side' and side['uncertain']
    assert small.get('placement') == 'between' and small['uncertain']
    assert [(r['text'], r['region']) for r in rows] == before


def test_ordinary_body_short_last_line_and_pure_formula_are_preserved():
    image, rows, add = sheet()
    add(100, 825, 134, 38, '结论成立')
    add(747, 110, 140, 22, 'AᵀA=I')
    add(321, 150, 120, 23, 'x² + y²')
    mark_page(image, rows, lambda *_: [])
    assert all('placement' not in r for r in rows)
    assert rows[-2]['kind'] == rows[-1]['kind'] == 'formula'


def test_uncovered_dark_strokes_reread_once_as_optional_note():
    image, rows, add = sheet()
    add(727, 108, 158, 32, '注释')
    rows.pop()
    add(310, 150, 154, 24, '注释')
    rows.pop()
    before = [s['text'] for s in rows]
    mark_page(image, rows, lambda *_: [('定义域', 0.97)])
    notes = [n for r in rows for n in r.get('notes', []) if n.get('placement')]
    assert sorted(n['placement'] for n in notes) == ['between', 'side']
    assert all(n['text'] == '定义域' for n in notes)
    assert [s['text'] for s in rows] == before


@pytest.mark.parametrize('reading', [('A=0', 0.96), ('批注', float('nan')), ('批注', 0.31), ('——', 0.99)])
def test_never_promote_low_confidence_or_formula_in_uncovered_space(reading):
    image, rows, add = sheet()
    for i in range(9):
        add(727, 108 + 80 * i, 158, 32, '注释')
        rows.pop()
    calls = []

    def reader(im, det):
        calls.append(im.size)
        return [reading]

    mark_page(image, rows, reader)
    assert not any(n.get('placement') for r in rows for n in r.get('notes', []))
    assert len(calls) <= 6


def test_interlinear_text_can_straddle_a_gap_in_the_main_line():
    image, rows, add = sheet()
    add(120, 849, 209, 35, '根据矩阵的定义')
    add(403, 848, 345, 37, '考虑该多项式对应的矩阵')
    note = add(309, 822, 103, 33, '至多三次')
    mark_page(image, rows, lambda *_: [])
    assert note.get('placement') == 'between' and note['uncertain']


def test_offset_note_can_extend_beyond_the_right_edge_of_a_theorem():
    image, rows, add = sheet()
    note = add(390, 555, 307, 33, '加入向量后先检查是否仍线性无关')
    body = add(384, 635, 290, 33, '故可推出非零解存在')
    mark_page(image, rows, lambda *_: [])
    assert note.get('placement') == 'between'
    assert not body.get('placement')
