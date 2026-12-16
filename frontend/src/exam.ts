import type { CourseChapter, CourseTopic } from './course';
import type { RemediationData } from './remediation';
export type ExamAction = { kind: 'card' | 'check' | 'exercise' | 'session' | 'variant' | 'generate' | 'retest'; id: string; scope?: string[]; focusIssue?: boolean };
export type ExamTask = {
  id: string; kind: 'read' | 'recall' | 'exercise' | 'independent' | 'check'; concept_id?: string;
  exercise_id?: string; selection_reason?: string; advanced?: boolean; original_date?: string | null;
  title: string; minutes: number; reason: string; date: string | null; done: boolean; evidence: string; action: ExamAction;
};
export type ReviewCard = { title: string; exercise_id: string; summary: string; formula: string; conditions: string[]; pitfalls: string[]; recall: { question: string; answer: string }[] };
export type ExamAnswer = { choice: number; confidence: 'sure' | 'unsure' | 'guess' };
export type ExamQuestion = { id: string; concept_id: string; prompt: string; options: string[] };
export type ExamReport = {
  correct: number; total: number;
  concepts: { id: string; title: string; correct: number; total: number; priority: number; reason: string; prerequisites?: string[] }[];
  items: (ExamQuestion & ExamAnswer & { correct: number; explanation: string; is_correct: boolean; signal: string })[];
};
export type ExamAttempt = { id: string; form: string; version: number; scope: string[]; answers: Record<string, Partial<ExamAnswer>>; questions: ExamQuestion[]; report: ExamReport | null; created_at: string; updated_at: string };
export type Repair = {
  concept_id: string; exercise_id: string; title: string; step: number | null;
  kind: 'revision' | 'uncertain' | 'continue' | 'variant' | 'retest'; action: ExamAction;
};
export function repairLabel(item: Repair) {
  if (item.action.kind==='exercise') return '重练原题';
  if (item.kind==='retest') return '继续三日复测';
  if (item.kind==='variant') return '继续独立练习';
  if (item.kind==='continue') return '接着写推导';
  return (item.kind==='uncertain' ? '核对' : '订正') + '第 ' + item.step + ' 步';
}

export function taskPrompt(task: ExamTask, card?: ReviewCard) {
  if (task.done) return task.evidence;
  if (task.kind==='independent') return '先独立写出答案。首答和订正分开记录，通过后三天可复测。';
  if (!card) return task.reason;
  if (task.kind==='read') return card.conditions[0] ?? card.summary;
  if (task.kind==='exercise') return card.pitfalls[0] ?? card.summary;
  if (task.kind==='recall' && card.recall.length) return '合上资料试着回答。' + card.recall[0].question;
  return task.reason;
}

export type ExamPlan = {
  paused?: boolean;
  repairs?: Repair[];
  adjustment?: {advanced: number; rescheduled: number; carried: number; reserved: number; next_id: string | null} | null;
  version: number; exam_date: string; daily_minutes: number; scope: string[]; tasks: ExamTask[]; created_at: string; updated_at: string; expired: boolean; overdue: number; deferred: number; prerequisite_gaps?: {id: string; needs: string[]}[] };
export type DueReview = { id: string; concept_id: string; title: string; minutes: number; due_at: string; action: ExamAction };
export type ExamDashboard = {
  mock?: import('./assessment').Summary | null;
  insights?: import('./learningInsights').LearningInsights;
  remediation?: RemediationData;
  chapters: CourseChapter[]; topics: Record<string, CourseTopic>;
  today: string; cards: Record<string, ReviewCard>; plan: ExamPlan | null; draft: ExamAttempt | null; latest: ExamAttempt | null;
  evidence: Record<string, { steps: number; independent: number; retest: number }>;
  due: DueReview[]; history: { id: string; form: string; correct: number; total: number; updated_at: string }[];
  spent_today?: number;
};

// Date-only arithmetic is deliberately independent of browser locale / DST.
export function dayOffset(day: string, offset: number) {
  const value = new Date(day + 'T00:00:00Z');
  value.setUTCDate(value.getUTCDate() + offset);
  return value.toISOString().slice(0, 10);
}

export function daysBetween(from: string, to: string) {
  return Math.round((Date.parse(to + 'T00:00:00Z') - Date.parse(from + 'T00:00:00Z')) / 86_400_000);
}

export function todayQueue(data: Pick<ExamDashboard, 'today' | 'due' | 'plan' | 'spent_today'>) {
  const plan = data.plan;
  const spent = data.spent_today || 0;
  const due: DueReview[] = [], tasks: ExamTask[] = [];
  const overBudget: DueReview[] = [], outsideScope: DueReview[] = [];
  // A resumed retest points to the retry, while the due item's own id identifies the original.
  const retries = new Set(data.due.map(t => t.action?.id));
  const repairs = (plan?.repairs ?? []).filter(r => r.kind !== 'retest' || !retries.has(r.action.id));
  let minutes = 0, remaining = 0;
  for (const task of data.due) {
    if (plan && !plan.scope.includes(task.concept_id)) outsideScope.push(task);
    else if (plan && spent + minutes + task.minutes > plan.daily_minutes) overBudget.push(task);
    else { due.push(task); minutes += task.minutes; }
  }
  const candidates = !plan || plan.expired ? [] : plan.tasks.filter(t => !t.done && t.date && t.date <= data.today).sort((a, b) => a.date!.localeCompare(b.date!));
  // Keep dependency order: do not fit a later task into a gap before its predecessor.
  let full = false;
  for (const task of candidates) {
    if (plan && !full && spent + minutes + task.minutes <= plan.daily_minutes) { tasks.push(task); minutes += task.minutes; }
    else { full = true; remaining++; }
  }
  return { due, tasks, minutes, remaining: remaining + overBudget.length, spent, overBudget, outsideScope, repairs };
}
