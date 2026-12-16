from pathlib import Path

import pytest
from PIL import Image

from coach.formula_images import recognize_formula

ROOT = Path(__file__).resolve().parents[2] / 'evaluation/formula-ocr/images'


def picture(name):
    with Image.open(ROOT / (name + '.png')) as source:
        return source.convert('RGB')


def reader(*tokens):
    values = iter(value for token in tokens for value in (token, token))
    return lambda *_: [(next(values, '?'), .998)]


def check_review(name, tokens, kind):
    answer = recognize_formula(None, picture(name), reader(*tokens), isolated=True)
    assert answer['review']['kind'] == kind
    assert not answer['text'] and not answer['steps'] and not answer['raw_text']
    assert answer['needs_confirmation'] and not answer.get('structure')
    assert not answer['alternatives']
    return answer['review']


@pytest.mark.parametrize('size', ['clean', 'small'])
@pytest.mark.parametrize('group', ['advanced-fraction', 'tiny-nested'])
def test_incomplete_denominator_has_location_and_no_suggestion(group, size):
    review = check_review(f'{group}-missing-{size}', [], 'missing-denominator')
    assert not review.get('candidate')
    assert '第 1 行第 1 列' in review['prompt']
    assert ('内层' in review['prompt']) == (group == 'tiny-nested')


@pytest.fixture
def glyphs():
    from coach.formula_print import _typefaces
    if not _typefaces():
        pytest.skip('KaTeX glyphs unavailable')


@pytest.mark.parametrize('name, symbols, body', [
    ('four-no-one-small', '00II', r'O&0\\I&I'),
    ('four-no-eye-clean', '0011', r'O&0\\1&1'),
    ('four-wide-zero-small', '00I1', r'\mathbf{0}&0\\I&1'),
    ('tiny-zero-letter-small', '0000', r'O&0\\0&O'),
])
def test_ambiguous_letters_never_fill_the_answer(name, symbols, body, glyphs):
    review = check_review(name, symbols, 'lookalikes')
    assert review['candidate'] == r'\begin{pmatrix}' + body + r'\end{pmatrix}'


@pytest.mark.parametrize('size', ['clean', 'small', 'tiny'])
def test_two_lowered_digits_remain_one_index(size, glyphs):
    tokens = ['g(y)', 'y', '2', '11', '11', 'y', '2', '12', '12']
    review = check_review('four-y-double-' + size, tokens, 'double-index')
    assert review['candidate'] == 'g(y)=y_{11}^2+y_{12}^2'


def test_contradictory_readings_rejected(glyphs):
    from coach.formula_review import double_index, lookalikes
    image = picture('four-y-double-tiny')
    for a, b in [('I1', 'I1'), ('11', '12'), ('1', '1'), ('111', '111')]:
        assert not double_index(image, reader('g(y)', 'y', '2', a, b, 'y', '2', '12', '12'))
    assert not lookalikes(picture('four-no-one-small'), reader(*'0011'))
    assert not lookalikes(picture('four-wide-zero-small'), reader(*'00II'))
    assert not lookalikes(picture('tiny-ambiguous-swapped-small'), reader(*'0I10'))


def test_swapped_cells_use_image_positions_and_not_the_sample_order(glyphs):
    from coach.formula_layout import detect_layout
    from coach.formula_review import lookalikes
    image = picture('four-no-one-clean')
    # Reverse column order without reflecting the glyphs themselves.
    mirrored = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    for row in detect_layout(image)['cells']:
        for a, b, c, d in row:
            # Include the antialiased edges outside the binary ink box.
            mirrored.paste(image.crop((a-1, b-1, c+1, d+1)), (image.width-c-1, b-1))
    image = mirrored
    result = lookalikes(image, reader(*'00II'))
    assert result['candidate'] == r'\begin{pmatrix}0&O\\I&I\end{pmatrix}'


@pytest.mark.parametrize('size', ['clean', 'small'])
def test_text_only_fast_path_never_loses_bold_vector(size, glyphs):
    from coach.formula_scripts import column_polynomial
    from coach.formula_tiny_layout import local_equation_sides
    image = picture('quadratic-' + size)
    reads = []
    def fake(*_):
        reads.append(1)
        return [('q(x)', .999)]
    assert column_polynomial(image, local_equation_sides(image), fake) is None
    assert len(reads) == 2  # reject before reading any right-hand digits


def test_reject_handwritten_dropped_sign_and_non_finite_scores():
    from coach.formula_handwriting import _line_geometry, _read_views
    bars = [(5, 8, 32, 80), (41, 30, 28, 6), (42, 50, 26, 6), (93, 14, 38, 68)]
    assert _line_geometry('y=3', bars, 90)
    assert not _line_geometry('y=3', sorted(bars + [(72, 41, 18, 4)]), 90)
    for score in (float('nan'), float('inf'), .3, 1.01):
        assert not _read_views(picture('matrix-clean'), lambda *_: [('x=1', score)])


def test_ink_requires_matching_views_and_balanced_bars():
    from coach.formula_handwriting import _paired_bars, handwritten_line
    image = Image.new('RGB', (304, 185), 'white')
    for rect in [(18, 22, 74, 137), (93, 70, 139, 76), (92, 103, 137, 110), (195, 23, 217, 143)]:
        image.paste('black', rect)
    readings = iter(('x=1', 'x=0', 'x=1'))
    assert not handwritten_line(image, lambda *_: [(next(readings), .99)])
    boxes = [(1,10,45,90), (62,45,29,5), (62,60,29,6), (100,10,11,85),
             (120,8,47,82), (176,8,10,87)]
    assert _paired_bars(['A=1B1', 'A=IBI'], boxes, 100)['candidate'] == 'A=|B|'
    assert not _paired_bars(['A=1B1', 'A=ICI'], boxes, 100)
    assert not _paired_bars(['A=1B1', 'A=IBI'], boxes[:-1], 100)


def test_worker_restores_session_factory_on_failure(monkeypatch):
    import sys
    from types import SimpleNamespace
    from coach.formula_socket import _worker_model
    def factory():
        return SimpleNamespace(add_session_config_entry=lambda *args: None)
    utils = SimpleNamespace(SessionOptions=factory)
    def failing_loader():
        options = utils.SessionOptions()
        assert options.intra_op_num_threads == options.inter_op_num_threads == 1
        assert not options.enable_mem_pattern
        raise RuntimeError('model unavailable')
    module = SimpleNamespace(LaTeXOCR=failing_loader, utils_load=utils)
    monkeypatch.setitem(sys.modules, 'rapid_latex_ocr', module)
    with pytest.raises(RuntimeError, match='model unavailable'):
        _worker_model()
    assert utils.SessionOptions is factory
