"""Original teaching cards and bounded, hand-checked chapter exercises."""
from copy import deepcopy

KNOWLEDGE = {
    'determinant': {'id': 'determinant', 'title': '二阶行列式的展开', 'section': '1.1', 'keywords': ['行列式', 'determinant'], 'formula': r'\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc', 'body': '二阶行列式是主对角线乘积减去副对角线乘积。先核对两个乘积的元素位置，再核对减号与数值计算。行列式的结果是一个数。', 'source': '项目自编知识卡', 'related': ['row-operation', 'invertibility']},
    'matrix-product': {'id': 'matrix-product', 'title': '矩阵乘法的行与列', 'section': '1.2', 'keywords': ['矩阵乘法', '乘积'], 'formula': r'(AB)_{ij}=\sum_k a_{ik}b_{kj}', 'body': '乘积第 i 行、第 j 列的元素来自左矩阵第 i 行与右矩阵第 j 列。相乘的顺序影响计算，通常不能交换。两个具体矩阵是否可交换，需要分别检查。', 'source': '项目自编知识卡', 'related': ['invertibility']},
    'row-operation': {'id': 'row-operation', 'title': '初等行变换逐项核对', 'section': '1.3', 'keywords': ['初等行变换', '初等变换', '消元'], 'formula': r'R_i\leftarrow R_i+kR_j\quad(i\ne j)', 'body': '用另一行的倍数加到某行时，目标行的每一个元素都要参加同一个运算，其他行保持不变。用某行的非零倍数替换该行、交换两行也属于初等行变换。', 'source': '项目自编知识卡', 'related': ['determinant', 'rank']},
    'invertibility': {'id': 'invertibility', 'title': '使用逆矩阵之前的条件', 'section': '1.4', 'keywords': ['可逆', '逆矩阵', '对称矩阵'], 'formula': r'A^{-1}\text{ 存在}\iff\det(A)\ne0', 'body': '对称矩阵满足转置后仍为自身；可逆矩阵存在一个矩阵 B，使 AB 与 BA 都为单位矩阵。对方阵，可用行列式非零判断逆矩阵是否存在。先区分题设给出的性质与需要证明的条件。', 'source': '项目自编知识卡', 'related': ['determinant', 'matrix-product']},
    'rank': {'id': 'rank', 'title': '阶梯形与矩阵的秩', 'section': '1.5', 'keywords': ['矩阵的秩', '非零行', '阶梯形'], 'formula': r'\operatorname{rank}(A)=\text{阶梯形矩阵的非零行数}', 'body': '初等行变换不改变矩阵的秩。先得到阶梯形，再统计非零行。直接统计原矩阵非零行的数量，通常不能作为秩的结论。', 'source': '项目自编知识卡', 'related': ['row-operation']},
}

EXERCISES = [
    {'id': 'det-01', 'title': '核对一次行列式展开', 'topic': '二阶行列式', 'concept_id': 'determinant', 'kind': 'det', 'prompt': '求矩阵 A 的行列式。请保留展开与计算过程。', 'latex': r'A=\begin{pmatrix}2&3\\1&4\end{pmatrix}', 'matrices': {'A': [[2, 3], [1, 4]]}, 'goal': 'det(A)', 'difficulty': '基础', 'minutes': 5, 'sample_steps': ['det(A) = 2*4 - 3*1', 'det(A) = 11'], 'input_help': '例如 det(A) = 2*4 - 3*1，每行写一步。'},
    {'id': 'det-02', 'title': '遇到负数，先检查符号', 'topic': '二阶行列式', 'concept_id': 'determinant', 'kind': 'det', 'prompt': '计算 A 的行列式，特别注意负数参与乘法和减法的位置。', 'latex': r'A=\begin{pmatrix}3&-2\\4&1\end{pmatrix}', 'matrices': {'A': [[3, -2], [4, 1]]}, 'goal': 'det(A)', 'difficulty': '基础', 'minutes': 5, 'sample_steps': ['det(A) = 3*1 + (-2)*4'], 'input_help': '用 * 表示乘法，负数可以加括号。'},
    {'id': 'product-01', 'title': '矩阵乘法可以交换吗', 'topic': '矩阵乘法', 'concept_id': 'matrix-product', 'kind': 'product', 'prompt': '计算 AB。核对每个元素的来源，注意矩阵相乘的顺序。', 'latex': r'A=\begin{pmatrix}1&2\\0&1\end{pmatrix},\quad B=\begin{pmatrix}2&0\\1&3\end{pmatrix}', 'matrices': {'A': [[1, 2], [0, 1]], 'B': [[2, 0], [1, 3]]}, 'goal': 'A*B', 'difficulty': '基础', 'minutes': 8, 'sample_steps': ['AB = BA', 'AB = [[2,4],[1,5]]'], 'input_help': '矩阵写成 [[第一行],[第二行]]，例如 AB = [[1,2],[3,4]]。'},
    {'id': 'row-01', 'title': '消元时，每个元素都参与', 'topic': '初等行变换', 'concept_id': 'row-operation', 'kind': 'row', 'prompt': '对 A 执行 R₂ ← R₂ − 2R₁，写出变换后的矩阵。', 'latex': r'A=\begin{pmatrix}1&2\\2&5\end{pmatrix}', 'matrices': {'A': [[1, 2], [2, 5]]}, 'goal': 'A', 'factor': -2, 'difficulty': '基础', 'minutes': 6, 'sample_steps': ['R2 <- R2 - 2*R1', 'A = [[1,2],[0,2]]'], 'input_help': '先写 R2 <- R2 - 2*R1，再写 A = [[...],[...]]。'},
    {'id': 'inverse-01', 'title': '对称，能直接推出可逆吗', 'topic': '逆矩阵的前提', 'concept_id': 'invertibility', 'kind': 'assumption', 'prompt': '已知 A 是二阶实对称矩阵。仅凭这个条件，能否推出 A 可逆？核对推理中的前提。', 'latex': r'A^{T}=A', 'matrices': {}, 'goal': '不能推出可逆', 'difficulty': '概念', 'minutes': 5, 'sample_steps': ['A 是对称矩阵', '所以 A 可逆', '两边左乘 A^-1'], 'input_help': '允许中文叙述。写清每一步使用了什么条件。'},
    {'id': 'rank-01', 'title': '非零行与秩不是一回事', 'topic': '矩阵的秩', 'concept_id': 'rank', 'kind': 'rank', 'prompt': '求矩阵 A 的秩，先检查两行之间的关系。', 'latex': r'A=\begin{pmatrix}1&2\\2&4\end{pmatrix}', 'matrices': {'A': [[1, 2], [2, 4]]}, 'goal': 'rank(A)', 'difficulty': '基础', 'minutes': 6, 'sample_steps': ['rank(A) = 2'], 'input_help': '可以写 rank(A) = ...，中文说明会保留为待核对步骤。'},
]


def get_exercise(exercise_id: str) -> dict:
    for exercise in EXERCISES:
        if exercise['id'] == exercise_id:
            return deepcopy(exercise)
    raise ValueError('未找到这道练习')


def list_exercises() -> list[dict]:
    return [deepcopy(x) for x in EXERCISES]
