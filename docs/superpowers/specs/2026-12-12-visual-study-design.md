# 从看懂一张图到独立写出一步

2026-12-12 · 卡点教练产品调研与设计

## 为什么先改学习概览

初次使用者能从首页开始一道题，但旧示例没有可操作的反馈，手机还会隐藏示意图。已有学习记录的人需要在多个页面里找未完成的推导、复测和考试计划。选择让同一屏同时回答“这一点我真的懂了吗”和“今天先做哪一步”。保留直接做原有独立练习的通道。单纯增加讲义篇幅无法检验理解，排行榜还容易混淆尝试量和掌握程度，本轮均不采用。

## 资料和取舍

- [中国大学 MOOC 线性代数精讲（同济版）](https://www.icourse163.org/course/detail.htm?cid=1002058037) 从基础复习进入综合提高。[MIT 18.06SC 解题示范](https://www.ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/resources/problem-solving-videos/) 展示了如何把基、投影、特征值和正定性落实到解题。沿用现有六章顺序，每章设置三个短问题，答后可进对应讲义或独立练习，不另建一套章节。
- [Georgia Tech 交互式线代教材的面积解释](https://textbooks.math.gatech.edu/ila/determinants-volumes.html)、[矩阵复合](https://textbooks.math.gatech.edu/ila/matrix-multiplication.html)、[线性无关](https://textbooks.math.gatech.edu/ila/linear-independence.html)、[对角化](https://textbooks.math.gatech.edu/ila/diagonalization.html) 和 [Nicholson 的正定矩阵](https://math.libretexts.org/Bookshelves/Linear_Algebra/Linear_Algebra_with_Applications_%28Nicholson%29/08%3A_Orthogonality/8.03%3A_Positive_Definite_Matrices) 提供数学依据。自编坐标和选项，让学生区分面积与符号、变换次序、相关与独立、代数重数与特征方向、非负与正定。图示用于观察，推导给出判断依据。
- [Brilliant](https://brilliant.org/faq/) 强调动手探索和反馈。[IES 学习实践指南](https://ies.ed.gov/ncee/WWC/PracticeGuide/1) 提倡交错安排例题与独立作答，利用提问和解释加深理解。每题先观察或预测，再按误选原因给反馈，重试保留首次结果。选项答对只说明这道图解答对，不能替代分步推导。
- [Khan Academy 的 Mastery Challenges](https://support.khanacademy.org/hc/en-us/articles/360037127892-What-are-Mastery-Challenges-in-course-Mastery) 介绍旧版 Library 中重访旧技能的方式。复用本站已有的复测时间、计划范围和考试草稿。保留逾期复测入口，禁止把图解作答写进期末、独立练习或掌握度。复测间隔的实际效果需要用户数据检验。
- [React lazy](https://react.dev/reference/react/lazy) 与 [web.dev 分包指南](https://web.dev/learn/performance/code-split-javascript) 支持延后加载少用页面。保留首页核心交互，按需载入课程、复习和公式，慢网时有状态和恢复入口。测量相同生产构建下首次打开下载的全部解压后 JS，排除扩展和开发服务器。旧版为 675344 字节，另有知识接口 128331 字节。
- [WCAG 2.2 页面回流](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) 和 [目标尺寸](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) 用于检查 320 CSS 像素布局、键盘、文字说明和触控。主要按钮力求至少 44 像素高。此检查不构成完整的无障碍认证。

## 从同类产品中选了什么

| 可借鉴的做法 | 本次如何落地 | 有意保留的边界 |
| --- | --- | --- |
| [GeoGebra 平面变换示例](https://www.geogebra.org/m/btefx6hu) 让学习者拖动向量端点，观察矩阵、面积和行列式 | 选取交换两列、剪切和压成一条线三组可逆切换的画面，题目只改变一个条件 | 每题仅有两个确定状态，便于在小屏对比并由服务端判分。自由拖动留给探索性实验 |
| [Brilliant 的交互学习](https://brilliant.org/faq/) 将直观模型与即时反馈组合 | 无需先读完讲义便可做题，误选时具体指出把哪个量当成了答案 | 每个解释经题目作者预先编写，当前无法据此推断学生心里完整的推理过程 |
| [Khan Academy 的技能回访](https://support.khanacademy.org/hc/en-us/articles/360037127892-What-are-Mastery-Challenges-in-course-Mastery) 让旧知识再次出现 | 图解可按错题重练，已有独立练习的到期复测进入今日安排 | 读过答案后立即重做会有记忆效应，保留首答与最近一次结果，不把重做算成独立掌握 |
| [MIT 的问题讲解](https://www.ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/resources/problem-solving-videos/) 用具体问题连接概念和计算 | 选择题之后可以看一行关键推导，再到同知识点的另一道题亲自书写 | 未引用课程题面或视频，平台题目与解析独立编写 |

## 交互与数据

首页先选最近一次仍答错的题，再按章节选未答题。重试正确即移出待重练，保留首次选择。全部通过时提供独立练习和回看。手动换题不产生记录。

今日安排先列计划允许的到期复测，再接续考试草稿、当天计划及未完推导。沿用考试中心的范围、预算与顺序，有计划时不自动往计划外加题。无记录时提供图解、摸底及制定计划的入口。界面上限之外的复测和历史仍在对应页面可见。

- 桌面使用浅色侧栏，主区上方保留直接开始练习。并排放图解一题和今日安排，下方按六章浏览，并展示真实学习记录。手机单列，保留图、对比按钮、题目与反馈，避开底部导航。视觉基调为纸白 #f6f8f7、墨色 #162f33、深青 #103f42、主色 #087568、薄荷 #7ce8c5、琥珀 #ffca71。中文使用系统黑体，坐标标注用斜体衬线字。图形根据数学数据生成，避免无意义装饰与虚构数字。
- 匿名访客和登录账号使用同样的鉴权接口。服务端保存每个用户每题一行，复合主键防止重复，提交带预期次数，冲突后重新读取。未答时只发题面，答后给出正误、选项解释与公式。选项顺序及题意变动须换题号。账号删除时级联清理，纳入导出和存储期限。课程接口或图解失败时允许独立练习继续。
- 不变更 OCR、已有评分和考试算法，不操作线上学生数据。使用隔离的本地库和 Compose 实例。验证功能可用、页面开销和数学结果，暂不声称对考试成绩有量化提升。
