import assert from 'node:assert/strict';
import test from 'node:test';
import {completed, configKey, quizReview, resumeAnswers, resumePlan, savedSelection, StudyDrafts, syncedAnswers, workKey} from '../src/studyDrafts.ts';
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

test('changing a saved choice or confidence immediately clears its synced indicator',()=>{
  assert.equal(savedSelection(answer,answer),true);
  assert.equal(savedSelection({...answer,choice:2},answer),false);
  assert.equal(savedSelection({...answer,confidence:'sure'},answer),false);
  assert.equal(savedSelection(answer),false);
  assert.equal(savedSelection({choice:0},{choice:0}),false);
});

test('damaged backups cannot crash the quiz or erase any synced fields',()=>{
  const snapshot={...attempt,answers:{a:answer,b:{confidence:'sure'}}};
  for(const answers of [
    undefined,null,{},[],{a:null},{a:answer},{a:{choice:0},b:{choice:1,confidence:'sure'}},
    {a:{choice:0,confidence:'guess'},b:{choice:2}},
    {a:{choice:4,confidence:'sure'},b:answer},{a:{choice:-1,confidence:'sure'},b:answer},
    {a:{choice:0,confidence:'bad'},b:answer},{a:answer,b:{...answer,unknown:1}}
  ]) {
    for(const version of [1,2]){
      const backup={version,answers,index:0};
      const resumed=resumeAnswers(snapshot,backup);
      assert.deepEqual(resumed.answers,snapshot.answers);
      assert.equal(resumed.index,1);
      assert.equal(resumed.stale,true);
    }
  }
  const updated={a:{choice:1,confidence:'unsure'},b:answer};
  assert.deepEqual(resumeAnswers(snapshot,{version:2,answers:updated,index:0}).answers,updated);
  for(const bad of [{choice:null},{choice:0,confidence:null},{...answer,choice:9}]) assert.equal(completed(bad),false);
});

test('reading progress does not invalidate plan settings, a new scope does',()=>{
  const plan={created_at:'one',version:1,exam_date:'2026-12-24',scope:['rank'],daily_minutes:20};
  assert.equal(configKey(plan),configKey({...plan,version:2}));
  assert.notEqual(configKey(plan),configKey({...plan,scope:['rank','determinant']}));
  assert.notEqual(configKey(plan),configKey(null));
});

test('plan recovery accepts unfinished settings but ignores bad fields and superseded plans',()=>{
  const cards={rank:{},determinant:{}};
  const values={scope:['rank'],exam_date:'2026-12-23',daily_minutes:30};
  const restore=(fields,base='new')=>resumePlan('new',cards,{base,values:{...values,...fields}});
  assert.deepEqual(restore({}),values);
  assert.deepEqual(restore({scope:[],exam_date:''}),{...values,scope:[],exam_date:''});
  assert.equal(restore({},'earlier'),null);
  for(const fields of [{scope:['rank','rank']},{scope:['unknown']},{scope:['constructor']},
    {exam_date:'2026-02-30'},{exam_date:null},{daily_minutes:'20'},{daily_minutes:80}])
    assert.equal(restore(fields),null);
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

test('review wraps to unanswered fields first, then revisits guesses without exposing a score',()=>{
  const questions=['a','b','c','d'].map(id=>({id}));
  const answers={a:{choice:0}, b:answer, c:{confidence:'guess'}, d:{choice:2,confidence:'unsure'}};
  assert.deepEqual(quizReview(questions,answers,3),{missing:[0,2], revisit:[1,3], next:0});
  assert.equal(quizReview(questions,answers,0).next,2);
  answers.a.confidence='sure';
  assert.equal(quizReview(questions,answers,2).next,2);
  answers.c={choice:0,confidence:'sure'};
  assert.deepEqual(quizReview(questions,answers,1),{missing:[], revisit:[1,3], next:3});
  assert.equal(quizReview(questions,answers,3).next,1);
  assert.equal(quizReview([{id:'a'}],answers,0).next,undefined);
});

test('the draft shelf keeps earlier work, excludes foreign, malformed and expired drafts, and never extends their life',()=>{
  globalThis.localStorage=storage();
  const drafts=new StudyDrafts('one','a');
  const clock=Date.now;
  let now=clock();
  try {
    Date.now=()=>now;
    drafts.write('work:a',{exercise:'a',steps:['old']});
    drafts.write('recent-work','work:a');
    new StudyDrafts('other','a').write('work:b',{exercise:'b',steps:['private']});
    new StudyDrafts('one','b').write('independent:x','private');
    now+=1000;
    drafts.write('work:b',{exercise:'b',steps:[''],guide:{first:'',entries:{'0-0':'3'},width:1,panel:'result',choice:null}});
    drafts.write('revision:s',{exercise:'c',session:'s',revision:0,steps:['fixed']});
    drafts.write('work:d',{exercise:'d',steps:['bad'],guide:{first:42,entries:{},width:0}});
    drafts.write('work:e',{exercise:'other',steps:['bad']});
    drafts.write('work:f',{exercise:'f',steps:['  ']});
    now+=1000;
    drafts.write('independent:v','1/2');
    drafts.write('independent:bad',{});
    drafts.write('plan',{scope:['a']});
    const keys=()=>drafts.list().map(d=>d.key);
    assert.equal(keys()[0],'independent:v');
    assert.deepEqual(keys().sort(),['independent:v','revision:s','work:a','work:b']);
    drafts.remove('independent:v');
    assert.equal(keys().at(-1),'work:a');
    now=now-2000+7*86400000;
    assert.deepEqual(keys().sort(),['revision:s','work:b']);
    assert.deepEqual(new StudyDrafts('','').list(),[]);
  } finally { Date.now=clock; }
});

test('unavailable local storage never reports a successful save',()=>{
  globalThis.localStorage={setItem(){throw Error('quota');},getItem(){throw Error('blocked');}};
  const store=new StudyDrafts('owner','service');
  assert.equal(store.write('work',{}),false);
  assert.equal(store.read('work'),undefined);
});
