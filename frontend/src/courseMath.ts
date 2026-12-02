// Small exact models behind the teaching controls; angles are degrees.
export function spanFormula(dependent: boolean, x: number, y: number) {
  return String.raw`u=\begin{pmatrix}1\\0\end{pmatrix},\ w=\begin{pmatrix}${dependent?2:0}\\${dependent?0:1}\end{pmatrix},\ au+bw=\begin{pmatrix}${x}\\${y}\end{pmatrix}`;
}

export function eigenDirection(angle: number, mode: string) {
  const theta=angle*Math.PI/180,x=Math.cos(theta),y=Math.sin(theta);
  const ax=mode==='jordan'?2*x+y:2*x, ay=mode==='singular'?0:mode==='jordan'?2*y:y;
  return {x,y,ax,ay,same:Math.abs(x*ay-y*ax)<1e-8,lambda:x*ax+y*ay};
}

export function quadraticDirection(angle: number, mode: string) {
  const [a,b,c]=mode==='positive'?[2,1,2]:mode==='semi'?[1,1,1]:[1,0,-1];
  const theta=angle*Math.PI/180,x=Math.cos(theta),y=Math.sin(theta);
  const value=a*x*x+2*b*x*y+c*y*y,mid=(a+c)/2,delta=Math.sqrt(((a-c)/2)**2+b*b);
  return {value,lo:mid-delta,hi:mid+delta};
}
