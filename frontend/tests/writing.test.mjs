import test from 'node:test';
import assert from 'node:assert/strict';
import { insertSymbol, writingCue } from '../src/writing.ts';

test('快捷符号作用于光标或选区，达到长度上限不截断已有内容', () => {
  assert.deepEqual(insertSymbol('23', 1, 1, '*'), { value: '2*3', caret: 2 });
  assert.deepEqual(insertSymbol('2+4', 1, 2, '/'), { value: '2/4', caret: 2 });
  assert.deepEqual(insertSymbol('', 0, 0, 'det(A) = '), { value: 'det(A) = ', caret: 9 });
  assert.equal(insertSymbol('1'.repeat(800), 0, 0, 'A'), null);
});
test('首行示例区分题型，不代填本题数值', () => {
  assert.match(writingCue('det', 'det(A)', 0), /det\(A\)/);
  assert.match(writingCue('row', 'A', 0), /R2/);
  assert.match(writingCue('assumption', '', 1), /判断/);
  assert.doesNotMatch(writingCue('course', 'B', 0), /det\(A\)/);
});
