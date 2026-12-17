"""Ink geometry tests with a deterministic reader, no weights or downloads."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')

from coach.formula_pen import pen_layout, _row_check
from coach.formula_review import review_result
from coach.pen_expressions import _dotted, _inverse, _powers, _calls, _dotted_indices


def reader(*words):
    stream = iter(words)
    return lambda *_: [(next(stream, '?'), 0.98)]


def page(lines=2):
    paper = Image.new('RGB', (440, 170 * lines), 'white')
    pen = ImageDraw.Draw(paper)
    for i in range(lines):
        y = 29 + i * 170
        for x in (80, 282):
            pen.line([(x + 5, y), (x, y + 95)], '#17283f', 6)
        for dy in (34, 66):
            pen.line([(163, y + dy), (215, y + dy)], '#17283f', 6)
    return paper


def test_multiline_keeps_student_mistakes_and_order_out_of_primary_text():
    result = pen_layout(page(), reader(*(['1=2'] * 3 + ['1=1'] * 3)))
    assert result['candidate'] == '1=2\n1=1'
    answer = review_result(result)
    assert answer['steps'] == [] and answer['text'] == '' and answer['needs_confirmation']


@pytest.mark.parametrize(
    'words',
    [
        ['1=2', '1=2', '1=7'],
        ['1+2'] * 3,
        ['1=2+2'] * 3,
        ['1='] * 3,
        ['1=2'] * 3 + ['12=2'] * 3,
    ],
)
def test_multiline_rejects_partial_and_inconsistent_reads(words):
    assert not pen_layout(page(), reader(*words))


def test_six_rows_or_extra_marks_do_not_get_silently_dropped():
    assert not pen_layout(page(6), reader(*(['1=1'] * 18)))
    picture = page()
    ImageDraw.Draw(picture).line([(254, 25), (258, 30)], 'black', 6)
    assert not pen_layout(picture, reader(*(['1=1'] * 6)))


def matrix(skip=False, dangling=False):
    paper = Image.new('RGB', (540, 500), 'white')
    pen = ImageDraw.Draw(paper)
    for x, d in ((40, 1), (500, -1)):
        pen.line([(x + d * 63, 22), (x, 22), (x, 470), (x + d * 63, 470)], 'black', 5)
    for x, y in ((158, 100), (353, 100), (158, 320), (353, 320)):
        if skip and (x, y) == (353, 320):
            continue
        pen.line([(x, y), (x + 4, y + 75)], 'black', 5)
    if dangling:
        pen.line([(120, 215), (210, 215)], 'black', 5)
    return paper


def test_matrix_must_account_for_every_cell_and_bar():
    words = ['1'] * 12
    assert pen_layout(matrix(), reader(*words))['candidate'] == r'\begin{bmatrix}1&1\\1&1\end{bmatrix}'
    assert not pen_layout(matrix(skip=True), reader(*words))
    assert not pen_layout(matrix(dangling=True), reader(*words))
    assert not pen_layout(matrix(), reader(*(['1'] * 9 + ['7', '8', '1'])))


def test_row_context_cannot_change_unrelated_symbols_or_add_cells():
    picture = Image.new('L', (300, 100), 255)
    row = [(0, 0, (x, 12, 50, 60), None, False) for x in (30, 171)]
    for value in ('ak', 'a6b', 'ab', 'AB'):
        result = _row_check(picture, row, ['a', '6'], reader(*([value] * 3)))
        assert result == (['a', 'b'] if value == 'ab' else ['a', '6'])


def test_signed_power_needs_both_strokes_and_a_raised_position():
    base = (0, 30, 70, 130)
    assert _inverse(base, (85, 18, 40, 7), (144, 0, 9, 40))
    assert not _inverse(base, (85, 90, 40, 7), (144, 75, 9, 40))
    assert not _inverse(base, (85, 18, 8, 20), (144, 0, 9, 40))
    assert not _inverse(base, (85, 18, 40, 7), (144, 0, 40, 40))


def test_powers_transfer_to_new_bases_but_require_ocr_consensus():
    boxes = [
        (0, 20, 50, 180),
        (80, 60, 75, 145),
        (170, 15, 25, 50),
        (234, 56, 68, 142),
        (317, 30, 35, 8),
        (380, 3, 13, 65),
        (420, 21, 45, 178),
    ]
    symbol = {80: 'A', 170: '3', 234: 'C'}
    words = ['(AC)', '(A3C)', '(AC)']
    assert _powers(boxes, lambda b: symbol[b[0]], words) == '(A^{3}C^{-1})'
    assert not _powers(boxes, lambda b: symbol[b[0]], ['(AB)'] * 3)
    assert _powers(boxes[:-3] + boxes[-1:], lambda b: symbol[b[0]], words) == '(A^{3}C)'
    assert not _powers(boxes[:-2] + boxes[-1:], lambda b: symbol.get(b[0]), words)


def test_dotted_scripts_need_a_detached_dot_over_the_corresponding_stem():
    assert _dotted([(90, 8, 16, 7), (88, 48, 15, 57)]) == 'i'
    assert _dotted([(94, 8, 16, 7), (88, 48, 37, 57)]) == 'j'
    assert not _dotted([(30, 8, 16, 7), (88, 48, 37, 57)])
    assert not _dotted([(94, 8, 16, 45), (88, 48, 37, 57)])


def test_nested_subscripts_for_different_identifiers():
    boxes = [
        (0, 5, 71, 180),
        (97, 169, 9, 44),
        (98, 133, 5, 6),
        (156, 16, 39, 200),
        (206, 60, 77, 131),
        (300, 20, 30, 198),
        (399, 80, 50, 8),
        (400, 117, 44, 12),
        (492, 7, 90, 184),
        (604, 92, 55, 80),
        (692, 142, 11, 4),
        (690, 189, 16, 46),
    ]

    def views(parts, _):
        return (['Bi(T)'] if parts[0][0] == 0 else ['=TMi']) * 3

    args = (views, ['Bi(T)=TMi'] * 3, None)
    assert _dotted_indices(None, boxes, *args) == 'B_{i}(T)=T_{M_{i}}'
    boxes[-1] = (690, 30, 16, 46)
    assert not _dotted_indices(None, boxes, *args)


def test_fraction_never_fills_missing_numerator_or_guesses_function():
    left = [
        (0, 30, 76, 148),
        (110, 20, 37, 9),
        (177, 0, 10, 45),
        (204, 44, 51, 106),
        (288, 67, 58, 75),
        (355, 40, 26, 109),
        (410, 79, 54, 9),
        (411, 116, 58, 8),
    ]
    rhs = [
        (502, 125, 70, 121),
        (518, 87, 245, 23),
        (591, 145, 36, 99),
        (626, 3, 20, 66),
        (642, 166, 51, 65),
        (724, 144, 34, 96),
    ]
    symbols = {0: 'g', 288: 't', 502: 'h', 626: '3', 642: 't'}
    args = (lambda b: symbols.get(b[0]), ['g(t)=h(t)'] * 3, lambda *_: ['g'] * 3)
    assert _calls(left + rhs, *args) == r'g^{-1}(t)=\frac{3}{h(t)}'
    assert not _calls(left + rhs[:3] + rhs[4:], *args)
    symbols[502] = 'r'
    assert not _calls(left + rhs, *args)


@pytest.mark.parametrize('value', ['2x=4', 'x=5', '3(x-2)=9', '8/4=3'])
def test_algebra_rows_transcribe_even_false_equalities(value):
    from coach.equation_rows import _line

    crop = Image.new('L', (225, 50), 255)
    assert _line(crop, reader(value, value, value), single=False) == value


@pytest.mark.parametrize('value', ['3x²=8', 'a2=9', 'x==1', 'x=(2', '=4', 'x=1=2', 'x_1=3', '3+*=5'])
def test_never_flatten_scripts_or_silently_repair_a_row(value):
    from coach.equation_rows import _line

    assert _line(Image.new('L', (200, 50), 255), reader(value, value, value), single=False) is None


def test_last_row_can_remain_unfinished_but_must_be_confirmed():
    from coach.equation_rows import _line

    crop = Image.new('L', (135, 48), 255)
    assert _line(crop, reader('2x=', '2x=', '2x='), single=False) is None
    assert _line(crop, reader('2x=', '2x=', '2x='), single=False, final=True) == '2x='
    assert _line(crop, reader('2x=1', '2x=1', '2x=7'), single=False) is None


def test_stem_does_not_imply_a_joined_slash_or_power():
    from coach.ink_joined import _split_power, _joined_slash

    core = Image.new('L', (80, 120), 255)
    pen = ImageDraw.Draw(core)
    pen.line((10, 0, 10, 119), fill=0, width=4)
    assert not _joined_slash(core, (0, 0, 80, 120))
    assert _split_power(core, (0, 0, 80, 120), reader('y', 'y', 'y', '2', '2', '2')) is None


def test_lowercase_index_requires_clear_drop_and_agreement():
    from coach.ink_joined import _short_index

    boxes = [(0, 0, 80, 100), (90, 4, 80, 100), (175, 90, 30, 55)]

    def views(seq, _):
        return ['ABx'[boxes.index(seq[0])]] * 3

    assert _short_index(boxes, views, ['ABx', 'ABx', 'AB.']) == 'AB_{x}'
    assert _short_index(boxes, views, ['ABx', 'ABX', 'AB.']) is None
    boxes[-1] = (175, 34, 30, 55)
    assert _short_index(boxes, views, ['ABx'] * 3) is None
