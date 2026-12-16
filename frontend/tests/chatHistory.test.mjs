import assert from 'node:assert/strict';
import { test, beforeEach } from 'node:test';
import { ChatArchive, empty, snapshot } from '../src/chatHistory.ts';
import { exerciseTopic, makeRequest, paperTopic } from '../src/aiChat.ts';
import { StudyDrafts } from '../src/studyDrafts.ts';

function storage() {
  const map = new Map();
  return {
    get length() {
      return map.size;
    },
    key: (i) => [...map.keys()][i],
    getItem: (key) => map.get(key) ?? null,
    setItem: (key, value) => map.set(key, value),
    removeItem: (key) => map.delete(key),
  };
}
const store = (user = 'alice', service = 'a') => new ChatArchive(new StudyDrafts(user, service).chatPrefix);
const task = exerciseTopic(
  { id: 'det-01', title: '行列式', prompt: '算', latex: 'A' },
  ['first step'],
  false,
  1,
  'secret-id',
);
const one = () => ({ ...empty('free'), draft: '继续讲讲', turns: [{ question: '秩', answer: '例子' }] });
beforeEach(() => {
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: storage() });
  Object.defineProperty(globalThis, 'sessionStorage', { configurable: true, value: storage() });
  globalThis.window = { localStorage, sessionStorage };
});
test('reload restores unsent input and turns without reusing consent or failure state', () => {
  const saved = store().save({ ...one(), approved: 'yes', error: 'failed' });
  const restored = store().resume();
  assert.equal(restored.id, saved.id);
  assert.deepEqual(makeRequest('free', undefined, restored.turns, restored.draft).history, [
    { question: '秩', answer: '例子' },
  ]);
  assert.equal(restored.draft, '继续讲讲');
  assert.equal(restored.approved, undefined);
  assert.equal(restored.error, undefined);
  assert.equal(store('bob').resume(), undefined);
  assert.equal(store('alice', 'b').resume(), undefined);
  assert.ok(store('').save(one()).warning);
});
test('history never contains raw upload keys, unconfirmed OCR, or unapproved exercise work', () => {
  const question = store().save({ ...one(), mode: 'problem', topic: snapshot('problem', task, true) });
  const draft = store().save({ ...one(), mode: 'steps', topic: snapshot('steps', task) });
  const pending = store().save({
    ...one(),
    mode: 'steps',
    topic: snapshot('steps', { ...task, unconfirmed: true }, true),
  });
  for (const t of [draft, pending, question]) assert.deepEqual(t.topic.steps, []);
  const confirmed = store().save({ ...one(), mode: 'steps', topic: snapshot('steps', task, true) });
  assert.deepEqual(store().resume().topic.steps, task.steps);
  const raw = localStorage.getItem(store().prefix + confirmed.id);
  assert.ok(!raw.includes('secret-id'));
});
test('paper history includes only the chosen question and confirmed work', () => {
  const topic = paperTopic(
    'a'.repeat(32),
    1,
    { title: '计算', latex: 'x', prompt: '求值', parts: [{ label: 'A', answer: 'secret' }] },
    { cells: [['1']], work: 'x=1' },
  );
  store().save({ ...one(), mode: 'steps', topic: snapshot('steps', topic, true) });
  const recovered = store().resume();
  assert.ok(!JSON.stringify(recovered).includes('secret'));
  assert.deepEqual(recovered.topic.steps, ['A = 1', 'x=1']);
  assert.deepEqual(recovered.topic.ref, topic.ref);
});
test('a stale tab cannot overwrite a revision or revive a removed record', () => {
  const chat = store().save(one());
  const next = store().save({ ...chat, draft: '另一个页面' });
  assert.ok(store().save(chat).warning);
  assert.equal(store().remove(chat), false);
  assert.equal(store().resume().draft, next.draft);
  assert.equal(store().remove(next), true);
  assert.ok(store().save(next, false).warning);
  assert.equal(store().list().chats.length, 0);
});
test('focus, clear and logout are isolated per account and leave unrelated data alone', () => {
  const a = store(),
    b = store('bob');
  const first = a.save(one());
  a.save(one());
  b.save(one());
  a.focus(first.id);
  assert.equal(a.resume().id, first.id);
  a.focus('');
  assert.equal(a.resume(), undefined);
  const drafts = new StudyDrafts('alice', 'a');
  drafts.write('independent:test', '123');
  a.remove('all');
  assert.equal(a.list().chats.length, 0);
  assert.equal(drafts.read('independent:test'), '123');
  a.save(one());
  drafts.clean(true);
  assert.equal(a.list().chats.length, 0);
  assert.equal(b.list().chats.length, 1);
});
test('limits history, discards expired and corrupt entries, surfaces full storage', () => {
  const book = store();
  for (let i = 0; i < 32; i++) book.save(one());
  assert.equal(book.list().chats.length, 30);
  const key = book.prefix + book.resume().id;
  const raw = JSON.parse(localStorage.getItem(key));
  localStorage.setItem(key, JSON.stringify({ ...raw, until: Date.now() - 10 }));
  localStorage.setItem(book.prefix + 'broken', '{');
  assert.equal(book.list().chats.length, 29);
  assert.equal(book.resume(), undefined);
  localStorage.setItem = () => {
    throw Error('quota');
  };
  const failed = book.save(one());
  assert.ok(failed.warning);
  assert.equal(failed.draft, '继续讲讲');
});
test('clearing an unsent draft removes it without leaving empty rows behind', () => {
  const a = store();
  const first = a.save({ ...empty('free'), draft: 'x' });
  assert.ok(first.modified);
  assert.equal(a.save({ ...first, draft: ' ' }).modified, 0);
  assert.equal(a.list().chats.length, 0);
});
