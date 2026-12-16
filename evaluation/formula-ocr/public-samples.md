# 真实手机和手写公式小样本评测

这组公开材料用于非商业研究和定位错误。照片取自 3 台手机的 3 张原图，在原始分辨率上手动标记了 12 个局部算式。另选了 24 条真人书写轨迹，按同一笔宽绘制。用过这些样例调试，因此结果描述这组样例的回归情况，不能估算陌生用户或整页试卷的识别率。

## 来源和变换

| 来源 | 作者、许可和采样 |
|---|---|
| [Calculation paper with the process of math problem](https://commons.wikimedia.org/wiki/File:Calculation_paper_with_the_process_of_math_problem.jpg) | Jonathan5566，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，SHARP AQUOS S3，5 处纸面局部 |
| [Algebra Homework and Review](https://commons.wikimedia.org/wiki/File:Algebra_Homework_and_Review.jpg) | Kurt Kaiser，[CC0](https://creativecommons.org/publicdomain/zero/1.0/)，OnePlus A6013，4 处横线纸局部 |
| [Theory math](https://commons.wikimedia.org/wiki/File:Theory_math_IMG_20220509_121508.jpg) | Tnadafwork，[CC0](https://creativecommons.org/publicdomain/zero/1.0/)，vivo 1935，3 处黑板局部 |
| [MathWriting 2024](https://github.com/google-research/google-research/blob/master/mathwriting/README.md) | Google Research，[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，公开节选的 test 目录。只读 human 轨迹，用原始 normalizedLabel 对照，5 像素笔宽渲染到白底 |

脚本只在本地按 EXIF 方向旋转和裁切照片，按比例渲染轨迹。保留横线、相邻笔画、光斑和倾斜。照片标注是人工转写，第三张黑板图的变量按原题上下文转写成 x，手写字形有歧义。没有将图像、轨迹或整份数据放入应用、仓库或发布包。若另行使用源材料或衍生图像，请遵守对应的署名、相同方式共享和非商业条件。

## 复测

安装项目锁定的 OCR 依赖、字体和模型。从项目根目录执行，首次显式指定 `--download` 才会联网读取这四个公开文件，后续离线运行。脚本校验每份源文件的 SHA-256，并把输入像素的哈希、答案、首选、候选和耗时逐项写入报告。对比旧报告时必须使用同一组输入和标注。

```bash
python scripts/evaluate_public_ocr.py --download --report output/public-ocr/normal.json
python scripts/evaluate_public_ocr.py --isolated --baseline-report output/public-ocr/normal.json --report output/public-ocr/isolated.json
```

## v1.16.3 的结果

| 输入 | 总数 | v1.16.2 首选完整匹配 | 本版首选完整匹配 | 仅待核对候选匹配 | 仍未匹配 |
|---|---:|---:|---:|---:|---:|
| 手机实拍裁图 | 12 | 0 | 3 | 5 | 4 |
| 真人手写轨迹 | 24 | 0 | 1 | 3 | 20 |

对首选和候选使用原印刷公式评测的 LaTeX 等价排版规则，候选不进入首选统计。未命中可能是空结果，也可能是错误识别。复杂的上下标组合、带多个分式的手写推导、负号紧贴数字或背景横线穿过字符时需要特别核对。单行高置信读数同样可能有误。

普通模式和隔离模式复用模型，耗时不能用来推算服务器冷启动。模型只接收图片，样例名称、标注和历史结果仅供评测脚本比对。

## v1.20.0 隔离模式复测

以 v1.19.1 在相同像素、标注和隔离模式下的重新评测为基线，使用相同匹配规则。各行中的首选、仅候选和未匹配互斥。

| 输入 | 总数 | 原首选 | 原仅候选 | 本版首选 | 本版仅候选 | 本版未匹配 |
|---|---:|---:|---:|---:|---:|---:|
| 手机实拍裁图 | 12 | 3 | 5 | 4 | 6 | 2 |
| 真人手写轨迹 | 24 | 1 | 3 | 1 | 5 | 18 |
| 合计 | 36 | 4 | 8 | 5 | 11 | 20 |

原有 4 张首选和 8 张候选均保留正确结果。其中 1 张实拍从候选进入首选，新增 4 张正确候选，候选误匹配 0 张。新增检查涉及负号、斜线分式、连续下标和多项幂次。候选需要用户核对，选择后才能编辑插入，识别不会提交答案或发送给 AI。

这 36 张图参与了调试，不能代表随机课堂照片的准确率。尤其是复杂的手写分式、相邻字母与多层下标仍容易误识别。另对 214 张固定合成样例逐图回归，首选完整匹配保持 199 张，原先正确的无退步，30 项移动端变体检查通过。
