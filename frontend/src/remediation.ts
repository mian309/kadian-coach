import type { CourseChapter, CourseTopic } from './course';
export type Misconception = {claim:string;missing_condition:string;counterexample:string;correction:string;question:string;answer:string};
export type SynthesisCase = {id:string;chapter_id:string;title:string;summary:string;concept_ids:string[];minutes:number;context:string;given:string;steps:{title:string;explanation:string;latex:string}[];transfer:{question:string;answer:string};exercise_ids:string[];sources:{label:string;url:string}[]};
export type SynthesisCatalog = {chapters:CourseChapter[];topics:Record<string,CourseTopic>;misconceptions:Record<string,Misconception>;synthesis_cases:SynthesisCase[]};
export type RemediationSignal = 'confident_error'|'needs_review'|'fragile_correct';
export type RemediationItem = {key:string;attempt_id:string;form:string;concept_id:string;chapter_id:string;signal:RemediationSignal;updated_at:string;occurrences:number;question:{id:string;prompt:string;options:string[];choice:number;confidence:string;correct:number;explanation:string}};
export type RemediationTopic = {id:string;title:string;chapter_id:string;count:number;priority:number;prerequisites:string[];last_seen:string;exercise_id:string;selection_reason:string;independent_after:number;retest_after:number};
export type RemediationData = {items:RemediationItem[];topics:RemediationTopic[];counts:Record<RemediationSignal,number>;reviewed_count:number;total_questions:number;attempt_count:number};
export function filterRemediation(items:RemediationItem[],chapter:string,signal:string) {
 return items.filter(item=>(chapter==='all'||item.chapter_id===chapter)&&(signal==='all'||item.signal===signal));
}
export function remediationScope(items:RemediationItem[]) { return [...new Set(items.map(item=>item.concept_id))]; }
