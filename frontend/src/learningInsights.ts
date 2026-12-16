import type { CourseTopic } from './course';
import type { ExamAction } from './exam';

export const stageLabel = {
  unpracticed: '尚未练习', in_progress: '练习中', needs_repair: '待补强',
  verified: '结果已核对', independent: '独立答对', retained: '复测通过',
} as const;
export type Stage = keyof typeof stageLabel;
export type TopicProgress = {
  status: Stage; steps: number; independent: number; retest: number;
  exam_total: number; exam_correct: number; uncertain: number;
  mistakes: number; open: number; last_at: string | null; reason: string; action: ExamAction;
};
export type Mistake = {
  id: string; concept_id: string; source: 'session' | 'variant' | 'retest' | 'exam';
  feedback?: string | null; category: string; title: string; step: number | null; reason: string; advice: string;
  at: string; corrected_at: string | null; recovered_by_retry?: boolean; count: number; action: ExamAction;
};
export type LearningInsights = {
  topics: Record<string, TopicProgress>; mistakes: Mistake[]; total: number; open: number;
};

// A link describes why this particular prerequisite matters to the destination.
// These short retrieval questions are never counted as graded work.
export const bridges: Record<string, [string,string,string]> = {
  'determinant-properties/determinant': ['三阶展开后，每个余子式都是二阶行列式。','两行分别是 (2, 1)、(3, 4)，行列式是多少？','主对角线乘积减去副对角线乘积，2 × 4 − 1 × 3 = 5。'],
  'invertibility/determinant': ['用行列式判定方阵是否有逆矩阵。','方阵的两行相同，还能求逆吗？','不能。两行相同使行列式为 0。'],
  'invertibility/matrix-product': ['求出候选逆矩阵后，要用乘积检验。','同阶方阵 A、B 满足 AB = I，BA 等于什么？','也等于 I。这里用到了 A、B 都是同阶方阵。'],
  'rank/row-operation': ['先把矩阵化到阶梯形，再数主元。','用第二行减去第一行的两倍，秩会变吗？','不变。这一步可以用相反的行变换还原。'],
  'linear-systems/row-operation': ['消元必须同时更新等号右边。','消元后出现 0 = 2，方程组还有解吗？','无解。任何未知数都不能满足这行等式。'],
  'linear-systems/rank': ['比较系数矩阵与增广矩阵的秩，判断是否相容。','3 个未知数，两个秩都等于 2，有多少个自由变量？','有解，且有 3 − 2 = 1 个自由变量。'],
  'homogeneous-systems/linear-systems': ['把常数项换成零，检查哪些关于解的结论会改变。','齐次方程组可能无解吗？','不可能，零向量总是解。是否还有非零解取决于自由变量。'],
  'linear-combination/matrix-product': ['把列向量并成矩阵后，矩阵乘法就是按系数做线性组合。','A 的列是 u、v，将 A 乘以列向量 (2, −1)ᵀ，结果是什么？','得到 2u − v。'],
  'linear-independence/linear-combination': ['令组合结果为零，观察系数能否不全为零。','若 v = 2u，能写出一组非零系数使组合为零吗？','2u − v = 0，系数为 2 和 −1，两个向量线性相关。'],
  'linear-independence/rank': ['把向量排成列，比较列数与主元数。','4 个列向量组成的矩阵秩为 3，它们无关吗？','线性相关。只有 3 个主元列，齐次方程有自由变量。'],
  'basis-dimension/linear-independence': ['基既要张成空间，也不能包含多余向量。','在三维实向量空间里，三个线性无关的向量一定构成基吗？','是。向量个数等于维数，且线性无关。'],
  'orthogonality/linear-combination': ['投影向量要落在目标子空间中，先写成基向量的组合。','投到非零向量 u 张成的直线上，投影可以写成什么？','写成 cu，再用残差与 u 正交确定 c。'],
  'eigenvalues/determinant-properties': ['特征方程来自矩阵 A − λI 不可逆。','三角矩阵的对角元是 2、3、3，特征值是什么？','三角行列式等于对角元之积，特征值为 2 和 3，其中 3 是二重根。'],
  'eigenvectors/eigenvalues': ['每个特征空间都对应一个固定的特征值。','求出 λ = 2 后，下一步该解什么方程？','解 (A − 2I)x = 0，并从解中排除零向量。'],
  'eigenvectors/homogeneous-systems': ['特征向量是齐次方程组的非零解。','三阶矩阵 A − λI 的秩为 2，特征空间有几维？','维数是 3 − 2 = 1，取一个非零解就能作为基。'],
  'diagonalization/eigenvectors': ['换基矩阵的每一列都要与对角元一一对应。','交换换基矩阵的两列，对角矩阵通常要怎样变？','对应的两个对角元也要交换。'],
  'diagonalization/basis-dimension': ['可对角化的关键是能否找到一组特征向量基。','三阶矩阵只有两个线性无关的特征向量，能对角化吗？','若最多只有两个，就不能。三维空间需要三个线性无关的特征向量。'],
  'diagonalization/invertibility': ['写成 P⁻¹AP 之前，要检查 P 可以求逆。','P 的两列成比例，能当作换基矩阵吗？','不能。列向量线性相关，P 不可逆。'],
  'quadratic-form/matrix-product': ['将 xᵀAx 展开，两个对称位置共同贡献交叉项。','交叉项是 6xy，对称矩阵的两个对应位置各填多少？','各填 3。展开时得到 3xy + 3yx = 6xy。'],
  'positive-definite/quadratic-form': ['正定要求每个非零向量代入二次型后都得到正数。','x² 在二维实空间中是正定二次型吗？','不是。取 (0, 1) 时代入得 0，所以它是半正定的。'],
  'positive-definite/eigenvalues': ['实对称矩阵的特征值符号能判断正定性。','实对称矩阵的特征值是 1、2、0，正定吗？','半正定但不正定。零特征值对应非零向量，使二次型取到 0。'],
};

const priority: Record<Stage, number> = {
  needs_repair: 0, in_progress: 1, unpracticed: 2, verified: 3, independent: 4, retained: 5,
};
export function prerequisiteOptions(
  id: string, topics: Record<string,CourseTopic>, progress: LearningInsights['topics'], visited: string[],
) {
  return [...new Set(topics[id]?.prerequisites ?? [])]
    .filter(p => topics[p] && progress[p] && p !== id && !visited.includes(p))
    .sort((a,b) => priority[progress[a].status] - priority[progress[b].status] || progress[b].open - progress[a].open);
}

// A missing record alone is never a reason to send someone back to a prior chapter.
export function repairPath(
  id:string, topics:Record<string,CourseTopic>, progress:LearningInsights['topics'], visited:string[],
):string[] {
  const seen=new Set([...visited,id]);
  let paths=[[id]];
  while (paths.length) {
    const next:string[][]=[];
    for (const path of paths) {
      for (const prior of prerequisiteOptions(path.at(-1)!,topics,progress,[])) {
        if (seen.has(prior)) continue;
        seen.add(prior);
        next.push([...path,prior]);
      }
    }
    const weak=next.filter(path=>progress[path.at(-1)!].status==='needs_repair');
    if (weak.length) return weak.sort((a,b)=>progress[b.at(-1)!].open-progress[a.at(-1)!].open)[0];
    paths=next;
  }
  return [];
}

export function chooseTopic(insights: LearningInsights) {
  return Object.keys(insights.topics).sort((a,b) => {
    const x=insights.topics[a], y=insights.topics[b];
    return priority[x.status] - priority[y.status] || y.open-x.open;
  })[0];
}

export type ErrorFilter = 'all' | 'open' | 'corrected' | 'repeat';
export function filterMistakes(list: Mistake[], filter: ErrorFilter, topic = '', category = '') {
  return list.filter(item => (!topic || item.concept_id === topic) && (!category || item.category === category) &&
    (filter === 'all' || (filter === 'open' && !item.corrected_at) ||
     (filter === 'corrected' && item.corrected_at) || (filter === 'repeat' && item.count > 1)));
}
