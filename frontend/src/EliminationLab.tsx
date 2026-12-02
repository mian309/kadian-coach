import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Lightbulb, RotateCcw } from 'lucide-react';
import { api } from './api';
import { MathBlock } from './components';
import { CourseLinks } from './Foundations';

type Operation={kind:'swap'|'scale'|'add';target:number;source?:number;factor?:string;assisted?:boolean};
type Task={id:string;title:string;description:string;matrix:number[][]};
type Result={task_id:string;version:number;saved_at:string|null;stats:{attempts:number;errors:Record<string,number>;hints_used:number};can_hint:boolean;matrix:string[][];history:Operation[];trace:{label:string;matrix:string[][];assisted:boolean}[];accepted:boolean;feedback:string;error_kind:string|null;mismatch:number[];assisted_steps:number;summary:{is_echelon:boolean;is_reduced:boolean;classification:'unique'|'infinite'|'none'|null;rank_a:number;rank_aug:number;free_variables:number[];solution:string[]};next_hint:{operation:Operation;reason:string}|null};
const numberLatex=(value:string)=>value.includes('/')?`\\frac{${value.split('/')[0]}}{${value.split('/')[1]}}`:value;
function augmentedLatex(matrix:string[][]){return `\\left[\\begin{array}{${'c'.repeat(matrix[0].length-1)}|c}${matrix.map(row=>row.map(numberLatex).join('&')).join('\\\\')}\\end{array}\\right]`;}

export function EliminationLab(){
 const [tasks,setTasks]=useState<Task[]>([]),[taskId,setTaskId]=useState('unique');
 const [mode,setMode]=useState<'guided'|'independent'>('guided'),[saved,setSaved]=useState<Record<string,Result>>({});
 const [result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [kind,setKind]=useState<Operation['kind']>('add'),[target,setTarget]=useState(1),[source,setSource]=useState(0),[factor,setFactor]=useState('-2');
 const [answers,setAnswers]=useState<string[]>([]),[cursor,setCursor]=useState(0),[hint,setHint]=useState(false);
 const sequence=useRef(0);
 const refresh=async(id:string,action?:'step'|'undo'|'reset'|'hint',operation?:Operation,demonstrate=false)=>{
   const request=++sequence.current;setBusy(true);setError('');
   try{
     const next=action?await api<Result>('/elimination/progress','POST',{task_id:id,mode,expected_version:result?.version??0,action,operation,row_result:answers,demonstrate}):await api<Result>(`/elimination/progress/${id}?mode=${mode}`);
     if(sequence.current!==request)return;
     setResult(next);setCursor(next.history.length);setSaved(old=>({...old,[id]:next}));
     if(next.accepted||!action||action==='reset'||action==='undo')setAnswers(Array(next.matrix[0].length).fill(''));
     setHint(action==='hint');
   }catch(reason){if(sequence.current===request)setError(reason instanceof Error?reason.message:'暂时无法核验，请重试。');}
   finally{if(sequence.current===request)setBusy(false);}
 };
 useEffect(()=>{let active=true;setTasks([]);setSaved({});void Promise.all([api<Task[]>(`/elimination/tasks?mode=${mode}`),api<Result[]>(`/elimination/progress?mode=${mode}`)]).then(([data,progress])=>{if(active){setTasks(data);setSaved(old=>({...Object.fromEntries(progress.map(item=>[item.task_id,item])),...old}));}}).catch(reason=>{if(active)setError(String(reason));});return()=>{active=false;};},[mode]);
 useEffect(()=>{setResult(null);setHint(false);setTarget(1);setSource(0);void refresh(taskId);return()=>{sequence.current++;};},[taskId,mode]);
 const task=tasks.find(item=>item.id===taskId),history=result?.history||[];
 const isPast=!!result&&cursor!==history.length;
 const matrix=result?.trace[cursor]?.matrix;
 const operation:Operation={kind,target,...(kind!=='scale'?{source}:{}),...(kind!=='swap'?{factor}:{})};
 const execute=(demonstrate=false)=>{if(!busy&&!isPast)void refresh(taskId,'step',operation,demonstrate);};
 const solutionText=result?.summary.classification==='unique'?'有唯一解':result?.summary.classification==='infinite'?'有无穷多解':'无解';
 return <div className="elimination-lab workshop-content"><div className="workshop-heading"><span>完整消元训练</span><h2>下一步，由你来决定。</h2><p>选择合法的行变换，计算目标行；逐步化成最简阶梯形，再判断解的情况。</p></div>
   <div className="training-modes" aria-label="训练模式"><button aria-pressed={mode==='guided'} onClick={()=>setMode('guided')}>引导跟练<span>可提示、可演示，先把方法练熟</span></button><button aria-pressed={mode==='independent'} onClick={()=>setMode('independent')}>独立挑战<span>换一组数据，靠自己完成消元</span></button></div>
   <div className="training-progress" aria-label="题目进度">{tasks.map(item=>{const record=saved[item.id];return <button key={item.id} aria-pressed={taskId===item.id} onClick={()=>setTaskId(item.id)}><span>{item.title}</span><strong>{record?.summary.is_reduced?(mode==='independent'?'挑战已完成':'跟练已完成'):record?.version?`继续 · 已核验 ${record.history.length} 步`:'尚未开始'}</strong></button>;})}</div>
   <label className="elimination-task">选择消元题目<select aria-label="选择消元题目" value={taskId} onChange={event=>setTaskId(event.target.value)}>{tasks.length?tasks.map(task=><option key={task.id} value={task.id}>{task.title}</option>):<option value="unique">正在加载题目</option>}</select></label>
   {task&&<p className="elimination-description">{task.description}</p>}
   {error&&<div role="alert" className="workshop-error">{error}<button className="text-button" disabled={busy} onClick={()=>{void api<Task[]>(`/elimination/tasks?mode=${mode}`).then(setTasks).catch(reason=>setError(String(reason)));void refresh(taskId);}}>重新载入保存进度</button></div>}
   {!result&&<p role="status">{busy?'正在准备矩阵…':'请重新连接以继续。'}</p>}
   {result&&matrix&&<>
     <div className="elimination-stage"><div><span>{isPast?`回放第 ${cursor} 步`:'当前增广矩阵'}</span><MathBlock value={augmentedLatex(matrix)}/><p>竖线右边是等号右侧的常数，也必须参与行变换。</p></div><div className="elimination-stage-note"><strong>{isPast?'正在查看历史步骤':result.summary.is_reduced?'已达到最简阶梯形':result.summary.is_echelon?'已是阶梯形，继续整理主元':'先逐列找主元、消去其余元素'}</strong><p>已接受 {history.length} 步 · 其中 {result.assisted_steps} 步使用演示</p>{isPast&&<button className="button secondary" onClick={()=>setCursor(history.length)}>返回当前矩阵</button>}</div></div>
     <fieldset className="elimination-editor" disabled={busy||isPast}><legend>选操作，再算整行</legend><div className="row-operation-fields"><label>操作<select aria-label="行变换操作" value={kind} onChange={event=>setKind(event.target.value as Operation['kind'])}><option value="add">一行加另一行的倍数</option><option value="swap">交换两行</option><option value="scale">非零倍乘一行</option></select></label><label>目标行<select aria-label="目标行" value={target} onChange={event=>setTarget(Number(event.target.value))}>{result.matrix.map((_,i)=><option key={i} value={i}>第 {i+1} 行</option>)}</select></label>{kind!=='scale'&&<label>{kind==='swap'?'交换行':'来源行'}<select aria-label="来源行" value={source} onChange={event=>setSource(Number(event.target.value))}>{result.matrix.map((_,i)=><option key={i} value={i}>第 {i+1} 行</option>)}</select></label>}{kind!=='swap'&&<label>倍数<input aria-label="行变换倍数" value={factor} maxLength={20} placeholder="例如 -2 或 1/3" onChange={event=>setFactor(event.target.value)}/></label>}</div>
       <p className="operation-preview">{kind==='swap'?`交换第 ${target+1} 行与第 ${source+1} 行。`:kind==='scale'?`第 ${target+1} 行的所有元素乘以 ${factor||'所填倍数'}。`:`第 ${target+1} 行 + (${factor||'所填倍数'}) × 第 ${source+1} 行；只更新目标行。`}</p>
       {kind!=='swap'&&<div className="row-answer"><strong>你算出的新第 {target+1} 行</strong><div>{result.matrix[0].map((_,i)=><label key={i}>{i===result.matrix[0].length-1?'增广列':`第 ${i+1} 列`}<input aria-label={`目标行结果第 ${i+1} 列`} aria-invalid={result.error_kind==='arithmetic'&&result.mismatch.includes(i)} value={answers[i]||''} maxLength={20} placeholder="整数或分数" onChange={event=>setAnswers(old=>old.map((value,j)=>j===i?event.target.value:value))}/></label>)}</div><small>可以填写 0.5 或 1/2。只填写目标行，其他行保持不变。</small></div>}
       <div className="workshop-actions"><button className="button primary" onClick={()=>execute()}>{busy?'核验中…':kind==='swap'?'执行换行':'核验并执行'}</button>{mode==='guided'&&kind!=='swap'&&<button className="text-button" onClick={()=>execute(true)}>演示本步（不算自主完成）</button>}</div>
     </fieldset>
     {result.feedback&&<div role="status" className={'operation-feedback '+(result.accepted?'accepted':'retry')}>{result.feedback}</div>}
     <div className="workshop-actions"><button className="button secondary" disabled={busy||!history.length} onClick={()=>void refresh(taskId,'undo')}><ArrowLeft size={15}/>撤销最近一步</button><button className="text-button" disabled={busy} onClick={()=>void refresh(taskId,'reset')}><RotateCcw size={15}/>从原题重来</button>{mode==='guided'&&result.can_hint&&<button className="text-button" disabled={busy||isPast} onClick={()=>hint?setHint(false):void refresh(taskId,'hint')}><Lightbulb size={15}/>{hint?'收起提示':'需要一点提示'}</button>}</div>
     <section className="training-feedback" aria-label="本轮学习反馈"><div><span>本轮提交</span><strong>{result.stats.attempts} 次</strong></div><div><span>整行计算待加强</span><strong>{result.stats.errors.arithmetic||0} 次</strong></div><div><span>行变换条件待加强</span><strong>{result.stats.errors.operation||0} 次</strong></div><div><span>填写格式需核对</span><strong>{result.stats.errors.answer||0} 次</strong></div><p>{mode==='guided'?`查看提示 ${result.stats.hints_used} 次 · 当前轨迹使用演示 ${result.assisted_steps} 步。练熟后可换一组数据独立挑战。`:'本组题不提供提示或演示。错误后可以重新计算；完成仅代表这道题的训练结果。'}{result.stats.errors.arithmetic>0&&' 计算时请逐列核对符号，别漏掉增广列。'}{result.stats.errors.operation>0&&' 倍乘系数必须非零，加行和换行需要选择不同的两行。'}</p><small role="status">{result.saved_at?`已随账号保存 · ${new Date(result.saved_at).toLocaleString('zh-CN')}`:'提交第一步后自动保存'}。重新开始会清空本题本模式的轨迹与统计。</small></section>
     {hint&&result.next_hint&&!isPast&&<div className="elimination-hint"><strong>一种可行的下一步</strong><p>{result.next_hint.reason}</p><button className="text-button" onClick={()=>{const op=result.next_hint!.operation;setKind(op.kind);setTarget(op.target);setSource(op.source??0);setFactor(op.factor??'1');setAnswers(Array(result.matrix[0].length).fill(''));}}>填入操作，结果由我算</button></div>}
     {result.summary.is_reduced&&!isPast&&<section className="elimination-conclusion"><h3>从矩阵读回方程：{solutionText}</h3><p>系数矩阵的秩为 {result.summary.rank_a}，增广矩阵的秩为 {result.summary.rank_aug}。</p>{result.summary.classification==='unique'?<MathBlock value={result.summary.solution.map((value,i)=>`x_{${i+1}}=${numberLatex(value)}`).join(',\\quad ')}/>:result.summary.classification==='none'?<p>出现“左边为 0、右边非零”的矛盾行，因此没有解。不可逆本身不能区分无解与无穷多解。</p>:<><p>没有矛盾行，但存在自由变量：{result.summary.free_variables.map(i=>`x${i+1}`).join('、')}。它们可以任意取值，其他未知量由矩阵中的方程确定。</p><MathBlock value={result.matrix.filter(row=>row.slice(0,-1).some(value=>value!=='0')).map(row=>row.slice(0,-1).map((value,i)=>value!=='0'?`(${numberLatex(value)})x_{${i+1}}`:'').filter(Boolean).join('+')+'='+numberLatex(row[row.length-1])).join(',\\quad ')}/></>}<p>{mode==='independent'?'本题独立挑战已完成；此结果单独保存，不计入原有变式练习和延迟复测成绩。':'本题引导跟练已完成。可以切换独立挑战，换一组数据检验自己的方法。'}</p></section>}
     <section className="elimination-history"><h3>操作轨迹，随时回看</h3><div>{result.trace.map((step,i)=><button key={i} disabled={busy} aria-pressed={cursor===i} onClick={()=>setCursor(i)}><span>{i===0?'起点':`第 ${i} 步`}</span>{step.label}{step.assisted&&<small>演示</small>}</button>)}</div></section>
   </>}
   <p className="workshop-note">已核验步骤随当前账号保存，刷新后可继续；尚未提交的输入不保存。注册账号可跨设备继续，访客请保留当前登录。最近 30 天未更新的训练进度会清理。最多 40 步。</p><CourseLinks section="elimination"/>
 </div>;
}
