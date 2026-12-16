import { useImperativeHandle, useRef, type Dispatch, type SetStateAction, type Ref } from 'react';
import { ArrowDownToLine, ArrowLeft, BookOpen, CheckCircle2, ChevronDown, Compass, Grip, Lightbulb, PencilLine } from 'lucide-react';
import type { GuideInput } from './studyDrafts';
import type { Diagnosis, Exercise } from './api';
import { MathBlock } from './components';
import { revisionChecks, formatCheck } from './revisionChecks';
import { guides } from './solveGuides';
import { examples, exampleKey } from './parallelExamples';
import { issueIndex, numberText, planInsertion, resultLine, starter } from './guideSteps';
import './problem-guide.css';

type Panel = 'method' | 'example' | 'result';
type Props = {
  ref: Ref<(target?: 'method' | 'result') => void>;
  exercise: Exercise;
  form: GuideInput;
  draftStatus?: string;
  setForm: Dispatch<SetStateAction<GuideInput>>;
  steps: string[];
  diagnosis: Diagnosis | null;
  dirty: boolean;
  busy: boolean;
  sample: boolean;
  pendingPhoto: boolean;
  write: (steps: string[]) => void;
};

function focusLine(index: number) {
  requestAnimationFrame(() => {
    const box = document.querySelectorAll<HTMLTextAreaElement>('.step-input-wrap textarea')[index];
    box?.focus({preventScroll:true});
    box?.scrollIntoView({block:'center'});
  });
}

export default function ProblemGuide({ref, form, setForm, draftStatus, exercise, steps, diagnosis, dirty, busy, sample, pendingPhoto, write}: Props) {
  const wrapper = useRef<HTMLElement>(null);
  const {panel: opened, choice, first, width, entries} = form;
  const setPanel = (panel:Panel|null) => setForm(prev=>({...prev,panel}));
  const setChoice = (choice:number|null) => setForm(prev=>({...prev,choice}));
  const setFirst = (first:string) => setForm(prev=>({...prev,first}));
  const setWidth = (width:number) => setForm(prev=>({...prev,width}));
  const setEntries = (entries:Record<string,string>) => setForm(prev=>({...prev,entries}));
  function showPanel(value: Panel | null) {
    setPanel(value);
    requestAnimationFrame(() => {
      wrapper.current?.focus({preventScroll:true});
      wrapper.current?.scrollIntoView({block:'start'});
    });
  }
  useImperativeHandle(ref, () => (target: 'method' | 'result' = 'method') => showPanel(target));
  const guide = guides[exercise.id];
  const example = examples[exampleKey(exercise.id, exercise.concept_id)];
  if (!guide || !example) return null;

  const {shape, expr, read, next, check} = guide;
  const issue = issueIndex(diagnosis, dirty);
  const review = diagnosis?.status === 'uncertain' ? formatCheck : revisionChecks[exercise.concept_id];
  const done = !dirty && diagnosis?.status === 'verified';
  const midway = !dirty && diagnosis?.status === 'in_progress';
  const hasWork = steps.some(s => s.trim());
  const displayExpr = expr.replaceAll('*',' × ').replaceAll('-', '−');
  const allowResult = !done && !sample && issue === null;
  const panel = !allowResult && opened === 'result' ? 'method' : opened;
  const expanded = panel !== null;
  const editingResult = panel === 'result';
  const statement = shape === 'statement';
  const matrix = Array.isArray(shape);
  const rows = matrix ? shape[0] : 1;
  const cols = matrix ? (shape[1] ?? width) : 1;
  const cellKeys = Array.from({length: rows * cols}, (_, i) => Math.floor(i / cols) + '-' + i % cols);
  const values = cellKeys.map(k => entries[k] ?? '');
  const line = editingResult
    ? resultLine(exercise.goal, shape, values, width)
    : starter(expr, first);
  const insertion = line ? planInsertion(steps, line) : null;
  const row = expr === 'row';
  const rowWritten = row && steps.some(s => /<-|←/.test(s));
  const activePart = issue !== null || done ? 2 : midway || editingResult ? 1 : 0;
  const summary = issue !== null ? '第 ' + (issue + 1) + ' 步待核对 · ' + (issue === 0 ? read : check)
    : done ? '再验一次 · ' + check : midway ? next : read;
  const compact = (s: string) => s.replace(/\s/g, '');
  const targetIndex = steps.findIndex(s => !statement &&
    compact(s).startsWith(compact(exercise.goal) + '='));
  const firstIndex = steps.findIndex(s => row ? /<-|←/.test(s)
    : compact(s).startsWith((expr === 'given' ? 'A.T' : compact(expr)) + '='));
  const existing = editingResult ? targetIndex : firstIndex; // A recorded line stays editable in place.
  const invalid = editingResult
    ? !statement && values.some(v => v.trim() && numberText(v) === null)
    : !!first.trim() && !line;
  const button = (id: Panel, label: string, Icon: typeof Compass) =>
    <button type="button" aria-expanded={panel === id} aria-controls="solve-body"
      className={panel === id ? 'is-open' : ''} onClick={()=>setPanel(panel === id ? null : id)}>
      <Icon size={16} aria-hidden/>{label}
    </button>;
  const goToStep = (index: number, label: string) => <button type="button" className="button secondary"
    disabled={busy} onClick={()=>focusLine(index)}><PencilLine size={16}/>{label}</button>;

  const editor = () => {
    if (pendingPhoto) return <p>先对照原稿检查识别结果，并勾选确认，再补写步骤。</p>;
    if (issue !== null) return <>
      <h3>{diagnosis?.status === 'uncertain' ? '先核对这一行的写法' : '从最早出错的一行改起'}</h3>
      <code>{steps[issue]}</code><p>{diagnosis?.steps[issue]?.reason}</p>
      {review && !sample && <div className="solve-recheck" key={issue + ':' + steps[issue]}>
        <strong>{review[0]}</strong>
        <details><summary>展开核对方法</summary><p>{review[1]}</p></details>
      </div>}
      {goToStep(issue, '修改第 ' + (issue + 1) + ' 步')}
    </>;
    if (done) return <><h3>{diagnosis?.coach?.label || '结果已核对'}</h3><p>试着合上步骤，口述为什么选这个方法。准备好后，用独立检验试一题新数字。</p></>;
    if (sample) return <><h3>找出示例里的错误</h3><p>对照解题思路检查已有步骤。要写自己的推导，请先点“新练习”。</p></>;
    if (editingResult && row && !rowWritten) return <>
      <h3>先写明行操作</h3><p>需要先记录哪一行减去几倍的哪一行，再提交变换后的矩阵。</p>
      <button className="button secondary" onClick={()=>setPanel('method')}>填写行操作</button>
    </>;
    if (midway && !editingResult && existing < 0 && (!row || rowWritten)) return <>
      <h3>已写的步骤通过了</h3>
      <p>继续沿你的方法推导。算好答案后，可以把它整理成题目要求的格式。</p>
      <div className="solve-inline">
        {goToStep(steps.length - 1, '回到推导')}
        <button className="button primary" onClick={()=>setPanel('result')}>继续填结果</button>
      </div>
    </>;
    if (existing >= 0) return <>
      <h3>{editingResult ? '已有一行结果' : '这一步已写进推导'}</h3>
      <code>{steps[existing]}</code>
      <p>{editingResult ? '要调整数值，直接编辑原来这行即可。' : '可以继续写中间步骤，或把自己算出的结果整理成最后一行。'}</p>
      <div className="solve-inline">
        {goToStep(existing, '查看第 ' + (existing + 1) + ' 步')}
        {!editingResult && <button className="button primary" onClick={()=>setPanel('result')}>继续填结果</button>}
      </div>
    </>;
    return <form onSubmit={event => {
      event.preventDefault();
      if (busy || !insertion || 'error' in insertion) return;
      write(insertion.steps);
      if (editingResult) {setEntries({}); setWidth(0);} else setFirst('');
      setPanel(null);
      focusLine(insertion.index);
    }}>
      <h3>{editingResult ? '把你的答案写成一步' : expr === 'given' ? '从题设开始' : '先算这一步'}</h3>
      {editingResult ? <>
        {matrix && shape[1] === null && <label className="solve-width">你找到了几个基向量？
          <select value={width} onChange={e=>setWidth(Number(e.target.value))}>
            <option value={0}>选择列数</option>
            {Array.from({length:rows}, (_,i)=><option key={i} value={i+1}>{i+1} 列</option>)}
          </select>
        </label>}
        {matrix && !!cols && <p>{rows} 行 × {cols} 列{shape[1] === null ? '，每个基向量占一列' : ''}</p>}
        {statement ? <input aria-label="你的判断" maxLength={80} placeholder="用一句话说明 A 是否一定可逆"
          value={values[0]} onChange={e=>setEntries({'0-0':e.target.value})}/>
          : !!cols && <div className="solve-equation">
            <code>{exercise.goal} =</code>
            <div className={matrix ? 'solve-matrix' : 'solve-single'} style={{gridTemplateColumns:'repeat(' + cols + ', minmax(0,1fr))'}}>
              {cellKeys.map((key,i)=><input key={key} type="text" spellCheck={false} autoComplete="off"
                aria-label={matrix ? '结果第 ' + (Math.floor(i/cols)+1) + ' 行第 ' + (i%cols+1) + ' 列' : '最终数值'}
                maxLength={24} value={values[i]} placeholder="?"
                onChange={e=>setEntries({...entries,[key]:e.target.value})}/>)}
            </div>
          </div>}
      </> : expr === 'given' ? <p>用 A.T 表示 A 的转置。先写对称性，下一行再写你的判断。</p> :
        <div className="solve-equation">
          <code>{row ? 'R2 ← R2 −' : displayExpr + ' ='}</code>
          <input type="text" maxLength={24} spellCheck={false} autoComplete="off" value={first}
            onChange={e=>setFirst(e.target.value)} aria-label={row ? '消元倍数' : '这一步的数值'} placeholder="?"/>
          {row && <code>× R1</code>}
        </div>}
      {!(statement || (row && !editingResult)) && <p className={invalid ? 'solve-warning' : ''}>
        {invalid ? '请填写整数或分数，分母须为正整数，数值不超过一亿。' : '可以填负数或分数，如 −3 或 2/5。'}
      </p>}
      {row && !editingResult && <p className={invalid ? 'solve-warning' : ''}>这里只填要减去的正整数倍数。</p>}
      {line ? <code className="solve-preview" aria-live="polite">{line}</code>
        : editingResult && matrix && !!cols && <code className="solve-preview">
          {exercise.goal} = [{Array.from({length:rows}, (_,r) =>
            '[' + values.slice(r*cols,(r+1)*cols).map(v => numberText(v) ?? '□').join(',') + ']').join(',')}]
        </code>}
      {insertion && 'error' in insertion ?
        <p role="status">{insertion.error === 'duplicate' ? '第 ' + (insertion.index + 1) + ' 步已有相同内容。' : '已满 30 步，请先合并或删去一行。'}</p>
        : <div className="solve-inline">
          <button type="submit" className="button primary" disabled={busy || !line}><ArrowDownToLine size={16}/>写入推导</button>
          <small>写入后可改，核验时才提交。</small>
        </div>}
    </form>;
  };

  return <section ref={wrapper} tabIndex={-1} className="solve-guide" aria-label="做题指引">
    <header>
      <div className="solve-summary">
        <span className="solve-compass"><Compass size={23} aria-hidden/></span>
        <div><h2>做题指引</h2>
          {draftStatus && <small className="work-save" role="status">{draftStatus} · 未核验</small>}{!expanded && <p aria-live="polite">{summary}</p>}</div>
      </div>
      <div className="solve-actions">
        {button('method', done ? '回看思路' : issue !== null ? '定位卡点' : midway ? '下一步' : '带我起步', Lightbulb)}
        {button('example', '看同类题', BookOpen)}
        {allowResult && button('result', '整理结果', Grip)}
      </div>
    </header>
    <div id="solve-body" hidden={!expanded}>
      {expanded && (panel === 'example' ?
        <div className="solve-example">
          <div>
            <span className="solve-kicker">换一组数 · 不计成绩</span>
            <MathBlock value={example.given}/>
            <h3>{example.prompt}</h3>
            <div className="solve-inline">
              {example.choices.map((opt,i)=><button type="button" key={opt} aria-pressed={choice === i}
                className={'solve-choice' + (choice !== null && i === example.answer ? ' correct' : '')}
                onClick={()=>setChoice(i)}>{opt}{choice !== null && i === example.answer && <CheckCircle2 size={16}/>}</button>)}
            </div>
          </div>
          <div className="solve-practice" aria-live="polite">
            {choice === null ? <><h3>先选一个做法</h3><p>选完就能看到这一步怎么算，再带着方法回到原题。原来的推导会保留。</p></> :
              <><h3>{choice === example.answer ? '判断正确' : '再看看这一步'}</h3>
                <MathBlock value={example.work}/><p>{example.explain}</p>
                <p><b>回到原题　</b>{example.bridge}</p>
                <div className="solve-inline">
                  <button className="button secondary" onClick={()=>showPanel('method')}><ArrowLeft size={15}/>回到本题</button>
                  <button className="text-button" onClick={()=>setChoice(null)}>重新选</button>
                </div>
              </>}
          </div>
        </div> :
        <div className="solve-method">
          <ol>
            {[[hasWork ? '回看题意' : '读题起步',read],['接着推导',next],['做完自查',check]].map(([title,body],i)=>
              <li className={i === activePart ? 'current' : ''} key={i}>
                <span>{i+1}</span><div><h3>{title}</h3><p>{body}</p></div>
              </li>)}
          </ol>
          <div className="solve-practice">{editor()}</div>
        </div>)}
      {expanded && <button className="solve-close" type="button" onClick={()=>showPanel(null)}><ChevronDown size={15}/>收起指引</button>}
    </div>
  </section>;
}
