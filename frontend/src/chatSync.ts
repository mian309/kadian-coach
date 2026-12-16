import { age, empty, type ChatArchive, type SavedChat } from './chatHistory.ts';

type Content = Omit<SavedChat, 'modified'>;
type Entry = { id: string; modified: number; version: number; chat?: Content };
export type Manifest = { enabled: boolean; revision: number; epoch: number; entries: Entry[] };
export type Action = 'enable' | 'disable' | 'refresh';
type Mutation = {
  owner: string;
  revision: number;
  op: 'sync' | 'enable' | 'disable' | 'clear';
  save?: Content[];
  remove?: string[];
};
type Book = {
  enabled: boolean;
  epoch: number;
  revision: number;
  base: Record<string, [number, number]>;
  removed: string[];
  clear: boolean;
};
export type Transfer = (since: number, command?: Mutation) => Promise<Manifest>;
export type SyncStatus =
  | 'guest'
  | 'local'
  | 'checking'
  | 'pending'
  | 'offline'
  | 'synced'
  | 'failed'
  | 'merge';
export type State = { status: SyncStatus; enabled: boolean; notice?: string };
const blank = (): Book => ({ enabled: false, epoch: 0, revision: 0, base: {}, removed: [], clear: false });

function content({ id, mode, draft, turns, topic }: SavedChat): Content {
  return { id, mode, draft, turns, topic };
}
function same(a: SavedChat, b: SavedChat) {
  return JSON.stringify(content(a)) === JSON.stringify(content(b));
}

// Persist only the last common versions and explicit deletions. An evicted
// browser key is never interpreted as a request to delete a server record.
export class HistorySync {
  private readonly key: string;
  private alive = true;
  private notice = '';
  private running = false;
  private again = false;
  private timer?: ReturnType<typeof setTimeout>;
  private status: State = { status: 'checking', enabled: false };
  constructor(
    private archive: ChatArchive,
    private owner: string,
    private transfer: Transfer,
    private report: (state: State) => void,
  ) {
    this.key = archive.prefix + 'sync';
  }
  private read(): Book {
    const raw = localStorage.getItem(this.key);
    if (!raw) return blank();
    const { value, until } = JSON.parse(raw);
    if (until <= Date.now()) return blank();
    if (!value?.base || !Array.isArray(value.removed) || !Number.isSafeInteger(value.revision))
      throw Error('invalid sync metadata');
    return value;
  }
  private write(book: Book) {
    localStorage.setItem(this.key, JSON.stringify({ until: Date.now() + age, value: book }));
  }
  private show(status: SyncStatus, enabled = this.status.enabled) {
    this.status = { status, enabled, notice: this.notice };
    if (this.alive) this.report(this.status);
  }
  private list() {
    const { error, chats } = this.archive.list();
    if (error) throw Error(error);
    return chats;
  }
  flush() {
    if (this.status.status === 'pending') void this.run();
  }
  stop() {
    this.alive = false;
    clearTimeout(this.timer);
  }
  edited(deleted?: string) {
    try {
      const book = this.read();
      if (!book.enabled) return;
      if (deleted) {
        if (deleted === 'all') {
          book.clear = true;
          book.removed = [];
        } else if (!book.removed.includes(deleted)) book.removed.push(deleted);
        this.write(book);
      }
      this.show('pending', true);
      clearTimeout(this.timer);
      this.timer = setTimeout(() => void this.run(), deleted ? 0 : 900);
    } catch {
      this.show('failed');
    }
  }

  async run(action: Action = 'refresh') {
    if (!this.alive) return;
    if (this.running) {
      this.again = true;
      return;
    }
    this.running = true;
    clearTimeout(this.timer);
    try {
      for (let n = 0; n < 4 && this.alive; n++) {
        try {
          const book = this.read();
          if (action !== 'refresh' || book.enabled) this.show('pending', book.enabled);
          if (await this.exchange(book, action)) break;
          action = 'refresh';
          if (n === 3) this.again = true;
        } catch (e) {
          if ((e as { status?: number }).status !== 409 || n === 3) throw e;
          // Retry a merge against a new manifest, never blindly repeat a
          // destructive command after another device has changed its state.
          if (action !== 'refresh') this.notice = '云端已变化，请核对后重新操作。';
          action = 'refresh';
        }
      }
    } catch {
      this.show(typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'failed');
    } finally {
      this.running = false;
      if (this.again && this.alive) {
        this.again = false;
        this.timer = setTimeout(() => void this.run(), 300);
      }
    }
  }
  private async exchange(start: Book, action: Action) {
    const put = (op: Mutation['op'], revision: number, extra: Partial<Mutation> = {}) =>
      this.transfer(0, { owner: this.owner, op, revision, ...extra });
    const snapshot = this.list();
    const missing =
      snapshot.some((c) => !start.base[c.id]) || Object.keys(start.base).length !== snapshot.length;
    let server = await this.transfer(missing ? 0 : start.revision);
    if (!this.alive) return true;
    let book = this.read();
    if (book.revision !== start.revision || book.enabled !== start.enabled) return false;

    if (action === 'disable' && server.enabled && book.enabled) {
      if (server.revision !== book.revision) {
        this.notice = '云端有更新，请同步后再确认关闭。';
        return false;
      }
      server = await put('disable', book.revision);
      if (!this.alive) return true;
      this.write({ ...blank(), revision: server.revision, epoch: server.epoch });
      this.notice = '云端已清空，本机仍保留对话。';
      this.show('local', false);
      return true;
    }
    if (book.enabled && server.epoch !== book.epoch) {
      // A remote clear or revocation wins even over unsent edits made offline.
      for (const row of this.list()) this.archive.receive(row.id);
      this.notice = server.enabled ? '其他设备已清空历史。' : '其他设备已关闭同步，已移除同步记录。';
      book = blank();
      this.write(book);
    }
    if (!server.enabled) {
      if (action !== 'enable') {
        this.show('local', false);
        return true;
      }
      server = await put('enable', server.revision);
      if (!this.alive) return true;
    }
    if (!book.enabled) {
      if (action !== 'enable' && this.list().length) {
        this.show('merge', false);
        return true;
      }
      book = { ...blank(), enabled: true, epoch: server.epoch };
      this.write(book);
      if (action === 'enable') this.notice = '';
    }
    if (book.clear) {
      const result = await put('clear', server.revision);
      if (!this.alive) return true;
      this.write({ ...blank(), enabled: true, epoch: result.epoch, revision: result.revision });
      return false;
    }
    const byId = new Map(server.entries.map((r) => [r.id, r]));
    const removed = new Set(book.removed);
    const uploads: SavedChat[] = [];
    const base: Book['base'] = {};
    const current = new Map(this.list().map((c) => [c.id, c]));
    for (const row of current.values()) {
      if (byId.has(row.id)) continue;
      if (book.base[row.id])
        this.archive.receive(row.id); // remote delete or expiry
      else if (!removed.has(row.id)) uploads.push(row);
    }
    for (const entry of server.entries) {
      const { id, version, modified, chat } = entry;
      if (removed.has(id)) continue;
      const local = current.get(id);
      const prev = book.base[id];
      if (local && prev?.[0] === version) {
        base[id] = prev;
        if (local.modified !== prev[1]) uploads.push(local);
        continue;
      }
      if (!chat) {
        // A tab evicted a local row between requesting and receiving a delta.
        this.write({ ...book, revision: 0 });
        return false;
      }
      const row = { ...chat, modified };
      if (local && same(local, row)) {
        base[id] = [version, local.modified]; // replay after a lost HTTP response
        continue;
      }
      if (local && local.modified !== prev?.[1]) {
        // Both sides changed the same thread. Keep both transcripts. Do not
        // splice prompts or answers from independent conversations together.
        const copy = { ...local, id: empty(local.mode).id, modified: Date.now() };
        this.archive.receive(copy.id, copy);
        uploads.push(copy);
        this.notice = '两台设备编辑了同一段对话，本机版本已另存一份。';
      }
      if (local?.modified === row.modified) row.modified++;
      this.archive.receive(id, row, modified + age);
      base[id] = [version, row.modified];
    }
    const remove = [...removed].filter((id) => byId.has(id));
    const merged = { ...book, base, revision: server.revision, removed: remove };
    this.write(merged);
    if (!uploads.length && !remove.length) {
      this.show('synced', true);
      return true;
    }
    // Keep a batch well below proxy request size limits, even with CJK text.
    let bytes = 0;
    const save: Content[] = [];
    for (const row of uploads.sort((a, b) => a.modified - b.modified)) {
      const data = content(row);
      bytes += new TextEncoder().encode(JSON.stringify(data)).length;
      if (bytes > 600000 && save.length) break;
      save.push(data);
    }
    const result = await put('sync', server.revision, { save, remove });
    if (!this.alive) return true;
    const latest = this.read();
    if (latest.revision !== server.revision) return false;
    const sent = new Map(uploads.map((c) => [c.id, c.modified]));
    for (const c of save) base[c.id] = [result.revision, sent.get(c.id)!];
    this.write({
      ...latest,
      revision: result.revision,
      base,
      removed: latest.removed.filter((id) => !remove.includes(id)),
    });
    const changed = this.list();
    if (
      latest.clear ||
      latest.removed.length > remove.length ||
      result.entries.length !== changed.length ||
      changed.some((c) => base[c.id]?.[1] !== c.modified) ||
      result.entries.some((e) => base[e.id]?.[0] !== e.version)
    )
      return false;
    this.show('synced', true);
    return true;
  }
}
