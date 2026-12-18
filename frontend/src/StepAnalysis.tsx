import { useRef, useState } from 'react';
import { ArrowUpRight, ChevronDown, LoaderCircle, Sparkles } from 'lucide-react';
import { api } from './api';
import './ai-review.css';

export type ReviewOptions = {
  available: boolean;
  provider: string;
  model: string;
  remaining: number;
  daily_limit: number;
};
type Step = { number: number; text: string; state: string };
export type Analysis = {
  step: number;
  finding: 'error' | 'gap' | 'clear' | 'uncertain' | 'continue' | 'possible';
  steps: Step[];
  basis: string;
  equivalence?: string;
  proof?: {
    task: string;
    local_chain?: boolean;
    local_directions?: boolean;
    local_bounds?: boolean;
    local_strictness?: boolean;
    local_power?: boolean;
    local_minimal?: boolean;
    kernel_line?: number;
    focus?: string;
    guide?: { title: string; review: string; example: string };
    method?: string | null;
    check?: string;
    premises?: number[];
    criteria: { label: string; line: number | null }[];
  };
  withheld?: boolean;
  paper: boolean;
};
export type Reply = {
  provider: string;
  model: string;
  feedback: Record<'strength' | 'issue' | 'next_step' | 'explanation', string>;
  analysis?: Analysis;
};

export type PendingAnalysis = { id: string; version: number; task: Promise<Reply | Error> };

export function startAnalysis(id: string, version: number): PendingAnalysis {
  // Only called from a confirmed submission, never from an effect or render.
  const task = api<Reply>('/ai-review', 'POST', {
    source: 'session',
    id,
    version,
    question: 0,
    consent: true,
    analyze_steps: true,
  }).catch((e: unknown) => (e instanceof Error ? e : new Error('分析暂不可用，请先查看规则核验。')));
  return { id, version, task };
}

export function AnalyzeOnSubmit({
  steps,
  disabled,
  onConfirm,
}: {
  steps: string[];
  disabled: boolean;
  onConfirm: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState<ReviewOptions>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const sending = useRef(false);
  const box = useRef<HTMLDivElement>(null);
  const lines = steps.map((s) => s.trim()).filter(Boolean);
  async function show() {
    if (loading || sending.current) return;
    setOpen(true);
    setOptions(undefined);
    setError('');
    setLoading(true);
    try {
      setOptions(await api<ReviewOptions>('/ai-review'));
    } catch (e) {
      setError(e instanceof Error ? e.message : '暂时无法查询服务状态。');
    } finally {
      setLoading(false);
      requestAnimationFrame(() => box.current?.scrollIntoView({ block: 'nearest' }));
    }
  }
  async function submit() {
    if (sending.current || disabled || !options?.remaining || !options.available) return;
    sending.current = true;
    try {
      await onConfirm();
    } finally {
      sending.current = false;
    }
  }
  return (
    <div className="analysis-opt" ref={box}>
      <button
        type="button"
        className="analysis-trigger"
        aria-expanded={open}
        disabled={disabled || loading}
        onClick={() => (open ? setOpen(false) : void show())}
      >
        {loading ? <LoaderCircle size={17} className="spin" /> : <Sparkles size={17} />}
        <span>核验并分析思路</span>
        <small>可选 AI</small>
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="ai-message" aria-live="polite">
          {loading && <p>正在查看服务状态，尚未发送作答。</p>}
          {error && (
            <p role="alert">
              {error}{' '}
              <button className="text-button" type="button" onClick={() => void show()}>
                重试
              </button>
            </p>
          )}
          {options && !options.available && <p>云端 AI 暂未开启。上方普通核验仍可使用。</p>}
          {options?.available && (
            <>
              <strong>仅本次核验后自动分析</strong>
              <ol className="analysis-preview">
                {lines.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ol>
              <p>
                核验后将本题题干、这些文字步骤、规则结果和核对依据发送至 {options.provider} 的 {options.model}
                ，不发送原图和账号信息。请先删去姓名、学号等隐私。
              </p>
              <p>
                AI 意见可能有误，不计分，离开后不保存。今天还可请求 {options.remaining} 次，失败也可能计次。
              </p>
              <div className="ai-consent">
                <button
                  type="button"
                  className="button secondary"
                  disabled={disabled}
                  onClick={() => setOpen(false)}
                >
                  取消
                </button>
                <button
                  type="button"
                  className="button primary"
                  disabled={disabled || !options.remaining || !lines.length}
                  onClick={() => void submit()}
                >
                  {options.remaining ? '确认核验并分析' : '今日次数已用完'}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

const labels = {
  error: '规则核验发现错误',
  gap: '需要补充依据',
  clear: '已写的步骤有依据',
  uncertain: '需要核对原稿',
  continue: '还可以继续推导',
  possible: 'AI 提示可能有误',
};
const stateNames: Record<string, string> = {
  verified: '已核验',
  narration: '思路说明',
  dependent: '暂缓核对',
  unverified: '仅供对照',
  incorrect: '核验未通过',
  uncertain: '待核对',
};

export function StepFocus({
  analysis: a,
  onLocate,
}: {
  analysis: Analysis;
  onLocate?: (index: number) => void;
}) {
  const target = a.steps.find((s) => s.number === a.step);
  const focus = a.proof?.focus;
  const offset = target && focus ? target.text.indexOf(focus) : -1;
  return (
    <div className="analysis-focus" data-finding={a.finding}>
      <div className="analysis-target">
        <strong>
          {target && '第 ' + target.number + ' 步 · '}
          {a.proof?.local_minimal
            ? '已核对首行 · 请继续自查幂公式'
            : a.proof?.local_power
            ? target ? '代入反例，检查这一步' : '已核对幂公式 · 请按原稿自评'
            : a.proof?.local_strictness
            ? '从非负到正定还缺一个条件'
            : a.proof?.local_bounds
            ? '已定位秩的上下界 · 请按原稿自评'
            : a.proof?.local_directions
            ? '已核对两个方向 · 请按原稿自评'
            : a.proof?.local_chain
              ? '已核对等价链 · 请按原稿自评'
              : a.withheld && a.proof
                ? '依据不足，请对照原稿'
                : a.finding === 'clear' && a.equivalence
                  ? '结果满足题设，过程仍需核对'
                  : a.finding === 'clear' && a.paper
                    ? 'AI 未发现明确错误，仍需自评'
                    : labels[a.finding]}
        </strong>
        {target && (
          <blockquote>
            {offset >= 0 && focus ? (
              <>
                {target.text.slice(0, offset)}
                <mark>{focus}</mark>
                {target.text.slice(offset + focus.length)}
              </>
            ) : (
              target.text
            )}
          </blockquote>
        )}
        {target && onLocate && (
          <button type="button" className="text-button" onClick={() => onLocate(target.number - 1)}>
            回到第 {target.number} 步修改 <ArrowUpRight size={16} />
          </button>
        )}
      </div>
      {a.paper && <p>按交卷原文的非空行编号。以下疑点需人工核对，不改变卷面分。</p>}
      {a.proof && (
        <section className="proof-evidence" aria-label="证明要点与原稿对照">
          <strong>
            {a.proof.local_minimal
              ? '系统核对 · 最小多项式'
              : a.proof.local_power
              ? '系统核对 · ' + a.proof.method
              : a.proof.local_strictness
              ? '系统核对 · 检查等号何时成立'
              : a.proof.local_bounds
              ? '系统核对 · 分别证明秩的上下界'
              : a.proof.local_directions
              ? '系统核对 · 双向直接证明'
              : a.proof.local_chain
                ? '系统核对 · 等价变形'
                : a.proof.method
                  ? 'AI 识别的思路 · ' + a.proof.method
                  : '证明思路自查'}
          </strong>
          <p>{a.proof.task}</p>
          {a.proof.local_bounds && a.proof.kernel_line && (
            <details className="proof-premises">
              <summary>上界的前提 · 查看第 {a.proof.kernel_line} 行的零空间维数</summary>
              <blockquote>{a.steps.find((s) => s.number === a.proof?.kernel_line)?.text}</blockquote>
              <p>所有列落在同一个一维空间，秩至多为 1。还要用下界排除秩为 0。</p>
            </details>
          )}
          {!!a.proof.premises?.length && target && (
            <details className="proof-premises">
              <summary>对照第 {target.number} 行用到的前提</summary>
              {a.proof.premises.map((n) => {
                const prior = a.steps.find((s) => s.number === n && n < target.number);
                return (
                  prior && (
                    <blockquote key={n}>
                      <b>第 {n} 行</b> {prior.text}
                    </blockquote>
                  )
                );
              })}
              <blockquote>
                <b>第 {target.number} 行 · 待核对</b> {target.text}
              </blockquote>
            </details>
          )}
          {a.proof.check && (
            <p className="proof-question">
              <b>试着检查</b> {a.proof.check}
            </p>
          )}
          <ol>
            {a.proof.criteria.map(({ label, line }, i) => {
              const step = a.steps.find((s) => s.number === line);
              return (
                <li key={i}>
                  {step ? (
                    <details>
                      <summary>
                        {label}
                        <span>查看第 {step.number} 行</span>
                      </summary>
                      <blockquote>{step.text}</blockquote>
                    </details>
                  ) : (
                    <div>
                      {label}
                      <span>未定位 · 请自查</span>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
          <small>
            {a.proof.local_minimal
              ? '首行的判据可替代投影法。未定位的部分请按自己的证明方法检查，不代表漏证。'
              : a.proof.local_power
              ? '系统只核对定位到的推导。若使用无重根判据，前两项投影步骤可以省略。请结合原稿自评。'
              : a.proof.local_strictness
              ? '系统定位了非负不等式和下一行的推论。请用下方反例核对这一步，按原稿自行评分。'
              : a.proof.local_bounds
              ? '上下界可以交换顺序。展开核对非零子式与零空间的依据，按原稿自行评分。'
              : a.proof.local_directions
              ? '系统已分别定位两个方向。请对照原稿中的非零条件自行评分。'
              : a.proof.local_chain
                ? '这些行号由系统按原稿定位。等价变形可以同时说明两个方向，仍需自行核对和评分。'
                : '行号由 AI 建议，展开可读交卷原文。其他证法也可能成立，未定位不代表漏证。'}
          </small>
        </section>
      )}
      {a.proof?.guide && !a.proof.local_strictness && (
        <aside className="proof-guide" aria-label="本题自查">
          <strong>题库自查 · {a.proof.guide.title}</strong>
          <p>{a.proof.guide.review}</p>
          <details>
            <summary>用一个例子检验条件</summary>
            <p>{a.proof.guide.example}</p>
          </details>
        </aside>
      )}
      {a.equivalence && (
        <p className="analysis-basis">
          <b>等价性核对</b> {a.equivalence}
        </p>
      )}
      {!a.paper && !a.equivalence && a.basis && (
        <p className="analysis-basis">
          <b>系统核对依据</b> {a.basis}
        </p>
      )}
      <details className="analysis-trace">
        <summary>对照全部 {a.steps.length} 步原稿</summary>
        <ol>
          {a.steps.map((s) => (
            <li key={s.number} aria-current={s.number === a.step ? 'step' : undefined}>
              <span>{s.number}</span>
              <div>
                {s.text}
                <small>{stateNames[s.state] ?? '待核对'}</small>
              </div>
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
