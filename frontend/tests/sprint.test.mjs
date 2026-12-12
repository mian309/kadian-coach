import test from 'node:test';
import assert from 'node:assert/strict';
import { sprintWeek, validPreview } from '../src/sprint.ts';

const fields = { daily_minutes: 30, scope: ['determinant', 'matrix-product'], exam_date: '2027-01-01' };
const today = '2026-12-30';
const preview = () => ({
  today, version: 7,
  options: ['balanced', 'focus', 'full'].map(id => ({
    id, scope: fields.scope.slice(0, id === 'full' ? 2 : 1), minutes: 40,
    days: [
      { date: today, spent: 10, reserved: 8, minutes: 20 },
      { date: '2026-12-31', spent: 0, reserved: 0, minutes: 20 },
      { date: '2027-01-01', spent: 0, reserved: 0, minutes: 0 }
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
