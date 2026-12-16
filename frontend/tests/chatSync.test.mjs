import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { ChatArchive, empty } from '../src/chatHistory.ts';
import { HistorySync } from '../src/chatSync.ts';

function memory() {
  const m = new Map();
  return {
    get length() {
      return m.size;
    },
    key: (n) => [...m.keys()][n],
    setItem: (k, v) => m.set(k, v),
    getItem: (k) => m.get(k) ?? null,
    removeItem: (k) => m.delete(k),
  };
}
beforeEach(() => {
  Object.defineProperty(globalThis, 'localStorage', { value: memory(), configurable: true });
  Object.defineProperty(globalThis, 'sessionStorage', { value: memory(), configurable: true });
});
function shelf() {
  let enabled = false,
    revision = 0,
    epoch = 0;
  const records = new Map(),
    commands = [];
  const flags = { offline: false, loseResponse: false };
  async function transfer(since, op) {
    if (flags.offline) throw Error('offline');
    if (op) {
      assert.equal(op.owner, 'owner');
      if (op.revision !== revision) throw Object.assign(Error('stale'), { status: 409 });
      commands.push(op);
      revision++;
      if (op.op !== 'sync') {
        epoch++;
        enabled = op.op !== 'disable';
        records.clear();
      } else {
        assert.ok(enabled);
        for (const id of op.remove) records.delete(id);
        for (const chat of op.save)
          records.set(chat.id, { id: chat.id, version: revision, modified: Date.now(), chat });
        if (flags.loseResponse) {
          flags.loseResponse = false;
          throw Error('lost response');
        }
      }
    }
    return {
      enabled,
      revision,
      epoch,
      entries: [...records.values()].map(({ chat, ...metadata }) =>
        op || metadata.version <= since ? metadata : { ...metadata, chat },
      ),
    };
  }
  function device(name) {
    const archive = new ChatArchive('user/' + name + ':');
    let state;
    const service = new HistorySync(archive, 'owner', transfer, (s) => (state = s));
    const first = () => archive.list().chats[0];
    return {
      archive,
      service,
      first,
      state: () => state,
      run: (op) => service.run(op),
      write: (draft, row = first() || empty('free')) =>
        archive.save({ ...row, draft, approved: 'never persist' }),
      erase: (row) => {
        assert.ok(archive.remove(row));
        service.edited(row === 'all' ? 'all' : row.id);
      },
    };
  }
  return { device, records, commands, flags };
}
test('old local drafts on an additional device require consent, blank devices pull immediately', async () => {
  const { device, records, commands } = shelf();
  const a = device('phone'),
    b = device('desktop'),
    c = device('tablet');
  a.write('私有草稿');
  await a.run();
  assert.equal(commands.length, 0);
  await a.run('enable');
  assert.equal(records.size, 1);
  assert.equal(JSON.stringify(commands).includes('never persist'), false);
  b.write('其他草稿');
  await b.run();
  assert.equal(b.state().status, 'merge');
  assert.equal(records.size, 1);
  await c.run();
  assert.equal(c.first().draft, '私有草稿');
  await b.run('enable');
  assert.equal(records.size, 2);
  await a.run();
  assert.equal(a.archive.list().chats.length, 2);
});
test('same chat concurrent edits fork only once, preserving both drafts', async () => {
  const { device, records } = shelf();
  const a = device('a'),
    b = device('b');
  a.write('初稿');
  await a.run('enable');
  await b.run();
  a.write('课堂');
  b.write('图书馆');
  await a.run();
  await b.run();
  await b.run();
  await a.run();
  assert.equal(records.size, 2);
  for (const d of [a, b])
    assert.deepEqual(
      d.archive
        .list()
        .chats.map((c) => c.draft)
        .sort(),
      ['图书馆', '课堂'],
    );
});
test('a remote deletion wins over old offline edits, and offline removals survive reload', async () => {
  const { device, records, flags } = shelf();
  const a = device('a'),
    b = device('b');
  a.write('一段');
  await a.run('enable');
  await b.run();
  b.write('离线旧稿');
  a.erase(a.first());
  await a.run();
  await b.run();
  assert.equal(records.size, 0);
  assert.equal(b.first(), undefined);
  b.write('另一段');
  await b.run();
  b.erase(b.first());
  flags.offline = true;
  await b.run();
  b.service.stop();
  assert.equal(records.size, 1);
  flags.offline = false;
  await device('b').run();
  assert.equal(records.size, 0);
});
test('clear and opt-out revoke even unsent edits from a stale device', async () => {
  const { device, records } = shelf();
  const a = device('a'),
    b = device('b');
  a.write('原稿');
  await a.run('enable');
  await b.run();
  b.write('未发', empty('free'));
  a.erase('all');
  await a.run();
  await b.run();
  assert.equal(records.size, 0);
  assert.equal(b.first(), undefined);
  a.write('保留本机');
  await a.run();
  await b.run();
  await a.run('disable');
  await b.run();
  assert.equal(a.first().draft, '保留本机');
  assert.equal(b.first(), undefined);
  assert.equal(b.state().enabled, false);
  assert.equal(records.size, 0);
});
test('dropped write receipt is idempotent, missing browser keys are restored', async () => {
  const { device, records, flags } = shelf();
  const a = device('a');
  await a.run('enable');
  a.write('保存');
  flags.loseResponse = true;
  await a.run();
  assert.equal(a.state().status, 'failed');
  await a.run();
  assert.equal(a.state().status, 'synced');
  assert.equal(records.size, 1);
  localStorage.removeItem(a.archive.prefix + a.first().id);
  await a.run();
  assert.equal(a.first().draft, '保存');
});
test('a response arriving after sign out cannot repopulate browser storage', async () => {
  const { device } = shelf();
  const a = device('a'),
    b = device('b');
  a.write('只给原账号');
  await a.run('enable');
  const pending = b.run();
  b.service.stop();
  await pending;
  assert.equal(b.first(), undefined);
  assert.equal(b.state(), undefined);
});
