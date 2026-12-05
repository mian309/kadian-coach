"""Additional OCR evidence only after the established routes decline a crop."""
import math
import re
from PIL import Image,ImageOps
from .formula_layout import detect_layout,is_baseline_text,ink_data
from .formula_structure import tight_crop,read_consensus,compact,numeric_cell
from .formula_complex import matrix_result
from .formula_advanced_cells import pack_row,index_parts,script_parts,fraction_parts,fraction_strokes
from .formula_advanced_layout import advanced_matrix_layout,matrix_operation


def isolated_read(image,reader,minimum=.94):
    crop=tight_crop(image)
    if crop is None:
        return None
    padded=ImageOps.expand(crop,border=max(2,round(crop.height*.3)),fill='white')
    values=[];scores=[]
    for scale in (1,2):
        result=reader(padded.resize((padded.width*scale,padded.height*scale),Image.Resampling.BICUBIC),False)
        if len(result)!=1:
            return None
        text,score=result[0];score=float(score)
        if not math.isfinite(score) or not minimum<=score<=1:
            return None
        values.append(compact(text));scores.append(score)
    return (values[0],scores) if values[0] and values[0]==values[1] else None


def one_letter(crop,token):
    _,parts,_=ink_data(ImageOps.expand(crop,border=4,fill='white'))
    if len(parts)==1:
        return True
    if token not in ('i','j') or len(parts)!=2:
        return False
    dot,stem=sorted(parts,key=lambda s:s[1])
    return dot[1]+dot[3]<stem[1] and dot[3]<.4*stem[3] and stem[0]<=dot[0]+dot[2]/2<=stem[0]+stem[2]


def indexed_matrix(image,layout,single,reader,*,letter_reader=None):
    rows=[];evidence=[];has_letter=False
    for boxes in layout['cells']:
        reading=read_consensus(pack_row(image,boxes),reader,minimum=.9)
        if reading is None:
            return None
        tokens=re.findall(r'[A-Za-z]\d{0,3}|-?\d+(?:\.\d+)?',reading[0])
        if ''.join(tokens)!=reading[0] or len(tokens)!=len(boxes):
            return None
        crops=[tight_crop(image.crop(box)) for box in boxes]
        if any(c is None for c in crops):
            return None
        max_height=max(c.height for c in crops);row=[]
        for token,crop in zip(tokens,crops):
            if re.fullmatch(r'[A-Za-z]\d{1,3}',token):
                parts=index_parts(crop)
                if parts is None:
                    return None
                base,index=[crop.crop(p) for p in parts]
                if not is_baseline_text(ImageOps.expand(index,border=4,fill='white'),min_letters=1):
                    return None
                base_read=isolated_read(base,reader,.9);index_read=isolated_read(index,reader)
                if not base_read or not index_read or base_read[0]!=token[0] or index_read[0]!=token[1:] or not one_letter(base,token[0]):
                    return None
                row.append(token[0]+'_{'+token[1:]+'}');has_letter=True
                evidence.extend([{'text':v[0],'scores':v[1]} for v in (base_read,index_read)])
            else:
                if not is_baseline_text(ImageOps.expand(crop,border=4,fill='white'),min_letters=1):
                    return None
                value=(letter_reader or isolated_read)(crop,reader,.85) if token.isalpha() else isolated_read(crop,reader,.94)
                if value is None or value[0].casefold()!=token.casefold():
                    return None
                if value[0]!=token and (not re.fullmatch('[a-z]',token) or crop.height>.8*max_height):
                    return None
                if token.isalpha():
                    if not one_letter(crop,token):
                        return None
                    has_letter=True
                elif numeric_cell(token) is None:
                    return None
                row.append(token);evidence.append({'text':value[0],'scores':value[1]})
        rows.append(row);evidence.append({'text':reading[0],'scores':reading[1]})
    return matrix_result(image,layout,rows,evidence,'indexed-matrix',single,reader) if has_letter else None


def numeric_expression(image,reader,depth=0):
    if depth>3:
        return None
    # Check the original rectangle before tight_crop: a faint, incomplete bar
    # below the numerator must not be cropped away and silently become an integer.
    if fraction_strokes(image)[1] and fraction_parts(image) is None:
        return None
    crop=tight_crop(image)
    if crop is None:
        return None
    parts=fraction_parts(crop)
    if parts:
        children=[crop.crop(box) for box in parts]
        values=[numeric_expression(child,reader,depth+1) for child in children]
        if any(v is None for v in values):
            return None
        # Reject a half glyph accidentally cut into a missing neighbouring cell.
        heights=[v[2] for v in values]
        if min(heights)<.65*max(heights):
            return None
        return (r'\frac{'+values[0][0]+'}{'+values[1][0]+'}',values[0][1]+values[1][1],max(heights))
    if fraction_strokes(crop)[1]:
        return None  # Broken or ambiguous fraction: never flatten it into digits.
    parts=script_parts(crop,raised=True)
    if parts:
        children=[crop.crop(box) for box in parts]
        values=[isolated_read(child,reader) for child in children]
        if any(v is None or not re.fullmatch(r'\d{1,2}',v[0]) or not numeric_baseline(child,v[0]) for child,v in zip(children,values)):
            return None
        return (values[0][0]+'^{'+values[1][0]+'}',[{'text':v[0],'scores':v[1]} for v in values],children[0].height)
    value=isolated_read(crop,reader)
    if value is None or numeric_cell(value[0]) is None or not numeric_baseline(crop,value[0]):
        return None
    return value[0],[{'text':value[0],'scores':value[1]}],crop.height


def numeric_baseline(crop,value):
    if is_baseline_text(ImageOps.expand(crop,border=4,fill='white'),min_letters=1):
        return True
    # Tiny single digits can fragment (notably the top of 5). This exception
    # cannot flatten multiple digits or a nested script into an integer.
    from .formula_advanced_cells import mask_of
    from .formula_layout import intervals
    return bool(re.fullmatch(r'\d',value) and 6<=crop.height<=12 and crop.width<=crop.height
                and script_parts(crop) is None and script_parts(crop,raised=True) is None
                and len(intervals(mask_of(crop).any(axis=1),gap=1))==1)


def recognize_advanced(image,single,reader):
    operation=matrix_operation(image)
    if operation:
        from .formula_structure import recognize_structure
        boxes,operator=operation
        results=[recognize_structure(image.crop(box),single,reader) for box in boxes]
        if all(result and result['method']=='matrix-cells' for result in results):
            return {'text':operator.join(result['text'] for result in results),'method':'matrix-operation','operator':operator,'factors':results}
        return None
    layout=detect_layout(image)
    if layout and layout['kind']=='matrix':
        result=indexed_matrix(image,layout,single,reader)
        if result:
            return result
    layout=advanced_matrix_layout(image)
    if layout is None:
        return None
    rows=[];evidence=[]
    for boxes in layout['cells']:
        row=[]
        for box in boxes:
            value=numeric_expression(image.crop(box),reader)
            if value is None:
                return None
            row.append(value[0]);evidence.extend(value[1])
        rows.append(row)
    if not any(r'\frac' in value for row in rows for value in row):
        return None
    return matrix_result(image,layout,rows,evidence,'recursive-fraction-matrix',single,reader)
