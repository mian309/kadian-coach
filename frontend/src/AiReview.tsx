import { useEffect, useRef, useState, type RefObject } from 'react';
import { LoaderCircle, Sparkles } from 'lucide-react';
import { api } from './api';
import './ai-review.css';

import { StepFocus, type PendingAnalysis, type Reply, type ReviewOptions as Options } from './StepAnalysis';

export type ReviewCache = Map<number, Reply>;

type Props = {
  source: 'session' | 'assessment';
  id: string;
  version: number;
  question?: number;
  analyzeSteps?: boolean;
  pending?: PendingAnalysis;
  onLocate?: (index: number) => void;
  cache?: RefObject<ReviewCache>;
};

export default function AiReview({
  source,
  id,
  version,
  question = 0,
  cache,
  analyzeSteps = source === 'session',
  pending,
  onLocate,
}: Props) {
  const area = useRef<HTMLElement>(null);
  const [options, setOptions] = useState<Options>();
  const [reply, setReply] = useState<Reply | undefined>(() => cache?.current.get(question));
  const [busy, setBusy] = useState<'options' | 'send' | undefined>(pending ? 'send' : undefined);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(!!reply || !!pending);
  useEffect(() => {
    if (!pending) return;
    let active = true;
    area.current?.scrollIntoView({ block: 'center' });
    void pending.task.then((result) => {
      if (!active) return;
      if (result instanceof Error) setError(result.message);
      else setReply(result);
      setBusy(undefined);
    });
    return () => {
      active = false;
    };
  }, [pending]);
  useEffect(() => {
    if (!reply?.analysis) return;
    const card = area.current;
    const bounds = card?.getBoundingClientRect();
    // Keep the original line in view after the short loader expands.
    // Don't pull students back if they have scrolled away to work.
    if (card && bounds && bounds.top >= 0 && bounds.top < window.innerHeight - 70)
      card.scrollIntoView({ block: 'start' });
  }, [reply]);
  async function request(send: boolean) {
    if (busy) return;
    setBusy(send ? 'send' : 'options');
    setError('');
    setOpen(true);
    try {
      if (!send) {
        setOptions(await api<Options>('/ai-review'));
      } else if (options?.available && options.remaining > 0) {
        const result = await api<Reply>('/ai-review', 'POST', {
          source,
          id,
          version,
          question,
          consent: true,
          analyze_steps: analyzeSteps,
        });
        cache?.current.set(question, result);
        setReply(result);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '请求失败，请稍后再试。');
      setOptions(undefined);
    } finally {
      setBusy(undefined);
    }
  }
  return (
    <section ref={area} className="ai-review" aria-label="AI 辅助讲解">
      <button
        className="ai-toggle"
        type="button"
        disabled={!!busy}
        aria-expanded={open}
        onClick={() => (open || reply ? setOpen(!open) : void request(false))}
      >
        {busy ? <LoaderCircle className="spin" size={19} /> : <Sparkles size={19} />}
        <span>
          {busy === 'send' ? '正在逐步分析…' : analyzeSteps ? 'AI 分析解题思路' : 'AI 辅助批改与讲解'}
        </span>
        <small>{open ? '收起' : '可选'}</small>
      </button>
      {open && (
        <div className="ai-message" aria-live="polite">
          {busy === 'send' && <p>已提交本题。可以先看上方核验结果。</p>}
          {busy === 'options' && <p>正在读取服务状态，尚未发送作答。</p>}
          {error && (
            <p role="alert">
              {error}{' '}
              <button type="button" className="text-button" onClick={() => void request(false)}>
                重新查看服务状态
              </button>
            </p>
          )}
          {options && !options.available && <p>当前未开启云端 AI。你可以继续查看系统核验和题目解析。</p>}
          {options?.available && !reply && busy !== 'send' && (
            <>
              <strong>{analyzeSteps ? '逐步对照原稿，解释最早的疑点' : '参考意见，不参与判分'}</strong>
              <p>
                确认后，本题题干、
                {source === 'session'
                  ? '已提交的文字步骤、核验状态和过程核对依据（不含追问作答或个人反馈）'
                  : '已提交的答案与过程、分项核验和参考解法'}
                将发送至 {options.provider} 的 {options.model}。不发送原图、账号信息或其他题目。
                {analyzeSteps && source !== 'session' && ' 若系统可直接核对幂公式，本次不发往云端，也不计次数。'}
              </p>
              <p>
                请确保作答中没有姓名、学号等隐私信息。讲解可能有误，离开后不会保存。今天还可请求{' '}
                {options.remaining} 次，失败也可能计次。
              </p>
              <div className="ai-consent">
                <button
                  type="button"
                  className="button secondary"
                  disabled={!!busy}
                  onClick={() => setOpen(false)}
                >
                  暂不发送
                </button>
                <button
                  type="button"
                  className="button primary"
                  disabled={!!busy || !options.remaining}
                  onClick={() => void request(true)}
                >
                  {options.remaining ? '确认发送本题' : '今日次数已用完'}
                </button>
              </div>
            </>
          )}
          {reply && (
            <>
              {reply.analysis && <StepFocus analysis={reply.analysis} onLocate={onLocate} />}
              {reply.analysis?.withheld ? (
                <strong>{reply.analysis.proof?.local_power ? '系统核对 · 本次未发送至云端，不计次数' : '系统核对提示 · 未采用 AI 意见'}</strong>
              ) : (
                <>
                  <strong>AI 参考意见 · 不计分</strong>
                  <p>
                    由 {reply.provider} · {reply.model} 生成，可能有误。请对照系统核验或评分点检查。
                  </p>
                </>
              )}
              <dl>
                {(
                  [
                    ['issue', reply.analysis?.finding === 'error' ? '哪里出错' : '核对重点'],
                    ['explanation', '为什么'],
                    ['next_step', '接下来怎么写'],
                    ['strength', '已有依据'],
                  ] as const
                ).map(([key, label]) => (
                  <div key={key}>
                    <dt>{label}</dt>
                    <dd>{reply.feedback[key]}</dd>
                  </div>
                ))}
              </dl>
            </>
          )}
        </div>
      )}
    </section>
  );
}
