"""Separate observations about a written method from the mathematical verdict."""

import ast
import re

import sympy as sp

from .engine import normalize, parse_value


def _whole_number(expr):
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, (ast.UAdd, ast.USub)):
        value = _whole_number(expr.operand)
        return -value if isinstance(expr.op, ast.USub) else value
    if isinstance(expr, ast.Constant) and type(expr.value) is int:
        return expr.value
    raise ValueError('not a literal')


def _signed_product(node, x, y, sign):
    # Preserve the factors, including the sign of negative matrix entries.
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        if isinstance(node.op, ast.USub):
            sign = -sign
        node = node.operand
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        left, right = _whole_number(node.left), _whole_number(node.right)
        return left * right == sign * x * y and sorted((abs(left), abs(right))) == sorted((abs(x), abs(y)))
    return _whole_number(node) == sign * x * y


def _expansion(text, matrix):
    """Recognize only factors we can match to both diagonals. No string eval."""
    (a, b), (c, d) = matrix
    try:
        tree = ast.parse(text, mode='eval').body
        sign = 1
        while isinstance(tree, ast.UnaryOp) and isinstance(tree.op, (ast.UAdd, ast.USub)):
            if isinstance(tree.op, ast.USub):
                sign = -sign
            tree = tree.operand
        if isinstance(tree, ast.BinOp) and isinstance(tree.op, (ast.Add, ast.Sub)):
            if (
                sign == 1
                and isinstance(tree.op, ast.Add)
                and _signed_product(tree.left, a, d, 1)
                and _signed_product(tree.right, b, c, 1)
            ):
                return 'add' if b * c else 'coincidence'
            terms = ((tree.left, sign), (tree.right, -sign if isinstance(tree.op, ast.Sub) else sign))
            for (main, s), (other, t) in (terms, terms[::-1]):
                if _signed_product(main, a, d, s) and _signed_product(other, b, c, -t):
                    if not b * c and t == 1:
                        return 'coincidence'
                    return 'sub'
    except (ValueError, SyntaxError, RecursionError):
        pass
    return None


def _parts(step):
    return [x.strip() for x in normalize(step['text']).split('=')]


def _det_method(steps, matrix):
    linked, scratch, coincidence = False, False, False
    for step in steps:
        if step['status'] != 'verified':
            continue
        parts = _parts(step)
        if not any(re.fullmatch(r'det\s*\(\s*A\s*\)', p) for p in parts):
            scratch = True
            continue
        for part in parts:
            method = _expansion(part, matrix)
            linked |= method == 'sub'
            coincidence |= method == 'coincidence'
    if coincidence:
        return 'coincidence'
    if linked:
        return 'supported'
    return 'gap' if scratch else 'result_only'


def _cause(ex, steps, i):
    line = steps[i]
    parts = _parts(line)
    kind = ex['kind']
    if kind == 'det' and len(parts) > 1 and re.sub(r'\s+', '', parts[0]) == 'det(A)':
        matrix = ex['matrices']['A']
        method = _expansion(parts[1], matrix)
        if method == 'add':
            return 'sign', '展开符号', '你写出了两个对角线乘积。请检查它们之间的加号。'
        if method == 'sub' or (_det_method(steps[:i], matrix) == 'supported' and len(parts) == 2):
            return 'arithmetic', '计算结果', '之前的展开可以成立。请从两个乘积到最后的数值再算一次。'
    if kind == 'assumption':
        return 'condition', '前提未满足', '对称性只描述转置关系。能否求逆还要另查条件。'
    if kind == 'row' and line['channel'] == 'rule':
        return 'row', '行变换不符', line['reason']
    if kind == 'product' and len(parts) == 2:
        if {re.sub(r'\s+', '', p) for p in parts} == {'A*B', 'B*A'}:
            return 'order', '相乘顺序', '在本题中，交换左右矩阵会改变乘积。'
        if re.sub(r'\s+', '', parts[0]) == 'A*B':
            try:
                ans = parse_value(parts[1])
                expected = sp.Matrix(ex['matrices']['A']) * sp.Matrix(ex['matrices']['B'])
                if isinstance(ans, sp.MatrixBase) and ans.shape == expected.shape:
                    for r in range(expected.rows):
                        for c in range(expected.cols):
                            if ans[r,c] != expected[r,c]:
                                return 'cell', '行列配对', f'先核对乘积的第 {r+1} 行第 {c+1} 列。取 A 的第 {r+1} 行与 B 的第 {c+1} 列逐项配对。'
            except ValueError:
                pass
    check = ex.get('_check', {})
    if check.get('mode') in ('eigenvector', 'nonzero-null') and parts[0] == check['target']:
        try:
            v = parse_value(parts[-1])
            if isinstance(v, sp.MatrixBase) and v.is_zero_matrix and v.cols == 1:
                return 'zero_vector', '遗漏非零条件', '零向量可能满足方程，但这道题还要求向量非零。'
        except ValueError:
            pass
    return 'unclassified', '核对这一行', line['reason']


def _probe(ex):
    """Keep the expected result on the server. A probe is never a scored variant."""
    kind = ex['kind']
    if kind == 'det':
        (a,b),(c,d) = ex['matrices']['A']
        if b == c == 0:
            b, c = 1, 2
            change = '把两个非主对角线元素分别换成 1 和 2'
        elif b == 0:
            b, change = 1, '只把右上角改成 1'
        else:
            c = 1 if c != 1 else 2
            change = f'只把左下角改成 {c}'
        return f'{change}。新矩阵的两行是 ({a}, {b}) 和 ({c}, {d})，行列式是多少？', a*d-b*c
    if kind == 'product':
        return '换一组数据。左矩阵第一行是 (2, 1)，右矩阵第一列是 (3, −1)。乘积左上角是多少？', 5
    if kind == 'assumption':
        return '试一个对称矩阵。两行分别是 (1, 2) 和 (2, 4)，它的行列式是多少？', 0
    if kind == 'row':
        return '第二行减去第一行的 2 倍。第一列从上到下是 3 和 5，新第二行的首项是多少？', -1
    if kind == 'rank':
        return '一个矩阵的两行分别是 (1, 3) 和 (2, 6)。它的秩是多少？', 1
    if ex.get('_check', {}).get('mode') == 'eigenvector':
        return '对角矩阵的对角元为 2 和 3。特征值 2 对应的非零列向量写成 (1, y)，y 是多少？', 0
    return None


def explain(ex, diagnosis):
    steps, status = diagnosis['steps'], diagnosis['status']
    kind, process = 'none', status
    if status == 'needs_revision':
        i = diagnosis['first_issue']
        kind, label, detail = _cause(ex, steps, i)
        process = 'error'
        if kind != 'unclassified':
            steps[i].update(reason=detail, issue_label=label)
    elif status == 'verified':
        process = 'result_only'
        if ex['kind'] == 'det':
            process = _det_method(steps, ex['matrices']['A'])
        elif ex['kind'] == 'row' and any('<-' in normalize(s['text']) for s in steps if s['status'] == 'verified'):
            process = 'supported'
        label, detail = {
            'supported': ('关键步骤有依据', '已核对题目要求的运算和结果。再换一题，看看能否独立完成。'),
            'result_only': ('结果正确，过程待补', '已核对目标结果。可以补写关键一步，或直接换题独立检验。'),
            'gap': ('结果正确，过程未连上', '前面的算式本身成立。请写出它与 det(A) 的关系，草算可留在草稿中。'),
            'coincidence': ('数值相同，方法待确认', '副对角线的乘积为零，加减都会得到同一个数。换个数再试，看看符号是否选对。'),
        }[process]
        diagnosis['summary'] = label + '。'
    elif status == 'uncertain':
        label, detail = '需要核对', '请检查原稿或把这一步拆开。无法确定的写法不计为数学错误。'
    else:
        label, detail = '还差一步', diagnosis['summary']
    coach = dict(process=process, kind=kind, label=label, detail=detail, version=0)
    probe = _probe(ex)
    if probe and (status == 'verified' or status == 'needs_revision' and kind != 'unclassified'):
        coach['probe'] = dict(question=probe[0], attempts=0, first_correct=None, solved=False)
    diagnosis['coach'] = coach
    return diagnosis


FEEDBACK = {'agree': '符合我的思路', 'arithmetic': '我算错了', 'recognition': '识别有误',
            'method': '我用了别的方法', 'unsure': '还不确定'}


def next_coach(ex, coach, feedback, reply):
    if feedback:
        return {**coach, 'feedback': feedback, 'version': coach['version'] + 1}
    probe = coach.get('probe')
    task = _probe(ex)
    if not probe or not task or task[0] != probe['question'] or probe['solved'] or probe['attempts'] >= 3:
        raise RuntimeError('这道追问已结束或已更新，请重新打开练习。')
    value = parse_value(reply)
    if not isinstance(value, sp.Rational):
        raise ValueError('请填一个数或精确算式。')
    ok = bool(value == task[1])
    result = {**probe, 'attempts': probe['attempts'] + 1, 'solved': ok,
              'first_correct': probe['first_correct'] if probe['attempts'] else ok}
    return {**coach, 'probe': result, 'version': coach['version'] + 1}


def contextual_hint(coach, level, fallback, revisions):
    kind = coach.get('kind')
    feedback = coach.get('feedback')
    if feedback == 'recognition':
        return ('先逐字对照原稿，看看有没有少一笔。', '对照原稿的符号、分母与上下标，只更正识别错的位置。', '把原稿中这一行拆开录入，确认以后再核验。')[level-1]
    if feedback == 'method':
        return ('保留你的写法，先指出这行依赖哪条条件。','把不同解法中能直接核对的关系单独写成一行。','用题目给出的数据检验这条关系，再回到目标。')[level-1]
    if feedback == 'arithmetic' and kind != 'arithmetic':
        return ('按你的判断，先独立重算这一行。','把较长的算式拆开，逐个核对中间数。','把重算的值代回原式，留意负号和括号。')[level-1]
    if level == 1 and kind not in ('none', 'unclassified') and any(
        r.get('hints') and r['diagnosis'].get('coach', {}).get('kind') == kind for r in revisions
    ):
        repeat = {
            'sign': '还是这个符号。把副对角线两项圈起来，想想交换两列时行列式会怎样变化。',
            'arithmetic': '试试反向验算。把减去的那个乘积加回结果，能回到第一个乘积吗？',
            'order': '在纸上写出结果的行数与列数。哪一个来自左矩阵？',
            'zero_vector': '若每个分量都是零，这个向量还指向某个方向吗？',
            'condition': '请先试一个两行完全相同的对称矩阵，判断它是否可逆。',
        }
        if kind in repeat:
            return repeat[kind]
    if kind == 'arithmetic':
        return ('展开已经成立。重新检查最后的减法。', '分别计算两个乘积，再对照减号右侧的正负。','从你的结果反推，加回第二个乘积后是否等于第一个？')[level-1]
    if kind == 'cell' and level == 1:
        return coach['detail']
    if kind == 'order' and level == 1:
        return '写出 AB 左上角要用的那一行和那一列。交换 A、B 后还是同一对吗？'
    if kind == 'zero_vector' and level == 1:
        return '除了满足方程，题目还排除了哪个向量？'
    if kind == 'unclassified' and level == 1:
        return '先把这行拆成更小的等式。只有当前数值，还无法区分方法和计算问题。'
    return fallback


def hint_count(row):
    return row.max_hint + sum(len(rev.get('hints', [])) for rev in row.revisions)


def metrics(rows):
    """One session per denominator, one first probe, no retrospective hint credit."""
    result = dict(supported=0, result_only=0, hint_attempted=0, hint_repaired=0, probe_attempted=0, probe_first=0)
    for row in rows:
        snapshots = [*row.revisions, {'diagnosis':row.diagnosis, 'hints':row.hints}]
        hinted = repaired = tested = False
        for snapshot in snapshots:
            d = snapshot['diagnosis']
            coach = d.get('coach', {})
            if hinted and coach.get('process') == 'supported':
                repaired = True
            if (snapshot.get('hints') and d['status'] == 'needs_revision'
                    and row.exercise_id.startswith(('det-', 'row-')) and coach.get('feedback') != 'recognition'):
                hinted = True
            probe = coach.get('probe', {})
            if not tested and probe.get('first_correct') is not None:
                tested = True
                result['probe_attempted'] += 1
                result['probe_first'] += int(probe['first_correct'])
        result['hint_attempted'] += int(hinted)
        result['hint_repaired'] += int(repaired)
        method = row.diagnosis.get('coach', {}).get('process')
        result['supported'] += int(method == 'supported')
        result['result_only'] += int(method in ('gap','coincidence','result_only'))
    return result
