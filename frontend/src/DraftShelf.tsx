import { useEffect, useMemo, useState } from 'react';
import { revisionLocked, variantLocked } from './review';
import { ArrowRight, NotebookPen } from 'lucide-react';
import type { Exercise, Session, Variant } from './api';
import type { DraftSummary, StudyDrafts } from './studyDrafts';

type Props = {
  drafts: StudyDrafts; exercises: Exercise[]; records: Session[]; variants: Variant[];
  onWork: (item: Extract<DraftSummary, {kind:'work'}>) => void;
  onVariant: (variant: Variant) => void;
};

function stamp(time: number) {
  const d = new Date(time);
  return (d.getMonth()+1) + '/' + d.getDate() + ' ' + d.toTimeString().slice(0,5);
}

export function DraftShelf({drafts, exercises, records, variants, onWork, onVariant}: Props) {
  const [tick, setTick] = useState(0);
  useEffect(()=>{
    const reload = () => setTick(n=>n+1);
    window.addEventListener('storage',reload);
    window.addEventListener('focus',reload);
    return () => {
      window.removeEventListener('storage',reload);
      window.removeEventListener('focus',reload);
    };
  },[]);
  const saved = useMemo(()=>drafts.list(),[drafts,tick]);
  const items = saved.map(d=>{
    const time = stamp(d.updated);
    if (d.kind==='variant') {
      const item = variants.find(v=>v.id===d.id);
      if (!item || item.completed || variantLocked(item)) return;
      return {key:d.key, time, title:item.title, label:item.is_retest ? '继续复测' : '继续独立练习',
        detail:'答案待提交', open:()=>onVariant(item)};
    }
    const exercise = exercises.find(e=>e.id===d.exercise);
    if (!exercise || (d.session && !records.some(s=>!revisionLocked(s) && s.id===d.session && s.exercise_id===d.exercise &&
      s.revision_count===d.revision && s.input_mode==='text' && !s.upload_id))) return;
    const progress = [d.lines && ('已写 '+d.lines+' 步'),d.fields && ('已填 '+d.fields+' 项')].filter(Boolean);
    return {key:d.key, time, title:exercise.title, label:'继续上次推导',
      detail:[d.session ? '修订' : '',...progress].filter(Boolean).join(' · ') || '已选矩阵尺寸', open:()=>onWork(d)};
  }).filter(item=>item!==undefined);
  if (!items.length) return null;
  const row = (item: typeof items[number], index:number) => <div className="draft-row" key={item.key}>
    <div><strong>{item.title}</strong><small>{item.detail} · {item.time}</small></div>
    <button className="text-button" type="button" onClick={item.open}
      aria-label={index ? '继续 · '+item.title+' · '+item.detail : undefined}>
      {index ? '继续' : item.label} <ArrowRight size={15} aria-hidden/>
    </button>
  </div>;
  return <section className="draft-shelf" aria-label="本机草稿">
    <header><NotebookPen size={16} aria-hidden/>本机草稿 <small>保存 7 天 · 退出账号会清除</small></header>
    {row(items[0],0)}
    {items.length>1 && <details>
      <summary>查看其余 {items.length-1} 份草稿</summary>
      <div>{items.slice(1).map((item,i)=>row(item,i+1))}</div>
    </details>}
  </section>;
}
