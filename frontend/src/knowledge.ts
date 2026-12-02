import type { Knowledge } from './api';

export function filterKnowledge(cards:Knowledge[],query:string,topics:Record<string,string>={}) {
  const words=query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  return cards.filter(card=>{
    const guide=card.guide,lesson=card.lesson;
    const parts=[card.title,card.body,card.formula,topics[card.id]||'',
      guide?.intuition,guide?.application,...(guide?.notation.flatMap(item=>[item.symbol,item.meaning])||[]),
      ...(guide?.rules.flatMap(rule=>[rule.title,rule.condition,rule.formula,rule.explanation])||[]),
      ...(guide?Object.values(guide.counterexample):[]),...(guide?.method||[]),
      ...(guide?.connections.map(link=>link.reason)||[]),...(lesson?.aims||[]),lesson?.prerequisites,
      lesson?.example.title,lesson?.example.prompt,...(lesson?.example.steps.flatMap(step=>[step.formula,step.reason])||[]),
      ...(lesson?.questions.flatMap(q=>[q.question,...q.options,q.explanation])||[]),
      ...(lesson?.faqs.flatMap(item=>[item.question,item.answer])||[]),...(lesson?.formats||[])];
    const content=parts.filter(Boolean).join(' ').toLocaleLowerCase();
    return words.every(word=>content.includes(word));
  });
}
