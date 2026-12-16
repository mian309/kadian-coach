import { useEffect, useLayoutEffect, useRef, useState, type PointerEvent, type ReactNode } from 'react';
import {
  ArrowUp,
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
import { makeRequest, tokens, type Mode, type Topic, type Turn } from './aiChat';
import './ai-chat.css';

type Options = {
  available: boolean;
  provider: string;
  model: string;
  remaining: number;
  daily_limit: number;
};
type Reply = Options & { answer: string; truncated: boolean };
type Thread = { turns: Turn[]; draft: string; approved?: string; error?: string };
const empty = (): Thread => ({ turns: [], draft: '' });
const label = { free: '自由提问', problem: '只带题目', steps: '题目和步骤' };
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

function ChatWindow({ children, close, wide }: { children: ReactNode; close: () => void; wide: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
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
  }, []);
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
  topic,
  hidden = false,
  paper = false,
}: {
  topic?: Topic;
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
  const [threads, setThreads] = useState(() => ({ free: empty(), problem: empty(), steps: empty() }));
  const [linkProblem, setLinkProblem] = useState(true);
  const [panel, show] = useState<'consent' | 'preview' | 'clear'>();
  const [sending, setSending] = useState<Mode>();
  const [unread, setUnread] = useState<Mode>();
  const request = useRef(0);
  const readingId = useRef(0);
  const visible = useRef(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const lastTopic = useRef(topic?.key);
  const hasSteps = !!topic?.steps.length;
  const mode: Mode = !topic
    ? 'free'
    : selected === 'steps' && !hasSteps
      ? 'problem'
      : (selected ?? (hasSteps ? 'steps' : 'problem'));
  // Widening to include the student's first step can continue a question-only
  // discussion. Narrowing the scope must never carry earlier step-based replies.
  const thread =
    linkProblem && mode === 'steps' && !threads.steps.turns.length
      ? { ...threads.steps, turns: threads.problem.turns }
      : threads[mode];
  const payload = makeRequest(mode, topic, thread.turns, thread.draft);
  const signature = JSON.stringify(payload.context ?? null);
  const tooLong =
    !!payload.context &&
    (payload.context.steps.length > 30 || payload.context.steps.reduce((n, s) => n + s.length, 0) > 3000);
  const needsConsent = thread.approved !== signature;
  const unavailable = reading || !options?.available || !options.remaining;
  const disabled = !!sending || unavailable || tooLong || !payload.question;
  const revisiting = thread.turns.length > 0;
  const change = (key: Mode, fields: Partial<Thread>) =>
    setThreads((old) => ({ ...old, [key]: { ...old[key], ...fields } }));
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
    if (!topic || topic.key === lastTopic.current) return;
    lastTopic.current = topic.key;
    setThreads((old) => ({ ...old, problem: empty(), steps: empty() }));
    setLinkProblem(true);
    select(undefined);
    if (sending && sending !== 'free') {
      request.current++;
      setSending(undefined);
    }
    if (unread !== 'free') setUnread(undefined);
    show(undefined);
  }, [topic?.key]);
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
  }, [open, mode, panel, thread.turns.length, sending, thread.error]);
  useLayoutEffect(() => {
    if (!input.current) return;
    input.current.style.height = 'auto';
    input.current.style.height = Math.min(input.current.scrollHeight, 110) + 'px';
  }, [open, mode, panel, thread.draft]);

  function pick(next: Mode) {
    if (sending) return;
    select(next);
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
    change(target, { error: '' });
    input.current?.blur();
    try {
      const result = await api<Reply>('/ai-chat', 'POST', payload);
      if (id !== request.current) return;
      const turn = { question: payload.question, answer: result.answer, truncated: result.truncated };
      change(target, { draft: '', turns: [...thread.turns, turn].slice(-20), approved: signature });
      setOptions(result);
      if (!visible.current) setUnread(target);
    } catch (e) {
      if (id !== request.current) return;
      change(target, { error: e instanceof Error ? e.message : '未收到回答，请检查网络。' });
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
          visible.current = true;
          setOpen(true);
        }}
        hidden={open || hidden}
        paper={paper}
        pending={!!sending}
        unread={!!unread}
      />
      {open && (
        <ChatWindow close={close} wide={wide}>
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
            <button
              aria-label="新对话"
              title="新对话"
              disabled={!!sending}
              onClick={() => {
                if (revisiting || thread.draft) show('clear');
                else show(undefined);
              }}
            >
              <MessageCirclePlus size={20} />
            </button>
            <button aria-label={wide ? '还原窗口' : '展开窗口'} onClick={() => setWide((v) => !v)}>
              {wide ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
            </button>
            <button aria-label="收起 AI 答疑" onClick={close}>
              <Minus size={22} />
            </button>
          </header>
          {!panel && topic && (
            <div className="chat-options">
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
              {mode !== 'free' && (
                <button className="chat-scope" onClick={() => show('preview')}>
                  <BookOpen size={16} />
                  <span>{topic.title}</span>
                  <b>{mode === 'steps' ? topic.steps.length + ' 步' : '仅题干'} · 预览</b>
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
                <p>清除「{label[mode]}」中的问答和输入，保留你的作答原稿。</p>
              </div>
            ) : panel ? (
              <div className="chat-info">
                <h3>{panel === 'preview' ? '本次附带的内容' : '发送给 UniPortAI · DeepSeek'}</h3>
                {panel === 'consent' && (
                  <>
                    <h4>你的问题</h4>
                    <p className="chat-quote">{payload.question}</p>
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
                        <b>{t.question}</b>
                        <p>{t.answer}</p>
                      </div>
                    ))}
                  </details>
                )}
                <p>不附带原图、账号或其他题目。请先去掉姓名、学号等隐私信息。</p>
                <p>
                  对话只在当前页面暂存。服务商按其条款处理文字。AI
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
                          disabled={!!sending}
                          onClick={() => {
                            change(mode, { draft: s, error: '' });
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
                      <p className="chat-question">{t.question}</p>
                      <ResponseText text={t.answer} />
                      {t.truncated && <small>回答达到长度上限，可以继续追问。</small>}
                    </div>
                  ))}
                  {waiting && (
                    <>
                      <p className="chat-question">{payload.question}</p>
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
                <button
                  className="chat-primary"
                  onClick={() => {
                    if (mode === 'steps') setLinkProblem(false);
                    setThreads((old) => ({ ...old, [mode]: empty() }));
                    show(undefined);
                  }}
                >
                  清空并新建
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
                  onChange={(e) => change(mode, { draft: e.target.value, error: '' })}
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
        </ChatWindow>
      )}
    </>
  );
}
