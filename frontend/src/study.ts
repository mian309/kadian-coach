import type { Session, Variant } from './api';
import { completed } from './studyDrafts.ts';
import { repairLabel, taskPrompt, todayQueue, type ExamAction, type ExamDashboard } from './exam.ts';
import { latestAttempts, pendingPractice, revisionLocked } from './review.ts';

export type AnswerResult = {
  first_choice: number; latest_choice: number; correct: number; is_correct: boolean;
  attempts: number; updated_at: string; feedback: string; reasoning: string; formula: string;
};
export type Point = [number, number];
type Frame<D> = { label: string; caption: string; data: D };
type Scene<K, D> = { kind: K; frames: [Frame<D>, Frame<D>] };
export type VisualQuestion = {
  id: string; chapter_id: string; concept_id: string; exercise_id: string; topic: string;
  title: string; prompt: string; options: string[]; result: AnswerResult | null;
} & (Scene<'area' | 'lines' | 'basis' | 'arrows' | 'projection', [Point, Point]> |
     Scene<'curve', [number, number, number]>);

export function sequence(questions: VisualQuestion[], filter: string) {
  return questions.filter(q => filter === 'all' ||
    (filter === 'wrong' ? q.result?.is_correct === false : q.chapter_id === filter));
}

export function recommended(questions: VisualQuestion[]) {
  return sequence(questions, 'wrong').sort((a, b) =>
    Date.parse(b.result!.updated_at) - Date.parse(a.result!.updated_at))[0] ??
    questions.find(q => !q.result);
}

export type ExamLink = { tab: 'today' | 'check' | 'schedule' | 'cards' | 'repair' | 'map' | 'errors' | 'mock'; id?: string; scope?: string[]; trail?: string[]; archive?: string;
  filter?: import('./learningInsights').ErrorFilter; category?: string; limit?: number; fromWork?: ExamAction };
export type TodayRow = {
  kind: 'due' | 'draft' | 'task' | 'resume' | 'variant' | 'check' | 'schedule' | 'library' | 'repair';
  title: string; detail: string; action?: ExamAction;
};

export function todayRows(exam: ExamDashboard, records: Session[], variants: Variant[]): TodayRow[] {
  const { plan, draft } = exam;
  const queue = todayQueue(exam);
  const rows: TodayRow[] = queue.due.map(d => ({
    kind: 'due', title: '到期复测', detail: d.title, action: d.action,
  }));
  if (draft) rows.push({ kind: 'draft', title: '继续章节摸底',
    detail: '已答 ' + Object.values(draft.answers).filter(completed).length + ' / ' + draft.questions.length + ' 题' });
  if (plan) {
    const repair = !plan.expired && queue.repairs[0];
    if (repair) rows.push({kind:'repair', title:repairLabel(repair), detail:repair.title,
      action:{...repair.action,focusIssue:true}});
    for (const task of queue.tasks) {
      if (repair && task.action.id===repair.action.id && task.action.kind===repair.action.kind) continue;
      rows.push({ kind: 'task', title: task.title, detail: task.minutes + ' 分钟 · ' +
        taskPrompt(task,exam.cards?.[task.concept_id ?? '']), action: task.action });
    }
    if (!queue.tasks.length) rows.push({ kind: 'schedule',
      title: plan.expired ? '更新考试日期' : '查看复习日程',
      detail: plan.expired ? '上次计划已到期' : queue.remaining ? '今日剩余时间不足，查看后续任务' : '查看计划进度与后续任务' });
  } else {
    const active = variants.find(v => pendingPractice(v) && !rows.some(r => r.action?.id === v.id));
    if (active) rows.push({ kind: 'variant', title: active.is_retest ? '继续复测' : '继续独立练习',
      detail: '上次还有一道题没做完', action: { kind: 'variant', id: active.id } });
    const previous = latestAttempts(records).find(r => r.diagnosis.status !== 'verified');
    if (previous && revisionLocked(previous)) rows.push({ kind:'resume', title:'重练原题', detail:previous.title,
      action:{kind:'exercise',id:previous.exercise_id} });
    else if (previous) rows.push({ kind: 'resume', title: '接着写上次的推导', detail: previous.title,
      action: { kind: 'session', id: previous.id } });
    if (!draft) {
      const weak = exam.remediation?.items.length;
      rows.push(weak ? { kind: 'repair', title: '回看薄弱专题', detail: '还有 ' + weak + ' 道摸底题值得回看' }
        : { kind: 'check', title: exam.latest ? '查看摸底报告' : '做一次章节摸底', detail: '找出需要优先复习的知识点' });
    }
    rows.push({ kind: 'schedule', title: '制定期末计划', detail: '按考试日期和每天的时间排课' },
      { kind: 'library', title: '选一道题写推导', detail: '逐步核对，定位第一处卡点' });
  }
  return rows.slice(0, 3);
}
