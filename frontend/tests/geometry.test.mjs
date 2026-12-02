import test from 'node:test';
import assert from 'node:assert/strict';
import { det2, rank2, multiply2, transform2, areaKind } from '../src/geometry.ts';

test('zero, singular, reflected and nonsingular matrices retain correct rank',()=>{
  assert.equal(rank2([0,0,0,0]),0);
  assert.equal(rank2([1,2,1,2]),1);
  assert.equal(rank2([-1,0,0,1]),2);
  assert.equal(det2([-1,0,0,1]),-1);
});
test('composition follows the rightmost transformation first',()=>{
  const rotation=[0,-1,1,0],stretch=[2,0,0,1],v=[1,1];
  assert.deepEqual(transform2(multiply2(rotation,stretch),v),[-1,2]);
  assert.deepEqual(transform2(multiply2(stretch,rotation),v),[-2,1]);
  assert.deepEqual(transform2(multiply2(rotation,stretch),v),transform2(rotation,transform2(stretch,v)));
});
test('area prediction uses absolute determinant and handles collapse',()=>{
  assert.equal(areaKind([-1,0,0,1]),'same');
  assert.equal(areaKind([0.5,0,0,1]),'smaller');
  assert.equal(areaKind([2,0,0,1]),'larger');
  assert.equal(areaKind([1,2,1,2]),'zero');
});
