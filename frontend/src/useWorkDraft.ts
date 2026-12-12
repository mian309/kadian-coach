import { useLayoutEffect, useState } from 'react';
import type { Session } from './api';
import { workKey, type GuideInput, type StudyDrafts, type WorkDraft } from './studyDrafts';

const blank: GuideInput = { first:'', width:0, entries:{}, choice:null, panel:null };
export function useWorkDraft(drafts:StudyDrafts, exercise:string, session:Session|null, steps:string[], dirty:boolean, textOnly:boolean) {
  const [form, setForm] = useState<GuideInput>(blank);
  const [status, setStatus] = useState('');
  const [restored,setRestored] = useState(false);
  const key = workKey(exercise, session?.id);
  const hasFields = !!(form.first || form.width || Object.values(form.entries).some(Boolean));
  const started = textOnly && (hasFields || dirty);
  const recentKey = drafts.read<string>('recent-work');
  const recent = recentKey ? drafts.read<WorkDraft>(recentKey) : undefined;
  function restore(id: string, existing?:Session) {
    const saved = drafts.read<WorkDraft>(workKey(id, existing?.id));
    const valid = saved?.exercise===id && saved?.session===existing?.id &&
      saved?.revision===existing?.revision_count && saved && Array.isArray(saved.steps) &&
      (!saved.guide || (saved.guide.entries && typeof saved.guide.entries==='object' &&
        Number.isInteger(saved.guide.width) && saved.guide.width>=0 && saved.guide.width<=10)) &&
      saved.steps.length>0 && saved.steps.length<=30 && saved.steps.every(s=>typeof s==='string');
    setForm(valid && saved.guide ? saved.guide : blank);
    setRestored(!!valid);
    setStatus('');
    return valid ? saved : undefined;
  }
  function clear() {
    if (textOnly) {
      drafts.remove(key);
      if (drafts.read('recent-work') === key) drafts.remove('recent-work');
    }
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
    if (ok) drafts.write('recent-work', key);
    setStatus(ok ? (restored ? '已恢复草稿，自动保存中' : '已自动保存到本机') : '本机存储不可用，请先核验再离开');
  },[drafts,exercise,form,hasFields,key,restored,session,started,status,steps,textOnly]);
  return {form,setForm,status,restore,clear,started,recent,restored};
}
