import { useEffect, useId, useRef, useState } from 'react';
import type { OCRReview } from './api';
import { MathBlock } from './components';

type Mode = 'text' | 'formula';

export function OCRControls({
  mode,
  onChange,
  enabled,
  busy,
  picture,
}: {
  mode: Mode;
  onChange: (mode: Mode) => void;
  enabled?: boolean;
  busy: boolean;
  picture: boolean;
}) {
  const hint = useId();
  return (
    <div className="ocr-controls">
      <label>
        识别方式
        <select
          id={hint + '-mode'}
          value={mode}
          aria-describedby={hint}
          disabled={busy}
          onChange={(event) => onChange(event.target.value as Mode)}
        >
          <option value="text">文字与多行步骤</option>
          <option value="formula" disabled={!enabled}>
            公式 / 矩阵
          </option>
        </select>
      </label>
      <p id={hint}>
        {enabled === false
          ? '公式识别暂未启用，可用文字识别或手动输入。'
          : mode === 'formula'
            ? '保留完整括号、分数线和上下标。简单手写等式可写 2–5 行，每步一行，行间留白。'
            : '适合分行的推导和说明。单个算式、矩阵可切换到公式识别。'}
        {mode === 'formula' && enabled && ' 手写请留出间隔，识别可能需要十几秒。'}
        {picture && ' 切换后点「重新识别选区」。'}
      </p>
    </div>
  );
}

export function ReviewPrompt({
  review,
  disabled,
  onChoose,
  onManual,
}: {
  review: OCRReview;
  disabled: boolean;
  onChoose: (value: string) => void;
  onManual: () => void;
}) {
  const { candidate, prompt, choices, fragment } = review;
  const [prefix, setPrefix] = useState<'' | '-'>();
  const [index, setIndex] = useState<'0' | '6'>();
  useEffect(() => {
    setPrefix(undefined);
    setIndex(undefined);
  }, [review]);
  const checkEdge = review.check_prefix && fragment?.endsWith('_{0}');
  const pendingEdge = checkEdge && (prefix === undefined || index === undefined);
  const draft =
    checkEdge && fragment ? (prefix ?? '') + fragment.slice(0, -4) + '_{' + (index ?? '0') + '}' : fragment;
  return (
    <section className="ocr-review" aria-label="识别待核对" aria-live="polite">
      <strong>
        {fragment
          ? '只读到部分内容 · 需要补写'
          : candidate
            ? '待核对 · 尚未填入'
            : choices?.length
              ? '有多种读法 · 选一条再编辑'
              : review.kind === 'missing-denominator'
                ? '分母不清楚 · 请补写'
                : '笔迹不清楚 · 请手动核对'}
      </strong>
      <p>{prompt}</p>
      {choices?.length ? (
        <div className="ink-choices">
          {choices.map((s, i) => (
            <button
              type="button"
              key={s}
              disabled={disabled}
              aria-label={'选择读法 ' + (i + 1) + ' ' + s}
              onClick={() => onChoose(s)}
            >
              <b>{i + 1}</b>
              <MathBlock value={s} />
              <span>选用</span>
            </button>
          ))}
        </div>
      ) : null}
      {checkEdge && (
        <div className="review-edge">
          <div role="group" aria-label="原稿开头">
            <b>开头</b>
            <button
              type="button"
              disabled={disabled}
              aria-pressed={prefix === ''}
              onClick={() => setPrefix('')}
            >
              无负号
            </button>
            <button
              type="button"
              disabled={disabled}
              aria-pressed={prefix === '-'}
              onClick={() => setPrefix('-')}
            >
              补负号
            </button>
          </div>
          <div role="group" aria-label="原稿下标">
            <b>下标</b>
            {(['0', '6'] as const).map((n) => (
              <button
                type="button"
                key={n}
                disabled={disabled}
                aria-pressed={index === n}
                onClick={() => setIndex(n)}
              >
                {n}
              </button>
            ))}
          </div>
          <small>{pendingEdge ? '开头和下标各选一项后再编辑，也可直接手动填写。' : '下面是按你的选择补写的草稿，请对照原图确认。'}</small>
        </div>
      )}
      {(candidate || fragment) && !pendingEdge && (
        <div className="review-math">
          {(candidate || draft || '').split('\n').map((line, i) => (
            <MathBlock value={line} key={i} />
          ))}
        </div>
      )}
      <div className="review-options">
        {fragment && (
          <button
            type="button"
            className="button primary"
            disabled={disabled || pendingEdge}
            onClick={() => onChoose(draft ?? fragment)}
          >
            编辑已读片段
          </button>
        )}
        {candidate && (
          <button
            type="button"
            className="button primary"
            disabled={disabled}
            onClick={() => onChoose(candidate)}
          >
            采用候选并编辑
          </button>
        )}
        <button type="button" className="button secondary" disabled={disabled} onClick={onManual}>
          手动填写
        </button>
      </div>
    </section>
  );
}

type PreviewProps = {
  text?: string;
  original?: string;
  alternate?: string;
  onChoose?: (value: string) => void;
  disabled?: boolean;
};

export function FormulaPreview({ text, original, alternate, onChoose, disabled }: PreviewProps) {
  const container = useRef<HTMLDivElement>(null);
  const [wide, showHint] = useState(false);
  useEffect(() => {
    const area = container.current;
    if (!area) return;
    const check = () => {
      const math = area.querySelectorAll<HTMLElement>('.math-block');
      showHint(Array.from(math).some((el) => el.scrollWidth > el.clientWidth + 2));
    };
    check();
    const size = new ResizeObserver(check);
    const changes = new MutationObserver(check);
    size.observe(area);
    changes.observe(area, { childList: true, subtree: true });
    return () => {
      size.disconnect();
      changes.disconnect();
    };
  }, [text]);
  if (!text?.trim()) return null;
  // A case choice may only replace the untouched, single OCR expression.
  const options =
    original && alternate && (text === original || text === alternate)
      ? [original, alternate].sort((a, b) => Number(a.startsWith('X')) - Number(b.startsWith('X')))
      : [];
  return (
    <div className="ocr-typeset" ref={container}>
      <span>公式预览 · {wide ? '左右滑动查看完整公式' : '请与原稿核对'}</span>
      {text.split('\n').map((line, i) => line.trim() && <MathBlock value={line} key={i} />)}
      {onChoose && options.length > 0 && (
        <div className="ocr-case" role="group" aria-label="核对手写字母大小写">
          {options.map((value) => (
            <button
              type="button"
              key={value}
              aria-pressed={text === value}
              disabled={disabled}
              onClick={() => {
                if (value !== text) onChoose(value);
              }}
            >
              {text === value && <b aria-hidden="true">✓</b>}
              {value.startsWith('x') ? '小写 x' : '大写 X'}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
