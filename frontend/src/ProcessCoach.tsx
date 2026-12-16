import { useEffect, useState } from 'react';
import { BookOpen, CornerDownRight, PencilLine, WifiOff } from 'lucide-react';
import type { ProcessCoach, Progress, Session } from './api';
import { fraction, patchSelection, symbolSpans } from './coachTools';
import { MathBlock, Modal } from './components';
import cards from './offlineCards.json';
import { revisionLocked } from './review';
import './process-coach.css';

const reasons = { agree:'说中了', arithmetic:'我算错了', recognition:'识别有误', method:'用了别的方法', unsure:'还不确定' };
export type CoachAction = {reply:string} | {feedback:string};

export function MethodCheck({coach, session, busy, onAction, edit}:{
  coach:ProcessCoach; session:Session; busy:boolean; onAction:(action:CoachAction)=>Promise<boolean>; edit:()=>void;
}) {
  const [reply,setReply]=useState('');
  const p=coach.probe;
  const needsReason=coach.process==='error'||coach.process==='uncertain';
  const complete=p && (p.solved || p.attempts>=3);
  const prior=session.revisions.filter(r=>r.hints?.length);
  return <section className={'method-check method-'+coach.process} aria-label="过程核对">
    <h3><CornerDownRight size={18}/>{coach.label}</h3>
    <p>{coach.detail}</p>
    {['gap','coincidence','result_only'].includes(coach.process) &&
      <button className="text-button" disabled={busy || revisionLocked(session)} onClick={edit}><PencilLine size={15}/>补写关键一步</button>}
    {needsReason && <div className="method-feedback">
      <strong>这次更像哪种情况？</strong>
      <div>{Object.entries(reasons).map(([key,name])=><button key={key} type="button"
        disabled={busy} aria-pressed={coach.feedback===key} onClick={()=>void onAction({feedback:key})}>{name}</button>)}</div>
      <small role="status">{coach.feedback ? '已记录你的反馈。后续提示会参考它，数学判定不变。' : '选填。按你的实际情况调整接下来的提示。'}</small>
    </div>}
    {p && <details className="method-probe" open={coach.process==='coincidence'||p.attempts>0}>
      <summary>换个条件，试一道追问{p.solved?' · 已答对':''}</summary>
      <p>{p.question}</p>
      {!complete && <form onSubmit={async e=>{e.preventDefault();if(reply.trim() && !busy && await onAction({reply:reply.trim()})) setReply('')}}>
        <input value={reply} maxLength={80} placeholder="填数值或算式" aria-label="追问答案" autoComplete="off"
          onChange={e=>setReply(e.target.value)} disabled={busy}/>
        <button className="button primary" disabled={busy||!reply.trim()}>核对</button>
      </form>}
      <strong role="status">{p.solved ? (p.first_correct ? '首次答对了。' : '重新计算后答对了，已保留首次结果。')
        : complete ? '已经试过三次。回看条件，再做下面的独立练习。'
        : p.attempts ? '再核对一下变化的条件，还能尝试 '+(3-p.attempts)+' 次。' : ''}</strong>
      <small>追问单独记录，不改原题得分，也不计入独立练习和复测。</small>
    </details>}
    {prior.length>0 && <details><summary>回看之前的提示</summary>
      {prior.map((r,i)=><div key={i}><b>{r.diagnosis.coach?.label || '上次核验'}</b>
        {r.hints?.map(h=><p key={h.level}>{h.level}. {h.text}</p>)}</div>)}
    </details>}
  </section>;
}

export function LearningEvidence({stats}:{stats:Progress}) {
  const d=stats.learning;
  if(!d)return null;
  const rows = [
    ['看过提示后补全关键步骤',fraction(d.hint_repaired,d.hint_attempted)],
    ['追问首次答对',fraction(d.probe_first,d.probe_attempted)],
    ['独立换题首次答对',fraction(stats.independent_correct,stats.independent_attempted)],
    ['三日复测首次答对',fraction(stats.retest_correct,stats.retest_attempted)],
  ];
  return <section className="panel study-evidence">
    <h2>从订正到独立作答</h2>
    <p>近 30 天的自主练习中，{d.supported} 份有可确认的关键步骤，{d.result_only} 份只确认了结果。</p>
    <dl>{rows.map(([name,value])=><div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    <details><summary>这些数字怎么算？</summary>
      <p>提示后补全只统计已判错、看过提示且未自报识别有误的二阶行列式和指定行变换练习。后续在同一次练习写出可核对的关键步骤才计入分子。目前能确认二阶行列式的常规展开和指定行变换，其他解法可能只确认结果。</p>
      <p>每份练习只统计第一次提交的追问。独立练习和复测分别按已首答的新题统计，未作答不计入分母。没有样本或旧版未记录时显示暂无记录。数据随提交和刷新更新，不能直接当作掌握率。</p>
    </details>
  </section>;
}

export function OfflineCards() {
  const [open,setOpen]=useState(false);
  const [current,choose]=useState<keyof typeof cards>('determinant');
  const card=cards[current];
  return <>
    <button type="button" className="text-button offline-open" onClick={()=>setOpen(true)}><BookOpen size={16}/>离线知识卡</button>
    {open&&<Modal title="离线知识卡" close={()=>setOpen(false)}>
      <div className="offline-deck"><p>随应用保存的 17 个专题。可离线阅读，不上传或计分。</p>
        <select aria-label="选择离线专题" value={current} onChange={e=>choose(e.target.value as keyof typeof cards)}>
          {Object.entries(cards).map(([id,c])=><option key={id} value={id}>{c.title}</option>)}
        </select>
        <article key={current}><h3>{card.title}</h3><p>{card.summary}</p><MathBlock value={card.formula}/>
          <h4>使用条件</h4><ul>{card.conditions.map(c=><li key={c}>{c}</li>)}</ul>
          <h4>容易出错的地方</h4><ul>{card.pitfalls.map(c=><li key={c}>{c}</li>)}</ul>
          <h4>先回忆，再展开核对</h4>
          {card.recall.map(item=><details key={item.question}><summary>{item.question}</summary><p>{item.answer}</p></details>)}
        </article>
      </div>
    </Modal>}
  </>;
}

export function NetworkNotice() {
  const [offline, set]=useState(!navigator.onLine);
  useEffect(()=>{
    const sync=()=>set(!navigator.onLine);
    window.addEventListener('online',sync);
    window.addEventListener('offline',sync);
    return ()=>{window.removeEventListener('online',sync);window.removeEventListener('offline',sync);};
  },[]);
  if(!offline)return null;
  return <div className="network-note" role="status"><WifiOff size={17}/>暂时离线。文字草稿请留意保存状态，图片和笔迹请先保留原稿。联网后再提交。<OfflineCards/></div>;
}

export function FixSymbol({value,disabled,onChange,readCrop}:{
  value:string;disabled:boolean;onChange:(s:string)=>void;readCrop?:()=>Promise<string|undefined>;
}) {
  const [selected,select]=useState<number|null>(null);
  const [change,write]=useState('');
  const [waiting,wait]=useState(false);
  const spans=symbolSpans(value);
  const glyph=selected===null ? null:spans[selected];
  const next=glyph?patchSelection(value,glyph.start,glyph.end,change):null;
  if(!value)return null;
  return <details className="fix-symbol">
    <summary>局部改符号</summary>
    <p>点选要改的字符。只替换这一处，其他步骤保持不变。</p>
    <div>{spans.map((s,i)=><button key={s.start} type="button" aria-pressed={i===selected} disabled={disabled||waiting}
      onClick={()=>{select(i);write(s.text)}}>{s.text===' '?'␣':s.text}</button>)}</div>
    {glyph && <><label>将「{glyph.text}」换成<input aria-label="替换内容" maxLength={800} value={change}
      disabled={disabled||waiting} onChange={e=>write(e.target.value)}/></label>
      {readCrop&&<button type="button" className="text-button" disabled={disabled||waiting} onClick={async()=>{
        wait(true);
        try{const read=await readCrop();if(read)write(read)}finally{wait(false)}
      }}>用上方框选区重读这一处</button>}
      {next && next!==value && <p className="symbol-preview">预览　{next}</p>}
      <button className="button secondary" type="button" disabled={disabled||waiting||!next||next===value}
        onClick={()=>{if(next)onChange(next);select(null)}}>确认替换</button></>}
  </details>;
}
