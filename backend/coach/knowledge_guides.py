"""Condition-aware concept notes and counterexamples for the existing chapter."""

GUIDES = {
    'determinant': {
        'intuition': '把二阶矩阵看成对平面的线性变换：行列式的绝对值描述面积放大多少倍，符号描述方向是否翻转。算出一个数之后，还要解释这个数意味着什么。',
        'application': '例如将平面图形沿一个方向拉长 2 倍、另一个方向拉长 3 倍，面积变成 6 倍；若图形被压到一条直线上，面积变为零。',
        'notation': [{'symbol': r'\det(A)', 'meaning': '矩阵 A 的行列式，是一个数。'}, {'symbol': r'a_{ij}', 'meaning': '第 i 行、第 j 列的元素；先行后列。'}, {'symbol': r'|\det(A)|', 'meaning': '行列式的绝对值；在二维实数情形对应面积倍率。'}],
        'rules': [
            {'title': '先检查是不是方阵', 'condition': '普通行列式只对方阵定义。', 'formula': r'A\in\mathbb{R}^{n\times n}', 'explanation': '2×3 矩阵不能计算这里的 det(A)，但仍然可以计算秩。不要把“没有定义”写成“等于零”。'},
            {'title': '二阶展开只用在二阶', 'condition': 'A 恰好有两行、两列。', 'formula': r'\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc', 'explanation': '先完成两个乘积，再相减；三阶及更高阶不能直接照搬这两个乘积。'},
            {'title': '零与非零，比正负更关键', 'condition': 'A 是 n 阶方阵。', 'formula': r'\det(A)\ne0\iff A\text{ 可逆}', 'explanation': '负数也属于非零。判断能否求逆看是否为零，判断二维面积倍率才取绝对值。'},
        ],
        'counterexample': {'claim': '“行列式小于零，矩阵就不可逆。”', 'prompt': '试试一次左右翻转。矩阵的两个对角元素是 −1 和 1。', 'given': r'A=\begin{pmatrix}-1&0\\0&1\end{pmatrix}', 'result': r'\det(A)=-1,\qquad A^2=I', 'explanation': '行列式为负，却有 A⁻¹=A。翻转没有丢失信息，因此可以还原。正确条件是行列式非零。', 'matrices': {'A': [[-1, 0], [0, 1]]}, 'checks': ['det(A)=-1', 'A*A=[[1,0],[0,1]]']},
        'method': ['确认是方阵，并辨认是否属于二阶。', '把元素按位置代入；负数带括号，保留两个乘积之间的减号。', '回到题意：求数值、判可逆，还是解释面积倍率？不要混用结论。'],
        'connections': [{'id': 'invertibility', 'reason': '行列式非零，为什么就能还原？'}, {'id': 'rank', 'reason': '行列式为零时，独立信息少了多少？'}],
    },
    'matrix-product': {
        'intuition': '矩阵乘法把一组输入重新组合成输出。作用于列向量时，AB 表示先做 B 对应的变换，再做 A 对应的变换；这也解释了为什么换顺序可能改变结果。',
        'application': '把一列商品数量乘上价格行向量，可以求总价；多个订单放在不同列中，就能一次计算多个订单的总价。维数记录了哪些数据在配对。',
        'notation': [{'symbol': r'A_{m\times n}B_{n\times p}', 'meaning': '内侧维数 n 必须相同，结果有 m 行 p 列。'}, {'symbol': r'c_{ij}', 'meaning': '乘积 C=AB 的第 i 行、第 j 列元素。'}, {'symbol': r'\sum_{k=1}^{n}a_{ik}b_{kj}', 'meaning': '让 k 从 1 数到 n，把每一对乘积加起来。'}],
        'rules': [
            {'title': '先定形状，再填元素', 'condition': 'A 为 m×n，B 为 n×p。', 'formula': r'C=AB\in\mathbb{R}^{m\times p}', 'explanation': '只有内侧维数相同才可以相乘。不要用两个矩阵的元素个数判断。'},
            {'title': '行与列配对求和', 'condition': '第 i 行和第 j 列都来自合法的乘积位置。', 'formula': r'c_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}', 'explanation': 'i 选左矩阵的行，j 选右矩阵的列，k 沿这行、这列逐项配对。'},
            {'title': '保留乘法顺序', 'condition': '等式两侧涉及的乘积都必须有定义。', 'formula': r'(AB)C=A(BC)', 'explanation': '可以改变括号，但不能随意交换 A、B、C 的先后顺序。即使 AB 与 BA 都有定义，也不一定相等。'},
        ],
        'counterexample': {'claim': '“AB 是零矩阵，所以 A、B 中至少一个是零矩阵。”', 'prompt': '一个保留第一项、另一个保留第二项，连续操作会发生什么？', 'given': r'A=\begin{pmatrix}1&0\\0&0\end{pmatrix},\quad B=\begin{pmatrix}0&0\\0&1\end{pmatrix}', 'result': r'AB=\begin{pmatrix}0&0\\0&0\end{pmatrix},\quad A\ne0,\ B\ne0', 'explanation': '两个矩阵都非零，但乘积为零。数的“零积性质”不能直接照搬到矩阵；约去一个矩阵也需要额外条件。', 'matrices': {'A': [[1, 0], [0, 0]], 'B': [[0, 0], [0, 1]]}, 'checks': ['AB=[[0,0],[0,0]]']},
        'method': ['写出左右矩阵的形状，检查内侧维数。', '画出结果矩阵的空位置，每次只选一行、一列计算。', '检查结果形状和元素位置；不要把 AB 改成 BA，也不要擅自约去矩阵。'],
        'connections': [{'id': 'invertibility', 'reason': '什么时候可以在矩阵等式两边“约掉 A”？'}, {'id': 'row-operation', 'reason': '消元时怎样保留整行的运算结构？'}],
    },
    'row-operation': {
        'intuition': '初等行变换是在重新组织同一组线性关系。它保留秩，却通常会改变矩阵本身；不同变换对行列式的影响也不同。',
        'application': '解线性方程组时，把系数与等号右侧一起放入增广矩阵。对整行做合法变换，能消去未知量并保持方程组的解集。',
        'notation': [{'symbol': r'R_i', 'meaning': '第 i 行；整行包含的每一列都要处理。'}, {'symbol': r'R_i\leftarrow R_i+kR_j', 'meaning': '更新第 i 行，第 j 行作为来源保持不变，i≠j。'}, {'symbol': r'A\sim B', 'meaning': '在本节中表示行等价，并不表示 A=B。'}],
        'rules': [
            {'title': '交换两行', 'condition': '交换两个不同的行；行列式结论要求 A 是方阵。', 'formula': r'R_i\leftrightarrow R_j,\quad\det(A_{\rm new})=-\det(A)', 'explanation': '秩不变，行列式变号。交换两次回到原矩阵。'},
            {'title': '用非零数乘一行', 'condition': '倍数 k≠0；这里是乘一行，不是乘整个矩阵。', 'formula': r'R_i\leftarrow kR_i,\quad\det(A_{\rm new})=k\det(A)', 'explanation': '秩不变；方阵行列式变为原来的 k 倍。k=0 可能丢失信息，不属于初等行变换。'},
            {'title': '一行加另一行的倍数', 'condition': 'i≠j，只更新目标行；行列式结论要求方阵。', 'formula': r'R_i\leftarrow R_i+kR_j,\quad\det(A_{\rm new})=\det(A)', 'explanation': '秩和行列式都不变。来源行保留，目标行的每一列都执行相同规则。'},
        ],
        'counterexample': {'claim': '“行变换前后秩相同，所以两个矩阵相等。”', 'prompt': '第二行减去第一行的 3 倍，看看元素是否保持原样。', 'given': r'A=\begin{pmatrix}1&2\\3&7\end{pmatrix}\longrightarrow B=\begin{pmatrix}1&2\\0&1\end{pmatrix}', 'result': r'\operatorname{rank}(A)=\operatorname{rank}(B)=2,\quad A\ne B', 'explanation': '秩相同只是某个性质相同；矩阵相等要求形状相同、每个对应元素都相等。行等价比相等宽松。', 'matrices': {'A': [[1, 2], [3, 7]], 'B': [[1, 2], [0, 1]]}, 'checks': ['rank(A)=rank(B)=2']},
        'method': ['写清目标行、来源行和倍数，检查倍乘时系数非零。', '目标行逐列计算，来源行与其他行照抄；增广矩阵包含等号右侧那一列。', '判断你保留的是什么：秩总是保留，行列式按变换类型处理，元素通常会变。'],
        'connections': [{'id': 'rank', 'reason': '化到什么形状，才能直接数非零行？'}, {'id': 'determinant', 'reason': '消元后如何跟踪行列式的变化？'}],
    },
    'invertibility': {
        'intuition': '可逆意味着变换没有把不同输入混成同一个输出，因而可以唯一还原。对 n 阶方阵，“可逆、行列式非零、秩为 n”是在描述同一件事。',
        'application': '对方程组 Ax=b，如果 A 可逆，每个 b 都有唯一解。实际计算常用消元；理解逆矩阵主要帮助判断解的存在性和唯一性。',
        'notation': [{'symbol': r'A^{-1}', 'meaning': 'A 的逆矩阵，不是把每个元素取倒数。'}, {'symbol': r'I_n', 'meaning': 'n 阶单位矩阵：主对角线为 1，其余为 0。'}, {'symbol': r'AA^{-1}=A^{-1}A=I_n', 'meaning': '互相还原；两种相乘顺序都得到单位矩阵。'}],
        'rules': [
            {'title': '三个等价条件', 'condition': 'A 是 n 阶方阵，不能直接套到长方形矩阵。', 'formula': r'A\text{ 可逆}\iff\det(A)\ne0\iff\operatorname{rank}(A)=n', 'explanation': '“满秩”必须结合形状理解；长方形矩阵满秩，不代表存在这里讨论的双侧逆矩阵。'},
            {'title': '乘积求逆，要反过来还原', 'condition': 'A、B 是同阶可逆方阵。', 'formula': r'(AB)^{-1}=B^{-1}A^{-1}', 'explanation': '右侧先还原 A，再还原 B。不能把右侧写成 A⁻¹B⁻¹。'},
            {'title': '从正确的一侧乘逆矩阵', 'condition': 'A 可逆，AX=B 的维数相容。', 'formula': r'AX=B\ \Longrightarrow\ X=A^{-1}B', 'explanation': '这里在等式两边左乘 A⁻¹。如果原式是 XA=B，则应右乘，得到 X=BA⁻¹。'},
        ],
        'counterexample': {'claim': '“两个矩阵都可逆，它们的和也一定可逆。”', 'prompt': '一个变换什么都不改，另一个把两个坐标同时取反。', 'given': r'A=I_2,\quad B=-I_2', 'result': r'\det(A)=\det(B)=1,\quad A+B=0', 'explanation': 'A、B 都可逆，但和是零矩阵，不可逆。可逆矩阵的乘积可逆，不代表和也可逆。', 'matrices': {'A': [[1, 0], [0, 1]], 'B': [[-1, 0], [0, -1]]}, 'checks': ['det(A)=det(B)=1', 'A+B=[[0,0],[0,0]]']},
        'method': ['先检查方阵条件，再由行列式或秩判断可逆。', '需要求逆时使用适用的方法；不能对每个元素分别取倒数。', '把候选逆矩阵乘回去核对单位矩阵；解矩阵方程时核对左乘、右乘顺序。'],
        'connections': [{'id': 'determinant', 'reason': '用二阶行列式快速检查是否可逆。'}, {'id': 'rank', 'reason': '怎样从独立信息的数量判断可逆？'}],
    },
    'rank': {
        'intuition': '秩数的是线性独立的行或列最多能选出多少条。它统计的是独立信息，不是非零元素的数量，也不是任意原矩阵的非零行数。',
        'application': '几条方程看起来很多，但其中一条可能由其他方程相加得到。秩帮助发现这些重复约束；判断方程组是否有解还需比较系数矩阵与增广矩阵。',
        'notation': [{'symbol': r'r(A)=\operatorname{rank}(A)', 'meaning': '两种常见写法，都表示矩阵 A 的秩。'}, {'symbol': r'\min(m,n)', 'meaning': '行数 m 与列数 n 中较小的那个。'}, {'symbol': r'\text{主元}', 'meaning': '阶梯形中每条非零行最左边的非零元素；它所在的位置称为主元位置。'}],
        'rules': [
            {'title': '先看上界', 'condition': 'A 是 m×n 矩阵，方阵和长方形矩阵都适用。', 'formula': r'0\le\operatorname{rank}(A)\le\min(m,n)', 'explanation': '2×3 矩阵的秩不可能为 3；达到 min(m,n) 这个上界称为满秩。秩为 0 当且仅当 A 是零矩阵。'},
            {'title': '化成阶梯形再数行', 'condition': '只使用合法的初等行变换；数行时已经得到阶梯形。', 'formula': r'A\sim E\ \Longrightarrow\ \operatorname{rank}(A)=\operatorname{rank}(E)', 'explanation': '阶梯形的零行在下方，各非零行的首个非零位置逐行右移。此时非零行数就是秩，不必继续化成最简阶梯形。'},
            {'title': '两两不成倍数，还不够', 'condition': '三行及以上，需要检查整体线性组合关系。', 'formula': r'R_3=R_1+R_2\ \Longrightarrow\ R_1,R_2,R_3\text{ 线性相关}', 'explanation': '某一行能由其他行组合出来，就不是一份新的独立信息。仅比较任意两行是否成比例会漏掉这种情形。'},
        ],
        'counterexample': {'claim': '“三行都非零，而且两两不成倍数，所以秩为 3。”', 'prompt': '第三行能不能由前两行相加得到？', 'given': r'A=\begin{pmatrix}1&0&1\\0&1&1\\1&1&2\end{pmatrix}', 'result': r'R_3=R_1+R_2,\quad\operatorname{rank}(A)=2', 'explanation': '第三行减去第一行，再减去第二行，就成为零行；前两行独立，因此秩为 2。这个三阶反例用于概念理解，不是新增自动核验题。', 'matrices': {'A': [[1, 0, 1], [0, 1, 1], [1, 1, 2]]}, 'checks': ['rank(A)=2']},
        'method': ['先确定形状，给秩设定 0 到 min(m,n) 的合理范围。', '用初等行变换得到阶梯形，留意“一行由多行相加得到”的关系。', '数阶梯形的非零行，并核对上界；若为方阵，再联系可逆性与行列式。'],
        'connections': [{'id': 'row-operation', 'reason': '哪些操作能在消元时保持秩？'}, {'id': 'invertibility', 'reason': '方阵满秩意味着什么？'}],
    },
}
