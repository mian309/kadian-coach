import test from 'node:test';
import assert from 'node:assert/strict';
import { recommended, sequence, todayRows } from '../src/study.ts';

const items = [
  {id:'a',chapter_id:'one',result:{is_correct:true,first_choice:0,latest_choice:2}},
  {id:'b',chapter_id:'two',result:null},
  {id:'c',chapter_id:'one',result:{is_correct:false,updated_at:'2026-02-01'}},
  {id:'d',chapter_id:'two',result:{is_correct:false,updated_at:'2026-02-02'}},
];

test('resume latest error first, then unseen, preserve completion and chapter boundaries', () => {
  assert.equal(recommended(items).id,'d');
  assert.equal(recommended(items.slice(0,2)).id,'b');
  assert.equal(recommended(items.slice(0,1)),undefined);
  assert.deepEqual(sequence(items,'wrong').map(q=>q.id),['c','d']);
  assert.deepEqual(sequence(items,'one').map(q=>q.id),['a','c']);
  assert.equal(sequence(items,'all').length,4);
});

const due = ['out','in'].map(id=>({concept_id:id,minutes:4,title:id,action:{kind:'retest',id}}));
const plan = {scope:['in'],daily_minutes:15,expired:false,tasks:[
  {id:'card',date:'2026-02-01',minutes:5,action:{kind:'card',id:'in'},title:'复习投影'},
  {id:'future',date:'2026-03-01',minutes:2,action:{kind:'exercise',id:'next'}},
]};
const draft = {answers:{q:1},questions:[1,2]};
const exam = {today:'2026-02-02',due,plan,draft};
const ongoing = {id:'s',exercise_id:'e',title:'未完',diagnosis:{status:'in_progress'}};

test('due, draft, scheduled card, respecting scope, minutes and date', () => {
  const rows=todayRows(exam,[ongoing],[]);
  assert.deepEqual(rows.map(r=>r.kind),['due','draft','task']);
  assert.equal(rows[0].action.id,'in');
  assert.equal(rows[2].action.id,'in');
  assert.deepEqual(todayRows({...exam,spent_today:13},[ongoing],[]).map(r=>r.kind),['draft','schedule']);
  assert.deepEqual(todayRows({...exam,draft:null,due:[],plan:{...plan,expired:true}},[],[]).map(r=>r.kind),['schedule']);
});

test('the overview opens the exact repair without duplicating a due retest or an assigned session',()=>{
  const repair={kind:'revision',title:'原题',step:2,action:{kind:'session',id:'problem'}};
  const scheduled={...plan.tasks[0],action:repair.action};
  const rows=todayRows({...exam,draft:null,plan:{...plan,repairs:[{kind:'retest',action:due[1].action},repair],
    tasks:[scheduled]}},[],[]);
  assert.deepEqual(rows.map(r=>r.kind),['due','repair']);
  assert.equal(rows[1].title,'订正第 2 步');
  assert.deepEqual(rows[1].action,{kind:'session',id:'problem',focusIssue:true});
});

test('no plan offers meaningful next steps, excluding sample and superseded attempts', () => {
  const fresh={...exam,draft:null,due:[],plan:null};
  assert.deepEqual(todayRows(fresh,[],[]).map(r=>r.kind),['check','schedule','library']);
  assert.equal(todayRows(fresh,[ongoing],[])[0].action.id,'s');
  assert.equal(todayRows(fresh,[{...ongoing,input_mode:'sample'}],[])[0].kind,'check');
  const verified={...ongoing,id:'v',created_at:'2026-02-02',diagnosis:{status:'verified'}};
  assert.equal(todayRows(fresh,[{...ongoing,created_at:'2026-02-01'},verified],[])[0].kind,'check');
  assert.equal(todayRows(fresh,[],[{id:'v',completed:false}])[0].action.id,'v');
});

test('the overview excludes examples and replaces blocked retries with a fresh exercise', () => {
  const fresh={...exam,draft:null,due:[],plan:null};
  const locked={...ongoing,revision_count:100};
  const variants=[{id:'lesson',completed:false,teaching_example:true},{id:'ended',completed:false,attempts:30}];
  assert.deepEqual(todayRows(fresh,[locked],variants)[0].action,{kind:'exercise',id:locked.exercise_id});
  const retry={kind:'retest',action:due[1].action};
  const rows=todayRows({...exam,draft:null,spent_today:20,plan:{...plan,repairs:[retry]}},[],[]);
  assert.ok(rows.every(r=>r.kind!=='repair'&&r.kind!=='due'));
});
