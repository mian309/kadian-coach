"""Corroborate a proposed polynomial against text AND positioned digit ink."""
import re
import math
from .formula_layout import ink_data,intervals
from .formula_structure import clean_latex,compact,tight_crop,read_consensus

ATOM=re.compile(r'([A-Za-z])(?:_(\d))?(?:\^([23]))?')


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


def polynomial_ink_support(image,value,reader,*,verify_symbols=False,allow_cubic=False,original_image=None):
    """Require a source column for each symbol and read every coefficient/script.

    This bounded fallback supports one-digit indices/powers. A decoder cannot
    silently lose a squared exponent or invent an index hidden by line OCR.
    """
    value=clean_latex(value).translate(str.maketrans('','','{}'))
    powers='[23]' if allow_cubic else '2'
    tokens=re.findall(r'[A-Za-z](?:_\d)?(?:\^'+powers+r')?|\d+(?:\.\d+)?|[+-]',value)
    if ''.join(tokens)!=value:
        return False
    mask,_,_=ink_data(image)
    columns=intervals(mask.any(axis=0));position=0
    if verify_symbols and original_image is not None:
        from .formula_evidence import source_columns
        scale=image.width/original_image.width
        columns=[(round(a*scale),round(b*scale)) for a,b in source_columns(original_image)]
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
            if verify_symbols:
                from .formula_advanced import isolated_read
                reading=isolated_read(variable,reader,.85)
                if reading is None or reading[0]!=atom.group(1):
                    return False
            variable_y=intervals(mask[:,column[0]:column[1]].any(axis=1))
            top=variable_y[0][0];height=variable_y[-1][1]-top
            _,index,power=atom.groups()
            if index or power:
                if position>=len(columns):
                    return False
                xa,xb=columns[position];position+=1
                bands=intervals(mask[:,xa:xb].any(axis=1),gap=max(1,round(.12*height)) if verify_symbols else 0)
                if len(bands)!=bool(index)+bool(power):
                    return False
                expected=[('power',power),('index',index)] if power else [('index',index)]
                expected=[entry for entry in expected if entry[1]]
                for (kind,digit),(ya,yb) in zip(expected,bands):
                    if kind=='power' and not (ya<top and yb<=top+.3*height):
                        return False
                    if kind=='index' and (ya+yb)/2<=top+.25*height:
                        return False
                    crop=image.crop((xa,ya,xb,yb))
                    read=isolated_read(crop,reader,.94) if verify_symbols else read_consensus(crop,reader,minimum=.94)
                    if read is None and verify_symbols:
                        read=read_consensus(crop,reader,minimum=.94)
                    if read is None and verify_symbols and original_image is not None:
                        from .formula_evidence import source_digit
                        sx=image.width/original_image.width;sy=image.height/original_image.height
                        source=original_image.crop((math.floor(xa/sx),math.floor(ya/sy),math.ceil(xb/sx),math.ceil(yb/sy)))
                        read=source_digit(source,reader)
                    if read is None or read[0]!=digit:
                        return False
        else:
            start_position=position
            crop=take(len(token) if token not in ('+','-') else 1)
            if crop is None:
                return False
            if verify_symbols and token in ('+','-'):
                from .formula_tiny_layout import operator_matches
                if original_image is not None:
                    scale=image.width/original_image.width
                    crop=original_image.crop((math.floor(columns[start_position][0]/scale),0,math.ceil(columns[position-1][1]/scale),original_image.height))
                if not operator_matches(crop,token):
                    return False
            if token not in ('+','-'):
                read=read_consensus(crop,reader,minimum=.94)
                if read is None or read[0]!=token:
                    return False
    return position==len(columns)
