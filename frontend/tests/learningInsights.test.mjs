import assert from 'node:assert/strict';
import test from 'node:test';
import { bridges, chooseTopic, filterMistakes, prerequisiteOptions, repairPath } from '../src/learningInsights.ts';

test('each prerequisite has a specific bridge, retrieval question and check',()=>{
  const edges=Object.keys(bridges);
  assert.equal(edges.length,21);
  const nodes=new Set();
  for(const [edge,items] of Object.entries(bridges)){
    const [topic,prior]=edge.split('/');
    nodes.add(topic);nodes.add(prior);
    assert.notEqual(topic,prior);
    assert.equal(items.length,3);
    assert.ok(items.every(s=>s.length>=8), edge);
    assert.ok(items[1].endsWith('？'),edge);
  }
  assert.equal(nodes.size,17);
});

test('tracing prefers open errors, excludes unknown and visited topics, and preserves the catalog',()=>{
  const topics={a:{prerequisites:['b','a','c','d','e','b','old']},b:{},c:{},d:{},e:{}};
  const status={b:{status:'independent'},c:{status:'unpracticed'},d:{status:'needs_repair'},e:{status:'needs_repair'}};
  assert.deepEqual(prerequisiteOptions('a',topics,status,['a','e']),['d','c','b']);
  assert.deepEqual(prerequisiteOptions('old',topics,status,[]),[]);
  assert.deepEqual(topics.a.prerequisites,['b','a','c','d','e','b','old']);
});

test('opening the map goes to the most urgent topic and respects explicit evidence',()=>{
  const topics={d:{status:'verified',open:0},a:{status:'unpracticed',open:0},
    b:{status:'needs_repair',open:1},c:{status:'needs_repair',open:3}};
  assert.equal(chooseTopic({topics}),'c');
  assert.equal(chooseTopic({topics:{d:topics.d,a:topics.a}}),'a');
});

test('archive filters intersect and corrected recurring problems stay visible',()=>{
  const mistakes=[
    {concept_id:'det',count:2,corrected_at:'2026-12-12',category:'等式不成立'},
    {concept_id:'rank',count:1,corrected_at:null,category:'等式不成立'},
    {concept_id:'det',count:3,corrected_at:null,category:'前提未满足'},
  ];
  assert.deepEqual(filterMistakes(mistakes,'repeat'),[mistakes[0],mistakes[2]]);
  assert.deepEqual(filterMistakes(mistakes,'open','','等式不成立'),[mistakes[1]]);
  assert.deepEqual(filterMistakes(mistakes,'corrected','det'),[mistakes[0]]);
  assert.deepEqual(filterMistakes(mistakes,'all','det','前提未满足'),[mistakes[2]]);
  assert.equal(mistakes.length,3);
});

test('trace the nearest unresolved prerequisite without guessing from an unpracticed topic',()=>{
  const topics={goal:{prerequisites:['a','b','missing']},a:{prerequisites:['goal','d','c']},
    b:{prerequisites:['d','e']},c:{prerequisites:['f']},d:{},e:{},f:{}};
  const progress=Object.fromEntries(Object.keys(topics).map(id=>[id,{status:'unpracticed',open:0}]));
  assert.deepEqual(repairPath('goal',topics,progress,[]),[]);
  Object.assign(progress,{c:{status:'needs_repair',open:1},e:{status:'needs_repair',open:2},f:{status:'needs_repair',open:3}});
  assert.deepEqual(repairPath('goal',topics,progress,[]),['goal','b','e']);
  assert.deepEqual(repairPath('goal',topics,progress,['b']),['goal','a','c']);
  assert.deepEqual(repairPath('a',topics,progress,['goal','c']),[]);
  progress.a={status:'needs_repair',open:1};
  assert.deepEqual(repairPath('goal',topics,progress,[]),['goal','a']);
});
