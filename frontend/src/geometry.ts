export type Matrix2 = [number,number,number,number];
export type Vector2 = [number,number];
export function det2(a:Matrix2) { return a[0]*a[3]-a[1]*a[2]; }
export function rank2(a:Matrix2) { return a.every(value=>value===0)?0:det2(a)===0?1:2; }
export function transform2(a:Matrix2,v:Vector2):Vector2 { return [a[0]*v[0]+a[1]*v[1],a[2]*v[0]+a[3]*v[1]]; }
export function multiply2(a:Matrix2,b:Matrix2):Matrix2 {
  return [a[0]*b[0]+a[1]*b[2],a[0]*b[1]+a[1]*b[3],a[2]*b[0]+a[3]*b[2],a[2]*b[1]+a[3]*b[3]];
}
export function areaKind(a:Matrix2) { const area=Math.abs(det2(a));return area===0?'zero':area===1?'same':area>1?'larger':'smaller'; }
export function matrixLatex(a:Matrix2) { return `\\begin{pmatrix}${a[0]}&${a[1]}\\\\${a[2]}&${a[3]}\\end{pmatrix}`; }
