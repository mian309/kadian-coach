export type Mode = 'drill' | 'mock' | 'retry';
export type Kind = 'choice' | 'fill' | 'work' | 'proof';
export type Part = {
  kind: 'number' | 'matrix' | 'basis' | 'choice';
  label: string;
  points: number;
  shape?: [number, number];
  options?: string[];
};
export type Question = {
  kind: Kind;
  topic: string;
  chapter: string;
  title: string;
  prompt: string;
  latex: string;
  points: number;
  parts: Part[];
  guide?: string;
};
export type Pack = {
  pack_id: string;
  title: string;
  level: string;
  mode: Mode;
  minutes: number;
  total: number;
  count: number;
  manual: number;
  topic: string | null;
  chapter: string | null;
  kind: Kind | null;
  focus?: string;
};
export type Summary = Pack & {
  id: string;
  version: number;
  updated_at: string;
  answered: number;
  earned: number | null;
  redo_count: number;
  review_topics: string[];
  mistake_topics?: string[];
};
export type Catalog = { packs: Pack[]; active: Summary[]; history: Summary[] };
export type Answer = { cells: string[][]; work: string };
export type Sheet = { position: number; answers: Record<number, Answer>; flags: number[] };
export type Backup = { version: number; data: Sheet };
export type Mark = {
  state: 'correct' | 'wrong' | 'format' | 'blank' | 'incomplete';
  expected: string[];
  earned: number;
};
export type Graded = {
  parts: Mark[];
  earned: number;
  manual: number;
  criteria: { points: number; label: string }[];
  solution: string[];
  trap: string;
};
export type Report = {
  total: number;
  earned: number;
  manual: number;
  items: Graded[];
  elapsed_seconds: number;
  submitted_at: string;
};
export type Attempt = Summary &
  Sheet & {
    questions: Question[];
    numbers: number[];
    report: Report | null;
    elapsed_seconds: number;
    self_checks: number[] | null;
    redo: number[];
  };

export const kinds = { choice: '单选题', fill: '填空题', work: '计算题', proof: '证明题' };
export const labels = {
  correct: '正确',
  wrong: '结果有误',
  format: '写法未识别',
  blank: '未作答',
  incomplete: '未填完整',
};
export const emptyAnswer = (): Answer => ({ cells: [], work: '' });
export const size = (part: Part) => (part.shape ? part.shape[0] * part.shape[1] : 1);
export const fields = (part: Part, saved?: string[]) =>
  Array.from({ length: size(part) }, (_, i) => saved?.[i] ?? '');

export function completion(question: Question, answer?: Answer) {
  if (!answer || (!answer.work.trim() && !answer.cells.some((group) => group.some((x) => x.trim()))))
    return 'blank';
  if (question.kind === 'proof') return answer.work.trim() ? 'done' : 'blank';
  return question.parts.every((part, i) => fields(part, answer.cells[i]).every((v) => v.trim()))
    ? 'done'
    : 'partial';
}

export function incompleteSections(questions: Question[], answers: Sheet['answers']) {
  return questions.flatMap((q, i) => (completion(q, answers[i]) === 'done' ? [] : [i]));
}

export function plainAnswer(part: Part, cells?: string[]) {
  const text = fields(part, cells).map((x) => x.trim() || '—');
  if (part.options) return text[0] === '—' ? '—' : text[0] + ' · ' + part.options[text[0].charCodeAt(0) - 65];
  if (!part.shape) return text[0];
  const [r, c] = part.shape;
  return (
    '[' +
    Array.from({ length: r }, (_, i) => '[' + text.slice(i * c, (i + 1) * c).join(', ') + ']').join(', ') +
    ']'
  );
}

export function clockLabel(seconds: number) {
  const n = Math.floor(Math.abs(seconds)),
    h = Math.floor(n / 3600);
  return [...(h ? [h] : []), Math.floor((n % 3600) / 60), n % 60]
    .map((v) => String(v).padStart(2, '0'))
    .join(':');
}

function validSheet(questions: Question[], value?: Sheet): value is Sheet {
  const index = (i: number) => Number.isInteger(i) && i >= 0 && i < questions.length;
  if (
    !value ||
    !index(value.position) ||
    !Array.isArray(value.flags) ||
    !value.flags.every(index) ||
    new Set(value.flags).size !== value.flags.length ||
    !value.answers ||
    typeof value.answers !== 'object' ||
    Array.isArray(value.answers)
  )
    return false;
  return Object.entries(value.answers).every(([key, a]) => {
    if (
      !index(Number(key)) ||
      String(Number(key)) !== key ||
      !a ||
      typeof a.work !== 'string' ||
      a.work.length > 3000 ||
      !Array.isArray(a.cells)
    )
      return false;
    const q = questions[Number(key)];
    return (
      a.cells.length <= q.parts.length &&
      a.cells.every(
        (group, i) =>
          Array.isArray(group) &&
          group.length <= size(q.parts[i]) &&
          group.every((v) => typeof v === 'string' && v.length <= 80),
      )
    );
  });
}

export function restorePaper(attempt: Attempt, local?: Backup) {
  const { answers, flags, position } = attempt;
  const remote = { answers, position, flags };
  const valid =
    local &&
    Number.isSafeInteger(local.version) &&
    local.version > 0 &&
    validSheet(attempt.questions, local.data);
  // The API drops empty answers, sorts flags and may return JSON keys in a different order.
  const content = (sheet: Sheet) =>
    attempt.questions.map((q, i) => {
      const a = sheet.answers[i];
      if (!a || completion(q, a) === 'blank') return null;
      return [a.work, q.parts.map((p, j) => fields(p, a.cells[j]))];
    });
  const normalized = (sheet: Sheet) =>
    JSON.stringify([content(sheet), sheet.position, [...sheet.flags].sort()]);
  const differs = !!valid && normalized(local.data) !== normalized(remote);
  const restored = !attempt.report && !!local && differs && local.version === attempt.version;
  // A graded paper is immutable. Keep any different local work available for manual copying.
  const archived =
    attempt.report &&
    valid &&
    differs &&
    content(local.data).some((a, i) => a && JSON.stringify(a) !== JSON.stringify(content(remote)[i]))
      ? local.data
      : undefined;
  return {
    data: restored ? local.data : remote,
    restored,
    archived,
    stale: !attempt.report && differs && !restored ? local?.data : undefined,
  };
}

// A write may finish after the student edited another question. Only the version of a
// completed request can advance. Never copy its old inputs over a newer in-memory sheet.
export function saveQueue(
  initialVersion: number,
  initial: Sheet,
  send: (value: Sheet, version: number, submit: boolean) => Promise<Attempt>,
  backup: (value?: Backup) => void,
) {
  let version = initialVersion,
    data = initial,
    edited = 0,
    saved = 0;
  let pending: Promise<Attempt> | undefined, submitted: Attempt | undefined;
  const dirty = () => edited !== saved;
  const remember = () => backup(dirty() ? { version, data } : undefined);
  const edit = (next: Sheet) => {
    if (submitted) return;
    data = next;
    edited++;
    remember();
  };
  const flush = async (submit: boolean): Promise<Attempt | undefined> => {
    while (pending) await pending;
    if (submitted || (!submit && !dirty())) return submitted;
    const sent = edited;
    pending = send(data, version, submit)
      .then((result) => {
        version = result.version;
        saved = sent;
        if (result.report) submitted = result;
        remember();
        return result;
      })
      .finally(() => {
        pending = undefined;
      });
    return pending;
  };
  return { dirty, edit, flush, version: () => version };
}
