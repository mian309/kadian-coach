"""Authored, bounded exercises for the six-chapter linear algebra course.

Only public_exercise's allowlist crosses the question API. Validation descriptors
are JSON-compatible private data. Import engine lazily: curriculum imports this
module, while engine imports curriculum. Every user expression goes through the
existing numeric AST allowlist in engine.parse_value.
"""
from collections import Counter
from copy import deepcopy
import random

import sympy as sp

from .course_catalog import NEW_TOPICS, TOPICS


PUBLIC_FIELDS = (
    'id', 'title', 'topic', 'concept_id', 'chapter_id', 'kind', 'prompt', 'latex',
    'difficulty', 'minutes', 'matrices', 'goal', 'sample_steps', 'input_help',
)
SAMPLE_PREFIX = '错误教学示例（请修正）：'


def _notation(value):
    return str(value.tolist()) if isinstance(value, sp.MatrixBase) else str(value)


def _rows(value):
    """The authored givens are integral, even after the prescribed changes of basis."""
    return [[int(entry) for entry in row] for row in sp.Matrix(value).tolist()]


def _make_exercise(concept, number, q=1):
    matrices, parameters = {}, {}
    mode, target, value, extra_latex = 'exact', 'd', None, ''
    if concept == 'determinant-properties':
        if number == 1:
            task, title = 'det_sparse', '沿稀疏行展开三阶行列式'
            a = sp.Matrix([[q + 1, 0, 1], [2, q + 2, 0], [0, 1, q]])
            matrices = {'A': _rows(a)}
            prompt = '计算三阶矩阵 A 的行列式。可先沿含零元素的行展开，最终写 d = det(A) 的数值。'
            value = a.det()
        elif number == 2:
            task, title = 'det_rows', '交换与倍乘对行列式的影响'
            a = sp.Matrix([[q + 1, 1, 0], [0, 2, 1], [1, 0, 2]])
            matrices, parameters = {'A': _rows(a)}, {'scale': q + 1}
            prompt = f'从 A 出发，先交换第 1、2 行，再把第 3 行乘以 {q + 1}，得到 B。求 d = det(B) 的数值。'
            value = -(q + 1) * a.det()
        elif number == 3:
            task, title = 'det_scale', '四阶矩阵整体倍乘的次数'
            a = sp.Matrix([[q, 1, 0, 2], [0, 2, 1, 0], [0, 0, 3, 1], [0, 0, 0, -1]])
            matrices, parameters = {'A': _rows(a)}, {'scale': q + 1}
            prompt = f'A 是四阶上三角矩阵。求 d = det({q + 1}A)，注意整体倍乘影响每一行。'
            value = (q + 1) ** a.rows * a.det()
        else:
            task, title = 'det_inverse_product', '逆矩阵与乘积的行列式'
            a = sp.Matrix([[q + 1, 1, 0], [0, 2, 1], [0, 0, 3]])
            b = sp.Matrix([[1, 1, 0], [0, q + 2, 0], [0, 0, 2]])
            matrices = {'A': _rows(a), 'B': _rows(b)}
            prompt = 'A 可逆。利用行列式性质求 d = det(A⁻¹B) 的精确值，分数可写成 a/b。'
            value = b.det() / a.det()
    elif concept == 'linear-systems':
        target, mode = 'x', 'solution'
        if number == 1:
            task, title = 'system_unique', '二元方程组的唯一解'
            a = sp.Matrix([[1, q], [2, 2 * q + 1]])
            b = a * sp.Matrix([q, 2])
            prompt = '解 Ax=b，按未知数 x₁、x₂ 的顺序提交列向量 x。可先核对增广矩阵的秩。'
        elif number == 2:
            task, title = 'system_particular', '有自由变量时找一个特解'
            a = sp.Matrix([[1, q, 1], [0, 1, 1]])
            b = sp.Matrix([q + 2, 2])
            prompt = 'Ax=b 有自由变量。本题只要求一个特解，提交三行一列的 x；任何满足全部方程的特解均可，不要求通解。'
        elif number == 3:
            task, title = 'system_inconsistent', '用两个秩识别矛盾方程'
            a = sp.Matrix([[1, q], [2, 2 * q], [3, 3 * q]])
            b = sp.Matrix([1, 2, 4])
            mode, target = 'exact', 'r'
            prompt = '检查 Ax=b 是否有解。提交一行两列 r=[[rank(A),rank([A|b])]]，按系数矩阵、增广矩阵的顺序填写。'
            value = sp.Matrix([[a.rank(), a.row_join(b).rank()]])
        else:
            task, title = 'system_overdetermined', '方程比未知数多仍可能相容'
            a = sp.Matrix([[1, q], [0, 1], [1, q + 1]])
            b = a * sp.Matrix([2, q])
            prompt = '三个方程、两个未知数的 Ax=b 如下。求解并提交两行一列的 x；请同时检查第三个方程。'
        matrices = {'A': _rows(a), 'b': _rows(b)}
    elif concept == 'homogeneous-systems':
        mode, target = 'nonzero-null', 'v'
        if number == 1:
            task, title = 'null_vector_plane', '齐次方程中的非零解'
            a = sp.Matrix([[1, q + 1]])
            prompt = '在实数域求 Av=0 的任意非零解，提交两行一列的 v。零向量不满足本题的非零要求。'
        elif number == 2:
            task, title = 'null_vector_space', '两个约束下的三维解方向'
            a = sp.Matrix([[1, 0, q], [0, 1, -1]])
            prompt = '在实数域求 Av=0 的任意非零解，提交三行一列的 v。不同非零倍数表示同一个解方向。'
        elif number == 3:
            task, title = 'null_basis', '两个自由变量的基础解系'
            a = sp.Matrix([[1, q, 0, 1], [0, 0, 1, 1]])
            mode, target, parameters = 'basis', 'B', {'space': 'kernel'}
            prompt = '求 Ax=0 的完整基础解系。把基向量作为矩阵 B 的列，行数应为 4；需要覆盖整个解空间，不能只给一个解。'
        else:
            task, title = 'null_dimension', '秩与未知数个数决定解空间维数'
            a = sp.Matrix([[1, q, 0, 1], [2, 2 * q, 0, 2], [0, 0, 1, 1]])
            mode, target, value = 'exact', 'd', a.cols - a.rank()
            prompt = 'A 有 4 列。求齐次方程 Ax=0 的解空间维数，提交 d 的数值。注意重复约束不会减少新的自由度。'
        matrices = {'A': _rows(a)}
    elif concept == 'linear-combination':
        mode, target = 'solution', 'c'
        if number == 1:
            task, title = 'combination_plane', '平面向量的组合系数'
            a = sp.Matrix([[1, 1], [0, q + 1]])
            b = a * sp.Matrix([2, -1])
            prompt = 'A 的两列分别是 u₁、u₂。求 b=c₁u₁+c₂u₂ 的系数，按列顺序提交两行一列的 c。'
        elif number == 2:
            task, title = 'combination_space', '三维方向的线性表示'
            a = sp.Matrix([[1, q, 0], [0, 1, 1], [1, 0, 1]])
            b = a * sp.Matrix([q, -1, 2])
            prompt = '把 b 表示成 A 的三列向量的线性组合。按 A 的列顺序，提交三行一列的系数 c。'
        elif number == 3:
            task, title = 'combination_redundant', '生成向量多时表示可以不唯一'
            a = sp.Matrix([[1, 0, q], [0, 1, 1]])
            b = sp.Matrix([q + 1, 2])
            prompt = 'A 的三列生成一个平面。找一组满足 Ac=b 的系数，提交三行一列的 c；接受不同的正确表示。'
        else:
            task, title = 'combination_reconstruct', '由系数重建目标向量'
            a = sp.Matrix([[1, q], [2, 1], [0, -1]])
            c = sp.Matrix([q + 1, -2])
            matrices = {'A': _rows(a), 'c': _rows(c)}
            mode, target, value = 'exact', 'b', a * c
            prompt = 'A 的两列是生成向量，c 给出对应系数。求线性组合 b=Ac，提交三行一列的 b。'
        if not matrices:
            matrices = {'A': _rows(a), 'b': _rows(b)}
    elif concept == 'linear-independence':
        if number == 1:
            task, title = 'independence_det', '用二阶行列式检查两个方向'
            a = sp.Matrix([[1, q], [1, q + 2]])
            value = a.det()
            prompt = 'A 的两列是平面向量。求 d=det(A) 的数值，用它检查两列是否线性无关。'
        elif number == 2:
            task, title = 'dependence_relation', '写出一组非平凡相关系数'
            a = sp.Matrix([[1, 0, q], [0, 1, 1]])
            mode, target = 'nonzero-null', 'c'
            prompt = 'A 的三列是二维向量。给出一组非平凡线性关系：提交三行一列的非零 c，使 Ac=0。'
        elif number == 3:
            task, title = 'independence_rank', '三维向量组的独立信息数'
            a = sp.Matrix([[1, q, 0], [0, 1, 1], [1, q + 1, 1]])
            target, value = 'r', a.rank()
            prompt = 'A 的三列是三维向量。通过消元求它们的秩，提交 r；不要仅根据向量个数断言无关。'
        else:
            task, title = 'dependence_basis', '全部线性关系构成一个空间'
            a = sp.Matrix([[1, 0, q, 1], [0, 1, 1, q + 1], [1, 1, q + 1, q + 2]])
            mode, target, parameters = 'basis', 'N', {'space': 'kernel'}
            prompt = '求 A 的四列之间所有线性关系的系数空间 ker(A) 的一组基。将基向量作为四行矩阵 N 的列，必须给完整的一组基。'
        matrices = {'A': _rows(a)}
    elif concept == 'basis-dimension':
        if number == 1:
            task, title = 'basis_columns', '列空间的基不必取原列'
            a = sp.Matrix([[1, 0, q], [0, 1, 1], [1, 1, q + 1]])
            mode, target, parameters = 'basis', 'B', {'space': 'column'}
            prompt = '求 A 的列空间的一组基，把基向量作为三行矩阵 B 的列。可以用原列，也可以用张成同一空间的其他基。'
        elif number == 2:
            task, title = 'basis_kernel', '四维环境中的子空间基'
            a = sp.Matrix([[1, 0, q, 1], [0, 1, 1, -1]])
            mode, target, parameters = 'basis', 'B', {'space': 'kernel'}
            prompt = '子空间 W={x∈R⁴:Ax=0}。求 W 的一组基，将每个基向量作为四行矩阵 B 的一列；列数必须等于 W 的维数。'
        elif number == 3:
            task, title = 'basis_coordinates', '坐标取决于给定基的顺序'
            a = sp.Matrix([[1, q, 0], [0, 1, 1], [0, 0, 1]])
            b = a * sp.Matrix([q, 2, -1])
            matrices, mode, target = {'A': _rows(a), 'b': _rows(b)}, 'solution', 'c'
            prompt = 'A 的三列按顺序给出一组基。求向量 b 在这组有序基下的坐标，提交三行一列的 c。'
        else:
            task, title = 'basis_dimension', '生成向量个数与空间维数'
            a = sp.Matrix([[1, 0, q, 1], [0, 1, 1, q], [0, 0, 1, 1]])
            value = a.rank()
            prompt = '四个生成向量作为 A 的列给出。求 span(A 的列) 的维数，提交 d；维数不一定等于生成向量个数。'
        if not matrices:
            matrices = {'A': _rows(a)}
    elif concept == 'orthogonality':
        if number == 1:
            task, title = 'inner_product', '点积如何检查正交'
            u, v = sp.Matrix([1, q, -1]), sp.Matrix([q, -1, 2])
            matrices, target, value = {'u': _rows(u), 'v': _rows(v)}, 's', u.dot(v)
            prompt = '在标准欧氏内积下计算 s=uᵀv。提交点积数值，再根据它是否为零理解正交条件。'
        elif number == 2:
            task, title = 'projection_line', '投影到未归一化的直线方向'
            u, b = sp.Matrix([1, q + 1]), sp.Matrix([q + 2, 1])
            matrices, target = {'u': _rows(u), 'b': _rows(b)}, 'p'
            value = u * (u.dot(b) / u.dot(u))
            prompt = '求 b 在直线 span(u) 上的正交投影，提交两行一列的 p。方向 u 未必是单位向量，使用精确分数。'
        elif number == 3:
            task, title = 'projection_plane', '投影到由非正交列生成的平面'
            a, b = sp.Matrix([[1, q], [0, 1], [1, q + 1]]), sp.Matrix([q, 2, 0])
            matrices, target = {'A': _rows(a), 'b': _rows(b)}, 'p'
            value = a * (a.T * a).inv() * a.T * b
            prompt = '求 b 在 A 的列空间上的正交投影，提交三行一列的 p。A 的列线性无关，但不能假定它们彼此正交。'
        else:
            task, title = 'least_squares', '超定方程组的最小二乘解'
            a, b = sp.Matrix([[1, 0], [1, q], [1, q + 1]]), sp.Matrix([1, 2, 4])
            matrices, mode, target = {'A': _rows(a), 'b': _rows(b)}, 'least-squares', 'x'
            prompt = '求使 ‖Ax-b‖² 最小的 x，提交两行一列的列向量。A 列满秩；可先建立正规方程，使用精确分数。'
    elif concept == 'eigenvalues':
        mode, target = 'spectrum', 'L'
        if number == 1:
            task, title = 'spectrum_triangular', '上三角矩阵的特征值'
            a = sp.Matrix([[q, 3], [0, q + 2]])
        elif number == 2:
            task, title = 'spectrum_symmetric', '对称矩阵的两个特征值'
            a = sp.Matrix([[q + 2, 1], [1, q + 2]])
        elif number == 3:
            task, title = 'spectrum_repeated', '重根也要按重数写出'
            a = sp.Matrix([[q, 1, 0], [0, q, 0], [0, 0, q + 2]])
        else:
            task, title = 'characteristic_coefficients', '特征多项式的系数与符号'
            a = sp.Matrix([[q, 0, 6], [1, q, -11], [0, 1, q + 6]])
            mode, target = 'exact', 'c'
            value = sp.Matrix([a.charpoly().all_coeffs()])
        matrices = {'A': _rows(a)}
        prompt = (f'求 A 的全部实特征值，按代数重数列出 {a.rows} 个值，提交 L=[[各特征值]]。顺序不限，也可用列向量；重复根不能省略。'
                  if mode == 'spectrum' else '按 det(tI-A) 的约定求特征多项式。提交一行四列 c=[[t³系数,t²系数,t系数,常数项]]，按降幂排列。')
    elif concept == 'eigenvectors':
        mode, target = 'eigenvector', 'v'
        if number == 1:
            task, title = 'eigenvector_triangular', '由特征值求非零方向'
            a, eigenvalue = sp.Matrix([[q, 1], [0, q + 1]]), q + 1
        elif number == 2:
            task, title = 'eigenvector_symmetric', '对称变换中的共同伸缩方向'
            a, eigenvalue = sp.Matrix([[q + 1, 1], [1, q + 1]]), q + 2
        elif number == 3:
            task, title = 'eigenbasis_repeated', '重特征值的完整特征空间'
            change = sp.Matrix([[1, 0, 1], [0, 1, 1], [0, 0, 1]])
            a = change * sp.diag(q, q, q + 2) * change.inv()
            eigenvalue, mode, target = q, 'basis', 'B'
        else:
            task, title = 'eigenvector_defective', '重根不一定给出多个独立方向'
            a, eigenvalue = sp.Matrix([[q, 1], [0, q]]), q
        matrices, parameters = {'A': _rows(a)}, {'eigenvalue': eigenvalue}
        if mode == 'basis':
            parameters['space'] = 'eigenspace'
            prompt = f'求特征值 λ={eigenvalue} 对应特征空间的完整一组基，把基向量作为三行矩阵 B 的列。允许任何等价的基。'
        else:
            prompt = f'求 A 对应特征值 λ={eigenvalue} 的任意非零特征向量，提交两行一列的 v；非零倍数同样有效。'
        extra_latex = r'\lambda=' + str(eigenvalue)
    elif concept == 'diagonalization':
        mode, target = 'diagonalizer', 'P'
        if number == 1:
            task, title = 'diagonalize_distinct', '用不同特征方向组成可逆矩阵'
            a = sp.Matrix([[q, 2], [0, q + 2]])
        elif number == 2:
            task, title = 'diagonalize_symmetric', '对称矩阵的相似对角化'
            a = sp.Matrix([[q, 2], [2, q]])
        elif number == 3:
            task, title = 'diagonalize_repeated', '可对角化矩阵也可以有重根'
            change = sp.Matrix([[1, 0, 1], [0, 1, 1], [0, 0, 1]])
            a = change * sp.diag(q, q, q + 2) * change.inv()
        else:
            task, title = 'defective_dimension', '特征向量不足的三阶矩阵'
            a = sp.Matrix([[q, 1, 0], [0, q, 1], [0, 0, q]])
            mode, target = 'exact', 'd'
            parameters = {'eigenvalue': q}
            value = a.rows - (a - q * sp.eye(a.rows)).rank()
        matrices = {'A': _rows(a)}
        prompt = (f'求一个 {a.rows}×{a.rows} 可逆矩阵 P，使 P⁻¹AP 为对角矩阵。只提交 P；列顺序和各列的非零倍数不限，不要求正交归一化。'
                  if mode == 'diagonalizer' else f'A 唯一的特征值为 λ={q}，代数重数是 3。求其特征空间维数 d=dim ker(A-λI)，用它检查是否有足够的独立特征向量。')
        if mode == 'exact':
            extra_latex = r'\lambda=' + str(q)
    elif concept == 'quadratic-form':
        if number == 1:
            task, title = 'quadratic_matrix2', '交叉项对应两个对称位置'
            coefficients = [q + 1, 6, q + 3]
            matrices, target = {'C': [coefficients]}, 'S'
            value = sp.Matrix([[q + 1, 3], [3, q + 3]])
            prompt = '二次型的系数行 C 依次对应 x₁²、x₁x₂、x₂²。写成 Q(x)=xᵀSx，提交对称矩阵 S。注意交叉项系数应分配到两个位置。'
            extra_latex = rf'Q(x)={q + 1}x_1^2+6x_1x_2+{q + 3}x_2^2'
        elif number == 2:
            task, title = 'quadratic_matrix3', '三元二次型中的缺失交叉项'
            matrices, target = {'C': [[q, 2, 3, 4, 0, -2]]}, 'S'
            value = sp.Matrix([[q, 2, 0], [2, 2, -1], [0, -1, 3]])
            prompt = '系数行 C 依次对应 x₁²、x₂²、x₃²、x₁x₂、x₁x₃、x₂x₃。写成 Q(x)=xᵀSx，提交三阶实对称矩阵 S。'
            extra_latex = rf'Q(x)={q}x_1^2+2x_2^2+3x_3^2+4x_1x_2-2x_2x_3'
        elif number == 3:
            task, title = 'quadratic_congruence', '换元对应合同而非相似'
            a, p = sp.Matrix([[q + 1, 1], [1, 2]]), sp.Matrix([[1, -1], [0, 1]])
            matrices, target, value = {'A': _rows(a), 'P': _rows(p)}, 'B', p.T * a * p
            prompt = '二次型 Q(x)=xᵀAx，作可逆换元 x=Py。求 Q(Py)=yᵀBy 中的矩阵 B；这里使用 PᵀAP。'
        else:
            task, title = 'quadratic_value', '在给定方向上计算二次型'
            a, x = sp.Matrix([[q, 1, 0], [1, -1, 1], [0, 1, 2]]), sp.Matrix([1, q, -1])
            matrices, target, value = {'A': _rows(a), 'x': _rows(x)}, 's', (x.T * a * x)[0]
            prompt = '在给定列向量 x 上计算 Q(x)=xᵀAx，提交标量 s。保留交叉项的正负号。'
    elif concept == 'positive-definite':
        if number == 1:
            task, title = 'leading_minors', '正定判别需要全部顺序主子式'
            a = sp.Matrix([[q + 1, 1], [1, q + 2]])
            target, value = 'm', sp.Matrix([[a[0, 0], a.det()]])
            prompt = 'A 是实对称矩阵。按一阶、二阶顺序提交顺序主子式 m=[[Δ₁,Δ₂]]，用 Sylvester 判据检查正定性。'
        elif number == 2:
            task, title = 'inertia_semidefinite', '半正定与正定的边界'
            a = sp.Matrix([[q * q, q], [q, 1]])
            target, value = 'n', sp.Matrix([[1, 0, 1]])
            prompt = '求 A 的惯性计数，提交 n=[[正特征值个数,负特征值个数,零特征值个数]]，均按重数计。零特征值会影响是否严格正定。'
        elif number == 3:
            task, title = 'inertia_indefinite', '不定二次型包含两种符号'
            a = sp.Matrix([[q, 1], [1, -q]])
            target, value = 'n', sp.Matrix([[1, 1, 0]])
            prompt = '求实对称矩阵 A 的惯性计数，提交 n=[[正特征值个数,负特征值个数,零特征值个数]]，均按重数计。'
        else:
            task, title = 'positive_flag', '三阶矩阵不能只看前两阶主子式'
            change = sp.Matrix([[1, 1, 0], [0, 1, 1], [0, 0, 1]])
            a = change.T * sp.diag(q, q + 1, q - 2) * change
            target, value = 'p', sp.Integer(int(all(a[:k, :k].det() > 0 for k in range(1, 4))))
            prompt = '判断三阶实对称矩阵 A 是否正定：正定提交 p=1，否则提交 p=0。检查全部顺序主子式；非正定并不自动表示不定。'
        matrices = {'A': _rows(a)}
    else:
        raise ValueError('不支持的课程专题')

    check = {'mode': mode, 'target': target, 'task': task, 'matrices': deepcopy(matrices), 'parameters': parameters}
    if mode == 'exact':
        check['value'] = _notation(value)
        if isinstance(value, sp.MatrixBase):
            wrong = sp.zeros(*value.shape)
            if wrong == value:
                wrong[0, 0] = 1
        else:
            wrong = 2 if task == 'positive_flag' else (0 if value != 0 else 1)
    elif mode == 'spectrum':
        # An incomplete spectrum demonstrates why algebraic multiplicity matters.
        wrong = sp.Matrix([[0]])
    else:
        ambient = len(matrices['A'][0])
        wrong = sp.zeros(ambient, ambient if mode == 'diagonalizer' else 1)
    latex = r',\quad '.join(name + '=' + sp.latex(sp.Matrix(rows)) for name, rows in matrices.items())
    if extra_latex:
        latex += r',\quad ' + extra_latex
    result_format = ('列向量用 [[第一分量],[第二分量],...]' if mode in {'solution', 'nonzero-null', 'eigenvector', 'least-squares'}
                     else '矩阵用 [[第一行],[第二行],...]，标量可用整数或分数')
    return {
        'id': f'{concept}-{number:02d}', 'title': title, 'topic': TOPICS[concept]['title'],
        'concept_id': concept, 'chapter_id': TOPICS[concept]['chapter_id'], 'kind': 'course',
        'prompt': prompt + ' 所有向量与矩阵均在实数域。', 'latex': latex,
        'difficulty': '基础' if number <= 2 else '进阶', 'minutes': 6 if number == 1 else 8 if number == 2 else 10,
        'matrices': matrices, 'goal': target, 'sample_steps': [SAMPLE_PREFIX + target + ' = ' + _notation(wrong)],
        'input_help': f'最终写 {target} = 明确数值或矩阵。{result_format}。每行一步；可核对已知矩阵的数值等式。中文证明保留为待核对。样例是需要你修正的错误教学示例。',
        '_check': check,
    }


COURSE_EXERCISES: list[dict] = [_make_exercise(concept, number) for concept in NEW_TOPICS for number in range(1, 5)]


def public_exercise(exercise: dict) -> dict:
    """Allowlist instead of removing known secrets; future private fields stay private."""
    return {key: deepcopy(exercise[key]) for key in PUBLIC_FIELDS}


def _matches(expected, value):
    from .engine import equal, parse_value

    mode = expected['mode']
    if mode == 'exact':
        return bool(equal(parse_value(expected['value']), value))
    if not isinstance(value, sp.MatrixBase):
        return False
    a = sp.Matrix(expected['matrices']['A'])
    params = expected.get('parameters', {})
    if mode == 'spectrum':
        if value.shape not in {(1, a.rows), (a.rows, 1)}:
            return False
        return Counter(value) == Counter(a.eigenvals())
    if mode == 'diagonalizer':
        return value.shape == a.shape and value.det() != 0 and bool((value.inv() * a * value).is_diagonal())
    if mode == 'basis':
        space = params['space']
        if space == 'column':
            dimension, ambient = a.rank(), a.rows
            return (value.shape == (ambient, dimension) and value.rank() == dimension
                    and a.row_join(value).rank() == dimension)
        constraints = a if space == 'kernel' else a - params['eigenvalue'] * sp.eye(a.rows)
        dimension = constraints.cols - constraints.rank()
        return (value.shape == (constraints.cols, dimension) and value.rank() == dimension
                and constraints * value == sp.zeros(constraints.rows, dimension))
    if value.shape != (a.cols, 1):
        return False
    if mode == 'solution':
        return a * value == sp.Matrix(expected['matrices']['b'])
    if mode == 'least-squares':
        b = sp.Matrix(expected['matrices']['b'])
        return a.T * (a * value - b) == sp.zeros(a.cols, 1)
    if mode == 'nonzero-null':
        return value != sp.zeros(a.cols, 1) and a * value == sp.zeros(a.rows, 1)
    if mode == 'eigenvector':
        return value != sp.zeros(a.cols, 1) and a * value == params['eigenvalue'] * value
    return False


def check_course_answer(expected: dict, submitted: str) -> bool:
    """Grade one numeric result; optional labels must name this task's exact target."""
    from .engine import normalize, parse_value

    if not isinstance(submitted, str) or not submitted.strip() or len(submitted) > 800:
        return False
    try:
        expression = normalize(submitted)
        if '=' in expression:
            parts = expression.split('=')
            if len(parts) == 2 and parts[-1].strip() == expected['target']:
                parts.reverse()
            if len(parts) != 2 or parts[0].strip() != expected['target']:
                return False
            expression = parts[1]
        return bool(_matches(expected, parse_value(expression)))
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError, sp.matrices.exceptions.MatrixError):
        return False


def diagnose_course(exercise: dict, steps: list[str]) -> dict:
    """Check explicit target values and numeric checkpoints, not arbitrary proofs."""
    from .engine import equal, is_narration, normalize, parse_value, summarize, _mark_narration

    if (not isinstance(steps, list) or not 1 <= len(steps) <= 30
            or any(not isinstance(step, str) or not step.strip() or len(step) > 800 for step in steps)):
        raise ValueError('请填写 1–30 个非空步骤，每步不超过 800 字')
    check = exercise['_check']
    context = {name: sp.Matrix(rows) for name, rows in exercise['matrices'].items()}
    result, failed, reached_goal = [], False, False
    for index, raw in enumerate(steps):
        item = {'index': index, 'text': raw, 'status': 'uncertain', 'reason': '当前只核验题目指定目标和明确的数值等式。请按输入提示写出数值或矩阵；中文证明仍需人工核对。',
                'confidence': 0.35, 'channel': 'unverified', 'concept_id': exercise['concept_id']}
        if failed:
            item.update(status='dependent', confidence=0, reason='前面的步骤需要先修正，这一行暂不继续判定。')
            result.append(item)
            continue
        line = normalize(raw.removeprefix(SAMPLE_PREFIX))
        try:
            if '=' in line and not any(token in line for token in ('==', '!=', '>=', '<=')):
                expressions = [part.strip() for part in line.split('=')]
                if not 2 <= len(expressions) <= 6:
                    raise ValueError('请把等式拆成更小的步骤')
                if expressions[-1] == check['target'] and expressions[0] != check['target']:
                    expressions.reverse()
                is_target = expressions[0] == check['target']
                values = [parse_value(part, context) for part in expressions[1 if is_target else 0:]]
                valid = all(equal(left, right) for left, right in zip(values, values[1:]))
                if is_target:
                    valid = valid and _matches(check, values[-1])
                item.update(status='verified' if valid else 'incorrect', confidence=0.99, channel='symbolic',
                            reason=('已按题设核对数值等式与指定目标的数学条件。' if valid else _failure_reason(check) if is_target
                                    else '等式两侧按题目给定数据计算并不一致。请核对这一行的运算。'))
                if is_target and valid:
                    # Do not call a restatement such as d=det(A) a computed result.
                    explicit_result = False
                    for part in expressions[1:]:
                        try:
                            parse_value(part)
                            explicit_result = True
                        except ValueError:
                            pass
                    if explicit_result:
                        reached_goal = True
                        context[check['target']] = values[-1]
                failed = item['status'] == 'incorrect'
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError, sp.matrices.exceptions.MatrixError):
            pass
        if item['status'] == 'uncertain' and not failed and is_narration(raw):
            _mark_narration(item)
        result.append(item)
    return summarize(result, reached_goal, semantic={'enabled': False, 'state': 'disabled'})


def _failure_reason(check):
    return {
        'nonzero-null': '请同时检查列向量的维数、是否非零，以及代回后是否满足全部齐次方程。',
        'eigenvector': '特征向量必须是正确维数的非零列向量，并满足 Av=λv；请按题目指定的特征值代回。',
        'basis': '基必须具有正确维数、列数和线性无关性，并张成题目要求的整个空间；只给一个解或重复列不能代替完整的基。',
        'diagonalizer': '请检查 P 的阶数和可逆性，再核对 P⁻¹AP 的非对角位置是否全为零。',
        'solution': '请按未知数顺序提交列向量，并把它代入全部原方程；至少一个方程或维数条件未满足。',
        'least-squares': '最小二乘解需要满足 Aᵀ(Ax-b)=0，请检查列向量维数和正规方程。',
        'spectrum': '请检查特征值的数值及代数重数；顺序可以不同，但不能漏掉重复根或增加额外的值。',
    }.get(check['mode'], '这个数值或矩阵与题目要求的目标不一致。请检查运算、符号和题目规定的排列顺序。')


def build_variant(exercise: dict, seed: int | None = None) -> dict:
    """Regenerate the actual mathematical givens; q=1 is reserved for the source."""
    rng = random.Random(seed)
    number = int(exercise['id'].rsplit('-', 1)[1])
    generated = _make_exercise(exercise['concept_id'], number, q=rng.randint(2, 18))
    instruction = generated['prompt'] + f" 最终直接填写数值或矩阵，也可写 {generated['goal']} = 结果。"
    return {'exercise_id': exercise['id'], 'concept_id': exercise['concept_id'],
            'title': exercise['topic'] + ' · 独立检验', 'prompt': instruction + '\n' + generated['latex'],
            'instruction': instruction, 'latex': generated['latex'], 'answer': generated['_check'],
            'verified_by': 'sympy', 'kind': 'course'}


COURSE_HINTS = {
    'determinant-properties': [
        '先辨认题目涉及的是展开、行操作、整体倍乘还是矩阵乘积。它们影响行列式的方式不同。',
        '交换两行会变号，倍乘一行只引入一个倍数；整体乘常数则每一行都带入倍数。',
        '选最少计算的路线：沿零元素较多的行展开，或分别计算乘积中各矩阵的行列式；涉及逆时先确认非零。'],
    'linear-systems': [
        '方程个数与未知数个数不能单独决定是否有解。先比较系数矩阵与增广矩阵的约束。',
        '对增广矩阵做消元，留意形如左侧全零但右侧非零的行；相容时再区分主元和自由变量。',
        '题目要特解时可选定自由变量；要两个秩时分别数主元。最后把候选解代回每一个原方程。'],
    'homogeneous-systems': [
        '齐次方程总有零解，但本题若要求非零解或基础解系，就不能只写零向量。',
        '消元后用自由变量表示主元变量。解空间维数等于未知数个数减去矩阵的秩。',
        '求基础解系时依次给每个自由变量取单位方向，检查得到的列向量独立、齐全，并逐列代回齐次方程。'],
    'linear-combination': [
        '将生成向量按题目顺序排成列，组合系数就形成列向量；注意不要把生成向量排成行。',
        '求系数时建立 Ac=b；求组合结果时计算 Ac。生成向量多于空间维数时，系数可能不唯一。',
        '按分量列出方程并消元，保留自由变量。把求得的系数代回原向量组合，逐个分量核对。'],
    'linear-independence': [
        '线性无关的定义要求零向量只有全零系数表示；相关则需要一组不全为零的系数。',
        '把向量作为 A 的列，研究 Ac=0。方阵可以看行列式，一般矩阵可以比较秩与列数。',
        '若要求全部关系的一组基，用自由变量构造核空间基；不要把一组非平凡关系误当成全部关系。'],
    'basis-dimension': [
        '一组基需要同时满足线性无关与张成整个指定空间，维数是基中向量的个数。',
        '先分清要列空间、核空间还是有序基下的坐标。前两者要基向量，坐标问题要表示系数。',
        '列空间可从原矩阵的主元列取基，核空间由自由变量构造；换一组基后还要检查维数和张成空间。'],
    'orthogonality': [
        '标准内积是对应分量乘积的和。正交表示内积为零，投影还需要满足方向或空间约束。',
        '投到一个方向时要除以方向的长度平方；投到多列生成的空间时，先检查这些列是否正交。',
        '一般情形可解 AᵀAx=Aᵀb，再求 Ax 作为投影。核对残差与全部生成方向正交，区分系数与投影向量。'],
    'eigenvalues': [
        '特征值使 tI-A 不可逆。题目要全部特征值时，代数重数也是答案的一部分。',
        '上三角矩阵可从对角元素读取特征值；其他情况先建立 det(tI-A)，注意这里固定了多项式符号约定。',
        '展开后按降幂收集系数，或求出各根并保留重数。可以用特征值总和与迹、乘积与行列式作自查。'],
    'eigenvectors': [
        '特征向量是非零向量，零向量即使满足 Av=λv 也不能作为特征向量提交。',
        '将指定特征值代入，解 (A-λI)v=0。重根的特征空间维数需要单独计算。',
        '按自由变量构造非零向量；若要求整个特征空间的基，需要独立且齐全的列，再代回 Av=λv。'],
    'diagonalization': [
        '相似对角化需要足够多个线性无关的特征向量。特征值有重根时仍需检查特征空间维数。',
        '分别求各特征空间的基，再把特征向量作为 P 的列；相同特征值的独立方向可以合并使用。',
        '核对 P 可逆，并算 P⁻¹AP 的非对角元素。列的排序与非零缩放可以变化，但不能使用重复或零列。'],
    'quadratic-form': [
        '实二次型可以用对称矩阵表示。平方项来自对角位置，交叉项同时来自两个对称位置。',
        '将交叉项系数平分到对称元素；缺失项系数为零。换元 x=Py 时，左右因子分别是 Pᵀ 与 P。',
        '展开 xᵀSx 核对原系数。换元题按 PᵀAP 相乘；给定方向求值则按 xᵀAx 的顺序检查最终应为标量。'],
    'positive-definite': [
        '正定要求每个非零方向上的二次型都严格为正；允许零值的半正定与正定不同。',
        '对实对称矩阵，可以检查全部顺序主子式是否为正，或按重数统计正、负、零特征值。',
        '只看行列式或前几个主子式不够。核对惯性计数总和等于阶数，并将含零特征值与正负并存分开判断。'],
}


def get_course_hints(exercise: dict) -> list[str]:
    return list(COURSE_HINTS[exercise['concept_id']])
