"""Conservative raster layout for upright, separated linear algebra expressions.

Components locate strokes, not mathematical values. Missing or misaligned cells
make the layout ineligible; we never infer zeroes or split a matrix into steps.
"""
import numpy as np
import cv2
from PIL import ImageOps


def ink_data(image, threshold=160):
    gray = ImageOps.autocontrast(image.convert('L'))
    data = np.array(gray)
    if np.median(data) < 128:
        data = 255-data
    mask = data < threshold
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype('uint8'), connectivity=8)
    components = [tuple(map(int, row)) for row in stats[1:]]
    heights = [h for _, _, w, h, area in components if h >= 6 and .2 <= w/h <= 2 and area >= 10]
    return mask, components, float(np.median(heights)) if heights else 0.


def intervals(values, gap=0):
    indices = np.flatnonzero(values)
    groups = []
    for value in indices:
        value = int(value)
        if groups and value-groups[-1][1] <= gap:
            groups[-1][1] = value+1
        else:
            groups.append([value, value+1])
    return groups


def delimiter(mask, box, side):
    x, y, w, h = box[:4]
    shape = mask[y:y+h, x:x+w]
    if w <= max(3, h*.05):
        return 'bar'
    left = np.array([np.flatnonzero(row)[0] if row.any() else w for row in shape])
    if side == 'left':
        middle = float(np.median(left[int(h*.47):int(h*.53)+1]))
        shoulder = min(float(np.median(left[int(h*.33):int(h*.4)+1])),
                       float(np.median(left[int(h*.6):int(h*.67)+1])))
        if shoulder-middle > .22*w:
            return 'brace'
    widths = shape.sum(axis=1)
    ends = max(int(widths[:max(1,h//10)].max()), int(widths[-max(1,h//10):].max()))
    if ends >= .8*w and float(np.median(widths[h//3:2*h//3])) < .55*w:
        edge = left[h//3:2*h//3] if side == 'left' else np.array([np.flatnonzero(row)[-1] for row in shape[h//3:2*h//3]])
        if (side == 'left' and np.median(edge) < .3*w) or (side == 'right' and np.median(edge) > .7*w):
            return 'bracket'
        return None
    if ends < .8*w:
        return 'parenthesis'
    return None


def detect_layout(image, threshold=160):
    mask, components, glyph = ink_data(image,threshold=threshold)
    if glyph < 6 or len(components) > 600:
        return None
    tall = sorted([s for s in components if s[3] > 2.5*glyph and s[3] > 2*s[2]], key=lambda s:s[0])
    if not tall:
        return None
    first, last = tall[0], tall[-1]
    left_kind = delimiter(mask, first, 'left')
    if len(tall) == 1:
        if left_kind != 'brace' or mask[:, :first[0]].any():
            return None
        x0, x1 = first[0]+first[2]+1, image.width
        body = mask[:, x0:x1]
        bands = intervals(body.any(axis=1), gap=int(glyph*.25))
        if not 2 <= len(bands) <= 6:
            return None
        rows = [(x0, y0, x1, y1) for y0,y1 in bands]
        if bands[0][0] < first[1] or bands[-1][1] > first[1]+first[3]:
            return None
        return {'kind':'cases','rows':rows}
    right_kind = delimiter(mask, last, 'right')
    if left_kind != right_kind or left_kind not in ('bar','bracket','parenthesis'):
        return None
    if abs(first[1]-last[1]) > .1*first[3] or abs(first[3]-last[3]) > .1*first[3]:
        return None
    inner = tall[1:-1]
    if len(inner) > 1 or any(delimiter(mask, box, 'left') != 'bar' for box in inner):
        return None
    x0, x1 = first[0]+first[2]+1, last[0]-1
    if x1 <= x0:
        return None
    body = mask[:, x0:x1].copy()
    for x,y,w,h,_ in inner:
        body[:, max(0,x-x0):x+w-x0] = False
    bands = intervals(body.any(axis=1), gap=int(glyph*.25))
    if not 2 <= len(bands) <= 6 or bands[0][0] < first[1] or bands[-1][1] > first[1]+first[3]:
        return None
    cells = []
    for y0,y1 in bands:
        columns = intervals(body[y0:y1].any(axis=0), gap=int(glyph*.65))
        if not 2 <= len(columns) <= 6:
            return None
        cells.append([(x0+p,y0,x0+q,y1) for p,q in columns])
    count = len(cells[0])
    if any(len(row) != count for row in cells):
        return None
    for col in range(count):
        centers = [(row[col][0]+row[col][2])/2 for row in cells]
        if max(centers)-min(centers) > glyph*.8:
            return None
    separator = None
    if inner:
        bar_x = inner[0][0]
        positions = [next((i+1 for i in range(count-1) if row[i][2] < bar_x < row[i+1][0]), None) for row in cells]
        if not positions[0] or len(set(positions)) != 1:
            return None
        separator = positions[0]
    environment = {'bar':'vmatrix','bracket':'bmatrix','parenthesis':'pmatrix'}[left_kind]
    return {'kind':'matrix','environment':environment,'cells':cells,'separator':separator,
            'prefix':(0,0,first[0]-1,image.height),'suffix':(last[0]+last[2]+1,0,image.width,image.height)}


def is_baseline_text(image, min_letters=5):
    _, components, glyph = ink_data(image)
    letters = [s for s in components if .7*glyph <= s[3] <= 1.3*glyph and s[4] >= 8]
    if glyph < 8 or len(letters) < min_letters:
        return False
    # With only A and its raised T, the median mixes both baselines. Anchor to
    # full-height glyphs instead; a short script must not become ordinary text.
    tallest = max(s[3] for s in letters)
    anchors = [s for s in letters if s[3] >= .9*tallest]
    baseline = float(np.median([y+h for _,y,_,h,_ in anchors]))
    top = float(np.median([y for _,y,_,_,_ in anchors]))
    if max(y+h for _,y,_,h,_ in letters)-min(y for _,y,_,_,_ in letters) > 1.6*glyph:
        return False
    for _,y,w,h,area in components:
        if h > .3*glyph and .15 <= w/h <= 1.5 and area >= 4:
            if (y < top-.15*glyph and y+h < baseline-.35*glyph) or (y > baseline-.55*glyph and y+h > baseline+.25*glyph):
                return False
    return True
