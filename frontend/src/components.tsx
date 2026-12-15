import {
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type PointerEvent,
} from "react";
import { lazy } from "react";
import { LazyContent } from "./LazyContent";
import { Eraser, PenLine, RotateCcw, Trash2, X } from "lucide-react";

const RenderedMath = lazy(() => import("./RenderedMath"));

export function MathBlock({value, inline = false}: {value: string; inline?: boolean}) {
  const fallback = <span className={inline ? "math-inline" : "math-block"}>{value}</span>;
  return <LazyContent plain={fallback}><RenderedMath value={value} inline={inline}/></LazyContent>;
}
export function Modal({
  title,
  children,
  close,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  wide?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-label={title}
      className={"modal " + (wide ? "wide" : "")}
      onCancel={close}
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <div className="modal-heading">
        <h2>{title}</h2>
        <button className="icon-button" aria-label="关闭弹窗" onClick={close}>
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
type Point = { x: number; y: number };
export type Stroke = { points: Point[]; erase: boolean };
export function Handwriting({
  onSave,
  busy,
  strokes,
}: {
  strokes: {current: Stroke[]};
  onSave: (file: File) => void;
  busy: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const drawing = useRef<number | null>(null);
  const [erase, setErase] = useState(false);
  const [count, setCount] = useState(strokes.current.length);
  const paint = () => {
    const canvas = ref.current,
      ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (const stroke of strokes.current) {
      ctx.strokeStyle = stroke.erase ? "#fff" : "#182b49";
      ctx.lineWidth = stroke.erase ? 25 : 3;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.beginPath();
      stroke.points.forEach((p, i) =>
        i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y),
      );
      ctx.stroke();
    }
  };
  useEffect(paint, []);
  useEffect(()=>{
    const warn = (event: BeforeUnloadEvent) => {
      if (strokes.current.length) event.preventDefault();
    };
    window.addEventListener('beforeunload',warn);
    return ()=>window.removeEventListener('beforeunload',warn);
  },[strokes]);
  const point = (event: PointerEvent<HTMLCanvasElement>): Point => {
    const r = event.currentTarget.getBoundingClientRect();
    return {
      x: ((event.clientX - r.left) * 900) / r.width,
      y: ((event.clientY - r.top) * 600) / r.height,
    };
  };
  return (
    <div className="handwriting">
      <div className="draw-toolbar">
        <button
          aria-pressed={!erase} disabled={busy}
          className={erase ? "" : "selected"}
          onClick={() => setErase(false)}
        >
          <PenLine size={15} />笔
        </button>
        <button
          aria-pressed={erase} disabled={busy}
          className={erase ? "selected" : ""}
          onClick={() => setErase(true)}
        >
          <Eraser size={15} />
          橡皮
        </button>
        <button
          onClick={() => {
            strokes.current.pop();
            paint();
            setCount(strokes.current.length);
          }}
          disabled={!count || busy}
        >
          <RotateCcw size={15} />
          撤销
        </button>
        <button
          aria-label="清空画布" disabled={!count || busy}
          onClick={() => {
            strokes.current = [];
            setErase(false);
            paint();
            setCount(0);
          }}
        >
          <Trash2 size={15} />
        </button>
      </div>
      <div className="ink-paper">
      {!count && <span aria-hidden="true"><PenLine size={21} /> 用手指或触控笔在这里写</span>}
      <canvas
        ref={ref}
        width={900}
        height={600}
        aria-label="手写草稿画布"
        onPointerDown={(event) => {
          if (busy || drawing.current !== null || event.button !== 0) return;
          drawing.current = event.pointerId;
          event.currentTarget.setPointerCapture(event.pointerId);
          const p = point(event);
          strokes.current.push({
            erase,
            points: [p, { x: p.x + 0.1, y: p.y + 0.1 }],
          });
          setCount(strokes.current.length);
          paint();
        }}
        onPointerMove={(event) => {
          if (drawing.current === event.pointerId) {
            strokes.current.at(-1)?.points.push(point(event));
            paint();
          }
        }}
        onLostPointerCapture={event => {
          if (event.pointerId === drawing.current) drawing.current = null;
        }}
      />
      </div>
      <p className="subtle">每行写一步。刷新会清空笔迹，请先保存并识别。</p>
      <button
        className="button secondary full"
        disabled={!count || busy}
        onClick={() =>
          ref.current?.toBlob((blob) => {
            if (blob)
              onSave(
                new File([blob], "handwriting.png", { type: "image/png" }),
              );
          })
        }
      >
        保存草稿并识别
      </button>
    </div>
  );
}
export function CropImage({
  src,
  onChange,
}: {
  src: string;
  onChange: (crop: number[] | null) => void;
}) {
  const start = useRef<Point | null>(null);
  const [selection, setSelection] = useState<number[] | null>(null);
  useEffect(() => {
    setSelection(null);
  }, [src]);
  const point = (event: PointerEvent<HTMLDivElement>) => {
    const r = event.currentTarget.getBoundingClientRect();
    return {
      x: Math.min(1, Math.max(0, (event.clientX - r.left) / r.width)),
      y: Math.min(1, Math.max(0, (event.clientY - r.top) / r.height)),
    };
  };
  return (
    <>
      <div
        className="crop-area"
        onPointerDown={(event) => {
          start.current = point(event);
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => {
          if (start.current) {
            const end = point(event);
            setSelection([
              Math.min(start.current.x, end.x),
              Math.min(start.current.y, end.y),
              Math.max(start.current.x, end.x),
              Math.max(start.current.y, end.y),
            ]);
          }
        }}
        onPointerUp={() => {
          start.current = null;
          if (
            selection &&
            selection[2] - selection[0] >= 0.02 &&
            selection[3] - selection[1] >= 0.02
          )
            onChange(selection);
          else {
            setSelection(null);
            onChange(null);
          }
        }}
        onPointerCancel={() => {
          start.current = null;
          setSelection(null);
          onChange(null);
        }}
      >
        <img
          src={src}
          alt="本次练习原稿，可拖动选择识别区域"
          draggable={false}
        />
        {selection && (
          <div
            className="crop-selection"
            style={{
              left: `${selection[0] * 100}%`,
              top: `${selection[1] * 100}%`,
              width: `${(selection[2] - selection[0]) * 100}%`,
              height: `${(selection[3] - selection[1]) * 100}%`,
            }}
          />
        )}
      </div>
      <div className="crop-caption">
        拖动框选完整公式或矩阵{" "}
        <button
          className="text-button"
          onClick={() => {
            setSelection(null);
            onChange(null);
          }}
        >
          使用整图
        </button>
      </div>
    </>
  );
}
