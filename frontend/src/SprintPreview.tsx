import { useEffect, useId, useRef, useState } from 'react';
import { ChartNoAxesCombined, Check, ChevronLeft, ChevronRight } from 'lucide-react';
import { api, APIError } from './api';
import { daysBetween, type ExamDashboard } from './exam';
import { sprintSubmission, type PlanSubmission, sprintWeek, strategies, validPreview, type SprintDay, type SprintOption, type SprintResult } from './sprint';
import type { PlanInput } from './studyDrafts';
import './sprint.css';

type Props = {
  data: ExamDashboard;
  fields: PlanInput;
  busy: boolean;
  onApply: (values: PlanSubmission) => Promise<void>;
};

export function SprintPreview(props: Props) {
  // Edits, even those made while a preview request is in flight, discard that comparison.
  return <Comparison key={JSON.stringify([props.fields, props.data.today, props.data.plan?.version])} {...props} />;
}

function Comparison({ data, fields, busy, onApply }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<SprintResult>();
  const [chosen, setChosen] = useState(0);
  const trigger = useRef<HTMLButtonElement>(null);
  const request = useRef(0);
  const panel = useId();
  const days = daysBetween(data.today, fields.exam_date) + 1;
  const ready = days >= 1 && days <= 31 && fields.scope.length > 0;
  const narrow = fields.scope.length < Object.keys(data.topics).length;
  const version = data.plan?.version ?? 0;

  useEffect(() => {
    setResult(undefined);
    setLoading(false);
    setError('');
    return () => { request.current++; };
  }, [data]);

  async function compare() {
    const turn = ++request.current;
    setLoading(true);
    setError('');
    try {
      const preview = await api<SprintResult>('/exam/sprint', 'POST', { ...fields, expected_version: version });
      if (turn !== request.current) return;
      if (!validPreview(preview, fields, data.today, version, Object.keys(data.topics))) {
        setError('预览与当前日期或复习范围不一致。请刷新进度后重新对比。');
        return;
      }
      setChosen(0);
      setResult(preview);
    } catch (e) {
      if (turn === request.current) setError(e instanceof APIError && e.status === 409
        ? '复习计划已更新。请点上方的「刷新进度」，再重新对比。'
        : e instanceof Error ? e.message : '暂时无法对比，请稍后再试。');
    } finally {
      if (turn === request.current) setLoading(false);
    }
  }

  function close() {
    request.current++;
    setLoading(false);
    setResult(undefined);
    trigger.current?.focus();
  }

  const active = result?.options[chosen];
  return <section className="sprint-preview" aria-label="智能冲刺" data-open={!!result || loading}>
    <div className="sprint-heading">
      <div>
        <h3><ChartNoAxesCombined size={18} aria-hidden="true" />智能冲刺</h3>
        <p>{ready
          ? `含考试日共 ${days} 天，每天 ${fields.daily_minutes} 分钟。从下方已选的 ${fields.scope.length} 个专题里试排三种方案。`
          : fields.scope.length ? '请先选择今天至未来 30 天内的考试日期。' : '请先在下方选择要复习的专题。'}
          {narrow && ready && '想扩大范围，可在下方点「选择六章全部」。'}</p>
      </div>
      <button type="button" className="button secondary" ref={trigger} disabled={busy || !ready}
        aria-controls={panel} aria-expanded={!!result || loading} onClick={result || loading ? close : compare}>
        {loading ? '取消对比' : result ? '收起对比' : '对比冲刺方案'}
      </button>
    </div>
    <div id={panel}>
      {loading && <p role="status">正在按每天的可用时间试排…</p>}
      {error && <p className="sprint-warning" role="alert">{error}</p>}
      {result && active && <>
        <div className="sprint-compare" role="group" aria-label="选择冲刺方案">
          <div className="sprint-row" aria-hidden="true">
            <span>方案</span><span>覆盖</span><span>检测</span><span>待学时间</span><span>未排入</span>
          </div>
          {result.options.map((option, i) => <button type="button" className="sprint-row" key={option.id}
            aria-label={strategies[option.id]} aria-pressed={i === chosen} aria-describedby={panel + option.id}
            data-sprint={option.id} onClick={() => setChosen(i)}>
            <strong>{strategies[option.id]}{i === chosen && <Check size={14} aria-hidden="true" />}</strong>
            <span>{option.chapters} 章</span><span>{option.checks} 次</span><span>{option.minutes} 分</span>
            <span className={option.deferred ? 'sprint-late' : ''}>{option.deferred} 项</span>
            <span hidden id={panel + option.id}>覆盖 {option.chapters} 章，检测 {option.checks} 次，待学 {option.minutes} 分钟，未排入 {option.deferred} 项</span>
          </button>)}
        </div>
        <p className="sprint-caption">覆盖和检测含已完成的任务。待学时间只统计已排入的剩余任务和今天预留的复测。</p>
        <Choice key={active.id} previewKey={result.preview_key} option={active} fields={fields} busy={busy} data={data} onApply={onApply} />
        <button type="button" className="text-button sprint-close" onClick={close}>收起对比，继续手动制定计划</button>
      </>}
    </div>
  </section>;
}

function Choice({ option, data, fields, busy, onApply, previewKey }: Props & { option: SprintOption; previewKey?:string }) {
  const [confirm, setConfirm] = useState(false);
  const action = useRef<HTMLButtonElement>(null);
  const label = strategies[option.id];
  const title = (id: string) => data.topics[id].title;
  const names = (ids: string[]) => ids.map(title).join('、');
  const remaining = option.remaining_topics.length;
  const dropped = data.plan?.scope.filter(id => !option.scope.includes(id)) ?? [];
  const moveFocus = useRef(false);
  const toggleConfirm = () => {
    moveFocus.current = true;
    setConfirm(value => !value);
  };
  useEffect(() => {
    if (moveFocus.current) action.current?.focus();
    moveFocus.current = false;
  }, [confirm]);

  return <div className="sprint-choice">
    <p aria-live="polite"><strong>{label}</strong>　{option.reason}</p>
    <details className="sprint-scope">
      <summary>查看 {option.scope.length} 个专题和入选原因{remaining > 0 && `，另有 ${remaining} 个未选入`}</summary>
      <dl>{option.topics.map(topic => <div key={topic.id}>
        <dt>{title(topic.id)}</dt><dd>{topic.reason}</dd>
      </div>)}</dl>
      {remaining > 0 && <p>本方案未选入的专题有{names(option.remaining_topics)}。</p>}
    </details>
    {!!option.gaps.length && <details className="sprint-gaps">
      <summary>有 {option.gaps.length} 个专题的部分前置知识未选入</summary>
      {option.gaps.map(gap => <p key={gap.id}>复习「{title(gap.id)}」前，先确认自己会{names(gap.needs)}。</p>)}
    </details>}
    <DailySchedule days={option.days} budget={fields.daily_minutes} />
    {option.deferred > 0 && <p className="sprint-warning">考试前排不下 {option.deferred} 项任务。可增加每天的时间，或缩小范围后再对比。</p>}
    {!confirm ? <div className="sprint-action">
      <span>目前仅为预览，确认后才会更新日程。</span>
      <button type="button" className="button primary" ref={action} onClick={toggleConfirm}>采用{label}</button>
    </div> : <div className="sprint-confirm">
      <p role="status">确定保存「{label}」吗？从今天排至 {fields.exam_date}，每天 {fields.daily_minutes} 分钟，选入 {option.scope.length} 个专题。</p>
      <p>{names(option.scope)}。</p>
      {dropped.length > 0 && <p className="sprint-warning">原计划中有 {dropped.length} 个专题将移出本轮日程，学习记录会保留。</p>}
      <div className="sprint-action">
        <button ref={action} type="button" className="text-button" onClick={toggleConfirm}>返回对比</button>
        <button type="button" className="button primary" disabled={busy}
          onClick={() => void onApply(sprintSubmission(fields, option, previewKey))}>{busy ? '正在保存…' : '确认并保存计划'}</button>
      </div>
    </div>}
  </div>;
}

function DailySchedule({ days, budget }: { days: SprintDay[]; budget: number }) {
  const [index, setIndex] = useState(0);
  const current = days[index];
  const week = sprintWeek(days, index);
  const fraction = (time: number) => ({ height: Math.min(100, time * 100 / budget) + '%' });
  return <div className="sprint-calendar">
    <div className="sprint-week">
      <strong>每天的时间分配</strong>
      {days.length > 7 && <div>
        <button type="button" aria-label="前 7 天" disabled={week.previous < 0} onClick={() => setIndex(week.previous)}><ChevronLeft size={17} /></button>
        <span>{week.start / 7 + 1} / {Math.ceil(days.length / 7)}</span>
        <button type="button" aria-label="后 7 天" disabled={week.next >= days.length} onClick={() => setIndex(week.next)}><ChevronRight size={17} /></button>
      </div>}
    </div>
    <div className="sprint-days" role="group" aria-label="选择日期查看任务">
      {week.entries.map((day, i) => <button type="button" key={day.date} className="sprint-day"
        aria-pressed={day === current} onClick={() => setIndex(week.start + i)}
        aria-label={`${day.date}，已用 ${day.spent} 分钟，待学 ${day.minutes} 分钟`}>
        <b>{day.minutes + day.spent}</b>
        <span className="sprint-bar">
          <i style={fraction(day.spent)} /><i style={fraction(day.reserved)} /><i style={fraction(day.minutes - day.reserved)} />
        </span>
        <span>{!week.start && !i ? '今天' : day.date.slice(5).replace('-', '/')}</span>
      </button>)}
    </div>
    <div className="sprint-note" aria-live="polite">
      <strong>{current.date.slice(5).replace('-', '/')}　预计占用 {current.spent + current.minutes} / {budget} 分钟</strong>
      {current.spent > 0 && <p>已完成的任务按 {current.spent} 分钟计。</p>}
      {current.reserved > 0 && <p>已为到期复测预留 {current.reserved} 分钟。</p>}
      <p>{current.tasks.length ? current.tasks.join('、') : '当天没有其他待做任务。'}</p>
    </div>
  </div>;
}
