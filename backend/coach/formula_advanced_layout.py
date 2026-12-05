"""Complete rectangular cells using fraction axes, retaining touching strokes."""
import numpy as np
from .formula_layout import ink_data,intervals,delimiter


def matrix_operation(image):
    mask,parts,glyph=ink_data(image)
    tall=sorted([s for s in parts if s[3]>2.5*glyph and s[3]>2*s[2]],key=lambda s:s[0])
    if glyph<8 or len(tall)!=4:
        return None
    boxes=[]
    for first,last in (tall[:2],tall[2:]):
        kind=delimiter(mask,first,'left')
        if kind not in ('bar','bracket','parenthesis') or delimiter(mask,last,'right')!=kind:
            return None
        boxes.append((first[0],0,last[0]+last[2],image.height))
    if mask[:,:boxes[0][0]].any() or mask[:,boxes[1][2]:].any():
        return None
    from .formula_advanced_cells import bounds
    gap=mask[:,boxes[0][2]:boxes[1][0]];box=bounds(gap)
    if box is None:
        return None
    x0,y0,x1,y1=box;shape=gap[y0:y1,x0:x1];h,w=shape.shape
    centers=[s[1]+s[3]/2 for s in tall]
    if max(centers)-min(centers)>.2*glyph or abs((y0+y1)/2-np.mean(centers))>.35*glyph:
        return None  # A raised + may be a pseudoinverse, not matrix addition.
    if not .5*glyph<=w<=1.5*glyph or h>1.5*glyph:
        return None
    if h<=max(2,.15*w) and shape.mean()>.9:
        return boxes,'-'
    if not .7<=w/h<=1.3:
        return None
    xs=np.flatnonzero(shape.sum(axis=0)>=.9*h);ys=np.flatnonzero(shape.sum(axis=1)>=.9*w)
    if not len(xs) or not len(ys) or len(xs)>.25*w or len(ys)>.25*h:
        return None
    if abs(xs.mean()-(w-1)/2)>.15*w or abs(ys.mean()-(h-1)/2)>.15*h:
        return None
    remainder=shape.copy()
    remainder[:,max(0,xs.min()-1):min(w,xs.max()+2)]=False
    remainder[max(0,ys.min()-1):min(h,ys.max()+2),:]=False
    return (boxes,'+') if not remainder.any() else None


def advanced_matrix_layout(image,*,bar_detector=None):
    mask,parts,glyph=ink_data(image,threshold=200)
    tall=sorted([s for s in parts if s[3]>2.5*glyph and s[3]>2*s[2]],key=lambda s:s[0])
    if glyph<8 or len(parts)>300 or len(tall)!=2:
        return None
    first,last=tall;kind=delimiter(mask,first,'left')
    if kind not in ('bar','bracket','parenthesis') or delimiter(mask,last,'right')!=kind:
        return None
    if abs(first[1]-last[1])>.1*first[3] or abs(first[3]-last[3])>.1*first[3]:
        return None
    start,end=first[0]+first[2]+1,last[0]-1
    columns=[(a+start,b+start) for a,b in intervals(mask[:,start:end].any(axis=0),gap=int(.55*glyph))]
    if not 2<=len(columns)<=6:
        return None
    axes=[];has_fraction=False
    for left,right in columns:
        bars=[s for s in parts if left<=s[0] and s[0]+s[2]<=right and s[2]>=max(5,.65*(right-left)) and s[3]<=max(2,.15*glyph) and s[2]>=4*s[3]]
        if bar_detector is not None:
            bars=bar_detector(image.crop((left,0,right,image.height)))
        if bars:
            has_fraction=True
            centers=sorted(s[1]+s[3]/2 for s in bars)
        else:
            centers=[(a+b)/2 for a,b in intervals(mask[:,left:right].any(axis=1),gap=int(.25*glyph))]
        axes.append(centers)
    if not has_fraction:
        return None
    # A plain column anchors mixed fraction/ordinary rows. Otherwise all columns
    # must agree on the same fraction axes; no row count comes from OCR text.
    counts=[len(a) for a in axes]
    count=max(counts)
    if not 2<=count<=6:
        return None
    full=[a for a in axes if len(a)==count]
    centers=np.mean(full,axis=0)
    if any(abs(a[i]-centers[i])>.65*glyph for a in full for i in range(count)):
        return None
    if any(not any(abs(y-c)<=.65*glyph for c in centers) for a in axes for y in a):
        return None
    body=mask[:,start:end];occupied=np.flatnonzero(body.any(axis=1))
    if not len(occupied) or occupied[0]<first[1]-max(1,.15*glyph) or occupied[-1]+1>first[1]+first[3]+max(1,.15*glyph):
        return None
    edges=[int(occupied[0])]
    for lo,hi in zip(centers,centers[1:]):
        midpoint=(lo+hi)/2
        # Prefer a complete blank run: a one-pixel gap inside a nested fraction
        # is not evidence that the next matrix row has begun.
        gaps=intervals(~body.any(axis=1))
        blank=[(a+b)//2 for a,b in gaps if a>lo and b<hi and b-a>=max(2,.15*glyph)]
        # Touching numerators/denominators may be split only when every column
        # supplies aligned fraction bars. Child-height checks follow in the reader.
        if not blank and any(len(a)!=count for a in axes):
            return None
        edges.append(min(blank,key=lambda y:abs(y-midpoint)) if blank else round(midpoint))
    edges.append(int(occupied[-1])+1)
    cells=[[(x0,y0,x1,y1) for x0,x1 in columns] for y0,y1 in zip(edges,edges[1:])]
    if any(not mask[y0:y1,x0:x1].any() for row in cells for x0,y0,x1,y1 in row):
        return None
    return {'kind':'matrix','environment':{'bar':'vmatrix','bracket':'bmatrix','parenthesis':'pmatrix'}[kind],
            'cells':cells,'separator':None,'prefix':(0,0,first[0]-1,image.height),
            'suffix':(last[0]+last[2]+1,0,image.width,image.height)}
