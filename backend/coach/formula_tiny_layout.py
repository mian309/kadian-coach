"""Bounded grayscale evidence for tiny strokes; never reconstruct missing ink."""
import numpy as np
import cv2
from .formula_advanced_cells import bounds
from .formula_layout import intervals,ink_data


def local_equation_sides(image):
    mask,parts,_=ink_data(image)
    bars=[s for s in parts if s[2]>=4 and s[3]<=max(2,.15*s[2]) and s[2]>=4*s[3]]
    pairs=[]
    for i,a in enumerate(bars):
        for b in bars[i+1:]:
            width=max(a[2],b[2]);distance=abs(a[1]-b[1])
            if abs(a[0]-b[0])>max(1,.1*width) or abs(a[2]-b[2])>max(1,.1*width) or not .2*width<=distance<=.6*width:
                continue
            x0=min(a[0],b[0]);x1=max(a[0]+a[2],b[0]+b[2])
            if a[4]+b[4]!=int(mask[:,x0:x1].sum()) or not mask[:,:x0].any() or not mask[:,x1:].any():
                continue
            pairs.append(((0,0,x0,image.height),(x1,0,image.width,image.height)))
    return pairs[0] if len(pairs)==1 else None


def profile_bars(image):
    gray=np.asarray(image.convert('L'));mask=gray<210;box=bounds(mask)
    if box is None:
        return []
    width=box[2]-box[0];rows=[]
    for y,line in enumerate(mask):
        runs=intervals(line)
        if len(runs)!=1:
            continue
        a,b=runs[0]
        # A faded rule has approximately uniform coverage, unlike a numeral's
        # cross-stroke with a dark stem running through it.
        values=gray[y,a:b].astype(int)
        if b-a>=max(4,.8*width) and values.max()-values.min()<=80:
            rows.append((y,a,b))
    groups=[]
    for y,a,b in rows:
        if groups and y==groups[-1][1]+groups[-1][3] and abs(a-groups[-1][0])<=1 and abs(b-groups[-1][0]-groups[-1][2])<=1:
            x,top,w,h,_=groups[-1];lo=min(x,a);hi=max(x+w,b)
            groups[-1]=(lo,top,hi-lo,h+1,int(mask[top:y+1,lo:hi].sum()))
        else:
            groups.append((a,y,b-a,1,b-a))
    # This extra route is specifically for faded subpixel rules. A numeral's
    # dark cross-stroke (including a uniformly faded numeral) is not a rule.
    return [g for g in groups if g[3]<=2 and g[1]>0 and g[1]+g[3]<image.height
            and np.median(gray[g[1]:g[1]+g[3],g[0]:g[0]+g[2]])>=
            max(int(gray[:g[1]].min()),int(gray[g[1]+g[3]:].min()))+60]


def soft_fraction_parts(image):
    mask=np.asarray(image.convert('L'))<210;bars=profile_bars(image)
    candidates=[]
    for x,y,w,h,_ in bars:
        if mask[y:y+h].sum()!=mask[y:y+h,x:x+w].sum():
            continue
        a=bounds(mask[:y]);b=bounds(mask[y+h:],y0=y+h)
        if a and b and min(a[3]-a[1],b[3]-b[1])>=6:
            candidates.append((a,b))
    return candidates[0] if len(candidates)==1 else None


def unsupported_faint_marks(image):
    gray=np.asarray(image.convert('L'));strong=gray<160
    _,_,stats,_=cv2.connectedComponentsWithStats((gray<210).astype('uint8'),connectivity=8)
    return any(area>=3 and max(w,h)>=4 and not strong[y:y+h,x:x+w].any() for x,y,w,h,area in stats[1:])


def operator_matches(image,value):
    gray=np.asarray(image.convert('L'))
    return all(_operator_mask(gray<threshold,value) for threshold in (160,210))


def _operator_mask(mask,value):
    box=bounds(mask)
    if box is None:
        return False
    x,y,z,t=box;shape=mask[y:t,x:z];h,w=shape.shape
    if value=='-':
        if w<4 or h>max(2,.2*w) or shape.mean()<.7:
            return False
        spans=[intervals(shape[:,i]) for i in range(int(.1*w),max(int(.1*w)+1,int(.9*w)))]
        return bool(all(len(s)==1 for s in spans) and max(s[0][0] for s in spans)-min(s[0][0] for s in spans)<=1
                    and max(s[0][1] for s in spans)-min(s[0][1] for s in spans)<=1)
    if value!='+' or not .7<=w/h<=1.3:
        return False
    xs=np.flatnonzero(shape.sum(axis=0)>=.85*h);ys=np.flatnonzero(shape.sum(axis=1)>=.85*w)
    if not len(xs) or not len(ys) or len(xs)>.3*w or len(ys)>.3*h:
        return False
    if abs(xs.mean()-(w-1)/2)>.2*w or abs(ys.mean()-(h-1)/2)>.2*h:
        return False
    rest=shape.copy();rest[:,max(0,xs.min()-1):min(w,xs.max()+2)]=False;rest[max(0,ys.min()-1):min(h,ys.max()+2),:]=False
    return not rest.any()


def numeric_leaf_columns(image,value):
    """Return every printed character's box, or decline ambiguous merged ink."""
    mask=np.asarray(image.convert('L'))<210
    columns=intervals(mask.any(axis=0))
    if len(columns)!=len(value):
        return None
    boxes=[bounds(mask[:,a:b],x0=a) for a,b in columns]
    digits=[box for char,box in zip(value,boxes) if char.isdigit()]
    if not digits:
        return None
    height=float(np.median([b[3]-b[1] for b in digits]))
    bottom=float(np.median([b[3] for b in digits]))
    for char,box in zip(value,boxes):
        w,h=box[2]-box[0],box[3]-box[1]
        if char.isdigit() and (not .65*height<=h<=1.35*height or w>1.2*h or abs(box[3]-bottom)>.25*height):
            return None
        if char=='-' and not operator_matches(image.crop(box),'-'):
            return None
        if char=='.' and (h>.35*height or box[3]<bottom-.2*height):
            return None
    return boxes
