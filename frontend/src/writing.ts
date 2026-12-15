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
