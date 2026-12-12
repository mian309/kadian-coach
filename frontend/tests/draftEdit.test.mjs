import test from 'node:test';
import assert from 'node:assert/strict';
import { StudyDrafts } from '../src/studyDrafts.ts';
import { DraftEdit } from '../src/draftEdit.ts';

function twoEditors(key) {
  const data = new Map();
  globalThis.localStorage = {
    setItem:(k,v)=>data.set(k,v), getItem:k=>data.get(k)??null, removeItem:k=>data.delete(k)
  };
  const store = new StudyDrafts('same-owner','service');
  return [new DraftEdit(store,key),new DraftEdit(store,key),()=>store.read(key),data];
}

test('a late submission and stale edits preserve the newer derivation in another tab',()=>{
  const [a,b,read]=twoEditors('work:det-01');
  assert.equal(a.save({steps:['1']}),'saved');
  const old=b.open();
  const changed={steps:['11']};
  b.save(changed);
  assert.equal(a.changed(),true);
  assert.equal(a.save(undefined),'conflict');
  assert.equal(a.save(old),'conflict');
  assert.deepEqual(read(),changed);
  assert.equal(a.save(old,true),'saved');
  assert.equal(b.save(undefined),'conflict');
  assert.deepEqual(read(),old);
});

test('refresh and opening a draft do not extend its lifetime or resurrect a cleared answer',()=>{
  const [a,b,read,data]=twoEditors('independent:1');
  const clock=Date.now;
  try {
    a.save('3/4');
    const stamp=[...data.values()][0];
    Date.now=()=>clock()+86400000;
    assert.equal(b.open(),'3/4');
    assert.equal(b.save('3/4'),'saved');
    assert.equal([...data.values()][0],stamp);
    assert.equal(a.save(undefined),'saved');
    assert.equal(b.save('2/4'),'conflict');
    assert.equal(read(),undefined);
  } finally {Date.now=clock;}
});

test('storage failures are reported, and a successful retry can still be cleared',()=>{
  const [editor,,read]=twoEditors('revision:s');
  const write=localStorage.setItem;
  localStorage.setItem=()=>{throw Error('quota');};
  assert.equal(editor.save('new'),'unavailable');
  localStorage.setItem=write;
  assert.equal(editor.save('new'),'saved');
  localStorage.removeItem=()=>{throw Error('blocked');};
  assert.equal(editor.save(undefined),'unavailable');
  assert.equal(read(),'new');
});
