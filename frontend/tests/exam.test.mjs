import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dayOffset, daysBetween, todayQueue } from '../src/exam.ts';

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
});
