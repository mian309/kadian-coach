import type { Exercise, Session, Variant } from './api';

export const revisionLocked = (r: Session) => r.revision_count >= 100;
export const variantLocked = (v: Variant) => !v.completed && v.attempts >= 30;
export const pendingPractice = (v: Variant) => !v.teaching_example && !v.completed && !variantLocked(v);

export function latestAttempts(records: Session[]): Session[] {
  const sorted = [...records].sort((a,b)=>{
    // The server supplies UTC microseconds. Date.parse alone loses same-millisecond edits.
    const order = a.last_submitted_at && b.last_submitted_at
      ? b.last_submitted_at.localeCompare(a.last_submitted_at)
      : Date.parse(b.last_submitted_at ?? b.created_at)-Date.parse(a.last_submitted_at ?? a.created_at);
    return order || Date.parse(b.created_at)-Date.parse(a.created_at) || b.id.localeCompare(a.id);
  });
  const seen = new Set<string>();
  return sorted.filter(record=>{
    if(record.input_mode==='sample'||seen.has(record.exercise_id))return false;
    seen.add(record.exercise_id);return true;
  });
}

export type Recommendation = {key:string; title:string; reason:string; action:'session'|'exercise'|'practice'; target:string; label:string};
export function nextActions(records:Session[],variants:Variant[],exercises:Exercise[],now=Date.now()):Recommendation[]{
  const result:Recommendation[]=[];
  const retested=new Set(variants.filter(v=>v.is_retest).map(v=>v.session_id));
  const due=variants.filter(v=>!v.teaching_example&&!v.is_retest&&v.completed&&v.due_at&&Date.parse(v.due_at)<=now&&!retested.has(v.session_id));
  const ongoing=variants.filter(pendingPractice);
  if(due.length||ongoing.length)result.push({key:'practice',title:due.length?'到时间，检验还记不记得':'把独立练习做完',reason:due.length?`${due.length} 道练习已到三日复测时间。`:`还有 ${ongoing.length} 道独立练习未完成。`,action:'practice',target:'',label:due.length?'去复测':'继续独立练习'});
  const latest=latestAttempts(records);
  for(const record of latest.filter(r=>r.diagnosis.status!=='verified').slice(0,2)){
    if (revisionLocked(record)) {
      result.push({key:record.id,title:record.title,reason:'这份推导已修订 100 次，请新开一份练习。',action:'exercise',target:record.exercise_id,label:'重练原题'});
      continue;
    }
    result.push({key:record.id,title:record.title,reason:record.diagnosis.status==='uncertain'?'有一步尚不能确定，请先核对原稿与条件。':record.diagnosis.status==='in_progress'?'已有步骤通过核验，还差题目要求的结果。':'上次推导仍有需要修正的步骤。',action:'session',target:record.id,label:'继续这份推导'});
  }
  const attempted=new Set(latest.map(r=>r.exercise_id));
  for(const exercise of exercises.filter(e=>!attempted.has(e.id))){
    if(result.length>=3)break;
    result.push({key:exercise.id,title:exercise.title,reason:`还没有这道题的自主练习记录，约 ${exercise.minutes} 分钟。`,action:'exercise',target:exercise.id,label:'开始练习'});
  }
  return result.slice(0,3);
}
