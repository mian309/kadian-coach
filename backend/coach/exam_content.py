"""Original chapter revision material. Diagnostic keys stay on the server until submission."""
from copy import deepcopy

CARDS = {
    'determinant': {
        'title': '行列式', 'exercise_id': 'det-01',
        'summary': '先认阶数与结构，再决定展开还是用性质。结果是一个数。',
        'formula': r'\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc,\qquad \det(kA)=k^n\det(A)',
        'conditions': ['行列式只对方阵定义；ad−bc 是二阶公式。', 'det(kA)=kⁿdet(A) 中 A 是 n 阶方阵，k 乘的是整个矩阵。', '换两行变号；某行乘 k，行列式乘 k；一行加另一行的倍数，行列式不变。'],
        'pitfalls': ['副对角线乘积整体做减法，负数要带括号。', '三阶以上不能套用二阶的两条对角线。', 'det(A+B) 通常不等于 det(A)+det(B)。'],
        'recall': [
            {'question': '二阶单位矩阵整体乘 3，行列式变成多少？', 'answer': '9。两行都乘了 3，合计乘 3²；只把一行乘 3 才得到 3。'},
            {'question': '两行互换后再交换回来，行列式怎样变化？', 'answer': '两次变号，恢复原值；行相等时原行列式为 0，这条规则仍成立。'},
            {'question': '一行是另一行的 2 倍，为什么行列式为 0？', 'answer': '用倍加消元得到零行；倍加不改行列式，含零行的行列式为 0。'},
        ],
    },
    'matrix-product': {
        'title': '矩阵乘法', 'exercise_id': 'product-01',
        'summary': '先配内维，再定外形，最后逐项做行与列的点积。',
        'formula': r'A_{m\times n}B_{n\times p}=C_{m\times p},\qquad c_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}',
        'conditions': ['左矩阵列数等于右矩阵行数时，乘积才有定义。', 'AB 与 BA 可能形状不同；即使形状相同也通常不相等。', '结合律允许改变括号，不能改变因子的先后次序。'],
        'pitfalls': ['把对应位置直接相乘，算出的不是通常的矩阵乘积。', 'AB=0 不能直接推出 A=0 或 B=0。', '从 AX=AY 消去 A 需要额外条件，例如 A 可逆。'],
        'recall': [
            {'question': 'A 为 2×3、B 为 3×4，AB 和 BA 都有定义吗？', 'answer': 'AB 有定义且为 2×4；BA 的内维 4 和 2 不等，没有定义。'},
            {'question': '第一行是 (1,−2)，第二列是 (3,4)ᵀ，对应元素是多少？', 'answer': '1×3+(−2)×4=−5。点积要相乘后求和。'},
            {'question': '(AB)ᵀ 为什么写成 BᵀAᵀ？', 'answer': '转置互换行列，原来 A 的行与 B 的列配对，变成 Bᵀ 的行与 Aᵀ 的列配对，次序随之颠倒。'},
        ],
    },
    'row-operation': {
        'title': '初等行变换', 'exercise_id': 'row-01',
        'summary': '每次写清操作，整行一起算；解方程时右端也参与。',
        'formula': r'R_i\leftrightarrow R_j,\quad R_i\leftarrow kR_i\ (k\ne0),\quad R_i\leftarrow R_i+kR_j\ (i\ne j)',
        'conditions': ['倍乘的系数不能为 0，否则操作不可逆，会丢失信息。', '倍加使用变换前的来源行；一次操作后再做下一次。', '增广矩阵的常数列与系数列必须同步变换。'],
        'pitfalls': ['只改要消掉的元素，忘了这一行的其他元素。', '把两次同时写出的操作混用新行和旧行。', '行变换保秩，但并非每一种都保持行列式的值。'],
        'recall': [
            {'question': '(2,3 | 8) 减去 (1,1 | 3) 的 2 倍，得到什么？', 'answer': '(0,1 | 2)。右端也算 8−2×3，不能保留为 8。'},
            {'question': '为什么把一行乘 0 不属于初等行变换？', 'answer': '会把一整行的信息抹掉，不能通过合法逆操作恢复原方程。'},
            {'question': '消元过程中交换两行，解集会改变吗？', 'answer': '不会，只是交换两个方程的位置；若同时跟踪行列式，则要记录一次变号。'},
        ],
    },
    'invertibility': {
        'title': '可逆与使用前提', 'exercise_id': 'inverse-01',
        'summary': '每次写 A⁻¹ 前，先交代 A 是方阵且可逆的依据。',
        'formula': r'A\in\mathbb R^{n\times n}:\quad A\text{ 可逆}\iff\det(A)\ne0\iff\operatorname{rank}(A)=n',
        'conditions': ['这里讨论实数域上的 n 阶方阵，条件等价才成立。', 'A 对称只说明 Aᵀ=A，不能单独推出 A 可逆。', '若 A、B 均为同阶可逆方阵，(AB)⁻¹=B⁻¹A⁻¹。'],
        'pitfalls': ['未证明可逆就左右乘 A⁻¹，推理形成循环。', '把矩阵“除法”当作实数除法，忽略乘法顺序。', 'det(A)=0 说明不可逆，并不说明 A 必须是零矩阵。'],
        'recall': [
            {'question': '给出一个非零、对称、不可逆的二阶矩阵。', 'answer': 'diag(1,0) 即 [[1,0],[0,0]]。它对称且非零，但行列式为 0。'},
            {'question': 'AX=B 且 A 可逆，应当从哪边乘逆矩阵？', 'answer': '左乘 A⁻¹，得到 X=A⁻¹B；右乘通常不能消去左边的 A。'},
            {'question': '怎样检查一个候选逆矩阵 X？', 'answer': '核对维度并计算 AX 和 XA 是否为单位矩阵；对同阶方阵，一侧为单位矩阵即可推出互逆，核对两侧有助于检查手算。'},
        ],
    },
    'rank': {
        'title': '秩与方程组', 'exercise_id': 'rank-01',
        'summary': '先化为阶梯形数主元，再与未知数数量和增广列比较。',
        'formula': r'\operatorname{rank}(A)=\text{主元数},\quad Ax=b\text{ 有解}\iff r(A)=r([A\mid b])',
        'conditions': ['数非零行前，要先保证矩阵已化为行阶梯形。', '若方程组有解，自由变量个数为未知数个数 n 减去 r(A)。', '齐次方程组始终有零解，r(A)<n 时才有非零解。'],
        'pitfalls': ['原矩阵有两条非零行，不代表秩一定为 2。', '把 [0,0 | 1] 当成零行，漏掉 0=1 的矛盾。', '用方程个数代替未知数个数计算自由变量。'],
        'recall': [
            {'question': '[[1,2],[2,4]] 两行都非零，秩为什么是 1？', 'answer': '第二行是第一行的两倍；消元后只有一个主元、一条非零行。'},
            {'question': '三个未知数，系数秩和增广秩都是 2，有多少自由变量？', 'answer': '有解，且自由变量数是 3−2=1，因此有无穷多解。'},
            {'question': '阶梯形增广矩阵出现 [0,0,0 | −2] 说明什么？', 'answer': '出现 0=−2 的矛盾，增广秩大于系数秩，方程组无解。'},
        ],
    },
}


def q(id, concept, prompt, options, correct, explanation):
    return dict(id=id, concept_id=concept, prompt=prompt, options=options, correct=correct, explanation=explanation)


FORMS = {
    'A': [
        q('a1', 'determinant', 'A=[[3,1],[2,4]]，det(A) 等于多少？', ['14', '10', '−10', '5'], 1, '主对角线乘积减去副对角线乘积：3×4−1×2=10。'),
        q('a2', 'determinant', 'det(A)=−2，交换 A 的两行得到 B，det(B) 是多少？', ['−2', '0', '2', '4'], 2, '只交换两行，行列式变号，因此 det(B)=−det(A)=2。'),
        q('a3', 'matrix-product', 'A 为 2×3、B 为 3×4，AB 的形状是什么？', ['3×3', '4×2', '2×4', '没有定义'], 2, '内维 3 与 3 相等，可以相乘；结果保留外维 2×4。'),
        q('a4', 'matrix-product', 'A 的第 1 行是 (1,−2)，B 的第 2 列是 (3,4)ᵀ，(AB)₁₂ 是多少？', ['−5', '−8', '11', '5'], 0, '行列点积为 1×3+(−2)×4=−5，不是只乘对应的一个元素。'),
        q('a5', 'row-operation', '对 [[1,3],[2,7]] 做 R₂←R₂−2R₁，新的第 2 行是什么？', ['(0,7)', '(0,1)', '(2,1)', '(0,−1)'], 1, '第 2 行两个元素都参与：2−2×1=0，7−2×3=1。'),
        q('a6', 'row-operation', '下列哪一种不是合法的初等行变换？', ['交换两行', '一行乘 −2', '一行加上另一行的 3 倍', '一行乘 0'], 3, '倍乘系数必须非零；乘 0 会丢失整行信息，不能逆向恢复。'),
        q('a7', 'invertibility', '只知道 A 是二阶实对称矩阵，能否保证可逆？', ['一定可逆', '不能，diag(1,0) 就是反例', '一定不可逆', '只有零矩阵不可逆'], 1, 'diag(1,0) 对称但行列式为 0。对称与可逆是不同性质。'),
        q('a8', 'invertibility', 'A、B 均为同阶可逆方阵，(AB)⁻¹ 等于什么？', ['A⁻¹B⁻¹', 'AᵀBᵀ', 'B⁻¹A⁻¹', 'A+B'], 2, 'AB·B⁻¹A⁻¹=AIA⁻¹=I；次序颠倒才能逐对消去。'),
        q('a9', 'rank', '矩阵 [[1,2],[2,4]] 的秩是多少？', ['0', '1', '2', '4'], 1, '第二行减去第一行的 2 倍成为零行，只剩一个主元。'),
        q('a10', 'rank', '某方程组消元后出现增广行 [0,0 | 1]，可以判断什么？', ['唯一解', '无穷多解', '无法判断', '无解'], 3, '这一行表示 0=1，出现矛盾，所以原方程组无解。'),
    ],
    'B': [
        q('b1', 'determinant', 'A=[[2,−1],[3,2]]，det(A) 等于多少？', ['1', '7', '−7', '5'], 1, '2×2−(−1)×3=4+3=7；注意减去一个负数。'),
        q('b2', 'determinant', 'A 是三阶方阵且 det(A)=3，det(2A) 是多少？', ['6', '12', '18', '24'], 3, '整个三阶矩阵乘 2，三行各贡献因子 2：2³×3=24。'),
        q('b3', 'matrix-product', 'A 为 2×3、B 为 3×2，AB 和 BA 的形状分别是什么？', ['2×2 和 3×3', '3×3 和 2×2', '都是 2×2', 'BA 没有定义'], 0, '两种顺序的内维都匹配，但外维不同：AB 为 2×2，BA 为 3×3。'),
        q('b4', 'matrix-product', 'A=diag(1,0)，B=diag(0,1)。哪项正确？', ['AB=I', 'AB=0，所以 A=0', 'AB=0，且 A、B 都不为零', 'AB 没有定义'], 2, '直接相乘得到零矩阵。这是非零矩阵的乘积也可能为零的反例。'),
        q('b5', 'row-operation', '增广矩阵两行为 (1,1 | 3)、(2,3 | 8)，做 R₂←R₂−2R₁ 后第 2 行是？', ['(0,1 | 8)', '(0,1 | 2)', '(0,1 | 5)', '(0,0 | 2)'], 1, '系数和常数同时变换：2−2=0，3−2=1，8−6=2。'),
        q('b6', 'row-operation', '对方阵做哪项操作一定保持行列式原值？', ['交换两行', '一行乘 2', '一行加上另一行的 2 倍', '整矩阵乘 −1'], 2, '不同两行之间的倍加保持行列式。交换变号、倍乘缩放；整矩阵乘 −1 还与阶数有关。'),
        q('b7', 'invertibility', 'A=[[2,1],[0,0]]，下列判断哪项正确？', ['上三角矩阵一定可逆', '不可逆，因为 det(A)=0', '可逆，因为有非零元素', '可逆，因为 A 非对称'], 1, '三角矩阵的行列式是对角线乘积 2×0=0，因此不可逆。'),
        q('b8', 'invertibility', 'AX=B，A 是可逆方阵。如何正确求 X？', ['X=BA⁻¹', 'X=A⁻¹B', 'X=AB', 'X=B−A'], 1, '在两边左乘 A⁻¹，A⁻¹AX=X=A⁻¹B；乘在右边不能直接消掉 A。'),
        q('b9', 'rank', '齐次方程组有 3 个未知数，系数矩阵秩为 2，有多少自由变量？', ['0', '1', '2', '3'], 1, '齐次方程组一定有解，自由变量数 n−r(A)=3−2=1。'),
        q('b10', 'rank', 'A 是 2×3 矩阵，以下哪个数不可能是 rank(A)？', ['0', '1', '2', '3'], 3, '秩不超过行数与列数的较小者，即 min(2,3)=2。'),
    ],
}


def public_questions(form):
    return [{key: deepcopy(value) for key, value in item.items() if key in {'id', 'concept_id', 'prompt', 'options'}} for item in FORMS[form]]


def grade(form, answers):
    items, concepts = [], []
    for question in FORMS[form]:
        answer = answers[question['id']]
        correct = answer['choice'] == question['correct']
        signal = ('secure_correct' if answer['confidence'] == 'sure' else 'fragile_correct') if correct else ('confident_error' if answer['confidence'] == 'sure' else 'needs_review')
        items.append({**deepcopy(question), **answer, 'is_correct': correct, 'signal': signal})
    for key, card in CARDS.items():
        rows = [item for item in items if item['concept_id'] == key]
        priority = sum({'confident_error': 4, 'needs_review': 3, 'fragile_correct': 2, 'secure_correct': 0}[item['signal']] for item in rows)
        reason = '先核对使用条件：有把握的答案也出现错误。' if any(i['signal'] == 'confident_error' for i in rows) else '先补错题涉及的概念，再独立写一遍。' if any(not i['is_correct'] for i in rows) else '答案正确但把握不足，换一道题验证。' if priority else '本次两题正确且有把握，继续检验独立推导。'
        concepts.append({'id': key, 'title': card['title'], 'correct': sum(i['is_correct'] for i in rows), 'total': len(rows), 'priority': priority, 'reason': reason})
    return {'correct': sum(i['is_correct'] for i in items), 'total': len(items), 'items': items, 'concepts': concepts}
