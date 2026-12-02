"""Stable course IDs and pedagogical prerequisites; no content or grading dependencies."""
CHAPTERS = [
    {'id': 'determinants', 'title': '行列式', 'number': 1, 'summary': '从二阶计算到展开性质，用数值刻画矩阵。'},
    {'id': 'matrices', 'title': '矩阵与初等变换', 'number': 2, 'summary': '运算、消元、可逆与秩，建立后续章节的工具。'},
    {'id': 'systems', 'title': '线性方程组', 'number': 3, 'summary': '判断有无解，写出解向量，理解自由变量。'},
    {'id': 'vectors', 'title': '向量与空间', 'number': 4, 'summary': '组合、相关、基与正交，把代数连接到几何。'},
    {'id': 'eigen', 'title': '特征值与对角化', 'number': 5, 'summary': '寻找特殊方向，理解换基后的简化表示。'},
    {'id': 'quadratic', 'title': '二次型', 'number': 6, 'summary': '矩阵表示、合同变换与正定性判断。'},
]

TOPICS = {
    'determinant': {'title': '二阶行列式', 'chapter_id': 'determinants', 'section': '1.1', 'prerequisites': []},
    'determinant-properties': {'title': '行列式展开与性质', 'chapter_id': 'determinants', 'section': '1.2', 'prerequisites': ['determinant']},
    'matrix-product': {'title': '矩阵乘法', 'chapter_id': 'matrices', 'section': '2.1', 'prerequisites': []},
    'row-operation': {'title': '初等行变换', 'chapter_id': 'matrices', 'section': '2.2', 'prerequisites': []},
    'invertibility': {'title': '可逆与逆矩阵', 'chapter_id': 'matrices', 'section': '2.3', 'prerequisites': ['determinant', 'matrix-product']},
    'rank': {'title': '矩阵的秩', 'chapter_id': 'matrices', 'section': '2.4', 'prerequisites': ['row-operation']},
    'linear-systems': {'title': '非齐次方程组', 'chapter_id': 'systems', 'section': '3.1', 'prerequisites': ['row-operation', 'rank']},
    'homogeneous-systems': {'title': '齐次解与自由变量', 'chapter_id': 'systems', 'section': '3.2', 'prerequisites': ['linear-systems']},
    'linear-combination': {'title': '线性组合与表示', 'chapter_id': 'vectors', 'section': '4.1', 'prerequisites': ['matrix-product']},
    'linear-independence': {'title': '线性相关与无关', 'chapter_id': 'vectors', 'section': '4.2', 'prerequisites': ['linear-combination', 'rank']},
    'basis-dimension': {'title': '基、维数与坐标', 'chapter_id': 'vectors', 'section': '4.3', 'prerequisites': ['linear-independence']},
    'orthogonality': {'title': '正交、投影与最小二乘', 'chapter_id': 'vectors', 'section': '4.4', 'prerequisites': ['linear-combination']},
    'eigenvalues': {'title': '特征值与特征多项式', 'chapter_id': 'eigen', 'section': '5.1', 'prerequisites': ['determinant-properties']},
    'eigenvectors': {'title': '特征向量与特征空间', 'chapter_id': 'eigen', 'section': '5.2', 'prerequisites': ['eigenvalues', 'homogeneous-systems']},
    'diagonalization': {'title': '相似对角化', 'chapter_id': 'eigen', 'section': '5.3', 'prerequisites': ['eigenvectors', 'basis-dimension', 'invertibility']},
    'quadratic-form': {'title': '二次型与合同变换', 'chapter_id': 'quadratic', 'section': '6.1', 'prerequisites': ['matrix-product']},
    'positive-definite': {'title': '正定判别与惯性', 'chapter_id': 'quadratic', 'section': '6.2', 'prerequisites': ['quadratic-form', 'eigenvalues']},
}
LEGACY_TOPICS = ('determinant', 'matrix-product', 'row-operation', 'invertibility', 'rank')
NEW_TOPICS = tuple(key for key in TOPICS if key not in LEGACY_TOPICS)


def ordered_topics(scope, scores=None):
    """Topological order within selected scope; prioritize weak eligible topics."""
    scores = scores or {}
    remaining, result = set(scope), []
    while remaining:
        ready = [key for key in TOPICS if key in remaining and not (set(TOPICS[key]['prerequisites']) & remaining)]
        if not ready: raise ValueError('课程前置关系存在循环。')
        selected = max(ready, key=lambda key: scores.get(key, 0))
        result.append(selected)
        remaining.remove(selected)
    return result
