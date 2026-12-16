from pathlib import Path

from PIL import Image
import pytest

from coach.formula_notation import canonical_matrix

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / 'evaluation/formula-ocr/images'


@pytest.fixture
def print_fonts():
    from coach.formula_print import _typefaces
    if _typefaces() is None:
        pytest.skip('Build the frontend or run npm ci to supply the optional KaTeX fonts.')


def picture(name):
    return Image.open(IMAGES / (name + '.png')).convert('RGB')


def test_normal_array_format_requires_full_rows_and_complete_cells():
    body = r'{{\frac{x+1}{y-2}}}&{0}\\ {0}&{1}'
    candidate = r'\left[\begin{array}{l l}' + body + r'\end{array}\right]'
    assert canonical_matrix(candidate) == r'\begin{bmatrix}\frac{x+1}{y-2}&0\\0&1\end{bmatrix}'
    for altered in [candidate.replace('l l', 'l|l'), candidate.replace('y-2', ''),
                    candidate.replace('&{1}', ''), candidate + '^2', candidate.replace(']', ')'),
                    candidate.replace('x+1', 'x+1^{2}'), candidate.replace('l l', 'lll')]:
        assert canonical_matrix(altered) == altered


@pytest.mark.parametrize('name', ['advanced-baseline-digits-small', 'advanced-superscripts-small',
                                  'advanced-indexed-other-small', 'advanced-indexed-mixed-clean'])
def test_digits_keep_their_vertical_position_even_when_text_reading_is_flat(name, print_fonts):
    from coach.formula_print import printed_matrix
    expected = {
        'advanced-baseline-digits-small': (['a11','a12','a21','a22'], r'a11&a12\\a21&a22'),
        'advanced-superscripts-small': (['a11','a12','a21','a22'], r'a^{11}&a^{12}\\a^{21}&a^{22}'),
        'advanced-indexed-other-small': (['b13','b24','b31','b42'], r'b_{13}&b_{24}\\b_{31}&b_{42}'),
        'advanced-indexed-mixed-clean': (['A1','a2','C3','C4'], r'A_{1}&a_{2}\\C_{3}&c_{4}'),
    }
    values, body = expected[name]
    readings = iter(x for value in values for x in [value, value])
    result = printed_matrix(picture(name), lambda image, detect: [(next(readings), .99)])
    assert result['text'] == r'\begin{bmatrix}' + body + r'\end{bmatrix}'


@pytest.mark.parametrize('name', ['four-no-eye-clean', 'four-no-one-small', 'four-wide-zero-small',
                                  'tiny-zero-letter-small', 'advanced-fraction-missing-small'])
def test_no_context_or_missing_stroke_does_not_get_an_answer(name):
    from coach.formula_print import printed_matrix
    values = iter(t for ch in '00I1' for t in [ch, ch])
    assert printed_matrix(picture(name), lambda *_: [(next(values), .99)]) is None


def test_missing_or_weak_agreement_abstains():
    from coach.formula_print import printed_matrix
    for score in (.6, float('nan'), 1.5):
        assert printed_matrix(picture('advanced-indexed-mixed-small'), lambda *_: [('A1', score)]) is None
    assert printed_matrix(picture('advanced-indexed-mixed-clean'), lambda *_: [('A1', .99)]) is None


def test_camera_cleaning_does_not_modify_normal_print_or_blank_input():
    from coach.formula_photo import correct_lighting
    for image in [picture('matrix-clean'), picture('tiny-ambiguous-swapped-small'),
                  Image.new('RGB', (600,400), 'white')]:
        assert correct_lighting(image) is image


def test_camera_shading_keeps_fine_ink():
    from coach.formula_photo import correct_lighting
    original = picture('structure-fractions-clean')
    shadow = Image.new('L', original.size)
    for i in range(shadow.width):
        shadow.paste(120 + i*110//shadow.width, (i,0,i+1,shadow.height))
    dim = Image.composite(shadow, Image.new('L', original.size, 10), original.convert('L')).convert('RGB')
    corrected = correct_lighting(dim)
    assert corrected is not dim
    assert corrected.size == original.size
    assert min(corrected.getpixel((1,1))) > 235
    import numpy as np
    assert np.asarray(corrected.convert('L'))[np.asarray(original.convert('L')) < 20].max() < 75

def test_packed_fractions_use_rule_midpoints_and_require_every_leaf(print_fonts):
    from coach.formula_scripts import packed_fractions
    from PIL import ImageDraw
    expected = r'\begin{bmatrix}\frac{2}{7}&\frac{3}{8}\\\frac{4}{9}&\frac{5}{6}\end{bmatrix}'

    def check(image):
        values = iter(t for ch in '27384956' for t in [ch, ch])
        return packed_fractions(image, lambda *_: [(next(values), .99)])

    im = picture('advanced-fraction-values-clean')
    assert check(im)['text'] == expected
    for area in [(45, 75, 59, 77), (45, 51, 59, 73), (107, 124, 120, 147)]:
        edited = im.copy()
        ImageDraw.Draw(edited).rectangle(area, fill='white')
        assert check(edited) is None


@pytest.mark.parametrize('size', ['clean', 'small'])
def test_exponent_after_fraction_is_not_an_exponent_inside_numerator(size, print_fonts):
    from coach.formula_scripts import scripted_equation
    im = picture('four-fraction-script-' + size)
    raw = r'f(x)=\frac{x_{1}+1^{2}}{2}+x_{2}^{2}'
    expected = r'f(x)={\frac{x_{1}+1}{2}}^{2}+x_{2}^{2}'

    def check(image):
        readings = iter(t for v in ['f(x)', '1', '1', '2', '2', '2', '2'] for t in [v, v])
        return scripted_equation(image, lambda *_: [(next(readings), .99)], [raw])

    assert check(im)['text'] == expected
    from PIL import ImageDraw
    ImageDraw.Draw(im).rectangle(tuple(round(v * im.width) for v in (.68, .12, .73, .20)), fill='white')
    assert check(im) is None


def test_limited_generation_never_returns_partial_answer_or_changes_shared_decoder():
    import numpy as np
    from coach.formula_images import _decode
    from types import SimpleNamespace

    class Decoder:
        max_seq_len = 512
        eos_token = 2

        def __call__(self, value, temperature):
            return np.full((1, self.max_seq_len), value)

    model = SimpleNamespace(encoder_decoder=Decoder(), temperature=.001,
                            tokenizer=SimpleNamespace(token2str=lambda _: ['OK']), post_process=str)
    metadata = {}
    assert _decode(model, 7, 160, metadata) == ''
    assert metadata == {'raw_sequence_truncated': True}
    metadata = {}
    assert _decode(model, 2, 160, metadata) == 'OK'
    assert metadata == {}
    assert model.encoder_decoder.max_seq_len == 512


def test_separated_ink_keeps_fraction_children_and_rejects_missing_or_extra_marks():
    from coach.formula_ink import large_ink
    from PIL import ImageDraw
    page = Image.new('RGB', (270, 380), 'white')
    draw = ImageDraw.Draw(page)
    draw.line([(115, 60), (137, 40), (137, 133)], fill='black', width=6)
    draw.line([(120, 228), (142, 209), (142, 304)], fill='black', width=6)

    def one(*_):
        return [('1', .99)]

    assert large_ink(page, one) is None
    draw.line([(70, 173), (200, 174)], fill='black', width=5)
    assert large_ink(page, one)['text'] == r'\frac{1}{1}'
    assert large_ink(page, lambda *_: [('1', .6)]) is None
    draw.rectangle((176, 289, 181, 295), fill='black')
    assert large_ink(page, one) is None


def test_isolated_worker_can_read_plain_matrix_without_loading_formula_model():
    from coach.formula_images import recognize_formula

    def forbidden(*args):
        pytest.fail('fast matrix path invoked formula decoder')

    values = iter(ch for ch in '1 0 -2 3 4 5 -6 7 8'.split() for _ in range(2))
    result = recognize_formula(forbidden, picture('structure-square-clean'),
                               lambda *_: [(next(values), .99)], isolated=True)
    assert result['needs_confirmation'] is True
    assert result['structure']['method'] == 'matrix-cells'
    assert result['preprocessing']['structure_first']
    assert result['raw_text'] == ''
