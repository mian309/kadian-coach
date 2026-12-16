"""Conservative formatting, not algebra or OCR correction."""
import re


def normalize_fraction_groups(value):
    """Unwrap ONLY groups containing one complete fraction in a bounded grammar.

    Command arguments and script groups stay grouped. Unknown TeX commands,
    declarations, environments, malformed input and excessive nesting are left
    byte-for-byte intact; their scope cannot safely be inferred by this parser.
    """
    if len(value)>4096 or r'\frac' not in value:
        return value
    pos=0
    def group(depth):
        nonlocal pos
        if pos>=len(value) or value[pos]!='{':
            raise ValueError
        pos+=1
        body,sole=sequence(depth+1)
        if not body.strip() or pos>=len(value) or value[pos]!='}':
            raise ValueError
        pos+=1
        return body,sole
    def sequence(depth):
        nonlocal pos
        if depth>32:
            raise ValueError
        chunks=[];kinds=[]
        while pos<len(value) and value[pos]!='}':
            char=value[pos];sole=False
            if char.isspace():
                chunks.append(char);pos+=1;continue
            if char=='{':
                body,sole=group(depth)
                atom=body if sole else '{'+body+'}'
            elif value.startswith(r'\frac{',pos):
                pos+=5
                numerator,_=group(depth);denominator,_=group(depth)
                atom=r'\frac{'+numerator+'}{'+denominator+'}';sole=True
            elif re.fullmatch(r'[A-Za-z0-9+\-=().,]',char):
                atom=char;pos+=1
            else:
                raise ValueError
            seen=set()
            while pos<len(value) and value[pos] in '^_':
                script=value[pos];pos+=1
                if script in seen:
                    raise ValueError
                seen.add(script)
                if pos<len(value) and value[pos]=='{':
                    body,_=group(depth);atom+=script+'{'+body+'}'
                elif pos<len(value) and re.fullmatch('[A-Za-z0-9]',value[pos]):
                    atom+=script+value[pos];pos+=1
                else:
                    raise ValueError
                sole=False
            chunks.append(atom);kinds.append(sole)
        return ''.join(chunks),len(kinds)==1 and kinds[0]
    try:
        result,_=sequence(0)
        return result if pos==len(value) else value
    except ValueError:
        return value


def canonical_matrix(value):
    """Convert a plain, rectangular array with matching delimiters. No script or rule re-association."""
    if len(value) > 3000 or r'\begin{array}' not in value:
        return value
    # Only strip whitespace between known tokens. "1 2" must never become "12".
    found = re.fullmatch(r'\\left([\[(])\s*\\begin\{array\}\{([clr ]{2,16})\}(.+?)'
                         r'\\end\{array\}\s*\\right([\])])', value, flags=re.S)
    if not found:
        return value
    left, align, body, right = found.groups()
    env = {'[]': 'bmatrix', '()': 'pmatrix'}.get(left + right)
    columns = len(align.replace(' ', ''))
    if not env or not 2 <= columns <= 6:
        return value
    term = r'(?:[A-Za-z]|[0-9]{1,5})'
    atom = rf'-?{term}(?:[+-]{term})*'
    cell = rf'(?:{atom}|\\frac\{{{atom}\}}\{{{atom}\}})'
    rows = []
    for row in body.split(r'\\'):
        items = []
        for item in row.split('&'):
            token = item.strip()
            for _ in range(2):
                if token.startswith('{') and token.endswith('}'):
                    token = token[1:-1].strip()
            if not re.fullmatch(cell, token):
                return value
            items.append(token)
        if len(items) != columns:
            return value
        rows.append('&'.join(items))
    if not 2 <= len(rows) <= 6:
        return value
    return r'\begin{' + env + '}' + r'\\'.join(rows) + r'\end{' + env + '}'
