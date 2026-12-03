"""Original, public explanations connecting the six linear-algebra chapters.

This module contains fixed teaching content only: no learner records, grading,
or persistence.  Further-reading links point to the relevant official textbook
sections; the scenarios, numerical data, questions, and explanations are ours.
All examples use real scalars unless a complex eigenvalue is explicitly stated.
"""


MISCONCEPTIONS = {
    "determinant": {
        "claim": "行列式等于零，原矩阵里就一定有一整行零。",
        "missing_condition": "有零行能推出行列式为零；反向判断必须先考察行之间是否相关，不能要求相关性已经写成零行。",
        "counterexample": "矩阵 [[2,3],[4,6]] 没有零行，但第二行是第一行的 2 倍，行列式为 0，秩为 1。",
        "correction": "行列式为零表示方阵丢失了独立方向。消元后可以出现零行，原矩阵却可能每个元素都非零。先做乘积相减，再找相关关系。",
        "question": "一个二阶矩阵的行列式为零，它的秩一定为零吗？",
        "answer": "不一定；秩可以为 0 或 1。只有所有元素都为零时，秩才为 0。",
    },
    "determinant-properties": {
        "claim": "行列式具有线性，所以 det(A+B)=det(A)+det(B)。",
        "missing_condition": "行列式是在其余行固定时，对单独一行具有线性；同时改变多行，会出现混合项。列也一样。",
        "counterexample": "取 A=[[1,0],[0,2]]、B=[[2,0],[0,1]]，则 det(A+B)=9，而 det(A)+det(B)=4。",
        "correction": "把整矩阵相加与把某一行拆开区分开。对 n 阶方阵，整矩阵乘 k 会使每一行都乘 k，因此 det(kA)=kⁿdet(A)。",
        "question": "三阶方阵 A 的行列式为 5，整个矩阵乘 2 后行列式是多少？",
        "answer": "结果为 2³×5=40；三行各贡献一个因子 2。",
    },
    "matrix-product": {
        "claim": "两个矩阵相乘为零，至少有一个矩阵是零矩阵。",
        "missing_condition": "矩阵不能照搬实数的零乘积法则。只有增加可逆性或适当的单射条件，才可以消去一个因子。",
        "counterexample": "A=[[1,1],[0,0]] 与 B=[[1,0],[-1,0]] 都不是零矩阵，却有 AB=0；B 的每一列都被 A 映到零向量。",
        "correction": "把 AB 看成 A 逐列作用于 B。即使 A 非零，它也可能有非零的零空间；非零只说明某个方向有作用。",
        "question": "若 A 是可逆方阵，且维数匹配的 AB=0，这时能否推出 B=0？",
        "answer": "可以；在等式左边乘 A⁻¹ 得到 B=0。关键条件是可逆，不是仅仅非零。",
    },
    "row-operation": {
        "claim": "解 Ax=b 时，只对系数矩阵做初等行变换，右端 b 不动，解也不会改变。",
        "missing_condition": "初等行变换作用于整条方程，必须同时作用于系数和右端；等价系统应当是 EAx=Eb，且 E 可逆。",
        "counterexample": "A=[[1,1],[1,-1]]、b=(3,1)ᵀ 的解为 (2,1)ᵀ。做 R₂←R₂-R₁ 却保留原右端，会误得 (7/2,-1/2)ᵀ；正确的新右端是 (3,-2)ᵀ。",
        "correction": "把右端写进增广矩阵，每次覆盖整行。核对时将求出的解代回原方程，能发现只改系数造成的换题。",
        "question": "把某行乘以参数 t，是否对所有实数 t 都是合法的初等行变换？",
        "answer": "不是；必须有 t≠0。乘零会抹去一条约束，不能保证保留原解集。",
    },
    "invertibility": {
        "claim": "只要找到 LA=I，L 就一定是 A 的两侧逆矩阵。",
        "missing_condition": "从单侧逆推出两侧逆，需要 A、L 是同阶方阵。矩形矩阵的左逆和右逆不能混用。",
        "counterexample": "A=[[1,0],[0,1],[1,1]]、L=[[1,0,0],[0,1,0]] 满足 LA=I₂；但 AL=[[1,0,0],[0,1,0],[1,1,0]]，所以 AL≠I₃。",
        "correction": "先写出矩阵的尺寸，再问映射是单射还是满射。这里 A 能从输出恢复输入，却不能产生任意三维输出；L 是左逆。",
        "question": "若 A、B 都是同阶方阵，已知 AB=I，还需单独假设 BA=I 吗？",
        "answer": "不需要；AB 满秩迫使 A、B 都满秩，因此可逆，B=A⁻¹，进而 BA=I。",
    },
    "rank": {
        "claim": "乘积的秩总等于两个因子秩的较小值。",
        "missing_condition": "对尺寸匹配的 A、B，一般只有 r(AB)≤min(r(A),r(B))；若前一映射把后一映射的像压进零空间，秩会继续下降。",
        "counterexample": "A=[[1,0],[0,0]]、B=[[0,0],[0,1]] 的秩都为 1，但 AB 是零矩阵，r(AB)=0。",
        "correction": "除了数独立方向，还要看这些方向经过下一步后是否消失。与尺寸匹配的可逆矩阵相乘才保证秩不变。",
        "question": "P、Q 是尺寸匹配的可逆方阵时，r(PAQ) 与 r(A) 有什么关系？",
        "answer": "两者相等。可逆的输入换坐标和输出换坐标都不会丢失独立信息。",
    },
    "linear-systems": {
        "claim": "系数矩阵和增广矩阵的秩相同，就说明方程组有唯一解。",
        "missing_condition": "秩相同只保证有解。若有 n 个未知量，还必须满足公共秩等于 n，才能保证唯一。",
        "counterexample": "A=[[1,2,0],[0,0,1]]、b=(3,4)ᵀ 时，两种秩都是 2，但有 3 个未知量；全部解为 (3-2t,t,4)ᵀ，t∈R。",
        "correction": "先比较两种秩判断相容性，再用未知量个数减去系数秩，数出自由参数。不要把方程条数当作独立约束数。",
        "question": "当 b≠0 且 Ax=b 有解时，两个解相加仍是原方程的解吗？",
        "answer": "不是；两解相加后右端成为 2b。两解相减才满足齐次方程 Ax=0。",
    },
    "homogeneous-systems": {
        "claim": "齐次方程组有 n-r(A) 个自由变量，所以恰好有 n-r(A) 个解。",
        "missing_condition": "n-r(A) 数的是零空间的维数，也就是独立方向数。在实数域，每个自由参数都可连续取值。",
        "counterexample": "A=[[1,1,0],[0,0,1]] 的秩为 2，零空间维数为 1，但全部解是 t(-1,1,0)ᵀ，t∈R，因此有无穷多解。",
        "correction": "基础解系里的向量是用来生成全部解的方向，并不是全部解的清单。没有自由变量时只有零解；有自由变量时有无穷多实数解。",
        "question": "一个有 5 个未知量、系数秩为 2 的实数齐次方程组，需要几个自由参数？",
        "answer": "需要 3 个自由参数；解空间维数为 3，而解的数量是无穷多。",
    },
    "linear-combination": {
        "claim": "目标向量能写成给定向量的线性组合，组合系数就一定唯一。",
        "missing_condition": "存在表示只要求目标在张成空间内。对于已有表示，要保证系数唯一，还需要给定向量组线性无关。",
        "counterexample": "A=[[1,0,1],[0,1,1]] 的列向量可以表示 b=(2,3)ᵀ；系数 (2,3,0)ᵀ 和 (1,2,1)ᵀ 都得到同一个 b。",
        "correction": "把表示问题写成 Ac=b。两个系数解之差落在 A 的零空间里；零空间非平凡时，可以沿这个方向改变系数而不改变目标。",
        "question": "表示系数不唯一，是否表示目标向量本身也不确定？",
        "answer": "不是。目标可以完全确定，不唯一的是用一组冗余向量描述它的方法。",
    },
    "linear-independence": {
        "claim": "三个向量中任意两个都线性无关，就能断定三个向量整体线性无关。",
        "missing_condition": "两两检查只排除了两个向量之间的比例关系。整体线性无关要求任何涉及全部向量的零组合都只有零系数。",
        "counterexample": "u=(1,1,0)ᵀ、v=(0,1,1)ᵀ、w=(1,2,1)ᵀ，两两均不成比例，但 u+v-w=0，所以三个向量整体线性相关。",
        "correction": "把所有向量同时作为列放进矩阵。主元列数等于向量个数才表示线性无关；不能把局部的两两检查代替整体消元。",
        "question": "在这个反例中去掉 w，u、v 仍能张成原来的空间吗？",
        "answer": "能，因为 w=u+v 本来就没有增加新方向；原张成空间的维数是 2。",
    },
    "basis-dimension": {
        "claim": "一个向量的坐标是一组固定的数，不必说明采用哪组基或基的顺序。",
        "missing_condition": "坐标属于一个有序基。即使基向量没有变化，只交换它们的顺序，坐标分量也要交换。",
        "counterexample": "按 b₁=(1,1)ᵀ、b₂=(2,1)ᵀ 的顺序，x=(5,3)ᵀ 的坐标是 (1,2)ᵀ；改为先 b₂ 后 b₁，坐标就变成 (2,1)ᵀ。",
        "correction": "把基向量按顺序作为 P 的列，约定 x=Pc。P 把新坐标 c 还原为标准坐标，P⁻¹ 才负责提取新坐标。",
        "question": "P 的列已经构成一组基，是否总有 P⁻¹=Pᵀ？",
        "answer": "不一定。列构成基只保证 P 可逆；还要列向量标准正交，才能用转置代替逆。",
    },
    "orthogonality": {
        "claim": "往两个方向分别投影，再把结果相加，总能得到往这两个方向张成空间的正交投影。",
        "missing_condition": "这种逐项相加的公式要求方向向量两两正交，而且每个方向向量都非零，投影公式的分母才有定义。",
        "counterexample": "u=(1,0)ᵀ、v=(1,1)ᵀ、b=(0,1)ᵀ。两次单独投影相加得到 (1/2,1/2)ᵀ，但 u、v 张成整个平面，正确投影应为 b；错误结果的残差与 u 的内积为 -1/2。",
        "correction": "先检验残差是否垂直于整个目标空间。一般可用 AᵀA c=Aᵀb；只有 A 的列线性无关时，才可写成 c=(AᵀA)⁻¹Aᵀb。",
        "question": "A 的列相关时，最小二乘的最佳预测 Ac 也会不唯一吗？",
        "answer": "不会。实数欧氏空间里的正交投影唯一，但产生这个投影的系数 c 可以有多组。",
    },
    "eigenvalues": {
        "claim": "矩阵元素都是实数，它的特征值就全是实数。",
        "missing_condition": "实系数特征多项式可能没有实根。实对称性可以保证特征值全为实数，只有元素为实数不够。",
        "counterexample": "A=[[0,-2],[2,0]] 的特征多项式为 λ²+4，复数域中的特征值是 2i 和 -2i；实数域里没有特征值，也没有非零的实特征向量。",
        "correction": "求根前先说明数域。若要求在实数域对角化，特征多项式必须在实数域分裂为一次因子的乘积；有复根时不能硬凑实特征方向。",
        "question": "这个矩阵的实行列式为 4，与它没有实特征值矛盾吗？",
        "answer": "不矛盾；复特征值的乘积 (2i)(-2i)=4 仍是实数。行列式非零说明可逆，并不保证实特征值存在。",
    },
    "eigenvectors": {
        "claim": "只要 Av=λv 成立，v 就是特征向量，λ 就是特征值。",
        "missing_condition": "特征向量必须非零。零向量对任意 λ 都满足这个等式，无法提供任何特征值信息。",
        "counterexample": "A=[[2,0],[0,5]] 对零向量满足 A0=7×0，但 det(A-7I)=10≠0，所以 7 不是特征值，零向量也不是特征向量。",
        "correction": "特征空间是核空间 ker(A-λI)，其中包含零向量；称为特征向量时要去掉零向量。判断 λ 是否为特征值，需要核里存在非零向量。",
        "question": "同一特征值的两个特征向量相加，结果一定还是特征向量吗？",
        "answer": "只有和非零时才是；若两个向量互为相反数，和为零，仍在特征空间内，却不是特征向量。",
    },
    "diagonalization": {
        "claim": "出现重特征值就不能相似对角化。",
        "missing_condition": "重根本身不构成障碍。关键是每个特征空间是否提供足够多的独立向量，合起来能否组成整空间的一组基。",
        "counterexample": "实对称矩阵 A=[[3,1,0],[1,3,0],[0,0,2]] 中，2 是二重根，对应特征空间维数为 2；另有特征值 4，因此可以对角化。",
        "correction": "在实数域中，先要求特征多项式完全分解为实一次因子，再逐个比较几何重数与代数重数。每个都相等，就能凑齐一组实特征基。",
        "question": "对实三阶矩阵，若特征值为 2、2、4，且 2 的特征空间只有一维，还能对角化吗？",
        "answer": "不能。特征值 4 只能再提供一维，独立特征向量总共只有两个，不足以构成三维空间的基。",
    },
    "quadratic-form": {
        "claim": "用可逆矩阵做合同变换 CᵀAC，特征值会与原矩阵完全相同。",
        "missing_condition": "合同变换描述二次型的变量替换，通常不保留特征值。实对称矩阵的惯性由实可逆合同变换保留；相似变换才保留特征值。",
        "counterexample": "A=[[2,0],[0,-1]]、C=[[2,0],[0,3]]，得到 CᵀAC=[[8,0],[0,-9]]。特征值变了，但仍是一个正、一个负。",
        "correction": "先看研究对象：线性映射换基用 C⁻¹AC；二次型代入 x=Cy 用 CᵀAC。若 C 是实正交矩阵，则 C⁻¹=Cᵀ，这两种变换形式一致。",
        "question": "若把可逆换元换成一个奇异矩阵，还能保证惯性不变吗？",
        "answer": "不能；奇异矩阵会丢失某些方向，可能把原本的正向或负向变化全部抹去。",
    },
    "positive-definite": {
        "claim": "实对称矩阵的主对角元都为正，行列式也为正，就一定正定。",
        "missing_condition": "正定要求每个非零实向量的二次型值都为正。主对角元只检查了坐标轴，行列式也无法区分偶数个负特征值。",
        "counterexample": "A=[[1,2,2],[2,1,2],[2,2,1]] 的主对角元全为 1，行列式为 5；但 x=(1,-1,0)ᵀ 时 xᵀAx=-2，所以它不是正定矩阵。",
        "correction": "对实对称矩阵，可检验所有顺序主子式严格为正，或所有特征值严格为正。反例的二阶顺序主子式为 -3，立即暴露问题。",
        "question": "这里的三个特征值是 5、-1、-1；它的行列式为什么仍是正数？",
        "answer": "行列式是特征值乘积，两个负数相乘为正。正定关心每个方向的符号，不能只看它们相乘的总符号。",
    },
}


SYNTHESIS_CASES = [
    {
        "id": "sensor-determinant",
        "chapter_id": "determinants",
        "title": "读数能还原信号，是否就足够可靠？",
        "summary": "从三路读数的行列式，找到丢失的方向，再检验一处小误差如何影响还原结果。",
        "concept_ids": ["determinant-properties", "invertibility", "rank"],
        "minutes": 14,
        "context": "三种真实信号组成实列向量 x，仪器给出读数 y=Aₜx。实参数 t 表示第二路对一种信号的响应强度。需要回答三个不同的问题：能否还原、哪些方向可能消失、读数误差会放大多少。先按精确算术分析，再考察一处具体扰动。",
        "given": r"y=A_t x,\qquad A_t=\begin{pmatrix}1&2&1\\0&t&1\\1&2&2\end{pmatrix},\qquad t\in\mathbb{R},\quad x,y\in\mathbb{R}^3",
        "steps": [
            {
                "title": "用不改变行列式的操作露出关键参数",
                "explanation": "第三行减第一行，这只是为了计算行列式，读数方程暂不在这里消元。新第三行只剩最后一项，沿它展开就得到 t。这个实方阵当且仅当 t 非零时可逆，因此此时每一组读数都对应唯一信号。",
                "latex": r"R_3\leftarrow R_3-R_1:\quad A_t\longrightarrow\begin{pmatrix}1&2&1\\0&t&1\\0&0&1\end{pmatrix},\qquad \det A_t=t,\quad t\ne0\Longrightarrow r(A_t)=3",
            },
            {
                "title": "在失效点找到看不见的信号变化",
                "explanation": "t=0 时第二列是第一列的两倍，而第一列和第三列仍独立，所以秩恰为 2。沿 (-2,1,0)ᵀ 改变真实信号，所有读数都不变。行列式等于零的具体含义，是这一维信息无法被仪器区分。",
                "latex": r"r(A_0)=2,\qquad \ker A_0=\operatorname{span}\left\{\begin{pmatrix}-2\\1\\0\end{pmatrix}\right\},\qquad A_0\left(x+s\begin{pmatrix}-2\\1\\0\end{pmatrix}\right)=A_0x\quad(s\in\mathbb{R})",
            },
            {
                "title": "把符号、体积和可逆性分开理解",
                "explanation": "若 t=-2，行列式为负，说明相对于标准定向发生翻转；体积倍率要取绝对值，仍是 2。负号不表示信息消失，也不影响可逆性。对这个三维线性映射，零值、绝对值、正负号回答的是不同问题。",
                "latex": r"\det A_{-2}=-2\ne0,\qquad \frac{\operatorname{Vol}(A_{-2}S)}{\operatorname{Vol}(S)}=|-2|=2\quad(\operatorname{Vol}(S)>0)",
            },
            {
                "title": "用一个指定误差检验还原的敏感程度",
                "explanation": "设只有第二路读数增加 ε。还原信号的变化满足 AₜΔx=Δy，解得前两个分量含有 1/t。对这个误差方向，t 接近零时会明显放大误差；可逆只保证精确解存在且唯一。这是本矩阵的具体计算，不能把行列式大小当作任意矩阵的通用稳定性指标。",
                "latex": r"t\ne0:\quad \Delta y=\begin{pmatrix}0\\\epsilon\\0\end{pmatrix},\qquad \Delta x=A_t^{-1}\Delta y=\begin{pmatrix}-\frac{2\epsilon}{t}\\\frac{\epsilon}{t}\\0\end{pmatrix},\qquad A_t\Delta x=\Delta y",
            },
        ],
        "transfer": {
            "question": "若 t=1/100，只有第二路读数误增 1/100，误算出的真实信号会变化多少？这时矩阵是否可逆？",
            "answer": "变化为 (-2,1,0)ᵀ。矩阵仍可逆，因为 t≠0，但这一处小读数误差已经产生量级为 1 的信号误差；应分别报告可逆性与该误差方向上的敏感程度。",
        },
        "exercise_ids": ["determinant-properties-01", "rank-02"],
        "sources": [
            {"label": "Georgia Tech《Interactive Linear Algebra》4.3：行列式与体积", "url": "https://textbooks.math.gatech.edu/ila/determinants-volumes.html"},
        ],
    },
    {
        "id": "coordinates-pipeline",
        "chapter_id": "matrices",
        "title": "同一个变换，换坐标后怎样连续执行？",
        "summary": "把矩阵乘法的顺序解释成坐标转换过程，检查单次变换、连续两次变换和基的重排。",
        "concept_ids": ["matrix-product", "basis-dimension", "invertibility"],
        "minutes": 15,
        "context": "一段程序用标准坐标执行线性变换 A，另一段程序用有序基 b₁=(1,1)ᵀ、b₂=(2,1)ᵀ 存储同一个实平面向量。P 的两列就是这两个基向量，新坐标记为 c。需要为第二段程序写出正确矩阵，并保证连续执行时仍代表同一个物理向量。",
        "given": r"A=\begin{pmatrix}1&1\\0&2\end{pmatrix},\qquad P=\begin{pmatrix}1&2\\1&1\end{pmatrix},\qquad c=\begin{pmatrix}2\\-1\end{pmatrix},\qquad x=Pc",
        "steps": [
            {
                "title": "先确定每个矩阵负责哪一次坐标转换",
                "explanation": "P 的行列式为 -1，两个列向量确实构成基。P 把新坐标还原为标准坐标，P⁻¹ 反向提取坐标；这组基不是标准正交基，不能用转置代替逆。输入 c 代表的标准坐标是 (0,1)ᵀ。",
                "latex": r"\det P=-1,\qquad P^{-1}=\begin{pmatrix}-1&2\\1&-1\end{pmatrix},\qquad x=Pc=\begin{pmatrix}0\\1\end{pmatrix},\qquad P^{-1}\ne P^{\mathsf T}",
            },
            {
                "title": "按输入、执行、输出的顺序组成矩阵",
                "explanation": "从新坐标出发，先乘 P，接着执行 A，最后乘 P⁻¹ 回到新坐标。矩阵从右向左作用，所以新矩阵是 B=P⁻¹AP。中间的 AP 也可解释成 A 作用于每个新基向量后得到的标准坐标。",
                "latex": r"AP=\begin{pmatrix}2&3\\2&2\end{pmatrix},\qquad B=P^{-1}AP=\begin{pmatrix}2&1\\0&1\end{pmatrix},\qquad AP=PB",
            },
            {
                "title": "两条计算路线必须到达同一个向量",
                "explanation": "在新坐标里直接计算 Bc，得到 (3,-1)ᵀ；它不是标准坐标。乘 P 还原后得到 (1,2)ᵀ，与直接算 Ax 完全一致。输出数组看起来不同，是因为它们属于不同坐标系。",
                "latex": r"Bc=\begin{pmatrix}3\\-1\end{pmatrix},\qquad P(Bc)=\begin{pmatrix}1\\2\end{pmatrix}=A(Pc)",
            },
            {
                "title": "把连续变换也放在同一坐标约定里",
                "explanation": "连续两次执行时，中间的 PP⁻¹ 消去，得到 B²=P⁻¹A²P。新坐标结果是 (5,-1)ᵀ，还原后是 (3,4)ᵀ。这个消去依赖 P 可逆；把 P 放错一边，就无法保持连续执行的意义。",
                "latex": r"B^2=P^{-1}A^2P=\begin{pmatrix}4&3\\0&1\end{pmatrix},\qquad B^2c=\begin{pmatrix}5\\-1\end{pmatrix},\qquad P B^2c=A^2Pc=\begin{pmatrix}3\\4\end{pmatrix}",
            },
        ],
        "transfer": {
            "question": "若存储时交换 b₁、b₂ 的顺序，还能沿用原来的 c 和 B 吗？给出交换后的一次变换。",
            "answer": "必须一起重排。令 S=[[0,1],[1,0]]，则 P′=PS、c′=S⁻¹c=(-1,2)ᵀ，B′=S⁻¹BS=[[1,0],[1,2]]。一次输出为 (-1,3)ᵀ，还原后仍是 (1,2)ᵀ。",
        },
        "exercise_ids": ["product-01", "basis-dimension-03"],
        "sources": [
            {"label": "Georgia Tech《Interactive Linear Algebra》2.8：基与坐标", "url": "https://textbooks.math.gatech.edu/ila/bases-as-coord-systems.html"},
            {"label": "Georgia Tech《Interactive Linear Algebra》5.3：相似与换坐标", "url": "https://textbooks.math.gatech.edu/ila/similarity.html"},
        ],
    },
    {
        "id": "parameter-consistency",
        "chapter_id": "systems",
        "title": "参数变为零时，为什么会出现三种解的情况？",
        "summary": "在一次不除参数的消元后，按条件区分唯一解、无穷多解和无解，并追踪自由方向。",
        "concept_ids": ["linear-systems", "homogeneous-systems", "rank"],
        "minutes": 16,
        "context": "三条约束用来推断三个实数 x₁、x₂、x₃。t 改变约束之间的独立程度，s 改变第二条约束的右端。不能在尚未知道 t 是否为零时直接除以 t；那样会把最值得检查的边界情况删掉。",
        "given": r"A_t x=b_s,\qquad A_t=\begin{pmatrix}1&1&1\\2&2&t+2\\1&t+1&1\end{pmatrix},\qquad b_s=\begin{pmatrix}1\\s+2\\1\end{pmatrix},\qquad s,t\in\mathbb{R}",
        "steps": [
            {
                "title": "先做对所有参数都合法的消元",
                "explanation": "第二行减第一行的两倍，第三行减第一行；右端同步变化。得到的后两条方程是 tx₃=s 和 tx₂=0。这两步没有除以参数，因此 t=0 的情况仍被完整保留。",
                "latex": r"[A_t\mid b_s]\sim\begin{pmatrix}1&1&1&1\\0&0&t&s\\0&t&0&0\end{pmatrix},\qquad tx_3=s,\quad tx_2=0,\qquad \det A_t=-t^2",
            },
            {
                "title": "非零参数：三条独立约束给出唯一解",
                "explanation": "若 t≠0，后两条方程分别确定 x₃ 与 x₂，再由第一条确定 x₁。系数矩阵满秩，不论 s 是多少都有唯一解。例如 t=2、s=3 时，解是 (-1/2,0,3/2)ᵀ，代回三条原方程都成立。",
                "latex": r"t\ne0:\quad x=\begin{pmatrix}1-\frac{s}{t}\\0\\\frac{s}{t}\end{pmatrix},\qquad r(A_t)=r([A_t\mid b_s])=3;\qquad (t,s)=(2,3):\ x=\begin{pmatrix}-\frac{1}{2}\\0\\\frac{3}{2}\end{pmatrix}",
            },
            {
                "title": "参数同时为零：一个特解加两个自由方向",
                "explanation": "若 t=0 且 s=0，后两条变为恒等式，只剩 x₁+x₂+x₃=1。公共秩为 1，三个未知量留下两个自由参数。这里的解集是一个平移后的平面：方向来自齐次方程，但整个平面不经过原点。",
                "latex": r"t=s=0:\quad r(A_0)=r([A_0\mid b_0])=1,\qquad x=\begin{pmatrix}1\\0\\0\end{pmatrix}+u\begin{pmatrix}-1\\1\\0\end{pmatrix}+v\begin{pmatrix}-1\\0\\1\end{pmatrix},\qquad u,v\in\mathbb{R}",
            },
            {
                "title": "只剩右端偏差：矛盾来自约束之间不相容",
                "explanation": "若 t=0 但 s≠0，第二行要求 0=s，所以无解。此时系数秩仍为 1，增广秩却升为 2。行列式为零只告诉我们不可能唯一，究竟无解还是无穷多解，必须继续检查右端。",
                "latex": r"t=0,\ s\ne0:\quad 0=s\ \text{ is impossible},\qquad r(A_0)=1<r([A_0\mid b_s])=2",
            },
        ],
        "transfer": {
            "question": "在 t=s=0 的情况下补充 x₂=x₃，是否立即得到唯一解？",
            "answer": "还没有。新约束把两个自由参数合成一个，全部解变为 (1-2u,u,u)ᵀ，u∈R，仍有一个自由参数。新系数秩为 2，需再增加一个独立且相容的约束才可能唯一。",
        },
        "exercise_ids": ["linear-systems-03", "homogeneous-systems-03"],
        "sources": [
            {"label": "Georgia Tech《Interactive Linear Algebra》2.4：齐次与非齐次解集", "url": "https://textbooks.math.gatech.edu/ila/solution-sets.html"},
        ],
    },
    {
        "id": "redundant-least-squares",
        "chapter_id": "vectors",
        "title": "最佳预测唯一，模型系数为什么还能有多组？",
        "summary": "把直线拟合看成向列空间投影，再添加一个重复特征，分清残差、预测与系数的唯一性。",
        "concept_ids": ["orthogonality", "linear-combination", "linear-independence"],
        "minutes": 18,
        "context": "在输入位置 -1、0、1 处观测到 1、1、4，想用截距与斜率组成的实向量 c 拟合直线。三个观测不能被一条直线同时满足。我们使用普通欧氏距离，三个观测权重相同；目标是让误差平方和最小，之后再检查重复添加一列特征会发生什么。",
        "given": r"\min_{c\in\mathbb{R}^2}\|b-Ac\|^2,\qquad A=\begin{pmatrix}1&-1\\1&0\\1&1\end{pmatrix},\qquad b=\begin{pmatrix}1\\1\\4\end{pmatrix}",
        "steps": [
            {
                "title": "先区分精确表示与最佳近似",
                "explanation": "A 的两列 u=(1,1,1)ᵀ、v=(-1,0,1)ᵀ 非零且正交，故线性无关。它们张成三维观测空间中的一个平面；加入 b 后秩升为 3，说明 b 不在这个平面里。不存在精确系数，但可以找平面上距离 b 最近的向量。",
                "latex": r"u^{\mathsf T}v=0,\qquad u^{\mathsf T}u=3,\quad v^{\mathsf T}v=2,\qquad r(A)=2,\quad r([A\mid b])=3",
            },
            {
                "title": "从残差正交推出正规方程",
                "explanation": "最佳预测的残差必须垂直于两列，故 Aᵀ(b-Aĉ)=0。两列无关使 AᵀA 可逆，本例还因为两列正交而成为对角矩阵。求得截距 2、斜率 3/2。这一步中的逆矩阵需要列满秩，不能对任意设计矩阵直接使用。",
                "latex": r"A^{\mathsf T}A=\begin{pmatrix}3&0\\0&2\end{pmatrix},\qquad A^{\mathsf T}b=\begin{pmatrix}6\\3\end{pmatrix},\qquad A^{\mathsf T}A\widehat c=A^{\mathsf T}b,\qquad \widehat c=\begin{pmatrix}2\\\frac{3}{2}\end{pmatrix}",
            },
            {
                "title": "检查预测、残差，并证明最优",
                "explanation": "预测为 (1/2,2,7/2)ᵀ，残差 r=(1/2,-1,1/2)ᵀ。它与两列都正交。把系数任意改动 (h,k)ᵀ，误差平方和增加 3h²+2k²，所以 3/2 确实是全局最小值，而且本例的两个系数也唯一。这里给出了所有实数改动都适用的证明。",
                "latex": r"p=A\widehat c=\begin{pmatrix}\frac{1}{2}\\2\\\frac{7}{2}\end{pmatrix},\quad r=b-p=\begin{pmatrix}\frac{1}{2}\\-1\\\frac{1}{2}\end{pmatrix},\quad A^{\mathsf T}r=0,\qquad \left\|b-A\left(\widehat c+\begin{pmatrix}h\\k\end{pmatrix}\right)\right\|^2=\frac{3}{2}+3h^2+2k^2",
            },
            {
                "title": "加一列重复特征，空间没变而系数变多",
                "explanation": "把 2u 作为第三列加入，得到 C。列空间仍是原来的平面，因此最佳预测仍为 p。但第一列和第三列冗余，CᵀC 不可逆；可以把任意 s 分给第三列，同时从第一列系数减去 2s。正规方程仍有解，不能再写一个普通逆矩阵来宣称系数唯一。",
                "latex": r"C=\begin{pmatrix}1&-1&2\\1&0&2\\1&1&2\end{pmatrix},\quad r(C)=2,\quad\det(C^{\mathsf T}C)=0,\qquad \widehat d=\begin{pmatrix}2-2s\\\frac{3}{2}\\s\end{pmatrix},\quad C\widehat d=p\quad(s\in\mathbb{R})",
            },
        ],
        "transfer": {
            "question": "保持 A 不变，把观测改为 b′=b+r，其中 r 是刚才的残差；最佳系数和误差平方和怎样变化？",
            "answer": "因为 Aᵀr=0，Aᵀb′仍等于 Aᵀb，最佳系数仍是 (2,3/2)ᵀ，预测也仍是 p。新残差变为 2r，误差平方和变为 6。这个结论依赖新增扰动确实垂直于列空间。",
        },
        "exercise_ids": ["orthogonality-04", "linear-combination-03"],
        "sources": [
            {"label": "Georgia Tech《Interactive Linear Algebra》6.5：最小二乘与投影", "url": "https://textbooks.math.gatech.edu/ila/least-squares.html"},
        ],
    },
    {
        "id": "repeated-eigenvalue",
        "chapter_id": "eigen",
        "title": "特征值始终一样，为什么一次小改动会破坏对角化？",
        "summary": "追踪一个重根对应的特征空间，比较可对角化的边界情形与带耦合项的矩阵幂。",
        "concept_ids": ["eigenvalues", "eigenvectors", "diagonalization"],
        "minutes": 18,
        "context": "某个实三维状态每一步都乘 Aₜ。参数 t 控制第二分量对第一分量的额外影响。所有矩阵都有同一份特征值清单，但这份清单没有告诉我们各个特征值拥有多少独立方向。我们在实数域里检查能否用一组特征基把每一步拆成互不耦合的伸缩。",
        "given": r"x_{k+1}=A_t x_k,\qquad A_t=\begin{pmatrix}2&t&1\\0&2&0\\0&0&3\end{pmatrix},\qquad t\in\mathbb{R}",
        "steps": [
            {
                "title": "先看清单中始终没有变化的部分",
                "explanation": "矩阵是上三角形，特征多项式为 (λ-2)²(λ-3)。不论 t 如何变化，2 都是代数重数为 2 的实特征值，3 是单根。这里只能确定重数清单，不能据此决定是否能凑齐特征基。",
                "latex": r"\chi_{A_t}(\lambda)=\det(\lambda I-A_t)=(\lambda-2)^2(\lambda-3),\qquad m_{\mathrm a}(2)=2,\quad m_{\mathrm a}(3)=1",
            },
            {
                "title": "解齐次方程，找到独立方向突然减少的位置",
                "explanation": "对 λ=2，方程强制 z=0、ty=0。t=0 时 x、y 都自由，特征空间二维；t≠0 时 y 也必须为零，只剩一维。λ=3 的特征空间始终由 (1,0,1)ᵀ 张成。因此只有 t=0 时，独立特征向量的总数能达到 3。",
                "latex": r"E_2=\{(x,y,z)^{\mathsf T}:z=0,\ ty=0\},\qquad \dim E_2=\begin{cases}2,&t=0\\1,&t\ne0\end{cases},\qquad E_3=\operatorname{span}\left\{\begin{pmatrix}1\\0\\1\end{pmatrix}\right\}",
            },
            {
                "title": "在可对角化的边界，实际构造换基矩阵",
                "explanation": "t=0 时选取 e₁、e₂、(1,0,1)ᵀ 作为有序特征基。P 的行列式为 1，所以可逆；对应的对角元顺序是 2、2、3。重复的特征值并没有妨碍对角化，因为重复位置拥有足够多的独立特征向量。",
                "latex": r"t=0:\quad P=\begin{pmatrix}1&0&1\\0&1&0\\0&0&1\end{pmatrix},\qquad \det P=1,\qquad P^{-1}A_0P=\begin{pmatrix}2&0&0\\0&2&0\\0&0&3\end{pmatrix}",
            },
            {
                "title": "用连续迭代观察丢失特征方向的后果",
                "explanation": "对 n≥1，可由 n=1 起步并用右乘 Aₜ 归纳得到下面的矩阵幂。第一、第二分量之间出现 nt2ⁿ⁻¹，而不是单独的 2ⁿ；这反映了重复特征值之间的耦合。当 t=1，执行两次得到第一行 (4,4,5)。t≠0 时不能找到完整特征基，不能硬套对角矩阵的独立伸缩解释。",
                "latex": r"A_t^n=\begin{pmatrix}2^n&nt2^{n-1}&3^n-2^n\\0&2^n&0\\0&0&3^n\end{pmatrix}\quad(n\ge1),\qquad A_1^2=\begin{pmatrix}4&4&5\\0&4&0\\0&0&9\end{pmatrix}",
            },
        ],
        "transfer": {
            "question": "把 t 从 0 改为 1/100，矩阵元素只变化一点，能否继续把它当成可对角化矩阵并沿用上面的 P？",
            "answer": "不能。t=1/100 仍是非零，2 的特征空间维数为 1，所以在精确意义下不能对角化。原 P 换基后仍有 1/100 的非对角耦合项；数值接近并不能代替特征空间维数的条件。",
        },
        "exercise_ids": ["eigenvectors-04", "diagonalization-03"],
        "sources": [
            {"label": "Georgia Tech《Interactive Linear Algebra》5.4：重数、对角化与矩阵幂", "url": "https://textbooks.math.gatech.edu/ila/diagonalization.html"},
        ],
    },
    {
        "id": "congruence-inertia",
        "chapter_id": "quadratic",
        "title": "换一种能量坐标，正负方向会改变吗？",
        "summary": "用不除参数的配方完成合同变换，确定正定边界、零能量方向与惯性，并说明它和相似变换的区别。",
        "concept_ids": ["quadratic-form", "positive-definite", "invertibility"],
        "minutes": 18,
        "context": "用实二次型 qₜ(x) 记录三维状态的能量。希望知道它何时对每个非零状态都为正，何时存在不消耗能量的方向，何时能出现负值。采用实可逆换元，保证新旧坐标中的非零方向一一对应；全程不把 t-2 放在分母里，以免漏掉边界。",
        "given": r"q_t(x)=x^{\mathsf T}A_t x,\qquad A_t=\begin{pmatrix}1&1&0\\1&3&2\\0&2&t\end{pmatrix},\qquad x\in\mathbb{R}^3,\quad t\in\mathbb{R}",
        "steps": [
            {
                "title": "把交叉项拆进平方，留下唯一待判断的系数",
                "explanation": "展开时交叉项分别是 2x₁x₂ 和 4x₂x₃；实对称矩阵的两个非对角位置共同贡献它们。先配出 (x₁+x₂)²，再配出 2(x₂+x₃)²，最后剩下 (t-2)x₃²。这是对全部实数参数都成立的恒等式。",
                "latex": r"q_t=x_1^2+2x_1x_2+3x_2^2+4x_2x_3+t x_3^2=(x_1+x_2)^2+2(x_2+x_3)^2+(t-2)x_3^2",
            },
            {
                "title": "明确变量替换与合同矩阵的方向",
                "explanation": "令 y₁=x₁+x₂、y₂=x₂+x₃、y₃=x₃，反解得到 x=Cy。C 的行列式为 1，所有参数下都可逆。代回 xᵀAₜx 后得到 yᵀ(CᵀAₜC)y，因此是合同变换；这里没有使用特征向量。",
                "latex": r"x=Cy,\qquad C=\begin{pmatrix}1&-1&1\\0&1&-1\\0&0&1\end{pmatrix},\quad\det C=1,\qquad D_t=C^{\mathsf T}A_tC=\begin{pmatrix}1&0&0\\0&2&0\\0&0&t-2\end{pmatrix}",
            },
            {
                "title": "由正负平方项读出惯性和边界方向",
                "explanation": "惯性按正、负、零的个数排列。t>2 时三个方向均正，矩阵正定；t=2 时半正定且有一个零方向；t<2 时既有正值又有负值，是不定型。边界的零方向 y=(0,0,1)ᵀ 对应原坐标 (1,-1,1)ᵀ。可逆换元保证这些方向没有被丢掉。",
                "latex": r"\operatorname{Inertia}(A_t)=\begin{cases}(3,0,0),&t>2\\(2,0,1),&t=2\\(2,1,0),&t<2\end{cases},\qquad \ker A_2=\operatorname{span}\left\{\begin{pmatrix}1\\-1\\1\end{pmatrix}\right\}",
            },
            {
                "title": "用主子式交叉核对，并辨认合同没有保留什么",
                "explanation": "三个顺序主子式为 1、2、2(t-2)，严格为正恰好要求 t>2，与配方一致。t=2 的半正定性是由完整配方证明的，不能把正定判据的所有大于号随意换成大于等于号。合同保留惯性，却通常改变特征值：t=3 时 A₃ 的迹为 7，D₃ 的迹为 4，特征值清单不可能相同。",
                "latex": r"\Delta_1=1,\qquad\Delta_2=2,\qquad\Delta_3=2(t-2),\qquad \operatorname{tr}(A_3)=7,\quad\operatorname{tr}(D_3)=4",
            },
        ],
        "transfer": {
            "question": "t=1 时，只观察 y₃=0 的二维截面，得到 y₁²+2y₂²；能否据此认定原三维二次型正定？",
            "answer": "不能。二维截面避开了负方向；取原坐标 x=(1,-1,1)ᵀ，即 y=(0,0,1)ᵀ，得到 q₁(x)=-1。限制在截面上相当于丢掉一个方向，不是可逆的三维换元，不能据此改变原来的惯性 (2,1,0)。",
        },
        "exercise_ids": ["quadratic-form-03", "positive-definite-04"],
        "sources": [
            {"label": "Brown University《Linear Algebra Done Wrong》第 7 章：配方、合同与惯性定律", "url": "https://www.math.brown.edu/streil/papers/LADW/HTML_2026_08-31/Ch7.html"},
            {"label": "MIT 18.06SC：正定矩阵与极小值", "url": "https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/pages/positive-definite-matrices-and-applications/positive-definite-matrices-and-minima/"},
        ],
    },
]
