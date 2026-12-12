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

export function completed(answer?: Partial<ExamAnswer>) {
  return answer?.choice !== undefined && answer.confidence !== undefined;
}

export function syncedAnswers(local: Selections, remote: Selections) {
  return Object.keys(local).length === Object.keys(remote).length &&
    Object.entries(local).every(([id,a]) => a.choice === remote[id]?.choice && a.confidence === remote[id]?.confidence);
}

export function resumeAnswers(attempt: ExamAttempt, backup?: QuizBackup) {
  const match = backup && backup.version === attempt.version &&
    Object.keys(backup.answers ?? {}).every(id => attempt.questions.some(q=>q.id===id));
  const answers = match ? backup.answers : attempt.answers;
  let index = match ? backup.index : attempt.questions.findIndex(q => !completed(answers[q.id]));
  if (!Number.isInteger(index) || index < 0 || index >= attempt.questions.length) index = 0;
  return { answers, index, stale: !!backup && !match && !syncedAnswers(backup.answers ?? {}, attempt.answers) };
}

// No tokens, images, uploaded content, grades or answer keys in the local scratchpad.
// Quiz backups stay in the tab so two clients never share an optimistic write.
export class StudyDrafts {
  private readonly key: string;
  constructor(owner: string, service: string) {
    this.key = owner ? prefix + JSON.stringify([service, owner]) + ':' : '';
  }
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
  write(name: string, value: unknown) {
    if (!this.key) return false;
    try {
      this.storage(name).setItem(this.key + name, JSON.stringify({until:Date.now()+week, value}));
      return true;
    } catch { return false; }
  }
  remove(name: string) {
    if (!this.key) return;
    try { this.storage(name).removeItem(this.key + name); } catch { /* storage unavailable */ }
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
