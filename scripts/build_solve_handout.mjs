// Produce a self-contained, editable study handout for A4 browser printing.
// Run after npm ci --prefix frontend. No additional runtime dependencies.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const require = createRequire(join(root, 'frontend/package.json'));
const katex = require('katex');
const dist = dirname(require.resolve('katex'));
const read = path => readFileSync(join(dist,path),'utf8');
const fonts = read('katex.min.css').replace(/url\((fonts\/[^)]+\.woff2)\)[^}]+/g, (_,path) =>
  'url(data:font/woff2;base64,' + readFileSync(join(dist,path)).toString('base64') + ') format("woff2")');
const tex = String.raw;
const math = value => katex.renderToString(value, {displayMode:true, throwOnError:true, strict:'error'});
const lessons = [
  {
    chapter:'行列式', title:'看到倍数关系，先造零',
    goal:'遇到三阶行列式，先看能否用一行消掉另一行的首项。记录哪些操作会改变结果。',
    given:tex`A=\begin{bmatrix}1&2&1\\2&5&4\\0&1&5\end{bmatrix}\qquad\text{求 }\det(A)`,
    steps:[
      ['先消第一列','用第二行减去两倍第一行。三个位置都要做减法，第一行保持原样。',
        tex`R_2\gets R_2-2R_1=(0,1,2)`],
      ['再消第二列','用上一步得到的新第二行继续消元。两次都是倍加操作，行列式保持不变。',
        tex`R_3\gets R_3-R_2=(0,0,3)`],
      ['从对角线读数','矩阵已经化成上三角形。把对角元相乘，再用原矩阵的第一列展开复算。',
        tex`1\cdot1\cdot3=3,\qquad (25-4)-2(10-1)=3`],
    ],
    trap:'若先交换了两行，最后要补回一个负号。把某一行乘 4 则会把行列式乘 4。两种操作的影响要分别记。',
    tryA:'对上面的 A，先交换第一、二行，再把第三行乘 4。新行列式是多少？',
    tryB:'仍用原矩阵 A，求 det(2A⁻¹)。整体倍乘时，一共可以提出几个因子 2？',
    answers:[
      ['新行列式为 −12。交换行使行列式变号，第三行乘 4 又带来一个因子 4。',tex`(-1)\cdot4\cdot3=-12`],
      ['答案为 8/3。三阶矩阵的三行都乘 2，取逆则使原行列式取倒数。',tex`\det(2A^{-1})=2^3\det(A^{-1})=8/3`],
    ],
    link:'交换与倍乘对行列式的影响',
  },
  {
    chapter:'矩阵与初等变换', title:'先定结果尺寸，再按行列配对',
    goal:'看到长方形矩阵相乘，先写出两个尺寸。结果每个格子都要经过同样多次配对。',
    given:tex`A=\begin{bmatrix}1&2&-1\\2&4&-2\end{bmatrix},\quad B=\begin{bmatrix}1&0\\0&1\\3&2\end{bmatrix}\qquad\text{求 }AB\text{ 及其秩}`,
    steps:[
      ['划掉内侧维数','A 的列数等于 B 的行数。每个格子要把三对数分别相乘再求和。',
        tex`(2\times3)(3\times2)\ \longrightarrow\ 2\times2`],
      ['固定 A 第一行','先与 B 第一列做点积，再与第二列做点积。末项负号要保留。',
        tex`c_{11}=1+0-3=-2,\qquad c_{12}=0+2-2=0`],
      ['用倍数关系自查','A 的第二行是第一行的两倍。右乘同一个 B 后仍保持这一关系，且第一行非零。',
        tex`AB=\begin{bmatrix}-2&0\\-4&0\end{bmatrix},\qquad r(AB)=1`],
    ],
    trap:'两行都非零，仍然可能只有一个主元。用第二行减去两倍第一行，检查新第二行是否全零。',
    tryA:'把次序改为 BA。先判断结果的尺寸，再用行之间的关系判断秩。',
    tryB:'把 B 的两列改为 (1,0,1)ᵀ 和 (0,1,2)ᵀ，得到 C。算 AC 并判断它的秩。',
    answers:[
      ['BA 是三阶方阵。第二行和第三行分别是第一行的 2 倍和 7 倍，秩为 1。',tex`BA=\begin{bmatrix}1&2&-1\\2&4&-2\\7&14&-7\end{bmatrix}`],
      ['两列都满足 Av=0，所以 AC 为二阶零矩阵，秩为 0。',tex`(1,2,-1)\,C=(1-1,\ 2-2)=(0,0)`],
    ],
    link:'长方形矩阵也能相乘',
  },
  {
    chapter:'线性方程组', title:'先排除矛盾，再数自由变量',
    goal:'方程很多时，先消去重复约束。左侧系数消掉后，最右边的常数决定这行还能不能成立。',
    given:tex`\begin{cases}x+2y-z=4\\2x+4y-2z=8\\x+y+z=1\end{cases}\qquad\text{求全部解}`,
    steps:[
      ['检查增广列','第二式减去第一式的两倍，得到恒等式。第三式减去第一式，还剩一条独立约束。',
        tex`0=8-2\cdot4=0,\qquad -y+2z=-3`],
      ['挑一个自由变量','三个变量、两个主元。令 z=t，从新方程求 y，再代回第一式求 x。',
        tex`y=3+2t,\qquad x=4-2(3+2t)+t=-2-3t`],
      ['分开位置和方向','取 t=0 得到一个特解。随 t 变化的那一列代回左边应得到零向量。',
        tex`\begin{bmatrix}x\\y\\z\end{bmatrix}=\begin{bmatrix}-2\\3\\0\end{bmatrix}+t\begin{bmatrix}-3\\2\\1\end{bmatrix},\quad t\in\mathbb{R}`],
    ],
    trap:'“找一个特解”时可以选定参数。“求通解”时必须保留全部自由参数。“求基础解系”则要回到对应的齐次方程。',
    tryA:'只把第二式右边的 8 改为 9。写出消元后的矛盾行，并比较两个秩。',
    tryB:'回到原方程组。取 t=−1 写出一个特解，再写出对应齐次方程的一组基。',
    answers:[
      ['第二式消元后得到 0=1，方程组无解。增广列增加了一个主元。',tex`(0,0,0\mid1),\quad r(A)=2,\quad r([A\mid b])=3`],
      ['特解是 (1,1,−1)ᵀ。齐次解空间只有一个自由度，任意非零齐次解都能单独构成一组基。',tex`A(1,1,-1)^\mathsf{T}=b,\qquad A(-3,2,1)^\mathsf{T}=0`],
    ],
    link:'用两个秩识别矛盾方程',
  },
  {
    chapter:'向量与空间', title:'分清拟合系数、投影和残差',
    goal:'题目要找最近的点时，先看最终要交的是系数 x 还是投影 p。两者往往连分量个数都不同。',
    given:tex`A=\begin{bmatrix}1&0\\1&1\\1&2\end{bmatrix},\quad b=\begin{bmatrix}2\\2\\5\end{bmatrix}\qquad\min_x\|Ax-b\|^2`,
    steps:[
      ['写正交条件','令 p=Ax。最近点到 b 的差与 A 的每一列垂直。这里两列独立，正规方程有唯一解。',
        tex`A^\mathsf{T}(b-Ax)=0\quad\Longrightarrow\quad A^\mathsf{T}Ax=A^\mathsf{T}b`],
      ['解出两个系数','用列与列的点积组成左边，列与 b 的点积组成右边。第二行减第一行即可求出第二个系数。',
        tex`\begin{bmatrix}3&3\\3&5\end{bmatrix}x=\binom9{12}\quad\Longrightarrow\quad x=\binom{3/2}{3/2}`],
      ['乘回去，验垂直','算出三维投影和残差。残差各项之和为零，第二项加两倍第三项也是零。',
        tex`p=Ax=\begin{bmatrix}3/2\\3\\9/2\end{bmatrix},\quad b-p=\begin{bmatrix}1/2\\-1\\1/2\end{bmatrix}`],
    ],
    trap:'若直接把 b 在两列上的直线投影相加，会重复计算一部分。本题两列点积为 3，不能套用正交基的简化公式。',
    tryA:'把 b 的三个分量都加 2。利用 A 第一列的结构，直接写出新系数和新残差。',
    tryB:'原题若选 x=(3,0)ᵀ，残差各项之和也为零。它是最小二乘解吗？请用第二列验证。',
    answers:[
      ['第一列全为 1，因此第一个系数加 2 即可。投影也整体上移 2，残差保持不变。',tex`x'=(7/2,3/2)^\mathsf{T},\qquad b'-Ax'=b-Ax`],
      ['这组系数没有通过第二列的正交检查，不能使误差平方和最小。',tex`b-Ax=(-1,-1,2)^\mathsf{T},\qquad -1+2\cdot2=3\ne0`],
    ],
    link:'超定方程组的最小二乘解',
  },
  {
    chapter:'特征值与对角化', title:'遇到重根，转去数独立方向',
    goal:'三角矩阵可以直接读出特征值。判断能不能对角化，还要看每个根能提供多少个线性无关的特征向量。',
    given:tex`A=\begin{bmatrix}3&1&0\\0&3&0\\0&0&-1\end{bmatrix}\qquad\text{判断能否对角化}`,
    steps:[
      ['先读代数重数','沿三角矩阵的对角线写出三个因子。特征值 3 出现两次，−1 出现一次。',
        tex`\det(tI-A)=(t-3)^2(t+1)`],
      ['专门检查重根','解 (A−3I)v=0。右上方的 1 保留下来，所以第二个分量也受到约束。',
        tex`v_2=0,\quad -4v_3=0\quad\Longrightarrow\quad v=(s,0,0)^\mathsf{T}`],
      ['数一共能拼出几列','重根只提供一个独立方向。另一个特征值 −1 也只有一个，无法拼成可逆的三阶 P。',
        tex`\dim E_3+\dim E_{-1}=1+1=2<3`],
    ],
    trap:'向量 (1,0,0)ᵀ 和 (2,0,0)ᵀ 都满足同一个特征方程，但它们成比例。把两者当成两列会让 P 不可逆。',
    tryA:'只把原矩阵的第 1 行第 2 列改为 0。特征值会变吗？现在能否对角化？',
    tryB:'在本页练习 A 得到的对角矩阵上，把第 1 行第 3 列改为 1，记作 M。为 −1 找一个特征向量，再数全部方向。',
    answers:[
      ['三个对角元没变，特征值不变。此时矩阵本身已对角化，3 对应两个独立方向。',tex`E_3=\operatorname{span}\{(1,0,0)^\mathsf{T},(0,1,0)^\mathsf{T}\}`],
      ['这次对 −1 有 4v₁+v₃=0 且 v₂=0。特征值 3 仍然给出两个独立方向，合起来能对角化。',tex`v=(1,0,-4)^\mathsf{T},\qquad Mv=(-1,0,4)^\mathsf{T}=-v`],
    ],
    link:'特征向量不足的三阶矩阵',
  },
  {
    chapter:'二次型', title:'平分交叉项，再检查正定性',
    goal:'看到二次型，先把平方项和交叉项分开。要判断正定，既可以查顺序主子式，也可以配方复核。',
    given:tex`Q(x,y)=2x^2-4xy+5y^2\qquad\text{写对称矩阵并判定正定性}`,
    steps:[
      ['找出两个对称位置','混合项由两个非对角位置共同贡献。每个位置分到 −2，平方项系数原样保留。',
        tex`S=\begin{bmatrix}2&-2\\-2&5\end{bmatrix},\qquad s_{12}+s_{21}=-4`],
      ['逐阶检查','实对称矩阵的顺序主子式全部严格为正时，矩阵正定。这里需要检查两阶。',
        tex`\Delta_1=2>0,\quad\Delta_2=2\cdot5-(-2)^2=6>0`],
      ['配方验证','两项都是非负的平方项，并且只有 x=y=0 时才会同时为零，所以每个非零向量都得到正值。',
        tex`Q(x,y)=2(x-y)^2+3y^2`],
    ],
    trap:'若二阶行列式为零，只能先排除严格正定。想确认半正定，还要说明所有方向的函数值都非负。',
    tryA:'只把原式中 y² 的系数改为 2。试着配方，并找一个非零向量让二次型等于零。',
    tryB:'把原式中 y² 的系数改为 1。分别代入 (1,0) 和 (1,1)，用两个值给出分类。',
    answers:[
      ['配方后非负，沿 x=y 可以取零，所以是半正定。非零向量 (1,1) 就能验证等号。',tex`Q_A=2(x-y)^2,\qquad Q_A(1,1)=0`],
      ['两个方向得到异号值，足以说明二次型不定。',tex`Q_B(1,0)=2,\qquad Q_B(1,1)=2-4+1=-1`],
    ],
    link:'正定判别需要全部顺序主子式',
  },
];

const style = `
@page { size:A4; margin:0 }
* { box-sizing:border-box }
body { margin:0; background:#eff4f1; color:#153837; font:11pt/1.65 "Microsoft YaHei",sans-serif; print-color-adjust:exact }
article { background:white; width:210mm; height:296.4mm; margin:9mm auto; padding:13mm 16mm 11mm; display:flex; flex-direction:column; break-inside:avoid; break-after:page }
article:last-child { break-after:auto }
@media print { body { background:white } article { margin:0 } }
header,footer { display:flex; align-items:center; justify-content:space-between; font-size:9.5pt; letter-spacing:.3pt; color:#426962 }
header { border-bottom:1px solid #a9d5c7; padding-bottom:3mm }
header strong { color:#075e51; font-size:11pt; display:flex; align-items:center; gap:3mm }
header strong::before { content:''; width:3mm; height:3mm; border:1.2mm solid #0b7b66; border-top-color:#edaf43; border-radius:2px; transform:rotate(45deg) }
footer { border-top:1px solid #beddd4; padding-top:3mm; margin-top:auto; font-size:9pt }
a { color:inherit; text-decoration:none }
h1,h2,p { margin:0 }
h1 { font-size:21pt; margin:5mm 0 1.4mm; letter-spacing:-.4pt; line-height:1.45 }
h1 span { font:700 23pt Georgia; margin-right:4mm; color:#087361 }
.lead { color:#40605c; margin-bottom:4.5mm }
.given { background:#edf7f3; border-left:1.2mm solid #167964; padding:3.5mm 4mm; border-radius:1.5mm }
.katex-display { margin:0; font-size:11pt }
.given .katex-display { font-size:12pt }
.step { display:grid; grid-template-columns:8mm 1fr; gap:3mm; margin-top:5mm }
i { background:#e1f3eb; color:#096656; font-size:10pt; text-align:center; width:7mm; height:7mm; line-height:7mm; font-style:normal; font-weight:bold; border-radius:50% }
h2 { font-size:12pt; color:#075e51; margin-bottom:1mm }
.step .katex-display { margin-top:1.8mm }
.warn { margin:5mm 0 4mm; padding:3mm 4mm; background:#fff6e5; color:#684311; border-radius:1.8mm; font-size:10.5pt }
.warn b { margin-right:3mm }
.drill { border-top:1px solid #c9ded7; padding-top:3mm }
.drill h2 { display:flex; justify-content:space-between; align-items:baseline }
.drill h2 a { font-weight:normal; font-size:9pt }
.drill p { font-size:10.5pt; margin:2mm 0; display:flex; gap:2mm }
.drill b,.answer b { color:#087361 }
article.exercise main, .drill { display:flex; flex-direction:column; flex:1 }
.writing { margin:2mm 0 4mm; flex:1; background:repeating-linear-gradient(to bottom,transparent 0,transparent 8.7mm,#b8d4ca 8.7mm,#b8d4ca 9mm) }
.checklist { background:#eff7f4; padding:4mm 5mm; border-radius:2mm; margin-top:4mm }
.checklist p { font-size:10.5pt; margin:1mm 0 }
.checklist b { margin-right:3mm; color:#0d695d }
.answer { padding:4mm 0 3mm; border-top:1px solid #b6d7ce }
.answer h2 { margin-bottom:1.8mm }
.answer h2 span { color:#75928b; font-size:10.5pt; margin-left:3mm; font-weight:normal }
.answer p { margin:1.8mm 0; font-size:10.5pt }
.answer .katex-display { margin:1.5mm 0 2.5mm }
.answer b { margin-right:2.5mm }
`;
const num = n=>String(n).padStart(2,'0');
const page = (index,section,body,foot)=>`<article id="p${index}" class="${index<7?'exercise':'key'}">
  <header><strong>卡点教练</strong><span>线性代数做题指南　 /　 ${section}</span></header>
  <main>${body}</main><footer><span>${foot}</span><b>${num(index)}　/　08</b></footer>
</article>`;
const letters = ['A','B'];
const exercises = lessons.map((l,i)=>page(i+1,l.chapter,`
  <h1><span>${num(i+1)}</span>${l.title}</h1>
  <p class="lead">${l.goal}</p>
  <div class="given">${math(l.given)}</div>
  ${l.steps.map(([label,explain,formula],j)=>`<div class="step">
    <i>${j+1}</i><div><h2>${label}</h2><p>${explain}</p>${math(formula)}</div>
  </div>`).join('')}
  <div class="warn"><b>易错处</b>${l.trap}</div>
  <div class="drill">
    <h2>合上例题，自己试试<a href="#p${i<3?7:8}">做完再看第 ${i<3?7:8} 页 →</a></h2>
    ${[l.tryA,l.tryB].map((q,j)=>`<p><b>${letters[j]}</b>${q}</p>`).join('')}
    <div class="writing"></div>
  </div>`, '回到题库练习　 /　'+l.link)).join('');
const checklist=[
  [
    ['符号','用“换行变号、倍乘提因子、倍加不变”回看自己的每一次行操作。'],
    ['次序','在 AB 和 BA 旁分别写出行列数，任选一格，不看过程重新计算。'],
    ['解集','给一个特解加上任意齐次解，代回原方程，观察右端常数为什么没有改变。'],
  ],[
    ['对象','先遮住结果，指出系数、投影、残差各有几个分量，再比较你的答案。'],
    ['重数','分别写出每个根重复的次数和你找到的独立方向数，再判断 P 能否求逆。'],
    ['举例','给出一个反例就能否定正定。要证明正定，解释为什么每个非零方向都取正值。'],
  ],
];
const answers = [0,3].map((from,i)=>page(7+i,'独立练习参考解答',`
  <h1><span>${i?'04–06':'01–03'}</span>核对答案，回看关键一步</h1>
  <p class="lead">${i?'检查你能否说清每个条件在哪里用到。只算对数值时，可以试着把理由再写一行。':'先找到自己与解答有分歧的第一步。若方法不同，试试代回、求秩或换一种方法验算。'}</p>
  ${lessons.slice(from,from+3).map((l,j)=>`<section class="answer">
    <h2><a href="#p${from+j+1}">${num(from+j+1)}　${l.chapter}</a><span>${l.title}</span></h2>
    ${l.answers.map(([text,formula],k)=>`<p><b>${letters[k]}</b>${text}</p>${math(formula)}`).join('')}
  </section>`).join('')}
  <div class="checklist"><h2>再给自己一分钟</h2>
    ${checklist[i].map(([title,text])=>`<p><b>${title}</b>${text}</p>`).join('')}
  </div>`,'点章节名回到例题　 /　 换一组数字，明天再试一次')).join('');
const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<link rel="icon" href="data:,"><title>卡点教练 · 线性代数做题指南</title>
<!-- KaTeX license
${read('../LICENSE')}
-->
<style>${fonts}\n${style}</style></head><body>${exercises}${answers}</body></html>`;
const out=join(root,'output/pdf');
mkdirSync(out,{recursive:true});
writeFileSync(join(out,'linear-algebra-guide.html'),html);
console.log('Open output/pdf/linear-algebra-guide.html in Chromium and print all 8 A4 pages.');
