import type { Exercise } from './api';
import type { Answer, Question } from './assessment';

export type Mode = 'free' | 'problem' | 'steps';
export type Turn = { question: string; answer: string; truncated?: boolean };
export type Topic = {
  key: string;
  title: string;
  prompt: string;
  latex: string;
  parts: string[];
  ref: { exercise_id: string } | { attempt_id: string; index: number };
  steps: string[];
  unconfirmed?: boolean;
};
export function exerciseTopic(
  e: Exercise,
  draft: string[],
  unconfirmed: boolean,
  visit: number,
  upload?: string | null,
): Topic {
  return {
    key: e.id + '/' + visit + '/' + (upload || ''),
    ref: { exercise_id: e.id },
    title: e.title,
    prompt: e.prompt,
    latex: e.latex,
    parts: [],
    steps: unconfirmed ? [] : draft.map((s) => s.trim()).filter(Boolean),
    unconfirmed,
  };
}

export function paperTopic(id: string, index: number, q: Question, answer?: Answer): Topic {
  const steps: string[] = [];
  const parts = q.parts.map((part, i) => {
    const values = answer?.cells[i];
    if (values?.some((v) => v.trim())) {
      const cells = values.map((v) => v.trim() || '□');
      const width = Math.max(1, part.shape?.[1] || cells.length);
      const lines = [];
      for (let j = 0; j < cells.length; j += width) lines.push(cells.slice(j, j + width).join(', '));
      steps.push((part.label || '第 ' + (i + 1) + ' 空') + ' = ' + lines.join(' / '));
    }
    return [part.label, part.shape?.join(' × '), part.options?.join('　')].filter(Boolean).join('　');
  });
  if (answer?.work?.trim()) steps.push(answer.work.trim());
  return {
    key: id + '/' + index,
    title: q.title,
    prompt: q.prompt,
    latex: q.latex,
    parts,
    ref: { attempt_id: id, index },
    steps,
  };
}

export function makeRequest(mode: Mode, topic: Topic | undefined, turns: Turn[], draft: string) {
  return {
    question: draft.trim(),
    history: turns.slice(-4).map(({ question, answer }) => ({ question, answer })),
    context:
      mode !== 'free' && topic ? { ...topic.ref, steps: mode === 'steps' ? topic.steps : [] } : undefined,
    consent: true,
  };
}

type Piece = { type: 'inline' | 'block' | 'text' | 'bold'; value: string };
// Keep model text as React text nodes. Only explicitly delimited math enters KaTeX.
export function tokens(text: string) {
  const pattern =
    /\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$\$([\s\S]+?)\$\$|\$([^$\n]+)\$|\*\*([^*\n]+)\*\*/g;
  const pieces: Piece[] = [];
  let end = 0;
  for (const m of text.matchAll(pattern)) {
    const value = (m[1] || m[2] || m[3] || m[4] || m[5]).trim();
    if (!value || value.length > 600 || pieces.length >= 60) continue;
    if (m.index > end) pieces.push({ type: 'text', value: text.slice(end, m.index) });
    pieces.push({ type: m[5] ? 'bold' : m[1] || m[3] ? 'block' : 'inline', value });
    end = m.index + m[0].length;
  }
  if (end < text.length) pieces.push({ type: 'text', value: text.slice(end) });
  return pieces;
}

// OCR returns raw TeX as its own line. Keep the exact text for persistence
// and API requests. Convert only recognizable standalone formulas for display.
export function questionLines(value: string) {
  const command =
    /\\(?:begin\{(?:[pPbBvV]?matrix|array|cases|aligned)\}|(?:d?frac|tfrac|sqrt|left|sum|int|prod|det|lambda|alpha|beta|cdot|times|pm|vec|theta|pi|lim)\b)|[_^]\{/;
  let budget = 12;
  return value.split('\n').map((line) => {
    const trimmed = line.trim();
    if (budget > 0 && trimmed.length <= 800 && !/[<>\u3400-\u9fff]/.test(trimmed)) {
      const wrapped = trimmed.match(/^(?:\\\[(.+)\\\]|\\\((.+)\\\)|\$\$([^$]+)\$\$|\$([^$]+)\$)$/);
      const formula =
        wrapped?.slice(1).find(Boolean) || (!trimmed.includes('$') && command.test(trimmed) ? trimmed : '');
      if (formula) {
        budget--;
        return { text: line, formula };
      }
    }
    return { text: line, formula: '' };
  });
}
export function chatSnippet(text: string) {
  const readable = questionLines(text)
    .map((row) =>
      row.formula ? (/matrix\}|\\begin\{array\}/.test(row.formula) ? '〔矩阵〕' : '〔公式〕') : row.text,
    )
    .join(' ');
  return tokens(readable)
    .map((t) =>
      t.type === 'text' || t.type === 'bold' ? t.value : /[\\{}]/.test(t.value) ? '〔公式〕' : t.value,
    )
    .join('')
    .replace(/\s+/g, ' ')
    .trim();
}
