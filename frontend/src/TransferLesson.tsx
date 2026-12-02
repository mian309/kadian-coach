import { useState } from 'react';
import { ArrowRight, BookOpen, Check, ChevronDown, ExternalLink, RotateCcw } from 'lucide-react';
import type { Exercise, Knowledge, KnowledgeExtension, TransferQuestion } from './api';
import { MathBlock } from './components';

function ReasonedExample({example,concept}:{example:KnowledgeExtension['cases'][number];concept:string}) {
  const [count,setCount]=useState(1);
  const id=`transfer-example-${concept}-${example.id}`;
  return <details className="transfer-example"><summary><span><small>进阶例题</small><strong>{example.title}</strong></span><ChevronDown size={18}/></summary><div className="transfer-example-body"><p>{example.prompt}</p><MathBlock value={example.given}/><ol className="transfer-steps" id={id}>{example.steps.slice(0,count).map((step,i)=><li key={i}><span>{i+1}</span><div><MathBlock value={step.formula}/><p>{step.reason}</p></div></li>)}</ol><div className="transfer-example-actions"><span>{count}/{example.steps.length} 步</span>{count<example.steps.length?<button className="button secondary" aria-controls={id} onClick={()=>setCount(n=>n+1)}>继续这道推导<ArrowRight size={15}/></button>:<span className="transfer-done"><Check size={16}/>推导已完整展开</span>}<button className="text-button" onClick={()=>setCount(1)}><RotateCcw size={14}/>重新看这道例题</button></div>{count===example.steps.length&&<div className="transfer-takeaway"><strong>这道题带走什么</strong><p>{example.takeaway}</p></div>}</div></details>;
}

function Choice({question,answer,onAnswer,onReference}:{question:TransferQuestion;answer:number|undefined;onAnswer:(value:number)=>void;onReference:()=>void}) {
  return <><h4>{question.question}</h4><div className="transfer-options">{question.options.map((option,i)=><button key={option} aria-pressed={answer===i} onClick={()=>onAnswer(i)}><span>{String.fromCharCode(65+i)}</span>{option}</button>)}</div>{answer!==undefined&&<div className={'transfer-answer '+(answer===question.answer?'correct':'retry')} role="status"><strong>{answer===question.answer?'判断正确，核对一下理由':'再想一步：哪项条件被忽略了？'}</strong><p>{question.explanation}</p>{question.formula&&<MathBlock value={question.formula}/>}<button className="text-button" onClick={onReference}>回看这一题的依据<BookOpen size={14}/></button></div>}</>;
}

export function TransferLesson({card,exercises,onStart}:{card:Knowledge;exercises:Exercise[];onStart:(id:string)=>void}) {
  const [level,setLevel]=useState('基础');
  const [answers,setAnswers]=useState<Record<string,number>>({});
  const [repair,setRepair]=useState<number>();
  const content=card.extension;
  if(!content)return null;
  const reference=(index:number)=>{
    const element=document.getElementById(`principle-${card.id}-${index}`) as HTMLDetailsElement|null;
    if(element){element.open=true;element.scrollIntoView({block:'start'});element.querySelector('summary')?.focus({preventScroll:true});}
  };
  const shown=content.questions.filter(q=>level==='全部'||q.level===level);
  const correct=content.questions.filter(q=>answers[q.id]===q.answer).length;
  return <div className="transfer-lesson">
    <div className="transfer-intro"><span>继续深入这个知识点</span><h3>{content.title}</h3><p>{content.intro}</p><div className="transfer-outline"><span>{content.principles.length} 组原理</span><span>{content.cases.length} 道进阶例题</span><span>{content.questions.length} 道分层自测</span></div></div>
    <nav className="transfer-jumps" aria-label="深入内容导航">{[['principles','理解原理'],['cases','看完整推导'],['repair','辨析错解'],['questions','分层自测']].map(([id,label])=><button key={id} onClick={()=>document.getElementById(`transfer-${card.id}-${id}`)?.scrollIntoView({block:'start'})}>{label}</button>)}</nav>
    <section id={`transfer-${card.id}-principles`} className="transfer-principles"><h3>为什么可以这样做</h3><p className="transfer-lead">条件、结论、理由放在一起读。</p>{content.principles.map((item,i)=><details key={item.title} id={`principle-${card.id}-${i}`} open={i===0||undefined}><summary><strong>{item.title}</strong><ChevronDown size={17}/></summary><div className="principle-body"><p className="principle-condition"><strong>先确认条件</strong>{item.condition}</p><MathBlock value={item.formula}/><ol>{item.reasoning.map(text=><li key={text}>{text}</li>)}</ol></div></details>)}</section>
    <section id={`transfer-${card.id}-cases`} className="transfer-cases"><h3>把方法用到完整例题里</h3><p className="transfer-lead">先自己想下一步，再逐步展开理由。拓展示例用于理解，不代表诊断器已支持任意同类题目。</p>{content.cases.map(example=><ReasonedExample key={example.id} example={example} concept={card.id}/>)}</section>
    <section id={`transfer-${card.id}-repair`} className="transfer-repair"><span>错解辨析</span><h3>看起来有道理，问题出在哪里？</h3><Choice question={content.repair} answer={repair} onAnswer={setRepair} onReference={()=>reference(content.repair.reference)}/></section>
    <section id={`transfer-${card.id}-questions`} className="transfer-questions"><div className="transfer-quiz-heading"><h3>从会算，到会判断</h3><span role="status">已作答 {Object.keys(answers).length}/{content.questions.length} · 当前答对 {correct}</span></div><p className="transfer-lead">先练基础，再试应用与迁移。作答后显示理由，可以回到原理重新理解。</p><div className="transfer-levels" aria-label="自测难度">{['基础','应用','迁移','全部'].map(value=><button key={value} aria-pressed={level===value} onClick={()=>setLevel(value)}>{value}<span>{value==='全部'?content.questions.length:content.questions.filter(q=>q.level===value).length}</span></button>)}</div><div className="transfer-question-list">{shown.map(q=><article className="transfer-question" key={q.id}><span>{q.level}</span><Choice question={q} answer={answers[q.id]} onAnswer={value=>setAnswers(old=>({...old,[q.id]:value}))} onReference={()=>reference(q.reference)}/></article>)}</div><button className="text-button" onClick={()=>{setAnswers({});setRepair(undefined);}}><RotateCcw size={15}/>重新做本节自测与辨析</button><p className="transfer-disclaimer">即时自测仅帮助理解，不计独立练习成绩。同一知识点内切换分区会保留本页作答；刷新、离开页面或切换知识点后重置。</p></section>
    <section className="transfer-checklist"><h3>做题前，最后检查三件事</h3><ol>{content.checklist.map(item=><li key={item}>{item}</li>)}</ol></section>
    <section className="transfer-practice"><h3>回到题库，独立写一次</h3><p className="transfer-lead">下面是现有基础题，帮助你巩固本节需要的计算与判断。</p>{content.practice.map(id=>{const exercise=exercises.find(item=>item.id===id);return exercise?<button key={id} onClick={()=>onStart(id)}><span><strong>{exercise.title}</strong><small>{exercise.difficulty} · 约 {exercise.minutes} 分钟</small></span><ArrowRight size={18}/></button>:null;})}</section>
    <section className="transfer-sources"><h3>带着问题继续读</h3>{content.sources.map(item=><a key={item.url} href={item.url} target="_blank" rel="noopener noreferrer"><span><strong>Interactive Linear Algebra · {item.title}</strong><small>{item.question}</small></span><ExternalLink size={16}/></a>)}<p>以上链接为英文公开教材。中文讲解、例题和自测为本项目自编；链接供核对原理与延伸阅读。</p></section>
  </div>;
}
