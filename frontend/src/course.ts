export type CourseChapter = { id: string; title: string; number: number; summary: string };
export type CourseTopic = { title: string; chapter_id: string; section: string; prerequisites: string[] };
export type CourseLessonData = {
  intro: string; intuition: string; formula: string; conditions: string[]; method: string[];
  examples: {title: string; prompt: string; steps: {explanation: string; latex: string}[]; conclusion: string}[];
  counterexample: {claim: string; case: string; reason: string}; pitfalls: string[];
  recall: {question: string; answer: string}[]; sources: {label: string; url: string}[]; keywords: string[];
};
// IDs match the versioned course API; labels remain usable while private data loads.
export const CHAPTERS: CourseChapter[] = [
  {id:'determinants',title:'行列式',number:1,summary:'从二阶计算到展开性质'},
  {id:'matrices',title:'矩阵与初等变换',number:2,summary:'运算、消元、可逆与秩'},
  {id:'systems',title:'线性方程组',number:3,summary:'解的存在、结构与自由变量'},
  {id:'vectors',title:'向量与空间',number:4,summary:'组合、基与正交投影'},
  {id:'eigen',title:'特征值与对角化',number:5,summary:'特征方向与换基'},
  {id:'quadratic',title:'二次型',number:6,summary:'合同变换与正定性'},
];

export function chapterOf(id: string, metadata?: string) {
  if (metadata) return metadata;
  return id==='determinant' ? 'determinants' : 'matrices';
}

export function scopeMinutes(scope: string[], topics: Record<string, CourseTopic>) {
  return scope.length * 27 + scope.filter(id => topics[id]).length * 2;
}
