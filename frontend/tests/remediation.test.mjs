import test from 'node:test';
import assert from 'node:assert/strict';
import { filterRemediation, remediationScope } from '../src/remediation.ts';
import { filterKnowledge } from '../src/knowledge.ts';

const items=[{key:'a',concept_id:'rank',chapter_id:'matrices',signal:'confident_error'},
 {key:'b',concept_id:'eigenvectors',chapter_id:'eigen',signal:'fragile_correct'},
 {key:'c',concept_id:'rank',chapter_id:'matrices',signal:'needs_review'}];
test('remediation combines chapter and evidence filters without mutating priority order',()=>{
 assert.deepEqual(filterRemediation(items,'all','all'),items);
 assert.deepEqual(filterRemediation(items,'matrices','needs_review').map(x=>x.key),['c']);
 assert.deepEqual(filterRemediation(items,'eigen','confident_error'),[]);
 assert.equal(items.length,3);
});
test('recheck scope contains only visible topics once, in displayed priority order',()=>{
 assert.deepEqual(remediationScope(items),['rank','eigenvectors']);
 assert.deepEqual(remediationScope(filterRemediation(items,'eigen','all')),['eigenvectors']);
 assert.deepEqual(remediationScope([]),[]);
});
test('knowledge search includes condition, counterexample and recall from new misconceptions',()=>{
 const cards=[{id:'diagonalization',title:'对角化',body:'特征向量',formula:'P',misconception:{claim:'重根保证可对角化',missing_condition:'足够多的独立方向',counterexample:'Jordan 块',correction:'检查几何重数',question:'怎样区分',answer:'代数重数与几何重数'}}];
 assert.equal(filterKnowledge(cards,'Jordan').length,1);
 assert.equal(filterKnowledge(cards,'独立方向 几何重数').length,1);
 assert.equal(filterKnowledge(cards,'正定矩阵').length,0);
});
