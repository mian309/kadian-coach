# 真实试用与评测

这是后续工作方案，不是完成记录。提案里的样本量与效果目标尚未验证。

## 人工样本

征得同学同意，围绕当前章节收集真实推导。去掉姓名、学号等无关信息。至少两位熟悉线性代数的同学独立标注识别文本、首次错误步骤、错误概念与信息不足情况；分歧请老师复核。

采用 `evaluation/human-template.jsonl`，first_issue 从 0 开始，无问题为 null。完成核对后才将 annotation_confirmed 设为 true。调参样本与最终测试样本应分开。

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py --dataset evaluation\human.jsonl --report output\human-evaluation.json
```

脚本衡量**人工纠正识别后的文本**上的首次问题定位，不包含 OCR。识别应另外记录字符、公式结构、矩阵行列差异与人工修改耗时，并区分印刷、规整手写和模糊照片。

合成样例只用于软件冒烟测试，须显式开启：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py --dataset evaluation\synthetic-smoke.jsonl --allow-synthetic --report output\synthetic-evaluation.json
```

## 学生试用

可按提案邀请约 30 名学生进行两周试用，并获得适当同意。保留首次定位时间、误判情况、提示层数、修订次数、独立首答、三日无提示复测与主观反馈。

单道练习对错不能直接当作稳定的掌握率。七天活动与概念计数是描述性记录，尚非验证过的学习量表。若要声称提升效果，需要预先确定基线、比较方案、难度相近的后测、排除规则与分析方法，呈现差异和不确定性。
