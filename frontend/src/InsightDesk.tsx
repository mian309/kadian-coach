import { useLayoutEffect, useRef, useState } from 'react';
import {
  ArrowRight, ArrowUp, BookOpen, Check, ChevronRight, Circle, CircleCheck,
  Clock3, CornerUpLeft, Flag, GitBranch, PencilLine, RotateCcw,
} from 'lucide-react';
import type { ExamAction, ExamDashboard } from './exam';
import type { ExamLink } from './study';
import {
  bridges, chooseTopic, filterMistakes, prerequisiteOptions, repairPath, stageLabel,
  type ErrorFilter, type LearningInsights, type Mistake, type Stage,
} from './learningInsights';
import './insights.css';

type Props = {
  data: ExamDashboard; initial: ExamLink; busy: boolean;
  onRemember: (link: ExamLink) => void;
  onOpen: (link: ExamLink) => void;
  onLearn: (id: string, origin: ExamLink) => void;
  onAction: (action: ExamAction, origin: ExamLink) => void;
  onQuiz: (id: string) => void;
};
type Loaded = Props & { insights: LearningInsights };

const icons = {
  unpracticed: Circle, in_progress: PencilLine, needs_repair: Flag,
  verified: Check, independent: CircleCheck, retained: Clock3,
};
function Mark({stage}: {stage: Stage}) {
  const Icon = icons[stage];
  return <span className="mastery-mark" data-stage={stage}><Icon size={14} aria-hidden />{stageLabel[stage]}</span>;
}
function nextLabel(action: ExamAction) {
  switch (action.kind) {
    case 'session': return '回到推导';
    case 'variant': return '继续作答';
    case 'generate': return '换题独立做';
    case 'retest': return '开始三日复测';
    default: return '练一道题';
  }
}
function day(iso:string) {
  return new Date(iso).toLocaleDateString('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric'});
}
export function InsightDesk(props:Props) {
  const insights=props.data.insights;
  if (!insights) return <p className="exam-alert">当前服务暂未提供学习分析，请检查服务版本后刷新进度。</p>;
  return props.initial.tab==='errors'
    ? <Archive {...props} insights={insights} />
    : <MasteryMap {...props} insights={insights} />;
}

function MasteryMap({ data, initial, insights, busy, onRemember, onOpen, onLearn, onAction }:Loaded) {
  const progress=insights.topics;
  const [path,setPath]=useState<string[]>(()=>{
    const root=initial.id && progress[initial.id] ? initial.id : chooseTopic(insights);
    const valid=[root];
    for (const id of initial.trail ?? []) {
      if (!prerequisiteOptions(valid.at(-1)!,data.topics,progress,valid).includes(id)) break;
      valid.push(id);
    }
    return valid;
  });
  const detail=useRef<HTMLElement>(null);
  const grid=useRef<HTMLDivElement>(null);
  const id=path.at(-1)!;
  const current=progress[id], topic=data.topics[id], card=data.cards[id];
  const origin:ExamLink={...initial,tab:'map',id:path[0],trail:path.slice(1)};
  useLayoutEffect(()=>onRemember(origin));
  const route=repairPath(id,data.topics,progress,path);
  const target=route.at(-1);
  const all=Object.values(progress);
  const count=(stage:Stage)=>all.filter(item=>item.status===stage).length;
  const options=prerequisiteOptions(id,data.topics,progress,path);
  function select(next:string[]) {
    setPath(next);
    requestAnimationFrame(()=>{
      const heading=detail.current?.querySelector('h3');
      heading?.focus({preventScroll:true});
      if (heading && (window.innerWidth<960 || heading.getBoundingClientRect().top<85))
        detail.current?.scrollIntoView({block:'start',behavior:'instant'});
    });
  }
  function backToGrid() {
    const active=grid.current?.querySelector<HTMLButtonElement>('[aria-pressed=true]');
    active?.focus({preventScroll:true});
    active?.scrollIntoView({block:'center',behavior:'instant'});
  }
  return <section className="insight-desk" aria-label="专题掌握度">
    <div className="insight-heading">
      <div><h2 tabIndex={-1}>掌握度地图</h2>
        <p>已练 {all.length-count('unpracticed')} / {all.length} 个专题，{count('needs_repair')} 个待补强。选一格查看依据和前置知识。</p>
      </div>
      {initial.fromWork && <button className="button secondary" disabled={busy}
        onClick={()=>onAction(initial.fromWork!,origin)}><CornerUpLeft size={16}/>继续原题</button>}
    </div>
    <div className="mastery-layout">
      <div className="mastery-grid" ref={grid}>
        {data.chapters.map(chapter=><section key={chapter.id} aria-label={chapter.title}>
          <div className="mastery-chapter"><span>第{chapter.number}章</span><strong>{chapter.title}</strong></div>
          <div className="mastery-row">
            {Object.entries(data.topics).filter(([,t])=>t.chapter_id===chapter.id).map(([key,t])=>
              <button className="mastery-cell" data-topic={key} key={key} aria-pressed={key===id}
                onClick={()=>select([key])}>
                <span>{t.title}</span><Mark stage={progress[key].status}/>
              </button>)}
          </div>
        </section>)}
        <p>按当前保留的记录显示。教学示例不计入，结果核对可能使用过提示。独立作答和三日复测只统计首答正确。</p>
      </div>
      <aside className="mastery-detail" ref={detail} aria-label="专题详情">
        {path.length>1 && <nav className="mastery-trail" aria-label="前置追溯路径">
          {path.slice(0,-1).map((p,index)=><button key={p} onClick={()=>select(path.slice(0,index+1))}>
            <CornerUpLeft size={13}/>回到{data.topics[p].title}</button>)}
        </nav>}
        <div className="mastery-current">
          <small>专题 {topic.section}</small><Mark stage={current.status}/>
          <h3 tabIndex={-1}>{topic.title}</h3>
          <p>{current.reason}</p>
          {current.last_at && <small>最近作答于{day(current.last_at)}</small>}
          <dl>
            <div><dt>结果核对</dt><dd>{current.steps}</dd></div>
            <div><dt>独立首答</dt><dd>{current.independent}</dd></div>
            <div><dt>三日复测</dt><dd>{current.retest}</dd></div>
          </dl>
          {current.exam_total>0 && <p>章节摸底答对 {current.exam_correct} / {current.exam_total} 题</p>}
          {!!current.uncertain && <p>有 {current.uncertain} 份推导待核对，未判为错误。</p>}
          <div className="mastery-actions">
            <button className="button primary" disabled={busy} onClick={()=>onAction(current.action,origin)}>{nextLabel(current.action)} <ArrowRight size={16}/></button>
            <button className="text-button" disabled={busy} onClick={()=>onLearn(id,origin)}><BookOpen size={16}/>看讲义</button>
          </div>
          {!!current.mistakes && <button className="text-button" onClick={()=>onOpen({...origin,tab:'errors',archive:id,filter:'all',category:'',limit:8})}>
            查看本专题错因（{current.open} 条待订正）<ChevronRight size={15}/></button>}
        </div>
        <section className="mastery-prereqs" key={id}>
          <h4><GitBranch size={17}/>前置知识追溯</h4>
          {target && <div className="mastery-route">
            <strong>建议先补{data.topics[target].title}</strong>
            <p>{progress[target].open ? '还有 '+progress[target].open+' 条待订正。' : '这个前置专题还需要巩固。'}建议按以下顺序练习</p>
            <p>{[...route].reverse().map(key=>data.topics[key].title).join(' → ')}</p>
            <button className="text-button" onClick={()=>select([...path,...route.slice(1)])}>
              先补{data.topics[target].title}<ArrowRight size={15}/>
            </button>
          </div>}
          {options.length ? <p>先看排在前面的薄弱或未练专题。展开自查，再决定从哪里补起。</p>
            : <p>这是起点专题。先核对这个条件，再试一道题。</p>}
          {options.map(p=>{
            const bridge=bridges[id+'/'+p];
            return <article className="mastery-bridge" key={p}>
              <div><strong>{data.topics[p].title}</strong><Mark stage={progress[p].status}/></div>
              <p>{bridge?.[0] ?? data.cards[p].summary}</p>
              {bridge && <details><summary>自查一下</summary><p>{bridge[1]}</p><details><summary>核对思路</summary><p>{bridge[2]}</p></details></details>}
              <button className="text-button" onClick={()=>select([...path,p])} aria-label={'追溯到'+data.topics[p].title}>追溯这一节 <ArrowRight size={15}/></button>
            </article>;
          })}
          {!options.length && <div className="mastery-bridge">
            <p>{card.conditions[0] || card.summary}</p>
            {card.recall[0] && <><strong>{card.recall[0].question}</strong>
              <details><summary>核对思路</summary><p>{card.recall[0].answer}</p></details></>}
          </div>}
          <button className="text-button mastery-back" onClick={backToGrid}><ArrowUp size={15}/>回到地图选专题</button>
        </section>
      </aside>
    </div>
  </section>;
}

const sourceLabel={session:'分步推导',variant:'独立作答',retest:'三日复测',exam:'章节摸底'};
const filters: [ErrorFilter,string][]=[['all','全部'],['open','待订正'],['repeat','反复出错'],['corrected','已订正']];
function Archive({data,initial,insights,busy,onRemember,onOpen,onAction,onQuiz}:Loaded) {
  const [selected,setTopic]=useState(initial.archive || '');
  const topic=insights.topics[selected]?.mistakes ? selected : '';
  const [filter,setFilter]=useState<ErrorFilter>(initial.filter??'all');
  const [preferred,setCategory]=useState(initial.category??'');
  const [limit,setLimit]=useState(initial.limit??8);
  const { mistakes,open,total }=insights;
  const scoped=filterMistakes(mistakes,'all',topic);
  const categories=[...new Set(scoped.map(item=>item.category))];
  const category=categories.includes(preferred) ? preferred : '';
  const matches=filterMistakes(scoped,filter,'',category);
  const mostCommon=categories.map(label=>({label,count:scoped.filter(m=>m.category===label&&!m.corrected_at).length}))
    .sort((a,b)=>b.count-a.count)[0];
  const origin={...initial,archive:topic,filter,category,limit};
  useLayoutEffect(()=>onRemember(origin));
  function map(id?:string) {
    const keep=!id || id===(origin.trail?.at(-1)??origin.id);
    onOpen(keep ? {...origin,tab:'map'} : {...origin,tab:'map',id,trail:[]});
  }
  function revisit(item:Mistake) {
    if (item.source==='exam' && !data.draft) onQuiz(item.concept_id);
    else onAction(item.action,origin);
  }
  return <section className="insight-desk" aria-label="个人错因记录">
    <div className="insight-heading">
      <div><h2 tabIndex={-1}>错因档案</h2>
        <p>{total ? '保留 '+total+' 条记录，已订正 '+(total-open)+' 条。相同问题合并显示，未能核验的步骤不计错。'
          : '推导、独立练习、复测或交卷后，能明确判断的错误会记录在这里。'}</p></div>
      <button className="button secondary" onClick={()=>map(topic || undefined)}>查看掌握度地图 <ArrowRight size={15}/></button>
    </div>
    {!total ? <div className="archive-empty">
      <CircleCheck size={24}/><div><h3>暂时没有可确认的错题</h3><p>在地图里选一个专题，试试不看提示独立做题。</p></div>
    </div> : <>
      {mostCommon?.count>0 && <div className="archive-focus"><Flag size={18}/>
        <span>{topic?data.topics[topic].title+'的':''}待订正记录中，「{mostCommon.label}」有 {mostCommon.count} 条。</span>
        <button className="text-button" onClick={()=>{setFilter('open');setCategory(mostCommon.label);setLimit(8);}}>只看这类</button>
      </div>}
      <div className="archive-tools">
        <div>{filters.map(([key,label])=><button key={key} aria-pressed={key===filter} onClick={()=>{setFilter(key);setLimit(8);}}>
          {label} <span>{filterMistakes(mistakes,key,topic,category).length}</span></button>)}</div>
        <select aria-label="按专题筛选" value={topic} onChange={e=>{setTopic(e.target.value);setCategory('');setLimit(8);}}>
          <option value="">全部专题</option>
          {Object.entries(insights.topics).filter(([,v])=>v.mistakes).map(([id])=><option key={id} value={id}>{data.topics[id].title}</option>)}
        </select>
        <select aria-label="按错因筛选" value={category} onChange={e=>{setCategory(e.target.value);setLimit(8);}}>
          <option value="">全部错因</option>
          {categories.map(c=><option key={c}>{c}</option>)}
        </select>
      </div>
      {!matches.length && <p>{filter==='open' && filterMistakes(mistakes,'corrected',topic,category).length ? '所选范围内已全部订正。' : '没有符合条件的记录。'} <button className="text-button" onClick={()=>{setFilter('all');setTopic('');setCategory('');setLimit(8);}}>清除筛选</button></p>}
      {matches.slice(0,limit).map(item=><article key={item.id} className="archive-entry" data-corrected={!!item.corrected_at}>
        <div>
          <div className="archive-meta">
            <strong>{item.category}</strong><span>{data.topics[item.concept_id].title} · {sourceLabel[item.source]}</span>
            {item.step && <span>第 {item.step} 步</span>}
            {item.source==='session' && <span>{item.feedback==='agree'?'本人已认同':item.feedback==='unsure'?'原因待核对':item.feedback?'本人反馈':'按作答推断'}</span>}
            {item.count>1 && <b>出现 {item.count} 次</b>}
            <span>{day(item.at)}记录{item.corrected_at?'，'+day(item.corrected_at)+(item.recovered_by_retry?'换题补练通过':'已订正'):'，待订正'}</span>
          </div>
          <h3>{item.title}</h3><p>{item.reason}</p>
          <p className="archive-advice"><strong>自查方法</strong> {item.advice}</p>
          {item.source==='exam' && <small>再次检测答对原题后记为已订正。换卷可能遇到不同的题。{data.draft?'已有在做的试卷，可以先练同专题。':''}</small>}
        </div>
        <div className="archive-actions">
          <button className="button secondary" disabled={busy} onClick={()=>revisit(item)}><RotateCcw size={15}/>
            {item.source==='exam' ? data.draft?'练同专题':'选范围再测' : item.action.kind==='exercise'?'重练原题':item.corrected_at?'回看原题':item.source==='session'?'回到原题订正':'继续作答'}
          </button>
          <button className="text-button" onClick={()=>map(item.concept_id)}>追溯前置知识 <ChevronRight size={15}/></button>
        </div>
      </article>)}
      {matches.length>limit && <button className="button secondary" onClick={()=>setLimit(n=>n+8)}>再看 {Math.min(matches.length-limit,8)} 条</button>}
    </>}
  </section>;
}
