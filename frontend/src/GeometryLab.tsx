import { useId, useRef, useState } from 'react';
import type { PointerEvent, KeyboardEvent } from 'react';
import { MathBlock } from './components';
import { CourseLinks } from './Foundations';
import { det2, rank2, transform2, multiply2, matrixLatex, areaKind } from './geometry';
import type { Matrix2, Vector2 } from './geometry';

const clamp=(value:number)=>Math.max(-3,Math.min(3,Math.round(value*2)/2));
const point=(v:Vector2)=>`${v[0]*50},${-v[1]*50}`;
export function TransformationPlot({matrix,onChange}:{matrix:Matrix2;onChange?:(matrix:Matrix2)=>void}) {
 const id=useId().replace(/:/g,'');
 const svg=useRef<SVGSVGElement>(null),drag=useRef<number|null>(null);
 const columns:Vector2[]=[[matrix[0],matrix[2]],[matrix[1],matrix[3]]];
 const setColumn=(index:number,x:number,y:number)=>{const next:Matrix2=[...matrix];next[index]=clamp(x);next[index+2]=clamp(y);onChange?.(next);};
 const move=(event:PointerEvent<SVGCircleElement>)=>{
   if(drag.current===null||!svg.current)return;
   const transform=svg.current.getScreenCTM();if(!transform)return;
   const p=svg.current.createSVGPoint();p.x=event.clientX;p.y=event.clientY;
   const position=p.matrixTransform(transform.inverse());setColumn(drag.current,position.x/50,-position.y/50);
 };
 const keyMove=(event:KeyboardEvent<SVGCircleElement>,index:number)=>{
   const delta:Record<string,Vector2>={ArrowLeft:[-.5,0],ArrowRight:[.5,0],ArrowUp:[0,.5],ArrowDown:[0,-.5]};
   if(!delta[event.key])return;event.preventDefault();setColumn(index,columns[index][0]+delta[event.key][0],columns[index][1]+delta[event.key][1]);
 };
 const ticks=Array.from({length:9},(_,i)=>i-4);
 return <svg ref={svg} className="transformation-plot" viewBox="-225 -225 450 450" aria-label="矩阵变换前后的坐标网格">
   <defs><clipPath id={'clip-'+id}><rect x="-225" y="-225" width="450" height="450"/></clipPath><marker id={'arrow-'+id} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker></defs>
   <g clipPath={`url(#clip-${id})`}>
     {ticks.map(n=><g key={n}><line x1={-225} y1={n*50} x2={225} y2={n*50} stroke="#e0e6ef"/><line x1={n*50} y1={-225} x2={n*50} y2={225} stroke="#e0e6ef"/></g>)}
     {ticks.map(n=><g key={n} opacity=".42"><polyline points={[transform2(matrix,[-4,n]),transform2(matrix,[4,n])].map(point).join(' ')} stroke="#7598c6" fill="none"/><polyline points={[transform2(matrix,[n,-4]),transform2(matrix,[n,4])].map(point).join(' ')} stroke="#7598c6" fill="none"/></g>)}
     <line x1="-225" y1="0" x2="225" y2="0" stroke="#a6b5c9"/><line x1="0" y1="-225" x2="0" y2="225" stroke="#a6b5c9"/>
     <rect x="0" y="-50" width="50" height="50" fill="none" stroke="#95a4b6" strokeDasharray="4 3"/>
     <polygon points={[[0,0],columns[0],[columns[0][0]+columns[1][0],columns[0][1]+columns[1][1]],columns[1]].map(v=>point(v as Vector2)).join(' ')} fill={det2(matrix)<0?'#eac57855':'#4e8ee833'} stroke={det2(matrix)<0?'#b18336':'#467bc3'} strokeWidth="1.5"/>
     {columns.map((v,i)=><g key={i}><line x1="0" y1="0" x2={v[0]*50} y2={-v[1]*50} stroke={i?'#138273':'#2859d8'} strokeWidth="3" markerEnd={`url(#arrow-${id})`}/><text x={v[0]*50+10} y={-v[1]*50-12} fill={i?'#138273':'#2859d8'} fontSize="13">{i?'第二列':'第一列'}</text>{onChange&&<circle role="button" tabIndex={0} aria-label={`拖动第 ${i+1} 列向量，方向键调整坐标`} cx={v[0]*50} cy={-v[1]*50} r="10" fill={i?'#138273':'#2859d8'} stroke="white" strokeWidth="3" style={{touchAction:'none'}} onPointerDown={event=>{event.preventDefault();drag.current=i;event.currentTarget.setPointerCapture(event.pointerId);}} onPointerMove={move} onPointerUp={event=>{drag.current=null;event.currentTarget.releasePointerCapture(event.pointerId);}} onPointerCancel={()=>{drag.current=null;}} onKeyDown={event=>keyMove(event,i)}/>}</g>)}
     <circle cx="0" cy="0" r="3" fill="#425a77"/><text x="205" y="-9" fontSize="13" fill="#62738b">x</text><text x="8" y="-207" fontSize="13" fill="#62738b">y</text><text x="50" y="17" fontSize="11" fill="#62738b">1</text><text x="8" y="-50" fontSize="11" fill="#62738b">1</text>
   </g>
 </svg>;
}

export function GeometryLab() {
 const [matrix,setMatrix]=useState<Matrix2>([1,0,0,1]);
 const [prediction,setPrediction]=useState(''),[revealed,setRevealed]=useState(false);
 const [order,setOrder]=useState<'AB'|'BA'>('AB'),[stage,setStage]=useState(0);
 const change=(next:Matrix2)=>{setMatrix(next);setRevealed(false);setPrediction('');};
 const presets:{label:string;matrix:Matrix2}[]=[{label:'单位矩阵',matrix:[1,0,0,1]},{label:'横向拉伸',matrix:[2,0,0,1]},{label:'左右翻转',matrix:[-1,0,0,1]},{label:'压成直线',matrix:[1,2,1,2]},{label:'全部归零',matrix:[0,0,0,0]}];
 const choices=[['larger','面积放大'],['same','面积不变'],['smaller','面积缩小'],['zero','面积归零']];
 const rotation:Matrix2=[0,-1,1,0],stretch:Matrix2=[2,0,0,1];
 const first=order==='AB'?stretch:rotation,product=order==='AB'?multiply2(rotation,stretch):multiply2(stretch,rotation);
 const active:Matrix2=stage===0?[1,0,0,1]:stage===1?first:product;
 return <div className="geometry-lab workshop-content"><div className="workshop-heading"><span>二维几何实验</span><h2>动一列，看看整个平面怎样变。</h2><p>蓝色与绿色分别是两个基向量的去向。拖动圆点，或用下面的数值控件调整。</p></div>
   <div className="geometry-presets">{presets.map(preset=><button key={preset.label} className="button secondary" onClick={()=>change(preset.matrix)}>{preset.label}</button>)}</div>
   <div className="geometry-workspace"><div className="geometry-canvas"><TransformationPlot matrix={matrix} onChange={change}/><p>灰色虚线：原单位正方形；彩色区域：变换后的图形。每格为 1。圆点也支持方向键，步长 0.5。</p></div><div className="geometry-controls"><MathBlock value={'A='+matrixLatex(matrix)}/><div className="matrix-inputs">{matrix.map((value,i)=><label key={i}>第 {Math.floor(i/2)+1} 行第 {i%2+1} 列<input aria-label={`几何矩阵第 ${Math.floor(i/2)+1} 行第 ${i%2+1} 列`} type="number" min={-3} max={3} step={.5} value={value} onChange={event=>{const value=event.target.valueAsNumber;if(Number.isFinite(value)){const next:Matrix2=[...matrix];next[i]=clamp(value);change(next);}}}/></label>)}</div>
     <div className="geometry-prediction"><h3>先预测，再核对</h3><p>与原单位正方形相比，面积会怎样变化？</p><div>{choices.map(([key,label])=><button key={key} aria-pressed={prediction===key} onClick={()=>{setPrediction(key);setRevealed(false);}}>{label}</button>)}</div><button className="button primary" disabled={!prediction} onClick={()=>setRevealed(true)}>核对预测</button><button className="text-button" onClick={()=>{setPrediction('');setRevealed(true);}}>直接观察结果</button></div>
     {revealed&&<div className="geometry-result" role="status">{prediction&&<strong>{prediction===areaKind(matrix)?'预测正确':'再对照图形想一想'}</strong>}<MathBlock value={String.raw`\det(A)=${det2(matrix)},\quad\operatorname{rank}(A)=${rank2(matrix)}`}/><p>面积倍率为 {Math.abs(det2(matrix))}；{rank2(matrix)===0?'所有点都压到原点。':rank2(matrix)===1?'平面压成直线，矩阵不可逆。':`矩阵可逆，${det2(matrix)<0?'方向翻转':'方向保持'}。`}</p></div>}
   </div></div>
   <section className="composition-lab"><div><h3>换个顺序，结果会一样吗？</h3><p>A 是逆时针旋转 90°，B 是横向拉伸 2 倍。这里都作用于列向量，右边的矩阵先执行。</p><MathBlock value={'A='+matrixLatex(rotation)+String.raw`,\quad B=`+matrixLatex(stretch)}/><div className="workshop-actions"><button aria-pressed={order==='AB'} onClick={()=>{setOrder('AB');setStage(0);}}>AB：先 B 后 A</button><button aria-pressed={order==='BA'} onClick={()=>{setOrder('BA');setStage(0);}}>BA：先 A 后 B</button></div><p className="composition-stage">{stage===0?'原始平面':stage===1?'完成第一个变换':'两个变换都完成'}</p><button className="button primary" onClick={()=>setStage(value=>(value+1)%3)}>{stage===2?'重新观察':'前进一步'}</button><MathBlock value={String.raw`(1,1)^T\longmapsto(${transform2(active,[1,1]).join(",")})^T`}/><p>比较最终结果：AB 得到 (−1,2)，BA 得到 (−2,1)。</p></div><TransformationPlot matrix={active}/></section>
   <CourseLinks section="geometry"/>
 </div>;
}
