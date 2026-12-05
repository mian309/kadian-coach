from pathlib import Path
import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')
ROOT = Path(__file__).resolve().parents[2]


def fixture(name):
    return Image.open(ROOT/'evaluation/formula-ocr/images'/f'{name}.png').convert('RGB')


@pytest.mark.parametrize('name,environment,columns,separator',[
    ('matrix-clean','pmatrix',2,None),('matrix-small','pmatrix',2,None),
    ('det-bars-clean','vmatrix',2,None),('augmented-clean','bmatrix',3,2),
    ('diagonal-clean','pmatrix',2,None),('holdout-matrix-small','bmatrix',2,None),
])
def test_matrix_layout_preserves_all_rows_columns_and_augmented_separator(name,environment,columns,separator):
    from coach.formula_layout import detect_layout
    layout=detect_layout(fixture(name))
    assert layout['kind']=='matrix' and layout['environment']==environment
    assert len(layout['cells'])==2 and all(len(row)==columns for row in layout['cells'])
    assert layout['separator']==separator


def test_system_keeps_two_complete_equation_rows():
    from coach.formula_layout import detect_layout
    layout=detect_layout(fixture('holdout-system-clean'))
    assert layout['kind']=='cases' and len(layout['rows'])==2
    assert all(box[2]-box[0]>180 for box in layout['rows'])


def test_empty_matrix_cell_is_not_filled_with_zero():
    from coach.formula_layout import detect_layout
    image=fixture('matrix-clean')
    ImageDraw.Draw(image).rectangle((129,103,162,137),fill='white')
    assert detect_layout(image) is None


def test_skewed_matrix_is_not_forced_into_an_upright_grid():
    from coach.formula_layout import detect_layout
    assert detect_layout(fixture('matrix-clean').rotate(10,expand=True,fillcolor='white')) is None


@pytest.mark.parametrize('source,expected',[('-2','-2'),('−0.5','-0.5'),('10','10'),('O',None),('I',None),('1/2',None),('2x',None),('',None)])
def test_numeric_cell_does_not_guess_letters_or_missing_digits(source,expected):
    from coach.formula_structure import numeric_cell
    assert numeric_cell(source)==expected


def test_plain_text_route_must_not_flatten_superscripts():
    from coach.formula_layout import is_baseline_text
    from PIL import ImageFont
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',32) if Path('C:/Windows/Fonts/arial.ttf').exists() else ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',32)
    small=font.font_variant(size=18)
    image=Image.new('RGB',(280,90),'white'); draw=ImageDraw.Draw(image)
    draw.text((15,30),'det(A)=2',font=font,fill='black')
    draw.text((155,12),'3',font=small,fill='black')
    assert not is_baseline_text(image)
    assert is_baseline_text(fixture('plain-det-clean'))


def test_disagreeing_cell_reads_are_rejected_instead_of_voted():
    from coach.formula_structure import read_consensus
    reads=iter([[('1',.99)],[('7',.99)]])
    assert read_consensus(fixture('matrix-clean'),lambda image,detect:next(reads),minimum=.94) is None


def test_low_score_cell_read_does_not_become_a_confident_number():
    from coach.formula_structure import read_consensus
    assert read_consensus(fixture('matrix-clean'),lambda image,detect:[('1',.6)],minimum=.94) is None


@pytest.mark.parametrize('text,expected',[
    ('det(A)=2*4-3*1',r'\det(A)=2\ast4-3\ast1'),
    ('rank(B)=2',r'\operatorname{rank}(B)=2'),
    ('det(A)=I',None),('det(A)^2=3',None),('det(A)=',None),('det(A)=2**4',None),
])
def test_plain_formula_conversion_is_explicit_and_restricted(text,expected):
    from coach.formula_structure import plain_formula
    assert plain_formula(text)==expected


def test_plain_line_uses_recognition_without_redetecting_fragments():
    from coach.formula_structure import recognize_structure
    def reader(image,detect):
        assert not detect
        return [('det(A) = 2 * 4 - 3 * 1',.98)]
    def single(image):
        raise AssertionError('Plain numeric expression does not need another formula crop')
    result=recognize_structure(fixture('plain-det-clean'),single,reader)
    assert result['text']==r'\det(A)=2\ast4-3\ast1'


@pytest.mark.parametrize('name',['structure-two-matrices-clean','structure-fractions-clean'])
def test_unsupported_grid_is_not_rebuilt(name):
    from coach.formula_layout import detect_layout
    assert detect_layout(fixture(name)) is None


@pytest.mark.parametrize('value',[r'x_1+2x_2=3',r'2x-3y=-4'])
def test_linear_equation_preserves_subscripts_and_signs(value):
    from coach.formula_structure import linear_equation
    assert linear_equation(value) is not None


@pytest.mark.parametrize('value',[r'x^2+y=3',r'\frac{x}{2}=3',r'x=y=3',r'x+2='])
def test_nonlinear_or_malformed_rows_are_not_rebuilt(value):
    from coach.formula_structure import linear_equation
    assert linear_equation(value) is None


@pytest.mark.parametrize('name',['structure-transpose-clean','structure-transpose-small'])
def test_transpose_prefix_is_not_a_product_of_two_baseline_letters(name):
    from coach.formula_layout import detect_layout,is_baseline_text
    image=fixture(name); box=detect_layout(image)['prefix']
    assert not is_baseline_text(image.crop(box),min_letters=1)


def test_superscript_cell_is_rejected_even_when_text_ocr_agrees():
    from coach.formula_structure import recognize_structure
    from PIL import ImageFont
    font_path='C:/Windows/Fonts/arial.ttf' if Path('C:/Windows/Fonts/arial.ttf').exists() else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    font=ImageFont.truetype(font_path,32); small=ImageFont.truetype(font_path,20)
    image=Image.new('RGB',(290,200),'white'); draw=ImageDraw.Draw(image)
    for points in [[(38,25),(25,25),(25,170),(38,170)],[(245,25),(258,25),(258,170),(245,170)]]:
        draw.line(points,fill='black',width=3)
    for x,y,text in [(65,50,'2'),(185,50,'4'),(65,120,'1'),(185,120,'3')]:
        draw.text((x,y),text,font=font,fill='black')
    draw.text((84,42),'3',font=small,fill='black')
    assert recognize_structure(image,lambda image:{},lambda image,detect:[('23',.999)]) is None


def test_supplemental_model_failure_preserves_original_and_confirmation(monkeypatch):
    from coach import formula_images,formula_structure
    original={'text':'A=1','raw_text':'A=1','steps':['A=1'],'alternatives':[],'warnings':[],'needs_confirmation':True}
    monkeypatch.setattr(formula_images,'single_formula',lambda model,image:original)
    def unavailable(*args):
        raise RuntimeError('model unavailable')
    monkeypatch.setattr(formula_structure,'recognize_structure',unavailable)
    result=formula_images.recognize_formula(None,fixture('matrix-clean'),text_reader=lambda *args:[])
    assert result['text']=='A=1' and result['steps']==['A=1']
    assert result['needs_confirmation'] and result['warnings']


def test_text_mode_restores_detection_after_recognition_only_calls(monkeypatch):
    from coach import providers
    from types import SimpleNamespace
    import sys
    calls=[]
    def model(image,**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(txts=('first','second'),scores=(.98,.97),elapse=.1)
    monkeypatch.setitem(sys.modules,'rapidocr',SimpleNamespace(RapidOCR=lambda:model))
    monkeypatch.setattr(providers,'_text_model',model)
    result=providers.recognize(str(ROOT/'evaluation/formula-ocr/images/plain-det-clean.png'),'text')
    assert calls==[{'use_det':True,'use_cls':True,'use_rec':True}]
    assert len(result['lines'])==2
