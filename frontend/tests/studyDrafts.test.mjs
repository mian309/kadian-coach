import assert from 'node:assert/strict';
import test from 'node:test';
import {completed, configKey, resumeAnswers, StudyDrafts, syncedAnswers, workKey} from '../src/studyDrafts.ts';
import {todayRows} from '../src/study.ts';

const attempt = {version:2, answers:{a:{choice:0}}, questions:[{id:'a'},{id:'b'}]};
const answer = {choice:0,confidence:'guess'};
function storage() {
  const values = new Map();
  return {get length(){return values.size;}, key:i=>[...values.keys()][i],
    getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
}

test('half-filled items resume but do not inflate progress or count as complete',()=>{
  assert.equal(completed(attempt.answers.a),false);
  assert.equal(completed({confidence:'sure'}),false);
  assert.equal(completed(answer),true);
  assert.equal(resumeAnswers(attempt).index,0);
  assert.equal(resumeAnswers({...attempt,answers:{a:answer}}).index,1);
  assert.match(todayRows({plan:null,draft:attempt,due:[]},[],[])[0].detail,/0 \/ 2/);
});

test('reload restores pending choices for the same version, never overwrites a newer save',()=>{
  const backup={version:2,answers:{a:answer},index:1};
  assert.deepEqual(resumeAnswers(attempt,backup),{answers:backup.answers,index:1,stale:false});
  const fresh=resumeAnswers({...attempt,version:3},backup);
  assert.deepEqual(fresh.answers,attempt.answers);
  assert.equal(fresh.stale,true);
  assert.equal(resumeAnswers(attempt,{...backup, answers:{foreign:answer}}).stale,true);
  assert.equal(syncedAnswers({a:answer,b:answer},{b:answer,a:answer}),true);
  assert.equal(syncedAnswers({a:answer},{a:{choice:1,confidence:'guess'}}),false);
});

test('reading progress does not invalidate plan settings, a new scope does',()=>{
  const plan={created_at:'one',version:1,exam_date:'2026-12-24',scope:['rank'],daily_minutes:20};
  assert.equal(configKey(plan),configKey({...plan,version:2}));
  assert.notEqual(configKey(plan),configKey({...plan,scope:['rank','determinant']}));
  assert.notEqual(configKey(plan),configKey(null));
});

test('local scratchpads isolate users, services, revisions and quiz tabs and expire after a week',()=>{
  globalThis.localStorage=storage(); globalThis.sessionStorage=storage();
  globalThis.window={localStorage,sessionStorage};
  const a=new StudyDrafts('one','a'), b=new StudyDrafts('two','a'), remote=new StudyDrafts('one','b');
  const key=workKey('rank-01');
  assert.ok(a.write(key,{steps:['rk']})); b.write(key,2); remote.write(key,3);
  assert.deepEqual(a.read(key),{steps:['rk']});
  assert.equal(a.read(workKey('rank-01','record')),undefined);
  a.write('quiz:1',attempt.answers);
  assert.equal(sessionStorage.length,1); assert.equal(localStorage.length,3);
  a.clean(true);
  assert.equal(a.read(key),undefined); assert.equal(sessionStorage.length,0);
  assert.equal(b.read(key),2); assert.equal(remote.read(key),3);
  const clock=Date.now;
  try {
    Date.now=()=>clock()+8*86400000;
    b.clean();
    assert.equal(localStorage.length,0);
  } finally { Date.now=clock; }
  assert.equal(new StudyDrafts('','').write(key,'x'),false);
});

test('unavailable local storage never reports a successful save',()=>{
  globalThis.localStorage={setItem(){throw Error('quota');},getItem(){throw Error('blocked');}};
  const store=new StudyDrafts('owner','service');
  assert.equal(store.write('work',{}),false);
  assert.equal(store.read('work'),undefined);
});
