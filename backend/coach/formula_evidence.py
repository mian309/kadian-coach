"""Read source pixels without smoothing away tiny strokes."""
import math
import re
from PIL import Image,ImageOps
from .formula_structure import tight_crop,compact,read_consensus
from .formula_layout import intervals
from .formula_advanced_cells import mask_of
from .formula_tiny_layout import unsupported_faint_marks


def scaled_consensus(image,reader,*,scales=(2,3),resample=Image.Resampling.NEAREST,minimum=.94):
    values=[];scores=[]
    for scale in scales:
        view=image.resize((image.width*scale,image.height*scale),resample)
        readings=reader(ImageOps.expand(view,border=8,fill='white'),False)
        if len(readings)!=1:
            return None
        value,score=readings[0];score=float(score)
        if not math.isfinite(score) or not minimum<=score<=1:
            return None
        values.append(compact(value));scores.append(score)
    return (values[0],scores) if values[0] and len(set(values))==1 else None


def source_digit(image,reader):
    if unsupported_faint_marks(image):
        return None
    crop=tight_crop(image)
    if crop is None or not 6<=crop.height<=12 or crop.width>crop.height:
        return None
    mask=mask_of(crop)
    if len(intervals(mask.any(axis=0)))!=1 or len(intervals(mask.any(axis=1),gap=1))!=1:
        return None
    reading=scaled_consensus(crop,reader)
    return reading if reading and re.fullmatch('[0-9]',reading[0]) else None


def source_columns(image):
    import cv2
    _,_,stats,_=cv2.connectedComponentsWithStats(mask_of(image).astype('uint8'),8)
    spans=sorted((int(x),int(x+w)) for x,_,w,_,_ in stats[1:])
    columns=[]
    for left,right in spans:
        if columns and left<columns[-1][1]:
            columns[-1]=(columns[-1][0],max(right,columns[-1][1]))
        else:
            columns.append((left,right))
    return columns


def pair_image(first,second):
    height=max(first.height,second.height)
    image=Image.new('RGB',(first.width+second.width+4,height),'white')
    image.paste(first,(0,height-first.height));image.paste(second,(first.width+4,height-second.height))
    return image


def closed_glyph(crop):
    import cv2
    mask=mask_of(crop).astype('uint8')
    count,_,_,_=cv2.connectedComponentsWithStats(mask,8)
    _,hierarchy=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    return count==2 and hierarchy is not None and sum(item[3]>=0 for item in hierarchy[0])==1


def ambiguous_matrix(image,single,reader):
    """Bounded O/0 recovery using actual I and 1 anchors from the same matrix.

    Width only rejects indistinguishable candidates. It never supplies a letter:
    OI and 01 must each be read from source glyphs at two sizes. No anchor is
    synthesized, and no matrix coordinate has a predetermined meaning.
    """
    from .formula_layout import detect_layout,is_baseline_text
    from .formula_advanced import isolated_read,one_letter
    from .formula_advanced_cells import pack_row
    from .formula_complex import matrix_result
    layout=detect_layout(image)
    if not layout or layout['kind']!='matrix' or layout['separator'] is not None:
        return None
    boxes=[box for row in layout['cells'] for box in row]
    if len(boxes)>16:
        return None
    crops=[tight_crop(image.crop(box)) for box in boxes]
    if any(c is None or not 10<=c.height<=40 or unsupported_faint_marks(image.crop(box)) or not is_baseline_text(ImageOps.expand(c,border=4,fill='white'),min_letters=1) for c,box in zip(crops,boxes)):
        return None
    if min(c.height for c in crops)<.8*max(c.height for c in crops):
        return None
    readings=[isolated_read(c,reader,.85) for c in crops]
    if any(r is None or r[0] not in ('O','0','I','1') for r in readings):
        return None
    anchors={}
    for i,(crop,reading) in enumerate(zip(crops,readings)):
        if reading[0] in ('I','1') and min(reading[1])>=.94 and one_letter(crop,reading[0]):
            anchors.setdefault(reading[0],i)
    if set(anchors)!= {'I','1'}:
        return None
    rounds=[i for i,r in enumerate(readings) if r[0] in ('0','O')]
    if len(rounds)<2 or any(not closed_glyph(crops[i]) for i in rounds):
        return None
    ratios={i:crops[i].width/crops[i].height for i in rounds}
    narrow=min(ratios.values());wide=max(ratios.values())
    if wide<1.25*narrow:
        return None
    values=[r[0] for r in readings];evidence=[{'text':r[0],'scores':r[1]} for r in readings]
    for i in rounds:
        # A grey zone is deliberately rejected instead of rounding to a class.
        if ratios[i]>=1.25*narrow:
            expected='OI';anchor=anchors['I'];values[i]='O'
        elif ratios[i]<=1.1*narrow and readings[i][0]=='0' and min(readings[i][1])>=.94:
            expected='01';anchor=anchors['1'];values[i]='0'
        else:
            return None
        reading=scaled_consensus(pair_image(crops[i],crops[anchor]),reader)
        if not reading or reading[0]!=expected:
            return None
        evidence.append({'text':reading[0],'scores':reading[1],'source_cell':i,'anchor_cell':anchor})
    rows=[];offset=0
    for boxes in layout['cells']:
        row=values[offset:offset+len(boxes)];offset+=len(boxes)
        reading=read_consensus(pack_row(image,boxes),reader,minimum=.9)
        if not reading or any(score>1 for score in reading[1]) or reading[0].replace('O','0')!=''.join(row).replace('O','0'):
            return None
        rows.append(row);evidence.append({'text':reading[0],'scores':reading[1]})
    return matrix_result(image,layout,rows,evidence,'source-context-matrix',single,reader)
