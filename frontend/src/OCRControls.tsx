import { useId } from 'react';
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
            ? '一次只识别一个公式、一个矩阵或一组方程。保留括号、负号和上下标。'
            : '适合分行的推导和说明。单个算式、矩阵可切换到公式识别。'}
        {mode === 'formula' && enabled && ' 手写请留出间隔，识别可能需要十几秒。'}
        {picture && ' 切换后点「重新识别选区」。'}
      </p>
    </div>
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
  if (!text?.trim()) return null;
  // A case choice may only replace the untouched, single OCR expression.
  const options = original && alternate && (text === original || text === alternate)
    ? [original, alternate].sort((a, b) => Number(a.startsWith('X')) - Number(b.startsWith('X')))
    : [];
  return (
    <div className="ocr-typeset">
      <span>公式预览 · 请与原稿核对</span>
      <MathBlock value={text} />
      {onChoose && options.length > 0 && (
        <div className="ocr-case" role="group" aria-label="核对手写字母大小写">
          {options.map(value => (
            <button type="button" key={value} aria-pressed={text === value} disabled={disabled}
              onClick={() => { if (value !== text) onChoose(value); }}>
              {text === value && <b aria-hidden="true">✓</b>}
              {value.startsWith('x') ? '小写 x' : '大写 X'}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
