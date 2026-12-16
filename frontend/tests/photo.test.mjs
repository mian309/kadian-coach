import test from 'node:test';
import assert from 'node:assert/strict';
import { photoSize, cropBounds, editedPreview } from '../src/photo.ts';

test('keep ordinary originals including a 12 MP photo, reduce large or heavy ones in display orientation', () => {
  assert.equal(photoSize(4032, 3024, 5e6), null);
  assert.equal(photoSize(900, 600, 25840), null);
  assert.deepEqual(photoSize(6048, 8064, 9e6), [2304, 3072]);
  assert.deepEqual(photoSize(5000, 4000, 12e6), [3072, 2458]);
  assert.deepEqual(photoSize(2048, 2048, 11e6), [2048, 2048]);
  assert.equal(photoSize(4000, 4000, 10 * 1024 * 1024), null);
});
test('avoid excessive canvas sizes and sliver uploads', () => {
  for (const [w, h] of [
    [0, 30],
    [30, 1],
    [12000, 9000],
    [30, 32000],
  ]) {
    assert.throws(() => photoSize(w, h, 1e6), /裁剪/);
  }
});
test('crop uses both endpoints in any direction and ignores accidental taps', () => {
  assert.deepEqual(cropBounds({ x: 0.85, y: 0.95 }, { x: 0.1, y: 0.2 }), [0.1, 0.2, 0.85, 0.95]);
  assert.equal(cropBounds({ x: 0.1, y: 0.2 }, { x: 0.11, y: 0.9 }), null);
  assert.equal(cropBounds({ x: 0.1, y: 0.2 }, { x: 0.9, y: 0.21 }), null);
});
test('re-reading must guard student corrections even after a blank OCR result', () => {
  assert.equal(editedPreview('', ''), false);
  assert.equal(editedPreview('x', 'x'), false);
  assert.equal(editedPreview('x', ''), true);
  assert.equal(editedPreview('x−1', 'x+1'), true);
});
