import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowRight, BookOpen, CalendarDays, Check, CheckCircle2, FileCheck2, RefreshCw, Target, X } from 'lucide-react';
import { api } from './api';
import { ChapterPicker } from './CourseLesson';
import { CourseScope } from './CourseScope';
import { scopeMinutes } from './course';
import { RemediationDesk } from './RemediationDesk';
import { MathBlock } from './components';
import { dayOffset, daysBetween, todayQueue, type ExamAction, type ExamAnswer, type ExamAttempt, type ExamDashboard, type ExamTask, type ReviewCard } from './exam';

type Tab = 'today' | 'schedule' | 'check' | 'cards' | 'repair';
const TABS: { id: Tab; title: string }[] = [{ id: 'today', title: '今日复习' }, { id: 'schedule', title: '复习日程' }, { id: 'check', title: '章节摸底' }, { id: 'cards', title: '考前速记' }, { id: 'repair', title: '补弱清单' }];
const KIND = { read: '补条件', exercise: '写推导', independent: '独立做', recall: '主动回忆', check: '混合检测' };
const SIGNAL: Record<string, string> = { confident_error: '有把握却答错', needs_review: '需要补习', fragile_correct: '答对但把握不足', secure_correct: '答对且有把握' };

function reveal(element: HTMLElement | null) {
  if (!element?.getClientRects().length) return;
  element.focus({ preventScroll: true });
  element.scrollIntoView({ block: 'start', behavior: 'instant' });
}

export function ExamCenter({ onAction, onLearn, initial, guest }: { guest: boolean; initial: import('./study').ExamLink; onAction: (action: ExamAction) => void; onLearn: (id: string) => void }) {
  const [data, setData] = useState<ExamDashboard | null>(null);
  const [tab, setTab] = useState<Tab>(initial.tab);
  const [editing, setEditing] = useState(false);
  const [cardId, setCardId] = useState(initial.id ?? 'determinant');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [checkScope, setCheckScope] = useState<string[]>(initial.scope ?? ['determinant', 'determinant-properties']);
  const [cardChapter, setCardChapter] = useState('all');
  const [confirmCancel, setConfirmCancel] = useState(false);
  const inFlight = useRef(false);
  const panel = useRef<HTMLDivElement>(null);
  const [destination, setDestination] = useState<'editor' | 'today' | 'report' | 'cards' | 'scope' | null>(null);
  // Move focus only after an explicit transition. Background refreshes must not move the reader.
  useLayoutEffect(() => {
    if (!destination || !panel.current) return;
    const selectors = {editor: '.exam-plan-editor h2', today: '.exam-notice', report: '.exam-report-score',
      cards: '.exam-revision-card h3', scope: '.exam-check h2'};
    reveal(panel.current.querySelector<HTMLElement>(selectors[destination]));
    setDestination(null);
  }, [destination]);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    let ignore = false;
    void api<ExamDashboard>('/exam').then(value => { if (!ignore) setData(value); }).catch(e => { if (!ignore) setError(e.message); });
    return () => { ignore = true; alive.current = false; };
  }, []);
  async function run<T>(work: () => Promise<T>): Promise<T | undefined> {
    if (inFlight.current) return;
    inFlight.current = true; setBusy(true); setError(''); setNotice('');
    try { return await work(); } catch (e) { if (alive.current) setError(e instanceof Error ? e.message : '操作没有完成，请刷新后重试。'); }
    finally { inFlight.current = false; if (alive.current) setBusy(false); }
  }
  const reload = () => void run(async () => { const value = await api<ExamDashboard>('/exam'); if (alive.current) { setData(value); setReloadKey(old => old + 1); } });
  const act = (action: ExamAction) => {
    if (action.kind === 'card') { setCardId(action.id); setCardChapter('all'); setTab('cards'); setDestination('cards'); }
    else if (action.kind === 'check') { if (action.scope) setCheckScope(action.scope); setTab('check'); if (!data?.draft) setDestination('scope'); }
    else onAction(action);
  };
  const begin = () => void run(async () => {
    if (data?.draft) { setTab('check'); return; }
    const draft = await api<ExamAttempt>('/exam/attempts', 'POST', {scope: checkScope});
    if (alive.current) { setData(old => old && { ...old, draft }); setTab('check'); }
  });
  const cancel = () => void run(async () => {
    if (!data?.draft) return;
    await api('/exam/attempts/' + data.draft.id, 'DELETE', {expected_version: data.draft.version});
    const updated = await api<ExamDashboard>('/exam');
    if (alive.current) { setData(updated); setConfirmCancel(false); setNotice('未提交草稿已取消，可以重新选择检测范围。历史报告仍保留。'); }
  });
  async function saveAnswers(attempt: ExamAttempt, answers: Record<string, ExamAnswer>, submit: boolean) {
    return run(async () => {
      const saved = await api<ExamAttempt>('/exam/attempts/' + attempt.id, 'PUT', { expected_version: attempt.version, answers, submit });
      if (!alive.current) return saved;
      if (submit) {
        setData(old => old && { ...old, draft: null, latest: saved });
        setNotice('检测已提交。根据结果调整日程后，新的优先顺序才会应用到计划。');
        setDestination('report');
        const refreshed = await api<ExamDashboard>('/exam');
        if (alive.current) setData(refreshed);
      } else setData(old => old && { ...old, draft: saved });
      return saved;
    });
  }
  const acknowledge = (task: ExamTask) => void run(async () => {
    const updated = await api<ExamDashboard>('/exam/acknowledge', 'POST', { expected_version: data!.plan!.version, task_id: task.id, done: !task.done });
    if (alive.current) { setData(updated); setNotice(task.done ? '已撤销这项自报记录。' : '已记录；阅读和回忆不会增加独立首答成绩。'); }
  });
  async function savePlan(values: { exam_date: string; daily_minutes: number; scope: string[] }) {
    await run(async () => {
      const updated = await api<ExamDashboard>('/exam/plan', 'POST', { ...values, expected_version: data?.plan?.version || 0 });
      if (alive.current) {
        setData(updated); setEditing(false); setTab('today');
        setNotice(guest ? '日程已保存到当前访客空间。换设备前，请在账号设置里注册并保留进度。' : '复习日程已保存。登录同一账号可在其他设备继续。');
        setDestination('today');
      }
    });
  }
  if (!data) return <section className="exam-loading"><h1>期末复习</h1>{error ? <><p role="alert">{error}</p><button className="button primary" onClick={reload} disabled={busy}>重新加载</button></> : <p role="status">正在加载你的复习安排…</p>}</section>;
  const plan = data.plan;
  const queue = todayQueue(data);
  const completed = plan?.tasks.filter(t => t.done).length || 0;
  const days = plan ? daysBetween(data.today, plan.exam_date) : null;
  const report = data.latest?.report;
  const openEditor = () => { setEditing(true); setTab('schedule'); setDestination('editor'); };
  return <div ref={panel} className="exam-center page-enter">
    <header className="exam-heading"><div><p className="eyebrow">线性代数六章 · 从条件理解到考前复测</p><h1>把复习，安排到每一步。</h1><p>从薄弱点出发，留下自己会做的证据。</p></div><div className="exam-heading-actions"><button className="text-button" onClick={reload} disabled={busy}><RefreshCw size={15} />刷新进度</button><button className="button secondary" onClick={openEditor} disabled={busy}><CalendarDays size={17} />{plan ? '调整复习计划' : '制定复习计划'}</button></div></header>
    <section className="exam-summary" aria-label="复习计划概况">
      <div className="exam-countdown"><CalendarDays size={24} /><div>{days === null ? <strong>定下你的考试日期</strong> : <strong>{days < 0 ? '本轮考试日期已过' : days === 0 ? '今天考试' : `距考试 ${days} 天`}</strong>}<span>{plan ? `${plan.exam_date} · 北京时间` : '未来 30 天内，自选复习节奏'}</span></div></div>
      <div className="exam-summary-stat"><strong>{plan ? `${plan.daily_minutes} 分钟` : '20–60 分钟'}</strong><span>每天计划投入</span></div>
      <div className="exam-summary-stat"><strong>{plan ? `${completed} / ${plan.tasks.length}` : '先摸底，再安排'}</strong><span>{plan ? '已完成任务（含自报阅读）' : '按考纲选择章节与专题'}</span></div>
    </section>
    <nav className="exam-tabs" aria-label="复习内容">{TABS.map(t => <button key={t.id} disabled={busy} aria-pressed={tab === t.id} onClick={() => setTab(t.id)}>{t.title}{t.id === 'check' && data.draft && <span className="exam-dot" aria-label="有未完成检测" />}</button>)}</nav>
    {error && <div className="exam-alert" role="alert"><span>{error}</span><button className="text-button" onClick={reload} disabled={busy}>刷新记录</button></div>}
    {notice && <p className="exam-notice" tabIndex={-1} role="status">{notice}</p>}
    {/* Keep unsaved fields across review tabs without showing a second form in the active panel. */}
    {(editing || !plan) && <div hidden={tab !== 'schedule'}>
      <PlanEditor key={reloadKey} data={data} busy={busy} onSave={savePlan} onClose={() => setEditing(false)} />
    </div>}
    {tab === 'today' && <>
      {!plan ? <section className="exam-welcome"><div><h2>先知道哪里卡，再决定练什么。</h2><p>选好日期和每天能用的时间，计划会结合摸底结果与最近的推导记录安排专题。每项任务都能直接开始。</p><div className="exam-actions"><button className="button primary" onClick={openEditor}>制定我的复习计划 <ArrowRight size={17} /></button><button className="button secondary" onClick={() => setTab('check')} disabled={busy}>{data.draft ? '继续章节摸底' : '按考试范围摸底'}</button></div></div><ol className="exam-path"><li><span>01</span><div><strong>找到卡点</strong><p>错在哪一步，缺哪个条件。</p></div></li><li><span>02</span><div><strong>换题自己做</strong><p>把看懂转成独立作答。</p></div></li><li><span>03</span><div><strong>隔几天再检验</strong><p>三日复测检查能否保留。</p></div></li></ol></section> : <section className="exam-today">
        <div className="exam-section-heading"><div><h2>今天，从这里开始</h2><p>接下来约 {queue.minutes} 分钟，今天已完成任务按 {queue.spent} 分钟预留。均为任务估算，非实际计时。</p></div><span className="exam-date">{data.today.slice(5).replace('-', ' / ')}</span></div>
        {plan.expired && <div className="exam-alert">考试日期已过。调整日期后可继续排期；已完成记录会保留。<button className="text-button" onClick={openEditor}>调整日期</button></div>}
        {plan.overdue > 0 && <p className="exam-soft-note">还有 {plan.overdue} 项过去的安排未完成，已优先纳入今日候选。调整计划可从今天重新排期。</p>}
        {queue.due.map(task => <article className="exam-task exam-task-due" key={task.id}><div className="exam-task-icon"><RefreshCw size={20} /></div><div className="exam-task-copy"><span className="exam-task-kind">已到复测时间</span><h3>{task.title}</h3><p>距离独立练习已满三天，现在换一道题检查保留情况。</p></div><span className="exam-minutes">约 {task.minutes} 分钟</span><button className="button primary" disabled={busy} onClick={() => act(task.action)}>开始复测</button></article>)}
        {queue.tasks.map(task => <TaskRow key={task.id} task={task} busy={busy} onAct={act} onAcknowledge={acknowledge} />)}
        {!queue.tasks.length && !queue.due.length && <div className="exam-empty"><CheckCircle2 size={26} /><h3>{completed === plan.tasks.length ? '这份计划中的任务已完成' : plan.expired ? '调整日期后继续复习' : queue.remaining > 0 ? '剩余预算放不下下一项任务' : '今天的安排已完成，或下一项尚未到日期'}</h3><p>完成计划不代表全部掌握。还可以检查独立首答与复测记录，或到日程提前学习下一项。</p><button className="button secondary" onClick={() => setTab('schedule')}>查看完整日程</button></div>}
        {queue.remaining > 0 && <p className="exam-soft-note">当天预算内还有 {queue.remaining} 项未放入此列表。可到日程查看，或调整每天的投入时间。</p>}
        {plan.deferred > 0 && <div className="exam-alert">考前时间不足，{plan.deferred} 项尚未排入。建议缩小复习范围或增加每天的时间。<button className="text-button" onClick={openEditor}>调整安排</button></div>}
        {days !== null && days >= 0 && days < 3 && <p className="exam-soft-note">距离考试不足三天，今天新做的独立练习来不及在考前完成三日复测；可考后继续检验。</p>}
      </section>}
      {!!data.remediation?.items.length&&<section className="remediation-entry"><div><strong>还有 {data.remediation.items.length} 道检测题值得回看</strong><p>包括有把握却答错和答对但不确定的题，已按专题整理。</p></div><button className="button secondary" onClick={()=>setTab('repair')}>打开补弱清单 <ArrowRight size={16}/></button></section>}
      <Evidence data={data} onLearn={onLearn} />
    </>}
    {plan?.prerequisite_gaps && plan.prerequisite_gaps.length > 0 && <details className="course-gap"><summary>所选范围有前置知识未纳入计划</summary><p>计划尊重你的考试范围；遇到这些卡点时，可以先回看下面的知识。</p>{plan.prerequisite_gaps.map(gap => <div key={gap.id}><strong>{data.cards[gap.id].title}</strong><span> 建议先理解：</span>{gap.needs.map(id => <button className="text-button" key={id} onClick={() => onLearn(id)}>{data.cards[id].title}</button>)}</div>)}</details>}
    {tab === 'schedule' && plan && <section className="exam-schedule"><div className="exam-section-heading"><div><h2>每天都有具体的一步</h2><p>完成情况自动核验；“补条件”和“主动回忆”为本人确认。重排保留已安排题目，练习与独立题按同题核验。</p></div><button className="text-button" onClick={openEditor}><RefreshCw size={15} />从今天重排</button></div>
      {Array.from(new Set(plan.tasks.map(t => t.date))).sort((a, b) => (a || '9999').localeCompare(b || '9999')).map(day => <section className="exam-day" key={day || 'deferred'}><div className="exam-day-label"><strong>{day ? day.slice(5).replace('-', ' / ') : '待安排'}</strong><span>{day === data.today ? '今天' : day && day < data.today ? '此前安排' : day ? '复习日' : '预算不足'}</span><small>约 {plan.tasks.filter(t => t.date === day).reduce((n, t) => n + t.minutes, 0)} 分钟</small></div><div className="exam-day-tasks">{plan.tasks.filter(t => t.date === day).map(task => <TaskRow key={task.id} task={task} busy={busy} onAct={act} onAcknowledge={acknowledge} />)}</div></section>)}
      <p className="exam-soft-note">到期的三日复测会在“今日复习”优先出现，占用当天预算。没有排满的日期可以休息，不会自动添加无关任务。</p>
    </section>}
    {(tab === 'check' || data.draft) && <section className="exam-check" hidden={tab !== 'check'}>
      <div className="exam-section-heading"><div><h2 tabIndex={-1}>{data.draft ? `章节摸底 · ${data.draft.form} 卷 · ${data.draft.questions.length} 题` : '先选考试范围，再找复习起点'}</h2><p>每专题 2 题，预计每题 1 分钟。先独立作答，整套提交后显示解析。</p></div>{!data.draft && <button className="button primary" onClick={begin} disabled={busy || !checkScope.length}>{report ? '按所选范围再检测' : '开始章节摸底'}</button>}</div>
      <p className="exam-soft-note">各专题 A / B 两套题交替使用，重复练习可能记住答案。每次只检测所选范围，结果用于安排复习，不代表整门课掌握度或期末预测分。</p>
      {!data.draft && <div className="course-check-scope"><CourseScope chapters={data.chapters} topics={data.topics} value={checkScope} onChange={setCheckScope} label="这次摸底的范围" disabled={busy}/><p>所选 {checkScope.length} 个专题 · {checkScope.length * 2} 题 · 约 {checkScope.length * 2} 分钟。可以只测一章，也可以跨章组合。</p></div>}
      {data.draft && <div className="exam-soft-note"><p>当前草稿：{data.draft.scope.map(id => data.cards[id].title).join('、')}。取消草稿后才能换范围。</p>{confirmCancel ? <div className="exam-actions"><span>取消后，此草稿中的选择将删除。</span><button className="button secondary" onClick={cancel} disabled={busy}>确认取消草稿</button><button className="text-button" onClick={() => setConfirmCancel(false)} disabled={busy}>继续保留</button></div> : <button className="text-button" onClick={() => setConfirmCancel(true)} disabled={busy}>取消本次未提交检测</button>}</div>}
      {data.draft ? <ExamQuiz key={data.draft.id + ':' + reloadKey} attempt={data.draft} guest={guest} active={tab === 'check'} busy={busy} save={saveAnswers} /> : report ? <div className="exam-report">
        <div className="exam-report-score" tabIndex={-1} role="group" aria-label="本次检测结果"><FileCheck2 size={30} /><div><strong>{report.correct} / {report.total}</strong><p>最近一套答对题数 · {data.latest?.form} 卷</p></div><button className="button secondary" onClick={openEditor}>按这次结果调整计划</button></div>
        <div className="exam-report-topics">{[...report.concepts].sort((a,b) => b.priority-a.priority).map(topic => <article key={topic.id}><div><strong>{topic.title}</strong><span>{topic.correct}/{topic.total} 题正确</span></div><p>{topic.reason}</p>{!!topic.prerequisites?.length && <p className="course-report-prerequisites">先回看：{topic.prerequisites.map(id => <button key={id} className="text-button" onClick={() => onLearn(id)}>{data.cards[id].title}</button>)}</p>}<button className="text-button" onClick={() => { setCardId(topic.id); setCardChapter('all'); setTab('cards'); setDestination('cards'); }}>复习这一专题 <ArrowRight size={14} /></button></article>)}</div>
        <h3>逐题核对</h3><div className="exam-explanations">{report.items.map((item, i) => <details key={item.id}><summary><span className={item.is_correct ? 'exam-result-ok' : 'exam-result-wrong'}>{item.is_correct ? <Check size={16} /> : <X size={16} />}</span><span>第 {i + 1} 题 · {data.cards[item.concept_id].title}</span><em>{SIGNAL[item.signal]}</em></summary><p>{item.prompt}</p><p>你的选择：{item.options[item.choice]}<br />正确选项：{item.options[item.correct]}</p><p className="exam-explanation">{item.explanation}</p><button className="text-button" onClick={() => onLearn(item.concept_id)}>继续学习推导</button></details>)}</div>
      </div> : <div className="exam-empty"><Target size={30} /><h3>正确答案和把握程度，一起看</h3><p>“猜对”会安排换题验证；“有把握却答错”会优先核对概念条件。选出最真实的把握程度即可。</p></div>}
      {data.history.length > 0 && <details className="exam-history"><summary>最近的检测记录（最多显示 6 次）</summary>{data.history.map(item => <p key={item.id}>{new Date(item.updated_at).toLocaleString('zh-CN')} · {item.form} 卷 · {item.correct}/{item.total} 题正确</p>)}<small>题目相同或近似，分数变化不能直接证明学习效果。</small></details>}
    </section>}
    {tab === 'repair' && <RemediationDesk data={data} onLearn={onLearn} onAction={onAction} onCheck={scope=>{setCheckScope(scope);setTab('check');}}/>}
    {tab === 'cards' && <section className="exam-cards"><div className="exam-section-heading"><div><h2>考前速记，也要记住条件</h2><p>{Object.keys(data.cards).length} 个专题，{Object.values(data.cards).reduce((sum, card) => sum + card.recall.length, 0)} 个主动回忆问题。先合上答案说一遍，再展开核对。</p></div></div><ChapterPicker value={cardChapter} onChange={id => { setCardChapter(id); const next = Object.keys(data.cards).find(key => id === 'all' || data.topics[key].chapter_id === id); if (next) setCardId(next); }} label="筛选速记章节"/><div className="exam-card-picker" aria-label="复习专题">{Object.entries(data.cards).filter(([id]) => cardChapter === 'all' || data.topics[id].chapter_id === cardChapter).map(([id, card]) => <button key={id} aria-pressed={cardId === id} onClick={() => setCardId(id)}>{card.title}</button>)}</div><RevisionCard key={cardId} card={data.cards[cardId]} onLearn={() => onLearn(cardId)} onPractice={() => onAction({ kind: 'exercise', id: data.cards[cardId].exercise_id })} />
      {plan && <div className="exam-card-ack">{plan.tasks.filter(t => t.concept_id === cardId && ['read','recall'].includes(t.kind)).map(task => <button key={task.id} className="button secondary" disabled={busy} onClick={() => acknowledge(task)}>{task.done && <Check size={15} />}{task.done ? `撤销：${KIND[task.kind]}` : task.kind === 'read' ? '我已读完并核对条件' : '我已独立回忆后核对'}</button>)}<small>这是自报学习记录；独立作答和复测另行检验。</small></div>}
    </section>}
    <p className="exam-footnote">覆盖六章核心专题，学校考纲可能不同。计划先考虑所选专题的前置关系，再结合各专题最近一次摸底与作答记录排序；新结果需通过“调整复习计划”重新排期。计划和摸底保存至最后更新后 30 天，可在账号设置导出或删除。</p>
  </div>;
}

function PlanEditor({ data, busy, onSave, onClose }: { data: ExamDashboard; busy: boolean; onSave: (value: { exam_date: string; daily_minutes: number; scope: string[] }) => Promise<void>; onClose: () => void }) {
  const [examDate, setExamDate] = useState(data.plan?.exam_date || dayOffset(data.today, 14));
  const [minutes, setMinutes] = useState(data.plan?.daily_minutes || 45);
  const [scope, setScope] = useState(data.plan?.scope || Object.keys(data.cards));
  const submit = (e: FormEvent) => { e.preventDefault(); if (scope.length) void onSave({ exam_date: examDate, daily_minutes: minutes, scope }); };
  const available = Math.max(0, daysBetween(data.today, examDate) + 1) * minutes;
  const estimated = scopeMinutes(scope, data.topics);
  return <form className="exam-plan-editor" onSubmit={submit}><div className="exam-section-heading"><h2 tabIndex={-1}>{data.plan ? '调整你的复习安排' : '给复习留一段可完成的时间'}</h2>{data.plan && <button type="button" className="icon-button" aria-label="关闭计划设置" onClick={onClose}><X size={19} /></button>}</div>
    <fieldset disabled={busy}><div className="exam-plan-fields"><label>考试日期<input type="date" min={data.today} max={dayOffset(data.today, 30)} required value={examDate} onChange={e => setExamDate(e.target.value)} /></label><label>每天可用时间<select aria-label="每天可用时间" value={minutes} onChange={e => setMinutes(Number(e.target.value))}>{[20,30,45,60].map(n => <option key={n} value={n}>{n} 分钟</option>)}</select></label></div>
      <CourseScope chapters={data.chapters} topics={data.topics} value={scope} onChange={setScope} label="这轮重点复习哪些专题？"/>
      <p className="exam-soft-note">所选专题完整任务约 {estimated} 分钟，考前可用约 {Number.isFinite(available) ? available : 0} 分钟。含所选专题的检测（每专题 2 题），按章节安排；未包含未来才到期的复测。已完成任务会保留，实际剩余量以生成结果为准。</p>
      {!scope.length && <p role="alert">请至少选择一个专题。</p>}
      <button className="button primary" type="submit" disabled={!scope.length || busy}>{busy ? '正在保存…' : data.plan ? '保存并从今天重排' : '生成我的复习计划'}<ArrowRight size={16} /></button>
    </fieldset>
  </form>;
}

function TaskRow({ task, busy, onAct, onAcknowledge }: { task: ExamTask; busy: boolean; onAct: (action: ExamAction) => void; onAcknowledge: (task: ExamTask) => void }) {
  return <article className={`exam-task${task.done ? ' exam-task-done' : ''}`}><div className="exam-task-icon">{task.done ? <CheckCircle2 size={21} /> : task.kind === 'read' || task.kind === 'recall' ? <BookOpen size={21} /> : <Target size={21} />}</div><div className="exam-task-copy"><span className="exam-task-kind">{KIND[task.kind]}</span><h3>{task.title}</h3><p>{task.done ? task.evidence : task.reason}</p>{task.selection_reason&&<p className="exam-task-selection">选题依据：{task.selection_reason}</p>}{!task.done && task.kind === 'independent' && ['exercise','session'].includes(task.action.kind) && <small>先完成同专题推导核验，再生成一道新的独立题。</small>}</div><span className="exam-minutes">约 {task.minutes} 分钟</span><div className="exam-task-controls"><button className="button secondary" disabled={busy} onClick={() => onAct(task.action)}>{task.done ? '再次查看' : task.kind === 'independent' && ['exercise','session'].includes(task.action.kind) ? '先完成推导' : '开始任务'}</button>{['read','recall'].includes(task.kind) && <button className="text-button" disabled={busy} onClick={() => onAcknowledge(task)}>{task.done ? '撤销确认' : '确认已完成'}</button>}</div></article>;
}

function Evidence({ data, onLearn }: { data: ExamDashboard; onLearn: (id: string) => void }) {
  const [chapter, setChapter] = useState('all');
  return <section className="exam-evidence"><div className="exam-section-heading"><div><h2>会了多少，用什么证明？</h2><p>最近保留的作答记录，排除教学样例。每一列都代表一种不同的学习证据。</p></div></div><ChapterPicker value={chapter} onChange={setChapter} label="筛选学习证据章节"/><div className="exam-evidence-scroll"><table><caption>推导核验可含提示；首答与三日复测均不提供解题提示。数字为题目数量，不是掌握百分比。</caption><thead><tr><th scope="col">专题</th><th scope="col">推导已核验</th><th scope="col">独立首答正确</th><th scope="col">三日复测首答正确</th><th scope="col">下一步</th></tr></thead><tbody>{Object.entries(data.evidence).filter(([id]) => chapter === 'all' || data.topics[id].chapter_id === chapter).map(([id, value]) => <tr key={id}><th scope="row">{data.cards[id].title}</th><td>{value.steps || '暂无'}</td><td>{value.independent || '暂无'}</td><td>{value.retest || '暂无'}</td><td><button className="text-button" onClick={() => onLearn(id)}>去补习</button></td></tr>)}</tbody></table></div></section>;
}

function RevisionCard({ card, onLearn, onPractice }: { card: ReviewCard; onLearn: () => void; onPractice: () => void }) {
  return <article className="exam-revision-card"><header><h3 tabIndex={-1}>{card.title}</h3><p>{card.summary}</p></header><div className="exam-formula"><MathBlock value={card.formula} /></div><div className="exam-revision-columns"><section><h4>使用前，核对这三个条件</h4><ul>{card.conditions.map(text => <li key={text}>{text}</li>)}</ul></section><section><h4>容易丢分的地方</h4><ul>{card.pitfalls.map(text => <li key={text}>{text}</li>)}</ul></section></div><section className="exam-recall"><h4>主动回忆 · 先回答，再展开</h4>{card.recall.map((item, i) => <details key={item.question}><summary><span>{i + 1}</span>{item.question}</summary><p>{item.answer}</p></details>)}</section><div className="exam-actions"><button className="button primary" onClick={onPractice}>写一道题检验 <ArrowRight size={16} /></button><button className="button secondary" onClick={onLearn}>查看完整讲解与推导</button></div></article>;
}

function ExamQuiz({ attempt, active, guest, busy, save }: { active: boolean; guest: boolean; attempt: ExamAttempt; busy: boolean; save: (attempt: ExamAttempt, answers: Record<string, ExamAnswer>, submit: boolean) => Promise<ExamAttempt | undefined> }) {
  const [index, setIndex] = useState(() => Math.max(0, attempt.questions.findIndex(q => !attempt.answers[q.id])));
  const [answers, setAnswers] = useState<Record<string, Partial<ExamAnswer>>>(attempt.answers);
  const [saved, setSaved] = useState(false);
  const progress = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (active) reveal(progress.current);
  }, [index, active]);
  const question = attempt.questions[index];
  const chosen = answers[question.id] || {};
  const complete = chosen.choice !== undefined && chosen.confidence !== undefined;
  const count = Object.values(answers).filter(a => a.choice !== undefined && a.confidence !== undefined).length;
  const change = (value: Partial<ExamAnswer>) => { setSaved(false); setAnswers(old => ({ ...old, [question.id]: { ...old[question.id], ...value } })); };
  async function persist(next: boolean, submit = false) {
    const filled = Object.fromEntries(Object.entries(answers).filter(([,a]) => a.choice !== undefined && a.confidence !== undefined)) as Record<string, ExamAnswer>;
    const result = await save(attempt, filled, submit);
    if (result) { setSaved(true); if (next) setIndex(old => Math.min(old + 1, attempt.questions.length - 1)); }
  }
  return <div className="exam-quiz"><div className="exam-question-nav" aria-label="选择检测题目">{attempt.questions.map((q, i) => <button key={q.id} disabled={busy} aria-current={index === i ? 'step' : undefined} aria-label={`第 ${i + 1} 题${attempt.answers[q.id] ? '，已保存' : ''}`} onClick={() => { setIndex(i); setSaved(false); }}>{attempt.answers[q.id] ? <Check size={15} /> : i + 1}</button>)}</div><p className="exam-quiz-progress" ref={progress} tabIndex={-1}>第 {index + 1} / {attempt.questions.length} 题 · 已填写 {count} 题 · 已同步 {Object.keys(attempt.answers).length} 题</p>
    <fieldset disabled={busy} className="exam-question"><legend>{question.prompt}</legend><div className="exam-options">{question.options.map((option, i) => <label key={option} className={chosen.choice === i ? 'is-selected' : ''}><input type="radio" name={question.id} checked={chosen.choice === i} onChange={() => change({ choice: i })} /><span>{String.fromCharCode(65 + i)}</span>{option}</label>)}</div><fieldset className="exam-confidence"><legend>这题，你有多大把握？</legend>{([{ id: 'sure', title: '有把握，能解释' }, { id: 'unsure', title: '有些不确定' }, { id: 'guess', title: '主要靠猜' }] as const).map(item => <label key={item.id}><input type="radio" name={question.id + '-confidence'} checked={chosen.confidence === item.id} onChange={() => change({ confidence: item.id })} />{item.title}</label>)}</fieldset></fieldset>
    <div className="exam-quiz-actions"><button className="button secondary" disabled={busy || index === 0} onClick={() => setIndex(index - 1)}>上一题</button><button className="button secondary" disabled={busy || !complete} onClick={() => void persist(false)}>{busy ? '正在保存…' : '保存本题'}</button>{index < attempt.questions.length - 1 ? <button className="button primary" disabled={busy || !complete} onClick={() => void persist(true)}>保存并下一题 <ArrowRight size={15} /></button> : <button className="button primary" disabled={busy || count !== attempt.questions.length} onClick={() => void persist(false, true)}>提交整套，查看解析</button>}</div>
    <p className="exam-soft-note" role="status">{saved
      ? (guest ? '已填完整的题目已保存到当前访客空间。' : '已填完整的题目已同步到账号。')
      : `离开期末复习或刷新前请先保存。每题需选答案和把握程度，全部 ${attempt.questions.length} 题填完后才能交卷。`}</p>
  </div>;
}
