import assert from 'node:assert/strict';
import { test } from 'node:test';
import { inkArithmetic } from '../src/inkArithmetic.ts';

const line = (...points) => ({ erase: false, points: points.map(([x, y]) => ({ x, y })) });
const one = (x) => line([x, 65], [x + 30, 40], [x + 30, 144]);
const plus = [line([125, 92], [194, 93]), line([160, 62], [160, 128])];
const example = [one(50), ...plus, one(245)];
test('simple isolated arithmetic can be verified without uploading ink', () => {
  assert.equal(inkArithmetic(example), '1+1');
  assert.equal(inkArithmetic([one(45), plus[0], one(245)]), '1-1');
  const two = line([20, 63], [29, 46], [52, 39], [72, 51], [74, 70], [21, 140], [84, 140]);
  assert.equal(inkArithmetic([two, ...plus, one(233)]), '2+1');
  assert.equal(
    inkArithmetic([two, line([125, 84], [195, 86]), line([124, 100], [193, 99]), one(225)]),
    '2=1',
  );
});
test('scale, drawing direction and stroke order do not change the suggestion', () => {
  const lines = example.map(({ points }) => ({
    points: points.map((p) => ({ x: p.x * 1.5 + 82, y: p.y * 1.5 + 32 })).reverse(),
    erase: false,
  }));
  assert.equal(inkArithmetic(lines.reverse()), '1+1');
});
test('erasures, extra dots, tall scripts, off-center fractions and ambiguous symbols fall through to OCR', () => {
  for (const strokes of [
    [...example, { ...plus[0], erase: true }],
    [...example, line([111, 137], [111.1, 137.1])],
    [...example, line([330, 4], [337, 0], [337, 37])],
    [one(34), line([22, 152], [170, 151]), line([80, 180], [80, 255])],
    [one(45), ...plus, line([240, 40], [288, 90], [216, 136])],
    [one(45), one(100), one(160)],
    [],
    example.slice(0, 2),
  ])
    assert.equal(inkArithmetic(strokes), undefined);
});
test('open 4 needs the diagonal, the ledge and a vertical stroke', () => {
  const arm = line([55, 40], [10, 105], [78, 105]),
    leg = line([57, 47], [58, 142]);
  assert.equal(inkArithmetic([arm, leg, ...plus, one(245)]), '4+1');
  assert.equal(inkArithmetic([leg, one(245), ...plus, arm]), '4+1');
  assert.equal(inkArithmetic([line([10, 40], [10, 105], [78, 105]), leg, ...plus, one(245)]), undefined);
});
test('a single centered fraction can stay on device, including reversed strokes', () => {
  const top = one(30),
    bar = line([108, 163], [0, 162]);
  const bottom = line([20, 208], [29, 191], [52, 184], [72, 196], [74, 215], [21, 285], [84, 285]);
  assert.equal(inkArithmetic([bar, bottom, top]), '\\frac{1}{2}');
  assert.equal(
    inkArithmetic([top, bar, bottom].map((s) => ({ ...s, points: s.points.reverse() }))),
    '\\frac{1}{2}',
  );
  assert.equal(inkArithmetic([top, line([0, 164], [107, 187]), bottom]), undefined);
  assert.equal(inkArithmetic([top, line([0, 137], [104, 137]), bottom]), undefined);
  assert.equal(inkArithmetic([top, bar, { ...bottom, erase: true }]), undefined);
});
