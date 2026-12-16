import { useState, type RefObject } from 'react';
import { BookOpen, CheckCircle2, RotateCcw } from 'lucide-react';
import {
  clockLabel,
  labels,
  plainAnswer,
  type Answer,
  type Attempt,
  type Graded,
  type Question,
} from './assessment';
import AiReview, { type ReviewCache } from './AiReview';

export function ReportSummary({
  attempt,
  go,
  retry,
  busy,
}: {
  attempt: Attempt;
  go: (index: number) => void;
  retry: () => void;
  busy: boolean;
}) {
  const r = attempt.report!;
  const proof = r.items.findIndex((item) => item.manual > 0);
  const auto = r.total - r.manual;
  const self =
    proof < 0
      ? 0
      : r.items[proof].criteria.reduce((s, c, i) => s + (attempt.self_checks?.includes(i) ? c.points : 0), 0);
  return (
    <section className="report-summary" aria-label="交卷报告">
      <div className="report-scores">
        {auto > 0 && (
          <div>
            <span>确定得分</span>
            <strong>
              {r.earned}
              <small> / {auto}</small>
            </strong>
          </div>
        )}
        {proof >= 0 && (
          <button type="button" onClick={() => go(proof)}>
            <span>证明题 · 单独自评</span>
            <strong>
              {!attempt.answers[proof]?.work.trim() ? '未作答' : attempt.self_checks ? self : '待自评'}
              <small> / {r.manual}</small>
            </strong>
          </button>
        )}
        <div>
          <span>用时</span>
          <b>{clockLabel(r.elapsed_seconds)}</b>
        </div>
      </div>
      <p>
        {auto ? '仅按可核验的小问计分。' : ''}
        {proof >= 0 ? '证明题请逐条核对。' : ''}自评和 AI 意见不计入确定得分。
      </p>
      {attempt.redo.length > 0 && (
        <div className="report-actions">
          <button type="button" className="text-button" onClick={() => go(attempt.redo[0])}>
            回看待补题 · {attempt.redo.length}
          </button>
          <button type="button" className="button secondary" disabled={busy} onClick={retry}>
            <RotateCcw size={15} />
            {attempt.mode === 'drill' ? '重新挑战' : '只重练待补题'}
          </button>
        </div>
      )}
    </section>
  );
}

function ProofChecks({
  graded,
  checks,
  busy,
  onSave,
}: {
  graded: Graded;
  checks: number[] | null;
  busy: boolean;
  onSave: (next: number[]) => void;
}) {
  const [selected, setSelected] = useState(checks || []);
  const saved = !!checks && JSON.stringify(selected) === JSON.stringify(checks);
  const points = graded.criteria.reduce((sum, item, i) => sum + (selected.includes(i) ? item.points : 0), 0);
  return (
    <div className="proof-checks">
      <h3>给自己的证明打分</h3>
      <p>对照自己的原文，勾选已完整写出的评分点。</p>
      {graded.criteria.map((item, i) => (
        <label key={i}>
          <input
            type="checkbox"
            checked={selected.includes(i)}
            disabled={busy}
            onChange={(e) =>
              setSelected(
                e.target.checked ? [...selected, i].sort((a, b) => a - b) : selected.filter((v) => v !== i),
              )
            }
          />
          <span>{item.label}</span>
          <b>{item.points} 分</b>
        </label>
      ))}
      <div className="report-actions">
        <strong>
          自评 {points} / {graded.manual}
        </strong>
        <button
          type="button"
          disabled={busy || saved}
          className="button secondary"
          onClick={() => onSave(selected)}
        >
          {saved ? '自评已保存' : '保存自评'}
        </button>
      </div>
    </div>
  );
}

type ReviewProps = {
  attempt: Attempt;
  index: number;
  onCheck: (next: number[]) => void;
  onLearn: (topic: string) => void;
  busy: boolean;
  cache: RefObject<ReviewCache>;
};
export function PaperReview({ attempt, index, onCheck, onLearn, busy, cache }: ReviewProps) {
  const q = attempt.questions[index];
  const answer = attempt.answers[index];
  const item = attempt.report!.items[index];
  return (
    <section className="paper-review" aria-label="本题解析">
      <h3>{item.manual ? '按评分点自评' : '本题确定得分 ' + item.earned + ' / ' + q.points}</h3>
      <MarkedParts q={q} item={item} answer={answer} />
      {answer?.work && (
        <div className="submitted-work">
          <h4>我的原文</h4>
          <p>{answer.work}</p>
        </div>
      )}
      {!!item.manual && !answer?.work && (
        <p className="paper-note">本题未作答，请对照下面的证明思路重新练习。</p>
      )}
      <div className="paper-solution">
        <h3>参考解法</h3>
        <ol>
          {item.solution.map((step, i) => (
            <li key={i}>{step}</li>
          ))}
        </ol>
        <div className="paper-trap">
          <strong>易错点</strong> {item.trap}
        </div>
      </div>
      {!!item.manual && !!answer?.work.trim() && (
        <ProofChecks graded={item} checks={attempt.self_checks} busy={busy} onSave={onCheck} />
      )}
      {answer && (
        <AiReview
          id={attempt.id}
          source="assessment"
          analyzeSteps={!!answer.work?.trim()}
          question={index}
          version={attempt.version}
          cache={cache}
        />
      )}
      <button type="button" className="text-button paper-learn" onClick={() => onLearn(q.topic)}>
        <BookOpen size={16} />
        回看本题知识点
      </button>
    </section>
  );
}

function MarkedParts({ q, item, answer }: { q: Question; item: Graded; answer?: Answer }) {
  return (
    <>
      {item.parts.map((p, i) => {
        const part = q.parts[i];
        return (
          <div className={'paper-mark ' + p.state} key={i}>
            <div>
              <strong>{part.label}</strong>
              <span>
                {p.state === 'correct' && <CheckCircle2 size={15} />}
                {labels[p.state]} · {p.earned}/{part.points}
              </span>
            </div>
            <p>
              我的答案 <b>{plainAnswer(part, answer?.cells[i])}</b>
            </p>
            {part.options && (
              <ul className="review-options">
                {part.options.map((o, j) => (
                  <li key={j}>
                    {'ABCD'[j]} · {o}
                  </li>
                ))}
              </ul>
            )}
            <p>
              {part.kind === 'basis' ? '一组参考基' : '参考答案'} <b>{plainAnswer(part, p.expected)}</b>
            </p>
            {p.state === 'format' && (
              <p>系统没有识别这个写法，本问暂未计分。请用数值、分数或简单算式重练。</p>
            )}
            {part.kind === 'basis' && (
              <p>等价基也得分。只要各列无关且张成相同空间，顺序和向量倍数都可不同。</p>
            )}
          </div>
        );
      })}
    </>
  );
}
