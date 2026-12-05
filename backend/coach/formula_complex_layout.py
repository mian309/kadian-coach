"""Pixel-only locations for structures whose rows overlap vertically."""
import numpy as np
from .formula_layout import ink_data, intervals, delimiter


def adjacent_matrices(image):
    mask,components,glyph=ink_data(image)
    tall=sorted([s for s in components if s[3]>2.5*glyph and s[3]>2*s[2]],key=lambda s:s[0])
    if glyph<8 or len(tall)!=4:
        return None
    boxes=[]
    for first,last in (tall[:2],tall[2:]):
        kind=delimiter(mask,first,'left')
        if kind not in ('bar','bracket','parenthesis') or delimiter(mask,last,'right')!=kind:
            return None
        boxes.append((first[0],0,last[0]+last[2],image.height))
    if mask[:,:boxes[0][0]].any() or mask[:,boxes[0][2]:boxes[1][0]].any() or mask[:,boxes[1][2]:].any():
        return None
    return boxes


def equation_sides(image):
    mask,components,glyph=ink_data(image)
    if glyph<8 or len(components)>100:
        return None
    bars=[s for s in components if s[2]>=glyph and s[3]<=max(2,glyph*.15)]
    pairs=[]
    for i,a in enumerate(bars):
        for b in bars[i+1:]:
            if abs(a[0]-b[0])<=2 and abs(a[2]-b[2])<=2 and .2*glyph<=abs(a[1]-b[1])<=.6*glyph:
                x0=min(a[0],b[0]);x1=max(a[0]+a[2],b[0]+b[2])
                # Only these two strokes may occupy the equality's x range.
                if sum(s[4] for s in (a,b))==int(mask[:,x0:x1].sum()):
                    pairs.append(((0,0,x0,image.height),(x1,0,image.width,image.height)))
    return pairs[0] if len(pairs)==1 and mask[:,:pairs[0][0][2]].any() and mask[:,pairs[0][1][0]:].any() else None


def fraction_matrix_layout(image):
    mask,components,glyph=ink_data(image)
    if glyph<8 or len(components)>300:
        return None
    tall=sorted([s for s in components if s[3]>2.5*glyph and s[3]>2*s[2]],key=lambda s:s[0])
    if len(tall)!=2:
        return None
    first,last=tall
    kind=delimiter(mask,first,'left')
    if kind not in ('bar','bracket','parenthesis') or delimiter(mask,last,'right')!=kind:
        return None
    if abs(first[1]-last[1])>.1*first[3] or abs(first[3]-last[3])>.1*first[3]:
        return None
    x0,x1=first[0]+first[2]+1,last[0]-1
    columns=intervals(mask[:,x0:x1].any(axis=0),gap=int(glyph*.55))
    if not 2<=len(columns)<=6:
        return None
    column_cells=[];fraction_count=0
    for lo,hi in columns:
        lo+=x0;hi+=x0
        parts=[s for s in components if lo<=s[0] and s[0]+s[2]<=hi]
        used=set(); entries=[]
        bars=[(i,s) for i,s in enumerate(parts) if s[2]>=max(5,glyph*.4) and s[3]<=max(2,glyph*.15) and s[2]>=4*s[3]]
        def bounds(indices):
            values=[parts[i] for i in indices]
            return (min(s[0] for s in values),min(s[1] for s in values),max(s[0]+s[2] for s in values),max(s[1]+s[3] for s in values))
        for index,bar in bars:
            x,y,w,h,_=bar
            if any(j!=index and s[1]<y+h and s[1]+s[3]>y for j,s in enumerate(parts)):
                continue
            above=[j for j,s in enumerate(parts) if 0<=y-s[1]-s[3]<=glyph*.9]
            below=[j for j,s in enumerate(parts) if 0<=s[1]-y-h<=glyph*.9]
            # A downsampled 5 can have a detached top stroke. Grow the selected
            # band across a tiny blank gap, never into or across the fraction bar.
            for selected,is_above in ((above,True),(below,False)):
                if selected:
                    lo=min(parts[j][1] for j in selected);hi=max(parts[j][1]+parts[j][3] for j in selected)
                    for j,s in enumerate(parts):
                        if j not in selected and ((is_above and s[1]+s[3]<=lo and lo-s[1]-s[3]<=glyph*.25) or (not is_above and s[1]>=hi and s[1]-hi<=glyph*.25)):
                            selected.append(j)
            if not above or not below or used.intersection([index,*above,*below]):
                continue
            numerator,denominator=bounds(above),bounds(below)
            if any(box[0]<x-glyph*.2 or box[2]>x+w+glyph*.2 for box in (numerator,denominator)):
                continue
            all_parts=[index,*above,*below]
            entries.append((y+h/2,bounds(all_parts),(numerator,denominator)))
            used.update(all_parts);fraction_count+=1
        # An unexplained long horizontal stroke may be a broken fraction.
        if any(i not in used for i,_ in bars):
            return None
        remainder=np.zeros(image.height,dtype=bool)
        for i,s in enumerate(parts):
            if i not in used:
                remainder[s[1]:s[1]+s[3]]=True
        for ya,yb in intervals(remainder,gap=int(glyph*.25)):
            ids=[i for i,s in enumerate(parts) if i not in used and ya<=s[1] and s[1]+s[3]<=yb]
            box=bounds(ids);entries.append(((ya+yb)/2,box,None))
        entries.sort(key=lambda value:value[0])
        if not 2<=len(entries)<=6:
            return None
        column_cells.append(entries)
    count=len(column_cells[0])
    if not fraction_count or any(len(column)!=count for column in column_cells):
        return None
    for row in range(count):
        axes=[column[row][0] for column in column_cells]
        if max(axes)-min(axes)>.65*glyph:
            return None
    cells=[[column[row][1] for column in column_cells] for row in range(count)]
    # Downsampling can put the last antialiased denominator pixel one pixel
    # below the bracket. Do not crop that pixel away or invent another row.
    tolerance=max(1,glyph*.1)
    if any(box[1]<first[1]-tolerance or box[3]>first[1]+first[3]+tolerance for row in cells for box in row):
        return None
    return {'kind':'matrix','environment':{'bar':'vmatrix','bracket':'bmatrix','parenthesis':'pmatrix'}[kind],
            'cells':cells,'fractions':[[column[row][2] for column in column_cells] for row in range(count)],
            'separator':None,'prefix':(0,0,first[0]-1,image.height),'suffix':(last[0]+last[2]+1,0,image.width,image.height)}
