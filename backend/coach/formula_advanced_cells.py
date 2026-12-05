"""Pixel partitions for the conservative advanced fallback; no inferred values."""
import numpy as np
import cv2
from PIL import Image
from .formula_layout import intervals


def mask_of(image):
    return np.asarray(image.convert('L')) < 160


def bounds(mask, x0=0, y0=0):
    ys,xs=np.nonzero(mask)
    if not len(xs):
        return None
    return (int(xs.min())+x0,int(ys.min())+y0,int(xs.max())+1+x0,int(ys.max())+1+y0)


def pack_row(image, boxes):
    # Remove only inter-cell whitespace, with no resampling or vertical shifts.
    top=min(b[1] for b in boxes); bottom=max(b[3] for b in boxes)
    result=Image.new('RGB',(sum(b[2]-b[0] for b in boxes)+4*(len(boxes)-1),bottom-top),'white')
    x=0
    for box in boxes:
        result.paste(image.crop(box),(x,box[1]-top));x+=box[2]-box[0]+4
    return result


def script_parts(image, raised=False):
    mask=mask_of(image); columns=intervals(mask.any(axis=0))
    if len(columns)<2:
        return None
    cut=columns[0][1]
    base=bounds(mask[:,:cut]);script=bounds(mask[:,cut:],x0=cut)
    if base is None or script is None:
        return None
    height=base[3]-base[1];sh=script[3]-script[1]
    if not 3<=height or not .35*height<=sh<=1.3*height:
        return None
    if raised:
        valid=script[1]<base[1]-.15*height and script[3]<base[3]-.25*height
    else:
        valid=script[1]>base[1]+.1*height and script[3]>base[3]+.12*height
    return (base,script) if valid else None


def index_parts(image):
    return script_parts(image)


def fraction_strokes(image):
    mask=np.asarray(image.convert('L'))<200;box=bounds(mask)
    if box is None:
        return mask,[]
    x0,y0,x1,y1=box;width=x1-x0
    # A fraction bar is a complete horizontal stroke. Its children may contain
    # narrower bars; equally wide stacked strokes are ambiguous and rejected.
    _,_,stats,_=cv2.connectedComponentsWithStats(mask.astype('uint8'),connectivity=8)
    bars=[(x,y,w,h,area) for x,y,w,h,area in stats[1:] if w>=max(4,.8*width) and h<=max(2,.12*width) and area>=.9*w*h]
    return mask,bars


def fraction_parts(image):
    mask,bars=fraction_strokes(image)
    if len(bars)!=1:
        return None
    x,a,w,h,_=bars[0];b=a+h
    if mask[a:b].sum()!=bars[0][4]:
        return None  # A neighbouring minus or other stroke must not disappear.
    numerator=bounds(mask[:a]);denominator=bounds(mask[b:],y0=b)
    if numerator is None or denominator is None:
        return None
    return numerator,denominator
