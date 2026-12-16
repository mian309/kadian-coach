import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { api } from './api';
import { ChatArchive } from './chatHistory';
import { HistorySync, type Action, type Manifest, type State } from './chatSync';

type Controls = State & { run: (op?: Action) => void };
const guest: State = { status: 'guest', enabled: false };
const Context = createContext<Controls>({ ...guest, run: () => {} });
export const useChatSync = () => useContext(Context);

export function ChatSyncProvider({
  prefix,
  owner,
  children,
}: {
  prefix: string;
  owner?: string;
  children: ReactNode;
}) {
  const engine = useRef<HistorySync | null>(null);
  const [last, display] = useState<{ prefix: string; state: State }>();
  const state: State = !owner
    ? guest
    : last?.prefix === prefix
      ? last.state
      : { status: 'checking', enabled: false };
  const run = useCallback((op?: Action) => void engine.current?.run(op), []);
  useEffect(() => {
    if (!owner || !prefix) return;
    const service = new HistorySync(
      new ChatArchive(prefix),
      owner,
      (since, change) =>
        api<Manifest>(
          '/ai-chat/history' + (change ? '' : '?since=' + since),
          change ? 'PUT' : 'GET',
          change,
        ),
      (state) => display({ prefix, state }),
    );
    engine.current = service;
    const edited = (e: Event) => {
      const info = (e as CustomEvent).detail;
      if (info.prefix === prefix) service.edited(info.deleted);
    };
    const refresh = () => {
      if (document.hidden) service.flush();
      else run();
    };
    window.addEventListener('coach-chat-edit', edited);
    window.addEventListener('online', refresh);
    document.addEventListener('visibilitychange', refresh);
    run();
    return () => {
      engine.current = null;
      service.stop();
      window.removeEventListener('coach-chat-edit', edited);
      window.removeEventListener('online', refresh);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, [prefix, owner, run]);
  return <Context.Provider value={{ ...state, run }}>{children}</Context.Provider>;
}
