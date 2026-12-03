import { useState } from 'react';
import { ArrowRight, BookOpen, RotateCcw } from 'lucide-react';
import type { Exercise, Knowledge } from './api';
import { MathBlock } from './components';
import { CHAPTERS, chapterOf, type CourseLessonData } from './course';
import { CourseExperiment } from './CourseExperiments';
import { MisconceptionCard } from './MisconceptionCard';

export function ChapterPicker({value,onChange,label}:{value:string;onChange:(id:string)=>void;label:string}) {
  return <nav className="course-chapter-picker" aria-label={label}><button aria-pressed={value==='all'} onClick={()=>onChange('all')}>全部章节</button>{CHAPTERS.map(c=><button key={c.id} aria-pressed={value===c.id} onClick={()=>onChange(c.id)}><span>{c.number}</span>{c.title}</button>)}</nav>;
}

export function CourseMap({knowledge,exercises,onSelect}:{knowledge:Knowledge[];exercises:Exercise[];onSelect:(id:string)=>void}) {
  return <details className="course-map"><summary>六章学习地图 <span>{knowledge.length} 个知识点 · {exercises.length} 道练习</span></summary><div className="course-map-grid">{CHAPTERS.map(chapter=>{const topics=knowledge.filter(k=>chapterOf(k.id,k.chapter_id)===chapter.id);return <section key={chapter.id}><h3><span>{chapter.number}</span>{chapter.title}</h3><p>{chapter.summary}</p>{topics.map(k=><button key={k.id} onClick={()=>onSelect(k.id)}>{k.title}<ArrowRight size={13}/></button>)}</section>;})}</div><p className="course-map-note">章节编号用于组织内容；具体学习顺序还会考虑前置知识。学校考纲可能不同，请在计划中选择本次考试范围。</p></details>;
}

function Worked({example}:{example:CourseLessonData['examples'][number]}) {
  const [shown,setShown]=useState(1);
  return <section className="course-worked"><header><h3>{example.title}</h3><span>{shown}/{example.steps.length} 步</span></header><p>{example.prompt}</p><ol>{example.steps.slice(0,shown).map((step,i)=><li key={i}><span>{i+1}</span><div><MathBlock value={step.latex}/><p>{step.explanation}</p></div></li>)}</ol>{shown===example.steps.length&&<p className="course-takeaway">{example.conclusion}</p>}<div className="exam-actions">{shown<example.steps.length&&<button className="button secondary" onClick={()=>setShown(v=>v+1)}>展开下一步 <ArrowRight size={15}/></button>}<button className="text-button" onClick={()=>setShown(1)}><RotateCcw size={14}/>重新推一遍</button></div></section>;
}

export function CourseLesson({card,knowledge,exercises,onSelect,onStart}:{card:Knowledge;knowledge:Knowledge[];exercises:Exercise[];onSelect:(id:string)=>void;onStart:(id:string)=>void}) {
  const content=card.course!;
  const [tab,setTab]=useState<'understand'|'work'|'practice'>('understand');
  return <div className="lesson-detail course-lesson"><header className="lesson-intro"><span className="lesson-kicker">{CHAPTERS.find(c=>c.id===card.chapter_id)?.title} · {card.section}</span><h2>{card.title}</h2><p>{content.intro}</p><MathBlock value={content.formula}/></header>
    <nav className="lesson-mode" aria-label="课程讲解分区">{([{id:'understand',label:'理解与条件'},{id:'work',label:'例题与实验'},{id:'practice',label:'回忆与练习'}] as const).map(item=><button key={item.id} aria-pressed={tab===item.id} onClick={()=>setTab(item.id)}>{item.label}</button>)}</nav>
    <section hidden={tab!=='understand'}>{card.misconception&&<MisconceptionCard item={card.misconception}/>}<div className="course-prerequisites"><strong>学这一节之前</strong>{card.prerequisites?.length?card.prerequisites.map(id=><button key={id} className="text-button" onClick={()=>onSelect(id)}>{knowledge.find(k=>k.id===id)?.title||id}<ArrowRight size={13}/></button>):<span>可以直接开始。</span>}</div><section className="course-intuition"><h3>先用一句话想明白</h3><p>{content.intuition}</p></section><section className="course-rules"><h3>使用公式前，先核对条件</h3>{content.conditions.map((text,i)=><p key={text}><span>{i+1}</span>{text}</p>)}</section><section className="course-method"><h3>做题时，按这个顺序想</h3><ol>{content.method.map(text=><li key={text}>{text}</li>)}</ol></section><section className="course-counterexample"><h3>用一个反例，检查推论</h3><p><strong>需要辨析：</strong>{content.counterexample.claim}</p><p>{content.counterexample.case}</p><p className="course-takeaway">{content.counterexample.reason}</p></section><div className="exam-actions"><button className="button primary" onClick={()=>setTab('work')}>看例题怎样应用 <ArrowRight size={16}/></button></div></section>
    <section hidden={tab!=='work'}>{content.examples.map(e=><Worked key={e.title} example={e}/>)}<CourseExperiment concept={card.id}/><div className="exam-actions"><button className="button primary" onClick={()=>setTab('practice')}>轮到自己检查理解 <ArrowRight size={16}/></button></div></section>
    <section hidden={tab!=='practice'}><section className="course-pitfalls"><h3>常见卡点</h3><ul>{content.pitfalls.map(p=><li key={p}>{p}</li>)}</ul></section><section className="exam-recall"><h3>先合上资料回答，再展开核对</h3>{content.recall.map((q,i)=><details key={q.question}><summary><span>{i+1}</span>{q.question}</summary><p>{q.answer}</p></details>)}</section><section className="related-practice"><h3>把理解写进一道题</h3><p>按题面提示填写计算量。数值与指定矩阵关系可以核验，任意中文证明仍需人工核对。</p>{exercises.filter(e=>e.concept_id===card.id).map(e=><button key={e.id} onClick={()=>onStart(e.id)}><div><strong>{e.title}</strong><small>{e.difficulty} · 约 {e.minutes} 分钟</small></div><ArrowRight size={17}/></button>)}</section></section>
    <footer className="course-sources"><strong><BookOpen size={15}/>继续读原教材与课程</strong>{content.sources.map(s=><a key={s.url} href={s.url} target="_blank" rel="noopener noreferrer">{s.label}<ArrowRight size={13}/></a>)}<small>本页讲解与练习由项目自编；外部课程的开放范围以原网站为准。阅读和实验不计独立作答成绩。</small></footer>
  </div>;
}
