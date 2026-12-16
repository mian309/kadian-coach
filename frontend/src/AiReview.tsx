import { useState, type RefObject } from 'react';
import { LoaderCircle, Sparkles } from 'lucide-react';
import { api } from './api';
import './ai-review.css';

type Options = {
  available: boolean;
  provider: string;
  model: string;
  remaining: number;
  daily_limit: number;
};
type Reply = {
  provider: string;
  model: string;
  feedback: Record<'strength' | 'issue' | 'next_step' | 'explanation', string>;
};
export type ReviewCache = Map<number, Reply>;

type Props = {
  source: 'session' | 'assessment';
  id: string;
  version: number;
  question?: number;
  cache?: RefObject<ReviewCache>;
};

export default function AiReview({ source, id, version, question = 0, cache }: Props) {
  const [options, setOptions] = useState<Options>();
  const [reply, setReply] = useState<Reply | undefined>(() => cache?.current.get(question));
  const [busy, setBusy] = useState<'options' | 'send'>();
  const [error, setError] = useState('');
  const [open, setOpen] = useState(!!reply);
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
    <section className="ai-review" aria-label="AI 辅助讲解">
      <button
        className="ai-toggle"
        type="button"
        disabled={!!busy}
        aria-expanded={open}
        onClick={() => (open || reply ? setOpen(!open) : void request(false))}
      >
        {busy ? <LoaderCircle className="spin" size={19} /> : <Sparkles size={19} />}
        <span>{busy === 'send' ? 'DeepSeek 正在分析本题…' : 'AI 辅助批改与讲解'}</span>
        <small>{open ? '收起' : '可选'}</small>
      </button>
      {open && (
        <div className="ai-message" aria-live="polite">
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
          {options?.available && !reply && (
            <>
              <strong>参考意见，不参与判分</strong>
              <p>
                确认后，本题题干、
                {source === 'session'
                  ? '已提交的文字步骤、核验状态和过程核对依据（不含追问作答或个人反馈）'
                  : '已提交的答案与过程、分项核验和参考解法'}
                将发送至 {options.provider} 的 {options.model}。不发送原图、账号信息或其他题目。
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
              <strong>AI 参考意见 · 不计分</strong>
              <p>
                由 {reply.provider} · {reply.model} 生成，可能有误。请对照系统核验或评分点检查。
              </p>
              <dl>
                {(
                  [
                    ['strength', '已有依据'],
                    ['issue', '再核对一下'],
                    ['next_step', '接下来怎么写'],
                    ['explanation', '为什么'],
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
