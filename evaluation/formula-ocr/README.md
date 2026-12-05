# 线性代数公式 OCR 合成回归集

## 最新：O/0、极小下标及分数组（2026-12-05 第六轮）

当前 **98 个表达式、214 张图片**。冻结旧版按相同格式等价规则为 **168/214**，最终 Windows **173/214**，旧版正确结果零退步。173 项必过、15 项不得错误结构重建；全部原图摘要和参考表达式保持一致。

指定四张全部处理：两张 O/0 矩阵、一张极小下标二次型属于识别修复；一张分数属于格式规范。原 185 图历史严格格式为 159，新规则下旧版为 160，本轮为 163。扩展 214 图旧严格格式为 165，新规则旧版为 168，故格式重新评分的 3 张不计作识别提升。

复验：`python scripts/evaluate_formula_ocr.py --check --baseline-report evaluation/formula-ocr/baseline-four-2026-12-05.json`。详见 [本轮报告](../../docs/formula-four-2026-12-05.md)、[旧版同图基线](baseline-four-2026-12-05.json)、[Windows 结果](windows-four-2026-12-05.json)。更广的扩展集仍有 41 张未完整匹配，其中 15 张是拒绝重建对照；全部失败输出保留。

[Linux Docker/Compose 验收](https://github.com/mian309/kadian-coach/actions/runs/47533021240)同为 **173/214、零退步**，匹配集合、图片摘要和期望均与 Windows 一致。完整构建与 24 类真实队列任务全部通过：[Linux 结果](linux-four-2026-12-05.json)、[PostgreSQL/Redis 联调记录](compose-four-2026-12-05.json)、[24 类浏览器上传](browser-four-2026-12-05.json)。

## 历史：极小字形与嵌套分数（2026-12-05 第五轮）

当前 **85 个表达式、185 张图片**（含 6 张不得结构提升的对照）。冻结上一版对同图实测 **145/185**，本轮 Windows **159/185**；原有 155 张从 **129** 提高到 **138**，全部旧版正确结果保留。本次指定的 10 张中修复 **6 张**，剩余 4 张单独记录。

159 项必过，并检查浅色/残缺结构不得错误提升、基线正确项、原图 SHA-256、期望公式及公式→多行文字模式切换。复验：`python scripts/evaluate_formula_ocr.py --check --baseline-report evaluation/formula-ocr/baseline-tiny-2026-12-05.json`。详见 [本轮报告](../../docs/formula-tiny-2026-12-05.md)。以下为历史数据。

[Linux Docker/Compose 验收](https://github.com/mian309/kadian-coach/actions/runs/47511688889)同为 **159/185、零退化**。完整构建与 20 类真实队列任务通过：[Linux 结果](linux-tiny-2026-12-05.json)、[PostgreSQL/Redis 联调记录](compose-tiny-2026-12-05.json)。

## 历史：大小写、下标与复杂分数（2026-12-05 第四轮）

当前 **71 个表达式、155 张图片**（含两张故意缺分母反例）。冻结上一版对同图实测 **109/155**，本轮 Windows **129/155**；原有 127 张从 **105** 提高到 **117**，修复原来的 22 张未匹配中的 **12 张**，原有正确结果零退化。

129 项必过；缺分母反例不得被提升为完整矩阵。评测还检查基线正确项、原图 SHA-256、期望公式和公式→多行文字模式切换。运行 `python scripts/evaluate_formula_ocr.py --check --baseline-report evaluation/formula-ocr/baseline-advanced-2026-12-05.json`，详见 [本轮报告](../../docs/formula-advanced-2026-12-05.md)。以下为历史数据。

[Linux Docker/Compose 验收](https://github.com/mian309/kadian-coach/actions/runs/47507835740)同为 **129/155、零退化**。完整构建和 14 类真实队列任务通过：[Linux 结果](linux-advanced-2026-12-05.json)、[PostgreSQL/Redis 联调记录](compose-advanced-2026-12-05.json)。

## 历史：复杂公式回归（2026-12-05 第三轮）

当前 **57 个表达式、127 张图片**。上一版代码对同图实测 **85/127**，本轮 Windows **105/127**，零退化；原有 89 张从 80 提高到 89，原来的 9 张失败全部修复。105 项必过回归，以及上一版成功样例、图片 SHA-256、期望公式和公式→文字模式切换共同构成检查条件。

运行 `python scripts/evaluate_formula_ocr.py --check --baseline-report evaluation/formula-ocr/baseline-complex-2026-12-05.json`。详见 [复杂公式报告](../../docs/formula-complex-2026-12-05.md)。以下各节保留前两轮历史数据，不代表当前版本。

第三轮 [最终 Linux Docker 验收](https://github.com/mian309/kadian-coach/actions/runs/47504447163)同样为 **105/127、零退化**，105 项必过全部通过；[Linux 结果](linux-complex-2026-12-05.json)、[八类公式真实队列记录](compose-complex-2026-12-05.json)均已保存。

## 历史：结构识别回归（2026-12-05 第二轮）

当前版本为 **39 个表达式、89 张图片**；原有 58 张图片保持不变。新增三阶/长方形/小数/四列增广矩阵、三元方程组、转置前缀、普通字体负号与小数以及不支持结构的反例。本机上一版 **42/89**，本轮 **80/89**，零退化；**80 张必过回归**。评测默认还检查 `previous_regressions` 和公式识别之后的普通多行文字识别。详情与边界见 [结构修复报告](../../docs/formula-structure-2026-12-05.md)，完整输出见 [Windows 结果](windows-structure-2026-12-05.json)。

以下为第一轮 58 张图片的历史报告；其中 42 项必过、16 项失败的数字仅代表当时版本。

第二轮 [Linux Docker 验收](https://github.com/mian309/kadian-coach/actions/runs/47500197057)同样得到 **80/89、零退化**；80 项必过全部通过。见 [Linux 结果](linux-structure-2026-12-05.json) 与 [真实队列集成结果](compose-structure-2026-12-05.json)。

这些图片由本项目用 KaTeX 或 Pillow/Arial 渲染，不是学生真实作业或手写标注。25 个表达式/输入形式产生 58 张图片：原始尺寸、小尺寸、6 张透明背景图，以及独立审阅补充的二次型 0.4/1.25 倍缩放图。`cases.json` 为表达式源，`manifest.json` 为图片路径与标注。16 个开发表达式和 8 个另行拟定的复验表达式分别标为 `development` / `holdout`；普通字体行列式另标为 `plain-font`。各组均为合成图，不能作为独立真实分布测试。

覆盖行列式、负号、矩阵行列、转置、逆矩阵、特征值、特征多项式、秩、行变换、分式、二次型、正交矩阵、增广矩阵、不等号、对角化、方程组和小数点。

## 运行

安装仓库锁定的基础与 OCR 依赖，并完成 `scripts/prepare_models.py` 后，在仓库根目录运行：

```text
python scripts/evaluate_formula_ocr.py --compare-legacy --check
```

用项目虚拟环境的 Python 替换上面的 `python`。默认报告为 `output/formula-ocr-report.json`，每张图保存期望、实际结果、原模型结果、调整信息、耗时及是否完整匹配。`--compare-legacy` 使用修改前的 RGB 转换与原模型调用流程，透明图可能打印上游预处理警告，这是保留的旧问题证据。

`--check` 要求 42 个已解决的图片回归全部匹配；带 `--compare-legacy` 时还要求没有原来匹配、现在失配的图片。其余 16 个已知失败仍参与总分和报告，不跳过、不标为通过。新增标注时不要为了 CI 变绿而取消已解决样例的 `required` 标记。

评测仅归一化空白、排版间距、det/rank/adj 的等价命令及单字符分组。分式冗余分组、一种等价矩阵排版以及数字 3 加粗的排版差异有人工复核的显式 `accepted` 写法；不会把漏列、错符号、漏负号、I/1 混淆或额外推导视为正确。变量加粗不被全局忽略。生产 OCR 不读取这些参考答案。

## 2026-12-05 本机真实模型结果

| 分组 | 图片数 | 修改前完整匹配 | 修改后完整匹配 |
| --- | ---: | ---: | ---: |
| 开发样例及其变体 | 38 | 19 | 29 |
| 另拟复验表达式及其变体 | 18 | 11 | 13 |
| 普通 Arial 字体 | 2 | 0 | 0 |
| 合计 | 58 | 30 | 42 |

共改善 12 张，没有原来匹配而现在失配的图片。透明背景的改善也包含在总数内，不能将其全部解释为模型辨字能力提升。完整输出见 [最终 Windows 对照记录](windows-comparison-final-2026-12-05.json)。另保留首次 54 张图的 [Windows 报告](windows-comparison-2026-12-05.json) 和 [Linux 报告](linux-report-2026-12-05.json)，它们不代表后来扩展的 58 张图。这不是手写准确率、课堂准确率或数学正确率。

仍失败的 16 张：pmatrix 矩阵 3 张、行列式竖线 2 张、增广矩阵 2 张、对角化矩阵 2 张、复验二次型 2 张、复验小尺寸方括号矩阵 1 张、方程组 2 张、普通 Arial 字体行列式 2 张。常见问题包括拆成二项式、漏列、漏增广线、括号不完整、追加原图没有的项，以及错误字体/无效命令。报告保留所有错误输出，不能据 KaTeX 集改善宣称普通字体 det(A) 的问题已解决。

## 重新生成图片

通常直接使用已经提交的 PNG；修改字体或渲染环境后，需重新人工核对图像与标注，不能沿用本次结果。

1. 安装前端依赖后，在根目录执行 `node scripts/render_formula_ocr_fixtures.cjs`。
2. 在独立终端执行 `python -m http.server 8788 --bind 127.0.0.1`，只用于本地渲染，结束后关闭。
3. 用 Playwright CLI 打开浏览器，并执行 `playwright-cli run-code --filename scripts/capture_formula_ocr_fixtures.js`（需已有可用浏览器）。
4. 执行 `python scripts/prepare_formula_ocr_fixtures.py` 生成图片变体与 manifest。普通字体样例默认用 Windows 的 `C:/Windows/Fonts/arial.ttf`；其他系统需用 `--plain-font` 指定相同字体文件。不要替换字体后沿用旧识别结果。
5. 查看图片，核对数字、上下标、行列和参考表达式，再运行真实评测。

每次 Docker CI 使用同一套已提交图片与锁定模型，运行 42 项必要回归，附件保存全部 58 张图的结果。新增或升级模型后，应保留本报告并生成新报告，不能覆盖旧证据冒充历史表现。

最终 [Linux Docker 运行](https://github.com/mian309/kadian-coach/actions/runs/47491176163)也得到 42/58，42 项必过回归全部匹配，见 [Linux 原始报告](linux-report-final-2026-12-05.json)。剩余 16 张不是通过样例。
