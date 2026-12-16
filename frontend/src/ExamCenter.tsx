import { lazy, useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowRight, BookOpen, CalendarDays, Check, CheckCircle2, FileCheck2, RefreshCw, Target, X } from 'lucide-react';
import { api, APIError } from './api';
import { configKey, completed, quizReview, resumePlan, savedSelection, type StudyDrafts, type Selections, type PlanInput } from './studyDrafts';
import { useQuizAutosave, type SaveAnswers } from './useQuizAutosave';
import { ChapterPicker } from './CourseLesson';
import { InsightDesk } from './InsightDesk';
import { DraftEdit } from './draftEdit';
import type { PlanSubmission } from './sprint';
import { SprintPreview } from './SprintPreview';
import type { ExamLink } from './study';
import { CourseScope } from './CourseScope';
import { scopeMinutes } from './course';
import { RemediationDesk } from './RemediationDesk';
import { MathBlock } from './components';
import { dayOffset, daysBetween, repairLabel, taskPrompt, todayQueue, type ExamAction, type ExamPlan, type ExamAttempt, type ExamDashboard, type ExamTask, type Repair, type ReviewCard } from './exam';

const AssessmentShelf=lazy(()=>import('./AssessmentShelf'));
type Tab = ExamLink['tab'];
const TABS: { id: Tab; title: string }[] = [{ id: 'today', title: '今日复习' }, { id: 'schedule', title: '复习日程' }, { id: 'check', title: '章节摸底' }, { id: 'mock', title: '期末模拟' }, { id: 'cards', title: '考前速记' }, { id: 'repair', title: '补弱清单' }, { id: 'map', title: '掌握度地图' }, { id: 'errors', title: '错因档案' }];
const KIND = { read: '补条件', exercise: '写推导', independent: '独立做', recall: '主动回忆', check: '混合检测' };
const SIGNAL: Record<string, string> = { confident_error: '有把握却答错', needs_review: '需要补习', fragile_correct: '答对但把握不足', secure_correct: '答对且有把握' };

function reveal(element: HTMLElement | null) {
  if (!element?.getClientRects().length) return;
  element.focus({ preventScroll: true });
  element.scrollIntoView({ block: 'start', behavior: 'instant' });
}

export function ExamCenter({ onAction, onLearn, initial, guest, drafts }: { drafts: StudyDrafts; guest: boolean; initial: ExamLink; onAction: (action: ExamAction, origin?: ExamLink) => void; onLearn: (id: string, origin?: ExamLink) => void }) {
  const resumeReport=useRef(initial.tab==='mock'?initial.id:undefined);
  const [data, setData] = useState<ExamDashboard | null>(null);
  const [tab, setTab] = useState<Tab>(initial.tab);
  const [insightLink, setInsightLink] = useState<ExamLink>(initial);
  const rememberedInsight = useRef<ExamLink>(initial.tab === 'map' || initial.tab === 'errors' ? initial : {tab:'map'});
  const openInsight = (link: ExamLink) => {
    rememberedInsight.current = link;
    setInsightLink(link);
    setTab(link.tab);
    setDestination('insights');
  };
  const [editing, setEditing] = useState(false);
  const [cardId, setCardId] = useState(initial.tab === 'cards' && initial.id ? initial.id : 'determinant');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  // A resumed paper must keep its range for “按所选范围再检测” after a reload.
  const [requestedScope, setCheckScope] = useState(initial.scope);
  const checkScope = requestedScope ?? data?.draft?.scope ?? data?.latest?.scope ?? ['determinant', 'determinant-properties'];
  const [cardChapter, setCardChapter] = useState('all');
  const [cancelTarget, setCancelTarget] = useState<string | null>(null);
  const draftKey = data?.draft ? data.draft.id + ':' + data.draft.version : null;
  const [conflict, setConflict] = useState(false);
  const inFlight = useRef(false);
  const panel = useRef<HTMLDivElement>(null);
  const [destination, setDestination] = useState<'editor' | 'today' | 'report' | 'cards' | 'scope' | 'insights' | 'error' | null>(initial.tab === 'map' || initial.tab === 'errors' ? 'insights' : null);
  // Move focus only after an explicit transition. Background refreshes must not move the reader.
  useLayoutEffect(() => {
    if (!destination || !panel.current) return;
    const selectors = {error: '.exam-alert[role=alert]', editor: '.exam-plan-editor h2', today: '.exam-notice, .exam-section-heading h2', report: '.exam-report-score',
      cards: '.exam-revision-card h3', scope: '.exam-check h2', insights: '.insight-desk h2'};
    const target = destination === 'insights' && insightLink.tab === 'map' && insightLink.id && window.innerWidth < 960
      ? '.mastery-current h3' : selectors[destination];
    reveal(panel.current.querySelector<HTMLElement>(target));
    setDestination(null);
  }, [destination, data, insightLink]);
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
    try { return await work(); } catch (e) {
      if (alive.current) {
        setConflict(e instanceof APIError && e.status === 409);
        setError(e instanceof Error ? e.message : '操作没有完成，请刷新后重试。');
      }
    }
    finally { inFlight.current = false; if (alive.current) setBusy(false); }
  }
  const reload = () => void run(async () => { const value = await api<ExamDashboard>('/exam'); if (alive.current) { setData(value); setConflict(false); setCancelTarget(null); } });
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
    if (!data?.draft || cancelTarget!==draftKey) return;
    await api('/exam/attempts/' + data.draft.id, 'DELETE', {expected_version: data.draft.version});
    drafts.remove('quiz:' + data.draft.id);
    if (alive.current) {
      setCancelTarget(null);
      setData(old=>old && {...old,draft:null});
      setNotice('未提交草稿已取消，可以重新选择检测范围。历史报告仍保留。');
    }
  });
  async function saveAnswers(attempt: ExamAttempt, answers: Selections, submit: boolean) {
    return run(async () => {
      const saved = await api<ExamAttempt>('/exam/attempts/' + attempt.id, 'PUT', { expected_version: attempt.version, answers, submit });
      if (submit) drafts.remove('quiz:' + attempt.id);
      if (!alive.current) return saved;
      if (submit) {
        setData(old => old && { ...old, draft: null, latest: saved });
        setNotice('已交卷。有效计划会按本次结果自动安排剩余任务。');
        setDestination('report');
        try {
          const refreshed = await api<ExamDashboard>('/exam');
          if (alive.current) setData(refreshed);
        } catch {
          // The grade is authoritative even if the subsequent dashboard read fails.
          if (alive.current) setError('交卷成功，复习日程暂未刷新。请刷新记录查看最新安排。');
        }
      } else setData(old => old && { ...old, draft: saved });
      return saved;
    });
  }
  const acknowledge = (task: ExamTask) => void run(async () => {
    const updated = await api<ExamDashboard>('/exam/acknowledge', 'POST', { expected_version: data!.plan!.version, task_id: task.id, done: !task.done });
    if (alive.current) { setData(updated); setNotice(task.done ? '已撤销这项自报记录。' : '已记录；阅读和回忆不会增加独立首答成绩。'); }
  });
  function toggleAdjustment() {
    if (!data?.plan) return;
    const current=data.plan;
    void run(async()=>{
      const fresh=await api<ExamDashboard>('/exam/plan/adjustment','PUT',{
        paused:!current.paused,expected_version:current.version,
      });
      if(alive.current){
        setData(fresh);
        setNotice(fresh.plan?.paused ? '已固定任务日期和顺序，完成情况继续更新。' : '已恢复按进度调整复习安排。');
      }
    });
  }
  async function savePlan(values: PlanSubmission) {
    const success = await run(async () => {
      const updated = await api<ExamDashboard>('/exam/plan', 'POST', { ...values, expected_version: data?.plan?.version || 0 });
      if (alive.current) {
        setData(updated); setEditing(false); setTab('today');
        setNotice(guest ? '日程已保存到当前访客空间。换设备前，请在账号设置里注册并保留进度。' : '复习日程已保存。登录同一账号可在其他设备继续。');
        setDestination('today');
      }
      return true;
    });
    if (!success && alive.current) setDestination('error');
    return !!success;
  }
  if (!data) return <section className="exam-loading"><h1>期末复习</h1>{error ? <><p role="alert">{error}</p><button className="button primary" onClick={reload} disabled={busy}>重新加载</button></> : <p role="status">正在加载你的复习安排…</p>}</section>;
  const queue = todayQueue(data);
  const plan = data.plan && { ...data.plan, repairs: queue.repairs };
  const waitingTasks = queue.remaining - queue.overBudget.length;
  const retests = (items: ExamDashboard['due'], group?: string) => {
    if (!items.length) return null;
    const rows = items.map(task => {
      const resume = task.action.kind === 'variant';
      return <article className="exam-task exam-task-due" key={task.id}>
        <div className="exam-task-icon"><RefreshCw size={20} /></div>
        <div className="exam-task-copy"><span className="exam-task-kind">{resume ? '复测未完成' : '已到复测时间'}</span>
          <h3>{task.title}</h3><p>{resume ? '接着完成上次打开的复测，保留已有作答记录。' : '距离独立练习已满三天，换一道题看看还记得多少。'}</p>
        </div>
        <span className="exam-minutes">约 {task.minutes} 分钟</span>
        <button className="button primary" disabled={busy} onClick={() => act(task.action)}>{resume ? '继续复测' : '开始复测'}</button>
      </article>;
    });
    return group ? <details className="exam-due-group">
      <summary>{group} · {items.length} 道</summary>
      {rows}
    </details> : rows;
  };
  const optionalRetests = () => (queue.overBudget.length > 0 || queue.outsideScope.length > 0) && (
    <section className="exam-optional-retests" aria-label="其他到期复测">
      <h3>其他到期复测</h3>
      <p>以下复测未占用今天的计划时间。可改天再做，今天完成会计入已用时间。</p>
      {retests(queue.overBudget, '今日剩余时间不足')}
      {retests(queue.outsideScope, '本次考试范围外')}
    </section>
  );
  const completed = plan?.tasks.filter(t => t.done).length || 0;
  const days = plan ? daysBetween(data.today, plan.exam_date) : null;
  const report = data.latest?.report;
  const openEditor = () => { setEditing(true); setTab('schedule'); setDestination('editor'); };
  return <div ref={panel} className={'exam-center page-enter'+(tab==='mock'?' mock-page':'')}>
    <header className="exam-heading"><div><p className="eyebrow">线性代数六章 · 从条件理解到考前复测</p><h1>{tab==='mock'?'期末复习':'把复习，安排到每一步。'}</h1><p>按考试日期排计划，用章节摸底找薄弱点，再做一套完整模拟卷。</p></div><div className="exam-heading-actions"><button className="text-button" onClick={reload} disabled={busy}><RefreshCw size={15} />刷新进度</button><button className="button secondary" onClick={openEditor} disabled={busy}><CalendarDays size={17} />{plan ? '调整复习计划' : '制定复习计划'}</button></div></header>
    <section className="exam-summary" aria-label="复习计划概况">
      <div className="exam-countdown"><CalendarDays size={24} /><div>{days === null ? <strong>定下你的考试日期</strong> : <strong>{days < 0 ? '本轮考试日期已过' : days === 0 ? '今天考试' : `距考试 ${days} 天`}</strong>}<span>{plan ? `${plan.exam_date} · 北京时间` : '未来 30 天内，自选复习节奏'}</span></div></div>
      <div className="exam-summary-stat"><strong>{plan ? `${plan.daily_minutes} 分钟` : '20–60 分钟'}</strong><span>每天计划投入</span></div>
      <div className="exam-summary-stat"><strong>{plan ? `${completed} / ${plan.tasks.length}` : '先摸底，再安排'}</strong><span>{plan ? '已完成任务（含自报阅读）' : '按考纲选择章节与专题'}</span></div>
    </section>
    <nav className="exam-tabs" aria-label="复习内容">{TABS.map(t => <button key={t.id} disabled={busy} aria-pressed={tab === t.id} onClick={() => {
      if (t.id === 'map' || t.id === 'errors') openInsight({...rememberedInsight.current,tab:t.id});
      else setTab(t.id);
    }}>{t.title}{t.id === 'check' && data.draft && <span className="exam-dot" aria-label="有未完成检测" />}</button>)}</nav>
    {error && <div className="exam-alert" role="alert" tabIndex={-1}><span>{error}</span><button className="text-button" onClick={reload} disabled={busy}>刷新记录</button></div>}
    {notice && <p className="exam-notice" tabIndex={-1} role="status">{notice}</p>}
    {plan && !editing && (tab==='today'||tab==='schedule') && <div className="plan-switch">
      <div><b>{plan.paused?'任务日程已固定':'随进度调整日程'}</b>
      <p>{plan.paused?'保留日期与顺序，仍会显示完成情况和到期复测。手动改计划将重新排期。':'刷新时根据错题、前置知识和到期复测安排未完成任务。'}</p></div>
      <button className="button secondary" disabled={busy||conflict} onClick={toggleAdjustment}>{plan.paused?'恢复自动调整':'暂停自动调整'}</button>
    </div>}
    {/* Keep unsaved fields across review tabs without showing a second form in the active panel. */}
    {(editing || !plan) && <div hidden={tab !== 'schedule'}>
      <PlanEditor drafts={drafts} key={configKey(plan)} data={data} busy={busy} onSave={savePlan} onClose={() => setEditing(false)} />
    </div>}
    {tab === 'mock' && <AssessmentShelf mode="mock" drafts={drafts}
      topicNames={Object.fromEntries(Object.entries(data.topics).map(([id,t])=>[id,t.title]))}
      onFocusTopics={data.draft?undefined:scope=>{setCheckScope(scope);setTab('check');setDestination('scope');}}
      initialReport={resumeReport.current} onReturn={id=>{resumeReport.current=id;}}
      onLearn={topic=>onLearn(topic,{tab:'mock',id:resumeReport.current})}/>}
    {tab === 'today' && <>
      <button type="button" className="mock-launch" disabled={busy} onClick={()=>setTab('mock')}>
        <FileCheck2 size={23}/><span><b>期末模拟卷</b><small>3 套原创卷 · 选择、填空、计算和证明</small></span><ArrowRight size={18}/>
      </button>
      {!plan && queue.due.length > 0 && <section className="exam-unplanned-retests" aria-label="到期复测">
        <div className="exam-section-heading"><div><h2>到期复测 · {queue.due.length} 道</h2>
          <p>预计共 {queue.minutes} 分钟。可以直接复测，随时再制定学习计划。</p></div></div>
        {retests(queue.due)}
      </section>}
      {!plan ? <section className="exam-welcome"><div><h2>先知道哪里卡，再决定练什么。</h2><p>选好日期和每天能用的时间，计划会结合摸底结果与最近的推导记录安排专题。每项任务都能直接开始。</p><div className="exam-actions"><button className="button primary" onClick={openEditor}>制定我的复习计划 <ArrowRight size={17} /></button><button className="button secondary" onClick={() => setTab('check')} disabled={busy}>{data.draft ? '继续章节摸底' : '按考试范围摸底'}</button></div></div><ol className="exam-path"><li><span>01</span><div><strong>找到卡点</strong><p>错在哪一步，缺哪个条件。</p></div></li><li><span>02</span><div><strong>换题自己做</strong><p>把看懂转成独立作答。</p></div></li><li><span>03</span><div><strong>隔几天再检验</strong><p>三日复测检查能否保留。</p></div></li></ol></section> : <section className="exam-today">
        <div className="exam-section-heading"><div><h2 tabIndex={-1}>今天，从这里开始</h2><p>接下来约 {queue.minutes} 分钟，今天已完成任务按 {queue.spent} 分钟预留。均为任务估算，非实际计时。</p></div><span className="exam-date">{data.today.slice(5).replace('-', ' / ')}</span></div>
        {plan.expired && <div className="exam-alert">考试日期已过。调整日期后可继续排期；已完成记录会保留。<button className="text-button" onClick={openEditor}>调整日期</button></div>}
        {plan.adjustment && <Adjustment plan={plan} today={data.today} busy={busy} onRepair={act}/>}
        {plan.overdue > 0 && !plan.expired && <p className="exam-soft-note">还有 {plan.overdue} 项过去的安排未完成，已优先纳入今日候选。调整计划可从今天重新排期。</p>}
        {retests(queue.due)}
        {queue.tasks.map(task => <TaskRow key={task.id} task={task} card={data.cards[task.concept_id ?? '']} busy={busy} onAct={act} onAcknowledge={acknowledge} />)}
        {!queue.tasks.length && !queue.due.length && <div className="exam-empty"><CheckCircle2 size={26} /><h3>{plan.expired ? '调整日期后继续复习' : queue.remaining > 0 ? '今日剩余时间不足以安排下一项' : completed === plan.tasks.length ? '这份计划中的任务已完成' : '今天的安排已完成，或下一项尚未到日期'}</h3><p>完成计划不代表全部掌握。还可以检查独立首答与复测记录，或到日程提前学习下一项。</p><button className="button secondary" onClick={() => setTab('schedule')}>查看完整日程</button></div>}
        {waitingTasks > 0 && <p className="exam-soft-note">今天的时间还差一些，有 {waitingTasks} 项计划任务暂未排入。可到复习日程查看，或调整每天的投入时间。</p>}
        {optionalRetests()}
        {plan.deferred > 0 && <div className="exam-alert">考前时间不足，{plan.deferred} 项尚未排入。建议缩小复习范围或增加每天的时间。<button className="text-button" onClick={openEditor}>调整安排</button></div>}
        {days !== null && days >= 0 && days < 3 && <p className="exam-soft-note">距离考试不足三天，今天新做的独立练习来不及在考前完成三日复测；可考后继续检验。</p>}
      </section>}
      {!!data.remediation?.items.length&&<section className="remediation-entry"><div><strong>还有 {data.remediation.items.length} 道检测题值得回看</strong><p>包括有把握却答错和答对但不确定的题，已按专题整理。</p></div><button className="button secondary" onClick={()=>setTab('repair')}>打开补弱清单 <ArrowRight size={16}/></button></section>}
      <Evidence data={data} onLearn={onLearn} />
    </>}
    {(tab === 'map' || tab === 'errors') && <InsightDesk
      key={JSON.stringify(insightLink)} data={data} initial={insightLink} busy={busy}
      onLearn={onLearn} onAction={onAction} onOpen={openInsight}
      onRemember={link=>{rememberedInsight.current=link;}}
      onQuiz={id=>{setCheckScope([id]);setTab('check');setDestination('scope');}} />}
    {(tab === 'today' || tab === 'schedule') && plan?.prerequisite_gaps && plan.prerequisite_gaps.length > 0 && <details className="course-gap"><summary>所选范围有前置知识未纳入计划</summary><p>计划尊重你的考试范围；遇到这些卡点时，可以先回看下面的知识。</p>{plan.prerequisite_gaps.map(gap => <div key={gap.id}><strong>{data.cards[gap.id].title}</strong><span> 建议先理解：</span>{gap.needs.map(id => <button className="text-button" key={id} onClick={() => onLearn(id)}>{data.cards[id].title}</button>)}</div>)}</details>}
    {tab === 'schedule' && plan && <section className="exam-schedule"><div className="exam-section-heading"><div><h2>每天都有具体的一步</h2><p>完成情况自动核验；“补条件”和“主动回忆”为本人确认。重排保留已安排题目，练习与独立题按同题核验。</p></div><button className="text-button" onClick={openEditor}><RefreshCw size={15} />从今天重排</button></div>
      {plan.adjustment && <Adjustment plan={plan} today={data.today} busy={busy} onRepair={act}/>}
      {retests(queue.due, '今日已安排的复测')}
      {optionalRetests()}
      {Array.from(new Set(plan.tasks.map(t => t.date))).sort((a, b) => (a || '9999').localeCompare(b || '9999')).map(day => <section className="exam-day" key={day || 'deferred'}><div className="exam-day-label"><strong>{day ? day.slice(5).replace('-', ' / ') : '待安排'}</strong><span>{day === data.today ? '今天' : day && day < data.today ? '此前安排' : day ? '复习日' : '预算不足'}</span><small>约 {plan.tasks.filter(t => t.date === day).reduce((n, t) => n + t.minutes, 0)} 分钟</small></div><div className="exam-day-tasks">{plan.tasks.filter(t => t.date === day).map(task => <TaskRow key={task.id} task={task} card={data.cards[task.concept_id ?? '']} busy={busy} onAct={act} onAcknowledge={acknowledge} />)}</div></section>)}
      <p className="exam-soft-note">考试范围内的到期复测优先安排。每日任务时长与复测时长分开列出，两者共用当天的复习时间。</p>
    </section>}
    {(tab === 'check' || data.draft) && <section className="exam-check" data-independent={data.draft && tab==='check'?'active':undefined} hidden={tab !== 'check'}>
      <div className="exam-section-heading"><div><h2 tabIndex={-1}>{data.draft ? `章节摸底 · ${data.draft.form} 卷 · ${data.draft.questions.length} 题` : '先选考试范围，再找复习起点'}</h2><p>每专题 2 题，预计每题 1 分钟。先独立作答，整套提交后显示解析。</p></div>{!data.draft && <button className="button primary" onClick={begin} disabled={busy || !checkScope.length}>{report ? '按所选范围再检测' : '开始章节摸底'}</button>}</div>
      <p className="exam-soft-note">各专题 A / B 两套题交替使用，重复练习可能记住答案。每次只检测所选范围，结果用于安排复习，不代表整门课掌握度或期末预测分。</p>
      {!data.draft && <div className="course-check-scope"><CourseScope chapters={data.chapters} topics={data.topics} value={checkScope} onChange={setCheckScope} label="这次摸底的范围" disabled={busy}/><p>所选 {checkScope.length} 个专题 · {checkScope.length * 2} 题 · 约 {checkScope.length * 2} 分钟。可以只测一章，也可以跨章组合。</p></div>}
      {data.draft && <div className="exam-soft-note"><p>当前草稿：{data.draft.scope.map(id => data.cards[id].title).join('、')}。取消草稿后才能换范围。</p>{cancelTarget===draftKey ? <div className="exam-actions"><span>取消后，此草稿中的选择将删除。</span><button className="button secondary" onClick={cancel} disabled={busy}>确认取消草稿</button><button className="text-button" onClick={() => setCancelTarget(null)} disabled={busy}>继续保留</button></div> : <button className="text-button" onClick={() => setCancelTarget(draftKey)} disabled={busy}>取消本次未提交检测</button>}</div>}
      {data.draft ? <ExamQuiz conflict={conflict && !!error} reload={reload} drafts={drafts} key={data.draft.id} attempt={data.draft} guest={guest} active={tab === 'check'} busy={busy} save={saveAnswers} /> : report ? <div className="exam-report">
        <div className="exam-report-score" tabIndex={-1} role="group" aria-label="本次检测结果"><FileCheck2 size={30} /><div><strong>{report.correct} / {report.total}</strong><p>最近一套答对题数 · {data.latest?.form} 卷</p></div><button className="button secondary" onClick={openEditor}>{plan ? '调整计划设置' : '根据结果制定计划'}</button></div>
        <div className="exam-report-topics">{[...report.concepts].sort((a,b) => b.priority-a.priority).map(topic => <article key={topic.id}><div><strong>{topic.title}</strong><span>{topic.correct}/{topic.total} 题正确</span></div><p>{topic.reason}</p>{!!topic.prerequisites?.length && <p className="course-report-prerequisites">先回看：{topic.prerequisites.map(id => <button key={id} className="text-button" onClick={() => onLearn(id)}>{data.cards[id].title}</button>)}</p>}<button className="text-button" onClick={() => { setCardId(topic.id); setCardChapter('all'); setTab('cards'); setDestination('cards'); }}>复习这一专题 <ArrowRight size={14} /></button></article>)}</div>
        {plan?.adjustment && <Adjustment plan={plan} today={data.today} onToday={()=>{setTab('today');setDestination('today');}}/>}
        <h3>逐题核对</h3><div className="exam-explanations">{report.items.map((item, i) => <details key={item.id}><summary><span className={item.is_correct ? 'exam-result-ok' : 'exam-result-wrong'}>{item.is_correct ? <Check size={16} /> : <X size={16} />}</span><span>第 {i + 1} 题 · {data.cards[item.concept_id].title}</span><em>{SIGNAL[item.signal]}</em></summary><p>{item.prompt}</p><p>你的选择：{item.options[item.choice]}<br />正确选项：{item.options[item.correct]}</p><p className="exam-explanation">{item.explanation}</p><button className="text-button" onClick={() => onLearn(item.concept_id)}>继续学习推导</button></details>)}</div>
      </div> : <div className="exam-empty"><Target size={30} /><h3>正确答案和把握程度，一起看</h3><p>“猜对”会安排换题验证；“有把握却答错”会优先核对概念条件。选出最真实的把握程度即可。</p></div>}
      {data.history.length > 0 && <details className="exam-history"><summary>最近的检测记录（最多显示 6 次）</summary>{data.history.map(item => <p key={item.id}>{new Date(item.updated_at).toLocaleString('zh-CN')} · {item.form} 卷 · {item.correct}/{item.total} 题正确</p>)}<small>题目相同或近似，分数变化不能直接证明学习效果。</small></details>}
    </section>}
    {tab === 'repair' && <RemediationDesk data={data} onLearn={onLearn} onAction={onAction} onCheck={scope=>{setCheckScope(scope);setTab('check');}}/>}
    {tab === 'cards' && <section className="exam-cards"><div className="exam-section-heading"><div><h2>考前速记，也要记住条件</h2><p>{Object.keys(data.cards).length} 个专题，{Object.values(data.cards).reduce((sum, card) => sum + card.recall.length, 0)} 个主动回忆问题。先合上答案说一遍，再展开核对。</p></div></div><ChapterPicker value={cardChapter} onChange={id => { setCardChapter(id); const next = Object.keys(data.cards).find(key => id === 'all' || data.topics[key].chapter_id === id); if (next) setCardId(next); }} label="筛选速记章节"/><div className="exam-card-picker" aria-label="复习专题">{Object.entries(data.cards).filter(([id]) => cardChapter === 'all' || data.topics[id].chapter_id === cardChapter).map(([id, card]) => <button key={id} aria-pressed={cardId === id} onClick={() => setCardId(id)}>{card.title}</button>)}</div><RevisionCard key={cardId} card={data.cards[cardId]} onLearn={() => onLearn(cardId)} onPractice={() => onAction({ kind: 'exercise', id: data.cards[cardId].exercise_id })} />
      {plan && <div className="exam-card-ack">{plan.tasks.filter(t => t.concept_id === cardId && ['read','recall'].includes(t.kind)).map(task => <button key={task.id} className="button secondary" disabled={busy} onClick={() => acknowledge(task)}>{task.done && <Check size={15} />}{task.done ? `撤销：${KIND[task.kind]}` : task.kind === 'read' ? '我已读完并核对条件' : '我已独立回忆后核对'}</button>)}<small>这是自报学习记录；独立作答和复测另行检验。</small></div>}
    </section>}
    <p className="exam-footnote">覆盖六章核心专题，学校考纲可能不同。开启自动调整后，刷新时会按最新作答和前置知识调整未完成的任务。计划和摸底记录保留 30 天，可在账号设置导出或删除。本机草稿保留 7 天，退出账号时清理。</p>
  </div>;
}

function RepairList({repairs, busy, onOpen}: {repairs:Repair[]; busy:boolean; onOpen:(action:ExamAction)=>void}) {
  if (!repairs.length) return null;
  const row = (item:Repair) => {
    const label = repairLabel(item);
    return <div className="repair-line" key={item.action.id}>
      <span>{item.title}</span>
      <button className="text-button" type="button" disabled={busy}
        onClick={()=>onOpen({...item.action,focusIssue:true})}>{label} <ArrowRight size={14}/></button>
    </div>;
  };
  return <section className="repair-targets" aria-label="回到原题">
    <strong>回到原题</strong> <small>按需处理，保留原计划进度</small>
    {row(repairs[0])}
    {repairs.length>1 && <details><summary>还有 {repairs.length-1} 题待处理</summary>{repairs.slice(1).map(row)}</details>}
  </section>;
}

function Adjustment({plan, today, busy=false, onRepair, onToday}: {
  plan: ExamPlan; today:string; busy?:boolean; onRepair?:(action:ExamAction)=>void; onToday?:()=>void;
}) {
  const update = plan.adjustment;
  if (!update) return null;
  const next = plan.tasks.find(t=>t.id===update.next_id);
  const moved = plan.tasks.filter(t=>!t.done && t.original_date !== undefined);
  const when = (date?:string|null) => date ? date.slice(5).replace('-', '/') : '待安排';
  return <aside className="study-adjust" aria-label="计划自动调整">
    <div><RefreshCw size={15}/><strong>按学习进度自动安排</strong>
      {onToday && <button type="button" className="text-button" onClick={onToday}>查看今日复习</button>}
    </div>
    {!!update.reserved && <p>今天先做三日复测，已预留 {update.reserved} 分钟。</p>}
    {next && <p>{next.date === today ? (update.reserved ? '复测后' : '今天') : when(next.date)} · <b>{next.title}</b>。{next.reason}</p>}
    {!next && plan.deferred>0 && <p>还有 {plan.deferred} 项待安排。可到复习日程调整每天的时长。</p>}
    <details><summary>{update.advanced ? update.advanced + ' 项提前，' : ''}{moved.length ? moved.length + ' 项日期变化' : '查看安排依据'}</summary>
      <p>对照生成计划时的安排，优先处理未改对的题和相关基础。已完成的任务保留，原题、考试日期和每天时长不变。</p>
      {!!update.carried && <p>已重新安排 {update.carried} 项逾期任务。</p>}
      {moved.length > 0 && <ul>{moved.map(t=><li key={t.id}>{t.title}<span>{when(t.original_date)} → {when(t.date)}</span></li>)}</ul>}
    </details>
    {onRepair && <RepairList repairs={plan.repairs ?? []} busy={busy} onOpen={onRepair}/>}
  </aside>;
}

function PlanEditor({ data, busy, onSave, onClose, drafts }: { drafts: StudyDrafts; data: ExamDashboard; busy: boolean; onSave: (value: PlanSubmission) => Promise<boolean>; onClose: () => void }) {
  const config = configKey(data.plan);
  const defaults = {exam_date:data.plan?.exam_date || dayOffset(data.today,14), daily_minutes:data.plan?.daily_minutes || 45, scope:data.plan?.scope || Object.keys(data.cards)};
  const [{editor,restored}] = useState(() => {
    const editor = new DraftEdit<{base:string;values:PlanInput}>(drafts,'plan');
    return {editor, restored:resumePlan(config,data.cards,editor.open())};
  });
  const [fields,setFields] = useState(restored ?? defaults);
  const [status,setStatus] = useState(restored ? '已恢复本机草稿，确认后才会更新日程。' : '');
  const [other,setOther] = useState(false);
  const {exam_date:examDate, daily_minutes:minutes, scope} = fields;
  useEffect(()=>{
    const check=()=>setOther(editor.changed());
    window.addEventListener('storage',check);
    window.addEventListener('focus',check);
    return ()=>{
      window.removeEventListener('storage',check);
      window.removeEventListener('focus',check);
    };
  },[editor]);
  function edit(part: Partial<PlanInput>, replace=false) {
    const values = {...fields,...part};
    setFields(values);
    const result=editor.save({base:config,values},replace);
    setOther(result==='conflict');
    setStatus(result==='saved' ? '已自动保存到本机，确认后才会更新日程。' : '本机暂时无法保存草稿，请确认后再离开。');
  }
  function restoreOther() {
    const incoming=resumePlan(config,data.cards,editor.open());
    setFields(incoming ?? defaults);
    setStatus(incoming ? '已载入另一页的计划草稿。' : '另一页已清除或更新计划，请刷新进度核对日程。');
    setOther(false);
  }
  function discard() {
    const result=editor.save(undefined);
    if (result==='conflict') {setOther(true);return;}
    if (result==='unavailable') {setStatus('暂时无法清除本机草稿，请重试。');return;}
    setFields(defaults);setStatus('');
  }
  async function apply(values:PlanSubmission) {
    if (editor.changed()) {setOther(true);return;}
    if (await onSave(values)) editor.save(undefined);
  }
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (scope.length && !other && !e.currentTarget.querySelector('.sprint-preview[data-open="true"]'))
      void apply({ exam_date:examDate,daily_minutes:minutes,scope });
  };
  const available = Math.max(0, daysBetween(data.today, examDate) + 1) * minutes;
  const estimated = scopeMinutes(scope, data.topics);
  return <form className="exam-plan-editor" onSubmit={submit}><div className="exam-section-heading"><h2 tabIndex={-1}>{data.plan ? '调整你的复习安排' : '给复习留一段可完成的时间'}</h2>{data.plan && <button type="button" className="icon-button" aria-label="关闭计划设置" onClick={onClose}><X size={19} /></button>}</div>
    <fieldset disabled={busy}><div className="exam-plan-fields"><label>考试日期<input type="date" min={data.today} max={dayOffset(data.today, 30)} required value={examDate} onChange={e => edit({exam_date:e.target.value})} /></label><label>每天可用时间<select aria-label="每天可用时间" value={minutes} onChange={e => edit({daily_minutes:Number(e.target.value)})}>{[20,30,45,60].map(n => <option key={n} value={n}>{n} 分钟</option>)}</select></label></div>
      {other && <div className="exam-alert plan-conflict" role="alert">
        <span>另一页已改动计划草稿。本页设置仍在，尚未覆盖另一页。</span>
        <div className="exam-actions">
          <button type="button" className="button secondary" onClick={restoreOther}>载入另一页设置</button>
          <button type="button" className="text-button" onClick={()=>edit({},true)}>用本页设置覆盖草稿</button>
        </div>
      </div>}
      <SprintPreview data={data} fields={fields} busy={busy || other} onApply={apply}/>
      <CourseScope chapters={data.chapters} topics={data.topics} value={scope} onChange={scope=>edit({scope})} label="这轮重点复习哪些专题？"/>
      <p className="exam-soft-note">所选专题完整任务约 {estimated} 分钟，考前可用约 {Number.isFinite(available) ? available : 0} 分钟。含所选专题的检测（每专题 2 题），按章节安排；未包含未来才到期的复测。已完成任务会保留，实际剩余量以生成结果为准。</p>
      {status && !other && <div className="study-save"><span role="status">{status}</span><button type="button" className="text-button" onClick={discard}>丢弃草稿</button></div>}
      {!scope.length && <p role="alert">请至少选择一个专题。</p>}
      <button className="button primary" type="submit" disabled={!scope.length || busy || other}>{busy ? '正在保存…' : data.plan ? '保存并从今天重排' : '生成我的复习计划'}<ArrowRight size={16} /></button>
    </fieldset>
  </form>;
}

function TaskRow({ task, card, busy, onAct, onAcknowledge }: { task: ExamTask; card?:ReviewCard; busy: boolean; onAct: (action: ExamAction) => void; onAcknowledge: (task: ExamTask) => void }) {
  return <article className={`exam-task${task.done ? ' exam-task-done' : ''}`}><div className="exam-task-icon">{task.done ? <CheckCircle2 size={21} /> : task.kind === 'read' || task.kind === 'recall' ? <BookOpen size={21} /> : <Target size={21} />}</div><div className="exam-task-copy"><span className="exam-task-kind">{KIND[task.kind]}{!task.done && task.advanced && <em className="study-early">已提前</em>}</span><h3>{task.title}</h3><p>{taskPrompt(task,card)}</p>{task.advanced && <small>{task.reason}</small>}{task.selection_reason && task.kind==='exercise' &&<p className="exam-task-selection">选题依据：{task.selection_reason}</p>}{!task.done && task.kind === 'independent' && ['exercise','session'].includes(task.action.kind) && <small>先核验计划指定的推导，再生成独立题。</small>}</div><span className="exam-minutes">约 {task.minutes} 分钟</span><div className="exam-task-controls"><button className="button secondary" disabled={busy} onClick={() => onAct(task.action)}>{task.done ? '再次查看' : task.kind === 'independent' && ['exercise','session'].includes(task.action.kind) ? '先完成推导' : '开始任务'}</button>{['read','recall'].includes(task.kind) && <button className="text-button" disabled={busy} onClick={() => onAcknowledge(task)}>{task.done ? '撤销确认' : '确认已完成'}</button>}</div></article>;
}

function Evidence({ data, onLearn }: { data: ExamDashboard; onLearn: (id: string) => void }) {
  const [chapter, setChapter] = useState('all');
  return <section className="exam-evidence"><div className="exam-section-heading"><div><h2>会了多少，用什么证明？</h2><p>最近保留的作答记录，排除教学样例。每一列都代表一种不同的学习证据。</p></div></div><ChapterPicker value={chapter} onChange={setChapter} label="筛选学习证据章节"/><div className="exam-evidence-scroll"><table><caption>结果核对可含提示。独立首答与三日复测均不提供解题提示。各列按题数统计。</caption><thead><tr><th scope="col">专题</th><th scope="col">结果已核对</th><th scope="col">独立首答正确</th><th scope="col">三日复测首答正确</th><th scope="col">下一步</th></tr></thead><tbody>{Object.entries(data.evidence).filter(([id]) => chapter === 'all' || data.topics[id].chapter_id === chapter).map(([id, value]) => <tr key={id}><th scope="row">{data.cards[id].title}</th><td>{value.steps || '暂无'}</td><td>{value.independent || '暂无'}</td><td>{value.retest || '暂无'}</td><td><button className="text-button" onClick={() => onLearn(id)}>去补习</button></td></tr>)}</tbody></table></div></section>;
}

function RevisionCard({ card, onLearn, onPractice }: { card: ReviewCard; onLearn: () => void; onPractice: () => void }) {
  return <article className="exam-revision-card"><header><h3 tabIndex={-1}>{card.title}</h3><p>{card.summary}</p></header><div className="exam-formula"><MathBlock value={card.formula} /></div><div className="exam-revision-columns"><section><h4>使用前，核对这三个条件</h4><ul>{card.conditions.map(text => <li key={text}>{text}</li>)}</ul></section><section><h4>容易丢分的地方</h4><ul>{card.pitfalls.map(text => <li key={text}>{text}</li>)}</ul></section></div><section className="exam-recall"><h4>主动回忆 · 先回答，再展开</h4>{card.recall.map((item, i) => <details key={item.question}><summary><span>{i + 1}</span>{item.question}</summary><p>{item.answer}</p></details>)}</section><div className="exam-actions"><button className="button primary" onClick={onPractice}>写一道题检验 <ArrowRight size={16} /></button><button className="button secondary" onClick={onLearn}>查看完整讲解与推导</button></div></article>;
}

function ExamQuiz({ attempt, active, guest, busy, save, drafts, conflict, reload }: { conflict:boolean; reload:()=>void; attempt: ExamAttempt; active: boolean; guest: boolean; busy: boolean; save: SaveAnswers; drafts: StudyDrafts }) {
  const {index, setIndex, answers, count, chosen, complete, synced, failed, writing, stale, backedUp, change, persist, unsynced} =
    useQuizAutosave(attempt, drafts, save, busy);
  const progress = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (active) reveal(progress.current);
  }, [index, active]);
  const question = attempt.questions[index];
  const {missing, revisit, next} = quizReview(attempt.questions, answers, index);
  const ready = !missing.length;
  const cue = chosen.choice === undefined
    ? (chosen.confidence ? '还需选择答案' : '请选择答案和把握程度') : '还需选择把握程度';
  return <div className="exam-quiz">
    <div className="exam-question-nav" aria-label="选择检测题目">{attempt.questions.map((q,i)=>{
      const saved = savedSelection(answers[q.id],attempt.answers[q.id]);
      const review = revisit.includes(i);
      const state = review ? '待复查' : completed(answers[q.id]) ? '已填写' : answers[q.id] ? '未填完整' : '未答';
      return <button type="button" key={q.id} disabled={busy} aria-current={index === i ? 'step' : undefined}
        aria-label={'第 '+(i+1)+' 题'+(saved ? '，已保存' : '')}
        aria-description={state} data-state={state} title={state} onClick={()=>setIndex(i)}>{i+1}</button>;
    })}</div>
    <p className="exam-quiz-progress" ref={progress} tabIndex={-1}>第 {index + 1} / {attempt.questions.length} 题 · 已填写 {count} 题 · 已同步 {synced} 题</p>
    <div className="quiz-review" aria-label="交卷前检查">
      <span>{ready ? '已全部填完' : '还差 '+missing.length+' 题'}{revisit.length>0 && <em>{revisit.length} 题没把握</em>}</span>
      {next !== undefined && next !== index
        ? <button type="button" disabled={busy} className="text-button" onClick={()=>setIndex(next)}>
            {ready ? '复查' : '去补'}第 {next+1} 题 <ArrowRight size={14}/>
          </button>
        : <small>{!ready ? cue : revisit.length ? '当前题可再核对' : '确认后可直接交卷'}</small>}
    </div>
    <div className={'study-save' + (failed || stale ? ' has-error' : '')}>
      <span role="status">{stale ? '已载入最新记录。本页草稿与当前记录不一致，请核对选择。' : failed && conflict ? '这份检测已在另一处更新。请先载入最新记录。' : failed
        ? (backedUp ? '同步未完成，本页保留了草稿。' : '草稿未保存，请勿关闭页面。')
        : writing ? '正在同步…' : unsynced ? (backedUp ? '本页已暂存，正在等待同步…' : '正在等待同步…')
        : Object.keys(attempt.answers).length ? (guest ? '已自动保存到访客空间' : '已自动同步到账号') : '选择后会自动保存'}</span>
      {failed && <button className="text-button" type="button" disabled={busy} onClick={conflict ? reload : ()=>void persist()}>{conflict?'载入最新记录':'重试保存'}</button>}
    </div>
    <fieldset disabled={busy} className="exam-question"><legend>{question.prompt}</legend><div className="exam-options">{question.options.map((option, i) => <label key={option} className={chosen.choice === i ? 'is-selected' : ''}><input type="radio" name={question.id} checked={chosen.choice === i} onChange={() => change({ choice: i })} /><span>{String.fromCharCode(65 + i)}</span>{option}</label>)}</div><fieldset className="exam-confidence"><legend>这题，你有多大把握？</legend>{([{ id: 'sure', title: '有把握，能解释' }, { id: 'unsure', title: '有些不确定' }, { id: 'guess', title: '主要靠猜' }] as const).map(item => <label key={item.id}><input type="radio" name={question.id + '-confidence'} checked={chosen.confidence === item.id} onChange={() => change({ confidence: item.id })} />{item.title}</label>)}</fieldset></fieldset>
    <div className="exam-quiz-actions">
      <button className="button secondary" disabled={busy || index === 0} onClick={() => setIndex(index - 1)}>上一题</button>
      <button className="button secondary" disabled={busy || !complete} onClick={() => void persist(false)}>{busy ? '正在保存…' : '保存本题'}</button>
      {ready ? <button className="button primary" disabled={busy || conflict} onClick={() => void persist(false, true)}>提交整套，查看解析</button>
        : index < attempt.questions.length-1 ? <button className="button primary" disabled={busy || !complete} onClick={() => void persist(true)}>保存并下一题 <ArrowRight size={15} /></button>
        : <button className="button primary" disabled={busy || next === index} onClick={()=>setIndex(next)}>
            {next === index ? cue : '返回第 '+(next+1)+' 题'} <ArrowRight size={15}/>
          </button>}
    </div>
    <p className="exam-soft-note">只选一项也会保存。选完答案和把握程度才算答完一题，交卷前请完成全部 {attempt.questions.length} 题。</p>
  </div>;
}
