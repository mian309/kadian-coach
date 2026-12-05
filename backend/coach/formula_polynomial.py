"""Corroborate a proposed polynomial against text AND positioned digit ink."""
import re
from .formula_layout import ink_data,intervals
from .formula_structure import clean_latex,compact,tight_crop,read_consensus

ATOM=re.compile(r'([A-Za-z])(?:_(\d))?(?:\^(2))?')


def text_supports_polynomial(text,value):
    value=clean_latex(value).translate(str.maketrans('','','{}'))
    pattern=[];end=0
    for match in ATOM.finditer(value):
        pattern.append(re.escape(value[end:match.start()]))
        letter,index,power=match.groups()
        # Line OCR sometimes loses one of two vertically stacked digits, but
        # may not replace a visible digit with a different digit.
        options={letter+(index or '')+(power or '')}
        if index and power:
            options.update([letter+power+index,letter+index,letter+power])
        pattern.append('(?:'+'|'.join(re.escape(v) for v in options)+')')
        end=match.end()
    pattern.append(re.escape(value[end:]))
    return re.fullmatch(''.join(pattern),compact(text)) is not None


def polynomial_ink_support(image,value,reader):
    """Require a source column for each symbol and read every coefficient/script.

    This bounded fallback supports one-digit indices/powers. A decoder cannot
    silently lose a squared exponent or invent an index hidden by line OCR.
    """
    value=clean_latex(value).translate(str.maketrans('','','{}'))
    tokens=re.findall(r'[A-Za-z](?:_\d)?(?:\^2)?|\d+(?:\.\d+)?|[+-]',value)
    if ''.join(tokens)!=value:
        return False
    mask,_,_=ink_data(image)
    columns=intervals(mask.any(axis=0));position=0
    def take(count=1):
        nonlocal position
        if position+count>len(columns):
            return None
        start,end=columns[position][0],columns[position+count-1][1]
        position+=count
        return tight_crop(image.crop((start,0,end,image.height)))
    for token in tokens:
        atom=ATOM.fullmatch(token)
        if atom:
            column=columns[position] if position<len(columns) else None
            variable=take()
            if variable is None:
                return False
            variable_y=intervals(mask[:,column[0]:column[1]].any(axis=1))
            top=variable_y[0][0];height=variable_y[-1][1]-top
            _,index,power=atom.groups()
            if index or power:
                if position>=len(columns):
                    return False
                xa,xb=columns[position];position+=1
                bands=intervals(mask[:,xa:xb].any(axis=1))
                if len(bands)!=bool(index)+bool(power):
                    return False
                expected=[('power',power),('index',index)] if power else [('index',index)]
                expected=[entry for entry in expected if entry[1]]
                for (kind,digit),(ya,yb) in zip(expected,bands):
                    if kind=='power' and not (ya<top and yb<=top+.3*height):
                        return False
                    if kind=='index' and (ya+yb)/2<=top+.25*height:
                        return False
                    read=read_consensus(image.crop((xa,ya,xb,yb)),reader,minimum=.94)
                    if read is None or read[0]!=digit:
                        return False
        else:
            crop=take(len(token) if token not in ('+','-') else 1)
            if crop is None:
                return False
            if token not in ('+','-'):
                read=read_consensus(crop,reader,minimum=.94)
                if read is None or read[0]!=token:
                    return False
    return position==len(columns)
