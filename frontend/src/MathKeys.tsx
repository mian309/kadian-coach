import { insertSymbol } from './writing';

type Props = {
  field: () => HTMLTextAreaElement | HTMLInputElement | null;
  onEdit: (next: string) => void;
  disabled: boolean;
  prefix?: string;
  compact?: boolean;
};

export function MathKeys({ field, onEdit, disabled, prefix, compact }: Props) {
  const keys = [
    ...(prefix ? [[prefix + ' =', prefix + ' = ']] : []),
    ['+', '+'],
    ['−', '-'],
    ['×', '*'],
    ['/', '/'],
    ['(', '('],
    [')', ')'],
    ...(compact ? [] : [['=', '=']]),
  ];
  function insert(symbol: string) {
    const box = field();
    if (!box || box.disabled || box.readOnly) return;
    const next = insertSymbol(
      box.value,
      box.selectionStart ?? 0,
      box.selectionEnd ?? 0,
      symbol,
      box.maxLength > 0 ? box.maxLength : 800,
    );
    box.focus({ preventScroll: true });
    if (next) {
      onEdit(next.value);
      requestAnimationFrame(() => {
        if (document.activeElement === box && box.value === next.value) {
          box.setSelectionRange(next.caret, next.caret);
        }
      });
    }
  }
  return (
    <div className="math-keys" aria-label="常用数学符号" role="group">
      {keys.map(([label, symbol]) => (
        <button
          type="button"
          key={label}
          disabled={disabled}
          aria-label={'插入 ' + label}
          className={label.length > 1 ? 'formula-key' : ''}
          onPointerDown={(event) => event.preventDefault()}
          onClick={() => insert(symbol)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
