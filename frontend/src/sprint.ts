import type { PlanInput } from './studyDrafts';

export const strategies = { balanced: '保底覆盖', focus: '重点突破', full: '全面复习' } as const;
export type Strategy = keyof typeof strategies;
export type SprintDay = { date: string; minutes: number; spent: number; reserved: number; tasks: string[] };
export type SprintOption = {
  id: Strategy; scope: string[]; reason: string; topics: { id: string; reason: string }[];
  days: SprintDay[]; chapters: number; checks: number; deferred: number; minutes: number;
  remaining_topics: string[]; gaps: { id: string; needs: string[] }[];
};
export type SprintResult = { today: string; version: number; options: SprintOption[] };

// Never let a stale preview overwrite a newer plan or widen the student's selected range.
export function validPreview(result: SprintResult, fields: PlanInput, today: string, version: number) {
  const options = result?.options;
  const start = Date.parse(today + 'T00:00:00Z');
  const days = 1 + (Date.parse(fields.exam_date + 'T00:00:00Z') - start) / 86400000;
  return result?.today === today && result.version === version && Array.isArray(options) &&
    options.length === 3 && Object.keys(strategies).every(id => options.some(option => option.id === id)) &&
    options.every(option =>
      option.scope.length > 0 && new Set(option.scope).size === option.scope.length &&
      option.scope.every(id => fields.scope.includes(id)) &&
      option.days.length === days && option.days.every((day, i) =>
        Date.parse(day.date + 'T00:00:00Z') === start + i * 86400000 &&
        day.spent >= 0 && day.reserved >= 0 && day.minutes >= day.reserved &&
        day.minutes <= Math.max(0, fields.daily_minutes - day.spent)
      ) && option.minutes === option.days.reduce((sum, day) => sum + day.minutes, 0)
    );
}

export function sprintWeek(days: SprintDay[], current: number) {
  const start = Math.floor(current / 7) * 7;
  return { start, entries: days.slice(start, start + 7), previous: start - 7, next: start + 7 };
}
