"""Bounded fallback routes; never consult expected answers or infer missing ink."""
import re
from PIL import Image,ImageOps
from .formula_layout import detect_layout,is_baseline_text,ink_data
from .formula_polynomial import text_supports_polynomial,polynomial_ink_support
from .formula_complex_layout import equation_sides,fraction_matrix_layout,adjacent_matrices
from .formula_structure import clean_latex,compact,numeric_cell,tight_crop,read_consensus,read_context,recognize_structure


def quadratic_expression(value):
    value=clean_latex(value)
    if not value or len(value)>180 or not any(c in value for c in '_^'):
        return False
    atom=r'[A-Za-z](?:_\{\d{1,2}\}|_\d)?(?:\^\{2\}|\^2)?'
    monomial=r'(?:\d+(?:\.\d+)?)?(?:'+atom+r'){1,2}'
    term=r'(?:'+monomial+r'|\d+(?:\.\d+)?)'
    if not re.fullmatch(r'[+-]?'+term+r'(?:[+-]'+term+r'){0,7}',value):
        return False
    for piece in re.split('[+-]',value.lstrip('+-')):
        atoms=re.findall(atom,piece)
        if sum(2 if '^' in a else 1 for a in atoms)>2:
            return False
    return True


def matrix_result(image,layout,rows,evidence,method,single,reader):
    prefix=read_context(image,layout['prefix'],'prefix',single,reader)
    suffix=read_context(image,layout['suffix'],'suffix',single,reader)
    if prefix is None or suffix is None or layout['separator'] is not None:
        return None
    env=layout['environment'];body=r'\\'.join('&'.join(row) for row in rows)
    return {'text':prefix+r'\begin{'+env+'}'+body+r'\end{'+env+'}'+suffix,
            'method':method,'rows':len(rows),'columns':len(rows[0]),'readings':evidence}


def symbolic_matrix(image,layout,single,reader):
    rows=[];evidence=[];has_letter=False
    for boxes in layout['cells']:
        row_box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
        reading=read_consensus(image.crop(row_box),reader,minimum=.9)
        if reading is None:
            return None
        tokens=re.findall(r'[A-Za-z]|-?\d+(?:\.\d+)?',reading[0])
        if ''.join(tokens)!=reading[0] or len(tokens)!=len(boxes):
            return None
        crops=[tight_crop(image.crop(box)) for box in boxes]
        if any(c is None or not is_baseline_text(c,min_letters=1) for c in crops):
            return None
        max_height=max(c.height for c in crops)
        for token,crop in zip(tokens,crops):
            if re.fullmatch('[A-Za-z]',token):
                _,parts,_=ink_data(crop)
                if len(parts)!=1:
                    if token not in ('i','j') or len(parts)!=2:
                        return None
                    dot,stem=sorted(parts,key=lambda s:s[1])
                    if dot[1]+dot[3]>=stem[1] or dot[3]>.4*stem[3] or not stem[0]<=dot[0]+dot[2]/2<=stem[0]+stem[2]:
                        return None
            # Keep padding proportional when scaling isolated letters. At fixed
            # padding the tiny c crop can collapse into an unreliable classifier.
            padded=ImageOps.expand(crop,border=8,fill='white')
            values=[]
            for scale in (1,2):
                result=reader(padded.resize((padded.width*scale,padded.height*scale),Image.Resampling.BICUBIC),False)
                if len(result)!=1 or not .85<=float(result[0][1])<=1:
                    return None
                values.append(compact(result[0][0]))
            if any(v.casefold()!=token.casefold() for v in values):
                return None
            if any(v!=token for v in values):
                # Case may only be recovered from the original row when its
                # smaller physical glyph supports lowercase; never force all lower.
                if not re.fullmatch('[a-z]',token) or crop.height>.8*max_height:
                    return None
            has_letter=has_letter or bool(re.fullmatch('[A-Za-z]',token))
        rows.append(tokens);evidence.append({'text':reading[0],'scores':reading[1]})
    return matrix_result(image,layout,rows,evidence,'symbolic-matrix',single,reader) if has_letter else None


def fraction_matrix(image,layout,single,reader):
    rows=[];evidence=[]
    for r,boxes in enumerate(layout['cells']):
        row=[]
        for c,box in enumerate(boxes):
            parts=layout['fractions'][r][c] or [box]
            values=[]
            for part in parts:
                crop=image.crop(part)
                if not is_baseline_text(crop,min_letters=1):
                    return None
                reading=read_consensus(crop,reader,minimum=.94)
                value=numeric_cell(reading[0]) if reading else None
                if value is None:
                    return None
                values.append(value);evidence.append({'row':r,'column':c,'text':value,'scores':reading[1]})
            row.append(r'\frac{'+values[0]+'}{'+values[1]+'}' if len(values)==2 else values[0])
        rows.append(row)
    return matrix_result(image,layout,rows,evidence,'fraction-matrix',single,reader)


def faint_matrix(image,single,reader):
    _,_,glyph=ink_data(image)
    if not 8<=glyph<=12:
        return None
    layouts=[detect_layout(image,threshold=value) for value in (180,200)]
    if not layouts[0] or layouts[0]!=layouts[1] or layouts[0]['kind']!='matrix':
        return None
    # Thresholds affect layout only. Recognition still sees the ORIGINAL gray
    # pixels, with the unchanged two-read numeric checks and script protection.
    result=recognize_structure(image,single,reader,layout_override=layouts[0])
    if result and result['method']=='matrix-cells':
        result['method']='faint-matrix'
        result['layout_thresholds']=[180,200]
        return result
    return None


def quadratic_sides(image,single,reader,previous):
    if previous.count('=')==1 and quadratic_expression(previous.split('=',1)[1]):
        return None  # Never replace an already well-formed polynomial.
    boxes=equation_sides(image)
    if boxes is None or previous.count('=')!=1:
        return None
    prefix=clean_latex(previous.split('=',1)[0])
    if not re.fullmatch(r'[A-Za-z]\([A-Za-z]\)',prefix):
        return None
    left,right=[tight_crop(image.crop(box)) for box in boxes]
    if left is None or right is None or not is_baseline_text(left,min_letters=1):
        return None
    reading=read_consensus(left,reader,minimum=.9)
    if reading is None or reading[0]!=prefix:
        return None
    result=single(ImageOps.expand(right,border=8,fill='white'))
    raw,value=clean_latex(result['raw_text']),clean_latex(result['text'])
    if raw!=value or not quadratic_expression(value):
        return None
    reading=read_consensus(right,reader,minimum=.9)
    if reading is None or not text_supports_polynomial(reading[0],value) or not polynomial_ink_support(right,value,reader):
        return None
    return {'text':prefix+'='+value,'method':'quadratic-sides','readings':[{'text':reading[0],'scores':reading[1]}]}


def recognize_complex(image,single,reader,previous):
    layout=detect_layout(image)
    if layout and layout['kind']=='matrix':
        return symbolic_matrix(image,layout,single,reader)
    fraction_layout=fraction_matrix_layout(image)
    if fraction_layout:
        return fraction_matrix(image,fraction_layout,single,reader)
    factors=adjacent_matrices(image)
    if factors:
        results=[recognize_structure(image.crop(box),single,reader) for box in factors]
        if all(result and result['method']=='matrix-cells' for result in results):
            return {'text':''.join(result['text'] for result in results),'method':'matrix-product','factors':results}
        return None
    recovered=faint_matrix(image,single,reader)
    if recovered:
        return recovered
    return quadratic_sides(image,single,reader,previous)
