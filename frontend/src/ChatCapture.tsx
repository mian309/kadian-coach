import { useEffect, useRef, useState } from 'react';
import { ChevronLeft, LoaderCircle, ScanLine, ShieldCheck } from 'lucide-react';
import { ProofLines } from './ProofLines';
import { api, type Health, type OCRResult } from './api';
import { CropImage, Handwriting, MathBlock, type Stroke } from './components';
import { FormulaPreview, ReviewPrompt } from './OCRControls';
import { editedPreview, preparePhoto } from './photo';
import { editFormula, hasBlankSlot } from './writing';
import { recognizeSteps } from './recognition';
import { inkArithmetic } from './inkArithmetic';
import { useResource } from './useResource';

type CaptureProps = {
  source: 'ink' | File;
  remaining: number;
  dismiss: () => void;
  append: (text: string) => void;
};
type Decision = 'back' | 'draw' | 'read';
type Format = 'formula' | 'text';

export function ChatCapture({ source, remaining, dismiss, append }: CaptureProps) {
  const hand = source === 'ink';
  const [photo, setPhoto] = useState<File>();
  const [url, setUrl] = useState('');
  const [crop, select] = useState<number[] | null>(null);
  const [format, choose] = useState<Format>('formula');
  const [result, store] = useState<OCRResult>();
  const [text, edit] = useState('');
  const [error, warn] = useState('');
  const [reading, setReading] = useState(false);
  const [loading, setLoading] = useState(!hand);
  const [decision, decide] = useState<Decision>();
  const preview = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const strokes = useRef<Stroke[]>([]);
  const [restorable, allowRestore] = useState('');
  function correct() {
    const box = input.current;
    if (!box) return;
    allowRestore(text);
    edit(original);
    box.focus({ preventScroll: true });
  }
  function insertMark(mark: string) {
    const box = input.current;
    if (!box) return;
    const start = box.selectionStart;
    const end = box.selectionEnd;
    const next = editFormula(text, start, end, mark);
    edit(next.value);
    box.focus({ preventScroll: true });
    requestAnimationFrame(() => {
      if (box.value !== next.value) return;
      box.setSelectionRange(next.caret, next.caret);
      box.scrollIntoView({ block: 'nearest' });
    });
  }
  const alive = useRef(false);
  const upload = useRef('');
  const localRead = result?.engine === 'local-strokes';
  const health = useResource<Health>('/health');
  const formula = health.data?.providers.formula_ocr_installed;
  const mode = formula === false ? 'text' : format;
  const busy = loading || reading;
  const disabled = busy || !!decision;
  const original = result?.steps.join('\n') || result?.text || '';
  const over = text.trim().length - remaining;
  const blank = mode === 'formula' && hasBlankSlot(text);
  const showEditor = !!result || !!error;
  const untouched = !!result?.review && !text.trim();
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    if (source === 'ink') return;
    let current = true;
    preparePhoto(source)
      .then((file) => {
        if (current) setPhoto(file);
      })
      .catch((e) => {
        if (current) warn(e.message);
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [source]);
  useEffect(() => {
    if (!photo) {
      setUrl('');
      return;
    }
    const src = URL.createObjectURL(photo);
    setUrl(src);
    return () => URL.revokeObjectURL(src);
  }, [photo]);
  useEffect(() => {
    if (showEditor && !busy) preview.current?.scrollIntoView({ block: 'nearest' });
  }, [result, error, busy, showEditor]);
  async function read(file?: File) {
    allowRestore('');
    const image = file || photo;
    if (!image || busy) return;
    if (file) {
      setPhoto(file);
      upload.current = '';
      select(null);
      const guess = mode === 'formula' && inkArithmetic(strokes.current);
      if (guess) {
        store({ steps: [guess], text: guess, lines: [], engine: 'local-strokes', note: '' });
        edit(guess);
        warn('');
        return;
      }
    }
    setReading(true);
    warn('');
    try {
      if (!upload.current) {
        const data = new FormData();
        data.append('file', image);
        const saved = await api<{ id: string }>('/uploads', 'POST', data);
        if (!alive.current) return;
        upload.current = saved.id;
      }
      const value = await recognizeSteps(upload.current, mode, file ? null : crop, () => alive.current);
      if (!alive.current || !value) return;
      const fresh = value.steps.join('\n') || value.text;
      if (!fresh.trim() && editedPreview(text, original)) {
        warn('没有读到更清晰的内容，已保留修改。请尝试缩小选区。');
        return;
      }
      store(
        localRead && !crop && original !== fresh
          ? {
              ...value,
              alternatives: [{ label: '本机笔画候选', text: original }, ...(value.alternatives || [])],
            }
          : value,
      );
      edit(fresh);
      if (!fresh.trim() && !value.review) warn('没有读到清晰内容，请调整选区或手动填写。');
    } catch (e) {
      if (alive.current) warn(e instanceof Error ? e.message : '识别暂时不可用，请重试或手动填写。');
    } finally {
      if (alive.current) setReading(false);
    }
  }
  function proceed(action: Decision) {
    decide(undefined);
    if (action === 'back') dismiss();
    if (action === 'read') void read();
    if (action === 'draw') {
      setPhoto(undefined);
      select(null);
      upload.current = '';
      edit('');
      store(undefined);
      warn('');
    }
  }
  function request(action: Decision) {
    if (
      editedPreview(text, original) ||
      (action === 'back' && (reading || !!text || !!strokes.current.length))
    )
      decide(action);
    else proceed(action);
  }
  const action = mode === 'formula' ? '识别公式' : '识别文字';
  const draw = hand && !photo;
  return (
    <>
      <section className="chat-body chat-capture">
        <div className="chat-subhead">
          <button aria-label="返回答疑输入区" onClick={() => request('back')}>
            <ChevronLeft size={21} />
          </button>
          <h3>{hand ? '手写提问' : '图片提问'}</h3>
          {hand && photo && (
            <button disabled={disabled} onClick={() => request('draw')}>
              修改笔迹
            </button>
          )}
        </div>
        <div className="chat-modes" role="group" aria-label="识别内容">
          <button
            disabled={disabled || formula === false}
            aria-pressed={mode === 'formula'}
            onClick={() => choose('formula')}
          >
            公式 / 矩阵
          </button>
          <button
            disabled={disabled || formula === false}
            aria-pressed={mode === 'text'}
            onClick={() => choose('text')}
          >
            多行文字
          </button>
        </div>
        <p className="chat-note">
          {formula === false
            ? '公式识别未启用，可尝试文字识别或手动输入。'
            : mode === 'formula'
              ? '可拍单个公式、矩阵或方程组。手写多行简单等式时，请每步一行，行间留白。'
              : '适合分行书写的解题步骤和题干。'}
        </p>
        {draw && (
          <Handwriting
            strokes={strokes}
            busy={disabled}
            actionLabel={action}
            onSave={(file) => void read(file)}
          />
        )}
        {photo && url && (
          <div className="chat-image">
            <CropImage src={url} busy={disabled} crop={crop} onChange={select} />
            {showEditor && (
              <button className="chat-reread" disabled={disabled} onClick={() => request('read')}>
                <ScanLine size={16} />
                {localRead ? '改用本站识别' : '重新识别'}
                {crop ? '选区' : '整图'}
              </button>
            )}
          </div>
        )}
        {busy && (
          <p className="chat-progress" role="status">
            <LoaderCircle size={17} className="spin" />
            {loading ? '正在准备图片…' : '识别中，可以收起答疑窗稍后查看'}
          </p>
        )}
        {showEditor && !busy && (
          <div className="chat-correction" ref={preview}>
            {error && (
              <div className="chat-warning" role="alert">
                {error}
              </div>
            )}
            {localRead && <p className="chat-note">本机笔画候选，尚未上传。请核对后插入。</p>}
            {result?.review && untouched && (
              <ReviewPrompt
                review={result.review}
                disabled={disabled}
                onChoose={(value) => {
                  edit(value);
                  if (result.review?.fragment) {
                    requestAnimationFrame(() => {
                      input.current?.focus();
                      input.current?.setSelectionRange(0, 0);
                    });
                  }
                }}
                onManual={() => input.current?.focus()}
              />
            )}
            <label>
              <strong>核对识别内容</strong>
              {blank && <span className="chat-note" role="status">请补全空括号，暂时不确定的地方可以填 ?</span>}
              <textarea
                aria-label="核对识别内容"
                ref={input}
                rows={3}
                disabled={disabled}
                value={text}
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                onChange={(e) => {
                  allowRestore('');
                  edit(e.target.value);
                }}
                placeholder="对照原图修改，或直接手动填写"
              />
            </label>
            <ProofLines source={url} value={text} original={original} info={result?.lines} editor={input}
              disabled={disabled} onEdit={(value) => { allowRestore(''); edit(value); }} />
            {mode === 'formula' && (
              <div className="chat-math-tools" role="group" aria-label="公式快捷纠错">
                {[
                  ['−', '-', '插入负号'],
                  ['x²', '^', '插入上标'],
                  ['x₂', '_', '插入下标'],
                  ['=', '=', '插入等号'],
                  ['√x', '\\sqrt', '插入根号'],
                  ['a/b', '\\frac', '插入分式'],
                  ['x̂', '\\hat', '插入尖帽'],
                  ['ξ', '\\xi ', '插入 ξ'],
                  ['γ', '\\gamma ', '插入 γ'],
                  ['ϑ', '\\vartheta ', '插入 ϑ'],
                  ['μ', '\\mu ', '插入 μ'],
                  ['θ', '\\theta ', '插入 θ'],
                ].map(([label, mark, name]) => (
                  <button
                    type="button"
                    key={name}
                    disabled={disabled}
                    aria-label={name}
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => {
                      allowRestore('');
                      insertMark(mark);
                    }}
                  >
                    {label}
                  </button>
                ))}
                {text !== original && original && (
                  <button type="button" disabled={disabled} onClick={correct}>
                    还原
                  </button>
                )}
                {text === original && restorable && (
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => {
                      edit(restorable);
                      allowRestore('');
                    }}
                  >
                    撤销
                  </button>
                )}
              </div>
            )}
            {mode === 'formula' && (
              <FormulaPreview
                text={text}
                original={original}
                alternate={result?.case_alternative}
                onChoose={edit}
                disabled={disabled}
              />
            )}
            {!!result?.alternatives?.length && (
              <details className="chat-alts">
                <summary>对照其他识别结果</summary>
                {result.alternatives.map((alt, i) => (
                  <button
                    key={i}
                    disabled={
                      disabled ||
                      (editedPreview(text, original) && !result.alternatives?.some((a) => a.text === text))
                    }
                    onClick={() => edit(alt.text)}
                  >
                    <span>采用{alt.label}</span>
                    <MathBlock value={alt.text} />
                  </button>
                ))}
                {editedPreview(text, original) && (
                  <button onClick={() => edit(original)} disabled={disabled}>
                    还原初次识别
                  </button>
                )}
              </details>
            )}
            {result?.warnings?.map((line, i) => (
              <p className="chat-note" key={i}>
                {line}
              </p>
            ))}
            <p className="chat-note">
              {over > 0
                ? '超出问题长度 ' + over + ' 字，请精简后再插入。'
                : '检查负号、上下标、分母和矩阵行列。插入后还可以补充问题。'}
            </p>
          </div>
        )}
        <p className="chat-privacy">
          <ShieldCheck size={16} />
          {hand ? '简单算式先在本机尝试识别。' : ''}本站识别会上传整张图，选区仅指定识别范围。原图按{' '}
          {health.data?.retention_days ?? 30} 天规则清理。只有你确认的文字会发给 AI。
        </p>
      </section>
      {decision ? (
        <div className="chat-bottom">
          <p className="chat-note">
            {decision === 'back'
              ? '放弃本次识别和笔迹？点右上角减号可以暂时收起。'
              : '继续将替换当前修改过的内容。'}
          </p>
          <div className="chat-confirm">
            <button onClick={() => decide(undefined)}>取消</button>
            <button className="chat-danger" onClick={() => proceed(decision)}>
              {decision === 'back' ? '放弃并返回' : '确认替换'}
            </button>
          </div>
        </div>
      ) : (
        !draw && (
          <div className="chat-bottom chat-confirm">
            <button onClick={() => request('back')}>返回提问</button>
            {showEditor && !busy ? (
              <button
                className="chat-primary"
                disabled={disabled || !text.trim() || blank || over > 0}
                onClick={() => append(text.trim())}
              >
                确认插入
              </button>
            ) : (
              <button className="chat-primary" disabled={busy || !photo} onClick={() => request('read')}>
                {busy ? '请稍候' : action}
              </button>
            )}
          </div>
        )
      )}
    </>
  );
}
