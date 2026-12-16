"""Final, bounded recovery for small print; all previous successes take priority."""
import re
from PIL import Image,ImageOps
from .formula_structure import tight_crop,read_consensus,clean_latex,numeric_cell
from .formula_layout import detect_layout,ink_data,is_baseline_text
from .formula_advanced import isolated_read,indexed_matrix,numeric_expression
from .formula_advanced_cells import pack_row,fraction_parts
from .formula_polynomial import text_supports_polynomial,polynomial_ink_support
from .formula_tiny_layout import profile_bars,soft_fraction_parts,local_equation_sides,unsupported_faint_marks,numeric_leaf_columns
from .formula_advanced_layout import advanced_matrix_layout
from .formula_complex import matrix_result


def context_letter(image,reader,minimum=.85):
    crop=tight_crop(image)
    if crop is None or crop.height>18:
        return None
    # Short text recognizers are trained on strings. Two copies provide context
    # without changing a glyph's pixels; this is NOT independent model evidence.
    gap=max(2,round(crop.height*.2))
    pair=Image.new('RGB',(2*crop.width+gap,crop.height),'white')
    pair.paste(crop,(0,0));pair.paste(crop,(crop.width+gap,0))
    reading=read_consensus(pair,reader,minimum=minimum)
    if not reading or any(score>1 for score in reading[1]) or not re.fullmatch(r'([A-Za-z])\1',reading[0]):
        return None
    return reading[0][0],reading[1]


def tiny_letter_read(image,reader,minimum):
    return isolated_read(image,reader,minimum) or context_letter(image,reader,minimum)


def small_letters(image,single,reader):
    layout=detect_layout(image)
    if not layout or layout['kind']!='matrix' or not 8<=ink_data(image)[2]<=18:
        return None
    result=indexed_matrix(image,layout,single,reader,letter_reader=tiny_letter_read)
    if result:
        result['method']='tiny-letter-context'
        return result
    candidates=[]
    for scale in (2,3):
        view=image.resize((image.width*scale,image.height*scale),Image.Resampling.LANCZOS)
        scaled=detect_layout(view)
        if not scaled or scaled['kind']!='matrix' or scaled['environment']!=layout['environment'] or len(scaled['cells'])!=len(layout['cells']):
            return None
        for old,new in zip(layout['cells'],scaled['cells']):
            if len(old)!=len(new) or any(abs(a-b/scale)>2 for ob,nb in zip(old,new) for a,b in zip(ob,nb)):
                return None
        result=indexed_matrix(view,scaled,single,reader)
        if result is None:
            return None
        candidates.append(result)
    if candidates[0]['text']!=candidates[1]['text']:
        return None
    # The original row still has to support every symbol, including indices.
    original=[read_consensus(pack_row(image,row),reader,minimum=.9) for row in layout['cells']]
    body=candidates[0]['text'].split('}',1)[1].split(r'\end',1)[0]
    rows=body.split(r'\\')
    if len(rows)!=len(original) or any(r is None or re.sub(r'[&_{}]','',text)!=r[0] for r,text in zip(original,rows)):
        return None
    return {**candidates[0],'method':'tiny-letter-scales','scales':[2,3],'views':candidates}


def polynomial_expression(value):
    atom=r'[A-Za-z](?:_\{\d\}|_\d)?(?:\^\{[23]\}|\^[23])?'
    term=r'(?:\d{1,3})?(?:'+atom+r'){1,3}|\d{1,3}'
    return bool(len(value)<=180 and any(c in value for c in '_^') and re.fullmatch(r'[+-]?(?:'+term+r')(?:[+-](?:'+term+r')){0,7}',value))


def small_polynomial(image,single,reader,previous):
    if (previous and previous.count('=') != 1) or not 6 <= ink_data(image)[2] <= 18:
        return None
    prefix = clean_latex(previous.split('=', 1)[0])
    boxes=local_equation_sides(image)
    if boxes is None:
        return None
    if any(unsupported_faint_marks(image.crop(box)) for box in boxes):
        return None
    original=[tight_crop(image.crop(box)) for box in boxes]
    if any(crop is None for crop in original):
        return None
    if not is_baseline_text(original[0],min_letters=1):
        return None
    if not previous:
        # A discarded long decode contributes no text. The left-hand side
        # must agree independently at both sizes and at each later retry.
        from .formula_scripts import _parts
        parts = _parts(original[1])
        if not parts:
            return None
        for col, following in zip(parts, parts[1:]):
            if len(col) == 2 and len(following) == 1:
                low, bottom, _ = col[1]
                a, b, _ = following[0]
                if abs(a-low) + abs(b-bottom) <= max(2, .3*(bottom-low)):
                    return None  # A second lowered digit needs manual review.
        label = read_consensus(original[0], reader, minimum=.9)
        if not label:
            return None
        prefix = label[0]
    if not re.fullmatch(r'[A-Za-z]\([A-Za-z]\)', prefix):
        return None
    candidates=[];proposals=[];scales=[]
    for scale in (2,3,4):
        left,right=[crop.resize((crop.width*scale,crop.height*scale),Image.Resampling.LANCZOS) for crop in original]
        reading=read_consensus(left,reader,minimum=.9)
        if reading is None or reading[0]!=prefix:
            continue
        result=single(ImageOps.expand(right,border=8,fill='white'))
        raw,value=clean_latex(result['raw_text']),clean_latex(result['text'])
        if raw!=value or not polynomial_expression(value):
            continue
        proposals.append(value)
        reading=read_consensus(right,reader,minimum=.9)
        if reading is None or not text_supports_polynomial(reading[0],value) or not polynomial_ink_support(right,value,reader,verify_symbols=True,allow_cubic=True,original_image=original[1]):
            continue
        candidates.append(prefix+'='+value);scales.append(scale)
    if len(candidates)<2 or len(set(candidates))!=1 or len(set(proposals))!=1:
        return None
    return {'text':candidates[0],'method':'tiny-polynomial','scales':scales,'attempted_scales':[2,3,4]}


def soft_numeric(image,reader,depth=0):
    if depth>3:
        return None
    parts=soft_fraction_parts(image) or fraction_parts(image)
    if parts is None:
        if unsupported_faint_marks(image):
            return None  # Includes a dangling inner rule even beyond threshold 200.
        value=numeric_expression(image,reader,depth)
        if value is None or numeric_cell(value[0]) is None:
            return None
        boxes=numeric_leaf_columns(image,value[0])
        if boxes is None:
            return None
        if len(value[0])>1:
            for char,box in zip(value[0],boxes):
                if char.isdigit():
                    reading=isolated_read(image.crop(box),reader,.94)
                    if reading is None or reading[0]!=char:
                        return None
        return value
    values=[soft_numeric(image.crop(box),reader,depth+1) for box in parts]
    if any(value is None for value in values) or min(v[2] for v in values)<.65*max(v[2] for v in values):
        return None
    return (r'\frac{'+values[0][0]+'}{'+values[1][0]+'}',values[0][1]+values[1][1],max(v[2] for v in values))


def small_fractions(image,single,reader):
    if not 8<=ink_data(image)[2]<=14:
        return None
    layout=advanced_matrix_layout(image,bar_detector=profile_bars)
    if not layout:
        return None
    rows=[];evidence=[]
    for boxes in layout['cells']:
        row=[]
        for box in boxes:
            value=soft_numeric(image.crop(box),reader)
            if value is None:
                return None
            row.append(value[0]);evidence.extend(value[1])
        rows.append(row)
    if not any(r'\frac' in value for row in rows for value in row):
        return None
    return matrix_result(image,layout,rows,evidence,'tiny-fraction-matrix',single,reader)


def recognize_tiny(image,single,reader,previous):
    from .formula_evidence import ambiguous_matrix
    return small_letters(image,single,reader) or small_fractions(image,single,reader) or small_polynomial(image,single,reader,previous) or ambiguous_matrix(image,single,reader)
