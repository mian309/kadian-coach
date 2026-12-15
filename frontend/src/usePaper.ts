import { useEffect, useRef, useState } from 'react';
import { api, APIError } from './api';
import { restorePaper, saveQueue, type Attempt, type Backup, type Sheet } from './assessment';
import type { StudyDrafts } from './studyDrafts';

export function usePaper(initial: Attempt, drafts: StudyDrafts) {
  const key = 'quiz:paper:' + initial.id;
  const url = '/assessments/' + initial.id;
  const [record, setRecord] = useState(initial);
  const [resume] = useState(() => restorePaper(initial, drafts.read<Backup>(key)));
  const [sheet, setSheet] = useState(resume.data);
  const [stale, setStale] = useState(resume.stale);
  const [archived, setArchived] = useState(resume.archived);
  const [failure, setFailure] = useState('');
  const [conflict, setConflict] = useState(false);
  const [status, setStatus] = useState(resume.restored ? '已恢复本页草稿' : '已保存');
  const [locked, setLocked] = useState(false);
  const protectedLocally = useRef(true);
  const [queue] = useState(() =>
    saveQueue(
      initial.version,
      resume.data,
      (value, version, submit) => api<Attempt>(url, 'PUT', { ...value, version, submit }),
      (backup) => {
        protectedLocally.current = backup ? drafts.write(key, backup) : drafts.remove(key);
      },
    ),
  );
  const active = useRef(true);
  const initialized = useRef(false);
  const locking = useRef(false);
  const timer = useRef<number | undefined>(undefined);

  function error(e: unknown) {
    if (!active.current) return;
    setConflict(e instanceof APIError && e.status === 409);
    setFailure(e instanceof Error ? e.message : '保存失败，请稍后重试。');
    setStatus(protectedLocally.current ? '尚未同步' : '保存失败');
  }
  async function sync() {
    if (!queue.dirty() || locking.current || !active.current) return;
    setStatus('保存中…');
    try {
      await queue.flush(false);
      if (!active.current) return;
      setStatus(queue.dirty() ? '正在编辑' : '已保存');
      setFailure('');
    } catch (e) {
      error(e);
    }
  }
  function edit(value: Sheet) {
    if (record.report || locking.current || stale || conflict) return;
    queue.edit(value);
    setSheet(value);
    setStatus(protectedLocally.current ? '正在编辑' : '正在同步，请勿关闭');
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void sync(), 550);
  }
  useEffect(() => {
    active.current = true;
    if (!initialized.current) {
      initialized.current = true;
      if (resume.restored) queue.edit(resume.data);
      else if (!resume.stale && !resume.archived) drafts.remove(key);
    }
    if (queue.dirty()) timer.current = window.setTimeout(() => void sync(), 400);
    const warn = (e: BeforeUnloadEvent) => {
      if (queue.dirty() || locking.current) e.preventDefault();
    };
    const background = () => {
      if (document.hidden) void sync();
    };
    window.addEventListener('beforeunload', warn);
    document.addEventListener('visibilitychange', background);
    return () => {
      active.current = false;
      window.clearTimeout(timer.current);
      window.removeEventListener('beforeunload', warn);
      document.removeEventListener('visibilitychange', background);
    };
  }, []);

  async function exclusive(work: () => Promise<void>) {
    if (locking.current) return;
    locking.current = true;
    window.clearTimeout(timer.current);
    setLocked(true);
    setFailure('');
    try {
      await work();
    } catch (e) {
      error(e);
    } finally {
      locking.current = false;
      if (active.current) setLocked(false);
    }
  }
  const finish = (submit: boolean, onDone: (next?: Attempt) => void) =>
    exclusive(async () => {
      const next = await queue.flush(submit);
      if (!active.current) return;
      if (next?.report) setRecord(next);
      setStatus('已保存');
      onDone(next);
    });
  const selfCheck = (checks: number[]) =>
    exclusive(async () => {
      const updated = await api<Attempt>(url + '/self-check', 'PUT', { version: record.version, checks });
      if (active.current) setRecord(updated);
    });
  const resolve = (useLocal: boolean) => {
    if (!stale) return;
    if (useLocal) {
      queue.edit(stale);
      setSheet(stale);
      void sync();
    } else drafts.remove(key);
    setStale(undefined);
  };
  function clearArchive() {
    if (archived && drafts.remove(key)) setArchived(undefined);
  }
  return {
    record,
    sheet,
    edit,
    locked,
    failure,
    conflict,
    stale,
    archived,
    clearArchive,
    status,
    finish,
    selfCheck,
    sync,
    resolve,
    pending: queue.dirty(),
    localSafe: protectedLocally.current,
  };
}
