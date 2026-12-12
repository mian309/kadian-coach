import { useId, type ReactNode } from 'react';
import type { Point, VisualQuestion } from './study';

const mint = '#81f3ce';
const gold = '#ffd081';
const origin: Point = [0, 0];
const plus = (a: Point, b: Point): Point => [a[0]+b[0], a[1]+b[1]];

// A unit has the same pixel length on both axes. In particular, right angles
// and distances survive resizing, including inside the mobile answer dialog.
export function StudyDiagram({ question: q, phase }: { question: VisualQuestion; phase: 0 | 1 }) {
  const id = useId();
  const area = q.kind === 'area';
  const curve = q.kind === 'curve';
  const vectors = q.kind === 'basis' || q.kind === 'projection';
  const [ox, oy, unit] = area ? [53, 194, q.id === 'shear' ? 35 : q.id === 'flatten' ? 40 : 53]
    : curve ? [169, 144, 24] : vectors ? [70, 200, 48] : q.kind === 'lines' ? [137, 149, 34] : [165, 116, 40];
  const x = (n: number) => ox + n * unit;
  const y = (n: number) => oy - n * unit;
  const pos = (p: Point) => x(p[0]) + ',' + y(p[1]);
  const line = (a: Point, b: Point, color: string, dash?: string) =>
    <line x1={x(a[0])} y1={y(a[1])} x2={x(b[0])} y2={y(b[1])} stroke={color} strokeWidth={dash ? 2 : 3} strokeDasharray={dash}/>;
  const dot = (p: Point, color: string) => <circle cx={x(p[0])} cy={y(p[1])} r="4.5" fill={color}/>;
  function arrow(a: Point, b: Point, color: string, label: string, side: number) {
    const angle = Math.atan2(y(b[1])-y(a[1]), x(b[0])-x(a[0]));
    const lx = x(b[0]) - (label.length > 1 ? 25 : 15) * Math.sin(angle) * side;
    const ly = y(b[1]) + 15 * Math.cos(angle) * side + (label === 'BAp' ? 12 : 0);
    return <g>{line(a,b,color)}
      <path fill={color} d="M 4 0 L -12 -6 L -9 0 L -12 6 Z" transform={'translate('+pos(b)+') rotate('+angle*180/Math.PI+')'}/>
      <text x={lx} y={ly+5} fill={color} textAnchor="middle" fontSize="20">{label}</text>
    </g>;
  }
  let marks: ReactNode;
  if (q.kind === 'curve') {
    const [a,b,c] = q.frames[phase].data;
    const points = Array.from({ length: 321 }, (_, i) => {
      const t = (i-160)/20;
      return pos([t, (a*t+b)*t+c]);
    });
    marks = <><polyline points={points.join(' ')} fill="none" stroke={mint} strokeWidth="3.5"/>
      {dot([-b/(2*a), c-b*b/(4*a)],gold)}
      {[-2,2].map(n=><text key={n} x={x(n)} y={oy+17} textAnchor="middle">{n}</text>)}</>;
  } else {
    const [u, v] = q.frames[phase].data;
    const end = plus(u,v);
    if (q.kind === 'lines') {
      const endpoints = ([m,b]: Point): [Point,Point] => [[-6,b-6*m],[6,b+6*m]];
      const same = u[0] === v[0] && u[1] === v[1];
      const ix = (v[1]-u[1])/(u[0]-v[0]);
      marks = <>{line(...endpoints(u),mint)}{line(...endpoints(v),gold,same ? '9 9' : undefined)}
        {Number.isFinite(ix) && dot([ix,ix*u[0]+u[1]],'#fff')}</>;
    } else if (q.kind === 'basis') {
      marks = <>{line(origin,end,'white','5 5')}{arrow(origin,u,mint,'',1)}{arrow(u,end,gold,'p',-1)}</>;
    } else if (q.kind === 'projection') {
      marks = <>{line([-1,-1],[5,5],'#c0fff0','4 5')}{line(u,v,'white','5 5')}
        {arrow(origin,u,mint,'p',1)}{arrow(origin,v,gold,'',-1)}
        {phase === 1 && <polyline points={[[2.2,1.8],[2,1.6],[1.8,1.8]].map(p=>pos(p as Point)).join(' ')} stroke="white" fill="none" strokeWidth="1.6"/>}</>;
    } else {
      const parallel = u[0]*v[1] === u[1]*v[0];
      const columns = area || ['undo','jordan','collapse'].includes(q.id);
      const composition = q.id === 'compose';
      const first = arrow(origin,u,mint,composition ? 'p' : columns ? 'u' : 'v',phase && q.id === 'swap' ? -1 : 1);
      const second = arrow(origin,v,gold,composition ? (phase ? 'BAp' : 'Ap') : columns ? 'v' : 'Av',
        phase && (q.id === 'swap' || composition) ? 1 : -1);
      marks = <>{area && <>
        <polygon points={[origin,u,end,v].map(pos).join(' ')} fill={'url(#'+id+'-fill)'}/>
        {line(u,end,gold,'6 5')}{line(v,end,mint,'6 5')}{dot(end,'#ffffff')}
      </>}
      {parallel ? <>{second}{first}</> : <>{first}{second}</>}</>;
    }
  }
  return <svg className="study-plot" viewBox="0 0 336 232" role="img"
    aria-label={q.frames[phase].label+'，'+q.frames[phase].caption}>
    <defs>
      <pattern id={id+'-grid'} width={unit} height={unit} x={ox} y={oy} patternUnits="userSpaceOnUse">
        <path d={'M '+unit+' 0 H0 V'+unit} stroke="#bbefe6" strokeOpacity=".23" fill="none" strokeWidth="1.35"/>
      </pattern>
      <linearGradient id={id+'-fill'} x2="1" y2="1">
        <stop stopColor="#72ffca" stopOpacity=".54"/><stop offset="1" stopColor="#61eedd" stopOpacity=".10"/>
      </linearGradient>
    </defs>
    <rect width="336" height="232" fill={'url(#'+id+'-grid)'}/>
    <path d={'M 8 '+oy+' H324 m-7 -4 7 4 -7 4 M '+ox+' 226 V10 m-4 7 4 -7 4 7'} stroke="#d5fff2" strokeOpacity=".66" strokeWidth="1.4" fill="none"/>
    <g fill="#dcf5f2" fontFamily="Georgia,serif" fontStyle="italic" fontSize="16">
      <text x={ox-19} y={oy+18}>O</text><text x="312" y={oy-10}>{curve?'t':'x'}</text>
      <text x={ox+10} y="18">{curve?'q':'y'}</text>
      {marks}
    </g>
  </svg>;
}

export function ChapterGlyph({ index }: { index: number }) {
  const shapes = [
    <><path d="M6 38 23 9 60 17 43 46Z" fill="currentColor" fillOpacity=".17"/>
      <path d="M6 38 23 9 60 17 43 46Z M23 9V41" strokeDasharray="3 3"/><path d="m23 9-17 29 37 8 M6 30v8l7-3"/></>,
    <><path d="M15 7H8v40h7m35-40h7v40h-7"/>
      {Array.from({length:9},(_,i)=><rect key={i} x={16+i%3*12} y={12+Math.floor(i/3)*12} width="7" height="7" rx="1" fill="currentColor" stroke="none" opacity={i%4===0?1:.33}/>)}</>,
    <><path d="M5 39h54M18 49V5" opacity=".45"/><path d="m6 11 50 32M12 47 51 6"/><circle cx="32" cy="27" r="4" fill="currentColor"/></>,
    <><path d="m8 45 15-34 33 19Z" fill="currentColor" fillOpacity=".12" strokeDasharray="3 3"/>
      <path d="m23 11 8 26" strokeDasharray="3 3"/><path d="m8 45 15-34m-7 3 7-3 3 7M8 45l48-15-6 7m6-7-8-3"/></>,
    <><ellipse cx="32" cy="27" rx="29" ry="14" transform="rotate(-32 32 27)" strokeDasharray="3 3" fill="currentColor" fillOpacity=".11"/>
      <path d="M6 44 59 9l-9 1m9-1-4 8M21 9l22 36 1-8m-1 8-7-3"/></>,
    <g transform="rotate(-30 32 27)">{[1,2,3].map(i=><ellipse key={i} cx="32" cy="27" rx={9*i} ry={6*i} fill="currentColor" fillOpacity=".09" opacity={1-i*.12}/>)}</g>,
  ];
  return <svg aria-hidden="true" viewBox="0 0 64 54" width="58" height="49" stroke="currentColor" strokeWidth="2.2" fill="none" strokeLinejoin="round" strokeLinecap="round">{shapes[index]}</svg>;
}
