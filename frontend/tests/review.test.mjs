import assert from 'node:assert/strict';
import {test} from 'node:test';
import {latestAttempts,nextActions} from '../src/review.ts';
const record=(id,exercise,status,date,mode='text')=>({id,exercise_id:exercise,title:exercise,created_at:date,updated_at:date,input_mode:mode,diagnosis:{status}});
test('a corrected newer attempt supersedes the old wrong attempt',()=>{
 const records=[record('old','det-01','needs_revision','2026-12-01'),record('new','det-01','verified','2026-12-02')];
 assert.deepEqual(latestAttempts(records).map(r=>r.id),['new']);
 assert.equal(nextActions(records,[],[]).length,0);
});
test('a teaching example neither suppresses a real attempt nor counts as practice',()=>{
 const real=record('real','det-01','needs_revision','2026-12-01');
 const sample=record('sample','det-01','verified','2026-12-02','sample');
 assert.deepEqual(latestAttempts([sample,real]).map(r=>r.id),['real']);
});
test('due retests have priority and future retests are not due',()=>{
 const now=Date.parse('2026-12-02');
 const v={id:'v',session_id:'s',is_retest:false,completed:true,due_at:'2026-12-01'};
 assert.equal(nextActions([], [v], [], now)[0].action,'practice');
 assert.equal(nextActions([], [{...v,due_at:'2026-12-03'}], [], now).length,0);
});
test('a completed retest does not trigger another due reminder',()=>{
 const v={session_id:'s',is_retest:false,completed:true,due_at:'2026-12-01'};
 assert.equal(nextActions([], [v,{...v,is_retest:true}], [], Date.parse('2026-12-02')).length,0);
});
test('unfinished retests still provide a continuation route',()=>{
 assert.equal(nextActions([], [{session_id:'s',is_retest:true,completed:false}], [])[0].label,'继续独立练习');
});
test('recommendations are bounded and inputs are not mutated',()=>{
 const records=[record('r','a','uncertain','2026-12-01')];
 const copy=JSON.stringify(records);
 const exercises=['a','b','c','d'].map(id=>({id,title:id,minutes:5}));
 const result=nextActions(records,[],exercises);
 assert.deepEqual(result.map(r=>r.target),['r','b','c']);
 assert.equal(JSON.stringify(records),copy);
});
test('revisiting an older attempt can correct a later error, a hint cannot',()=>{
 const first={...record('a','det-01','verified','2026-11-30'),last_submitted_at:'2026-12-03T01:00:00.000007Z'};
 const second={...record('b','det-01','needs_revision','2026-12-02'),last_submitted_at:'2026-12-03T01:00:00.000006Z',updated_at:'2026-12-04'};
 assert.deepEqual(latestAttempts([second,first]),[first]);
 assert.deepEqual(nextActions([second,first],[],[]),[]);
});
test('never recommend a blocked submission or teaching variant as independent practice',()=>{
 const recordAtLimit={...record('older','rank-01','needs_revision','2026-12-01'),revision_count:100};
 const variants=[{completed:false,attempts:30},{completed:false,teaching_example:true}];
 assert.deepEqual(nextActions([recordAtLimit],variants,[]).map(r=>[r.action,r.target]),[['exercise','rank-01']]);
 assert.equal(nextActions([],[{completed:false,attempts:29}],[])[0].action,'practice');
});
