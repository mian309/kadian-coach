"""Reconstruct only bounded structures supported by the image and actual OCR."""
import re
import ast
import math
import unicodedata
from itertools import combinations
from PIL import Image, ImageOps
from .formula_layout import detect_layout, is_baseline_text


def numeric_cell(value):
    value = value.strip().replace('−','-')
    return value if re.fullmatch(r'-?\d{1,4}(?:\.\d{1,4})?',value,flags=re.ASCII) else None


def compact(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC',value).replace('−','-'))


def tight_crop(image):
    box = ImageOps.invert(image.convert('L')).point(lambda p:255 if p>95 else 0).getbbox()
    return image.crop(box) if box else None


def read_consensus(image, reader, minimum=.85, detect=False):
    image = tight_crop(image)
    if image is None:
        return None
    values, scores = [], []
    for scale in (1,2):
        view = image.resize((image.width*scale,image.height*scale), Image.Resampling.BICUBIC)
        readings = reader(ImageOps.expand(view,border=8,fill='white'),detect)
        if len(readings) != 1:
            return None
        value, score = readings[0]
        if not math.isfinite(float(score)) or float(score) < minimum or not value.strip():
            return None
        values.append(compact(value)); scores.append(float(score))
    return (values[0],scores) if values[0] == values[1] else None


def plain_formula(text):
    match = re.fullmatch(r'(det|rank)\(([A-Z])\)=([0-9()+*/.\-]+)',text)
    if not match or len(text)>140:
        return None
    operator, variable, expression = match.groups()
    try:
        tree = ast.parse(expression,mode='eval')
    except (SyntaxError,ValueError):
        return None
    allowed = (ast.Expression,ast.BinOp,ast.UnaryOp,ast.Constant,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.UAdd,ast.USub)
    if any(not isinstance(node,allowed) for node in ast.walk(tree)):
        return None
    name = r'\det' if operator=='det' else r'\operatorname{rank}'
    return name+'('+variable+')='+expression.replace('*',r'\ast')


def clean_latex(value):
    value = re.sub(r'\\(?:textstyle|scriptstyle|displaystyle)(?![A-Za-z])','',value)
    value = re.sub(r'(?<!\\)\\(?:,|;|!|quad|qquad| )','',value)
    return re.sub(r'\s+','',value)


def flatten_latex(value):
    return value.translate(str.maketrans('','','^_{}'))


def read_context(image, box, side, single, reader):
    if box[2] <= box[0]:
        return ''
    crop = tight_crop(image.crop(box))
    if crop is None:
        return ''
    reading = read_consensus(crop,reader,minimum=.82)
    if not reading:
        return None
    text = reading[0]
    if is_baseline_text(crop,min_letters=1):
        if side=='prefix' and re.fullmatch(r'[A-Za-z]+=',text):
            return text
        if side=='suffix' and re.fullmatch(r'=-?\d+(?:\.\d+)?',text):
            return text
    result = single(ImageOps.expand(crop,border=8,fill='white'))
    for value in (result['text'], result['raw_text']):
        value = clean_latex(value)
        if side=='prefix' and re.fullmatch(r'(?:[A-Za-z](?:\^\{(?:-?\d{1,2}|T)\})?)+=',value) and flatten_latex(value)==text:
            return value
    return None


def linear_equation(value):
    value = clean_latex(value)
    if value.count('=') != 1 or len(value)>180 or not re.search('[A-Za-z]',value):
        return None
    term = r'(?:\d+(?:\.\d+)?)?(?:[A-Za-z](?:_\{\d{1,2}\}|_\d)?)|\d+(?:\.\d+)?'
    side = r'[+-]?(?:'+term+r')(?:[+-](?:'+term+r'))*'
    return value if all(re.fullmatch(side,part) for part in value.split('=')) else None


def recognize_structure(image, single, reader, *, layout_override=None):
    layout = layout_override or detect_layout(image)
    if layout and layout['kind']=='matrix':
        rows, evidence = [], []
        for r, boxes in enumerate(layout['cells']):
            row = []
            for c, box in enumerate(boxes):
                crop = image.crop(box)
                from .formula_advanced_cells import fraction_strokes
                if fraction_strokes(crop)[1]:
                    return None  # A visible fraction bar cannot become an integer.
                if not is_baseline_text(crop,min_letters=1):
                    return None
                reading = read_consensus(crop,reader,minimum=.94)
                value = numeric_cell(reading[0]) if reading else None
                if value is None:
                    return None
                row.append(value)
                evidence.append({'row':r,'column':c,'text':value,'scores':reading[1]})
            rows.append(row)
        # O is often read as 0 with a very high score. Distinct round shapes in
        # one font/size must not silently collapse to identical numeric cells.
        # This only vetoes reconstruction; it never assigns an O from geometry.
        zero_crops=[tight_crop(image.crop(box)) for boxes,values in zip(layout['cells'],rows) for box,value in zip(boxes,values) if value=='0']
        for first,second in combinations((c for c in zero_crops if c is not None),2):
            ratios=[first.width/first.height,second.width/second.height]
            if min(first.height,second.height)>=.8*max(first.height,second.height) and max(ratios)>=1.25*min(ratios):
                return None
        prefix = read_context(image,layout['prefix'],'prefix',single,reader)
        suffix = read_context(image,layout['suffix'],'suffix',single,reader)
        if prefix is None or suffix is None:
            return None
        body = r'\\'.join('&'.join(row) for row in rows)
        env = layout['environment']
        separator = layout['separator']
        if separator is None:
            text = prefix+r'\begin{'+env+'}'+body+r'\end{'+env+'}'+suffix
        else:
            left,right = {'pmatrix':('(',')'),'bmatrix':('[',']'),'vmatrix':('|','|')}[env]
            align = 'c'*separator+'|'+'c'*(len(rows[0])-separator)
            text = prefix+r'\left'+left+r'\begin{array}{'+align+'}'+body+r'\end{array}\right'+right+suffix
        return {'text':text,'method':'matrix-cells','rows':len(rows),'columns':len(rows[0]),'separator':separator,'readings':evidence}
    if layout and layout['kind']=='cases':
        rows, evidence = [], []
        for box in layout['rows']:
            crop = image.crop(box)
            # Unlike numeric cells, rows must also agree with the independent
            # formula decoder below, including every variable, sign and index.
            reading = read_consensus(crop,reader,minimum=.85)
            if reading is None:
                return None
            result = single(ImageOps.expand(crop,border=8,fill='white'))
            candidates = [linear_equation(value) for value in (result['text'],result['raw_text'])]
            value = next((v for v in candidates if v and flatten_latex(v)==reading[0]),None)
            if not value:
                return None
            rows.append(value); evidence.append({'text':value,'scores':reading[1]})
        return {'text':r'\begin{cases}'+r'\\'.join(rows)+r'\end{cases}','method':'system-rows','rows':len(rows),'readings':evidence}
    if layout is None and is_baseline_text(image):
        # This gate has already established one baseline. Detection on a tightly
        # cropped line can split det(A), operators and digits into separate boxes.
        reading = read_consensus(image,reader,minimum=.85)
        candidate = plain_formula(reading[0]) if reading else None
        if candidate:
            return {'text':candidate,'method':'plain-text','readings':[{'text':reading[0],'scores':reading[1]}]}
    return None
