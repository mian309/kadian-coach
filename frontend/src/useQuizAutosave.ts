import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import type { ExamAnswer, ExamAttempt } from './exam';
import {completed, resumeAnswers, savedSelection, syncedAnswers, type QuizBackup, type Selections, type StudyDrafts} from './studyDrafts';

export type SaveAnswers = (attempt: ExamAttempt, answers: Selections, submit: boolean) => Promise<ExamAttempt | undefined>;

export function useQuizAutosave(attempt: ExamAttempt, drafts: StudyDrafts, save: SaveAnswers, busy: boolean) {
  const key = 'quiz:' + attempt.id;
  const [initial] = useState(() => resumeAnswers(attempt, drafts.read<QuizBackup>(key)));
  const [index, setIndex] = useState(initial.index);
  const [answers, setAnswers] = useState<Selections>(initial.answers);
  const [failed, setFailed] = useState(false);
  const [backedUp, setBackedUp] = useState(true);
  const [writing, setWriting] = useState(false);
  const [stale, setStale] = useState(initial.stale);
  const version = useRef(attempt.version);
  const pending = useRef(false);
  const flush = useRef<(() => void) | null>(null);
  const unsynced = !syncedAnswers(answers, attempt.answers);
  // An acknowledgement or replan may have fetched a newer draft in another tab.
  // Never replay our previous selection against its newer optimistic version.
  useLayoutEffect(() => {
    if (attempt.version === version.current) return;
    version.current = attempt.version;
    // The same answers can have been accepted by a different tab or by a
    // request whose response was lost. A refresh must clear any network error.
    setFailed(false);
    if (unsynced) {
      setAnswers(attempt.answers);
      setStale(true);
    }
    drafts.remove(key);
  }, [attempt, drafts, key, unsynced]);
  const chosen = answers[attempt.questions[index].id] ?? {};
  const count = Object.values(answers).filter(completed).length;
  const synced = attempt.questions.filter(q=>savedSelection(answers[q.id],attempt.answers[q.id])).length;

  function change(value: Partial<ExamAnswer>) {
    const id = attempt.questions[index].id;
    const updated = {...answers, [id]:{...chosen,...value}};
    setStale(false);
    setFailed(false);
    setAnswers(updated);
    if (syncedAnswers(updated, attempt.answers)) drafts.remove(key);
    else setBackedUp(drafts.write(key, {version:attempt.version, answers:updated, index}));
  }
  async function persist(next=false, submit=false) {
    if (pending.current || busy || attempt.version !== version.current) return;
    pending.current = true;
    setWriting(true);
    try {
      // Manual navigation and the idle timer share one write. Do not bump a
      // version for an already acknowledged selection.
      const result = !unsynced && !submit ? attempt : await save(attempt, answers, submit);
      if (!result) { setFailed(true); return; }
      setFailed(false);
      const stored = drafts.read<QuizBackup>(key);
      if (stored?.version === attempt.version && syncedAnswers(stored.answers, answers)) drafts.remove(key);
      if (next) setIndex(old => Math.min(old + 1, attempt.questions.length - 1));
    } finally {
      pending.current = false;
      setWriting(false);
    }
  }

  useLayoutEffect(() => {
    flush.current = unsynced && !busy && !failed ? () => { void persist(); } : null;
  });
  useEffect(() => {
    if (!unsynced || busy || failed) return;
    const timer = window.setTimeout(() => flush.current?.(), 550);
    return () => window.clearTimeout(timer);
  }, [answers, unsynced, busy, failed]);
  useEffect(() => {
    const retry = () => setFailed(false);
    const pause = () => { if (document.visibilityState === 'hidden') flush.current?.(); };
    window.addEventListener('online', retry);
    document.addEventListener('visibilitychange', pause);
    return () => {
      window.removeEventListener('online', retry);
      document.removeEventListener('visibilitychange', pause);
      // A route change may precede the timer. Cancellation/submit removes the backup.
      if (drafts.read(key)) flush.current?.();
    };
  }, [drafts, key]);

  return {index, setIndex, answers, chosen, count, synced, complete:completed(chosen), failed, backedUp,
    writing, stale, change, persist, unsynced};
}
