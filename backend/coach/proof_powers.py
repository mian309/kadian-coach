"""Narrow, exact checks for two routes through the final matrix-powers proof.

After the diagonalizability argument, check both eigenvalue restrictions
without assuming both eigenvalues occur. Each supported coefficient is an
affine combination of 1, 2^n and (-1)^n. Equal coefficients prove an identity;
concrete n are used only to exhibit a failed identity.
"""

import ast
from dataclasses import dataclass
from fractions import Fraction
import re

from .proof_analysis import _notation


@dataclass(frozen=True)
class Linear:
    constant: Fraction = Fraction(0)
    two: Fraction = Fraction(0)
    minus: Fraction = Fraction(0)
    matrix: bool = False

    def scale(self, scalar, matrix=False):
        return Linear(self.constant * scalar, self.two * scalar, self.minus * scalar, self.matrix or matrix)

    def at(self, n):
        return self.constant + self.two * 2**n + self.minus * (-1) ** n


def _read(node, eigen, projectors):
    if isinstance(node, ast.Name):
        values = {
            'u': Linear(two=Fraction(1)),
            'v': Linear(minus=Fraction(1)),
            'I': Linear(Fraction(1), matrix=True),
            'A': Linear(Fraction(eigen), matrix=True),
        }
        if projectors:
            values.update(
                P=Linear(Fraction(eigen == 2), matrix=True), Q=Linear(Fraction(eigen == -1), matrix=True)
            )
        if node.id in values:
            return values[node.id]
    elif isinstance(node, ast.Constant) and type(node.value) is int and node.value <= 999:
        return Linear(Fraction(node.value))
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _read(node.operand, eigen, projectors).scale(-1 if isinstance(node.op, ast.USub) else 1)
    elif isinstance(node, ast.BinOp):
        a, b = (_read(child, eigen, projectors) for child in (node.left, node.right))
        if isinstance(node.op, (ast.Add, ast.Sub)) and a.matrix == b.matrix:
            if isinstance(node.op, ast.Sub):
                b = b.scale(-1)
            return Linear(a.constant + b.constant, a.two + b.two, a.minus + b.minus, a.matrix)
        if isinstance(node.op, ast.Mult) and not (a.matrix and b.matrix):
            if not (a.two or a.minus):
                return b.scale(a.constant, a.matrix)
            if not (b.two or b.minus):
                return a.scale(b.constant, b.matrix)
        if isinstance(node.op, ast.Div) and not (b.matrix or b.two or b.minus) and b.constant:
            return a.scale(1 / b.constant)
    raise ValueError('Unsupported expression')


def _formula(text, projectors):
    # The temporary scalar symbols u and v must not be supplied by the student.
    line = re.fullmatch(r'(?:(?:故|所以|于是|因此|从而|可得|整理得),?)?Aⁿ=(.+)', text)
    if not line or len(text) > 180 or re.search('[uv]', text):
        return
    expr = line[1].replace(r'\cdot', '*').replace(r'\times', '*').replace('·', '*').replace('×', '*')
    expr = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'((\1)/(\2))', expr)
    expr = expr.replace('(-1)ⁿ', 'v')
    expr = re.sub(r'(?<!\d)2ⁿ', 'u', expr)
    if not re.fullmatch(r'[AIuvPQ0-9()+*/-]+', expr) or re.search(r'\*\*|//|/\d+[AIuvPQ(]', expr):
        return
    expr = re.sub(r'(?<=[0-9AIuvPQ)])(?=[AIuvPQ(])', '*', expr)
    try:
        node = ast.parse(expr, mode='eval').body
        values = [_read(node, eigen, projectors) for eigen in (2, -1)]
    except (ValueError, SyntaxError, RecursionError):
        return
    if not all(value.matrix for value in values):
        return
    if values == [Linear(two=Fraction(1), matrix=True), Linear(minus=Fraction(1), matrix=True)]:
        return ''
    for n in (1, 2, 3):
        for value, eigen in zip(values, (2, -1)):
            right = value.at(n)
            left = eigen**n
            if right != left:
                name = '2I' if eigen == 2 else '−I'
                return (
                    f'取 A={name}，满足 (A−2I)(A+I)=0。代入 n={n}，'
                    f'左边是 {left} 倍的 I，原稿右边是 {right} 倍的 I。两边不等。'
                )


def _normalize(text):
    text = _notation(text).replace('−', '-').replace('；', ',').replace(';', ',').replace('、', ',')
    text = text.replace('^{n}', 'ⁿ').replace('^n', 'ⁿ')
    for token in (r'\left', r'\right', r'\,'):
        text = text.replace(token, '')
    # Only balanced outer grouping is accepted by the arithmetic parser.
    if '[' in text or ']' in text:
        if not re.fullmatch(r'[^\[\]]*\[[^\[\]]+\][^\[\]]*', text):
            return ''
        text = text.replace('[', '(').replace(']', ')')
    return text


def _projectors(lines):
    parts = lines[0].split('。')
    if len(parts) not in (1, 2):
        return
    last = 4 - len(parts)
    if len(lines) - last not in (1, 2):
        return
    init, images, spaces = parts + lines[1:last]
    if (
        re.fullmatch(r'(?:令|设|取)?P=\(A\+I\)/3,Q=\(2I-A\)/3,(?:则|故|显然)?P\+Q=I', init)
        and re.fullmatch(r'(?:由(?:题设|已知),?)?\(A-2I\)P=0,\(A\+I\)Q=0', images)
        and re.fullmatch(
            r'(?:对)?任意(?:向量)?([a-z])(?:,\1)?=P\1\+Q\1,'
            r'(?:两项分别属于ker\(A-2I\)与ker\(A\+I\)[。,])?两核(?:的)?交(?:为零|为零空间|为\{0\}),'
            r'(?:所以|故|从而)?全空间(?:是|为)两(?:核|者)的?直和,(?:可分别取基,)?(?:所以|故|从而)?A可(?:实|在实数域上)?对角化',
            spaces,
        )
    ):
        return last


def _annihilator(line):
    match = re.fullmatch(
        r'(?:由)?\(A-2I\)\(A\+I\)=0,(?:故|所以)?(?:A的)?零化多项式(?:[pf]\(([tx])\)=)?'
        r'\(([tx])-2\)\(\2\+1\)(?:在实数域(?:上)?分解(?:且|,)?|可分解为实一次因子且)?(?:无重根|没有重根)',
        line,
    )
    return match and (not match[1] or match[1] == match[2])


def minimal_premise(material):
    """Verify only the standard implication, never the later interpolation."""
    from .assessment_papers import PAPER_C

    q = PAPER_C[-1]
    if (
        material['题目'] != q['prompt']
        or q['latex'] != '(A-2I)(A+I)=0'
        or material['核对要点'] != [c['label'] for c in q['criteria']]
    ):
        return False
    return bool(
        re.fullmatch(
            r'(?:由题设,?)?(?:A的)?最小多项式整除'
            r'(?:\(([xt])-2\)\(\1\+1\)|\(([xt])\+1\)\(\2-2\)),'
            r'(?:故|所以|因此)?(?:它|其)?在实数域上?分裂且(?:没有|无)重根,'
            r'(?:故|所以|因此|从而)?A可实?对角化',
            _normalize(material['原稿'][0]['text']),
        )
    )


def power_check(material):
    from .assessment_papers import PAPER_C

    question = PAPER_C[-1]
    rows = material['原稿']
    labels = [c['label'] for c in question['criteria']]
    if (
        material['题目'] != question['prompt']
        or material['核对要点'] != labels
        or len(rows) not in (2, 3, 4, 5)
        or question['latex'] != '(A-2I)(A+I)=0'
    ):
        return
    lines = [_normalize(row['text']) for row in rows]
    via_p = _projectors(lines)
    via_poly = _annihilator(lines[0])
    if not (via_poly or via_p):
        return
    wrong_pair = (
        via_poly
        and len(lines) == 2
        and re.fullmatch(r'(?:(?:因此|故|所以|于是),?)?(?:2和-1|-1和2)(?:一定|必然)?都是A的特征值', lines[1])
    )
    if wrong_pair:
        step = 2
        positions = [None] * 4
        feedback = dict(
            strength='你找到的零化多项式有两个不同的实根。',
            issue='每个特征值都要满足这个方程，但每个根都必须出现吗？',
            explanation='取 A=2I，第一个因子已经是零矩阵，满足题设。但此时所有非零向量的特征值都是 2，−1 没有出现。',
            next_step='把“都是”改为“只能取其中的值”，再考虑某个特征空间为零时，直和分解是否仍成立。',
        )
    else:
        if not via_p and (
            len(lines) != 3
            or not re.fullmatch(
                r'(?:(?:所以|因此|故|从而),?)?A可(?:实|在实数域上)?对角化(?:,(?:A的)?特征值只能是(?:2或-1|-1或2))?',
                lines[1],
            )
        ):
            return
        step = 0
        first = via_p or 2
        positions = [1, first - 1, first, None] if via_p else [None, None, 2, None]
        for i, line in enumerate(lines[first:], first + 1):
            if via_p:
                line = line.removeprefix('在两个空间上A分别作用为2I,-I,')
            example = _formula(line, bool(via_p))
            if example is None:
                return
            if example:
                step = i
                break
        if not step:
            positions[-1] = len(lines)
        feedback = dict(
            strength=(
                '先用 P 和 Q 把任意向量分成两部分，再分别考虑 A 的作用。'
                if via_p
                else '你用实数域上分裂且无重根的零化多项式说明可对角化，可以不显式构造两个投影。'
            ),
            issue='幂公式没有通过代入检验。' if step else '两种特征值下的幂公式都已核对，请再检查证明依据。',
            explanation=example
            or (
                '在对应的特征空间上，A 分别相当于乘 2 和乘 −1。原式中常数、2ⁿ 和 (−1)ⁿ 的系数逐项相符，因此对所有正整数 n 成立。'
            ),
            next_step=(
                '分别代入 A=2I 和 A=−I，对照出现差异的那一项，检查符号和分母。'
                if step
                else '请说明两个核为什么只能交于零，并核对将 P、Q 换回 I 和 A 后的系数。'
                if via_p
                else '指出所用的无重根判据，再说明为什么只要比较两个特征空间上的作用就足够了。'
            ),
        )
    detail = dict(
        task=material['证明任务'],
        local_power=True,
        method='投影与直和' if via_p else '无重根零化多项式',
        criteria=[dict(label=k, line=n) for k, n in zip(labels, positions, strict=True)],
    )
    return detail, step, feedback
