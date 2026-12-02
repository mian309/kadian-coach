import { useState } from 'react';
import { ArrowRight, CheckCircle2, Focus, History, Search, Lightbulb } from 'lucide-react';
import type { Exercise, Session, Variant } from './api';
import { latestAttempts, nextActions, type Recommendation } from './review';

type Actions={onSession:(id:string)=>void;onStart:(id:string)=>void;onPractice:()=>void};
export function NextSteps({records,variants,exercises,onSession,onStart,onPractice}:{records:Session[];variants:Variant[];exercises:Exercise[]}&Actions){
 const suggestions=nextActions(records,variants,exercises);
 const act=(item:Recommendation)=>item.action==='session'?onSession(item.target):item.action==='exercise'?onStart(item.target):onPractice();
 if(!suggestions.length)return null;
 return <section className="next-steps"><div className="section-heading"><div><h2>下一步，从这里继续</h2><p>按到期复测、未完成推导和未练题目排序。</p></div><span className="next-note">依据你的实际记录</span></div><div className="next-grid">{suggestions.map((item,i)=><article key={item.key}><span className={'next-symbol next-symbol-'+i}>{item.action==='practice'?<History size={21}/>:item.action==='session'?<Focus size={21}/>:<Lightbulb size={21}/>}</span><h3>{item.title}</h3><p>{item.reason}</p><button className="text-button" onClick={()=>act(item)}>{item.label}<ArrowRight size={15}/></button></article>)}</div></section>;
}

export function ReviewDesk({records,exercises,onSession,onInspect,onStart,onLearn}:{onLearn:(conceptId:string)=>void;records:Session[];exercises:Exercise[];onSession:(id:string)=>void;onInspect:(id:string)=>void;onStart:(id:string)=>void}){
 const [filter,setFilter]=useState('all');
 const [query,setQuery]=useState('');
 const latest=latestAttempts(records);
 const eligible=latest.filter(r=>r.diagnosis.status==='needs_revision'||r.diagnosis.status==='uncertain'||r.revision_count>0);
 const pending=eligible.filter(r=>r.diagnosis.status==='needs_revision');
 const uncertain=eligible.filter(r=>r.diagnosis.status==='uncertain');
 const fixed=eligible.filter(r=>r.diagnosis.status==='verified'&&r.revision_count>0);
 const visible=eligible.filter(r=>(filter==='all'||filter==='pending'&&r.diagnosis.status==='needs_revision'||filter==='uncertain'&&r.diagnosis.status==='uncertain'||filter==='fixed'&&r.diagnosis.status==='verified')&&(`${r.title} ${exercises.find(e=>e.id===r.exercise_id)?.topic||''}`).includes(query.trim()));
 const options=[['all','全部复盘',eligible.length],['pending','待修正',pending.length],['uncertain','待核对',uncertain.length],['fixed','修订完成',fixed.length]] as const;
 return <div className="review-desk"><div className="page-heading"><div><span className="eyebrow">把卡点变成自己的经验</span><h1>再看一遍，知道为什么。</h1><p>每道题展示最新一次自主练习；教学示例不计入。</p></div><Focus size={34}/></div>
 <div className="review-summary"><div><span>需要修正</span><strong>{pending.length}</strong><small>已有可确定的错误</small></div><div><span>需要核对</span><strong>{uncertain.length}</strong><small>证据不足，不等同于答错</small></div><div><span>修订后完成</span><strong>{fixed.length}</strong><small>已核验，不等同于独立掌握</small></div></div>
 <div className="review-controls"><div className="topic-filters" aria-label="复盘状态筛选">{options.map(([id,title,count])=><button key={id} aria-pressed={filter===id} onClick={()=>setFilter(id)}>{title}<span>{count}</span></button>)}</div><label className="search-field"><Search size={17}/><input aria-label="搜索复盘记录" placeholder="搜索题目或知识点" value={query} onChange={e=>setQuery(e.target.value)}/></label></div>
 <div className="review-list">{visible.map(record=>{
  const issue=record.diagnosis.first_issue===null?null:record.diagnosis.steps.find(s=>s.index===record.diagnosis.first_issue);
  const conceptId=exercises.find(e=>e.id===record.exercise_id)?.concept_id;
  const done=record.diagnosis.status==='verified';
  return <article className={'review-card '+(done?'resolved':'')} key={record.id}><div className="review-card-heading"><div><span>{exercises.find(e=>e.id===record.exercise_id)?.topic}</span><h2>{record.title}</h2></div><span className="review-state">{done?<CheckCircle2 size={17}/>:<Focus size={17}/>} {done?'修订完成':record.diagnosis.status==='uncertain'?'待核对':record.diagnosis.status==='in_progress'?'继续推导':'待修正'}</span></div>{issue?<div className="review-issue"><span>上次停在第 {issue.index+1} 步</span><code>{issue.text}</code><p>{issue.reason}</p></div>:<p className="review-success">{done?'当前推导已核验，可以回看修订过程，或重新练一遍。':'已经修改过这份推导，请继续补充题目要求的结果。'}</p>}<div className="review-card-footer"><span>{record.revision_count} 次修订 · 使用 {record.max_hint} 层提示</span><div>{conceptId&&<button className="text-button" onClick={()=>onLearn(conceptId)}>回顾这个概念</button>}<button className="text-button" onClick={()=>onInspect(record.id)}>查看修订</button><button className="button secondary" onClick={()=>done?onStart(record.exercise_id):onSession(record.id)}>{done?'重新练一遍':'继续修正'}<ArrowRight size={15}/></button></div></div></article>;
 })}</div>{!visible.length&&<div className="library-empty"><CheckCircle2 size={34}/><h2>{eligible.length?'这个筛选下还没有记录':'复盘，从你的第一份推导开始'}</h2><p>{eligible.length?'切换状态或清除关键词，查看其他记录。':'自主练习中的待修正、待核对与修订完成记录会出现在这里。'}</p><button className="button secondary" onClick={()=>eligible.length?(setFilter('all'),setQuery('')):onStart(exercises[0]?.id||'det-01')}>{eligible.length?'清除筛选':'开始一次自主练习'}</button></div>}<p className="review-footnote">基于最近 30 天内最多 200 条学习记录。历史提交仍可在“学习记录”中查看。</p></div>;
}
