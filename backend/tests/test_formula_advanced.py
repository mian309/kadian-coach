from pathlib import Path
import pytest
from PIL import Image,ImageDraw

pytest.importorskip('cv2')
ROOT=Path(__file__).resolve().parents[2]


def fixture(name):
    return Image.open(ROOT/'evaluation/formula-ocr/images'/f'{name}.png').convert('RGB')


@pytest.mark.parametrize('name',['complex-letters-case-clean','complex-letters-indexed-clean','complex-letters-indexed-small'])
def test_packing_row_preserves_every_nonwhite_pixel_and_vertical_offset(name):
    import numpy as np
    from coach.formula_layout import detect_layout
    from coach.formula_advanced_cells import pack_row
    image=fixture(name);boxes=detect_layout(image)['cells'][0]
    packed=pack_row(image,boxes)
    assert packed.height==max(b[3] for b in boxes)-min(b[1] for b in boxes)
    assert int((np.array(packed.convert('L'))<160).sum())==sum(int((np.array(image.crop(b).convert('L'))<160).sum()) for b in boxes)


@pytest.mark.parametrize('name',['complex-letters-indexed-clean','complex-letters-indexed-small'])
def test_index_partition_keeps_base_and_both_index_digits(name):
    from coach.formula_layout import detect_layout
    from coach.formula_advanced_cells import index_parts
    image=fixture(name);box=detect_layout(image)['cells'][0][0]
    base,index=index_parts(image.crop(box))
    assert base[2]<=index[0] and index[3]>base[3]


@pytest.mark.parametrize('name',['complex-fraction-full-clean','complex-fraction-full-small','complex-fraction-nested-clean','complex-fraction-power-clean'])
def test_advanced_grid_keeps_two_complete_rows(name):
    from coach.formula_advanced_layout import advanced_matrix_layout
    layout=advanced_matrix_layout(fixture(name))
    assert len(layout['cells'])==2 and all(len(row)==2 for row in layout['cells'])
    assert layout['cells'][0][0][3]==layout['cells'][1][0][1]


def test_recursive_fraction_requires_both_numerator_and_denominator():
    from coach.formula_advanced_cells import fraction_parts
    image=Image.new('RGB',(80,80),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((20,10,32,25),fill='black');draw.line((10,36,48,36),fill='black',width=1)
    assert fraction_parts(image) is None
    from coach.formula_advanced import numeric_expression
    assert numeric_expression(image,lambda im,det:[('1',.99)]) is None


def test_missing_denominator_cannot_be_replaced_by_neighbouring_row():
    from coach.formula_advanced import recognize_advanced
    image=fixture('complex-fraction-full-clean')
    ImageDraw.Draw(image).rectangle((53,80,68,97),fill='white')
    assert recognize_advanced(image,lambda im:{},lambda im,det:[('1',.99)]) is None


@pytest.mark.parametrize('name',['advanced-fraction-missing-clean','advanced-fraction-missing-small'])
def test_old_numeric_route_also_rejects_a_broken_fraction(name):
    from coach.formula_structure import recognize_structure
    assert recognize_structure(fixture(name),lambda im:{},lambda im,det:[('1',.99)]) is None


@pytest.mark.parametrize('gap',[3,7,12])
def test_fraction_band_cannot_discard_external_minus(gap):
    from coach.formula_advanced import recognize_advanced
    image=Image.new('RGB',(280,180),'white');draw=ImageDraw.Draw(image)
    draw.line((3,2,3,175),fill='black',width=2);draw.line((275,2,275,175),fill='black',width=2)
    for x in [20,150]:
        for y in [10,100]:
            draw.rectangle((x+45,y,x+55,y+20),fill='black')
            draw.rectangle((x+45,y+40,x+55,y+60),fill='black')
            draw.line((x+15,y+30,x+105,y+30),fill='black',width=2)
    draw.line((20,40,35-gap,40),fill='black',width=2)
    assert recognize_advanced(image,lambda im:{},lambda im,det:[('1',.99)]) is None


def test_nested_exponent_cannot_be_flattened_even_when_reader_agrees():
    from coach.formula_advanced import numeric_expression
    image=Image.new('RGB',(70,65),'white');draw=ImageDraw.Draw(image)
    for box in [(2,30,14,59),(20,15,29,35),(35,5,41,18)]:
        draw.rectangle(box,fill='black')
    readings=iter(['2','2','34','34'])
    assert numeric_expression(image,lambda im,det:[(next(readings),.99)]) is None


def test_tiny_digit_exception_cannot_swallow_a_separate_exponent():
    from coach.formula_advanced import numeric_expression
    image=Image.new('RGB',(5,8),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((0,3,1,7),fill='black');draw.rectangle((3,0,4,3),fill='black')
    assert numeric_expression(image,lambda im,det:[('2',.99)]) is None


@pytest.mark.parametrize('name',['complex-letters-indexed-clean','complex-letters-indexed-small'])
def test_new_route_cannot_drop_indices_when_reader_omits_them(name):
    from coach.formula_advanced import recognize_advanced
    def reader(crop,detect):
        return [('aa' if crop.width/crop.height>1.7 else 'a',.99)]
    assert recognize_advanced(fixture(name),lambda im:{},reader) is None


@pytest.mark.parametrize('score',[.1,.84,float('nan'),float('inf'),1.1])
def test_low_or_invalid_confidence_cannot_promote_letters(score):
    from coach.formula_advanced import isolated_read
    assert isolated_read(fixture('complex-letters-case-clean'),lambda im,det:[('A',score)],.85) is None


def test_disagreeing_views_cannot_promote_a_cell():
    from coach.formula_advanced import isolated_read
    values=iter(['A','a'])
    assert isolated_read(fixture('complex-letters-case-clean'),lambda im,det:[(next(values),.99)]) is None


@pytest.mark.parametrize('name',['complex-fraction-full-clean','complex-fraction-full-small','complex-fraction-nested-clean','complex-fraction-power-clean'])
def test_fraction_children_and_bar_consume_all_ink(name):
    import numpy as np
    from coach.formula_advanced_layout import advanced_matrix_layout
    from coach.formula_advanced_cells import fraction_parts
    image=fixture(name);layout=advanced_matrix_layout(image)
    crop=image.crop(layout['cells'][0][0]);a,b=fraction_parts(crop)
    mask=np.array(crop.convert('L'))<200
    assert int(mask.sum())==int(mask[a[1]:a[3],a[0]:a[2]].sum()+mask[b[1]:b[3],b[0]:b[2]].sum()+mask[a[3]:b[1]].sum())


@pytest.mark.parametrize('name',['complex-product-plus-clean','complex-product-plus-small'])
def test_matrix_operator_is_preserved(name):
    from coach.formula_advanced_layout import matrix_operation
    boxes,operator=matrix_operation(fixture(name))
    assert len(boxes)==2 and operator=='+'


def test_additional_operator_ink_cannot_be_ignored():
    from coach.formula_advanced_layout import matrix_operation
    image=fixture('complex-product-plus-small')
    ImageDraw.Draw(image).rectangle((78,35,80,37),fill='black')
    assert matrix_operation(image) is None


@pytest.mark.parametrize('position',[0,80])
def test_raised_or_lowered_plus_cannot_become_matrix_addition(position):
    from coach.formula_advanced_layout import matrix_operation
    from coach.formula_advanced_cells import bounds,mask_of
    image=fixture('complex-product-plus-small');boxes,_=matrix_operation(image)
    left,right=boxes[0][2],boxes[1][0]
    gap=image.crop((left,0,right,image.height));box=bounds(mask_of(gap));sign=gap.crop(box)
    ImageDraw.Draw(image).rectangle((left,0,right-1,image.height-1),fill='white')
    image.paste(sign,(left+box[0],position))
    assert matrix_operation(image) is None


@pytest.mark.parametrize('name',['advanced-baseline-digits-clean','advanced-superscripts-clean'])
def test_baseline_or_superscript_digits_are_not_subscripts(name):
    from coach.formula_advanced_cells import index_parts
    from coach.formula_layout import detect_layout
    image=fixture(name);layout=detect_layout(image)
    assert layout
    assert all(index_parts(image.crop(box)) is None for row in layout['cells'] for box in row)


def test_recursive_reader_has_a_depth_limit():
    from coach.formula_advanced import numeric_expression
    def unexpected(*args):
        raise AssertionError('Must stop before OCR')
    assert numeric_expression(fixture('complex-fraction-nested-clean'),unexpected,depth=4) is None


def test_faint_fraction_bar_cannot_disappear_during_tight_crop():
    from coach.formula_advanced import numeric_expression
    image=Image.new('RGB',(30,45),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((10,5,18,23),fill='black')
    draw.line((8,32,21,32),fill=(180,180,180))
    assert numeric_expression(image,lambda im,det:[('1',.99)]) is None
