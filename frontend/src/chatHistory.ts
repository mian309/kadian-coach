import type { Mode, Topic, Turn } from './aiChat';

export type SavedChat = {
  id: string;
  modified: number;
  mode: Mode;
  draft: string;
  turns: Turn[];
  topic?: Topic;
};
export type Thread = SavedChat & { approved?: string; error?: string; warning?: string };
export const modes = ['free', 'problem', 'steps'] as const;
export const labels = { free: '自由提问', problem: '只带题目', steps: '题目和步骤' };
export const titleOf = (chat: SavedChat) => chat.turns[0]?.question || chat.draft;
export function empty(mode: Mode): Thread {
  const id = Array.from(crypto.getRandomValues(new Uint32Array(4)), (n) =>
    n.toString(16).padStart(8, '0'),
  ).join('');
  return { id, mode, modified: 0, turns: [], draft: '' };
}
export const fresh = () => ({ free: empty('free'), problem: empty('problem'), steps: empty('steps') });

// Rebuild the snapshot from an allowlist. No upload identifiers, raw files,
// consent, provider settings or edited exercise steps before confirmation.
export function snapshot(mode: Mode, topic?: Topic, confirmed = false): Topic | undefined {
  if (mode === 'free' || !topic) return;
  const { title, prompt, latex, parts, ref } = topic;
  return {
    key: 'snapshot',
    title,
    prompt,
    latex,
    parts,
    ref:
      'exercise_id' in ref
        ? { exercise_id: ref.exercise_id }
        : { attempt_id: ref.attempt_id, index: ref.index },
    steps: mode === 'steps' && confirmed && !topic.unconfirmed ? topic.steps : [],
  };
}
function strings(list: unknown, max: number): list is string[] {
  return Array.isArray(list) && list.length <= max && list.every((s) => typeof s === 'string');
}
function validTopic(t?: Topic) {
  if (
    !t ||
    ![t.title, t.prompt, t.latex].every((s) => typeof s === 'string') ||
    !strings(t.parts, 100) ||
    !strings(t.steps, 30) ||
    t.steps.join('').length > 3000 ||
    !t.ref ||
    typeof t.ref !== 'object'
  )
    return false;
  return 'exercise_id' in t.ref
    ? typeof t.ref.exercise_id === 'string' && t.ref.exercise_id.length <= 64
    : typeof t.ref.attempt_id === 'string' &&
        t.ref.attempt_id.length === 32 &&
        Number.isInteger(t.ref.index) &&
        t.ref.index >= 0 &&
        t.ref.index < 18;
}
function cleanThread(raw: string | null, id: string): SavedChat | undefined {
  if (!raw || raw.length > 120000) return;
  try {
    const { value: t, until }: { value: SavedChat; until: number } = JSON.parse(raw);
    if (
      !Number.isFinite(until) ||
      until <= Date.now() ||
      !t ||
      t.id !== id ||
      !/^[a-f0-9]{32}$/.test(id) ||
      !Number.isSafeInteger(t.modified) ||
      t.modified <= 0 ||
      !modes.includes(t.mode) ||
      typeof t.draft !== 'string' ||
      t.draft.length > 800 ||
      !Array.isArray(t.turns) ||
      t.turns.length > 20 ||
      !t.turns.every(
        (x) =>
          x &&
          typeof x.question === 'string' &&
          x.question.length <= 800 &&
          typeof x.answer === 'string' &&
          x.answer.length <= 2400,
      ) ||
      (t.mode !== 'free' && !validTopic(t.topic))
    )
      return;
    return {
      id,
      modified: t.modified,
      mode: t.mode,
      draft: t.draft,
      turns: t.turns.map(({ question, answer, truncated }) => ({
        question,
        answer,
        truncated: !!truncated,
      })),
      topic: snapshot(t.mode, t.topic, true),
    };
  } catch {
    return;
  }
}
export const saveError = '未能保存到本机，请先复制重要内容，再清理存储空间。';
export const age = 30 * 86400000;
function signal(prefix: string, deleted?: string) {
  if (typeof window !== 'undefined' && window.dispatchEvent)
    window.dispatchEvent(new CustomEvent('coach-chat-edit', { detail: { prefix, deleted } }));
}
export class ChatArchive {
  readonly prefix: string;
  constructor(prefix: string) {
    this.prefix = prefix;
  }
  private keys() {
    const keys: string[] = [];
    if (this.prefix)
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k?.startsWith(this.prefix) && /^[a-f0-9]{32}$/.test(k.slice(this.prefix.length)))
          keys.push(k.slice(this.prefix.length));
      }
    return keys;
  }
  list() {
    let chats: SavedChat[] = [];
    try {
      for (const id of this.keys()) {
        const item = cleanThread(localStorage.getItem(this.prefix + id), id);
        if (item) chats.push(item);
      }
    } catch {
      return { chats, error: saveError };
    }
    chats = chats.sort((a, b) => b.modified - a.modified);
    return { chats, error: '' };
  }
  // Changes from the server must never be enqueued as edits.
  receive(id: string, value?: SavedChat, expires = Date.now() + age) {
    const key = this.prefix + id;
    if (value) {
      const until = Math.min(Date.now() + age, expires);
      const raw = JSON.stringify({ until, value });
      const row = cleanThread(raw, id);
      if (!row) throw new Error('invalid remote chat');
      localStorage.setItem(key, JSON.stringify({ until, value: row }));
    } else localStorage.removeItem(key);
    if (typeof window !== 'undefined' && window.dispatchEvent)
      window.dispatchEvent(
        new CustomEvent(value ? 'coach-chat-updated' : 'coach-chat-removed', {
          detail: { key: this.prefix, id },
        }),
      );
  }
  focus(id: string) {
    try {
      sessionStorage.setItem(
        this.prefix + 'active',
        JSON.stringify({ until: Date.now() + age, value: id }),
      );
    } catch {
      /* Fall back to recency. */
    }
  }
  resume(): SavedChat | undefined {
    const { chats } = this.list();
    try {
      const raw = sessionStorage.getItem(this.prefix + 'active');
      if (raw) {
        const { until, value } = JSON.parse(raw);
        if (until > Date.now()) return chats.find((t) => t.id === value);
      }
    } catch {
      /* Tab storage may not be available. */
    }
    return chats[0];
  }
  save(thread: Thread, focus = true): Thread {
    if (!this.prefix) return { ...thread, warning: saveError };
    const { id, mode, turns, draft, topic } = thread;
    const key = this.prefix + id;
    try {
      const prev = cleanThread(localStorage.getItem(key), id);
      if ((prev?.modified ?? 0) !== thread.modified)
        return {
          ...thread,
          warning: '这段对话已在另一页更新或删除。本页不会覆盖它，请复制输入并重新打开历史。',
        };
      if (!turns.length && !draft.trim()) {
        localStorage.removeItem(key);
        this.focus('');
        if (prev) signal(this.prefix, id);
        return { ...thread, id: prev ? empty(mode).id : id, modified: 0, warning: undefined };
      }
      const modified = Math.max(Date.now(), thread.modified + 1);
      const value: SavedChat = { id, modified, mode, turns, draft, topic: snapshot(mode, topic, true) };
      const raw = JSON.stringify({ until: modified + age, value });
      if (!cleanThread(raw, id)) throw new Error('invalid');
      localStorage.setItem(key, raw);
      if (focus) this.focus(id);
      if (!prev) {
        const older = this.list()
          .chats.filter((t) => t.id !== id)
          .slice(29);
        for (const row of older) this.remove(row, false);
      }
      signal(this.prefix);
      return { ...thread, modified, warning: undefined };
    } catch {
      return { ...thread, warning: saveError };
    }
  }
  remove(row: SavedChat | 'all', explicit = true) {
    if (!this.prefix) return false;
    try {
      if (row === 'all') {
        for (const id of this.keys()) localStorage.removeItem(this.prefix + id);
        this.focus('');
      } else {
        const key = this.prefix + row.id;
        if (cleanThread(localStorage.getItem(key), row.id)?.modified !== row.modified) return false;
        localStorage.removeItem(key);
      }
      if (explicit) signal(this.prefix, row === 'all' ? 'all' : row.id);
      return true;
    } catch {
      return false;
    }
  }
}
