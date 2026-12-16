import type { ExamAttempt, ExamAnswer, ExamPlan } from './exam';

export type GuideInput = {
  first: string; entries: Record<string,string>; width: number;
  panel: 'method' | 'result' | 'example' | null; choice: number | null;
};
export type WorkDraft = { exercise: string; session?: string; revision?: number; steps: string[]; guide?: GuideInput };
export type PlanInput = { exam_date: string; daily_minutes: number; scope: string[] };
export type Selections = Record<string, Partial<ExamAnswer>>;
export type QuizBackup = { version: number; answers: Selections; index: number };

const prefix = 'coach-study-v1:';
const week = 7 * 86_400_000;
export const workKey = (id: string, session?: string) => session ? 'revision:' + session : 'work:' + id;

export function configKey(plan: ExamPlan | null) {
  // Acknowledging an unrelated task changes version, not the settings being edited.
  return plan ? JSON.stringify([plan.created_at, plan.exam_date, plan.daily_minutes, plan.scope]) : 'new';
}

type PlanBackup = {base:string; values:PlanInput};
export function resumePlan(config:string, cards: Record<string,unknown>, backup?:PlanBackup) {
  if (backup?.base!==config || !backup.values) return null;
  const {scope, daily_minutes, exam_date} = backup.values;
  // An empty scope or date is a legitimate intermediate state in the editor.
  if (!Array.isArray(scope) || new Set(scope).size!==scope.length ||
      !scope.every(id=>typeof id==='string' && Object.hasOwn(cards,id)) ||
      ![20,30,45,60].includes(daily_minutes) || typeof exam_date!=='string') return null;
  if (exam_date) {
    const date = new Date(exam_date+'T00:00:00Z');
    if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0,10)!==exam_date) return null;
  }
  return backup.values;
}

const validChoice = (value:unknown) => typeof value==='number' && Number.isInteger(value) && value>=0 && value<4;
const validConfidence = (value:unknown) => value==='sure' || value==='unsure' || value==='guess';

export function completed(answer?: Partial<ExamAnswer>) {
  return validChoice(answer?.choice) && validConfidence(answer?.confidence);
}

// Check only the student's own selections. No grading data is needed before submit.
export function quizReview(questions: {id:string}[], answers: Selections, current: number) {
  const missing: number[] = [], revisit: number[] = [];
  questions.forEach(({id}, index) => {
    if (!completed(answers[id])) missing.push(index);
    else if (answers[id].confidence !== 'sure') revisit.push(index);
  });
  const targets = missing.length ? missing : revisit;
  return {missing, revisit, next: targets.find(index => index > current) ?? targets[0]};
}

export function validWork(value: WorkDraft | undefined, key:string): value is WorkDraft {
  if (!value || typeof value.exercise !== 'string' || !value.exercise || workKey(value.exercise,value.session)!==key) return false;
  if (value.session !== undefined
    ? typeof value.session !== 'string' || !value.session || !Number.isInteger(value.revision) || value.revision! < 0
    : value.revision !== undefined) return false;
  const {steps,guide} = value;
  if (!Array.isArray(steps) || !steps.length || steps.length > 30 || !steps.every(s=>typeof s==='string')) return false;
  if (guide !== undefined && (!guide || typeof guide.first !== 'string' ||
    !Number.isInteger(guide.width) || guide.width < 0 || guide.width > 10 ||
    ![null,'method','result','example'].includes(guide.panel) ||
    !(guide.choice === null || Number.isInteger(guide.choice)) ||
    !guide.entries || typeof guide.entries !== 'object' || Array.isArray(guide.entries) ||
    !Object.values(guide.entries).every(entry=>typeof entry==='string'))) return false;
  return steps.some(s=>s.trim()) || !!(guide && (guide.width || guide.first.trim() || Object.values(guide.entries).some(s=>s.trim())));
}

export type DraftSummary = {key:string; updated:number} & (
  | {kind:'work'; exercise:string; session?:string; revision?:number; lines:number; fields:number}
  | {kind:'variant'; id:string}
);

export function savedSelection(local?: Partial<ExamAnswer>, remote?: Partial<ExamAnswer>) {
  return completed(local) && local?.choice===remote?.choice && local?.confidence===remote?.confidence;
}

export function syncedAnswers(local: Selections, remote: Selections) {
  return !!local && Object.keys(local).length === Object.keys(remote).length &&
    Object.entries(local).every(([id,a]) => a && remote[id] && a.choice === remote[id].choice && a.confidence === remote[id].confidence);
}

// PUT replaces the entire paper. Radio buttons can change existing fields but
// cannot clear them, so a local snapshot missing any synced field is unsafe.
function validSnapshot(attempt: ExamAttempt, answers: Selections) {
  if (!answers || typeof answers!=='object' || Array.isArray(answers)) return false;
  for (const [id,answer] of Object.entries(answers)) {
    if (!attempt.questions.some(q=>q.id===id) || !answer || typeof answer!=='object' || Array.isArray(answer)) return false;
    const keys=Object.keys(answer);
    if (!keys.length || !keys.every(k=>k==='choice' ? validChoice(answer.choice) :
        k==='confidence' && validConfidence(answer.confidence))) return false;
  }
  return Object.entries(attempt.answers).every(([id, saved]) =>
    (saved.choice===undefined || answers[id]?.choice!==undefined) &&
    (saved.confidence===undefined || answers[id]?.confidence!==undefined));
}

export function resumeAnswers(attempt: ExamAttempt, backup?: QuizBackup) {
  const valid = backup && validSnapshot(attempt, backup.answers);
  const match = backup && valid && backup.version === attempt.version;
  const answers = match ? backup.answers : attempt.answers;
  let index = match ? backup.index : attempt.questions.findIndex(q => !completed(answers[q.id]));
  if (!Number.isInteger(index) || index < 0 || index >= attempt.questions.length) index = 0;
  return { answers, index, stale: !!backup && !match && (!valid || !syncedAnswers(backup.answers, attempt.answers)) };
}

// No tokens, images, uploaded content, grades or answer keys in the local scratchpad.
// Quiz backups stay in the tab so two clients never share an optimistic write.
export class StudyDrafts {
  private readonly key: string;
  constructor(owner: string, service: string) {
    this.key = owner ? prefix + JSON.stringify([service, owner]) + ':' : '';
  }
  // Use the same service/account boundary and logout cleanup as study drafts.
  get chatPrefix() { return this.key ? this.key + 'ai-chat-v1:' : ''; }
  private storage(name: string) {
    return name.startsWith('quiz:') ? sessionStorage : localStorage;
  }
  read<T>(name: string): T | undefined {
    if (!this.key) return;
    try {
      const raw = this.storage(name).getItem(this.key + name);
      if (!raw) return;
      const saved = JSON.parse(raw);
      if (saved?.until > Date.now()) return saved.value;
      this.remove(name);
    } catch { return; }
  }
  // Derive the shelf from existing drafts, including those saved before the shelf existed.
  // Looking at the overview must not reset their seven-day lifetime.
  list(): DraftSummary[] {
    const results: DraftSummary[] = [];
    if (!this.key) return results;
    try {
      for (let i=0; i<localStorage.length; i++) {
        const name = localStorage.key(i);
        if (!name?.startsWith(this.key)) continue;
        const key = name.slice(this.key.length);
        if (!/^(work|revision|independent):.+/.test(key)) continue;
        try {
          const {value,until} = JSON.parse(localStorage.getItem(name) || '{}');
          if (!Number.isFinite(until) || until <= Date.now()) continue;
          const updated = until - week;
          if (key.startsWith('independent:')) {
            if (typeof value === 'string' && value.trim())
              results.push({kind:'variant', key, updated, id:key.slice('independent:'.length)});
          } else if (validWork(value,key)) {
            const {exercise,session,revision,steps,guide} = value;
            results.push({kind:'work', key, updated, exercise, session, revision,
              lines:steps.filter(s=>s.trim()).length,
              fields:guide ? [guide.first,...Object.values(guide.entries)].filter(v=>v.trim()).length : 0});
          }
        } catch { /* A damaged entry should not hide the other drafts. */ }
      }
    } catch { /* Local storage can be disabled. */ }
    return results.sort((a,b)=>b.updated-a.updated || a.key.localeCompare(b.key));
  }
  write(name: string, value: unknown) {
    if (!this.key) return false;
    try {
      this.storage(name).setItem(this.key + name, JSON.stringify({until:Date.now()+week, value}));
      return true;
    } catch { return false; }
  }
  remove(name: string) {
    if (!this.key) return false;
    try { this.storage(name).removeItem(this.key + name); return true; } catch { return false; }
  }
  clean(logout = false) {
    if (!this.key) return;
    for (const type of ['localStorage','sessionStorage'] as const) {
      try {
        const store = window[type];
        for (let i=store.length-1;i>=0;i--) {
          const name = store.key(i);
          if (!name?.startsWith(prefix)) continue;
          try {
            if ((logout && name.startsWith(this.key)) || !(JSON.parse(store.getItem(name) || '{}').until > Date.now()))
              store.removeItem(name);
          } catch { store.removeItem(name); }
        }
      } catch { /* private browsing may disable storage */ }
    }
  }
}
