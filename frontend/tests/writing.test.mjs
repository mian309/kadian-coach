import test from 'node:test';
import assert from 'node:assert/strict';
import { insertSymbol, writingCue, editFormula, hasBlankSlot } from '../src/writing.ts';

test('保留补写草稿，区分空白占位与明确表示未知的问号', () => {
  for (const text of ['x_{}', 'x^{ }', '\\hat{}', '\\frac{x}{}', '\\frac{\\sqrt{a}}{}', '\\frac{x}{\\sqrt{}}']) {
    assert.equal(hasBlankSlot(text), true, text);
  }
  for (const text of ['\\frac{?}{y}', 'x_{1}^{2}', '\\sqrt{x}', '\\hat{\\theta}', 'A={}']) {
    assert.equal(hasBlankSlot(text), false, text);
  }
});

test('选区加帽和根号，空选区光标落在花括号内', () => {
  assert.deepEqual(editFormula('\\theta=0', 0, 6, '\\hat'), { value: '\\hat{\\theta}=0', caret: 12 });
  assert.deepEqual(editFormula('x=', 2, 2, '\\sqrt'), { value: 'x=\\sqrt{}', caret: 8 });
  assert.deepEqual(editFormula('q+1', 0, 1, '\\frac'), { value: '\\frac{q}{}+1', caret: 9 });
  assert.deepEqual(editFormula('', 0, 0, '\\frac'), { value: '\\frac{}{}', caret: 6 });
  assert.deepEqual(editFormula('x_{}', 3, 3, '^'), { value: 'x_{^{}}', caret: 5 });
});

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
