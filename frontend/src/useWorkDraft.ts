import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { DraftEdit, type DraftResult } from './draftEdit';
import type { Session } from './api';
import { validWork, workKey, type GuideInput, type StudyDrafts, type WorkDraft } from './studyDrafts';

const blank: GuideInput = { first:'', width:0, entries:{}, choice:null, panel:null };
export function useWorkDraft(drafts:StudyDrafts, exercise:string, session:Session|null, steps:string[], dirty:boolean, textOnly:boolean) {
  const [form, setForm] = useState<GuideInput>(blank);
  const [result, setResult] = useState<DraftResult>();
  const editor = useRef<DraftEdit<WorkDraft> | null>(null);
  const [restored,setRestored] = useState(false);
  const key = workKey(exercise, session?.id);
  const hasFields = !!(form.first.trim() || form.width || Object.values(form.entries).some(s=>s.trim()));
  const started = textOnly && (hasFields || (dirty && steps.some(s=>s.trim())));
  const value = useMemo<WorkDraft | undefined>(() => started
    ? {exercise, session:session?.id, revision:session?.revision_count, steps, guide:form} : undefined,
    [started, exercise, session?.id, session?.revision_count, steps, form]);
  const conflict = result === 'conflict';
  const status = conflict ? '其他页面已更改草稿，本页修改尚未保存'
    : result === 'unavailable' ? '本机存储不可用，请先核验再离开'
    : result === 'saved' && started ? (restored ? '已恢复草稿，自动保存中' : '已自动保存到本机') : '';
  function restore(id: string, existing?:Session) {
    const target = workKey(id, existing?.id);
    editor.current = new DraftEdit(drafts,target);
    const saved = editor.current.open();
    const valid = validWork(saved,target) && saved.exercise===id && saved.session===existing?.id &&
      saved.revision===existing?.revision_count;
    setForm(valid && saved.guide ? saved.guide : blank);
    setRestored(!!valid);
    setResult(undefined);
    return valid ? saved : undefined;
  }
  function clear() {
    if (textOnly && editor.current?.matches(drafts,key)) editor.current.save(undefined);
    editor.current = null;
    setForm(blank);
    setRestored(false);
    setResult(undefined);
  }
  function replace() {
    if (textOnly && editor.current?.matches(drafts,key)) setResult(editor.current.save(value,true));
  }
  useLayoutEffect(()=>{
    if (!textOnly) return;
    if (!editor.current?.matches(drafts,key)) editor.current = new DraftEdit(drafts,key);
    // Only remove a draft when the user actually cleared the editor. Rendering
    // an empty workspace before the overview loads cannot delete stored work.
    if (value || result === 'saved') {
      const written = editor.current.save(value);
      setResult(!value && written==='saved' ? undefined : written);
    }
  },[drafts,key,textOnly,value,result]);
  useEffect(()=>{
    if (!started) return;
    const check = () => {
      if (editor.current?.matches(drafts,key) && editor.current.changed()) setResult('conflict');
    };
    window.addEventListener('storage',check);
    window.addEventListener('focus',check);
    return ()=>{
      window.removeEventListener('storage',check);
      window.removeEventListener('focus',check);
    };
  },[drafts,key,started]);
  return {form,setForm,status,restore,clear,replace,conflict,
    unsafe:conflict || result==='unavailable',started,restored};
}
