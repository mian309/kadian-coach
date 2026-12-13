import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dayOffset, daysBetween, repairLabel, todayQueue } from '../src/exam.ts';

test('date-only arithmetic handles year boundaries and leap dates', () => {
  assert.equal(dayOffset('2026-12-31', 1), '2027-01-01');
  assert.equal(dayOffset('2028-02-28', 1), '2028-02-29');
  assert.equal(daysBetween('2026-12-03', '2026-12-10'), 7);
});

test('due retest has priority without exceeding daily minutes or skipping dependencies', () => {
  const data = { today: '2026-12-03', due: [{ id: 'due', concept_id: 'rank', minutes: 8 }], plan: { daily_minutes: 20, scope: ['rank'], expired: false, tasks: [
    { id: 'read', date: '2026-12-02', minutes: 5, done: false },
    { id: 'exercise', date: '2026-12-03', minutes: 10, done: false },
    { id: 'recall', date: '2026-12-03', minutes: 4, done: false },
  ] } };
  const result = todayQueue(data);
  assert.equal(result.minutes, 13);
  assert.equal(result.remaining, 2);
  assert.deepEqual(result.tasks.map(t => t.id), ['read']);
  assert.equal(result.due.length, 1);
});

test('future, completed, deferred and outside-scope retests do not enter today queue', () => {
  const result = todayQueue({ today: '2026-12-03', due: [{ concept_id: 'rank', minutes: 8 }], plan: { daily_minutes: 20, scope: ['determinant'], tasks: [
    { date: '2026-12-04', minutes: 10, done: false },
    { date: null, minutes: 5, done: false },
    { date: '2026-12-02', minutes: 5, done: true },
  ] } });
  assert.equal(result.tasks.length + result.due.length, 0);
});

test('a completed retest keeps its minutes reserved when the queue refreshes', () => {
  const result = todayQueue({ today:'2026-12-03', spent_today:8, due:[], plan:{daily_minutes:20,scope:['determinant'],tasks:[
    {id:'read',date:'2026-12-03',minutes:5,done:false},
    {id:'exercise',date:'2026-12-03',minutes:10,done:false},
  ]}});
  assert.equal(result.minutes, 5);
  assert.equal(result.remaining, 1);
  assert.equal(result.spent, 8);
});

test('expired plans still restrict due retests to their scope and remaining budget', () => {
  const result = todayQueue({ today:'2026-12-03', spent_today:8, due:[{concept_id:'rank',minutes:8},{concept_id:'rank',minutes:8},{concept_id:'determinant',minutes:8}], plan:{expired:true,daily_minutes:20,scope:['rank'],tasks:[]} });
  assert.equal(result.minutes, 8);
  assert.equal(result.due.length, 1);
  assert.equal(result.remaining, 1);
  assert.equal(result.overBudget.length, 1);
  assert.equal(result.outsideScope.length, 1);
});

const retest = (id, concept_id = 'rank') => ({
  id, concept_id, minutes: 8, action: { kind: 'variant', id: 'retry-' + id },
});

test('without a plan every due retest remains available, including those beyond the home preview', () => {
  const due = ['a', 'b', 'c', 'd'].map(id => retest(id));
  const queue = todayQueue({ today: '2026-12-03', plan: null, due });
  assert.deepEqual(queue.due, due);
  assert.equal(queue.minutes, 32);
  assert.deepEqual(queue.overBudget, []);
  assert.deepEqual(queue.outsideScope, []);
  assert.deepEqual(queue.repairs, []);
});

test('all retests are reachable once and optional reviews do not use today’s budget', () => {
  const due = [retest('a'), retest('b', 'determinant'), retest('c'), retest('d')];
  const plan = { scope: ['rank'], daily_minutes: 20, tasks: [
    { id: 'recall', date: '2026-12-03', minutes: 4, done: false },
  ] };
  const queue = todayQueue({ today: '2026-12-03', plan, spent_today: 8, due });
  assert.deepEqual(queue.due, [due[0]]);
  assert.deepEqual(queue.overBudget, due.slice(2));
  assert.deepEqual(queue.outsideScope, [due[1]]);
  assert.equal(queue.remaining, 2);
  assert.equal(queue.spent + queue.minutes, 20);
  assert.deepEqual(queue.tasks, plan.tasks);
});

test('resumable retests never reappear as repairs, even outside the budget', () => {
  const due = [retest('a'), retest('b'), retest('c', 'determinant')];
  const other = { kind: 'variant', action: { kind: 'variant', id: 'independent' } };
  const repairs = [...due.map(task => ({ kind: 'retest', action: { ...task.action } })), other];
  const plan = { scope: ['rank'], daily_minutes: 20, tasks: [], repairs };
  const queue = todayQueue({ today: '2026-12-03', plan, spent_today: 8, due });
  assert.deepEqual(queue.repairs, [other]);
  assert.equal(plan.repairs.length, 4);
});

test('a repair which opens the original exercise is not labelled as continuing the exhausted attempt', () => {
  for (const kind of ['revision', 'variant', 'retest']) {
    assert.equal(repairLabel({ kind, action: { kind: 'exercise', id: 'rank-01' } }), '重练原题');
  }
});
