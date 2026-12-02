import { useState } from 'react';
import { ArrowRight, BookOpen, ChevronDown } from 'lucide-react';
import type { Knowledge } from './api';
import { MathBlock } from './components';

export function ConceptGuide({card,knowledge,onSelect}:{card:Knowledge;knowledge:Knowledge[];onSelect:(id:string)=>void}) {
  const [showReason,setShowReason]=useState(false);
  const guide=card.guide;
  if(!guide)return null;
  const example=guide.counterexample;
  return <div className="concept-guide">
    <section className="concept-meaning">
      <h3>先把意思弄明白</h3><p>{guide.intuition}</p>
      <div className="concept-use"><strong>它有什么用</strong><p>{guide.application}</p></div>
      <details className="notation-dictionary"><summary><BookOpen size={16}/>符号看不懂？从这里查<ChevronDown size={16}/></summary>
        <dl>{guide.notation.map(item=><div key={item.symbol}><dt><MathBlock value={item.symbol}/></dt><dd>{item.meaning}</dd></div>)}</dl>
      </details>
    </section>
    <section className="conditional-rules"><div className="guide-section-heading"><h3>结论和条件，一起记</h3><p>先确认适用范围，再使用公式。</p></div>
      {guide.rules.map(rule=><article key={rule.title}><h4>{rule.title}</h4><p className="rule-condition"><strong>使用前提</strong>{rule.condition}</p><MathBlock value={rule.formula}/><p>{rule.explanation}</p></article>)}
    </section>
    <section className="counterexample"><span className="counterexample-label">用一个反例，分清边界</span><h3>{example.claim}</h3><p>{example.prompt}</p><MathBlock value={example.given}/>
      <button className="button secondary" aria-expanded={showReason} aria-controls={'counter-reason-'+card.id} onClick={()=>setShowReason(value=>!value)}>{showReason?'收起反例解释':'看看为什么不成立'}<ChevronDown size={16}/></button>
      <div id={'counter-reason-'+card.id} hidden={!showReason} className="counterexample-reason"><MathBlock value={example.result}/><p>{example.explanation}</p></div>
    </section>
    <section className="method-guide"><h3>遇到题目，按这个顺序想</h3><ol>{guide.method.map(step=><li key={step}>{step}</li>)}</ol></section>
    <section className="concept-connections"><h3>把这个知识点接起来</h3><p>带着下面的问题，继续看相关概念。</p>
      {guide.connections.map(link=><button key={link.id} onClick={()=>onSelect(link.id)}><span><strong>{knowledge.find(item=>item.id===link.id)?.title}</strong><small>{link.reason}</small></span><ArrowRight size={17}/></button>)}
    </section>
  </div>;
}
