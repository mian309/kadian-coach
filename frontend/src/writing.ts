export function hasBlankSlot(text: string) {
  if (/(?:[_^]|\\(?:hat|sqrt|frac))\s*\{\s*\}/.test(text)) return true;
  // Find the denominator even when the selected numerator contains groups.
  for (const m of text.matchAll(/\\frac\s*\{/g)) {
    let depth = 1;
    for (let i = m.index + m[0].length; i < text.length; i++) {
      if (text[i] === '\\') { i++; continue; }
      if (text[i] === '{') depth++;
      if (text[i] === '}' && --depth === 0) {
        if (/^\s*\{\s*\}/.test(text.slice(i + 1))) return true;
        break;
      }
    }
  }
  return false;
}

/** Apply an explicit edit to the selection. Never infer an absent operator. */
export function editFormula(value: string, start: number, end: number, mark: string) {
  const selected = value.slice(start, end);
  const group = ['_', '^', '\\hat', '\\sqrt', '\\frac'].includes(mark);
  const piece = group ? mark + '{' + selected + '}' + (mark === '\\frac' ? '{}' : '') : mark;
  const caret = !group ? piece.length : !selected ? mark.length + 1 : piece.length - Number(mark === '\\frac');
  return { value: value.slice(0, start) + piece + value.slice(end), caret: start + caret };
}

export function insertSymbol(value: string, start: number, end: number, symbol: string, limit = 800) {
  const next = value.slice(0, start) + symbol + value.slice(end);
  return next.length > limit ? null : { value: next, caret: start + symbol.length };
}

export function writingCue(kind: string, goal: string, index: number) {
  if (kind === 'assumption') return index ? '写下你的判断' : '输入已知条件，如 A.T = A';
  if (kind === 'row' && index === 0) return '如 R2 <- R2 - 倍数*R1';
  if (index > 0) return '继续推导（选填）';
  return goal ? '在这里写算式，或填 ' + goal + ' = …' : '在这里写下第一步算式';
}

export function choosePhoto(input: HTMLInputElement | null, camera: boolean) {
  if (!input) return;
  if (camera) input.setAttribute('capture', 'environment');
  else input.removeAttribute('capture');
  input.click();
}
