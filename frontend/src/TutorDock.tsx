import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent,
  type ReactNode,
} from 'react';
import {
  ArrowUp,
  Camera,
  Image as ImageIcon,
  History,
  PenLine,
  ChevronLeft,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Lightbulb,
  LoaderCircle,
  Maximize2,
  MessageCirclePlus,
  Minimize2,
  Minus,
  PencilLine,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { api } from './api';
import { MathBlock } from './components';
import { makeRequest, tokens, questionLines, type Mode, type Topic } from './aiChat';
import {
  ChatArchive,
  empty,
  fresh,
  labels as label,
  snapshot,
  type SavedChat,
  type Thread,
} from './chatHistory';
import { useChatSync } from './ChatSyncProvider';
import { ChatHistoryPanel } from './ChatHistoryPanel';
import { ChatCapture } from './ChatCapture';
import { choosePhoto } from './writing';
import './ai-chat.css';

type Options = {
  available: boolean;
  provider: string;
  model: string;
  remaining: number;
  daily_limit: number;
};
type Reply = Options & { answer: string; truncated: boolean };
const tips = {
  free: ['矩阵的秩，能用直观的例子讲吗？', '什么时候两个向量线性相关？', '给我出一道行列式易错题'],
  problem: ['这道题第一步怎么想？', '应该用哪个知识点？', '给一点提示，先别说答案'],
  steps: ['帮我检查哪一步最先出错', '沿着我的思路，下一步怎么写？', '为什么这一步可以这样变换？'],
};

function Bubble({
  open,
  pending,
  unread,
  hidden,
  paper,
}: {
  open: () => void;
  pending: boolean;
  unread: boolean;
  hidden: boolean;
  paper: boolean;
}) {
  const drag = useRef<{ x: number; y: number; left: number; top: number; active: boolean } | null>(null);
  const [pos, move] = useState<{ left: boolean; top: number }>();
  const ignore = useRef(false);
  function down(e: PointerEvent<HTMLButtonElement>) {
    if (e.button !== 0 || !e.isPrimary) return;
    ignore.current = false;
    const rect = e.currentTarget.getBoundingClientRect();
    drag.current = { x: e.clientX, y: e.clientY, left: rect.left, top: rect.top, active: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  }
  function slide(e: PointerEvent<HTMLButtonElement>) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    const dx = e.clientX - d.x,
      dy = e.clientY - d.y;
    if (!d.active && Math.hypot(dx, dy) < 7) return;
    d.active = true;
    const left = Math.max(8, Math.min(innerWidth - 64, d.left + dx));
    const top = Math.max(62, Math.min(innerHeight - 146, d.top + dy));
    Object.assign(e.currentTarget.style, {
      left: left + 'px',
      right: 'auto',
      top: top + 'px',
      bottom: 'auto',
    });
  }
  function finish(e: PointerEvent<HTMLButtonElement>) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    if (d.active) {
      const { left, top } = e.currentTarget.getBoundingClientRect();
      ignore.current = true;
      move({ left: left + 28 < innerWidth / 2, top: Math.round(top) });
      e.currentTarget.style.left = '';
      e.currentTarget.style.right = '';
      e.currentTarget.style.top =
        'clamp(62px, ' + Math.round(top) + 'px, calc(100dvh - 150px - env(safe-area-inset-bottom)))';
    }
    drag.current = null;
  }
  return (
    <button
      type="button"
      aria-label="打开 AI 答疑"
      aria-haspopup="dialog"
      title="AI 答疑 · 拖动可换位置"
      hidden={hidden}
      className={'chat-fab' + (paper ? ' on-paper' : '') + (pos?.left ? ' dock-left' : '')}
      style={
        pos
          ? {
              top: 'clamp(62px, ' + pos.top + 'px, calc(100dvh - 150px - env(safe-area-inset-bottom)))',
              bottom: 'auto',
            }
          : undefined
      }
      onPointerDown={down}
      onPointerMove={slide}
      onPointerUp={finish}
      onPointerCancel={finish}
      onClick={(e) => {
        if (e.detail === 0 || !ignore.current) open();
        ignore.current = false;
      }}
    >
      <span aria-hidden="true">
        AI
        <Sparkles size={13} strokeWidth={2.3} />
      </span>
      {pending ? (
        <LoaderCircle className="spin chat-dot" size={20} aria-label="正在回复" />
      ) : unread ? (
        <i className="chat-dot" aria-label="有新回复" />
      ) : null}
    </button>
  );
}

function QuestionText({ text, original = false }: { text: string; original?: boolean }) {
  const lines = questionLines(text);
  if (!lines.some((row) => row.formula)) return <>{text}</>;
  return (
    <>
      {lines.map(({ text: line, formula }, i) => (
        <span className="chat-question-line" key={i}>
          {formula ? <MathBlock value={formula} /> : line || <br />}
        </span>
      ))}
      {original && (
        <details className="chat-verbatim">
          <summary>核对发送原文</summary>
          <p>{text}</p>
        </details>
      )}
    </>
  );
}

function ResponseText({ text }: { text: string }) {
  const [copy, setCopy] = useState('');
  return (
    <div className="chat-reply">
      <div>
        {tokens(text).map((t, i) =>
          t.type === 'text' ? (
            t.value
          ) : t.type === 'bold' ? (
            <strong key={i}>{t.value}</strong>
          ) : (
            <MathBlock key={i} inline={t.type === 'inline'} value={t.value} />
          ),
        )}
      </div>
      <button
        type="button"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            setCopy('已复制');
          } catch {
            setCopy('请长按正文复制');
          }
        }}
      >
        {copy === '已复制' ? <Check size={14} /> : <Copy size={14} />}
        {copy || '复制回答'}
      </button>
    </div>
  );
}

function TopicPreview({ topic, mode }: { topic: Topic; mode: Mode }) {
  return (
    <div className="chat-preview">
      <p>{topic.prompt}</p>
      {topic.latex && <MathBlock value={topic.latex} />}
      {topic.parts.map((p, i) => (p ? <p key={i}>{p}</p> : null))}
      {mode === 'steps' && (
        <ol>
          {topic.steps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
      )}
    </div>
  );
}

function ChatWindow({
  children,
  close,
  wide,
  shown,
}: {
  shown: boolean;
  children: ReactNode;
  close: () => void;
  wide: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    if (!shown) return;
    const node = dialog.current!;
    const viewport = window.visualViewport;
    function resize() {
      const height = viewport?.height ?? window.innerHeight;
      node.dataset.compact = String(height <= 510);
      node.style.setProperty('--chat-space', height + 'px');
      node.style.setProperty('--chat-offset', (viewport?.offsetTop || 0) + 'px');
    }
    resize();
    node.showModal();
    viewport?.addEventListener('resize', resize);
    viewport?.addEventListener('scroll', resize);
    window.addEventListener('resize', resize);
    return () => {
      viewport?.removeEventListener('resize', resize);
      viewport?.removeEventListener('scroll', resize);
      window.removeEventListener('resize', resize);
      node.close();
    };
  }, [shown]);
  return (
    <dialog
      ref={dialog}
      className={'tutor-window' + (wide ? ' expanded' : '')}
      aria-label="AI 答疑"
      onCancel={(e) => {
        e.preventDefault();
        e.stopPropagation();
        close();
      }}
      onClick={(e) => {
        e.stopPropagation();
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="chat-sheet">{children}</div>
    </dialog>
  );
}

export function TutorDock({
  topic: currentTopic,
  archiveKey,
  hidden = false,
  paper = false,
}: {
  topic?: Topic;
  archiveKey: string;
  hidden?: boolean;
  paper?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [wide, setWide] = useState(false);
  const [options, setOptions] = useState<Options>();
  const [statusError, setStatusError] = useState('');
  const [reload, setReload] = useState(0);
  const [reading, setReading] = useState(false);
  const [selected, select] = useState<Mode>();
  const archive = useMemo(() => new ChatArchive(archiveKey), [archiveKey]);
  const [initial] = useState(() => (currentTopic ? undefined : archive.resume()));
  const [threads, setThreads] = useState(() => {
    const rows = fresh();
    if (initial?.mode === 'free') rows.free = initial;
    return rows;
  });
  const [recalled, recall] = useState<Thread | undefined>(initial?.topic ? initial : undefined);
  const [capture, setCapture] = useState<File | 'ink'>();
  const picker = useRef<HTMLInputElement>(null);
  const topic = recalled ? recalled.topic : currentTopic;
  const [linkProblem, setLinkProblem] = useState(true);
  const [panel, show] = useState<'consent' | 'preview' | 'clear' | 'history'>();
  const [sending, setSending] = useState<Mode>();
  const [unread, setUnread] = useState<Mode>();
  const sync = useChatSync();
  useEffect(() => {
    if (!open || sending) return;
    sync.run();
    const poll = window.setInterval(() => {
      if (!document.hidden) sync.run();
    }, 15000);
    return () => window.clearInterval(poll);
  }, [open, sending, sync.run, panel === 'history']);
  const request = useRef(0);
  const readingId = useRef(0);
  const visible = useRef(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const lastTopic = useRef(currentTopic?.key);
  const hasSteps = !!topic?.steps.length;
  const liveMode = !currentTopic
    ? 'free'
    : selected === 'steps' && !currentTopic.steps.length
      ? 'problem'
      : (selected ?? (currentTopic.steps.length ? 'steps' : 'problem'));
  const mode: Mode = recalled?.mode ?? liveMode;
  // Widening to include the student's first step can continue a question-only
  // discussion. Narrowing the scope must never carry earlier step-based replies.
  const thread =
    recalled ??
    (linkProblem && mode === 'steps' && !threads.steps.turns.length
      ? { ...threads.steps, turns: threads.problem.turns }
      : threads[mode]);
  const payload = makeRequest(mode, topic, thread.turns, thread.draft);
  const signature = JSON.stringify(payload.context ?? null);
  const tooLong =
    !!payload.context &&
    (payload.context.steps.length > 30 || payload.context.steps.reduce((n, s) => n + s.length, 0) > 3000);
  const needsConsent = thread.approved !== signature;
  const unavailable = reading || !options?.available || !options.remaining;
  const disabled = !!sending || unavailable || tooLong || !payload.question;
  const revisiting = thread.turns.length > 0;
  function put(row: Thread) {
    if (recalled) recall(row);
    setThreads((prev) => (prev[row.mode].id === row.id ? { ...prev, [row.mode]: row } : prev));
  }
  function edit(fields: Partial<Thread>) {
    const original = recalled ?? threads[mode];
    const row = archive.save({ ...original, topic: original.topic ?? snapshot(mode, topic), ...fields });
    if (row.id !== original.id && !recalled) setThreads((prev) => ({ ...prev, [mode]: row }));
    else put(row);
  }
  function resume(row: SavedChat) {
    archive.focus(row.id);
    if (row.mode === 'free') {
      select('free');
      setThreads((prev) => ({ ...prev, free: row }));
      recall(undefined);
    } else recall(row);
    show(undefined);
    setUnread(undefined);
  }
  function forget(id: string) {
    setThreads((prev) => {
      if (id === 'all') return fresh();
      const copy = { ...prev };
      for (const m of Object.keys(copy) as Mode[]) if (copy[m].id === id) copy[m] = empty(m);
      return copy;
    });
    if (id === 'all' || id === recalled?.id) recall(undefined);
    if (id === 'all' || id === thread.id) {
      archive.focus('');
      setUnread(undefined);
      setLinkProblem(false);
    }
  }
  // A paper and the main page have separate docks. Respect deletions from
  // both docks and other tabs, also when an answer is still in flight.
  useEffect(() => {
    function removed(id: string) {
      if (id === 'all' || thread.id === id) {
        request.current++;
        setSending(undefined);
        setCapture(undefined);
        show((old) => (old === 'history' ? old : undefined));
      }
      forget(id);
    }
    function local(e: Event) {
      const { key, id } = (e as CustomEvent<{ key: string; id: string }>).detail;
      if (key === archiveKey) removed(id);
    }
    function updated(id: string) {
      const row = archive.list().chats.find((c) => c.id === id);
      if (!row) return;
      if (thread.id === id) {
        request.current++;
        setSending(undefined);
        show((old) => (old === 'history' ? old : undefined));
      }
      setThreads((prev) => (prev[row.mode].id === id ? { ...prev, [row.mode]: row } : prev));
      recall((prev) => (prev?.id === id ? row : prev));
    }
    function imported(e: Event) {
      const { key, id } = (e as CustomEvent).detail;
      if (key === archiveKey) updated(id);
    }
    function elsewhere(e: StorageEvent) {
      if (e.storageArea !== localStorage) return;
      if (e.newValue !== null) {
        if (e.key?.startsWith(archiveKey) && /^[0-9a-f]{32}$/.test(e.key.slice(archiveKey.length)))
          updated(e.key.slice(archiveKey.length));
        return;
      }
      if (e.key === null) removed('all');
      else if (e.key.startsWith(archiveKey)) removed(e.key.slice(archiveKey.length));
    }
    window.addEventListener('coach-chat-updated', imported);
    window.addEventListener('coach-chat-removed', local);
    window.addEventListener('storage', elsewhere);
    return () => {
      window.removeEventListener('coach-chat-updated', imported);
      window.removeEventListener('coach-chat-removed', local);
      window.removeEventListener('storage', elsewhere);
    };
  }, [archiveKey, thread.id, recalled?.id]);
  function startFresh() {
    if (recalled) {
      recall(undefined);
      select('free');
    }
    if (mode === 'steps') setLinkProblem(false);
    const next = recalled ? 'free' : mode;
    setThreads((prev) => ({ ...prev, [next]: empty(next) }));
    archive.focus('');
    setUnread(undefined);
    show(undefined);
  }
  const close = () => {
    visible.current = false;
    setOpen(false);
    show(undefined);
  };
  useEffect(
    () => () => {
      request.current++;
      readingId.current++;
    },
    [],
  );
  useLayoutEffect(() => {
    if (currentTopic?.key === lastTopic.current) return;
    lastTopic.current = currentTopic?.key;
    recall(undefined);
    setCapture(undefined);
    setThreads((old) => ({ ...old, problem: empty('problem'), steps: empty('steps') }));
    setLinkProblem(true);
    select(undefined);
    if (sending && sending !== 'free') {
      request.current++;
      setSending(undefined);
    }
    if (unread !== 'free') setUnread(undefined);
    show(undefined);
  }, [currentTopic?.key]);
  useEffect(() => {
    if (!open || sending) return;
    const current = ++readingId.current;
    setReading(true);
    setStatusError('');
    api<Options>('/ai-chat')
      .then((o) => {
        if (current === readingId.current) setOptions(o);
      })
      .catch((e) => {
        if (current === readingId.current) {
          setOptions(undefined);
          setStatusError(e.message);
        }
      })
      .finally(() => {
        if (current === readingId.current) setReading(false);
      });
    return () => {
      readingId.current++;
    };
  }, [open, reload]);
  useLayoutEffect(() => {
    const box = list.current;
    if (!box) return;
    if (panel) box.scrollTop = 0;
    else if (sending || thread.error) box.scrollTop = box.scrollHeight;
    else if (thread.turns.length) {
      const last = box.querySelector('.chat-stream > div:last-child .chat-reply');
      if (last) box.scrollTop += last.getBoundingClientRect().top - box.getBoundingClientRect().top - 12;
    }
  }, [open, mode, panel, capture, thread.id, thread.turns.length, sending, thread.error]);
  useLayoutEffect(() => {
    if (!input.current) return;
    input.current.style.height = 'auto';
    input.current.style.height = Math.min(input.current.scrollHeight, 110) + 'px';
  }, [open, mode, panel, capture, thread.draft]);

  function pick(next: Mode) {
    if (sending) return;
    select(next);
    archive.focus(threads[next].id);
    show(undefined);
    if (unread === next) setUnread(undefined);
  }
  function submit() {
    if (disabled) return;
    if (needsConsent) {
      input.current?.blur();
      show('consent');
      return;
    }
    void send();
  }
  async function send() {
    if (disabled) return;
    const id = ++request.current;
    const target = mode;
    setSending(target);
    show(undefined);
    const pending = archive.save({ ...thread, error: '', topic: snapshot(mode, topic, true) });
    put(pending);
    input.current?.blur();
    try {
      const result = await api<Reply>('/ai-chat', 'POST', payload);
      const turn = { question: payload.question, answer: result.answer, truncated: result.truncated };
      const done = {
        ...pending,
        draft: '',
        turns: [...thread.turns, turn].slice(-20),
        approved: signature,
      };
      // A completed answer can outlive the exercise view. Only update a
      // previously stored, still-current record, never recreate deleted data.
      if (id !== request.current) {
        if (pending.modified) archive.save(done, false);
        return;
      }
      put(archive.save(done));
      setOptions(result);
      if (!visible.current) setUnread(target);
    } catch (e) {
      if (id !== request.current) return;
      put({ ...pending, error: e instanceof Error ? e.message : '未收到回答，请检查网络。' });
      setReload((n) => n + 1);
    } finally {
      if (id === request.current) setSending(undefined);
    }
  }

  const allowed = topic
    ? hasSteps
      ? (['free', 'problem', 'steps'] as const)
      : (['free', 'problem'] as const)
    : (['free'] as const);
  const waiting = !!sending && sending === mode;
  const scope =
    mode === 'free'
      ? '只发送你的提问'
      : mode === 'problem'
        ? '附上本题题干'
        : '附上题干和 ' + topic?.steps.length + ' 步文字';
  const prior = payload.history.length;
  return (
    <>
      <Bubble
        open={() => {
          const target = sending ?? unread;
          if (target && allowed.some((m) => m === target)) {
            select(target);
            setUnread(undefined);
          }
          if (!currentTopic && !recalled && !target && !thread.modified && !thread.draft) {
            const latest = archive.resume();
            if (latest) resume(latest);
          }
          visible.current = true;
          setOpen(true);
        }}
        hidden={open || hidden}
        paper={paper}
        pending={!!sending}
        unread={!!unread}
      />
      {(open || capture) && (
        <ChatWindow shown={open} close={close} wide={wide || !!capture}>
          <header className="chat-top">
            <span className="chat-emblem">
              <Sparkles size={19} />
            </span>
            <div>
              <h2>AI 答疑</h2>
              <small>
                {options?.available
                  ? 'DeepSeek · 今日还可问 ' + options.remaining + ' 次'
                  : reading
                    ? '正在连接…'
                    : '卡点教练'}
              </small>
            </div>
            {!capture && (
              <>
                <button
                  aria-label="历史对话"
                  title="历史对话"
                  disabled={!!sending}
                  onClick={() => show(panel === 'history' ? undefined : 'history')}
                >
                  <History size={21} />
                </button>
                <button
                  aria-label="新对话"
                  title="新对话"
                  disabled={!!sending}
                  onClick={() => {
                    if (revisiting || thread.draft) show('clear');
                    else startFresh();
                  }}
                >
                  <MessageCirclePlus size={20} />
                </button>
                <button aria-label={wide ? '还原窗口' : '展开窗口'} onClick={() => setWide((v) => !v)}>
                  {wide ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
                </button>
              </>
            )}
            <button aria-label="收起 AI 答疑" onClick={close}>
              <Minus size={22} />
            </button>
          </header>
          {capture ? (
            <ChatCapture
              source={capture}
              remaining={800 - thread.draft.trimEnd().length - (thread.draft.trim() ? 1 : 0)}
              dismiss={() => setCapture(undefined)}
              append={(text) => {
                const draft = [thread.draft.trimEnd(), text].filter(Boolean).join('\n');
                edit({ draft, approved: undefined, error: '' });
                setCapture(undefined);
                requestAnimationFrame(() => input.current?.focus());
              }}
            />
          ) : panel === 'history' ? (
            <ChatHistoryPanel
              archive={archive}
              active={thread.id}
              resume={resume}
              onDelete={(id) =>
                window.dispatchEvent(
                  new CustomEvent('coach-chat-removed', { detail: { key: archiveKey, id } }),
                )
              }
              back={() => show(undefined)}
            />
          ) : (
            <>
              {!panel && topic && (
                <div className="chat-options">
                  {recalled ? (
                    <button
                      className="chat-return"
                      onClick={() => {
                        recall(undefined);
                        archive.focus(threads[liveMode].id);
                      }}
                      disabled={!!sending}
                    >
                      <ChevronLeft size={16} />
                      返回当前对话
                    </button>
                  ) : (
                    <div className="chat-modes" role="group" aria-label="提问范围">
                      {allowed.map((m) => (
                        <button
                          type="button"
                          key={m}
                          aria-pressed={m === mode}
                          disabled={!!sending}
                          onClick={() => pick(m)}
                        >
                          {label[m]}
                        </button>
                      ))}
                    </div>
                  )}
                  {mode !== 'free' && (
                    <button className="chat-scope" onClick={() => show('preview')}>
                      <BookOpen size={16} />
                      <span>
                        {recalled ? '历史题 · ' : ''}
                        {topic.title}
                      </span>
                      <b>
                        {mode === 'steps' && topic.steps.length ? topic.steps.length + ' 步' : '仅题干'} ·
                        预览
                      </b>
                      <ChevronRight size={15} />
                    </button>
                  )}
                  {topic.unconfirmed && mode !== 'free' && <small>识别稿尚未确认，暂时只带题目。</small>}
                </div>
              )}
              <div className="chat-body" ref={list} tabIndex={0}>
                {panel === 'clear' ? (
                  <div className="chat-info">
                    <h3>开始新对话？</h3>
                    <p>
                      {thread.warning
                        ? '当前记录保存失败，继续会丢失未保存内容，请先复制。'
                        : '旧对话仍可在历史中查看，新对话从空白开始。'}
                      不影响作答原稿。
                    </p>
                  </div>
                ) : panel ? (
                  <div className="chat-info">
                    <h3>{panel === 'preview' ? '本次附带的内容' : '发送给 UniPortAI · DeepSeek'}</h3>
                    {panel === 'consent' && (
                      <>
                        <h4>你的问题</h4>
                        <div className="chat-quote">
                          <QuestionText text={payload.question} original />
                        </div>
                      </>
                    )}
                    {mode !== 'free' && topic && (
                      <>
                        <h4>{scope}</h4>
                        <TopicPreview topic={topic} mode={mode} />
                      </>
                    )}
                    {prior > 0 && (
                      <details>
                        <summary>还会附上最近 {prior} 轮问答</summary>
                        {payload.history.map((t, i) => (
                          <div className="chat-quote" key={i}>
                            <strong>
                              <QuestionText text={t.question} />
                            </strong>
                            <p>{t.answer}</p>
                          </div>
                        ))}
                      </details>
                    )}
                    <p>不附带原图、账号或其他题目。请先去掉姓名、学号等隐私信息。</p>
                    <p>
                      {sync.enabled
                        ? '问答、输入草稿和已确认的步骤会同步到学习服务器。'
                        : '对话保存在本机。'}
                      可在历史中删除。服务商按其条款处理文字。AI
                      回答仅供参考，不参与判分。发送失败也可能计次。
                    </p>
                  </div>
                ) : (
                  <>
                    {!revisiting && !waiting && (
                      <div className="chat-start">
                        <div className="chat-motif" aria-hidden="true">
                          ∑<span>λ</span>
                        </div>
                        <h3>
                          {mode === 'free'
                            ? '想弄懂什么？'
                            : mode === 'problem'
                              ? '这道题，从哪儿入手？'
                              : '卡在哪一步了？'}
                        </h3>
                        <p>
                          {mode === 'free'
                            ? '可以聊概念、问解法，也可以让我举个例子。'
                            : mode === 'problem'
                              ? '我可以根据题干提示思路，暂时不看你的作答。'
                              : '我会结合你写下的文字，沿着你的思路讲。'}
                        </p>
                        <div className="chat-ideas">
                          {tips[mode].map((s, i) => (
                            <button
                              key={s}
                              disabled={!!sending || thread.draft.length + s.length + 1 > 800}
                              onClick={() => {
                                edit({
                                  draft: [thread.draft.trimEnd(), s].filter(Boolean).join('\n'),
                                  error: '',
                                });
                                input.current?.focus();
                              }}
                            >
                              {i === 0 ? (
                                <Lightbulb size={16} />
                              ) : i === 1 ? (
                                <PencilLine size={16} />
                              ) : (
                                <BookOpen size={16} />
                              )}
                              <span>{s}</span>
                              <ChevronRight size={15} />
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                    <div className="chat-stream" role="log" aria-label="问答记录" aria-live="polite">
                      {thread.turns.map((t, i) => (
                        <div key={i + '-' + t.question}>
                          <div className="chat-question">
                            <QuestionText text={t.question} />
                          </div>
                          <ResponseText text={t.answer} />
                          {t.truncated && <small>回答达到长度上限，可以继续追问。</small>}
                        </div>
                      ))}
                      {waiting && (
                        <>
                          <div className="chat-question">
                            <QuestionText text={payload.question} />
                          </div>
                          <p className="chat-wait">
                            <LoaderCircle className="spin" size={17} />
                            正在思考，可以先收起继续做题
                          </p>
                        </>
                      )}
                    </div>
                    {thread.error && (
                      <div className="chat-warning" role="alert">
                        {thread.error} 已保留问题。
                      </div>
                    )}
                    {revisiting && !sending && (
                      <button className="chat-continue" onClick={() => input.current?.focus()}>
                        继续追问 <ChevronDown size={14} />
                      </button>
                    )}
                  </>
                )}
              </div>
              {panel ? (
                <div className="chat-bottom chat-confirm">
                  <button onClick={() => show(undefined)}>
                    {panel === 'consent' ? '返回修改' : panel === 'clear' ? '取消' : '返回对话'}
                  </button>
                  {panel === 'consent' && (
                    <button className="chat-primary" disabled={disabled} onClick={() => void send()}>
                      确认发送
                    </button>
                  )}
                  {panel === 'clear' && (
                    <button className="chat-primary" onClick={startFresh}>
                      {thread.warning ? '仍然新建' : '保留并新建'}
                    </button>
                  )}
                </div>
              ) : (
                <div className="chat-bottom">
                  {statusError ||
                  (!reading && options && !options.available) ||
                  (!reading && options?.available && !options.remaining) ? (
                    <div className="chat-warning" role="status">
                      <span>
                        {statusError ||
                          (options?.available
                            ? '今日答疑额度已用完，明天再来。'
                            : '当前学习服务未开启 AI 答疑。')}
                      </span>
                      <button onClick={() => setReload((n) => n + 1)} disabled={reading}>
                        <RotateCcw size={15} />
                        刷新
                      </button>
                    </div>
                  ) : null}
                  {tooLong && (
                    <div className="chat-warning">步骤超过 3000 字或 30 行。请切到「只带题目」。</div>
                  )}
                  {thread.warning && (
                    <div className="chat-warning" role="alert">
                      {thread.warning}
                    </div>
                  )}
                  <div className="chat-tools">
                    <input
                      aria-label="答疑图片"
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      hidden
                      ref={picker}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        e.target.value = '';
                        if (file) setCapture(file);
                      }}
                    />
                    <button
                      disabled={!!sending}
                      onClick={() => choosePhoto(picker.current, true)}
                      aria-label="拍照提问"
                    >
                      <Camera size={18} />
                      拍照
                    </button>
                    <button
                      disabled={!!sending}
                      onClick={() => choosePhoto(picker.current, false)}
                      aria-label="从相册提问"
                    >
                      <ImageIcon size={17} />
                      相册
                    </button>
                    <button
                      disabled={!!sending}
                      onClick={() => setCapture('ink')}
                      aria-label="手写公式提问"
                    >
                      <PenLine size={17} />
                      手写
                    </button>
                    <button
                      className="chat-saved"
                      disabled={!!sending}
                      onClick={() => show('history')}
                      aria-label="查看答疑历史"
                    >
                      {thread.warning
                        ? '未保存'
                        : sync.enabled
                          ? sync.status === 'synced'
                            ? '已同步'
                            : '待同步'
                          : thread.modified
                            ? '已存本机'
                            : '本机历史'}
                      <ChevronRight size={14} />
                    </button>
                  </div>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      submit();
                    }}
                  >
                    <textarea
                      ref={input}
                      rows={1}
                      aria-label="输入你的问题"
                      maxLength={800}
                      value={thread.draft}
                      placeholder={revisiting ? '还有哪里不明白？' : '输入你的问题…'}
                      disabled={!!sending}
                      onChange={(e) => edit({ draft: e.target.value, error: '' })}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.nativeEvent.isComposing && (e.ctrlKey || e.metaKey)) {
                          e.preventDefault();
                          submit();
                        }
                      }}
                    />
                    <button
                      className="chat-send"
                      type="submit"
                      aria-label={thread.error ? '重新发送问题' : '发送问题'}
                      disabled={disabled}
                    >
                      {waiting ? <LoaderCircle size={20} className="spin" /> : <ArrowUp size={21} />}
                    </button>
                  </form>
                  <div className="chat-footnote">
                    {thread.draft.length > 650 && <b>{thread.draft.length}/800 · </b>}
                    {needsConsent
                      ? '发送前可确认内容'
                      : '发送即同意交给 UniPortAI' + (prior ? '，含最近 ' + prior + ' 轮' : '')}{' '}
                    · AI 不计分
                  </div>
                </div>
              )}
            </>
          )}
        </ChatWindow>
      )}
    </>
  );
}
