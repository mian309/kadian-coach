import { useEffect, useState } from 'react';
import { BookOpen, Compass, Move, ListOrdered } from 'lucide-react';
import { Foundations } from './Foundations';
import { GeometryLab } from './GeometryLab';
import { EliminationLab } from './EliminationLab';

export type WorkshopMode='concept'|'foundation'|'geometry'|'elimination';
export function WorkshopNav({mode,onMode}:{mode:WorkshopMode;onMode:(mode:WorkshopMode)=>void}) {
 const items=[{id:'concept',title:'知识讲解',note:'条件、反例与自测',icon:BookOpen},{id:'foundation',title:'入门三课',note:'向量 → 线性组合 → 矩阵',icon:Compass},{id:'geometry',title:'几何实验',note:'拖动向量，观察变化',icon:Move},{id:'elimination',title:'消元训练',note:'选下一步，算整行',icon:ListOrdered}] as const;
 return <nav className="workshop-switcher" aria-label="知识实验室模块">{items.map(item=><button key={item.id} aria-pressed={mode===item.id} onClick={()=>onMode(item.id)}><item.icon size={20}/><span><strong>{item.title}</strong><small>{item.note}</small></span></button>)}</nav>;
}
export function LearningWorkshop({mode,onMode,onConcept}:{mode:WorkshopMode;onMode:(mode:WorkshopMode)=>void;onConcept:(id:string)=>void}) {
 const [visited,setVisited]=useState(false);
 useEffect(()=>{if(mode==='elimination')setVisited(true);},[mode]);
 return <><div hidden={mode!=='foundation'}><Foundations onGeometry={()=>onMode('geometry')} onConcept={onConcept}/></div><div hidden={mode!=='geometry'}><GeometryLab/></div>{visited&&<div hidden={mode!=='elimination'}><EliminationLab/></div>}</>;
}
