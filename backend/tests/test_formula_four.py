from pathlib import Path
import pytest
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[2]


def test_original_tiny_digit_has_two_pixel_preserving_reads():
    from coach.formula_evidence import source_digit
    crop=Image.open(ROOT/'evaluation/formula-ocr/images/complex-quadratic-y-tiny.png').crop((114,30,117,37))
    calls=[]
    def reader(image,detect):
        calls.append(image.size)
        return [('1',.99)]
    assert source_digit(crop,reader)[0]=='1'
    assert calls==[(22,30),(25,37)]


@pytest.mark.parametrize('readings',[[('1',.99),('2',.99)],[('1',.93)],[('I',.99)],[('11',.99)],[('1',float('nan'))],[('1',1.01)]])
def test_source_digit_never_guesses_from_disagreement_or_non_digit(readings):
    from coach.formula_evidence import source_digit
    crop=Image.open(ROOT/'evaluation/formula-ocr/images/complex-quadratic-y-tiny.png').crop((114,30,117,37))
    values=iter(readings*2)
    assert source_digit(crop,lambda im,det:[next(values)]) is None


def test_source_digit_cannot_flatten_two_digits_or_dangling_mark():
    from coach.formula_evidence import source_digit
    image=Image.new('RGB',(15,12),'white');d=ImageDraw.Draw(image)
    d.rectangle((2,2,3,9),fill='black');d.rectangle((8,2,9,9),fill='black')
    assert source_digit(image,lambda im,det:[('1',.99)]) is None


@pytest.mark.parametrize(('value','expected'),[
    (r'f(x)={\frac{x_{1}^{2}}{2}}+x_{2}^{2}',r'f(x)=\frac{x_{1}^{2}}{2}+x_{2}^{2}'),
    (r'{{\frac{1}{2}}}',r'\frac{1}{2}'),
    (r'{\frac{1}{2}}^{2}',r'\frac{1}{2}^{2}'),
    (r'\frac{{\frac{1}{2}}}{3}',r'\frac{\frac{1}{2}}{3}'),
    (r'x^{\frac{1}{2}}',r'x^{\frac{1}{2}}'),
    (r'\frac{1}{2+3}',r'\frac{1}{2+3}'),
    (r'{x+y}^{2}',r'{x+y}^{2}'),
    (r'\frac{1}{2}^{3}',r'\frac{1}{2}^{3}'),
    (r'{\bf x}+{\frac{1}{2}}',r'{\bf x}+{\frac{1}{2}}'),
    (r'\sqrt{{\frac{1}{2}}}',r'\sqrt{{\frac{1}{2}}}'),
    (r'\frac{1}{}',r'\frac{1}{}'),
    (r'{\frac{1}{2}',r'{\frac{1}{2}'),
    (r'\frac12',r'\frac12'),
    (r'\text{{\frac{1}{2}}}',r'\text{{\frac{1}{2}}}'),
])
def test_fraction_group_normalization_preserves_argument_and_script_scope(value,expected):
    from coach.formula_notation import normalize_fraction_groups
    assert normalize_fraction_groups(value)==expected
    assert normalize_fraction_groups(expected)==expected


def test_notation_parser_is_bounded():
    from coach.formula_notation import normalize_fraction_groups
    for value in ['{'*1000+r'\frac{1}{2}'+'}'*1000,'x'*5000]:
        assert normalize_fraction_groups(value)==value


def ambiguous_fixture(name='complex-letters-ambiguous-clean'):
    return Image.open(ROOT/'evaluation/formula-ocr/images'/f'{name}.png').convert('RGB')


def test_ambiguous_matrix_requires_cell_row_and_context_agreement():
    from coach.formula_evidence import ambiguous_matrix
    values=iter(['0','0','0','0','I','I','1','1','OI','OI','01','01','00','00','I1','I1'])
    result=ambiguous_matrix(ambiguous_fixture(),lambda im: {},lambda im,det:[(next(values),.99)])
    assert result['text']==r'\begin{pmatrix}O&0\\I&1\end{pmatrix}'


@pytest.mark.parametrize('changed',['0I','O1','OO','OI1','01'])
def test_context_cannot_change_anchor_or_invent_cell(changed):
    from coach.formula_evidence import ambiguous_matrix
    values=iter(['0','0','0','0','I','I','1','1',changed,changed])
    assert ambiguous_matrix(ambiguous_fixture(),lambda im: {},lambda im,det:[(next(values),.99)]) is None


@pytest.mark.parametrize('name',['tiny-zero-letter-clean','tiny-zero-letter-small'])
def test_no_real_letter_anchor_no_ambiguous_matrix_promotion(name):
    from coach.formula_evidence import ambiguous_matrix
    assert ambiguous_matrix(ambiguous_fixture(name),lambda im: {},lambda im,det:[('0',.99)]) is None


def test_source_components_separate_abutting_y_and_index_without_splitting_a_glyph():
    from coach.formula_evidence import source_columns
    crop=Image.open(ROOT/'evaluation/formula-ocr/images/complex-quadratic-y-tiny.png').crop((120,26,132,39))
    assert source_columns(crop)==[(0,7),(7,12)]
    image=Image.new('RGB',(16,16),'white');d=ImageDraw.Draw(image)
    d.line((2,2,10,13),fill='black',width=2)
    assert len(source_columns(image))==1


def test_stacked_exponent_and_index_share_one_source_column():
    from coach.formula_evidence import source_columns
    image=Image.new('RGB',(16,24),'white');d=ImageDraw.Draw(image)
    d.rectangle((3,1,7,8),fill='black');d.rectangle((4,15,8,22),fill='black')
    assert source_columns(image)==[(3,9)]


@pytest.mark.parametrize('row_text',['O1','000','0','I0'])
def test_complete_matrix_row_cannot_disagree_with_cell_evidence(row_text):
    from coach.formula_evidence import ambiguous_matrix
    values=iter(['0','0','0','0','I','I','1','1','OI','OI','01','01',row_text,row_text])
    assert ambiguous_matrix(ambiguous_fixture(),lambda im:{},lambda im,det:[(next(values),.99)]) is None


def test_formatting_preserves_raw_alternatives_and_confirmation(monkeypatch):
    from coach import formula_images
    raw=r'f(x)={\frac{x_1^2}{2}}+x_2^2'
    monkeypatch.setattr(formula_images,'single_formula',lambda *args:{'text':raw,'raw_text':raw,'steps':[raw],'alternatives':[], 'needs_confirmation':True})
    result=formula_images.recognize_formula(None,Image.new('RGB',(20,20)))
    assert result['text']==r'f(x)=\frac{x_1^2}{2}+x_2^2'
    assert result['raw_text']==raw and result['previous_text']==raw
    assert result['alternatives'][0]['text']==raw
    assert result['steps']==[result['text']] and result['needs_confirmation'] is True


def test_matrix_context_disagreement_between_sizes_is_rejected():
    from coach.formula_evidence import ambiguous_matrix
    values=iter(['0','0','0','0','I','I','1','1','OI','0I'])
    assert ambiguous_matrix(ambiguous_fixture(),lambda im:{},lambda im,det:[(next(values),.99)]) is None


def test_matrix_row_invalid_confidence_cannot_validate_context():
    from coach.formula_evidence import ambiguous_matrix
    values=iter([(v,.99) for v in ['0','0','0','0','I','I','1','1','OI','OI','01','01']]+[('00',1.01),('00',1.01),('I1',.99),('I1',.99)])
    assert ambiguous_matrix(ambiguous_fixture(),lambda im:{},lambda im,det:[next(values)]) is None


def test_numeric_route_cannot_silently_turn_different_round_glyphs_into_zero():
    from coach.formula_structure import recognize_structure
    values=iter(['0','0','0','0','1','1','1','1'])
    assert recognize_structure(ambiguous_fixture('four-no-eye-clean'),lambda im:{},lambda im,det:[(next(values),.99)]) is None


def test_same_printed_zeros_still_form_a_numeric_matrix():
    from coach.formula_structure import recognize_structure
    values=iter([v for v in ['0','0','1','1','0','0'] for _ in range(2)])
    result=recognize_structure(ambiguous_fixture('four-only-digits-clean'),lambda im:{},lambda im,det:[(next(values),.99)])
    assert result['text']==r'\begin{pmatrix}0&0&1\\1&0&0\end{pmatrix}'


def test_smaller_third_zero_cannot_disable_existing_o_zero_ambiguity():
    from coach.formula_layout import detect_layout
    from coach.formula_structure import recognize_structure,tight_crop
    image=ambiguous_fixture('four-no-eye-clean');layout=detect_layout(image)
    box=layout['cells'][1][0];zero=tight_crop(image.crop(layout['cells'][0][1]))
    zero=zero.resize((round(zero.width*.65),round(zero.height*.65)))
    ImageDraw.Draw(image).rectangle((box[0],box[1],box[2]-1,box[3]-1),fill='white')
    image.paste(zero,(box[0],box[3]-zero.height))
    values=iter([v for v in ['0','0','0','1'] for _ in range(2)])
    assert recognize_structure(image,lambda im:{},lambda im,det:[(next(values),.99)]) is None
