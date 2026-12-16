import { test } from 'node:test';
import assert from 'node:assert/strict';

const tools=()=>import('../src/coachTools.ts');

test('replacing one selected glyph preserves every other character and step',async()=>{
  const {patchSelection} = await tools();
  const value='det(A)=2*4+3*1';
  assert.equal(patchSelection(value,10,11,'−'), 'det(A)=2*4−3*1');
  assert.equal(patchSelection('x_{12}',3,5,'21'),'x_{21}');
  assert.equal(patchSelection(value,9,9,'-'),null);
  assert.equal(patchSelection(value,0,20,'-'),null);
  assert.equal(patchSelection(value,0,2,'a\nb'),null);
  assert.equal(patchSelection('x'.repeat(800),0,1,'yy'),null);
});

test('OCR commands are selectable as one unit and keep offsets',async()=>{
  const {symbolSpans}=await tools();
  const formula=String.raw`\frac{a_{12}}{0}`;
  const symbols=symbolSpans(formula);
  assert.equal(symbols[0].text,'\\frac');
  assert.equal(symbols.map(s=>formula.slice(s.start,s.end)).join(''),formula);
  assert.ok(symbols.some(s=>s.text==='2'));
});

test('blank evidence is not presented as zero accuracy',async()=>{
  const {fraction}=await tools();
  assert.equal(fraction(0,0),'暂无记录');
  assert.equal(fraction(0,3),'0 / 3');
});

test('recommendation opt-out follows only the same learner and service',async()=>{
  const {preferenceKey}=await tools();
  assert.notEqual(preferenceKey('a','web'),preferenceKey('b','web'));
  assert.notEqual(preferenceKey('a','web'),preferenceKey('a','lan'));
});
