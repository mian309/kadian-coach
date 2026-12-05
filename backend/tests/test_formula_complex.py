from pathlib import Path
import pytest
from PIL import Image,ImageDraw

pytest.importorskip('cv2')
ROOT=Path(__file__).resolve().parents[2]


def fixture(name):
    return Image.open(ROOT/'evaluation/formula-ocr/images'/f'{name}.png').convert('RGB')


@pytest.mark.parametrize('name',['structure-fractions-clean','structure-fractions-small'])
def test_fraction_matrix_uses_columns_and_math_axis_not_global_row_gaps(name):
    from coach.formula_complex_layout import fraction_matrix_layout
    layout=fraction_matrix_layout(fixture(name))
    assert len(layout['cells'])==2 and all(len(row)==2 for row in layout['cells'])
    assert layout['fractions'][0][0] and layout['fractions'][1][1]
    assert not layout['fractions'][0][1] and not layout['fractions'][1][0]
    for r,c in [(0,0),(1,1)]:
        numerator,denominator=layout['fractions'][r][c]
        assert numerator[3]<denominator[1]


def test_fraction_with_erased_denominator_is_not_rebuilt():
    from coach.formula_complex_layout import fraction_matrix_layout
    image=fixture('structure-fractions-clean')
    ImageDraw.Draw(image).rectangle((52,78,68,99),fill='white')
    assert fraction_matrix_layout(image) is None


@pytest.mark.parametrize('name',['holdout-quadratic-clean','holdout-quadratic-small'])
def test_equality_split_preserves_both_sides_and_all_scripts(name):
    from coach.formula_complex_layout import equation_sides
    image=fixture(name); left,right=equation_sides(image)
    assert left[2]<right[0] and left[1]==right[1]==0
    assert right[3]==image.height


@pytest.mark.parametrize('value',[r'2x_1^2+4x_1x_2-x_2^2',r'3y_{1}^{2}-5y_{1}y_{2}+2y_{2}^{2}'])
def test_quadratic_grammar_keeps_coefficients_and_scripts(value):
    from coach.formula_complex import quadratic_expression
    assert quadratic_expression(value)


@pytest.mark.parametrize('value',[r'x^3+y^2',r'x^2+\sum_i x_i',r'x^2+\frac{1}{2}',r'x^2=',r'x_1^2+'])
def test_quadratic_reconstruction_rejects_unsupported_or_appended_structure(value):
    from coach.formula_complex import quadratic_expression
    assert not quadratic_expression(value)


@pytest.mark.parametrize('name',['structure-two-matrices-clean','structure-two-matrices-small','complex-product-other-clean'])
def test_adjacent_matrix_crops_keep_both_complete_factors(name):
    from coach.formula_complex_layout import adjacent_matrices
    from coach.formula_layout import detect_layout
    image=fixture(name);boxes=adjacent_matrices(image)
    assert len(boxes)==2
    assert all(detect_layout(image.crop(box))['kind']=='matrix' for box in boxes)


def test_matrix_addition_is_not_rewritten_as_multiplication():
    from coach.formula_complex_layout import adjacent_matrices
    assert adjacent_matrices(fixture('complex-product-plus-clean')) is None


def test_well_formed_existing_quadratic_is_never_overwritten():
    from coach.formula_complex import quadratic_sides
    def unexpected(*args):
        raise AssertionError('No OCR needed for an already well-formed polynomial')
    assert quadratic_sides(fixture('holdout-quadratic-clean'),unexpected,unexpected,r'f(x)=2x_1^2+4x_1x_2-x_2^2') is None


def test_quadratic_sides_require_decoder_views_to_agree():
    from coach.formula_complex import quadratic_sides
    result=quadratic_sides(fixture('holdout-quadratic-clean'),lambda image:{'raw_text':r'x_1^2+x_2^2','text':r'x_1^2-x_2^2'},lambda image,detect:[('f(x)',.99)],r'f(x)=\broken')
    assert result is None


def test_even_agreeing_decoder_cannot_add_an_operator_missing_from_text():
    from coach.formula_complex import quadratic_sides
    reads=iter([[('f(x)',.99)],[('f(x)',.99)],[('2x2+4x1x2-x2',.99)],[('2x2+4x1x2-x2',.99)]])
    result=quadratic_sides(fixture('holdout-quadratic-clean'),lambda image:{'raw_text':r'2x_1^2+4x_1x_2-x_2^2+5','text':r'2x_1^2+4x_1x_2-x_2^2+5'},lambda image,detect:next(reads),r'f(x)=\broken')
    assert result is None


@pytest.mark.parametrize('name',['complex-fraction-nested-clean','complex-fraction-power-clean'])
def test_fraction_fallback_does_not_flatten_nested_fraction_or_power(name):
    from coach.formula_complex import recognize_complex
    def reader(image,detect):
        return [('23',.99)]
    assert recognize_complex(fixture(name),lambda image:{'text':'bad','raw_text':'bad'},reader,'bad') is None


@pytest.mark.parametrize('candidate',[r'9x_1^2+4x_1x_2-x_2^2',r'2x_9^2+4x_1x_2-x_2^2',r'2x_1+4x_1x_2-x_2^2'])
def test_quadratic_text_cannot_contradict_coefficients_or_visible_scripts(candidate):
    from coach.formula_complex import text_supports_polynomial
    assert not text_supports_polynomial('2x12+4x1x2-x22',candidate)


@pytest.mark.parametrize('name',['complex-letters-indexed-clean','complex-letters-indexed-small'])
def test_symbolic_fallback_cannot_drop_visible_indices_even_if_both_readers_do(name):
    from coach.formula_complex import recognize_complex
    from coach.formula_layout import detect_layout
    image=fixture(name);layout=detect_layout(image)
    assert layout is not None
    # A whole row is much wider than an isolated cell, at either scale.
    def reader(crop,detect):
        return [('aa' if crop.width/crop.height>2.8 else 'a',.99)]
    assert recognize_complex(image,lambda image:{'text':'bad','raw_text':'bad'},reader,'bad') is None


def test_fragmented_fraction_numerator_keeps_its_top_stroke():
    from coach.formula_complex_layout import fraction_matrix_layout
    layout=fraction_matrix_layout(fixture('complex-fraction-offdiag-small'))
    assert layout is not None and len(layout['cells'])==2
    numerator,_=layout['fractions'][1][0]
    assert numerator[1]==49 and numerator[3]==58


@pytest.mark.parametrize('candidate,accepted',[
    (r'2x_1^2+4x_1x_2-x_2^2',True),
    (r'2x_9^2+4x_1x_2-x_2^2',False),
    (r'2x_1+4x_1x_2-x_2^2',False),
    (r'2x_1^2+4x_1x_2-x_2^2+5',False),
])
def test_digit_ink_gate_checks_positions_and_consumes_all_source_symbols(candidate,accepted):
    from coach.formula_complex_layout import equation_sides
    from coach.formula_polynomial import polynomial_ink_support
    from coach.formula_structure import tight_crop
    image=fixture('holdout-quadratic-clean')
    right=tight_crop(image.crop(equation_sides(image)[1]))
    readings=iter([[(digit,.99)] for digit in ['2','2','2','2','1','1','4','4','1','1','2','2','2','2','2','2']])
    assert polynomial_ink_support(right,candidate,lambda image,detect:next(readings)) is accepted


def test_faint_matrix_layout_agrees_without_erasing_grey_minus():
    from coach.formula_layout import detect_layout
    image=fixture('structure-rect-tiny')
    assert detect_layout(image) is None
    first=detect_layout(image,threshold=180)
    assert first==detect_layout(image,threshold=200)
    assert len(first['cells'][0])==3 and first['cells'][0][1][0]==77
    assert image.getpixel((80,29))==(160,160,160)


def test_faint_matrix_fallback_does_not_create_a_missing_minus():
    from coach.formula_layout import detect_layout
    image=fixture('structure-rect-tiny')
    ImageDraw.Draw(image).rectangle((76,28,86,31),fill='white')
    for threshold in (180,200):
        layout=detect_layout(image,threshold=threshold)
        assert layout['cells'][0][1][0]>=88


def test_faint_matrix_uses_original_gray_pixels_and_rejects_unstable_grid(monkeypatch):
    from coach import formula_complex
    from coach.formula_layout import detect_layout
    image=fixture('structure-rect-tiny'); original=image.tobytes()
    stable=detect_layout(image,threshold=180)
    def recognize(source,single,reader,*,layout_override):
        assert source is image and source.getpixel((80,29))==(160,160,160)
        assert layout_override==stable
        return {'text':'matrix','method':'matrix-cells'}
    monkeypatch.setattr(formula_complex,'recognize_structure',recognize)
    assert formula_complex.faint_matrix(image,None,None)['method']=='faint-matrix'
    monkeypatch.setattr(formula_complex,'detect_layout',lambda image,threshold:stable if threshold==180 else None)
    assert formula_complex.faint_matrix(image,None,None) is None
    assert image.tobytes()==original
