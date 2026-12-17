import { useEffect, useRef, useState, type RefObject } from 'react';
import { ChevronDown, CornerLeftUp, Undo2 } from 'lucide-react';
import type { OCRResult } from './api';
import './proof-lines.css';

type Props = {
  value: string;
  original: string;
  source?: string;
  info?: OCRResult['lines'];
  editor: RefObject<HTMLTextAreaElement | null>;
  disabled: boolean;
  onEdit: (s: string) => void;
};

function OriginalLine({ source, region }: { source: string; region: number[] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const dst = canvas.current;
    if (!dst || region.length !== 4 || region.some((t) => !Number.isFinite(t) || t < 0 || t > 1)) return;
    const [x, y, r, b] = region;
    if (x >= r || y >= b) return;
    const img = new Image();
    dst.hidden = true;
    img.onload = () => {
      const w = img.naturalWidth,
        h = img.naturalHeight;
      const margin = Math.max(6, (b - y) * h * 0.33);
      const sx = Math.max(0, x * w - margin),
        sy = Math.max(0, y * h - margin);
      const sw = Math.min(w, r * w + margin) - sx,
        sh = Math.min(h, b * h + margin) - sy;
      const scale = Math.min(2, 1600 / sw, 260 / sh);
      dst.width = Math.max(1, Math.round(sw * scale));
      dst.height = Math.max(1, Math.round(sh * scale));
      dst.getContext('2d')?.drawImage(img, sx, sy, sw, sh, 0, 0, dst.width, dst.height);
      dst.hidden = false;
    };
    img.src = source;
    return () => {
      img.onload = null;
    };
  }, [source, region]);
  return (
    <div className="ink-window">
      <canvas aria-label="这一行的原稿局部" ref={canvas} />
    </div>
  );
}

const filters = { formula: '公式', margin: '边注', between: '夹注' } as const;
type Filter = keyof typeof filters;
function inGroup(line: OCRResult['lines'][number], filter: Filter) {
  const match = (part: Pick<typeof line, 'kind' | 'placement'>) =>
    filter === 'between'
      ? part.placement === 'between'
      : filter === 'margin'
        ? part.placement === 'side' || (part.kind === 'margin' && !part.placement)
        : part.kind === 'formula';
  return match(line) || !!line.notes?.some(match);
}
export function ProofLines({ value, original, info, source, editor, disabled, onEdit }: Props) {
  const [active, select] = useState<number>();
  const [flagged, filter] = useState(false);
  const [kind, setKind] = useState<Filter>();
  useEffect(() => {
    select(undefined);
    filter(false);
    setKind(undefined);
    setUndo(undefined);
  }, [original, info, source]);
  const [undo, setUndo] = useState<{ before: string; after: string }>();
  const rows = value.split('\n');
  const initial = original.split('\n');
  const facts = info?.length === rows.length && initial.length === rows.length ? info : undefined;
  const issues = facts?.filter((f) => f.uncertain).length || 0;
  const selected = active !== undefined ? facts?.[active] : undefined;
  const groups = Object.keys(filters) as Filter[];
  const count = (k: (typeof groups)[number]) => facts?.filter((f) => inGroup(f, k)).length || 0;
  const selectedKind = kind && count(kind) > 0 ? kind : undefined;
  const onlyIssues = !selectedKind && flagged && issues > 0;
  const canUndo = undo && value === undo.after;
  if (!canUndo && rows.length < 2 && !facts?.some((f) => f.raw_text || f.joined)) return null;
  function locate(index: number) {
    const box = editor.current;
    if (!box || disabled) return;
    const start = rows.slice(0, index).reduce((sum, line) => sum + line.length + 1, 0);
    select(index);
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
    requestAnimationFrame(() => box.scrollIntoView({ block: 'center' }));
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
      {selected?.region && active !== undefined && source && (
        <div className="proof-crop">
          <header>
            第 {active + 1} 行原稿
            <button type="button" onClick={() => select(undefined)}>
              收起原图
            </button>
          </header>
          <OriginalLine source={source} region={selected.region} />
          {selected.raw_text && (
            <button
              type="button"
              disabled={disabled}
              onClick={() => {
                const next = rows.slice();
                next[active] = selected.raw_text!;
                onEdit(next.join('\n'));
              }}
            >
              恢复这行初读文字
            </button>
          )}
        </div>
      )}
      {source && !!selected?.notes?.length && (
        <div className="proof-notes">
          {selected.notes.map((note, i) => (
            <div key={i}>
              <b>
                {note.placement === 'between'
                  ? '行间小字'
                  : note.placement === 'side'
                    ? '页边小字'
                    : note.kind === 'margin'
                      ? '附近的彩笔边注'
                      : '附近的公式片段'}
              </b>
              <OriginalLine source={source} region={note.region} />
              <p>{note.text ? '局部试读 · ' + note.text : '这处没有读清，请放大原稿核对。'}</p>
            </div>
          ))}
          <small>附近笔迹可能已经出现在正文里。请核对后手动补写，避免重复。</small>
        </div>
      )}
      <details>
        <summary>
          <ChevronDown size={16} />
          按行核对 · {rows.length} 行{issues > 0 && <small>{issues} 行待核对</small>}
        </summary>
        <p>点文字对照原稿并修改。合并或拆行后请重新检查顺序和漏行。</p>
        <div className="proof-filters">
          {issues > 0 && rows.length > 3 && (
            <button
              className="proof-filter"
              type="button"
              aria-pressed={onlyIssues}
              onClick={() => {
                select(undefined);
                setKind(undefined);
                filter(!onlyIssues);
              }}
            >
              {onlyIssues ? '显示全部 ' + rows.length + ' 行' : '待核对 · ' + issues + ' 行'}
            </button>
          )}
          {groups.map(
            (k) =>
              count(k) > 0 && (
                <button
                  type="button"
                  className="proof-kind"
                  key={k}
                  aria-pressed={k === selectedKind}
                  onClick={() => {
                    select(undefined);
                    filter(false);
                    setKind(selectedKind === k ? undefined : k);
                  }}
                >
                  {filters[k]} · {count(k)} 行
                </button>
              ),
          )}
        </div>
        {selectedKind && (
          <p role="status">
            保留原稿行号。再次点选可显示全部。
            {selectedKind === 'margin' && '页边或彩笔文字也可能是正文，请对照原图核实。'}
            {selectedKind === 'between' && '夹注是两行之间的小字。请核对它补充哪一步，避免重复抄写。'}
          </p>
        )}
        <ol>
          {rows.map((line, i) => {
            const fact = facts?.[i];
            if (onlyIssues && !fact?.uncertain) return null;
            if (selectedKind && (!fact || !inGroup(fact, selectedKind))) return null;
            return (
              <li key={i} aria-current={active === i ? 'true' : undefined}>
                <button
                  type="button"
                  disabled={disabled}
                  aria-label={'定位第 ' + (i + 1) + ' 行'}
                  onClick={() => locate(i)}
                >
                  <b>{i + 1}</b>
                  <span>
                    {(fact?.kind === 'margin' || fact?.placement === 'side') && <em>疑似边注</em>}
                    {fact?.placement === 'between' && <em>疑似夹注</em>}
                    {fact?.kind === 'formula' && <em>公式</em>}
                    {line || '空行'}
                    {!!fact?.notes?.length && <small>有 {fact.notes.length} 处附近笔迹 · 点开看原图</small>}
                    {fact && line !== initial[i] ? (
                      <small>已修改 · 请再次核对</small>
                    ) : (
                      fact?.uncertain && (
                        <small>
                          {fact.raw_text
                            ? '初读为「' + fact.raw_text + '」，请对照原稿'
                            : fact.joined
                              ? '同一行有多个片段，请核对'
                              : fact.check_symbols
                                ? '请核对上下标、符号和字母'
                                : '请对照原稿'}
                        </small>
                      )
                    )}
                  </span>
                </button>
                {i > 0 && !onlyIssues && !selectedKind && (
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
