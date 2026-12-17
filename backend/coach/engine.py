"""Bounded symbolic checking. User expressions are parsed with an AST allowlist.

Never eval, exec, sympify or parse_expr user-controlled strings. Numeric and matrix
objects below are constructed from validated AST nodes only.
"""
import ast
import re
import random
from copy import deepcopy
import sympy as sp
from .curriculum import get_exercise


HINTS = {
    'determinant': ['回忆二阶行列式的定义：两个对角线乘积之间是什么运算？先检查元素的位置。', '把主对角线乘积和副对角线乘积分开核对，再检查相减时的符号。保留你的展开方式。', '先独立算出你这行写出的两个乘积，把它们代回原来的减法。这里只核对当前一步，再由你继续。'],
    'matrix-product': ['矩阵乘法通常不能交换顺序。你当前使用的是左矩阵的行、右矩阵的列吗？', '先选一个元素，标出它对应左矩阵的哪一行、右矩阵的哪一列，再逐项相乘求和。', '先只重算左上角元素：取左矩阵第一行和右矩阵第一列，配对相乘后相加，再检查其余位置。'],
    'row-operation': ['行变换要作用于目标行的每一个元素，其他行保持不变。看看有没有漏掉一列。', '按列写出“目标行元素 + 倍数 × 来源行元素”。分别核对每一列，暂时不要跳到结果矩阵。', '保留第一行，逐列执行第二行减去第一行的相应倍数。把每个位置的运算先写在草稿上。'],
    'invertibility': ['使用逆矩阵前，需要先确认逆矩阵存在。题目给出的性质足以支持这个前提吗？', '把“对称”和“可逆”各自的判定条件写出来，对照题设，检查是否还缺少条件。', '尝试构造一个两行相同的二阶对称矩阵。分别检查它的转置与行列式，再回到原来的推论。'],
    'rank': ['秩与行之间的线性关系有关。原矩阵有几行不等于它一定有几阶秩。', '先检查一行是否是另一行的倍数，再考虑用初等行变换得到阶梯形。', '用一行的适当倍数从另一行中消去对应元素，然后数阶梯形中的非零行。请自己完成计算。'],
}


def normalize(text: str) -> str:
    text = text.strip().replace('−', '-').replace('–', '-').replace('×', '*').replace('÷', '/').replace('＝', '=')
    text = text.replace('（', '(').replace('）', ')').replace('，', ',').replace('²', '^2').replace('³', '^3')
    text = text.replace('₁', '1').replace('₂', '2').replace('₃', '3').replace('←', '<-')
    text = re.sub(r'\\(?:left|right|displaystyle|quad|qquad)', '', text)
    text = text.replace(r'\cdot', '*').replace(r'\times', '*').replace(r'\det', 'det')
    text = re.sub(r'\\operatorname\{(det|rank|tr)\}', r'\1', text)
    for _ in range(3):
        text = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'((\1)/(\2))', text)
    def matrix(match):
        rows = match.group(1).split('\\\\')
        return '[' + ','.join('[' + ','.join(row.strip().split('&')) + ']' for row in rows if row.strip()) + ']'
    text = re.sub(r'\\begin\{[pbBvV]?matrix\}(.*?)\\end\{[pbBvV]?matrix\}', matrix, text, flags=re.S)
    text = re.sub(r'\\lvert\s*([AB])\s*\\rvert\b', r'det(\1)', text)
    text = re.sub(r'\|\s*([AB])\s*\|', r'det(\1)', text)
    text = re.sub(r'\^\s*\{\s*(?:T|\\top|\\mathrm\{T\})\s*\}|ᵀ|\^\\top\b', '^T', text)
    text = text.replace('AB', 'A*B').replace('BA', 'B*A').replace('^T', '.T')
    text = re.sub(r'\^\{(-?\d+)\}', r'^\1', text)
    return text.replace('^', '**')


def parse_value(text: str, context: dict | None = None):
    if not isinstance(text, str) or len(text) > 800:
        raise ValueError('表达式过长')
    try:
        normalized = normalize(text)
        tree = ast.parse(normalized, mode='eval')
    except (SyntaxError, RecursionError) as exc:
        raise ValueError('请检查公式的括号与符号') from exc
    if sum(1 for _ in ast.walk(tree)) > 150:
        raise ValueError('表达式过于复杂')
    context = context or {}

    def visit(node, depth=0):
        if depth > 20:
            raise ValueError('表达式嵌套过深')
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 10**8 or (isinstance(node.value, float) and not sp.Float(node.value).is_finite):
                raise ValueError('数值超出当前章节范围')
            literal = (ast.get_source_segment(normalized, node) or '').replace('_', '')
            number = re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)(?:[eE]([+-]?\d+))?', literal)
            if not number or len(literal) > 80 or (number.group(1) and abs(int(number.group(1))) > 30):
                raise ValueError('数值精度或指数超出当前章节范围')
            return sp.Rational(literal)
        if isinstance(node, ast.Name) and node.id in context:
            return context[node.id]
        if isinstance(node, (ast.List, ast.Tuple)):
            if not 1 <= len(node.elts) <= 6:
                raise ValueError('仅支持六阶以内矩阵')
            return [visit(x, depth+1) for x in node.elts]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = visit(node.operand, depth+1)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.Attribute) and node.attr == 'T':
            value = visit(node.value, depth+1)
            if isinstance(value, sp.MatrixBase):
                return value.T
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords and len(node.args) == 1:
            value = visit(node.args[0], depth+1)
            if not isinstance(value, sp.MatrixBase):
                raise ValueError('该运算需要矩阵')
            if node.func.id == 'det': return value.det()
            if node.func.id == 'rank': return sp.Integer(value.rank())
            if node.func.id == 'inv' and value.det() != 0: return value.inv()
            if node.func.id == 'transpose': return value.T
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left, depth+1), visit(node.right, depth+1)
            if isinstance(a, list) or isinstance(b, list):
                raise ValueError('矩阵请作为完整结果填写')
            if isinstance(node.op, ast.Add): return a + b
            if isinstance(node.op, ast.Sub): return a - b
            if isinstance(node.op, ast.Mult): return a * b
            if isinstance(node.op, ast.Div) and not isinstance(b, sp.MatrixBase) and b != 0: return a / b
            if isinstance(node.op, ast.Pow) and b.is_integer is True and abs(b) <= 8:
                if a == 0 and b < 0: raise ValueError('不能除以零')
                result = a ** int(b)
                if isinstance(result, sp.Number) and abs(result) > 10**16: raise ValueError('数值过大')
                return result
        raise ValueError('当前只接受数字、分数、矩阵与本题定义的符号')
    try:
        value = visit(tree.body)
        if isinstance(value, list):
            if not all(isinstance(row, list) and 1 <= len(row) <= 6 for row in value):
                raise ValueError('矩阵每一行都需要方括号')
            if not all(all(isinstance(x, sp.Number) and x.is_finite is True for x in row) for row in value):
                raise ValueError('矩阵元素必须是有限数值')
            value = sp.Matrix(value)
        if not isinstance(value, (sp.Expr, sp.MatrixBase)) or value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
            raise ValueError('表达式没有有限值')
        return value
    except (TypeError, ZeroDivisionError, OverflowError, RecursionError, sp.matrices.exceptions.MatrixError) as exc:
        raise ValueError('表达式尺寸或运算条件不成立') from exc


def equal(a, b) -> bool:
    if isinstance(a, sp.MatrixBase) or isinstance(b, sp.MatrixBase):
        return isinstance(a, sp.MatrixBase) and isinstance(b, sp.MatrixBase) and a.shape == b.shape and all(sp.simplify(x-y) == 0 for x, y in zip(a, b))
    return sp.simplify(a-b) == 0


def split_steps(text: str) -> list[str]:
    # Keep matrix row separators and original ordering. Never silently reorder proof steps.
    lines = [re.sub(r'^\s*(?:第\s*\d+\s*步[:：]?|\d+[、)]\s*|\d+\.\s+)', '', line).strip() for line in text.splitlines()]
    return [line for line in lines if line]


# A line of narration is only skipped when it cannot carry a mathematical claim:
# it starts with a process phrase, contains no digits or operators, and has no
# conclusion keyword. Everything else stays "uncertain" (never "verified").
_NARRATION_PREFIXES = (
    '先', '首先', '接着', '然后', '下面', '接下来', '下一步', '这里', '现在',
    '我们', '开始', '注意', '请', '试着', '再', '重新', '把', '将', '按', '照',
    '看', '检查', '核对', '回忆', '用', '利用', '通过', '根据题意', '由题意',
)
_CLAIM_WORDS = (
    '所以', '因此', '故', '于是', '从而', '可得', '得到', '推出', '可知', '显然', '证明',
    '成立', '不成立', '可逆', '不可逆', '逆', '相等', '等于', '对称', '反对称',
    '线性相关', '线性无关', '秩', '特征值', '特征向量', '正定', '半正定', '负定',
    '合同', '相似', '对角化', '唯一解', '无穷多解', '无解', '有解', '是', '为',
    '奇异', '成比例', '垂直', '平行', '正交', '满秩', '等价', '大于', '小于',
    '等同', '相同', '不同', '互异', '必然', '一定', '为零', '非零', '存在', '等长',
)
# Accept only plain Chinese narration (possibly naming a matrix). Mathematical
# Unicode, fullwidth operators, superscripts and digits must still be checked.
_PROSE = re.compile(r'[\u3400-\u9fffA-Z，。！？、：；,.!?:;]+')


def is_narration(text: str) -> bool:
    """Return True only for clearly non-claim process lines (e.g. 先展开第一行)."""
    compact = re.sub(r'\s+', '', text)
    if not compact or len(compact) > 60:
        return False
    if not compact.startswith(_NARRATION_PREFIXES):
        return False
    if not _PROSE.fullmatch(compact):
        return False
    return not any(word in compact for word in _CLAIM_WORDS)


def _mark_narration(item: dict) -> None:
    item.update(status='narration', confidence=0, channel='narration',
                reason='这是过程说明，不参与正确性判定；请继续写出等式或结果。')


def diagnose(exercise: dict, steps: list[str]) -> dict:
    if not steps or len(steps) > 30 or any(not x.strip() or len(x) > 800 for x in steps):
        raise ValueError('请填写 1–30 个非空步骤，每步不超过 800 字')
    if exercise['kind'] == 'course':
        from .course_exercises import diagnose_course
        return diagnose_course(exercise, steps)
    context = {name: sp.Matrix(rows) for name, rows in exercise['matrices'].items()}
    result = []
    failed = False
    reached_goal = False
    row_changed = False
    for i, raw in enumerate(steps):
        item = {'index': i, 'text': raw, 'status': 'uncertain', 'reason': '这一步超出当前可确定核验的写法，请核对识别结果或拆成更小的步骤。', 'confidence': 0.35, 'channel': 'unverified', 'concept_id': exercise['concept_id']}
        if failed:
            item.update(status='dependent', confidence=0, reason='前面的步骤需要先修正，这一行暂不继续判定。')
            result.append(item)
            continue
        line = normalize(raw)
        compact = re.sub(r'\s+', '', line)
        try:
            if exercise['kind'] == 'assumption':
                statement = re.sub(r'^(所以|因此|结论[:：]?)', '', compact).rstrip('。.')
                if statement in ('不能推出可逆', '不能保证可逆', '不一定可逆', '未必可逆', '不能推出A可逆', '不能保证A可逆', 'A不一定可逆', 'A未必可逆', '无法推出A可逆', '无法保证A可逆', '对称不一定可逆'):
                    item.update(status='verified', reason='你已区分题设性质与使用逆矩阵所需的条件。', channel='rule', confidence=0.95)
                    reached_goal = True
                elif compact in ['A是对称矩阵', 'A为对称矩阵', 'A.T=A', 'A=A.T']:
                    item.update(status='verified', reason='这一步与题目给出的条件一致。', channel='rule', confidence=0.99)
                elif statement in ('A可逆', 'A是可逆矩阵', 'A一定可逆', '对称矩阵可逆', '对称矩阵一定可逆', '可逆'):
                    item.update(status='incorrect', reason='这一步使用了题设尚未保证的前提。先核对从“对称”到“可逆”的推论是否成立。', channel='rule', confidence=0.95)
            elif '<-' in line and exercise['kind'] == 'row':
                match = re.fullmatch(r'R([1-6])<-R\1([+-])(?:(\d+(?:/\d+)?)\*?)?R([1-6])', compact)
                if match:
                    target, sign, factor, source = match.groups()
                    a, b = int(target)-1, int(source)-1
                    coef = parse_value(factor or '1') * (-1 if sign == '-' else 1)
                    matrix = context['A'].copy()
                    if a == b or max(a, b) >= matrix.rows: raise ValueError('行号或行变换条件不正确')
                    reached_goal = False
                    if row_changed or (a, b, coef) != (1, 0, exercise['factor']):
                        item.update(status='incorrect', reason='这一步改变了题目要求的行变换。请核对目标行、来源行、倍数，以及是否多做了一次变换。', channel='rule', confidence=0.99)
                    else:
                        matrix[a, :] = matrix[a, :] + coef * matrix[b, :]
                        context['A'] = matrix
                        row_changed = True
                        item.update(status='verified', reason='该初等行变换与题目要求一致。请在下一步逐项核对变换结果。', channel='symbolic', confidence=0.99)
            elif '=' in line and not any(x in line for x in ['>=', '<=', '!=', '==']):
                expressions = [p.strip() for p in line.split('=')]
                if len(expressions) < 2 or len(expressions) > 6: raise ValueError('请把等式拆成更小的步骤')
                values = [parse_value(p, context) for p in expressions]
                valid = all(equal(a, b) for a, b in zip(values, values[1:]))
                item.update(status='verified' if valid else 'incorrect', confidence=0.99, channel='symbolic', reason='已按本题的矩阵与条件核对，等式两侧一致。' if valid else '按本题给出的矩阵核对，这个等式的两侧不一致。请先检查当前运算，保留你的解题思路。')
                goal = normalize(exercise['goal']).replace(' ', '')
                # Repeating det(A)=det(A) is true but does not compute the result.
                # A completed numeric task needs a symbol-free result on at least one side.
                explicit_result = False
                for expression in expressions:
                    try:
                        parse_value(expression)
                        explicit_result = True
                    except ValueError:
                        pass
                if valid and explicit_result and any(p.replace(' ', '') == goal for p in expressions):
                    reached_goal = True
                    if exercise['kind'] == 'row':
                        initial = sp.Matrix(exercise['matrices']['A'])
                        wanted = initial.copy()
                        wanted[1, :] = initial[1, :] + exercise['factor'] * initial[0, :]
                        reached_goal = row_changed and equal(context['A'], wanted)
        except (ValueError, SyntaxError, IndexError, AttributeError):
            pass
        if item['status'] == 'uncertain' and not failed and is_narration(raw):
            _mark_narration(item)
        if item['status'] == 'incorrect': failed = True
        result.append(item)
    return summarize(result, reached_goal, semantic={'enabled': False, 'state': 'disabled'})


def summarize(steps: list[dict], reached_goal: bool, semantic: dict) -> dict:
    first = next((x for x in steps if x['status'] in ('uncertain', 'incorrect')), None)
    status = 'uncertain' if first and first['status'] == 'uncertain' else 'needs_revision' if first else 'verified' if reached_goal else 'in_progress'
    has_verified = any(x['status'] == 'verified' for x in steps)
    summary = (f'先回到第 {first["index"]+1} 步，我们一起核对。' if first
               else '已有步骤已核验，可以独立检验了。' if reached_goal
               else '目前的步骤已核验，请继续写出题目要求的结果。' if has_verified
               else '过程说明已记录，请继续写出第一步等式或结果。')
    return {'steps': steps, 'first_issue': first['index'] if first else None, 'status': status, 'concept_id': first['concept_id'] if first else steps[0]['concept_id'], 'confidence': first['confidence'] if first else (0.99 if has_verified else 0), 'goal_reached': reached_goal and first is None, 'semantic': semantic, 'confidence_note': '规则支持度用于解释核验依据，不是经真实作业校准的准确率。', 'summary': summary}


def merge_semantic(diagnosis: dict, semantic: dict) -> dict:
    result = deepcopy(diagnosis)
    for check in semantic.get('steps', []):
        index, status = check.get('index'), check.get('status')
        if not isinstance(index, int) or not 0 <= index < len(result['steps']): continue
        target = result['steps'][index]
        if target['status'] == 'dependent': continue
        if status in ('verified', 'incorrect') and target['status'] in ('verified', 'incorrect') and status != target['status']:
            target.update(status='uncertain', confidence=0.4, channel='conflict', reason='符号核验与语义核验出现分歧。这一步仅标为可疑，请核对原稿与使用的前提。')
        # A model assertion alone never upgrades an unverified statement to proof.
    return summarize(result['steps'], result['goal_reached'], {'enabled': True, 'state': 'checked'})


def get_hints(concept_id: str, exercise: dict | None = None) -> list[str]:
    if exercise and exercise['kind'] == 'course':
        from .course_exercises import get_course_hints
        return get_course_hints(exercise)
    hints = list(HINTS.get(concept_id, HINTS['determinant']))
    if not exercise:
        return hints
    a = exercise['matrices'].get('A', [])
    if exercise['kind'] == 'product':
        b = exercise['matrices']['B']
        hints[0] = f'先检查维数：A 有 {len(a)} 行 {len(a[0])} 列，B 有 {len(b)} 行 {len(b[0])} 列。左矩阵列数与右矩阵行数是否相等？'
        hints[1] = f'结果应有 {len(a)} 行 {len(b[0])} 列。选一个位置，取 A 对应的行与 B 对应的列，逐项相乘后求和。'
    elif exercise['kind'] == 'row':
        hints[1] = f'题目要求第二行减去第一行的 {abs(exercise["factor"])} 倍。目标行共有 {len(a[0])} 列，每一列都要执行同一规则。'
        hints[2] = '第一行保持不变。按列写出“第二行元素 − 倍数 × 第一行元素”，再把结果放回第二行。'
    elif exercise['kind'] == 'det' and any(value < 0 for row in a for value in row):
        hints[1] = '本题含负数。将两个对角线乘积分别加括号，保留它们之间的减号；先处理乘积本身的符号。'
    elif exercise['kind'] == 'rank' and all(value == 0 for row in a for value in row):
        hints = ['先观察本题是不是零矩阵，还需要进行消元吗？', '检查每一行是否都是零行。零行不能提供独立信息。', '按阶梯形中的非零行数判断秩，请自己统计并写出数值。']
    return hints


def check_answer(expected: str | dict, submitted: str) -> bool:
    if isinstance(expected, dict):
        from .course_exercises import check_course_answer
        return check_course_answer(expected, submitted)
    if expected in ('不能', '能'):
        answer = re.sub(r'[\s。.!！]', '', submitted)
        return answer in ({'不能', '不可逆', '不能求逆', '不能求逆矩阵', '不可逆矩阵'} if expected == '不能' else {'能', '可以', '可逆', '能求逆'})
    try:
        return equal(parse_value(expected), parse_value(submitted))
    except (ValueError, TypeError):
        return False


def generate_variant(exercise_id: str, seed: int | None = None) -> dict:
    exercise = get_exercise(exercise_id)
    if exercise['kind'] == 'course':
        from .course_exercises import build_variant
        return build_variant(exercise, seed)
    rng = random.Random(seed)
    kind = exercise['kind']
    template = exercise['matrices'].get('A', [[1, 0], [0, 1]])
    matrix = sp.Matrix(len(template), len(template[0]), lambda i, j: rng.randint(1, 6) if i == j else rng.randint(-3, 5))
    if kind == 'assumption':
        if rng.choice([True, False]):
            a, b = rng.randint(1, 5), rng.randint(1, 5)
            matrix = sp.Matrix([[a*a, a*b], [a*b, b*b]])
        else:
            a, b = rng.randint(1, 5), rng.randint(1, 5)
            matrix = sp.Matrix([[a, b], [b, a+b+1]])
            if matrix.det() == 0: matrix[1, 1] += 1
        prompt = '判断这个具体的对称矩阵是否可逆，填写“能”或“不能”（能否求逆）。'
        answer = '能' if matrix.det() != 0 else '不能'
        latex = 'A=' + sp.latex(matrix)
    elif kind == 'product':
        other = sp.Matrix(matrix.cols, len(exercise['matrices']['B'][0]), lambda i, j: rng.randint(0, 4))
        prompt, answer = '独立计算 AB。结果用 [[第一行],[第二行]] 填写。', str((matrix*other).tolist())
        latex = 'A=' + sp.latex(matrix) + r',\quad B=' + sp.latex(other)
    elif kind == 'row':
        k = rng.randint(1, 4)
        changed = matrix.copy()
        changed[1, :] = matrix[1, :] - k*matrix[0, :]
        prompt, answer = f'对 A 执行 R₂ ← R₂ − {k}R₁，独立写出变换后的矩阵。', str(changed.tolist())
        latex = 'A=' + sp.latex(matrix)
    elif kind == 'rank':
        if rng.choice([True, False]): matrix[1, :] = rng.randint(1, 4)*matrix[0, :]
        prompt, answer = '独立求矩阵 A 的秩，只填写秩的数值。', str(matrix.rank())
        latex = 'A=' + sp.latex(matrix)
    else:
        prompt, answer = '独立计算下面矩阵的行列式，只填写最终数值。', str(matrix.det())
        latex = 'A=' + sp.latex(matrix)
    return {'exercise_id': exercise_id, 'concept_id': exercise['concept_id'], 'title': exercise['topic'] + ' · 独立检验', 'prompt': prompt + '\n' + latex, 'instruction': prompt, 'latex': latex, 'answer': answer, 'verified_by': 'sympy', 'kind': kind}
