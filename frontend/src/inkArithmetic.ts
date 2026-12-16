import type { Stroke } from './components';

type Point = { x: number; y: number };
const length = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);
function bounds(points: Point[]) {
  let left = Infinity,
    top = Infinity,
    right = -Infinity,
    bottom = -Infinity;
  for (const { x, y } of points) {
    left = Math.min(left, x);
    right = Math.max(right, x);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y);
  }
  return {
    left,
    top,
    right,
    bottom,
    w: right - left,
    h: bottom - top,
    x: (right + left) / 2,
    y: (bottom + top) / 2,
  };
}
// Equal arc length makes the comparison independent of input speed and density.
function trace(points: Point[]) {
  const { left, top, w, h } = bounds(points);
  const lengths = [0];
  for (let i = 1; i < points.length; i++) lengths.push(lengths[i - 1] + length(points[i - 1], points[i]));
  const total = lengths.at(-1)!;
  if (total < 1 || !h) return [];
  let j = 1;
  return Array.from({ length: 24 }, (_, i) => {
    const t = (total * i) / 23;
    while (j < points.length - 1 && lengths[j] < t) j++;
    const a = points[j - 1],
      b = points[j];
    const r = (t - lengths[j - 1]) / (lengths[j] - lengths[j - 1] || 1);
    return { x: (a.x + (b.x - a.x) * r - left - w / 2) / h, y: (a.y + (b.y - a.y) * r - top) / h };
  });
}
// Single-stroke digits only. Ambiguous marks are left to the full formula OCR.
const shapes = [
  ['0', '30,0 10,8 0,49 9,90 30,100 53,90 61,50 54,10 30,0'],
  ['1', '0,0 0,100'],
  ['1', '0,30 32,0 32,100'],
  ['2', '0,24 9,7 32,0 52,12 54,31 1,100 64,100'],
  ['3', '0,9 23,0 50,8 51,27 24,46 50,52 58,74 46,94 21,100 0,88'],
  ['4', '46,0 0,62 68,62 48,62 48,17 48,100'],
  ['5', '55,0 8,0 4,45 29,36 53,44 59,73 44,96 21,100 0,90'],
  ['6', '51,0 23,14 2,55 8,88 25,100 48,96 59,72 49,51 33,45 3,56'],
  ['7', '0,0 62,0 20,100'],
  ['8', '31,45 7,26 9,7 29,0 51,9 52,26 5,67 4,90 30,100 56,92 55,69 31,45'],
  ['9', '55,37 28,52 3,42 0,17 19,2 44,0 57,17 52,100'],
].map(([symbol, path]) => ({
  symbol,
  points: trace(
    path.split(' ').map((pair) => {
      const [x, y] = pair.split(',').map(Number);
      return { x, y };
    }),
  ),
}));
function digit(points: Point[]) {
  const sample = trace(points);
  if (!sample.length) return;
  function distance(template: Point[]) {
    return sample.reduce((d, p, i) => d + length(p, template[i]), 0) / sample.length;
  }
  const sorted = shapes
    .map(({ symbol, points }) => ({
      symbol,
      error: Math.min(distance(points), distance([...points].reverse())),
    }))
    .sort((a, b) => a.error - b.error);
  const best = sorted[0];
  if (best.error > 0.11 || sorted.some((x) => x.symbol !== best.symbol && x.error - best.error < 0.055))
    return;
  return best.symbol;
}

type Line = ReturnType<typeof bounds> & { points: Point[] };

// One centered digit on each side of a continuous, nearly horizontal
// fraction bar. Require generous gaps, with no stray dots or crossed strokes.
function stacked(lines: Line[]) {
  if (lines.length !== 3) return;
  const [num, bar, den] = [...lines].sort((a, b) => a.y - b.y);
  if (
    bar.w < 55 ||
    bar.h > bar.w * 0.07 ||
    num.bottom + 6 > bar.top ||
    den.top < bar.bottom + 6 ||
    Math.min(num.h, den.h) < 40 ||
    num.h / den.h < 0.72 ||
    num.h / den.h > 1.4 ||
    Math.abs(bar.points[0].x - bar.points.at(-1)!.x) < 0.95 * bar.w
  )
    return;
  for (const mark of [num, den]) {
    if (
      mark.w > bar.w * 0.86 ||
      mark.h > bar.w * 1.65 ||
      mark.h < bar.w * 0.38 ||
      Math.abs(mark.x - bar.x) > bar.w * 0.17 ||
      Math.abs(mark.y - bar.y) > mark.h * 1.15
    )
      return;
  }
  const a = digit(num.points),
    b = digit(den.points);
  if (a && b && b !== '0') return '\\frac{' + a + '}{' + b + '}';
}

// The open 4 has an angled stroke that turns sharply into a shelf.
// An ordinary + lacks that initial diagonal.
function openFour(a: Line, b: Line, base: number) {
  if (
    a.points.length < 3 ||
    a.w < 0.37 * base ||
    a.w > 0.95 * base ||
    a.h < 0.42 * base ||
    a.h > 0.8 * base ||
    b.w > 0.14 * base ||
    b.h < 0.75 * base ||
    b.top > a.top + base * 0.25 ||
    b.bottom < a.bottom + base * 0.16 ||
    b.x < a.left + 0.52 * a.w ||
    b.x > a.left + 0.92 * a.w
  )
    return false;
  const points = a.points[0].y < a.points.at(-1)!.y ? a.points : [...a.points].reverse();
  const bend = points.findIndex((p) => p.x === a.left);
  if (
    bend <= 0 ||
    bend === points.length - 1 ||
    points[0].x < a.left + 0.42 * a.w ||
    points[0].y > a.top + 0.08 * base ||
    points.at(-1)!.x < a.right - 0.06 * base
  )
    return false;
  return (
    points.slice(bend).every((p) => p.y > a.bottom - 0.08 * base) &&
    points
      .slice(0, bend)
      .every((p) => Math.abs((p.y - a.top) / a.h + (p.x - a.left) / (points[0].x - a.left) - 1) < 0.2)
  );
}

// Suggestions are shown in the editor and always require confirmation.
export function inkArithmetic(strokes: Stroke[]): string | undefined {
  if (
    strokes.length < 3 ||
    strokes.length > 24 ||
    strokes.some((s) => s.erase || s.points.length < 2 || s.points.length > 4096)
  )
    return;
  const lines = strokes
    .map(({ points }) => ({ ...bounds(points), points }))
    .sort((a, b) => a.left - b.left);
  const box = bounds(strokes.flatMap((s) => s.points));
  const fraction = stacked(lines);
  if (fraction) return fraction;
  if (box.h < 45 || box.w < box.h) return;
  const groups: (typeof lines)[] = [];
  for (const line of lines) {
    const group = groups.at(-1);
    if (group && line.left <= Math.max(...group.map((g) => g.right)) + box.h * 0.025) group.push(line);
    else groups.push([line]);
  }
  let text = '';
  for (const group of groups) {
    const [a, b] = group;
    const base = box.h;
    const bar = (p: typeof a) => p.w > base * 0.25 && p.w < base * 1.4 && p.h < p.w * 0.13;
    const centered = (p: typeof a) => Math.abs(p.y - box.y) < base * 0.18;
    if (group.length === 1) {
      if (bar(a) && centered(a)) {
        text += '-';
        continue;
      }
      if (a.h < 0.76 * base || a.w > 0.94 * base || !centered(a)) return;
      const symbol = digit(a.points);
      if (!symbol) return;
      text += symbol;
    } else if (group.length === 2) {
      if (openFour(a, b, base)) {
        text += '4';
        continue;
      }
      const [h, v] = bar(a) ? [a, b] : [b, a];
      if (!bar(h) || Math.abs(h.x - v.x) > h.w * 0.2 || !centered(h) || !centered(v)) return;
      if (bar(v) && Math.abs(h.w - v.w) < h.w * 0.22 && Math.abs(h.y - v.y) > base * 0.08) text += '=';
      else if (v.w < v.h * 0.14 && v.h > h.w * 0.45 && v.h < h.w * 1.7 && Math.abs(h.y - v.y) < v.h * 0.23)
        text += '+';
      else return;
    } else return;
  }
  if (/^-?\d+(?:[+-]\d+)*(?:=-?\d+(?:[+-]\d+)*)?$/.test(text) && /\d[+=-]\d/.test(text)) return text;
}
