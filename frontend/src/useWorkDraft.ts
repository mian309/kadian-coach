import { useLayoutEffect, useState } from 'react';
import type { Session } from './api';
import { validWork, workKey, type GuideInput, type StudyDrafts, type WorkDraft } from './studyDrafts';

const blank: GuideInput = { first:'', width:0, entries:{}, choice:null, panel:null };
export function useWorkDraft(drafts:StudyDrafts, exercise:string, session:Session|null, steps:string[], dirty:boolean, textOnly:boolean) {
  const [form, setForm] = useState<GuideInput>(blank);
  const [status, setStatus] = useState('');
  const [restored,setRestored] = useState(false);
  const key = workKey(exercise, session?.id);
  const hasFields = !!(form.first || form.width || Object.values(form.entries).some(Boolean));
  const started = textOnly && (hasFields || dirty);
  function restore(id: string, existing?:Session) {
    const target = workKey(id, existing?.id);
    const saved = drafts.read<WorkDraft>(target);
    const valid = validWork(saved,target) && saved.exercise===id && saved.session===existing?.id &&
      saved.revision===existing?.revision_count;
    setForm(valid && saved.guide ? saved.guide : blank);
    setRestored(!!valid);
    setStatus('');
    return valid ? saved : undefined;
  }
  function clear() {
    if (textOnly) drafts.remove(key);
    setForm(blank);
    setRestored(false);
    setStatus('');
  }
  useLayoutEffect(()=>{
    if (!started) {
      if (textOnly && status) {
        drafts.remove(key);
        setStatus('');
      }
      return;
    }
    if (!hasFields && !steps.some(s=>s.trim()) && !session) {
      drafts.remove(key);
      setStatus('');
      return;
    }
    const value: WorkDraft = {
      exercise, session:session?.id, revision:session?.revision_count, steps, guide:form,
    };
    const ok = drafts.write(key, value);
    setStatus(ok ? (restored ? '已恢复草稿，自动保存中' : '已自动保存到本机') : '本机存储不可用，请先核验再离开');
  },[drafts,exercise,form,hasFields,key,restored,session,started,status,steps,textOnly]);
  return {form,setForm,status,restore,clear,started,restored};
}
