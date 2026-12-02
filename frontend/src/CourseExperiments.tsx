import { useState } from 'react';
import { MathBlock } from './components';
import { eigenDirection, quadraticDirection, spanFormula } from './courseMath';

const fmt = (x: number) => Math.abs(x) < 1e-8 ? '0' : Number(x.toFixed(3)).toString();
function VectorPlot({ vectors, scale = 32, label }: { vectors: {x:number;y:number;color:string;name:string}[]; scale?:number; label:string }) {
  return <svg viewBox="0 0 360 260" role="img" aria-label={label} className="course-plot"><line x1="15" y1="130" x2="345" y2="130" stroke="#bdcbdf"/><line x1="180" y1="15" x2="180" y2="245" stroke="#bdcbdf"/><text x="338" y="148">x</text><text x="190" y="22">y</text><text x="185" y="146">0</text>{vectors.map((v,i)=>{const x=180+v.x*scale,y=130-v.y*scale;return <g key={i}><line x1="180" y1="130" x2={x} y2={y} stroke={v.color} strokeWidth={3} strokeDasharray={i===0?'6 4':undefined}/><circle cx={x} cy={y} r="4" fill={v.color}/><text x={x+6} y={y-8-i*3} fill={v.color}>{v.name}</text></g>;})}</svg>;
}

function SpanExperiment() {
  const [a,setA]=useState(1),[b,setB]=useState(1),[dependent,setDependent]=useState(false);
  const x=dependent?a+2*b:a,y=dependent?0:b;
  return <><div className="course-lab-controls"><label><input type="checkbox" checked={dependent} onChange={e=>setDependent(e.target.checked)}/>把第二个方向改成第一个方向的两倍</label><label>系数 a：{a}<input aria-label="线性组合系数 a" type="range" min="-3" max="3" value={a} onChange={e=>setA(+e.target.value)}/></label><label>系数 b：{b}<input aria-label="线性组合系数 b" type="range" min="-3" max="3" value={b} onChange={e=>setB(+e.target.value)}/></label></div><div className="course-lab-result"><VectorPlot scale={110/Math.max(3,Math.abs(x),Math.abs(y))} label="蓝色为第一个方向，橙色为第二个方向，绿色为组合结果" vectors={[{x:1,y:0,name:'u',color:'#2855d9'},{x:dependent?2:0,y:dependent?0:1,name:'w',color:'#b66d22'},{x,y,name:'au+bw',color:'#208061'}]}/><MathBlock value={spanFormula(dependent,x,y)}/><p aria-live="polite">{dependent?'两个方向共线，任何组合仍在 x 轴上，无法到达 (0,1)。向量数量是 2，张成空间的维数却只有 1。':'两个独立方向可以表示平面中任意向量。试着令 a=2、b=−1，组合结果就是 (2,−1)。'}</p></div></>;
}

function EigenExperiment() {
  const [angle,setAngle]=useState(45),[mode,setMode]=useState('diagonal');
  const {x,y,ax,ay,same,lambda}=eigenDirection(angle,mode);
  return <><div className="course-lab-controls"><label>选择变换<select aria-label="特征方向实验矩阵" value={mode} onChange={e=>setMode(e.target.value)}><option value="diagonal">不同特征值：diag(2,1)</option><option value="jordan">重根：[[2,1],[0,2]]</option><option value="singular">含零特征值：diag(2,0)</option></select></label><label>向量方向：{angle}°<input aria-label="特征向量角度" type="range" min="0" max="180" value={angle} onChange={e=>setAngle(+e.target.value)}/></label><div className="course-lab-presets">{[0,45,90].map(n=><button key={n} className="button secondary" onClick={()=>setAngle(n)}>{n}°</button>)}</div></div><div className="course-lab-result"><VectorPlot label="虚线蓝色表示原向量 v，实线绿色表示变换后 Av" vectors={[{x,y,name:'v',color:'#2855d9'},{x:ax,y:ay,name:'Av',color:'#208061'}]}/><p aria-live="polite">{same?`当前满足 Av=λv，λ=${fmt(lambda)}。${Math.abs(lambda)<1e-8?'v 非零，但 Av 为零，仍是合法的特征向量。':'v 是这个矩阵的特征向量。'}`:'当前 Av 与 v 不共线，因此这个方向不是特征方向。'}</p><small>{mode==='jordan'?'重根 2 并没有带来两个独立特征方向，因此这个二阶矩阵不能对角化。':'把角度调整到 0° 或 90°，观察两个方向分别被怎样缩放。'} 图中小数只作直观展示，不计入判题。</small></div></>;
}

function QuadraticExperiment() {
  const [mode,setMode]=useState('positive'),[angle,setAngle]=useState(45);
  const {value,lo,hi}=quadraticDirection(angle,mode);
  const points=Array.from({length:73},(_,i)=>`${30+i*4},${130-quadraticDirection(i*5,mode).value*28}`).join(' ');
  return <><div className="course-lab-controls"><label>选择二次型<select aria-label="二次型实验类型" value={mode} onChange={e=>setMode(e.target.value)}><option value="positive">正定：2x²+2xy+2y²</option><option value="semi">半正定：(x+y)²</option><option value="indefinite">不定：x²−y²</option></select></label><label>单位向量方向：{angle}°<input aria-label="二次型测试角度" type="range" min="0" max="360" step="5" value={angle} onChange={e=>setAngle(+e.target.value)}/></label></div><div className="course-lab-result"><svg viewBox="0 0 360 240" role="img" aria-label="单位圆各方向上二次型的值，横轴角度，纵轴函数值" className="course-plot"><line x1="30" y1="130" x2="330" y2="130" stroke="#bdcbdf"/><line x1="30" y1="30" x2="30" y2="210" stroke="#bdcbdf"/><polyline points={points} fill="none" stroke="#2855d9" strokeWidth="3"/><circle cx={30+angle*.8} cy={130-value*28} r="5" fill="#b66d22"/><text x="10" y="126">0</text><text x="30" y="227">0°</text><text x="290" y="227">360°</text><text x="40" y="22">q(θ)</text></svg><p aria-live="polite">当前单位向量代入后 q={fmt(value)}；所有单位方向的最小值为 {fmt(lo)}，最大值为 {fmt(hi)}。</p><p>{mode==='positive'?'最小值仍大于 0，所以任意非零向量的二次型值都为正。':mode==='semi'?'值不会为负，但在 135° 等方向为 0；这是半正定，不能称为正定。':'在不同方向出现正值和负值，因此是不定二次型。'}</p><small>判别依据是二阶实对称矩阵的特征值界，不是仅凭图中几个采样点。</small></div></>;
}

export function CourseExperiment({concept}:{concept:string}) {
  const type=['linear-combination','linear-independence','basis-dimension'].includes(concept)?'span':['eigenvalues','eigenvectors','diagonalization'].includes(concept)?'eigen':['quadratic-form','positive-definite'].includes(concept)?'quadratic':null;
  if(!type)return null;
  return <section className="course-lab"><div className="deep-heading"><div><span className="lesson-kicker">改变条件，看结果怎样变化</span><h3>{type==='span'?'两个向量，一定给出两个方向吗？':type==='eigen'?'什么方向经过矩阵后保持不变？':'不正定，就一定是不定吗？'}</h3></div></div><div className="course-lab-grid">{type==='span'?<SpanExperiment/>:type==='eigen'?<EigenExperiment/>:<QuadraticExperiment/>}</div></section>;
}
