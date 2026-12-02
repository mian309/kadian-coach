"""Original deeper lessons. Numerical verification fixtures are never sent to clients."""
from copy import deepcopy

BASE = 'https://textbooks.math.gatech.edu/ila/'


def source(title, page, question):
    return {'title': title, 'url': BASE+page+'.html', 'question': question}


def question(id, level, prompt, options, answer, explanation, reference):
    return {'id': id, 'level': level, 'question': prompt, 'options': options,
            'answer': answer, 'explanation': explanation, 'reference': reference}


EXTENSIONS = {
 'determinant': {
  'title': '不只会展开，还要会追踪变化',
  'intro': '把行列式与消元、面积联系起来。先明确操作改变了什么，再选择更省力的计算方法。',
  'principles': [
   {'title': '三类行变换，行列式怎样变', 'condition': '对同一个 n 阶方阵做一次初等行变换；倍乘系数非零，加行时两行不同。',
    'formula': r'R_i\leftrightarrow R_j:\ -\det(A)\qquad R_i\leftarrow cR_i:\ c\det(A)\qquad R_i\leftarrow R_i+cR_j:\ \det(A)',
    'reasoning': ['把另一行的倍数加过来，相当于平面中的剪切：边被推斜，但底和高的组合没有改变面积。这个图像帮助理解二阶情形。', '只放大一行，会把对应方向放大同样倍数；交换两行则改变方向的正负。因此“保持秩”不能直接替换成“保持行列式数值”。', '这些规律对任意阶方阵成立。消元时记下换行次数和倍乘系数，最后才能从三角形矩阵追溯原来的行列式。']},
   {'title': '放大一行，和放大整个矩阵不同', 'condition': 'A 是 n 阶方阵；det(cA) 中的 c 乘到了每一行。',
    'formula': r'\det(cA)=c^n\det(A),\qquad \det(AB)=\det(A)\det(B)',
    'reasoning': ['整个矩阵乘 c，相当于 n 行分别乘 c，累计得到 n 个 c。二阶是 c²，三阶是 c³，不能一律只乘一次。', '对于同阶方阵，复合变换的面积或体积倍率相乘；代数上对应 det(AB)=det(A)det(B)。这不要求 AB=BA。', '上三角或下三角方阵的行列式等于对角元素之积。借助行变换，可以把复杂计算整理成这个形状。']},
  ],
  'cases': [
   {'id':'triangular','title':'三阶矩阵：消元比硬展开更清楚','prompt':'计算 det(A)，每一步同时记录行列式是否改变。','given':r'A=\begin{pmatrix}1&2&1\\2&5&3\\0&1&2\end{pmatrix}',
    'steps':[{'formula':r'R_2\leftarrow R_2-2R_1','reason':'先利用第一行把第二行首项消成零。只做倍加，行列式保持不变。'},
      {'formula':r'B=\begin{pmatrix}1&2&1\\0&1&1\\0&1&2\end{pmatrix},\quad\det(B)=\det(A)','reason':'第二行三个元素都要计算：2−2=0，5−4=1，3−2=1。'},
      {'formula':r'R_3\leftarrow R_3-R_2,\quad C=\begin{pmatrix}1&2&1\\0&1&1\\0&0&1\end{pmatrix}','reason':'用新第二行消去第三行的第二个元素，仍然只是倍加。'},
      {'formula':r'\det(A)=\det(C)=1\times1\times1=1','reason':'C 为上三角矩阵，取对角线乘积。全程没有换行或倍乘，所以不需要额外修正。'}],
    'takeaway':'先记录变换对行列式的影响，再读三角形的对角线；不能把任意矩阵的对角线直接相乘。',
    'verification':{'matrices':{'A':[[1,2,1],[2,5,3],[0,1,2]],'B':[[1,2,1],[0,1,1],[0,1,2]],'C':[[1,2,1],[0,1,1],[0,0,1]],'E':[[1,0,0],[-2,1,0],[0,0,1]],'F':[[1,0,0],[0,1,0],[0,-1,1]]},'checks':['E*A=B','F*B=C','det(A)=det(B)=det(C)=1']}},
   {'id':'scaling','title':'乘以 3，为什么会出现 9 倍','prompt':'比较只把第一行乘 3，与把矩阵整体乘 3。','given':r'A=\begin{pmatrix}2&1\\1&2\end{pmatrix}',
    'steps':[{'formula':r'\det(A)=2\times2-1\times1=3','reason':'先确定原来的行列式，作为比较基准。'},
      {'formula':r'B=\begin{pmatrix}6&3\\1&2\end{pmatrix},\quad\det(B)=3\det(A)=9','reason':'只改第一行，只累计一次 3 倍。'},
      {'formula':r'3A=\begin{pmatrix}6&3\\3&6\end{pmatrix}','reason':'整体乘 3 时，第二行也一起放大；它与 B 不是同一个矩阵。'},
      {'formula':r'\det(3A)=3^2\det(A)=27','reason':'二阶矩阵的两个方向各放大 3 倍，面积倍率是 9，原行列式 3 变为 27。'}],
    'takeaway':'先问“乘到了几行”，再判断行列式乘了几次系数。',
    'verification':{'matrices':{'A':[[2,1],[1,2]],'B':[[6,3],[1,2]],'C':[[6,3],[3,6]]},'checks':['det(A)=3','det(B)=9','3*A=C','det(C)=27']}},
  ],
  'questions': [
   question('d1','基础','方阵的两行交换一次，行列式会怎样？',['不变','变为原来的相反数','一定变成 0'],1,'换行改变符号；如果原来就是 0，取相反数后仍为 0。',0),
   question('d2','基础','把一行加上另一行的 4 倍，行列式会怎样？',['变为 4 倍','变为 5 倍','不变'],2,'这是不同两行之间的倍加，保持行列式数值。',0),
   question('d3','应用','A 是二阶方阵且 det(A)=−2，det(3A) 等于多少？',['−6','−18','18'],1,'两行都乘 3，得到 3²×(−2)=−18，符号不能丢。',1),
   question('d4','应用','上三角矩阵的对角元素是 2、−1、3，行列式是多少？',['−6','4','0'],0,'已经是三角形，可以直接算 2×(−1)×3=−6。',1),
   question('d5','迁移','把 A 换行一次得到 B，已知 det(B)=5，det(A) 是多少？',['5','−5','不能确定'],1,'det(B)=−det(A)，所以原矩阵行列式为 −5；反向追踪也要带符号。',0),
   question('d6','迁移','A、B 为同阶方阵，det(A)=2，det(B)=−3。即使 AB≠BA，det(AB) 是多少？',['−1','无法确定','−6'],2,'行列式的乘法性质不要求两个矩阵交换，结果为 2×(−3)。',1),
  ],
  'repair':{'question':'有人把二阶单位矩阵 I 整体乘 2，写出 det(2I)=2det(I)=2。错在哪里？','options':['单位矩阵没有行列式','遗漏了第二行也乘 2','行列式不能为正'],'answer':1,'reference':1,'explanation':'2I 的两个对角元素都为 2，行列式为 4。应使用 det(cA)=cⁿdet(A)，这里 n=2。','formula':r'\det(2I_2)=\det\begin{pmatrix}2&0\\0&2\end{pmatrix}=4', 'verification':{'matrices':{'A':[[1,0],[0,1]]},'checks':['det(2*A)=4','det(A)=1']}},
  'checklist':['先判断是否为方阵，再识别可利用的三角形或零行。','行变换时区分换行、倍乘、倍加，记录系数与符号。','数值算完后再解释面积倍率或可逆性。'],
  'practice':['det-03','det-06'],
  'sources':[source('行列式的定义与性质','determinants-definitions-properties','怎样用行变换追踪行列式，而不把秩不变误当成数值不变？')],
 },
 'matrix-product': {
  'title': '从行列配对，走到变换的复合',
  'intro': '矩阵相乘不只是一种算式。它还记录输入经过哪些处理，以及每一步的先后顺序。',
  'principles':[
   {'title':'为什么 AB 要先做 B','condition':'x 为列向量，B 的列数与 x 的长度一致，A 的列数与 B 的行数一致。','formula':r'(AB)x=A(Bx)',
    'reasoning':['从靠近 x 的位置向外读：先用 B 产生中间向量，再让 A 处理这个结果。书写在左侧的矩阵反而后作用。','结合律允许把括号换成 (AB)x，但没有允许把字母顺序改成 BA。把先拉伸后剪切换成先剪切后拉伸，坐标可能不同。','当维数允许时，矩阵乘法也满足分配律 A(B+C)=AB+AC。分配时应保留左右位置，不能擅自写成 BA+CA。']},
   {'title':'维数和列向量，能提前检查结果','condition':'A 为 m×n，B 的每一列有 n 个元素。','formula':r'B=[b_1\ \cdots\ b_p]\quad\Longrightarrow\quad AB=[Ab_1\ \cdots\ Ab_p]',
    'reasoning':['把 B 的每一列看成一份输入，A 按同一规则分别处理，因此结果每列都是 A 乘上相应的输入列。','这适合批量计算：一列存一份订单，价格放在行向量里，相乘后每个位置对应一份订单的总价。','矩阵不能随便约掉。AB=AC 只有在额外条件成立时才可推出 B=C；若 A 可逆，才能左乘 A⁻¹消去 A。']},
  ],
  'cases':[
   {'id':'composition','title':'同一向量，换顺序得到两个终点','prompt':'A 表示横向剪切，B 把横坐标拉伸两倍，比较 ABx 与 BAx。','given':r'A=\begin{pmatrix}1&1\\0&1\end{pmatrix},\ B=\begin{pmatrix}2&0\\0&1\end{pmatrix},\ x=\begin{pmatrix}1\\1\end{pmatrix}',
    'steps':[{'formula':r'Bx=\begin{pmatrix}2\\1\end{pmatrix}','reason':'先按 B 拉伸横坐标，纵坐标不变。'},
     {'formula':r'ABx=A(Bx)=\begin{pmatrix}3\\1\end{pmatrix}','reason':'再做剪切，把纵坐标加到横坐标：2+1=3。'},
     {'formula':r'Ax=\begin{pmatrix}2\\1\end{pmatrix}','reason':'换顺序时，应从原向量重新出发，先把 1+1 得到 2。'},
     {'formula':r'BAx=B(Ax)=\begin{pmatrix}4\\1\end{pmatrix}\ne ABx','reason':'最后再拉伸，横坐标为 2×2=4。两个终点不同，说明这两个变换不交换。'}],
    'takeaway':'括号可以按结合律移动，矩阵的先后顺序不能随意交换。',
    'verification':{'matrices':{'A':[[1,1],[0,1]],'B':[[2,0],[0,1]],'x':[[1],[1]]},'checks':['B*x=[[2],[1]]','A*B*x=[[3],[1]]','A*x=[[2],[1]]','B*A*x=[[4],[1]]']}},
   {'id':'orders','title':'把三份订单一次算完','prompt':'两种商品单价为 3 元和 5 元，Q 的三列分别是一份订单的商品数量。','given':r'P=\begin{pmatrix}3&5\end{pmatrix},\quad Q=\begin{pmatrix}2&1&0\\1&2&3\end{pmatrix}',
    'steps':[{'formula':r'P_{1\times2}Q_{2\times3}\longrightarrow (PQ)_{1\times3}','reason':'商品种类数都是 2，能够配对；结果保留三份订单的位置。'},
     {'formula':r'(PQ)_{11}=3\times2+5\times1=11','reason':'第一列数量是 2 件和 1 件，总价为 11 元。'},
     {'formula':r'(PQ)_{12}=3\times1+5\times2=13,\quad(PQ)_{13}=3\times0+5\times3=15','reason':'按相同规则逐列计算，不要把三个订单相互混加。'},
     {'formula':r'PQ=\begin{pmatrix}11&13&15\end{pmatrix}','reason':'结果每个元素对应一份订单，而不是商品单价。单位也由“元/件 × 件”变为元。'}],
    'takeaway':'先给行与列赋予具体含义，维数和单位都可以帮助发现配对错误。',
    'verification':{'matrices':{'P':[[3,5]],'Q':[[2,1,0],[1,2,3]]},'checks':['P*Q=[[11,13,15]]','3*2+5=11','3+5*2=13','5*3=15']}},
  ],
  'questions':[
   question('m1','基础','对列向量 x，ABx 中哪个矩阵先作用？',['A','B','无法区分'],1,'先计算最靠近向量的 Bx，再用 A 处理它。',0),
   question('m2','基础','A 为 2×3，B 为 3×4，AB 的形状是？',['3×3','4×2','2×4'],2,'内部维数 3 匹配，外部维数为 2 和 4。',1),
   question('m3','应用','价格行向量 [2,4] 乘数量列向量 [3,1]ᵀ，结果是多少？',['10','14','[6,4]'],0,'2×3+4×1=10，是一个 1×1 的总价结果。',1),
   question('m4','应用','A 为 2×3，B 为 3×2，关于 AB 与 BA 哪项正确？',['都为 2×2','分别为 2×2 和 3×3','BA 不存在'],1,'两个乘法都满足内侧维数条件，但结果形状不同，不能把它们当作同一矩阵。',1),
   question('m5','迁移','已知 AB=AC，以下哪个条件足以保证 B=C？',['A 不是零矩阵','A 的元素都非负','A 是可逆方阵'],2,'左乘 A⁻¹ 后得到 B=C。仅有 A≠0 无法保证消去相同因子。',1),
   question('m6','迁移','在维数合适时，哪一个恒等式总成立？',['(AB)C=A(BC)','AB=BA','(A+B)²=A²+2AB+B²'],0,'结合律成立；交换律一般不成立，最后一个展开式把 AB+BA 擅自写成了 2AB。',0),
  ],
  'repair':{'question':'A≠0 且 AB=AC，有人直接“约去 A”得到 B=C，问题是什么？','options':['矩阵从来不能比较相等','缺少可以消去 A 的条件','乘积一定没有定义'],'answer':1,'reference':1,'explanation':'取 A=diag(1,0)、B=0、C=diag(0,1)，就有 AB=AC=0，但 B≠C。A 会把第二个坐标方向的信息压掉。','formula':r'A=\begin{pmatrix}1&0\\0&0\end{pmatrix},\ B=0,\ C=\begin{pmatrix}0&0\\0&1\end{pmatrix};\ AB=AC=0', 'verification':{'matrices':{'A':[[1,0],[0,0]],'B':[[0,0],[0,0]],'C':[[0,0],[0,1]]},'checks':['A*B=A*C=[[0,0],[0,0]]','rank(A)=1','rank(B)=0','rank(C)=1']}},
  'checklist':['先在矩阵旁标注形状，检查内侧维数。','读 ABx 时从右往左追踪实际输入。','做代数变形时保留因子位置，消去矩阵前先核对可逆等充分条件。'],
  'practice':['product-02','product-05'],
  'sources':[source('矩阵乘法与复合变换','matrix-multiplication','结合律允许改变什么？为什么交换顺序可能得到不同结果？')],
 },
 'row-operation': {
  'title': '消元保留的，是整组方程的解',
  'intro': '把每一次行操作看作对方程的改写。能写出逆操作，才知道没有悄悄丢掉原来的限制。',
  'principles':[
   {'title':'增广列也属于方程','condition':'对线性方程组 Ax=b 的整个增广矩阵 [A|b] 执行合法初等行变换。','formula':r'[A\mid b]\sim[EA\mid Eb]',
    'reasoning':['左侧系数和右侧常数合起来才是一条方程。两条方程相减，常数也必须一起相减；只改左侧就换成了另一道题。','换行能换回来，非零倍乘能除回来，倍加能用相反倍数加回来。正是这些逆操作保证变换前后解集相同。','矩阵本身通常改变，秩和方程组的解集保持；行列式数值是否保持，需要另按变换类型判断。']},
   {'title':'遇到参数，先讨论能不能除','condition':'某一步想把含参数的主元缩放为 1，必须先确认它不为零。','formula':r'(t-1)y=0:\quad t\ne1\ \text{与}\ t=1\ \text{分开讨论}',
    'reasoning':['如果主元是 t−1，直接除以它就默认 t≠1。这样会丢掉 t=1 时的全部可能情形。','在非零分支继续正规消元；在零分支把参数值代回原方程或未除法的矩阵，检查是否出现矛盾行。','0=0 表示这一行没有新增限制；0=c 且 c≠0 表示矛盾。零主元、零行和矛盾行不是同一个概念。']},
  ],
  'cases':[
   {'id':'augmented','title':'从增广矩阵读回两个未知数','prompt':'解 x+y=3、2x+3y=8，同时核对每一步右侧常数。','given':r'\left[\begin{array}{cc|c}1&1&3\\2&3&8\end{array}\right]',
    'steps':[{'formula':r'R_2\leftarrow R_2-2R_1:\quad\left[\begin{array}{cc|c}1&1&3\\0&1&2\end{array}\right]','reason':'增广列也计算 8−2×3=2，不能保留为 8。'},
     {'formula':r'y=2','reason':'第二行已经表示 0x+1y=2，先读出 y。'},
     {'formula':r'R_1\leftarrow R_1-R_2:\quad\left[\begin{array}{cc|c}1&0&1\\0&1&2\end{array}\right]','reason':'用新第二行消去第一行的 y 系数，同时把 3 改为 3−2=1。'},
     {'formula':r'(x,y)=(1,2),\quad1+2=3,\quad2+3\times2=8','reason':'代回原方程，而不是只代回最后一个矩阵，才能额外检查是否曾抄错数。'}],
    'takeaway':'每一步都改整行，最后把结果代回原题。',
    'verification':{'matrices':{'A':[[1,1,3],[2,3,8]],'B':[[1,1,3],[0,1,2]],'C':[[1,0,1],[0,1,2]],'E':[[1,0],[-2,1]],'F':[[1,-1],[0,1]],'M':[[1,1],[2,3]],'x':[[1],[2]]},'checks':['E*A=B','F*B=C','M*x=[[3],[8]]']}},
   {'id':'parameter','title':'含 t 的题，不能一上来就除','prompt':'讨论 x+y=2、x+ty=2 的解。注意 t=1 的分支。','given':r'\left[\begin{array}{cc|c}1&1&2\\1&t&2\end{array}\right]',
    'steps':[{'formula':r'R_2\leftarrow R_2-R_1:\quad\left[\begin{array}{cc|c}1&1&2\\0&t-1&0\end{array}\right]','reason':'只做相减，这一步对所有实数 t 都合法。'},
     {'formula':r't\ne1:\quad y=0,\quad x=2','reason':'在 t−1 非零的分支，才能除以 t−1。此时有唯一解。'},
     {'formula':r't=1:\quad\left[\begin{array}{cc|c}1&1&2\\0&0&0\end{array}\right]','reason':'第二行成为 0=0，不能再据此声称 y=0。只剩一条有效约束。'},
     {'formula':r't=1:\quad(x,y)=(2-s,s),\quad s\in\mathbb R','reason':'把 y 设为任意实数 s，再由 x+y=2 求出 x，得到全部解。'}],
    'takeaway':'参数为零的分支要代回讨论；本例只有唯一解和无穷多解两类，不出现无解。',
    'verification':{'matrices':{'A':[[1,1],[1,1]],'B':[[1,1],[1,3]],'x':[[2],[0]],'v':[[1],[-1]]},'checks':['A*x=[[2],[2]]','B*x=[[2],[2]]','A*v=[[0],[0]]','rank(A)=1','det(B)=2']}},
  ],
  'questions':[
   question('r1','基础','用一条方程减去另一条方程的 2 倍，右侧常数怎么办？',['保持不变','也减去相应常数的 2 倍','一律变成 0'],1,'行变换对应整条等式的运算，增广列必须参与。',0),
   question('r2','基础','哪种操作不属于初等行变换？',['交换两行','某行加另一行的倍数','某行乘 0'],2,'乘 0 不能逆转，可能丢掉原方程的限制。',0),
   question('r3','应用','行 [2,3|8] 减去 2 倍的 [1,1|3]，得到？',['[0,1|2]','[0,1|8]','[0,2|2]'],0,'三列依次为 2−2=0、3−2=1、8−6=2。',0),
   question('r4','应用','消元后出现 [0,0|5]，代表什么？',['一个自由变量','方程组无解','两个未知数均为 0'],1,'它代表 0x+0y=5，是不可能成立的矛盾。',1),
   question('r5','迁移','由 (t−1)y=0 直接写出 y=0，漏掉了什么？',['t=0 时的讨论','y 是列向量的条件','t=1 时不能除以 t−1'],2,'t=1 时原式为 0=0，对 y 没有限制，须结合其他方程继续判断。',1),
   question('r6','迁移','R₂←R₂+3R₁ 的逆操作是哪一个？',['R₂←R₂−3R₁','R₁←R₁−3R₂','R₂←0R₂'],0,'来源行 R₁ 在原操作中未变，用相反倍数即可恢复旧 R₂。',0),
  ],
  'repair':{'question':'某同学做 R₂←R₂−2R₁，把 [2,3|8] 改成 [0,1|8]。首要问题是什么？','options':['不能消去第一列','忘记对增广列做同样的运算','必须先交换两行'],'answer':1,'reference':0,'explanation':'若 R₁=[1,1|3]，右侧应为 8−2×3=2；保留 8 会改变方程组的解集。','formula':r'[2,3\mid8]-2[1,1\mid3]=[0,1\mid2]', 'verification':{'matrices':{'A':[[1,1,3],[2,3,8]],'E':[[1,0],[-2,1]]},'checks':['E*A=[[1,1,3],[0,1,2]]']}},
  'checklist':['说明每一步的目标行、来源行和倍数。','整行包含增广列；含参数的除法先判断分母是否为零。','把最简矩阵读回方程，并代回原式核对。'],
  'practice':['row-02','row-05'],
  'sources':[source('行化简与增广矩阵','row-reduction','哪些操作保持方程组的解？矛盾行表示什么？'),source('参数形式','parametric-form','怎样把自由变量写进全部解，而不是只写一个例子？')],
 },
 'invertibility': {
  'title': '可逆，意味着每份信息都能找回',
  'intro': '把“行列式非零”接到方程组的唯一解，再用实际乘法检查候选逆矩阵。',
  'principles':[
   {'title':'方阵可逆的几种说法','condition':'A 是 n×n 实方阵。下列条件在这个范围内等价。','formula':r'A\text{ 可逆}\iff\det(A)\ne0\iff\operatorname{rank}(A)=n\iff Ax=0\text{ 只有零解}',
    'reasoning':['如果 Ax=0 有非零解 v，那么 x 和 x+v 会产生相同输出。不同输入被混在一起，就无法唯一还原。','可逆时，Ax=b 对每一个 b 都有唯一解；这里的“每一个”很重要。一个非方阵对某个 b 有唯一解，不代表它有通常的双侧逆。','消元到单位矩阵，意味着每列都有主元；没有自由变量，也没有丢失的方向。这是行列式、秩和唯一解相接的地方。']},
   {'title':'逆矩阵要放在正确的一侧','condition':'A 可逆；矩阵乘法维数匹配。','formula':r'Ax=b\Rightarrow x=A^{-1}b,\qquad (AB)^{-1}=B^{-1}A^{-1}',
    'reasoning':['解 Ax=b 时，在等式两侧同时左乘 A⁻¹，使 A⁻¹A 挨在一起。不能把 A⁻¹ 移到 b 的右边。','撤销复合变换要倒着来：先撤销最后做的 A，再撤销最先做的 B，因此 (AB)⁻¹ 的字母顺序反转。这里 A、B 必须都是同阶可逆方阵。','求解方程不一定非要先求完整逆矩阵；消元通常更直接。学习逆矩阵的价值，是理解还原与唯一性，并有方法验证候选结果。']},
  ],
  'cases':[
   {'id':'inverse-solve','title':'用增广单位矩阵，把逆矩阵求出来','prompt':'对 [A|I] 做行变换，再用得到的逆解 Ax=b。','given':r'A=\begin{pmatrix}1&1\\0&1\end{pmatrix},\quad b=\begin{pmatrix}5\\2\end{pmatrix}',
    'steps':[{'formula':r'[A\mid I]=\left[\begin{array}{cc|cc}1&1&1&0\\0&1&0&1\end{array}\right]','reason':'右侧写单位矩阵，记录左侧所有行变换的累积效果。'},
     {'formula':r'R_1\leftarrow R_1-R_2:\quad\left[\begin{array}{cc|cc}1&0&1&-1\\0&1&0&1\end{array}\right]','reason':'左右两块都要做同一行操作，左块成为 I。'},
     {'formula':r'A^{-1}=\begin{pmatrix}1&-1\\0&1\end{pmatrix},\quad AA^{-1}=A^{-1}A=I','reason':'右块就是把 A 还原到 I 的矩阵。乘回原矩阵可以检查结果。'},
     {'formula':r'x=A^{-1}b=\begin{pmatrix}3\\2\end{pmatrix},\quad Ax=\begin{pmatrix}5\\2\end{pmatrix}','reason':'逆矩阵在 b 的左侧。最后代回 Ax=b，确认没有乘错顺序。'}],
    'takeaway':'对 [A|I] 的操作必须覆盖整行；左块化为 I 后才能把右块认作 A⁻¹。',
    'verification':{'matrices':{'A':[[1,1],[0,1]],'B':[[1,-1],[0,1]],'b':[[5],[2]],'x':[[3],[2]],'M':[[1,1,1,0],[0,1,0,1]]},'checks':['B*M=[[1,0,1,-1],[0,1,0,1]]','inv(A)=B','A*B=B*A=[[1,0],[0,1]]','B*b=x','A*x=b']}},
   {'id':'reverse-order','title':'撤销两个变换，顺序必须反过来','prompt':'已知两个可逆矩阵，求 (AB)⁻¹，并用乘回去的方式验证。','given':r'A=\begin{pmatrix}1&1\\0&1\end{pmatrix},\quad B=\begin{pmatrix}2&0\\0&1\end{pmatrix}',
    'steps':[{'formula':r'AB=\begin{pmatrix}2&1\\0&1\end{pmatrix}','reason':'先算原来的复合矩阵，后面用它检查。'},
     {'formula':r'A^{-1}=\begin{pmatrix}1&-1\\0&1\end{pmatrix},\quad B^{-1}=\begin{pmatrix}1/2&0\\0&1\end{pmatrix}','reason':'分别撤销剪切和横向拉伸，两个逆都存在。'},
     {'formula':r'(AB)^{-1}=B^{-1}A^{-1}=\begin{pmatrix}1/2&-1/2\\0&1\end{pmatrix}','reason':'书写顺序反过来，才能让 A⁻¹A、B⁻¹B 在组合时正确消去。'},
     {'formula':r'(AB)(B^{-1}A^{-1})=I','reason':'按结合律先配对 BB⁻¹，再配对 AA⁻¹；也可直接做二阶乘法核对。'}],
    'takeaway':'先做 B 再做 A；还原时先做 A⁻¹再做 B⁻¹。作用顺序与书写顺序要分清。',
    'verification':{'matrices':{'A':[[1,1],[0,1]],'B':[[2,0],[0,1]]},'checks':['A*B=[[2,1],[0,1]]','inv(A)=[[1,-1],[0,1]]','inv(B)=[[1/2,0],[0,1]]','inv(A*B)=inv(B)*inv(A)=[[1/2,-1/2],[0,1]]','A*B*inv(B)*inv(A)=[[1,0],[0,1]]']}},
  ],
  'questions':[
   question('i1','基础','对 n 阶方阵，哪项足以判断可逆？',['秩为 n','至少一个元素非零','矩阵对称'],0,'方阵满秩与可逆等价；非零或对称都不够。',0),
   question('i2','基础','若 A 可逆，Ax=0 有多少个解？',['无解','只有零解','无穷多解'],1,'左乘 A⁻¹ 得 x=0；零向量也确实满足原式。',0),
   question('i3','应用','求 A 的逆时，把 [A|I] 化成 [I|C]，C 是什么？',['Aᵀ','A 本身','A⁻¹'],2,'合法行变换把左块还原为 I，右块记录相同操作，得到逆矩阵。',1),
   question('i4','应用','A 是二阶对角矩阵 diag(2,4)，它的逆是？',['diag(1/2,1/4)','diag(−2,−4)','diag(4,2)'],0,'分别取非零对角元素的倒数，乘回去两个对角元素都为 1。',1),
   question('i5','迁移','A、B 都是同阶可逆方阵，(AB)⁻¹ 等于？',['A⁻¹B⁻¹','B⁻¹A⁻¹','A⁻¹+B⁻¹'],1,'撤销复合变换要反转顺序；一般不能把 A⁻¹B⁻¹当成正确结果。',1),
   question('i6','迁移','对于 n 阶方阵 A，发现非零 v 满足 Av=0，可推出什么？',['A 可逆','A 的每个元素都是 0','A 不可逆'],2,'A 将不同输入 0 与 v 映成同一输出，无法唯一还原。',0),
  ],
  'repair':{'question':'有人认为“不可逆方阵的 Ax=b 一定无解”。哪一个反例能否定它？','options':['取 A=diag(1,0)，b=(2,0)ᵀ','取 A=I，b=(2,0)ᵀ','仅说行列式可能为负'],'answer':0,'reference':0,'explanation':'这个 A 不可逆，但方程要求 x₁=2，对 x₂没有限制，因此有无穷多解。不可逆不等于所有右端项都无解。','formula':r'A=\begin{pmatrix}1&0\\0&0\end{pmatrix},\quad x=\begin{pmatrix}2\\s\end{pmatrix},\quad Ax=\begin{pmatrix}2\\0\end{pmatrix}', 'verification':{'matrices':{'A':[[1,0],[0,0]],'x':[[2],[0]],'y':[[2],[3]]},'checks':['det(A)=0','A*x=A*y=[[2],[0]]']}},
  'checklist':['先检查是方阵，再核对行列式、秩或齐次解条件。','解 Ax=b 使用左乘；求复合矩阵的逆反转顺序。','候选逆乘回去检查单位矩阵，候选解代回原方程。'],
  'practice':['inverse-01','det-07'],
  'sources':[source('矩阵的逆','matrix-inverses','为什么 [A|I] 的左右两块必须一起变换？'),source('可逆矩阵定理','invertible-matrix-thm','满秩、唯一解和可逆在什么范围内等价？')],
 },
 'rank': {
  'title': '从独立信息，读出解的自由程度',
  'intro': '秩不是解的个数。先看方程组有没有矛盾，再看还剩多少个变量可以自由选择。',
  'principles':[
   {'title':'为什么是未知数个数减去秩','condition':'A 为 m×n 实矩阵。n 是列数，也就是未知数的个数。','formula':r'\operatorname{rank}(A)+\dim\operatorname{Nul}(A)=n',
    'reasoning':['阶梯形中每个主元对应一个主变量，没有主元的列对应自由变量，因此有 n−rank(A) 个自由变量。','零空间 Nul(A) 指所有满足 Ax=0 的向量组成的集合；它的维数就是齐次方程中独立的自由方向数。','若 Ax=b 相容，取一组特解 xₚ，其他解 x 与它的差满足 A(x−xₚ)=0，所以全部解可写成“特解加齐次解”。无解时不能只凭 n−r 就声称存在一族解。']},
   {'title':'判断解的情况，需要两个秩','condition':'A 为 m×n，增广矩阵 [A|b] 有 n+1 列，但未知数仍然只有 n 个。','formula':r'\begin{cases}r(A)<r([A\mid b])&\text{无解}\\r(A)=r([A\mid b])=n&\text{唯一解}\\r(A)=r([A\mid b])<n&\text{无穷多解}\end{cases}',
    'reasoning':['如果增广列带来了新的主元，就出现左侧全零、右侧非零的矛盾行，因此无解。','两个秩相等说明没有矛盾。此时每个未知数都有主元就唯一；还有自由变量则可沿自由方向产生无穷多解。','换右端项 b 可能改变相容性，但不会改变 A 的秩。不能看到相同系数矩阵，就断定两组方程的解型相同。']},
  ],
  'cases':[
   {'id':'free-variable','title':'两条方程、三个未知数，怎样写全所有解','prompt':'解这个二元约束、三未知数的方程组，找到自由方向。','given':r'\left[\begin{array}{ccc|c}1&2&1&3\\0&1&1&1\end{array}\right]',
    'steps':[{'formula':r'r(A)=r([A\mid b])=2,\quad n=3','reason':'两个主元位于第一、第二列，没有矛盾行。三个未知数中有一个自由变量。'},
     {'formula':r'x_3=s,\quad x_2=1-s','reason':'把非主元列对应的 x₃设为任意实数，再由第二行读出 x₂。'},
     {'formula':r'x_1=3-2(1-s)-s=1+s','reason':'代入第一行时保留括号，两个负号和最后的 −s 都不能漏。'},
     {'formula':r'x=\begin{pmatrix}1\\1\\0\end{pmatrix}+s\begin{pmatrix}1\\-1\\1\end{pmatrix},\quad s\in\mathbb R','reason':'第一项是一个特解，第二项是齐次解。自由方向乘 A 后为零，所以沿它移动不会改变右端项；任意实数 s 都给出原方程的一组解。'}],
    'takeaway':'自由变量数是 3−2=1。只写 s=0 对应的一组数，并没有给出全部解。',
    'verification':{'matrices':{'A':[[1,2,1],[0,1,1]],'M':[[1,2,1,3],[0,1,1,1]],'p':[[1],[1],[0]],'v':[[1],[-1],[1]]},'checks':['rank(A)=rank(M)=2','A*p=[[3],[1]]','A*v=[[0],[0]]']}},
   {'id':'same-a','title':'系数不变，右端项决定有没有矛盾','prompt':'同一个 A，分别搭配两种右端项，比较解的情况。','given':r'A=\begin{pmatrix}1&2\\2&4\end{pmatrix},\quad b=\begin{pmatrix}3\\6\end{pmatrix},\quad c=\begin{pmatrix}3\\7\end{pmatrix}',
    'steps':[{'formula':r'r(A)=1','reason':'第二行是第一行的两倍，只有一条独立的系数约束。'},
     {'formula':r'[A\mid b]\sim\left[\begin{array}{cc|c}1&2&3\\0&0&0\end{array}\right]','reason':'常数也满足相同倍数关系，消元没有矛盾。'},
     {'formula':r'Ax=b:\quad(x_1,x_2)=(3-2s,s),\quad s\in\mathbb R','reason':'两个秩均为 1，小于未知数个数 2，存在一个自由变量。'},
     {'formula':r'[A\mid c]\sim\left[\begin{array}{cc|c}1&2&3\\0&0&1\end{array}\right],\quad r([A\mid c])=2','reason':'换成 c 后，第二行表示 0=1。增广秩大于系数秩，这一组无解。'}],
    'takeaway':'“A 不满秩”只说明约束不独立；要区分无解和无穷多解，还必须检查增广列。',
    'verification':{'matrices':{'A':[[1,2],[2,4]],'B':[[1,2,3],[2,4,6]],'C':[[1,2,3],[2,4,7]],'E':[[1,0],[-2,1]],'p':[[3],[0]],'v':[[-2],[1]]},'checks':['rank(A)=rank(B)=1','rank(C)=2','E*B=[[1,2,3],[0,0,0]]','E*C=[[1,2,3],[0,0,1]]','A*p=[[3],[6]]','A*v=[[0],[0]]']}},
  ],
  'questions':[
   question('k1','基础','A 有 5 列、秩为 3，Ax=0 有几个自由变量？',['2','3','5'],0,'未知数个数为列数 5，因此自由变量数为 5−3=2。',0),
   question('k2','基础','增广矩阵最后一列是否代表多出一个未知数？',['是','不是，它记录右端项','只有方阵时是'],1,'未知数仍由系数矩阵的列数决定，右端项不是待求变量。',1),
   question('k3','应用','A 为 2×3，r(A)=r([A|b])=2，Ax=b 有多少解？',['无解','唯一解','无穷多解'],2,'方程相容，但未知数有 3 个、只有 2 个主元，因此还有 1 个自由变量。',1),
   question('k4','应用','r(A)=1，r([A|b])=2，能否继续寻找参数形式的解？',['不能，方程组无解','能，有 1 个自由变量','能，有唯一解'],0,'先比较两个秩。增广秩更大已经说明矛盾，不能跳过相容性判断。',1),
   question('k5','迁移','Ax=b 相容，A 有 4 列、秩为 2，解集有几个独立自由方向？',['4','2','0'],1,'相容前提满足，独立自由方向数是 4−2=2，而不是解的总个数。',0),
   question('k6','迁移','同一个 A 配上不同右端项，可能一组无解、另一组有解吗？',['不可能，因为秩相同','只有 A 可逆时可能','可能，增广秩可以不同'],2,'A 的秩固定，但增广列是否引入矛盾取决于右端项。',1),
  ],
  'repair':{'question':'A 为 2×3 且秩为 2，有人说“已经满行秩，所以 Ax=b 总有唯一解”。哪里不对？','options':['2×3 矩阵不能计算秩','满行秩就等于存在通常的逆矩阵','忽略了三个未知数中仍有一个自由变量'],'answer':2,'reference':0,'explanation':'满行秩保证每个二维 b 都有解，但列数为 3，仍有 3−2=1 个自由变量。这里是有无穷多解，不是唯一解。','formula':r'A=\begin{pmatrix}1&0&0\\0&1&0\end{pmatrix},\quad Ax=b\Rightarrow x=(b_1,b_2,s)^T', 'verification':{'matrices':{'A':[[1,0,0],[0,1,0]],'p':[[2],[3],[0]],'v':[[0],[0],[1]]},'checks':['rank(A)=2','A*p=[[2],[3]]','A*v=[[0],[0]]']}},
  'checklist':['标出未知数个数 n，不能把增广列算进去。','先比较 r(A) 与 r([A|b])，确定是否有解。','有解后再算 n−r(A)，写出参数形式并代回核对。'],
  'practice':['rank-03','rank-04'],
  'sources':[source('秩定理','rank-thm','列数、主元数与自由变量数怎样相加？'),source('方程组的解集','solution-sets','为什么非齐次解能写成特解加齐次解？')],
 },
}


def public_extension(concept):
    content=deepcopy(EXTENSIONS[concept])
    for example in [*content['cases'],content['repair']]:
        example.pop('verification',None)
    return content
