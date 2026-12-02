import test from 'node:test';
import assert from 'node:assert/strict';
import { filterKnowledge } from '../src/knowledge.ts';

const cards=[
  {id:'determinant',title:'二阶行列式',body:'先做乘法',formula:'det(A)',guide:{intuition:'面积变化',application:'平面',notation:[],rules:[{title:'适用范围',condition:'必须是方阵',formula:'det(A)',explanation:'不是长方形'}],counterexample:{claim:'负数',prompt:'翻转',given:'A',result:'-1',explanation:'仍然可逆'},method:[],connections:[]}},
  {id:'rank',title:'矩阵的秩',body:'独立信息',formula:'rank(A)',lesson:{aims:[],prerequisites:'行变换',example:{title:'非零行',prompt:'先消元',steps:[]},questions:[],faqs:[{question:'阶梯形是什么',answer:'主元位置逐行右移'}],formats:[]}},
];
test('empty search preserves all concepts and order',()=>assert.deepEqual(filterKnowledge(cards,'  '),cards));
test('notation search ignores case and outside whitespace',()=>assert.deepEqual(filterKnowledge(cards,' DET(A) ').map(c=>c.id),['determinant']));
test('search includes conditions, explanations and FAQ contents',()=>{
  assert.equal(filterKnowledge(cards,'必须是方阵')[0].id,'determinant');
  assert.equal(filterKnowledge(cards,'主元')[0].id,'rank');
});
test('all search words must match one concept; unknown query returns no result',()=>{
  assert.equal(filterKnowledge(cards,'面积 方阵').length,1);
  assert.equal(filterKnowledge(cards,'面积 主元').length,0);
  assert.equal(filterKnowledge(cards,'不存在的知识点').length,0);
  assert.equal(filterKnowledge(cards,'入门',{rank:'入门知识'})[0].id,'rank');
});
