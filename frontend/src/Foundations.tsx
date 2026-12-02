import { useState } from 'react';
import { ArrowRight, ExternalLink } from 'lucide-react';
import { MathBlock } from './components';

const foundations=[
  {title:'向量与坐标',lead:'一列数字，可以描述一个位置，也可以记录一组数量。',formula:String.raw`\boldsymbol v=\begin{pmatrix}2\\1\end{pmatrix}=2\begin{pmatrix}1\\0\end{pmatrix}+1\begin{pmatrix}0\\1\end{pmatrix}`,
   points:['在二维坐标系中，(2,1) 表示向右 2、向上 1；箭头从原点出发。','向量加法是对应坐标相加，数乘是每个坐标都乘同一个数。负倍数会反转方向。','坐标必须对应约定好的方向或项目。例如 [2,1] 可以表示买 2 支笔、1 本书，但不能把数量与单价混在同一意义下。'],
   example:'如果笔每支 3 元、书每本 5 元，数量向量 [2,1] 与价格行向量 [3,5] 配对，得到总价 3×2+5×1=11 元。',
   questions:[{question:'向量 (2,1) 加上 (−1,3) 是什么？',options:['(1,4)','(−2,3)','(3,2)'],answer:0,why:'按坐标相加：2−1=1，1+3=4。'}, {question:'将向量 (2,1) 乘以 −2，得到什么？',options:['(0,−1)','(−4,−2)','(4,2)'],answer:1,why:'两个坐标都乘 −2；方向反转，长度变为原来的 2 倍。'}]},
  {title:'线性组合',lead:'把已有向量分别乘一个数，再相加，就得到它们的线性组合。',formula:String.raw`2\begin{pmatrix}1\\0\end{pmatrix}+3\begin{pmatrix}0\\1\end{pmatrix}=\begin{pmatrix}2\\3\end{pmatrix}`,
   points:['系数可以是正数、负数或零。先做数乘，再做向量加法。','两个不共线的平面向量可以组合出平面中任意向量；如果两个向量共线，组合仍在同一直线上。','能否表示与表示是否唯一是两个问题。已有向量之间有线性关系时，同一个结果可能有多组系数。'],
   example:'u=(1,0)、v=(2,0) 都在水平线上。无论怎样调整系数，au+bv 的第二个坐标都是 0，所以无法得到 (0,1)。',
   questions:[{question:'u=(1,0)、v=(2,0)，能组合出 (0,1) 吗？',options:['能，取很大的系数','不能','只有系数为负时能'],answer:1,why:'无论系数怎样取，第二个坐标始终为 0。'}, {question:'u=(1,0)、v=(0,1)，要得到 (−2,3)，系数是多少？',options:['(3,−2)','(2,3)','(−2,3)'],answer:2,why:'−2u+3v=(−2,3)。两个独立方向分别负责横、纵坐标。'}]},
  {title:'矩阵作用于向量',lead:'矩阵乘以列向量，相当于用这个向量的坐标，对矩阵的各列做线性组合。',formula:String.raw`\begin{pmatrix}1&2\\0&1\end{pmatrix}\begin{pmatrix}2\\1\end{pmatrix}=2\begin{pmatrix}1\\0\end{pmatrix}+1\begin{pmatrix}2\\1\end{pmatrix}=\begin{pmatrix}4\\1\end{pmatrix}`,
   points:['第一列告诉你 (1,0) 会去哪里；第二列告诉你 (0,1) 会去哪里。','对于任意 (x,y)，输出就是“x 倍第一列 + y 倍第二列”，也等于按行与列配对求和。','在线性变换下，T(u+v)=T(u)+T(v)，T(cu)=cT(u)。因此知道基向量的去向，就能确定其他向量的去向。'],
   example:'上面的矩阵把 (0,1) 移到 (2,1)，把 (1,0) 留在原处。这是一种剪切。去几何实验拖动两列，观察其他点如何随之变化。',
   questions:[{question:'矩阵 A 乘以 (1,0)ᵀ，结果是什么？',options:['A 的第一行','A 的第一列','A 的行列式'],answer:1,why:'1 倍第一列加 0 倍第二列，结果就是第一列。'}, {question:'A 为 2×3，输入列向量应有几个分量？',options:['2','任意个','3'],answer:2,why:'输入的 3 个分量分别给 A 的三列加权，输出有 2 个分量。'}]},
];

export function Foundations({onGeometry,onConcept}:{onGeometry:()=>void;onConcept:(id:string)=>void}) {
 const [index,setIndex]=useState(0);
 const [answers,setAnswers]=useState<Record<string,number>>({});
 const lesson=foundations[index];
 return <div className="foundations workshop-content"><div className="workshop-heading"><span>从这里补齐基础</span><h2>先知道每个符号在说什么。</h2><p>三节短课依次连接坐标、线性组合与矩阵；可以随时切换。</p></div>
   <nav className="foundation-tabs" aria-label="前置知识选择">{foundations.map((item,i)=><button key={item.title} aria-pressed={index===i} onClick={()=>setIndex(i)}><span>{i+1}</span>{item.title}</button>)}</nav>
   <article className="foundation-lesson"><h3>{lesson.title}</h3><p className="foundation-lead">{lesson.lead}</p><MathBlock value={lesson.formula}/><ol>{lesson.points.map(point=><li key={point}>{point}</li>)}</ol><div className="foundation-example"><strong>放进一个具体例子</strong><p>{lesson.example}</p></div>
     <section className="foundation-checks"><h3>停一下，自己判断</h3>{lesson.questions.map((question,i)=>{const key=`${index}-${i}`,answer=answers[key];return <div className="quiz-item" key={key}><h4>{question.question}</h4><div className="quiz-options">{question.options.map((option,j)=><button key={option} aria-pressed={answer===j} onClick={()=>setAnswers(old=>({...old,[key]:j}))}>{option}</button>)}</div>{answer!==undefined&&<div role="status" className={'quiz-explanation '+(answer===question.answer?'correct':'retry')}><strong>{answer===question.answer?'判断正确':'再想一想'}</strong><p>{question.why}</p></div>}</div>})}</section>
     <div className="workshop-actions">{index<2?<button className="button primary" onClick={()=>setIndex(index+1)}>继续：{foundations[index+1].title}<ArrowRight size={16}/></button>:<button className="button primary" onClick={onGeometry}>去几何实验动手试试<ArrowRight size={16}/></button>}<button className="text-button" onClick={()=>onConcept(index===1?'rank':'matrix-product')}>{index===1?'继续理解线性相关与秩':'查看矩阵乘法讲解'}</button></div>
   </article><p className="workshop-note">这些自测用于检查理解，不计入独立练习成绩；当前作答仅在本页保留。</p>
   <CourseLinks section="foundation"/>
 </div>;
}

export function CourseLinks({section}:{section:'foundation'|'geometry'|'elimination'}) {
 const links=section==='foundation'?[{title:'3Blue1Brown：矩阵与线性变换',description:'带着问题看：矩阵的两列，为什么能决定整个平面的变化？',url:'https://www.3blue1brown.com/lessons/linear-transformations/'}]:section==='geometry'?[{title:'3Blue1Brown：行列式',description:'观察面积缩放、方向翻转，以及平面被压成直线的情形。',url:'https://www.3blue1brown.com/lessons/determinant/'},{title:'3Blue1Brown：矩阵乘法与复合',description:'对照本页实验，解释为什么先后顺序会影响结果。',url:'https://www.3blue1brown.com/lessons/matrix-multiplication/'}]:[{title:'Interactive Linear Algebra：行化简',description:'核对主元、阶梯形、最简阶梯形和增广矩阵的含义。',url:'https://textbooks.math.gatech.edu/ila/row-reduction.html'},{title:'MIT 18.06SC：线性代数',description:'在课程目录选择 Elimination with Matrices，对照讲义、解题视频与独立练习。',url:'https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/'}];
 return <aside className="course-links"><h3>带着问题看课程</h3>{links.map(link=><a key={link.url} href={link.url} target="_blank" rel="noopener noreferrer"><span><strong>{link.title}</strong><small>{link.description}</small></span><ExternalLink size={16}/></a>)}<p>打开原课程页面。本页讲解与练习为自编内容。</p></aside>;
}
