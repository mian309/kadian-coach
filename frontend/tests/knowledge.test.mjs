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

test('deeper lesson search includes conditions, worked reasoning and transfer explanations',()=>{
 const extended=[{...cards[1],extension:{title:'自由程度',intro:'先看相容性',principles:[{title:'秩定理',condition:'未知数个数等于列数',formula:'n-r',reasoning:['独立自由方向']}],cases:[{title:'两个秩',prompt:'检查增广列',given:'A',steps:[{formula:'x=p+sv',reason:'特解加齐次解'}],takeaway:'有解才能参数化'}],questions:[{question:'是否相容',options:['无解','有解'],explanation:'增广秩大于系数秩则矛盾'}],repair:{question:'满行秩是否唯一',options:['不一定'],explanation:'仍有自由变量'},checklist:['先比较两个秩']}}];
 assert.equal(filterKnowledge(extended,'未知数 列数').length,1);
 assert.equal(filterKnowledge(extended,'特解 齐次解').length,1);
 assert.equal(filterKnowledge(extended,'增广秩 矛盾').length,1);
 assert.equal(filterKnowledge(extended,'满行秩').length,1);
 assert.equal(filterKnowledge(extended,'不存在的进阶概念').length,0);
});
