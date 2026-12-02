# v1.7 内容核对与边界

核对日期：2026-12-03。使用 Georgia Tech 的 Interactive Linear Algebra 公开教材核对定理条件。以下不是课程内容转载；中文教学文本、数值示例、错解和选项均为项目自编。

| 知识点 | 参考章节 | 重点核对 |
| --- | --- | --- |
| 行列式 | https://textbooks.math.gatech.edu/ila/determinants-definitions-properties.html | 行操作影响、同阶方阵乘法性质、三角形对角线 |
| 矩阵乘法 | https://textbooks.math.gatech.edu/ila/matrix-multiplication.html | 对列向量的作用顺序、结合律、维数 |
| 行变换 | https://textbooks.math.gatech.edu/ila/row-reduction.html | 增广列与相容性、合法初等行变换 |
| 参数表示 | https://textbooks.math.gatech.edu/ila/parametric-form.html | 主变量与自由变量、全部解 |
| 逆矩阵 | https://textbooks.math.gatech.edu/ila/matrix-inverses.html | 增广单位矩阵求逆、复合逆的顺序 |
| 可逆性 | https://textbooks.math.gatech.edu/ila/invertible-matrix-thm.html | 方阵条件、唯一解与齐次零解的等价关系 |
| 秩 | https://textbooks.math.gatech.edu/ila/rank-thm.html | 秩与零空间维数之和等于列数 |
| 解集 | https://textbooks.math.gatech.edu/ila/solution-sets.html | 相容时特解加齐次解，不能忽略无解分支 |

数值核验使用 SymPy 和项目受限表达式解析器，对自编例题的中间矩阵、行变换矩阵、行列式、逆矩阵、候选解及自由方向做精确运算。含 t 的分支另用符号行列式和多个代表值验证，不依赖浮点近似。

本次扩展为教学阅读与即时自测，不新增任意三阶题、参数题、零空间题的自动作业诊断能力。链接来源不代表教材作者或学校为本项目背书；自测也不替代真实学生的学习效果评估。
