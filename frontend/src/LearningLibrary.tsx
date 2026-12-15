import { lazy, useEffect, useState } from 'react';
import { Search, ArrowRight, BookOpen, CheckCircle2, Clock3, SlidersHorizontal, RotateCcw, Lightbulb } from 'lucide-react';
import type { Exercise, Knowledge, Session } from './api';
import { MathBlock } from './components';
import { DeepLesson, ChapterPath } from './DeepLesson';
import { latestAttempts } from './review';
import { ConceptGuide } from './ConceptGuide';
import { TransferLesson } from './TransferLesson';
import { filterKnowledge } from './knowledge';
import { LearningWorkshop, WorkshopNav } from './LearningWorkshop';
import type { WorkshopMode } from './LearningWorkshop';
import { ChapterPicker, CourseMap, CourseLesson } from './CourseLesson';
import { CHAPTERS,chapterOf } from './course';
import { MisconceptionCard } from './MisconceptionCard';
import { SynthesisStudio } from './SynthesisStudio';

import type {StudyDrafts} from './studyDrafts';
const AssessmentShelf=lazy(()=>import('./AssessmentShelf'));
const lessons: Record<string, {intro:string; points:string[]; mistake:string; question:string; options:string[]; correct:number; explanation:string}> = {
  determinant: {intro:'把一个方阵变成一个数，先从最小的二阶情形开始。',points:['先找主对角线：左上角与右下角相乘。再找副对角线：右上角与左下角相乘。','两个乘积之间做减法。副对角线乘积如果为负数，减去它就相当于加上其绝对值。','对方阵，行列式为零意味着不可逆。二阶公式不能直接套在三阶矩阵上。'],mistake:'把 ad − bc 写成 ad + bc，或把对角线相乘写成相加。',question:'二阶方阵两行完全相同，它的行列式是多少？',options:['一定为 0','一定为 1','等于第一行元素之和'],correct:0,explanation:'两行相同时，ad 和 bc 两个乘积相等，相减后为 0。'},
  'matrix-product': {intro:'矩阵乘法是在做“行与列的配对”，不是对应位置直接相乘。',points:['先检查维数：左矩阵的列数必须等于右矩阵的行数，才能相乘。','若 A 是 m×n、B 是 n×p，结果 AB 是 m×p。结果的形状由外侧两个维数决定。','第 i 行、第 j 列的结果，来自 A 第 i 行与 B 第 j 列逐项相乘后求和。AB 与 BA 通常不同。'],mistake:'按相同位置相乘，或看到 AB 就直接交换成 BA。',question:'一个 2×3 矩阵乘以 3×4 矩阵，结果是什么形状？',options:['2×4','3×3','不能相乘'],correct:0,explanation:'内侧维数 3 与 3 相等，可以相乘；结果保留外侧的 2 与 4。'},
  'row-operation': {intro:'消元的关键是整行一起变，而不是只消掉某个看起来碍事的数。',points:['R₂ ← R₂ − kR₁ 表示用第二行减去第一行的 k 倍，结果写回第二行。','第一行保持原样。第二行的每一列都必须做相同规则的运算。','换行、非零倍乘一行、一行加上另一行的倍数，都是初等行变换，并且保持矩阵的秩。'],mistake:'消掉了第一列，却忘记改变第二列或第三列。',question:'做 R₂ ← R₂ − 3R₁ 后，第一行应该怎样？',options:['也减去 3 倍','保持不变','变成零行'],correct:1,explanation:'箭头左边的 R₂ 是目标行，只有第二行被改写，第一行作为来源保持不变。'},
  invertibility: {intro:'在写下 A⁻¹ 之前，先确定这个符号是否有意义。',points:['逆矩阵描述的是“还原”：对方阵 A，若存在 B 使 AB = BA = I，则 B 是 A 的逆矩阵。','可逆方阵的行列式不为零。反过来，方阵的行列式不为零，也能保证可逆。','对称、元素全为正、对角线上没有零，都不能单独保证可逆。每个推论都需要对应条件。'],mistake:'题目只说 A 对称，就直接在等式两边乘 A⁻¹。',question:'对于一个方阵，下列哪个条件能保证可逆？',options:['A 的元素都是正数','det(A) ≠ 0','A 是对称矩阵'],correct:1,explanation:'行列式非零是方阵可逆的充分必要条件；另外两个性质都不能单独保证可逆。'},
  rank: {intro:'秩描述独立信息的数量。看上去有两行，可能只提供了一份信息。',points:['如果一行是另一行的倍数，它们之间就有线性关系。非零行的数量未必等于秩。','可以用初等行变换化成阶梯形，再数非零行；初等行变换不改变秩。','零矩阵的秩是 0。m×n 矩阵的秩不会超过 min(m,n)。'],mistake:'原矩阵有两行非零，就直接写 rank(A) = 2。',question:'非零的第二行恰好是第一行的 2 倍，且矩阵只有这两行，秩是多少？',options:['0','1','2'],correct:1,explanation:'第二行减去第一行的 2 倍后得到零行，只剩一行独立信息，因此秩为 1。'},
};

export function ExerciseLibrary({exercises, knowledge, records, onStart, drafts, onLearn, onMock, report, remember}:{
  exercises:Exercise[]; knowledge:Knowledge[]; records:Session[]; onStart:(id:string)=>void;
  drafts:StudyDrafts; onLearn:(id:string)=>void; onMock:()=>void; report?:string; remember:(id?:string)=>void;
}) {
  const [advanced,setAdvanced]=useState(!!report);
  const [query,setQuery]=useState('');
  const [topic,setTopic]=useState('all');
  const [level,setLevel]=useState('all');
  const [chapter,setChapter]=useState('all');
  const completed=new Set(latestAttempts(records).filter(r=>r.diagnosis.status==='verified').map(r=>r.exercise_id));
  const inChapter=exercises.filter(e=>chapter==='all'||chapterOf(e.concept_id,e.chapter_id)===chapter);
  const filtered=inChapter.filter(e=>(topic==='all'||e.concept_id===topic)&&(level==='all'||e.difficulty===level)&&(`${e.title} ${e.topic} ${e.prompt}`).includes(query.trim()));
  return <div className="learning-library">
    <div className="page-heading"><div><span className="eyebrow">线性代数 · 六章核心内容</span><h1>分层练习</h1><p>从单步核验到综合计算，再挑战参数讨论和证明。</p></div><div className="library-count"><strong>{advanced?36:exercises.length}</strong><span>{advanced?'道提高题':'道分步练习'}</span></div></div>
    <nav className="practice-switch" aria-label="选择练习方式">
      <button type="button" aria-pressed={!advanced} onClick={()=>setAdvanced(false)}><b>分步练习</b><span>基础 · 进阶</span></button>
      <button type="button" aria-pressed={advanced} onClick={()=>setAdvanced(true)}><b>综合提高</b><span>期末 · 考研 · 压轴</span></button>
      <button type="button" onClick={onMock}><b>模拟卷 <ArrowRight size={14}/></b><span>3 套 · 每卷 100 分</span></button>
    </nav>
    <div className="library-phone-choices">
      <select aria-label="按章选题" value={chapter} onChange={e=>{setChapter(e.target.value);setTopic('all');}}>
        <option value="all">全部章节</option>
        {CHAPTERS.map(c=><option key={c.id} value={c.id}>{c.number}. {c.title}</option>)}
      </select>
      {!advanced && <select aria-label="按专题选题" value={topic} onChange={e=>setTopic(e.target.value)}>
        <option value="all">全部专题</option>
        {knowledge.filter(k=>chapter==='all'||chapterOf(k.id,k.chapter_id)===chapter).map(k=>
          <option key={k.id} value={k.id}>{exercises.find(e=>e.concept_id===k.id)?.topic}</option>)}
      </select>}
    </div>
    <ChapterPicker value={chapter} onChange={id=>{setChapter(id);setTopic('all');}} label="筛选练习章节"/>
    {advanced?<AssessmentShelf mode="drill" drafts={drafts} chapter={chapter} initialReport={report}
      onReturn={remember} onLearn={onLearn}
      topicNames={Object.fromEntries(exercises.map(e=>[e.concept_id,e.topic]))}/>:<>
    <div className="library-toolbar"><label className="search-field"><Search size={19}/><input aria-label="搜索练习" placeholder="搜索题目或专题" value={query} onChange={e=>setQuery(e.target.value)}/></label><label className="level-field"><SlidersHorizontal size={17}/><select aria-label="筛选难度" value={level} onChange={e=>setLevel(e.target.value)}><option value="all">全部难度</option>{[...new Set(exercises.map(e=>e.difficulty))].map(l=><option key={l}>{l}</option>)}</select></label></div>
    <div className="topic-filters" aria-label="按知识点筛选"><button aria-pressed={topic==='all'} onClick={()=>setTopic('all')}>本范围全部 <span>{inChapter.length}</span></button>{knowledge.filter(k=>chapter==='all'||chapterOf(k.id,k.chapter_id)===chapter).map(k=><button key={k.id} aria-pressed={topic===k.id} onClick={()=>setTopic(k.id)}>{exercises.find(e=>e.concept_id===k.id)?.topic}<span>{exercises.filter(e=>e.concept_id===k.id).length}</span></button>)}</div>
    <div className="library-results" role="status">找到 {filtered.length} 道练习<span>已完成核验 {completed.size} / {exercises.length} · 不等同于独立掌握</span></div>
    <div className="exercise-catalog">{filtered.map(e=><article className="exercise-tile" key={e.id}><div className="exercise-meta"><span>{e.topic}</span><span className={'level-tag '+e.difficulty}>{e.difficulty}</span></div><h2>{e.title}</h2><div className="exercise-equation"><MathBlock value={e.latex}/></div><p>{e.prompt}</p><footer><span><Clock3 size={15}/>{e.minutes} 分钟{completed.has(e.id)&&<CheckCircle2 size={17} aria-label="已完成核验"/>}</span><button className="text-button" onClick={()=>onStart(e.id)}>开始推导 <ArrowRight size={16}/></button></footer></article>)}</div>
    {!filtered.length&&<div className="library-empty"><Search size={30}/><h2>没有找到匹配的练习</h2><p>试试“负数”“矩阵乘法”，或清除当前筛选。</p><button className="button secondary" onClick={()=>{setQuery('');setTopic('all');setLevel('all');setChapter('all')}}>清除筛选</button></div>}
    </>}
  </div>;
}

function MatrixExplorer(){
  const [cell,setCell]=useState(0);
  const a=[[2,1],[1,3]],b=[[1,2],[0,1]],r=Math.floor(cell/2),c=cell%2;
  const result=a[r][0]*b[0][c]+a[r][1]*b[1][c];
  return <section className="matrix-explorer"><div><span className="lesson-kicker">动手看懂</span><h2>点一个位置，看行和列怎样配对。</h2><p>这是独立的教学示例。点击结果矩阵中的任意元素。</p></div><div className="matrix-stage"><div className="matrix-block"><span>A</span><div className="matrix-bracket">{a.flat().map((v,i)=><span key={i} className={Math.floor(i/2)===r?'active-row':''}>{v}</span>)}</div></div><b>×</b><div className="matrix-block"><span>B</span><div className="matrix-bracket">{b.flat().map((v,i)=><span key={i} className={i%2===c?'active-col':''}>{v}</span>)}</div></div><b>=</b><div className="matrix-block"><span>AB</span><div className="matrix-bracket">{[2,5,1,5].map((v,i)=><button key={i} aria-label={`查看第 ${Math.floor(i/2)+1} 行第 ${i%2+1} 列`} aria-pressed={cell===i} onClick={()=>setCell(i)}>{v}</button>)}</div></div></div><div className="matrix-explanation" aria-live="polite"><span>A 的第 {r+1} 行 × B 的第 {c+1} 列</span><MathBlock value={`${a[r][0]}\\times ${b[0][c]}+${a[r][1]}\\times ${b[1][c]}=${result}`}/></div></section>;
}

function Lesson({card,onPractice,exercises,onStart,knowledge,onSelect}:{card:Knowledge;onPractice:()=>void;exercises:Exercise[];onStart:(id:string)=>void;knowledge:Knowledge[];onSelect:(id:string)=>void}) {
  const [choice,setChoice]=useState<number|null>(null);
  const [mode,setMode]=useState<'concept'|'practice'|'transfer'>('concept');
  const lesson=lessons[card.id];
  if(card.course)return <CourseLesson card={card} knowledge={knowledge} exercises={exercises} onSelect={onSelect} onStart={onStart}/>;
  if(!lesson)return null;
  return <div className="lesson-detail">
    <div className="lesson-intro"><span className="lesson-kicker">概念 {card.section} · 自编教学资料</span><h2>{card.title}</h2><p>{lesson.intro}</p><MathBlock value={card.formula}/></div>
    <nav className="lesson-mode" aria-label="讲解分区"><button aria-pressed={mode==='concept'} onClick={()=>setMode('concept')}>概念与方法</button><button aria-pressed={mode==='practice'} onClick={()=>setMode('practice')}>例题与自测</button>{card.extension&&<button aria-pressed={mode==='transfer'} onClick={()=>setMode('transfer')}>推导与迁移</button>}</nav>
    <div className="lesson-panel" hidden={mode!=='concept'}>
      {card.misconception&&<MisconceptionCard item={card.misconception}/>}
      <ConceptGuide card={card} knowledge={knowledge} onSelect={onSelect}/>
      <details className="lesson-recap" open={!card.guide || undefined}><summary>快速回顾与一分钟自测</summary><div className="lesson-body"><section><h3>把要点再过一遍</h3><ol>{lesson.points.map(p=><li key={p}>{p}</li>)}</ol><div className="mistake-note"><Lightbulb size={21}/><div><strong>最容易卡住的地方</strong><p>{lesson.mistake}</p></div></div></section>
      <section className="concept-check"><h3>{lesson.question}</h3><div>{lesson.options.map((option,i)=><button key={option} aria-pressed={choice===i} onClick={()=>setChoice(i)} className={choice===i?'chosen':''}><span>{String.fromCharCode(65+i)}</span>{option}</button>)}</div>{choice!==null&&<div role="status" className={'check-feedback '+(choice===lesson.correct?'correct':'retry')}><strong>{choice===lesson.correct?'理解正确':'再核对一下概念'}</strong><p>{lesson.explanation}</p><button className="text-button" onClick={()=>setChoice(null)}><RotateCcw size={14}/>重新思考</button></div>}<small>概念自测不计入独立练习成绩。</small></section></div></details>
    </div>
    <div className="lesson-panel" hidden={mode!=='practice'}>{card.id==='matrix-product'&&<MatrixExplorer/>}<DeepLesson card={card} exercises={exercises} onStart={onStart}/></div>
    {card.extension&&<div className="lesson-panel" hidden={mode!=='transfer'}><TransferLesson card={card} exercises={exercises} onStart={onStart}/></div>}
    <div className="lesson-next"><div><strong>理解了，就自己写一遍。</strong><p>保留推导过程，教练会帮你定位需要核对的那一步。</p></div><button className="button primary" onClick={onPractice}>练一题 <ArrowRight size={16}/></button></div>
  </div>;
}

export function KnowledgeStudio({knowledge,exercises,records,onStart,initialConcept="determinant",onReturn,returnLabel,visualTopics,onVisual}:{visualTopics:string[];onVisual:(id:string)=>void;onReturn?:()=>void;returnLabel?:string;initialConcept?:string;knowledge:Knowledge[];exercises:Exercise[];records:Session[];onStart:(id:string)=>void}){
  const [selected,setSelected]=useState(initialConcept);
  useEffect(()=>{
    if (!returnLabel) return; // Only explicit deep links should skip the course map.
    const frame=requestAnimationFrame(()=>document.querySelector('.studio-layout')?.scrollIntoView({block:'start'}));
    return ()=>cancelAnimationFrame(frame);
  },[returnLabel]);
  const [synthesis,setSynthesis]=useState(false);
  const [synthesisCase,setSynthesisCase]=useState('');
  const [workshop,setWorkshop]=useState<WorkshopMode>('concept');
  const [query,setQuery]=useState('');
  const [chapter,setChapter]=useState('all');
  const topics=Object.fromEntries(exercises.map(exercise=>[exercise.concept_id,exercise.topic]));
  const filtered=filterKnowledge(knowledge,query,topics).filter(k=>chapter==='all'||chapterOf(k.id,k.chapter_id)===chapter);
  const card=filtered.find(k=>k.id===selected)||filtered[0];
  const selectLesson=(id:string)=>{setSynthesis(false);setWorkshop('concept');setSelected(id);setQuery('');setChapter('all');requestAnimationFrame(()=>document.querySelector('.studio-layout')?.scrollIntoView({block:'start'}));};
  return <div className="knowledge-studio course-knowledge">
    {onReturn&&<button className="button secondary" onClick={onReturn}>{returnLabel}<ArrowRight size={16}/></button>}
    <div className="page-heading"><div><span className="eyebrow">先理解，再推导</span><h1>公式背后，也有清楚的道理。</h1><p>从适用条件与反例，学到完整推导、错解辨析和分层自测。</p></div><BookOpen size={34}/></div>
    <WorkshopNav mode={workshop} onMode={mode=>{setSynthesis(false);setWorkshop(mode);}}/>
    <div className="synthesis-entry"><div><strong>单个概念会了，综合题怎么连起来？</strong><p>用六个案例练习选方法、核对条件和解释结论。</p></div><button className="button secondary" aria-pressed={synthesis} onClick={()=>setSynthesis(!synthesis)}>综合串讲 <ArrowRight size={16}/></button></div>
    {synthesis&&<SynthesisStudio initialCase={synthesisCase} exercises={exercises} onLearn={selectLesson} onStart={onStart} onClose={()=>setSynthesis(false)}/>}
    <div hidden={synthesis}><LearningWorkshop mode={workshop} onMode={setWorkshop} onConcept={selectLesson}/></div>
    <div hidden={synthesis||workshop!=='concept'}>
    <CourseMap knowledge={knowledge} exercises={exercises} onSelect={selectLesson}/>
    <details className="course-legacy-path"><summary>基础五专题的进阶路线</summary><ChapterPath knowledge={knowledge.filter(k=>!k.course)} exercises={exercises} records={records} onSelect={selectLesson}/></details>
    <ChapterPicker value={chapter} onChange={setChapter} label="筛选知识章节"/>
    {!!card?.synthesis_ids?.length&&<div className="synthesis-related"><span>正在学习：{card.title}</span><button className="text-button" onClick={()=>{setSynthesisCase(card.synthesis_ids![0]);setSynthesis(true);}}>放进综合题理解 <ArrowRight size={14}/></button></div>}
    <div className="knowledge-search"><label className="search-field"><Search size={18}/><input aria-label="搜索知识内容" placeholder="搜索概念、条件或疑问，如：方阵、主元、面积" value={query} onChange={e=>setQuery(e.target.value)}/></label><span role="status">找到 {filtered.length} / {knowledge.length} 个知识点</span>{query&&<button className="text-button" onClick={()=>setQuery('')}>清除知识搜索</button>}</div>
    <div className="studio-layout"><nav className="lesson-nav" aria-label="选择知识讲解">{filtered.map(k=><button key={k.id} aria-current={card?.id===k.id?'page':undefined} onClick={()=>setSelected(k.id)}><span>{k.section}</span><strong>{topics[k.id]}</strong><ArrowRight size={15}/></button>)}</nav>
      {card?<div className="lesson-column">
        {visualTopics.includes(card.id) && <button className="button secondary lesson-visual" onClick={()=>onVisual(card.id)}>用图解练习这个知识点 <ArrowRight size={15}/></button>}
        <Lesson key={card.id} card={card} knowledge={knowledge} onSelect={selectLesson} exercises={exercises} onStart={onStart} onPractice={()=>{const e=exercises.find(e=>e.concept_id===card.id);if(e)onStart(e.id)}}/></div>:<div className="library-empty knowledge-empty"><Search size={30}/><h2>没有找到对应知识点</h2><p>试试“阶梯形”“可逆”或“乘法顺序”。多个关键词用空格隔开。</p><button className="button secondary" onClick={()=>{setQuery('');setChapter('all');}}>查看全部知识点</button></div>}
    </div></div>
  </div>;
}
