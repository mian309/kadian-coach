import test from 'node:test';
import assert from 'node:assert/strict';
import { sprintSubmission, sprintWeek, validPreview } from '../src/sprint.ts';

const fields = { daily_minutes: 30, scope: ['determinant', 'matrix-product'], exam_date: '2027-01-01' };
const today = '2026-12-30';
const preview = () => ({
  today, version: 7,
  options: ['balanced', 'focus', 'full'].map(id => ({
    id, scope: fields.scope.slice(0, id === 'full' ? 2 : 1), minutes: 40, reason: '复习', chapters: 1, checks: 0, deferred: 0,
    topics:fields.scope.slice(0, id === 'full' ? 2 : 1).map(id=>({id,reason:'优先安排'})),
    remaining_topics:id==='full' ? [] : ['matrix-product'], gaps:[],
    days: [
      { tasks:[], date: today, spent: 10, reserved: 8, minutes: 20 },
      { tasks:[], date: '2026-12-31', spent: 0, reserved: 0, minutes: 20 },
      { tasks:[], date: '2027-01-01', spent: 0, reserved: 0, minutes: 0 }
    ]
  }))
});

test('sprint comparison cannot silently widen scope or replace a newer plan', () => {
  const p = preview();
  assert.ok(validPreview(p, fields, today, 7));
  assert.ok(!validPreview(p, fields, today, 8));
  assert.ok(!validPreview(p, fields, '2026-12-31', 7));
  assert.ok(!validPreview(p, { ...fields, scope: ['determinant'] }, today, 7));
  p.options[0].scope = [];
  assert.ok(!validPreview(p, fields, today, 7));
});

test('sprint comparison covers each date once and deducts completed time and reviews once', () => {
  for (const change of [
    option => option.days.splice(1, 1),
    option => { option.days[1].date = today; },
    option => { option.days[0].spent = 11; },
    option => { option.days[0].reserved = 21; },
    option => { option.minutes += 8; },
    option => { option.id = 'full'; }
  ]) {
    const p = preview();
    change(p.options[0]);
    assert.ok(!validPreview(p, fields, today, 7));
  }
  const p = preview();
  Object.assign(p.options[0].days[0], { spent: 45, reserved: 0, minutes: 0 });
  p.options[0].minutes = 20;
  assert.ok(validPreview(p, fields, today, 7), 'a lower budget cannot undo past work');
});

test('last sprint week fits a 31-day scope without omitting the deadline', () => {
  const days = Array.from({ length: 31 }, (_, index) => index);
  assert.deepEqual(sprintWeek(days, 30), { start: 28, entries: [28, 29, 30], previous: 21, next: 35 });
  assert.equal(sprintWeek(days, 6).next, 7);
  assert.equal(sprintWeek(days, 7).previous, 0);
});
test('confirmation binds the chosen strategy to the full comparison, including omitted topics',()=>{
  const p=preview(), choice=p.options[1];
  const key='a'.repeat(64), selected={...fields,scope:['determinant']};
  assert.deepEqual(sprintSubmission(fields,choice,key),{...selected,preview:{key,strategy:'focus',scope:fields.scope}});
  assert.deepEqual(sprintSubmission(fields,choice),selected);
  assert.ok(validPreview({...p,preview_key:key},fields,today,7));
  assert.ok(!validPreview({...p,preview_key:'invalid'},fields,today,7));
});
test('a partial comparison is rejected before rendering or selecting it',()=>{
  for (const change of [
    p=>p.options[0]=null,
    p=>p.options[0].scope=null,
    p=>p.options[0].topics[0].id='unrelated',
    p=>p.options[0].remaining_topics=['determinant'],
    p=>p.options[0].gaps=[{id:'determinant',needs:['missing']}],
    p=>p.options[0].days[0].tasks=null,
    p=>p.options[0].days[0].minutes='20',
  ]) {
    const p=preview();
    change(p);
    assert.equal(validPreview(p,fields,today,7),false);
  }
});
