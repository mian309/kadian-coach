import type { Misconception } from './remediation';

export function MisconceptionCard({item}:{item:Misconception}) {
 return <section className="misconception-card"><header><span>易混辨析</span><h3>这个推断，缺了什么？</h3></header><p className="misconception-claim">{item.claim}</p><dl><div><dt>先找条件</dt><dd>{item.missing_condition}</dd></div><div><dt>用反例检验</dt><dd>{item.counterexample}</dd></div><div><dt>把结论说完整</dt><dd>{item.correction}</dd></div></dl><details><summary>{item.question}</summary><p>{item.answer}</p></details><small>先自己解释，再展开核对；这段回忆不计独立作答成绩。</small></section>;
}
