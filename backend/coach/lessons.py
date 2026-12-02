"""Authored instructional examples, separate from graded practice problems."""

LESSONS = {
 'determinant': {
  'aims':['能按元素位置展开二阶行列式','能区分外层减号与元素自身的负号'],
  'prerequisites':'先熟悉有理数乘法和括号运算。',
  'example':{'title':'负数参与时，减号怎样处理','prompt':'计算下面矩阵的行列式。这个例子用于讲解，不计入练习成绩。','latex':r'A=\begin{pmatrix}3&-1\\2&5\end{pmatrix}', 'matrices':{'A':[[3,-1],[2,5]]},
   'steps':[{'formula':r'\det(A)=3\times5-(-1)\times2','reason':'先按主对角线乘积减去副对角线乘积展开，暂不省略负数的括号。','check':'det(A)=3*5-(-1)*2'}, {'formula':r'\det(A)=15-(-2)','reason':'分别完成两个乘积。副对角线的乘积为负数。','check':'det(A)=15-(-2)'},{'formula':r'\det(A)=17','reason':'减去负数等于加上其绝对值。最后的结果是一个数，不是一个矩阵。','check':'det(A)=17'}]},
  'questions':[{'question':'对角元素为 2 和 3、其余元素为 0 的二阶矩阵，行列式是多少？','options':['5','6','0'],'answer':1,'explanation':'主对角线乘积为 2×3，副对角线乘积为 0，因此结果为 6。'}, {'question':'矩阵 [[1,2],[3,4]] 的行列式是多少？','options':['−2','2','10'],'answer':0,'explanation':'1×4 − 2×3 = −2。两个乘积之间是减法。'}, {'question':'二阶矩阵的一整行全为 0，行列式是多少？','options':['不一定','1','0'],'answer':2,'explanation':'展开式中的两个乘积都含一个 0，因此相减仍为 0。'}],
  'faqs':[{'question':'行列式是负数，是不是算错了？','answer':'不一定。行列式可以为正、为负或为零。检查元素位置和符号，不要把负结果强行改成正数。'},{'question':'这个交叉相乘的方法可以直接用于三阶吗？','answer':'不能照搬二阶公式。三阶行列式需要使用适用于三阶的展开方法；当前引导题只核验二阶行列式。'}],
  'formats':['det(A) = 3*5 - (-1)*2','det(A) = 17'], 'practice':['det-03','det-06','det-08']
 },
 'matrix-product': {
  'aims':['先判断两个矩阵能否相乘与结果形状','能逐项解释乘积元素来自哪一行、哪一列'],
  'prerequisites':'知道矩阵的行数、列数和元素位置；熟悉乘法与求和。',
  'example':{'title':'从一个元素，到整个乘积','prompt':'计算 AB。先看结果的形状，再逐项配对。','latex':r'A=\begin{pmatrix}2&1\\1&3\end{pmatrix},\quad B=\begin{pmatrix}1&2\\0&1\end{pmatrix}', 'matrices':{'A':[[2,1],[1,3]],'B':[[1,2],[0,1]]},
   'steps':[{'formula':r'c_{11}=2\times1+1\times0=2','reason':'左上角来自 A 的第一行和 B 的第一列。每一对相乘后，再将乘积相加。','check':'2*1+1*0=2'}, {'formula':r'c_{12}=2\times2+1\times1=5','reason':'右上角仍使用 A 第一行，但改用 B 第二列。','check':'2*2+1*1=5'}, {'formula':r'AB=\begin{pmatrix}2&5\\1&5\end{pmatrix}','reason':'同样计算第二行：1×1+3×0=1，1×2+3×1=5。按位置放回结果矩阵。','check':'AB=[[2,5],[1,5]]'}]},
  'questions':[{'question':'3×2 矩阵与 2×1 矩阵相乘，结果形状是什么？','options':['3×1','2×2','1×3'],'answer':0,'explanation':'内侧两个维数都是 2，可以相乘。外侧维数决定结果是 3×1。'}, {'question':'计算乘积的第 2 行第 1 列，应选哪一组？','options':['左矩阵第 1 行、右矩阵第 2 列','左矩阵第 2 行、右矩阵第 1 列','两个矩阵的第 2 行'],'answer':1,'explanation':'结果下标 i,j 分别对应左矩阵的第 i 行与右矩阵的第 j 列。'}, {'question':'2×3 矩阵右乘 2×2 矩阵，能否直接计算？','options':['能，结果为 2×2','能，结果为 3×2','不能，内侧维数不相等'],'answer':2,'explanation':'左矩阵有 3 列，右矩阵只有 2 行，不满足乘法条件。'}],
  'faqs':[{'question':'AB 与 BA 有没有可能相等？','answer':'有可能，例如与同阶单位矩阵相乘。矩阵乘法通常不交换，但不能因此断言任意两个具体矩阵都不交换。'},{'question':'为什么不是相同位置的元素直接相乘？','answer':'标准矩阵乘法的定义是行与列配对求和。相同位置相乘是另一种运算，不能替代这里的 AB。'}],
  'formats':['AB = [[2,5],[1,5]]','A*B = [[2,5],[1,5]]'], 'practice':['product-02','product-05','product-06']
 },
 'row-operation': {
  'aims':['分清目标行与来源行','让目标行的每一列都执行同一变换'],
  'prerequisites':'熟悉矩阵元素的位置和数乘、减法。',
  'example':{'title':'消掉第一列，还要记得第二列','prompt':'对 A 执行 R₂ ← R₂ − 3R₁。','latex':r'A=\begin{pmatrix}1&4\\3&13\end{pmatrix}', 'matrices':{'A':[[1,4],[3,13]]},
   'steps':[{'formula':r'R_2\leftarrow R_2-3R_1','reason':'第二行是目标行，第一行只提供数值，保持不变。'}, {'formula':r'(3-3\times1,\ 13-3\times4)=(0,1)','reason':'两列都执行同一规则，不能只改第一列。','check':'13-3*4=1'}, {'formula':r'A_{\mathrm{new}}=\begin{pmatrix}1&4\\0&1\end{pmatrix}','reason':'把新第二行写回，并完整保留第一行。','check':'[[1,4],[0,1]]=[[1,4],[3-3*1,13-3*4]]'}]},
  'questions':[{'question':'对一行做变换时，目标行有 3 列，应该修改几列？','options':['只改非零列','全部 3 列','只改第一列'],'answer':1,'explanation':'行变换作用于整行。每一列都执行相同规则，即使某个元素结果不变也应核对。'}, {'question':'原第一行为 [1,2]，第二行为 [2,7]，做 R₂ ← R₂ − 2R₁ 后第二行是？','options':['[0,7]','[2,3]','[0,3]'],'answer':2,'explanation':'两列分别计算：2−2×1=0，7−2×2=3。'}, {'question':'初等行变换会改变矩阵的秩吗？','options':['不会','一定会','只有交换两行时会'],'answer':0,'explanation':'三类初等行变换都保持秩；不能把这个性质误读为所有元素或行列式数值都不变。'}],
  'faqs':[{'question':'行变换后的矩阵和原矩阵相等吗？','answer':'一般不相等。行等价不等于矩阵相等。工作台中的 A 会在已确认的指定行变换后代表更新的矩阵。'},{'question':'能不能用任意倍数乘一行？','answer':'作为初等行变换，倍乘所用的系数必须非零。乘以零可能丢失信息，不能算可逆的初等行变换。'}],
  'formats':['R2 <- R2 - 3*R1','A = [[1,4],[0,1]]'], 'practice':['row-02','row-04','row-05']
 },
 'invertibility': {
  'aims':['在使用逆矩阵前检查存在条件','区分对称性质与可逆性质'],
  'prerequisites':'理解单位矩阵、矩阵乘法和行列式。',
  'example':{'title':'先确认能求逆，再检查乘回去的结果','prompt':'判断 A 是否可逆，并核验给出的逆矩阵。','latex':r'A=\begin{pmatrix}2&1\\1&2\end{pmatrix}', 'matrices':{'A':[[2,1],[1,2]]},
   'steps':[{'formula':r'\det(A)=2\times2-1\times1=3','reason':'行列式非零，才可以继续使用逆矩阵。','check':'det(A)=3'}, {'formula':r'A^{-1}=\begin{pmatrix}2/3&-1/3\\-1/3&2/3\end{pmatrix}','reason':'二阶可逆矩阵的逆：交换主对角线元素，副对角线元素变号，再除以行列式。','check':'inv(A)=[[2/3,-1/3],[-1/3,2/3]]'}, {'formula':r'AA^{-1}=I','reason':'把候选逆矩阵乘回去，应得到单位矩阵；这里也满足 A⁻¹A=I。','check':'A*inv(A)=[[1,0],[0,1]]'}]},
  'questions':[{'question':'对方阵 A，det(A)=0 时，能否求通常意义的逆矩阵？','options':['能','不能','只有对称时能'],'answer':1,'explanation':'方阵可逆当且仅当行列式非零。这里的条件不成立。'}, {'question':'矩阵 [[1,1],[1,1]] 对称且元素全为正，它可逆吗？','options':['可逆，因为对称','可逆，因为元素为正','不可逆'],'answer':2,'explanation':'它的行列式为 1×1−1×1=0，说明对称和元素为正都不能单独保证可逆。'}, {'question':'单位矩阵 I 的逆是什么？','options':['I 本身','零矩阵','不存在'],'answer':0,'explanation':'I×I=I，所以单位矩阵是自身的逆。'}],
  'faqs':[{'question':'看到 A⁻¹ 就可以直接算吗？','answer':'先检查题目是否已经保证 A 是可逆方阵。如果没有，应先验证条件；不存在的逆矩阵不能作为推导工具。'},{'question':'长方形矩阵也能套二阶逆矩阵公式吗？','answer':'不能。本章讨论方阵的通常意义逆矩阵，不涉及左逆、右逆或广义逆。'}],
  'formats':['A 是对称矩阵','不能推出 A 可逆'], 'practice':['inverse-01','det-05','det-07']
 },
 'rank': {
  'aims':['识别重复或成倍数的行','通过阶梯形判断独立信息的数量'],
  'prerequisites':'熟悉初等行变换，理解零行与非零行。',
  'example':{'title':'两行非零，为什么秩仍然是 1','prompt':'求 A 的秩。先观察两行之间的关系。','latex':r'A=\begin{pmatrix}2&6\\1&3\end{pmatrix}', 'matrices':{'A':[[2,6],[1,3]]},
   'steps':[{'formula':r'R_1=2R_2','reason':'第一行是第二行的两倍，原矩阵的两行并不独立。','check':'2*1=2'}, {'formula':r'A\sim\begin{pmatrix}1&3\\0&0\end{pmatrix}','reason':'先交换两行，再用第一行消去第二行，得到阶梯形。这里的符号表示行等价。'}, {'formula':r'\operatorname{rank}(A)=1','reason':'阶梯形只有一条非零行，因此秩为 1。不是直接数原矩阵的非零行。','check':'rank(A)=1'}]},
  'questions':[{'question':'一个全零的 2×3 矩阵，秩是多少？','options':['0','2','3'],'answer':0,'explanation':'没有非零行，也没有独立信息，秩为 0。'}, {'question':'一个 2×3 矩阵的秩最大是多少？','options':['3','2','6'],'answer':1,'explanation':'秩不超过行数与列数中的较小者，因此最多为 2。'}, {'question':'二阶方阵的行列式不为 0，它的秩是多少？','options':['0','1','2'],'answer':2,'explanation':'二阶可逆方阵满秩，因此秩为 2。'}],
  'faqs':[{'question':'有零元素，就说明秩小于行数吗？','answer':'不是。零元素不等于零行，更不等于行之间相关；例如单位矩阵含零元素但仍满秩。'},{'question':'什么时候可以直接数非零行？','answer':'在已经得到阶梯形时可以这样判断。对任意原矩阵直接数非零行，可能重复计算相关的行。'}],
  'formats':['rank(A) = 1'], 'practice':['rank-02','rank-03','rank-04']
 }
}
