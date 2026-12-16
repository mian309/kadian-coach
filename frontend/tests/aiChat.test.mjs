import { test } from 'node:test';
import assert from 'node:assert/strict';

const code = () => import('../src/aiChat.ts');
const task = { id: 'det-01', prompt: '计算', title: '行列式', latex: 'A', sample_steps: ['不传'] };
const turns = Array.from({ length: 6 }, (_, i) => ({
  question: '第' + i + '问',
  answer: '第' + i + '答',
  hidden: 'local only',
}));

test('free chat and an unconfirmed scan never carry steps', async () => {
  const { exerciseTopic, makeRequest } = await code();
  const t = exerciseTopic(task, ['抄写错误'], true, 4);
  assert.deepEqual(t.steps, []);
  assert.equal(makeRequest('free', t, [], ' 为什么 ').context, undefined);
  assert.deepEqual(makeRequest('problem', t, [], '演示').context, { exercise_id: 'det-01', steps: [] });
  assert.equal(JSON.stringify(makeRequest('steps', t, [], '演示')).includes('抄写错误'), false);
});

test('changed current draft is sent in order, history consists of four plain pairs', async () => {
  const { exerciseTopic, makeRequest } = await code();
  const t = exerciseTopic(task, [' 第一步 ', ' ', '第二步'], false, 1);
  const v = makeRequest('steps', t, turns, '怎么做');
  assert.deepEqual(v.context, { exercise_id: 'det-01', steps: ['第一步', '第二步'] });
  assert.equal(v.history.length, 4);
  assert.deepEqual(v.history[0], { question: '第2问', answer: '第2答' });
  assert.ok(!JSON.stringify(v).includes('不传'));
  assert.equal(makeRequest('problem', t, [], '演示').context.steps.length, 0);
  assert.notEqual(t.key, exerciseTopic(task, [], false, 2).key);
});

test('paper context only contains selected question and non-empty cells or work', async () => {
  const { paperTopic, makeRequest } = await code();
  const q = {
    title: '矩阵题',
    parts: [{ label: 'A', kind: 'matrix', shape: [2, 2] }],
    prompt: '题目',
    latex: 'A',
  };
  const t = paperTopic('abc', 2, q, { cells: [['1', '', '2', '3']], work: '先消元' });
  const s = makeRequest('steps', t, [], '然后呢').context;
  assert.equal(s.attempt_id, 'abc');
  assert.equal(s.index, 2);
  assert.equal(s.steps.length, 2);
  assert.match(s.steps[0], /1.*□.*2.*3/);
  assert.equal(s.steps[1], '先消元');
  assert.deepEqual(paperTopic('id', 1, q, undefined).steps, []);
});

test('formulas are delimited and arbitrary markup stays ordinary text', async () => {
  const { tokens } = await code();
  assert.deepEqual(tokens(String.raw`先看 \(x+1\)，再看 \[A^2\]`), [
    { type: 'text', value: '先看 ' },
    { type: 'inline', value: 'x+1' },
    { type: 'text', value: '，再看 ' },
    { type: 'block', value: 'A^2' },
  ]);
  assert.deepEqual(tokens('<i>输入</i>'), [{ type: 'text', value: '<i>输入</i>' }]);
  assert.equal(tokens('$x$ 和 **结论**')[2].type, 'bold');
  assert.equal(tokens('\\(' + 'a'.repeat(601) + '\\)')[0].type, 'text');
});
test('OCR question display preserves source, typesets standalone math and leaves ordinary text alone', async () => {
  const { questionLines, chatSnippet } = await code();
  const formula = '\\begin{pmatrix}\\frac{1}{2}&0\\\\0&\\frac{3}{4}\\end{pmatrix}';
  const original = '求行列式\n' + formula + '\n\\(x^2\\)';
  const lines = questionLines(original);
  assert.equal(lines.map((t) => t.text).join('\n'), original);
  assert.deepEqual(
    lines.map((t) => t.formula),
    ['', formula, 'x^2'],
  );
  for (const input of [
    'x+y',
    '<b>\\frac{1}{2}</b>',
    '什么是\\det？',
    '\\frac' + 'a'.repeat(801),
    '普通文本',
  ])
    assert.equal(questionLines(input)[0].formula, '');
  assert.equal(chatSnippet('求行列式\n' + formula), '求行列式 〔矩阵〕');
  assert.equal(chatSnippet('答案是 \\(0.375\\)。'), '答案是 0.375。');
});
