import test from 'node:test';
import assert from 'node:assert/strict';
import { eigenDirection, quadraticDirection, spanFormula } from '../src/courseMath.ts';
import katex from 'katex';
import { scopeMinutes } from '../src/course.ts';
import { filterKnowledge } from '../src/knowledge.ts';

test('vector experiment emits valid matrix LaTeX for both span cases',()=>{
 for(const dependent of [false,true]){
  const formula=spanFormula(dependent,-2,3);
  assert.ok(formula.includes('\\begin{pmatrix}'));assert.ok(!formula.includes('\b'));
  assert.doesNotThrow(()=>katex.renderToString(formula,{throwOnError:true}));
 }
});

test('eigen experiment distinguishes generic directions, repeated roots and zero eigenvalues',()=>{
 assert.equal(eigenDirection(45,'diagonal').same,false);
 assert.equal(eigenDirection(0,'diagonal').lambda,2);
 assert.equal(eigenDirection(90,'diagonal').same,true);
 assert.equal(eigenDirection(90,'diagonal').lambda,1);
 assert.equal(eigenDirection(0,'jordan').same,true);
 assert.equal(eigenDirection(90,'jordan').same,false);
 const zero=eigenDirection(90,'singular');
 assert.equal(zero.same,true);assert.ok(Math.abs(zero.lambda)<1e-8);
 assert.ok(zero.x*zero.x+zero.y*zero.y>.99);
});
test('quadratic bounds classify semidefinite separately and bound every sampled direction',()=>{
 assert.deepEqual([quadraticDirection(0,'positive').lo,quadraticDirection(0,'positive').hi],[1,3]);
 assert.deepEqual([quadraticDirection(0,'semi').lo,quadraticDirection(0,'semi').hi],[0,2]);
 assert.ok(Math.abs(quadraticDirection(135,'semi').value)<1e-8);
 assert.equal(quadraticDirection(0,'indefinite').value,1);
 assert.equal(quadraticDirection(90,'indefinite').value,-1);
 for(const mode of ['positive','semi','indefinite'])for(let angle=0;angle<=360;angle++){
  const {value,lo,hi}=quadraticDirection(angle,mode);assert.ok(value>=lo-1e-8&&value<=hi+1e-8);
 }
});
test('plan estimate follows selected scope instead of a fixed ten-question paper',()=>{
 const topics={a:{},b:{},c:{}};
 assert.equal(scopeMinutes(['a'],topics),29);
 assert.equal(scopeMinutes(['a','b','c'],topics),87);
 assert.equal(scopeMinutes([],topics),0);
});
test('new course search reaches worked reasoning, counterexamples and prerequisites in content',()=>{
 const course={intro:'特征值',intuition:'方向',conditions:['方阵'],method:['齐次方程组'],keywords:['对角化'],examples:[{title:'重根',prompt:'求方向',steps:[{explanation:'自由变量',latex:'v'}],conclusion:'一个独立方向'}],counterexample:{claim:'重根一定可对角化',case:'Jordan 块',reason:'几何重数不足'},pitfalls:['零向量'],recall:[{question:'如何判断',answer:'比较两个重数'}]};
 const cards=[{id:'eigenvectors',title:'特征向量',body:'非零向量',formula:'Av',course}];
 for(const query of ['自由变量','Jordan 几何重数','重数','零向量','齐次方程组'])assert.equal(filterKnowledge(cards,query).length,1,query);
 assert.equal(filterKnowledge(cards,'主元 对称性').length,0);
});
