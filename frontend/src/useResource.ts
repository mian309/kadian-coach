import { useCallback, useEffect, useState } from 'react';
import { api } from './api';

// Only use inside the current account tree. api() also checks for identity
// changes after the response. Ignore responses from superseded reads.
export function useResource<T>(path: string, enabled = true) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => {
    setError('');
    setData(undefined);
    setRevision(r => r + 1);
  }, []);
  useEffect(() => {
    if (!enabled || data !== undefined) return;
    let active = true;
    void api<T>(path).then(result => {
      if (active) setData(result);
    }).catch(e => {
      if (active) setError(e instanceof Error ? e.message : '暂时无法加载，请重试。');
    });
    return () => { active = false; };
  }, [path, enabled, revision, data]);
  return { data, setData, reload, error };
}
