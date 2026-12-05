from pathlib import Path
import pytest
from PIL import Image,ImageDraw

pytest.importorskip('cv2')
ROOT=Path(__file__).resolve().parents[2]


def fixture(name):
    return Image.open(ROOT/'evaluation/formula-ocr/images'/f'{name}.png').convert('RGB')


def test_tiny_fraction_profile_finds_outer_bar_even_when_connected_to_digit():
    from coach.formula_tiny_layout import profile_bars
    image=fixture('complex-fraction-nested-small')
    bars=profile_bars(image.crop((26,27,38,60)))
    assert len(bars)==1
    x,y,w,h,_=bars[0]
    assert 12<=y<=14 and w>=8 and h<=2


def test_tiny_fraction_partition_keeps_nested_denominator():
    from coach.formula_tiny_layout import soft_fraction_parts
    image=fixture('complex-fraction-nested-small').crop((26,27,38,60))
    a,b=soft_fraction_parts(image)
    assert a[3]<b[1] and b[3]-b[1]>=16


def test_context_cell_cannot_merge_two_different_letters():
    from coach.formula_tiny import context_letter
    calls=[]
    def reader(im,det):
        calls.append(im.size);return [('cC',.99)]
    assert context_letter(fixture('complex-letters-case-small').crop((60,52,68,66)),reader,.85) is None
    assert len(calls)==2


@pytest.mark.parametrize('score',[.84,float('nan'),float('inf'),1.1])
def test_context_cell_rejects_weak_or_invalid_scores(score):
    from coach.formula_tiny import context_letter
    calls=[]
    def reader(im,det):
        calls.append(im.size);return [('cc',score)]
    assert context_letter(fixture('complex-letters-case-small').crop((60,52,68,66)),reader,.85) is None
    assert calls


@pytest.mark.parametrize('symbol,expected',[('+','+'),('-','-'),('+','-'),('-','+')])
def test_polynomial_operator_is_verified_from_pixels(symbol,expected):
    from coach.formula_tiny_layout import operator_matches
    image=Image.new('RGB',(20,20),'white');d=ImageDraw.Draw(image)
    d.line((3,10,16,10),fill='black',width=2)
    if symbol=='+':d.line((10,3,10,16),fill='black',width=2)
    assert operator_matches(image,expected) is (symbol==expected)


def test_small_nested_fraction_keeps_both_levels_with_consistent_digit_reads():
    from coach.formula_tiny import soft_numeric
    image=fixture('complex-fraction-nested-small').crop((26,27,38,60))
    values=iter(['1','1','2','2','3','3'])
    result=soft_numeric(image,lambda im,det:[(next(values),.99)])
    assert result[0]==r'\frac{1}{\frac{2}{3}}'


@pytest.mark.parametrize('half',['top','bottom'])
def test_soft_fraction_does_not_supply_a_missing_child(half):
    from coach.formula_tiny import soft_numeric
    image=fixture('complex-fraction-nested-small').crop((26,27,38,60))
    box=(0,0,11,12) if half=='top' else (0,15,11,32)
    ImageDraw.Draw(image).rectangle(box,fill='white')
    assert soft_numeric(image,lambda im,det:[('1',.99)]) is None


@pytest.mark.parametrize('name',['complex-quadratic-y-tiny','complex-quadratic-negative-small','complex-polynomial-cubic-small'])
def test_small_equality_uses_its_own_strokes_instead_of_global_font_size(name):
    from coach.formula_tiny_layout import local_equation_sides
    left,right=local_equation_sides(fixture(name))
    assert left[2]<right[0] and left[3]==right[3]


def test_single_minus_cannot_become_an_equality():
    from coach.formula_tiny_layout import local_equation_sides
    image=fixture('complex-quadratic-y-tiny')
    ImageDraw.Draw(image).rectangle((40,31,52,34),fill='white')
    assert local_equation_sides(image) is None


@pytest.mark.parametrize('faded',[False,True])
def test_nine_cross_stroke_cannot_become_a_fraction_bar(faded):
    from coach.formula_tiny import small_fractions
    image=Image.open(ROOT/'evaluation/formula-ocr/guards/nine-is-not-a-fraction.png').convert('RGB')
    if faded:
        image=image.point(lambda v:120+round(v*135/255))
    assert small_fractions(image,lambda im:{'text':'','raw_text':''},lambda im,det:[('1',.99)]) is None


def test_polynomial_prefix_cannot_drop_its_power():
    from coach.formula_tiny import small_polynomial
    image=Image.open(ROOT/'evaluation/formula-ocr/guards/prefix-power.png').convert('RGB')
    texts=iter(['f(x)','f(x)','x2','x2','x','x','2','2']*2)
    single=lambda im:{'text':r'x^{2}','raw_text':r'x^{2}'}
    assert small_polynomial(image,single,lambda im,det:[(next(texts),.99)],'f(x)=wrong') is None


def test_resampled_minus_keeps_its_tapered_antialiased_edges():
    from coach.formula_tiny_layout import local_equation_sides,operator_matches
    from coach.formula_structure import tight_crop
    from coach.formula_layout import ink_data,intervals
    image=fixture('complex-quadratic-negative-small')
    right=tight_crop(image.crop(local_equation_sides(image)[1]))
    right=right.resize((right.width*3,right.height*3),Image.Resampling.LANCZOS)
    mask,_,_=ink_data(right);a,b=intervals(mask.any(axis=0))[0]
    assert operator_matches(right.crop((a,0,b,right.height)),'-')


def test_two_parallel_strokes_are_not_a_minus():
    from coach.formula_tiny_layout import operator_matches
    image=Image.new('RGB',(40,12),'white');d=ImageDraw.Draw(image)
    d.line((2,2,37,2),fill='black',width=2);d.line((2,6,37,6),fill='black',width=2)
    assert not operator_matches(image,'-')


@pytest.mark.parametrize('support',[0,1,2])
def test_polynomial_requires_two_verified_sizes(monkeypatch,support):
    from coach import formula_tiny
    values=iter([i<support for i in range(3)])
    monkeypatch.setattr(formula_tiny,'polynomial_ink_support',lambda *a,**k:next(values))
    reads=iter(['f(x)','f(x)','x2+x2','x2+x2']*3)
    single=lambda im:{'text':r'x_1^2+x_2^2','raw_text':r'x_1^2+x_2^2'}
    result=formula_tiny.small_polynomial(fixture('complex-quadratic-short-small'),single,lambda im,det:[(next(reads),.99)],'f(x)=wrong')
    assert bool(result) is (support>=2)


def test_two_matching_polynomial_views_cannot_overrule_a_conflicting_third(monkeypatch):
    from coach import formula_tiny
    monkeypatch.setattr(formula_tiny,'polynomial_ink_support',lambda *a,**k:True)
    formulas=iter([r'x_1^2+x_2^2',r'x_1^2+x_2^2',r'x_1^2-x_2^2'])
    reads=iter(['f(x)','f(x)','x2+x2','x2+x2']*2+['f(x)','f(x)','x2-x2','x2-x2'])
    def single(im):
        value=next(formulas);return {'text':value,'raw_text':value}
    assert formula_tiny.small_polynomial(fixture('complex-quadratic-short-small'),single,lambda im,det:[(next(reads),.99)],'f(x)=wrong') is None


@pytest.mark.parametrize('gap',[2,5])
def test_soft_fraction_does_not_erase_a_neighbouring_minus(gap):
    from coach.formula_tiny import soft_numeric
    image=Image.new('RGB',(50,60),'white');d=ImageDraw.Draw(image)
    d.rectangle((25,5,33,21),fill='black');d.rectangle((25,36,33,53),fill='black')
    d.line((18,29,42,29),fill=(180,180,180));d.line((5,29,18-gap,29),fill='black')
    assert soft_numeric(image,lambda im,det:[('1',.99)]) is None


def test_soft_fraction_recursion_is_bounded():
    from coach.formula_tiny import soft_numeric
    def unexpected(*args):
        raise AssertionError('No OCR beyond the depth limit')
    assert soft_numeric(fixture('complex-fraction-nested-small'),unexpected,depth=4) is None


def test_context_route_cannot_drop_visible_subscripts():
    from coach.formula_tiny import small_letters
    def reader(im,det):
        return [('aa',.99)]
    assert small_letters(fixture('complex-letters-indexed-small'),lambda im:{},reader) is None


@pytest.mark.parametrize('name,wrong,reads',[
    ('faint-leading-minus',r'x^{2}',['f(x)','f(x)','x2','x2','x','x','2','2']),
    ('faint-plus-stem',r'x^{2}-1',['f(x)','f(x)','x2-1','x2-1','x','x','2','2','1','1']),
])
def test_faint_operator_cannot_be_erased_or_change_sign(name,wrong,reads):
    from coach.formula_tiny import small_polynomial
    image=Image.open(ROOT/f'evaluation/formula-ocr/guards/{name}.png').convert('RGB')
    texts=iter(reads*3)
    single=lambda im:{'text':wrong,'raw_text':wrong}
    assert small_polynomial(image,single,lambda im,det:[(next(texts),.99)],'f(x)=wrong') is None


def test_repeated_fraction_numerator_cannot_lose_a_digit():
    from coach.formula_tiny import small_fractions
    image=Image.open(ROOT/'evaluation/formula-ocr/guards/repeated-numerators.png').convert('RGB')
    assert small_fractions(image,lambda im:{'text':'','raw_text':''},lambda im,det:[('1',.99)]) is None


def test_repeated_numerator_is_kept_when_whole_and_each_digit_agree():
    from coach.formula_tiny import soft_numeric
    image=Image.open(ROOT/'evaluation/formula-ocr/guards/repeated-numerators.png').convert('RGB').crop((25,8,56,50))
    values=iter(['11','11','1','1','1','1','1','1'])
    result=soft_numeric(image,lambda im,det:[(next(values),.99)])
    assert result and result[0]==r'\frac{11}{1}'


def test_faint_unfinished_inner_fraction_cannot_be_flattened():
    from coach.formula_tiny import soft_numeric
    image=fixture('complex-fraction-nested-small').crop((26,27,38,60))
    draw=ImageDraw.Draw(image);draw.rectangle((0,21,11,32),fill='white')
    draw.line((4,23,8,23),fill=(205,205,205))
    values=iter(['1','1','2','2'])
    assert soft_numeric(image,lambda im,det:[(next(values),.99)]) is None
