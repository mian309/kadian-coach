import type { Knowledge } from './api';

export function filterKnowledge(cards:Knowledge[],query:string,topics:Record<string,string>={}) {
  const words=query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  return cards.filter(card=>{
    const guide=card.guide,lesson=card.lesson,extension=card.extension,course=card.course;
    const parts=[...(card.misconception?Object.values(card.misconception):[]),card.title,card.body,card.formula,topics[card.id]||'',
      guide?.intuition,guide?.application,...(guide?.notation.flatMap(item=>[item.symbol,item.meaning])||[]),
      ...(guide?.rules.flatMap(rule=>[rule.title,rule.condition,rule.formula,rule.explanation])||[]),
      ...(guide?Object.values(guide.counterexample):[]),...(guide?.method||[]),
      ...(guide?.connections.map(link=>link.reason)||[]),...(lesson?.aims||[]),lesson?.prerequisites,
      lesson?.example.title,lesson?.example.prompt,...(lesson?.example.steps.flatMap(step=>[step.formula,step.reason])||[]),
      ...(lesson?.questions.flatMap(q=>[q.question,...q.options,q.explanation])||[]),
      ...(lesson?.faqs.flatMap(item=>[item.question,item.answer])||[]),...(lesson?.formats||[]),
      extension?.title,extension?.intro,
      ...(extension?.principles.flatMap(item=>[item.title,item.condition,item.formula,...item.reasoning])||[]),
      ...(extension?.cases.flatMap(item=>[item.title,item.prompt,item.given,item.takeaway,...item.steps.flatMap(step=>[step.formula,step.reason])])||[]),
      ...(extension?.questions.flatMap(item=>[item.question,...item.options,item.explanation])||[]),
      extension?.repair.question,...(extension?.repair.options||[]),extension?.repair.explanation,...(extension?.checklist||[]),
      course?.intro,course?.intuition,...(course?.conditions||[]),...(course?.method||[]),...(course?.keywords||[]),
      ...(course?.examples.flatMap(e=>[e.title,e.prompt,e.conclusion,...e.steps.flatMap(s=>[s.explanation,s.latex])])||[]),
      ...(course?Object.values(course.counterexample):[]),...(course?.pitfalls||[]),...(course?.recall.flatMap(q=>[q.question,q.answer])||[])];
    const content=parts.filter(Boolean).join(' ').toLocaleLowerCase();
    return words.every(word=>content.includes(word));
  });
}
