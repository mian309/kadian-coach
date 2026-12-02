"""Bounded, exact row-operation practice. Always replay from a known problem."""
from fractions import Fraction
import re
import sympy as sp
from pydantic import BaseModel, Field
from typing import Literal

TASKS = {
    'unique': {'title': '两条约束，一个交点', 'description': '把增广矩阵化为最简阶梯形，再读出 x₁、x₂。', 'matrix': [[1,1,3],[2,3,8]]},
    'infinite': {'title': '两条方程，信息重复', 'description': '观察消元后出现的零行，它是否限制了新的未知量？', 'matrix': [[1,1,2],[2,2,4]]},
    'none': {'title': '左边相同，右边矛盾', 'description': '留意最后一列。把 0 等于非零数的情形找出来。', 'matrix': [[1,1,2],[2,2,5]]},
    'swap': {'title': '第一格是零，先换一行', 'description': '三元方程组：练习换行、逐列消元和从下往上清除主元上方元素。', 'matrix': [[0,1,1,3],[1,1,1,4],[2,3,4,13]]},
}


CHALLENGES = {
    'unique': {'title': '独立挑战 A · 二元方程组', 'description': '自主选择行变换，算出每一行，再从最简阶梯形读出结论。', 'matrix': [[2,1,5],[1,1,3]]},
    'infinite': {'title': '独立挑战 B · 二元方程组', 'description': '检查各行是否提供独立约束。', 'matrix': [[1,-1,1],[3,-3,3]]},
    'none': {'title': '独立挑战 C · 二元方程组', 'description': '每次操作都要带上增广列。', 'matrix': [[2,1,3],[4,2,7]]},
    'swap': {'title': '独立挑战 D · 三元方程组', 'description': '使用换行、倍乘和消元完成三元方程组。', 'matrix': [[0,1,2,5],[1,1,1,6],[2,3,5,19]]},
}


class RowOperation(BaseModel):
    kind: Literal['swap', 'scale', 'add']
    target: int = Field(ge=0, le=2)
    source: int | None = Field(default=None, ge=0, le=2)
    factor: str = Field(default='1', max_length=20)
    assisted: bool = False


class EliminationBody(BaseModel):
    task_id: str = Field(max_length=24)
    history: list[RowOperation] = Field(default_factory=list, max_length=40)
    operation: RowOperation | None = None
    row_result: list[str] | None = Field(default=None, max_length=4)
    demonstrate: bool = False


def parse_number(text):
    if not isinstance(text, str) or len(text) > 20:
        raise ValueError('请使用较小的整数、小数或分数。')
    text = text.strip()
    if not re.fullmatch(r'[+-]?\d{1,7}(?:/\d{1,7}|\.\d{1,4})?', text):
        raise ValueError('请输入整数、小数（最多四位）或分数，例如 -2、0.5、1/3。')
    try:
        result = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise ValueError('分母不能为零，请检查数值。') from None
    if abs(result.numerator)>1_000_000 or result.denominator>1_000_000:
        raise ValueError('数值超出训练范围，请使用较小的整数或分数。')
    return result


def display(matrix):
    return [[str(value) for value in row] for row in matrix]


def apply_operation(matrix, op):
    result = [row[:] for row in matrix]
    kind, target, source = op.get('kind'), op.get('target'), op.get('source')
    rows = len(matrix)
    if type(target) is not int or not 0 <= target < rows:
        raise ValueError('目标行不在当前矩阵中。')
    if kind in {'swap', 'add'}:
        if type(source) is not int or not 0 <= source < rows or source == target:
            raise ValueError('请选择两个不同且有效的行。')
    if kind == 'swap':
        result[target], result[source] = result[source], result[target]
        label = f'交换 R{target+1} 与 R{source+1}'
    elif kind in {'scale', 'add'}:
        factor = parse_number(op.get('factor', '1'))
        if kind == 'scale':
            if factor == 0: raise ValueError('初等倍乘的系数必须非零；乘零可能丢失信息。')
            result[target] = [factor*value for value in matrix[target]]
            label = f'R{target+1} ← ({factor}) × R{target+1}'
        else:
            result[target] = [value+factor*other for value, other in zip(matrix[target], matrix[source])]
            label = f'R{target+1} ← R{target+1} + ({factor}) × R{source+1}'
    else:
        raise ValueError('只支持换行、非零倍乘和一行加另一行的倍数。')
    if any(abs(value.numerator)>1_000_000 or value.denominator>1_000_000 for row in result for value in row):
        raise ValueError('本步数值超出训练范围，请撤销或选择更小的倍数。')
    return result, label


def describe(matrix):
    a = sp.Matrix(matrix)
    reduced, pivots = a.rref()
    variables = a.cols-1
    leading = [next((i for i, value in enumerate(row) if value), a.cols) for row in matrix]
    nonzero = [value for value in leading if value < a.cols]
    echelon = leading == sorted(leading) and len(nonzero) == len(set(nonzero))
    is_reduced = a == reduced
    rank_a, rank_aug = a[:, :variables].rank(), len(pivots)
    kind = 'none' if rank_a < rank_aug else 'unique' if rank_a == variables else 'infinite'
    solution = [str(reduced[i, -1]) for i in range(variables)] if kind == 'unique' else []
    return {'is_echelon': echelon, 'is_reduced': is_reduced,
            'classification': kind if is_reduced else None,
            'rank_a': rank_a, 'rank_aug': rank_aug,
            'free_variables': [i for i in range(variables) if i not in pivots],
            'solution': solution if is_reduced else [], 'pivots': list(pivots)}


def next_hint(matrix):
    pivot_row = 0
    for column in range(len(matrix[0])):
        if pivot_row == len(matrix): break
        candidate = next((i for i in range(pivot_row, len(matrix)) if matrix[i][column]), None)
        if candidate is None: continue
        if candidate != pivot_row:
            return {'operation': {'kind':'swap','target':pivot_row,'source':candidate}, 'reason': f'第 {column+1} 列需要非零主元。可交换第 {pivot_row+1} 行与第 {candidate+1} 行。'}
        value = matrix[pivot_row][column]
        if value != 1:
            return {'operation': {'kind':'scale','target':pivot_row,'factor':str(1/value)}, 'reason': f'把第 {pivot_row+1} 行乘以 {1/value}，可将这个主元变为 1。'}
        other = next((i for i in range(len(matrix)) if i != pivot_row and matrix[i][column]), None)
        if other is not None:
            factor = -matrix[other][column]
            return {'operation': {'kind':'add','target':other,'source':pivot_row,'factor':str(factor)}, 'reason': f'用第 {pivot_row+1} 行消去第 {other+1} 行第 {column+1} 列：目标行加上来源行的 {factor} 倍。增广列也要一起计算。'}
        pivot_row += 1
    return None


def evaluate(task_id, history, operation=None, row_result=None, demonstrate=False):
    catalog = {**TASKS, **{'challenge-'+key: value for key, value in CHALLENGES.items()}}
    if task_id not in catalog: raise ValueError('没有找到这道消元训练题。')
    if len(history) > 40: raise ValueError('最多保留 40 步操作，请撤销或重新开始。')
    matrix = [[Fraction(value) for value in row] for row in catalog[task_id]['matrix']]
    trace = [{'label':'原题', 'matrix':display(matrix), 'assisted':False}]
    for op in history:
        matrix, label = apply_operation(matrix, op)
        trace.append({'label':label,'matrix':display(matrix),'assisted':bool(op.get('assisted'))})
    accepted, error_kind, feedback, mismatch = False, None, '', []
    new_history = list(history)
    if operation is not None:
        try:
            if len(history) >= 40: raise ValueError('已达到 40 步，请撤销或重新开始。')
            proposed, label = apply_operation(matrix, operation)
            target = operation['target']
            if operation['kind'] != 'swap' and not demonstrate:
                if row_result is None or len(row_result) != len(matrix[0]):
                    error_kind = 'answer'
                    raise ValueError('请先填写目标行的每一列，包含增广列。')
                try:
                    values = [parse_number(value) for value in row_result]
                except ValueError:
                    error_kind = 'answer'
                    raise
                mismatch = [i for i, (value, expected) in enumerate(zip(values, proposed[target])) if value != expected]
                if mismatch:
                    error_kind = 'arithmetic'
                    raise ValueError('操作合法，但第 ' + '、'.join(str(i+1) for i in mismatch) + ' 列的计算需要再核对。当前矩阵尚未改变。')
            matrix = proposed
            saved = {**operation, 'assisted':bool(demonstrate)}
            new_history.append(saved)
            trace.append({'label':label,'matrix':display(matrix),'assisted':bool(demonstrate)})
            accepted = True
            feedback = '已演示这一步，请核对整行怎样变化。' if demonstrate else '这一步合法，整行结果已核验。'
        except ValueError as error:
            feedback, error_kind = str(error), error_kind or 'operation'
    summary = describe(matrix)
    return {'task_id':task_id,'matrix':display(matrix),'history':new_history,'trace':trace,
            'accepted':accepted,'feedback':feedback,'error_kind':error_kind,'mismatch':mismatch,
            'summary':summary,'next_hint':next_hint(matrix),
            'assisted_steps':sum(bool(op.get('assisted')) for op in new_history)}
