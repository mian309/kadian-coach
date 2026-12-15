import assert from 'node:assert/strict';
import test from 'node:test';
import {
  completion,
  restorePaper,
  saveQueue,
  clockLabel,
  plainAnswer,
  incompleteSections,
} from '../src/assessment.ts';

const q = {
  kind: 'work',
  parts: [
    { kind: 'number', label: '秩' },
    { kind: 'basis', label: '基', shape: [2, 1] },
  ],
};
const a = { cells: [['1'], ['1', '-1']], work: '先消元' };
const first = { answers: { 0: a }, position: 0, flags: [0] };
const draft = { ...first, questions: [q], version: 2, report: null };

test('答题卡区分没答、只写过程、缺格和齐全，证明必须有文字', () => {
  assert.equal(completion(q, undefined), 'blank');
  assert.equal(completion(q, { cells: [], work: '计算中' }), 'partial');
  assert.equal(completion(q, { cells: [['1'], ['1', ' ']], work: '' }), 'partial');
  assert.equal(completion(q, a), 'done');
  assert.equal(completion({ kind: 'proof', parts: [] }, a), 'done');
  assert.equal(completion({ kind: 'proof', parts: [] }, { work: '  ', cells: [] }), 'blank');
  assert.deepEqual(incompleteSections([q, q, q], { 0: a, 2: { work: '试试', cells: [] } }), [1, 2]);
  assert.equal(plainAnswer(q.parts[1], a.cells[1]), '[[1], [-1]]');
});
test('倒计时对齐服务端，超时练习不自动判零', () => {
  assert.equal(clockLabel(7200), '02:00:00');
  assert.equal(clockLabel(65), '01:05');
  assert.equal(clockLabel(-3), '00:03');
});
test('仅在同版本恢复同一份答卷，已交或异常缓存不能替代服务器', () => {
  const data = { ...first, answers: {} };
  assert.deepEqual(restorePaper(draft, { version: 2, data }).data, data);
  assert.deepEqual(restorePaper(draft, { version: 1, data }).data, first);
  assert.ok(restorePaper(draft, { version: 1, data }).stale);
  assert.ok(!restorePaper(draft, { version: 1, data: first }).stale);
  assert.equal(restorePaper(draft, { version: 2, data: { ...first, position: 5 } }).restored, false);
  assert.equal(
    restorePaper(draft, { version: 2, data: { ...first, answers: { 0: { cells: [['1'], 42], work: '' } } } })
      .restored,
    false,
  );
  assert.ok(!restorePaper({ ...draft, report: {} }, { version: 2, data }).restored);
});
test('保存中的连续输入不会被旧请求覆盖，交卷串行且仅执行一次', async () => {
  const requests = [],
    resolve = [];
  const queue = saveQueue(
    1,
    first,
    async (data, version, submit) => {
      requests.push([data.answers[0].work, version, submit]);
      await new Promise((done) => resolve.push(done));
      return { ...data, version: version + 1, report: submit ? {} : null };
    },
    () => {},
  );
  queue.edit(first);
  const saving = queue.flush(false);
  const newer = { ...first, answers: { 0: { ...a, work: '再代回' } } };
  queue.edit(newer);
  const submitting = queue.flush(true);
  const double = queue.flush(true);
  assert.equal(requests.length, 1);
  resolve.shift()();
  await saving;
  await new Promise((done) => setImmediate(done));
  assert.deepEqual(requests, [
    ['先消元', 1, false],
    ['再代回', 2, true],
  ]);
  resolve.shift()();
  await Promise.all([submitting, double]);
  assert.equal(queue.dirty(), false);
  assert.equal(requests.length, 2);
});
test('断网后只保留未保存草稿，不消耗版本号，重试成功才清理', async () => {
  let attempts = 0,
    backup;
  const queue = saveQueue(
    2,
    first,
    async (data, version) => {
      assert.equal(version, 2);
      if (++attempts === 1) throw Error('offline');
      return { ...data, version: 3, report: null };
    },
    (snapshot) => {
      backup = snapshot;
    },
  );
  queue.edit(first);
  await assert.rejects(queue.flush(false), /offline/);
  assert.ok(queue.dirty());
  assert.deepEqual(backup, { version: 2, data: first });
  await queue.flush(false);
  assert.equal(backup, undefined);
  assert.equal(queue.dirty(), false);
});

test('另一页交卷后保留本页未同步的不同作答，只允许查看副本', () => {
  const other = { ...first, answers: { 0: { ...a, work: '尚未提交的另一种方法' } } };
  const state = restorePaper({ ...draft, report: {}, version: 3 }, { version: 2, data: other });
  assert.equal(state.restored, false);
  assert.equal(state.stale, undefined);
  assert.deepEqual(state.archived, other);
  assert.deepEqual(state.data, first);
  const reordered = { ...first, answers: { 0: { work: a.work, cells: a.cells } }, flags: [] };
  assert.equal(restorePaper({ ...draft, report: {} }, { version: 1, data: reordered }).archived, undefined);
  assert.equal(
    restorePaper({ ...draft, report: {} }, { version: 1, data: { ...first, answers: {} } }).archived,
    undefined,
  );
});
test('未清理的空答案和标记顺序不导致误报冲突', () => {
  const remote = { ...draft, questions: [q, q], flags: [0, 1] };
  const backup = {
    ...first,
    answers: { 0: { work: a.work, cells: a.cells }, 1: { work: ' ', cells: [] } },
    flags: [1, 0],
  };
  assert.equal(restorePaper(remote, { version: 1, data: backup }).stale, undefined);
});
