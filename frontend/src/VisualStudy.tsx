import { useEffect, useRef, useState } from 'react';
import { ArrowRight, BookOpen, Check, RotateCcw, X } from 'lucide-react';
import { api, APIError } from './api';
import { MathBlock, Modal } from './components';
import { CHAPTERS } from './course';
import { sequence, type AnswerResult, type VisualQuestion } from './study';
import { StudyDiagram } from './StudyDiagram';

export type VisualFocus = { id: string; filter: string; phase?: 0 | 1 };
export type OpenVisual = (focus: VisualFocus) => void;
const letters = 'ABC';

export function Comparison({ question, initial = 0, compact = false, onPhase }: {
  question: VisualQuestion; initial?: 0 | 1; compact?: boolean; onPhase?: (value: 0 | 1) => void;
}) {
  const [phase, setPhase] = useState<0 | 1>(initial);
  return <figure className="comparison">
    <StudyDiagram question={question} phase={phase}/>
    <figcaption className={compact ? 'sr-visual' : undefined} aria-live="polite">
      {question.frames[phase].caption}
    </figcaption>
    <div className="plot-switch" role="group" aria-label="对比图形">
      {([0,1] as const).map(i => <button key={i} aria-pressed={phase === i}
        onClick={() => {setPhase(i); onPhase?.(i);}}>{question.frames[i].label}</button>)}
    </div>
  </figure>;
}

export function VisualStudy({ questions, focus, close, onResult, reload, onPractice, onLearn }: {
  questions: VisualQuestion[]; focus: VisualFocus; close: () => void;
  onResult: (id: string, result: AnswerResult) => void; reload: () => void;
  onPractice: (id: string) => void; onLearn: (id: string) => void;
}) {
  const [current, setCurrent] = useState(focus);
  const [retry, setRetry] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [conflict, setConflict] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  const feedback = useRef<HTMLDivElement>(null);
  const q = questions.find(item => item.id === current.id)!;
  const result = retry ? null : q.result;
  const remaining = sequence(questions, 'wrong');
  // Keep a just-corrected question visible until the learner has read the explanation.
  const group = sequence(questions, current.filter);
  const visible = group.includes(q) ? group : [q, ...group];
  const index = visible.indexOf(q);
  const next = visible[(index+1)%visible.length];

  useEffect(() => {
    title.current?.focus({preventScroll:true});
    title.current?.closest('dialog')?.scrollTo(0, 0);
  }, [q.id, retry]);
  function move(id: string, filter = current.filter) {
    setCurrent({ id, filter });
    setRetry(false);
    setError('');
    setConflict(false);
  }
  async function answer(choice: number) {
    if (busy || result || conflict) return;
    setBusy(true);
    setError('');
    try {
      const saved = await api<AnswerResult>('/visual-study/' + q.id, 'POST', {
        choice, expected_attempts: q.result?.attempts ?? 0,
      });
      onResult(q.id, saved);
      setRetry(false);
      requestAnimationFrame(() => {
        feedback.current?.focus({preventScroll:true});
        feedback.current?.scrollIntoView({block:'nearest'});
      });
    } catch (e) {
      setConflict(e instanceof APIError && e.status === 409);
      setError(e instanceof Error ? e.message : '没有收到保存结果，请重新读取。');
    } finally {
      setBusy(false);
    }
  }
  return <Modal wide title="图解练习" close={close}>
    <div className="visual-body">
      <div className="question-pickers">
        <select aria-label="图解章节" value={current.filter} disabled={busy}
          onChange={e => { const filter = e.target.value; move(sequence(questions, filter)[0].id, filter); }}>
          <option value="all">全部 {questions.length} 题</option>
          <option value="wrong" disabled={!remaining.length}>待重练 {remaining.length} 题</option>
          {CHAPTERS.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
        </select>
        <select aria-label="选择图解题" value={q.id} disabled={busy} onChange={e => move(e.target.value)}>
          {visible.map((item,i) => <option value={item.id} key={item.id}>
            {i+1}. {item.title} {item.result ? item.result.is_correct ? '✓' : '待重练' : ''}
          </option>)}
        </select>
      </div>
      <div className="visual-layout">
        <Comparison question={q} key={q.id} initial={current.phase}/>
        <section className="visual-question">
          <small>{q.topic}</small>
          <h3 tabIndex={-1} ref={title}>{q.title}</h3>
          <p>{q.prompt}</p>
          <div className="visual-options" aria-busy={busy}>
            {q.options.map((option, i) => {
              const mark = !result ? '' : i === result.correct ? 'right' : i === result.latest_choice ? 'miss' : '';
              return <button key={i} disabled={busy || !!result || conflict} className={mark} onClick={() => void answer(i)}>
                <b>{letters[i]}</b>{option}
                {mark === 'right' ? <Check size={16} aria-label="正确答案"/> : mark === 'miss' && <X size={16} aria-label="本次误选"/>}
              </button>;
            })}
          </div>
          {!result && <small role="status">{busy ? '正在保存…' : '选中即提交。图解不计入独立练习或摸底成绩。'}</small>}
        </section>
      </div>
      {error && <div className="visual-error" role="alert">{error} <button className="text-button"
        onClick={() => {close(); reload();}}>重新读取进度</button></div>}
      {result && <div className="visual-feedback" ref={feedback} tabIndex={-1} role="status">
        <div><strong>{result.is_correct ? '答对了' : '再想一步'} · 正解 {letters[result.correct]}</strong>
          <span>首答 {letters[result.first_choice]} · 最近 {letters[result.latest_choice]} · 共 {result.attempts} 次</span></div>
        <p>{result.feedback}</p><MathBlock value={result.formula}/><p>{result.reasoning}</p>
      </div>}
      <footer>
        {result && <>
          <button className="text-button" onClick={() => setRetry(true)}><RotateCcw size={15}/>重练</button>
          <button className="text-button" onClick={() => {close(); onLearn(q.concept_id);}}><BookOpen size={15}/>查看讲义</button>
          <button className="button primary" onClick={() => {close(); onPractice(q.exercise_id);}}>自己写推导 <ArrowRight size={16}/></button>
        </>}
        {visible.length > 1 ? <button disabled={busy} className="button secondary" onClick={() => move(next.id)}>
          下一题 <ArrowRight size={16}/></button> : <button className="button secondary" onClick={close}>返回</button>}
      </footer>
    </div>
  </Modal>;
}
