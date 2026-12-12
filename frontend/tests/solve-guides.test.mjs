import test from 'node:test';
import assert from 'node:assert/strict';
import katex from 'katex';
import { guides } from '../src/solveGuides.ts';
import { revisionChecks, formatCheck } from '../src/revisionChecks.ts';
import { examples } from '../src/parallelExamples.ts';
import { numberText, starter, resultLine, planInsertion, issueIndex } from '../src/guideSteps.ts';

test('each topic has a distinct question and check for revision, with a neutral fallback for uncertain input',()=>{
  const prompts = Object.values(revisionChecks);
  assert.equal(prompts.length,17);
  assert.equal(new Set(prompts.flat()).size,34);
  for (const [question,method] of [...prompts,formatCheck]) {
    assert.match(question,/？$/);
    assert.ok(method.length>=30);
  }
  assert.doesNotMatch(formatCheck.join(''),/答错|错误/);
});

test('every problem has its own method, checkpoint and independent check', () => {
  assert.equal(Object.keys(guides).length, 72);
  const unique = new Set();
  for (const [id, g] of Object.entries(guides)) {
    for (const text of [g.read, g.next, g.check]) {
      assert.ok(text.length >= 10, id + ' ' + text);
      assert.ok(!unique.has(text), '重复提示 ' + text);
      unique.add(text);
    }
    assert.ok(starter(g.expr, '1'), id);
    if (Array.isArray(g.shape)) {
      const [rows, cols] = g.shape;
      assert.ok(rows > 0 && rows <= 4 && (cols === null || (cols > 0 && cols <= 4)), id);
    }
  }
});

test('worked examples ask a question before revealing a renderable mathematical explanation', () => {
  assert.equal(Object.keys(examples).length, 40);
  for (const [topic, item] of Object.entries(examples)) {
    assert.ok(item.prompt && item.bridge && item.explain, topic);
    assert.equal(new Set(item.choices).size, 2);
    assert.ok([0, 1].includes(item.answer));
    for (const value of [item.given, item.work]) {
      katex.renderToString(value, { throwOnError: true, strict: 'error' });
    }
  }
});

test('entry fields preserve exact rationals and reject invalid input before touching the draft', () => {
  assert.equal(numberText(' −０３ ／ ０４ '), '-3/4');
  assert.equal(numberText(' -0 '), '0');
  assert.equal(numberText(' +2 '), '2');
  for (const value of ['', '1/0', '3/00', '22 3', '1+2', '1/2/3', '100000001', '1/100000001', '1.2', '-']) {
    assert.equal(numberText(value), null, value);
  }
  assert.equal(starter('row', '2'), 'R2 <- R2 - 2*R1');
  for (const value of ['-2', '0', '2/3']) assert.equal(starter('row', value), null);
  assert.equal(starter('given', ''), 'A.T = A');
  assert.equal(starter('8-2*3', '1/2'), '8-2*3 = 1/2');
  assert.equal(starter('2*4', ''), null);
});

test('result builders respect matrix orientation, unknown basis size and assumption privacy', () => {
  assert.equal(resultLine('x', [2,1], ['-1','3/4']), 'x = [[-1],[3/4]]');
  assert.equal(resultLine('r', [1,2], ['1','2']), 'r = [[1,2]]');
  assert.equal(resultLine('A*B', [1,1], ['6']), 'A*B = [[6]]');
  assert.equal(resultLine('A', [2,2], ['1','2','3','']), null);
  assert.equal(resultLine('B', [2,null], ['1','0','0','1'], 2), 'B = [[1,0],[0,1]]');
  assert.equal(resultLine('B', [2,null], ['1','0']), null);
  assert.equal(resultLine('B', [2,null], ['1','0','0','1','3','2'], 3), null);
  assert.equal(resultLine('d', 'number', ['-1/3']), 'd = -1/3');
  assert.equal(resultLine('hidden', 'statement', [' 自己的判断 ']), '自己的判断');
  assert.equal(resultLine('hidden', 'statement', ['']), null);
});

test('keep draft order, reject duplicates and stop at thirty steps', () => {
  assert.deepEqual(planInsertion(['',''], 'x = 1'), {index:0, steps:['x = 1','']});
  assert.deepEqual(planInsertion(['','a','','b',''], 'c'), {index:4, steps:['','a','','b','c']});
  assert.deepEqual(planInsertion(['a'], 'b'), {index:1, steps:['a','b']});
  assert.deepEqual(planInsertion(['x = 1', ''], 'x=1'), {index:0, error:'duplicate'});
  assert.deepEqual(planInsertion(Array(30).fill('a'), 'c'), {index:29, error:'full'});
  assert.equal(issueIndex({first_issue:0}, false), 0);
  assert.equal(issueIndex({first_issue:0}, true), null);
  assert.equal(issueIndex(null, false), null);
});
