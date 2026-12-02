import { useState } from 'react';
import { ArrowRight, Check, Copy, RotateCcw, ChevronDown, FlaskConical } from 'lucide-react';
import { MathBlock } from './components';
import type { Exercise, Knowledge, Session } from './api';
import { latestAttempts } from './review';

export function ChapterPath({knowledge,exercises,records,onSelect}:{knowledge:Knowledge[];exercises:Exercise[];records:Session[];onSelect:(id:string)=>void}) {
  const done=new Set(latestAttempts(records).filter(r=>r.diagnosis.status==='verified').map(r=>r.exercise_id));
  return <details className="chapter-path"><summary><span>本章学习路线</span><small>已核验 {done.size} / {exercises.length} 道自主练习</small><ChevronDown size={18}/></summary><div className="path-stages">{knowledge.map((card,index)=>{
    const related=exercises.filter(e=>e.concept_id===card.id);
    const count=related.filter(e=>done.has(e.id)).length;
    return <button key={card.id} onClick={()=>onSelect(card.id)}><span className="path-number">{index+1}</span><h3>{related[0]?.topic}</h3><p>{card.lesson?.aims[0]||card.title}</p><span className="path-progress">核验完成 {count}/{related.length}</span><span className="path-track"><i style={{width:`${related.length?count/related.length*100:0}%`}}/></span></button>;
  })}</div><p className="path-disclaimer">路线供安排学习顺序，知识点随时可进入；核验完成不等同于独立掌握。</p></details>;
}

function ConceptExperiment({concept}:{concept:string}) {
  const [k,setK]=useState(1);
  if(['rank','invertibility'].includes(concept))return <section className="concept-experiment"><span className="lesson-kicker"><FlaskConical size={15}/> 一次观察，连接两个概念</span><h3>什么时候，两行会变成同一份信息？</h3><p>改变右下角元素 t，观察行列式、可逆性与秩之间的联系。</p><label htmlFor="rank-experiment">t = {k}<input id="rank-experiment" aria-label="改变相关性参数 t" type="range" min={0} max={6} step={1} value={k} onChange={e=>setK(Number(e.target.value))}/></label><div className="experiment-output" aria-live="polite"><MathBlock value={`A=\\begin{pmatrix}1&2\\\\2&${k}\\end{pmatrix},\\quad\\det(A)=${k-4}`}/><p>{k===4?'第二行是第一行的两倍：行列式为 0，不可逆，秩为 1。':'两行不成比例：行列式非零，可逆，秩为 2。'}</p></div><small>这里讨论的是给定的二阶方阵，不是所有矩阵的通用数值判断器。</small></section>;
  if(!['determinant','row-operation'].includes(concept))return null;
  const determinant=concept==='determinant';
  return <section className="concept-experiment"><div><span className="lesson-kicker"><FlaskConical size={15}/> 换一个数，观察变化</span><h3>{determinant?'两个乘积，怎样决定行列式？':'同一个倍数，要作用到整行。'}</h3><p>{determinant?'改变右上角元素 t，观察行列式怎样随之改变。':'改变倍数 k，观察第二行两个元素如何一起变化。'}</p></div><label htmlFor="experiment-value">{determinant?'t':'k'} = {k}<input id="experiment-value" aria-label={determinant?'改变矩阵元素 t':'改变行变换倍数 k'} type="range" min={-3} max={determinant?9:3} step={1} value={k} onChange={e=>setK(Number(e.target.value))}/></label><div className="experiment-output" aria-live="polite">{determinant?<><MathBlock value={`A=\\begin{pmatrix}2&${k}\\\\1&3\\end{pmatrix}`}/><MathBlock value={`\\det(A)=2\\times3-(${k})\\times1=${6-k}`}/></>:<><MathBlock value={`\\begin{pmatrix}1&2\\\\3&7\\end{pmatrix}\\xrightarrow{R_2\\leftarrow R_2-kR_1}\\begin{pmatrix}1&2\\\\${3-k}&${7-2*k}\\end{pmatrix}`}/><p>第二行：3 − ({k}) × 1 = {3-k}；7 − ({k}) × 2 = {7-2*k}</p></>}</div><small>独立教学实验，不替代当前练习的推导。</small></section>;
}

export function DeepLesson({card,exercises,onStart}:{card:Knowledge;exercises:Exercise[];onStart:(id:string)=>void}) {
  const [revealed,setRevealed]=useState(1);
  const [answers,setAnswers]=useState<Record<number,number>>({});
  const [copyNote,setCopyNote]=useState('');
  const content=card.lesson;
  if(!content)return null;
  const copy=async(value:string)=>{
    try{await navigator.clipboard.writeText(value);setCopyNote('格式已复制，请替换为你的题目数值。');}
    catch{setCopyNote('请选中文本手动复制。');}
  };
  return <div className="deep-lesson"><nav className="lesson-jumps" aria-label="本节内容导航">{[["example","分步例题"],["quiz","巩固自测"],["faq","常见疑问"]].map(([id,label])=><button key={id} onClick={()=>document.getElementById(id+"-"+card.id)?.scrollIntoView({block:"start"})}>{label}</button>)}</nav>
    <section className="learning-goals"><h3>这一节，要学会什么</h3><ul>{content.aims.map(aim=><li key={aim}><Check size={16}/>{aim}</li>)}</ul><p><strong>先备知识：</strong>{content.prerequisites}</p></section>
    <section className="worked-example" id={"example-"+card.id}><div className="deep-heading"><div><span className="lesson-kicker">完整例题 · 逐步展开</span><h3>{content.example.title}</h3></div><span>{revealed}/{content.example.steps.length} 步</span></div><p>{content.example.prompt}</p><div className="example-given"><MathBlock value={content.example.latex}/></div><ol className="worked-steps">{content.example.steps.slice(0,revealed).map((step,index)=><li key={index}><span>{index+1}</span><div><MathBlock value={step.formula}/><p>{step.reason}</p></div></li>)}</ol><div className="example-actions">{revealed<content.example.steps.length?<button className="button secondary" onClick={()=>setRevealed(n=>n+1)}>展开下一步<ArrowRight size={16}/></button>:<span className="example-complete"><Check size={16}/>例题已展开，接下来由你练习。</span>}<button className="text-button" onClick={()=>setRevealed(1)}><RotateCcw size={14}/>从第一步再看</button></div></section>
    <ConceptExperiment concept={card.id}/>
    <section className="consolidation" id={"quiz-"+card.id}><div className="deep-heading"><div><span className="lesson-kicker">巩固理解</span><h3>换个问法，你还会判断吗？</h3></div><span>已作答 {Object.keys(answers).length}/{content.questions.length}</span></div><p>即时自测可以反复尝试，不计入独立练习成绩。</p><div className="quiz-list">{content.questions.map((question,index)=>{
      const answer=answers[index];const answered=answer!==undefined;
      return <article key={question.question} className="quiz-item"><h4>{index+1}. {question.question}</h4><div className="quiz-options">{question.options.map((option,i)=><button key={option} aria-pressed={answer===i} onClick={()=>setAnswers(old=>({...old,[index]:i}))}><span>{String.fromCharCode(65+i)}</span>{option}</button>)}</div>{answered&&<div className={'quiz-explanation '+(answer===question.answer?'correct':'retry')} role="status"><strong>{answer===question.answer?'判断正确':'再看看依据'}</strong><p>{question.explanation}</p></div>}</article>;
    })}</div><button className="text-button" onClick={()=>setAnswers({})}><RotateCcw size={14}/>重新做这组自测</button></section>
    <section className="lesson-faq" id={"faq-"+card.id}><h3>常见疑问，放在这里说清楚</h3>{content.faqs.map(item=><details key={item.question}><summary>{item.question}<ChevronDown size={16}/></summary><p>{item.answer}</p></details>)}</section>
    <section className="notation-guide"><h3>把思路写进工作台</h3><p>以下是格式示例，请替换为你正在练习的题目数值。</p>{content.formats.map(format=><div key={format}><code>{format}</code><button aria-label={'复制格式 '+format} onClick={()=>void copy(format)}><Copy size={16}/></button></div>)}<small role="status">{copyNote}</small></section>
    <section className="related-practice"><div className="deep-heading"><h3>带着这个概念，练一练</h3><span>真实题库入口</span></div>{content.practice.map(id=>{const exercise=exercises.find(e=>e.id===id);return exercise?<button key={id} onClick={()=>onStart(id)}><div><strong>{exercise.title}</strong><small>{exercise.difficulty} · 约 {exercise.minutes} 分钟</small></div><ArrowRight size={18}/></button>:null;})}</section>
  </div>;
}
