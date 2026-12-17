import { useState, type RefObject } from 'react';
import { ChevronDown, CornerLeftUp, Undo2 } from 'lucide-react';
import type { OCRResult } from './api';
import './proof-lines.css';

type Props = {
  value: string;
  original: string;
  info?: OCRResult['lines'];
  editor: RefObject<HTMLTextAreaElement | null>;
  disabled: boolean;
  onEdit: (s: string) => void;
};

export function ProofLines({ value, original, info, editor, disabled, onEdit }: Props) {
  const [undo, setUndo] = useState<{ before: string; after: string }>();
  const rows = value.split('\n');
  const facts = value === original && info?.length === rows.length ? info : undefined;
  const canUndo = undo && value === undo.after;
  if (!canUndo && rows.length < 2 && !facts?.some((f) => f.raw_text || f.joined)) return null;
  function locate(index: number) {
    const box = editor.current;
    if (!box || disabled) return;
    const start = rows.slice(0, index).reduce((sum, line) => sum + line.length + 1, 0);
    box.focus({ preventScroll: true });
    box.setSelectionRange(start, start + rows[index].length);
    // Keep the selected range visible in a small, scrolling mobile textarea.
    const mirror = document.createElement('div');
    const style = getComputedStyle(box);
    Object.assign(mirror.style, {
      position: 'absolute',
      visibility: 'hidden',
      whiteSpace: 'pre-wrap',
      overflowWrap: 'anywhere',
      font: style.font,
      lineHeight: style.lineHeight,
      letterSpacing: style.letterSpacing,
      width: box.clientWidth + 'px',
      boxSizing: 'border-box',
      padding: style.padding,
    });
    mirror.textContent = value.slice(0, start) + '\u200b';
    box.parentElement?.append(mirror);
    box.scrollTop = Math.max(0, mirror.clientHeight - box.clientHeight * 0.65);
    mirror.remove();
    box.scrollIntoView({ block: 'nearest' });
  }
  function merge(index: number) {
    const copy = [...rows];
    copy.splice(index - 1, 2, rows[index - 1] + ' ' + rows[index]);
    const after = copy.join('\n');
    setUndo({ before: value, after });
    onEdit(after);
  }
  return (
    <div className="proof-lines">
      <details>
        <summary>
          <ChevronDown size={16} />
          按行核对 · {rows.length} 行{facts?.some((f) => f.uncertain) && <small>有疑点</small>}
        </summary>
        <p>点文字定位修改。误分行时点右侧合并，拆行请在输入框按回车。</p>
        <ol>
          {rows.map((line, i) => {
            const fact = facts?.[i];
            return (
              <li key={i}>
                <button
                  type="button"
                  disabled={disabled}
                  aria-label={'定位第 ' + (i + 1) + ' 行'}
                  onClick={() => locate(i)}
                >
                  <b>{i + 1}</b>
                  <span>
                    {line || '空行'}
                    {fact?.uncertain && (
                      <small>
                        {fact.raw_text
                          ? '初读为「' + fact.raw_text + '」，请核对变量'
                          : fact.joined
                            ? '同一行有多个片段，请核对'
                            : '请对照原稿'}
                      </small>
                    )}
                  </span>
                </button>
                {i > 0 && (
                  <button
                    type="button"
                    disabled={disabled}
                    aria-label={'将第 ' + (i + 1) + ' 行与上一行合并'}
                    onClick={() => merge(i)}
                  >
                    <CornerLeftUp size={17} />
                    合并
                  </button>
                )}
              </li>
            );
          })}
        </ol>
      </details>
      {canUndo && (
        <button
          className="proof-undo"
          type="button"
          disabled={disabled}
          onClick={() => {
            onEdit(undo.before);
            setUndo(undefined);
          }}
        >
          <Undo2 size={15} />
          撤销合并
        </button>
      )}
    </div>
  );
}
