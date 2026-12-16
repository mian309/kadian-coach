import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Bookmark, ChevronLeft, ChevronRight, Clock3, Grid2X2, Lightbulb } from 'lucide-react';
import type { StudyDrafts } from './studyDrafts';
import { MathBlock, Modal } from './components';
import {
  completion,
  clockLabel,
  emptyAnswer,
  incompleteSections,
  kinds,
  plainAnswer,
  type Attempt,
  type Sheet,
} from './assessment';
import { usePaper } from './usePaper';
import PaperInput from './PaperInput';
import { PaperReview, ReportSummary } from './PaperReview';
import type { ReviewCache } from './AiReview';
import { TutorDock } from './TutorDock';
import { paperTopic } from './aiChat';

function Timer({ record }: { record: Attempt }) {
  const [opened] = useState(Date.now);
  const [ticks, setTicks] = useState(0);
  useEffect(() => {
    const tick = () => setTicks(Math.max(0, Math.floor((Date.now() - opened) / 1000)));
    const id = window.setInterval(tick, 1000);
    document.addEventListener('visibilitychange', tick);
    return () => {
      window.clearInterval(id);
      document.removeEventListener('visibilitychange', tick);
    };
  }, [opened]);
  const spent = record.elapsed_seconds + ticks;
  const timed = record.mode === 'mock';
  const seconds = timed ? record.minutes * 60 - spent : spent;
  return (
    <span role="timer" className={'paper-timer' + (seconds < 0 ? ' overdue' : '')}>
      <Clock3 size={16} />
      {timed ? (seconds < 0 ? '超时' : '剩余') : '用时'} {clockLabel(seconds)}
    </span>
  );
}

function DraftCopy({ a, sheet }: { a: Attempt; sheet: Sheet }) {
  const rows = a.questions.flatMap((q, i) => {
    const answer = sheet.answers[i];
    if (!answer || completion(q, answer) === 'blank') return [];
    return [
      '第 ' + a.numbers[i] + ' 题',
      ...q.parts.map((p, j) => p.label + '  ' + plainAnswer(p, answer.cells[j])),
      answer.work,
      '',
    ];
  });
  if (!rows.length) return null;
  return (
    <details className="paper-copy">
      <summary>查看并复制本页未同步的作答</summary>
      <textarea
        aria-label="本页作答副本"
        readOnly
        rows={5}
        value={rows.join('\n')}
        onFocus={(e) => e.target.select()}
      />
    </details>
  );
}

function AnswerCard({
  a,
  sheet,
  go,
  index,
}: {
  a: Attempt;
  sheet: Sheet;
  go: (index: number) => void;
  index: number;
}) {
  const reviewing = !!a.report;
  return (
    <div className="answer-card">
      <p>
        {reviewing
          ? '按题号查看解答，橙色表示待补，蓝色为证明题。'
          : '点题号跳转。绿色已填完，橙色未填完，书签表示已标记。'}
      </p>
      {(['choice', 'fill', 'work', 'proof'] as const).map((kind) => {
        const indexes = a.questions.flatMap((q, i) => (q.kind === kind ? [i] : []));
        return (
          indexes.length > 0 && (
            <div key={kind}>
              <h3>
                {kinds[kind]} · {indexes.reduce((n, i) => n + a.questions[i].points, 0)} 分
              </h3>
              <div className="paper-number-grid">
                {indexes.map((i) => {
                  const state = reviewing
                    ? a.report!.items[i].manual
                      ? 'manual'
                      : a.redo.includes(i)
                        ? 'partial'
                        : 'done'
                    : completion(a.questions[i], sheet.answers[i]);
                  const mark = sheet.flags.includes(i);
                  const word = reviewing
                    ? { done: '已通过', partial: '待补', manual: '自评', blank: '未答' }[state]
                    : { done: '已填完', partial: '未填完', manual: '自评', blank: '未答' }[state];
                  return (
                    <button
                      type="button"
                      key={i}
                      className={state}
                      aria-current={index === i ? 'step' : undefined}
                      aria-label={'第 ' + a.numbers[i] + ' 题，' + word + (mark ? '，已标记' : '')}
                      onClick={() => go(i)}
                    >
                      {a.numbers[i]}
                      {mark && <Bookmark size={13} fill="currentColor" />}
                    </button>
                  );
                })}
              </div>
            </div>
          )
        );
      })}
    </div>
  );
}

type Props = {
  initial: Attempt;
  drafts: StudyDrafts;
  exit: () => void;
  pending: boolean;
  issue: string;
  reopen: (id: string) => void;
  retry: (a: Attempt) => void;
  learn: (topic: string) => void;
};
export default function PaperRunner({ initial, drafts, exit, pending, issue, reopen, retry, learn }: Props) {
  const paper = usePaper(initial, drafts);
  const { record: a, sheet, edit, conflict, stale, locked } = paper;
  const [reviewIndex, setReviewIndex] = useState(0);
  const [panel, setPanel] = useState<'card' | 'submit' | 'exit'>();
  const [discard, setDiscard] = useState<() => void>();
  const dialog = useRef<HTMLDialogElement>(null);
  const scroll = useRef<HTMLDivElement>(null);
  const unfinished = useRef<(() => boolean) | null>(null);
  const replies = useRef<ReviewCache>(new Map());
  const graded = !!a.report;
  const drill = a.mode === 'drill';
  const busy = pending || locked;
  const index = graded ? reviewIndex : sheet.position;
  const q = a.questions[index];
  const missing = incompleteSections(a.questions, sheet.answers);
  const marked = sheet.flags.includes(index);
  const answered = a.count - missing.length;
  const totalQuestions = a.questions.length;
  function top() {
    requestAnimationFrame(() => {
      scroll.current?.scrollTo({ top: 0 });
      scroll.current?.focus({ preventScroll: true });
    });
  }
  useEffect(() => {
    const node = dialog.current;
    node?.showModal();
    top();
    return () => node?.close();
  }, []);
  function guard(action: () => void) {
    if (!graded && unfinished.current?.()) setDiscard(() => action);
    else action();
  }
  function go(next: number) {
    setPanel(undefined);
    if (next === index) {
      top();
      return;
    }
    guard(() => {
      if (graded) setReviewIndex(next);
      else edit({ ...sheet, position: next });
      top();
    });
  }
  function back() {
    if (busy) return;
    guard(() => {
      if (conflict && paper.pending && !paper.localSafe) setPanel('exit');
      else if (graded || stale || conflict) exit();
      else if (paper.failure && paper.pending) setPanel('exit');
      else void paper.finish(false, exit);
    });
  }
  function submit() {
    setPanel(undefined);
    guard(
      () =>
        void paper.finish(true, () => {
          setReviewIndex(0);
          top();
        }),
    );
  }
  const cloudError = paper.failure || issue;
  const name = drill ? '分层练习' : a.title;
  return (
    <dialog
      ref={dialog}
      aria-label={name}
      className="paper-dialog"
      onCancel={(e) => {
        e.preventDefault();
        back();
      }}
    >
      <div className="paper-frame">
        <header className="paper-bar">
          <button type="button" className="paper-back" disabled={busy} onClick={back}>
            <ArrowLeft size={18} />
            {graded ? '返回' : '保存退出'}
          </button>
          <h2>{name}</h2>
          {graded ? <span className="paper-saved">已交卷</span> : <Timer record={a} />}
        </header>
        {!drill && (
          <div className="paper-progress">
            <span>
              {graded ? '复盘' : '已填完'} {graded ? index + 1 : answered} / {a.count}
            </span>
            <progress
              max={a.count}
              value={graded ? index + 1 : answered}
              aria-label={graded ? '查看进度' : '作答进度'}
            />
            <button type="button" onClick={() => setPanel('card')} disabled={busy || !!stale}>
              <Grid2X2 size={16} />
              答题卡
            </button>
          </div>
        )}
        {paper.archived && (
          <div className="paper-problem" role="status">
            <p>这份卷已交。下面是本页未同步的作答，只能复制，不会改动成绩。</p>
            <DraftCopy a={a} sheet={paper.archived} />
            <button type="button" className="text-button" onClick={paper.clearArchive}>
              清除本页副本
            </button>
          </div>
        )}
        {(cloudError || stale) && (
          <div className="paper-problem" role="alert">
            {stale ? (
              <>
                <p>
                  本页还有一份不同版本的草稿，当前显示服务器版本。用本页草稿继续将替换服务器上的本卷作答。
                </p>
                <DraftCopy a={a} sheet={stale} />
                <button type="button" className="text-button" onClick={() => paper.resolve(false)}>
                  保留服务器版本
                </button>
                <button type="button" className="text-button" onClick={() => paper.resolve(true)}>
                  使用本页草稿
                </button>
              </>
            ) : (
              <>
                <p>{cloudError}</p>
                {conflict && !graded && <DraftCopy a={a} sheet={sheet} />}
                {conflict ? (
                  <button type="button" className="text-button" onClick={() => guard(() => reopen(a.id))}>
                    读取最新版本
                  </button>
                ) : (
                  !graded && (
                    <button type="button" className="text-button" onClick={() => void paper.sync()}>
                      重试保存
                    </button>
                  )
                )}
              </>
            )}
          </div>
        )}
        <div className="paper-scroll" tabIndex={-1} ref={scroll}>
          <div className="paper-inner">
            {graded && <ReportSummary attempt={a} go={go} busy={busy} retry={() => retry(a)} />}
            <section className="paper-question" aria-label="题目">
              <div className="paper-meta">
                <span>
                  {drill ? a.level : '第 ' + a.numbers[index] + ' 题'} · {kinds[q.kind]} · {q.points} 分
                </span>
                {!drill && !graded && (
                  <button
                    type="button"
                    className="mark-question"
                    aria-pressed={marked}
                    disabled={busy || !!stale || conflict}
                    onClick={() =>
                      edit({
                        ...sheet,
                        flags: marked ? sheet.flags.filter((i) => i !== index) : [...sheet.flags, index],
                      })
                    }
                  >
                    <Bookmark size={16} fill={marked ? 'currentColor' : 'none'} />
                    {marked ? '已标记' : '标记'}
                  </button>
                )}
              </div>
              {q.kind !== 'choice' && q.kind !== 'fill' && <h2>{q.title}</h2>}
              <p className="paper-prompt">{q.prompt}</p>
              {q.latex && <MathBlock value={q.latex} />}
              {q.guide && !graded && (
                <details key={index} className="first-clue">
                  <summary>
                    <Lightbulb size={16} />
                    看第一步提示
                  </summary>
                  <p>{q.guide}</p>
                </details>
              )}
            </section>
            {graded ? (
              <PaperReview
                key={index}
                attempt={a}
                index={index}
                onCheck={paper.selfCheck}
                busy={busy}
                cache={replies}
                onLearn={learn}
              />
            ) : (
              <fieldset className="paper-controls" disabled={busy || !!stale || conflict}>
                <PaperInput
                  key={index}
                  question={q}
                  value={sheet.answers[index] || emptyAnswer()}
                  pending={unfinished}
                  onChange={(next) => edit({ ...sheet, answers: { ...sheet.answers, [index]: next } })}
                />
              </fieldset>
            )}
          </div>
        </div>
        {(drill || graded) && <TutorDock archiveKey={drafts.chatPrefix} paper hidden={!!panel || !!discard || conflict || !!stale}
          topic={paperTopic(a.id,index,q,(graded?a.answers:sheet.answers)[index])}/>}
        <footer className="paper-bottom">
          {!graded && (
            <span role="status" className="paper-save">
              {paper.status}
            </span>
          )}
          {!drill && (
            <button
              type="button"
              className="paper-prev"
              disabled={busy || index === 0 || !!stale || (!graded && conflict)}
              onClick={() => go(index - 1)}
            >
              <ChevronLeft size={16} />
              上一题
            </button>
          )}
          {!drill && !graded && index + 1 < totalQuestions && (
            <button
              type="button"
              className="paper-turnin"
              disabled={busy || !!stale || conflict}
              onClick={() => setPanel('submit')}
            >
              交卷
            </button>
          )}
          {index + 1 < totalQuestions ? (
            <button
              type="button"
              className="button primary"
              disabled={busy || !!stale || (!graded && conflict)}
              onClick={() => go(index + 1)}
            >
              下一题
              <ChevronRight size={17} />
            </button>
          ) : graded ? (
            <button type="button" className="button primary" disabled={busy} onClick={back}>
              {drill ? '返回题库' : '完成复盘'}
            </button>
          ) : (
            <button
              type="button"
              className="button primary"
              disabled={busy || !!stale || conflict}
              onClick={() => (drill && !missing.length ? submit() : setPanel('submit'))}
            >
              {drill ? '提交并查看解析' : '交卷'}
            </button>
          )}
        </footer>
      </div>
      {panel === 'card' && (
        <Modal title="答题卡" close={() => setPanel(undefined)}>
          <AnswerCard a={a} sheet={sheet} index={index} go={go} />
        </Modal>
      )}
      {panel === 'submit' && (
        <Modal title={drill ? '提交本题？' : '确认交卷？'} close={() => setPanel(undefined)}>
          <div className="paper-confirm">
            <p>
              已填完 {answered} / {a.count} 题
              {sheet.flags.length > 0 ? '，标记了 ' + sheet.flags.length + ' 题' : ''}
              。提交后不能更改原答，可以重练。
            </p>
            {missing.length > 0 && (
              <>
                <p>还有 {missing.length} 题未填完整，未填的得分格不计分。</p>
                <button type="button" className="text-button" onClick={() => go(missing[0])}>
                  {drill ? '继续填写' : '回到第 ' + a.numbers[missing[0]] + ' 题'}
                </button>
              </>
            )}
            <p>系统只核验结果格。证明题交卷后按评分点自评，AI 讲解要另外确认。</p>
            <div className="picture-actions">
              <button type="button" className="button secondary" onClick={() => setPanel(undefined)}>
                继续检查
              </button>
              <button type="button" className="button primary" onClick={submit}>
                {drill ? '确认提交' : '确认交卷'}
              </button>
            </div>
          </div>
        </Modal>
      )}
      {panel === 'exit' && (
        <Modal title="还有未同步的内容" close={() => setPanel(undefined)}>
          <div className="paper-confirm">
            <p>
              {paper.localSafe
                ? '草稿仅保存在当前标签页。关闭标签页可能丢失未同步的内容。'
                : '保存未成功，离开将丢失本页尚未同步的内容。'}
            </p>
            <div className="picture-actions">
              <button type="button" className="button secondary" onClick={exit}>
                仍然退出
              </button>
              <button
                type="button"
                className="button primary"
                onClick={() => {
                  setPanel(undefined);
                  void paper.finish(false, exit);
                }}
              >
                重试同步
              </button>
            </div>
          </div>
        </Modal>
      )}
      {discard && (
        <Modal title="还有未追加的笔迹或图片" close={() => setDiscard(undefined)}>
          <div className="paper-confirm">
            <p>只有得分格和正文会进入答卷。离开这道题会放弃本次未核对的图片和笔迹。</p>
            <div className="picture-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => {
                  setDiscard(undefined);
                  discard();
                }}
              >
                放弃并继续
              </button>
              <button type="button" className="button primary" onClick={() => setDiscard(undefined)}>
                回去核对
              </button>
            </div>
          </div>
        </Modal>
      )}
    </dialog>
  );
}
