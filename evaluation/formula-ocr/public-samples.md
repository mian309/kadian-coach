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

## v1.21.0 隔离模式逐图对照

继续使用 v1.20.0 的 36 张输入和判定标准。首选和仅候选互斥。每个旧首选都必须仍然是正确首选，每个旧候选都必须至少有完整的正确候选。

| 输入 | 总数 | 旧首选 | 旧仅候选 | 新首选 | 新仅候选 | 未匹配 |
|---|---:|---:|---:|---:|---:|---:|
| 手机实拍裁图 | 12 | 4 | 6 | 4 | 6 | 2 |
| 真人手写轨迹 | 24 | 1 | 5 | 1 | 14 | 9 |
| 合计 | 36 | 5 | 11 | 5 | 20 | 11 |

原先未匹配的 20 张中，新增 9 张完整候选，包括分子带指数的分式、括号前的分数系数、根号和负指数、嵌套下标及带点的 i、j。没有把新增候选直接填入作答框。这组样例中错误候选和基线退步均为 0，首选单独仍为 5/36。剩余难点包括黑板字母歧义、上下标粘连、大小写与字符 1、I 的区分。没有按参考答案补齐看不清的符号。

### 新增版面测试

原 36 张没有完整的矩阵和多行推导。这部分单独计数，不能并入上表当作原样例改善。运行上面的公开评测下载数据后，在相同目录继续执行。

```bash
python scripts/evaluate_handwritten_layouts.py --data output/public-ocr --report output/public-ocr/layouts.json
```

- MathWriting 另取 9 个真人样本，按文件名排序从 0 编号，test 第 37 项，valid 第 12、14、23、24、29、40、50、90 项。仅统一矩阵定界符 LaTeX 表示。7 张完整候选，2 张列向量未匹配。另用 test 中未参与调试的 75 条轨迹检查手写快捷识别是否误触发，触发 0 次。此检查不评价通用模型的识别率。
- 程序绘制两种笔宽的 10 张矩阵和 8 张多行等式，含负号、分式、3×3 和 4×3 矩阵。18 张均得到完整候选。多行逐行逐序匹配，包括故意写错的数学等式。仅覆盖少量分行清晰的加减运算，不代表整页复杂证明或真实手机拍摄的多行推导。
- 固定 214 张合成公式仍为 199 张首选、11 张仅候选，基线退步、错误提升为首选均为 0，30 个移动端变体通过。所有生成页面、公开轨迹和测试标注都只用于离线验收。

## v1.22.0 连笔与多行推导

完整匹配要求内容、顺序和行数均符合标注。公式沿用原有等价排版处理，证明文字只忽略空白。下表把候选单独列出，必须手动采用候选、核对、确认后才能进入作答。主读也要对照原图确认。

| 固定输入 | v1.21.0 完整 | v1.22.0 主读完整 | 仅候选完整 | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 旧手机照片裁图 | 10 | 4 | 6 | 10/12 |
| 旧真人笔迹 | 15 | 1 | 18 | 19/24 |
| 新照片局部 | 0 | 0 | 12 | 12/13 |
| 同图扩大上下文 | 0 | 0 | 2 | 2/2 |
| 新增真人笔迹 | 0 | 0 | 5 | 5/12 |
| 排版生成的中文证明 | 5 | 6 | 0 | 6/6 |
| 排版生成的四行计算 | 0 | 0 | 2 | 2/2 |

旧集本次改善的是粘连的括号与幂、斜线分数下标、点状下标与曲线字母、同时带上下标和逆号的表达式。剩余两张手机照片和五条手写轨迹仍未完整匹配，包括 7 与 2、x 与 n、p 与 P、1 与 l、I 与 2、原图看不清的负号。没有改动旧标注。新集还漏读了粉笔微分式、部分组合数、带符号的列向量、混合大小写矩阵和嵌套函数。学生把最后一步写成 x=5 的负例要求原样保留，空等号也要保留。按行操作只修改待确认文字。

### 新样例与来源

- [Équations-modifications](https://commons.wikimedia.org/wiki/File:%C3%89quations-modifications.jpg)，Luc Comeau-Montasse，[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)。课堂白板的 8 个完整算式和 2 个未写完的算式，另测 2 个重叠的双行裁图。重叠裁图只衡量上下文变化。
- [Pi a grande descoberta 的 LG C333 照片](https://commons.wikimedia.org/wiki/File:P11-10-17_13.36Matem%C3%A1tica,o_saber_do_pensar..jpg)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。截取两个分式。
- [Formulas on an old blackboard](https://commons.wikimedia.org/wiki/File:Formulas_on_an_old_blackboard_(Unsplash).jpg)，Roman Mager，[CC0](https://creativecommons.org/publicdomain/zero/1.0/)。截取一处粉笔分式。
- [MathWriting](https://github.com/google-research/google-research/blob/master/mathwriting/README.md)，Google，[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。从公开节选的训练和测试目录分别取 9、3 条真人书写轨迹，按既有方法渲染。部分轨迹曾用于探索，不作为盲测。图片、字体与权重均未提交。
- 六组中文文字和两组竖排推导使用本机楷体生成。覆盖假设、反证、左乘、分配律、未写全的结论与错误计算。它们只验证排版文字和行序。尚未验证真实学生整页手写中文证明。

35 个测试输入使用三张源照片、十二条真人笔迹和八张生成图，其中两张双行照片与单行裁图有重合。开发中复查过这些样例，不能由此推断新用户的准确率。旧合成集保留 199 个主读、11 个待核对候选，30 个手机模拟视图通过，手写布局小集仍为 25/27。

### 复现

在准备好 OCR 模型的项目根目录执行。首次使用下载参数时会访问公开数据源，文件在本地按 SHA-256 核对。字体路径可替换，跨系统比较时须使用同一字体文件。省略字体将跳过排版组。验收时请检查报告中的逐条匹配，返回码主要用于发现回退、输入变化和错误候选。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_proof_ocr.py --data output/ocr-1163 --download --font C:/Windows/Fonts/simkai.ttf --browser-inputs --report output/proof-before.json
.\.venv\Scripts\python.exe scripts/evaluate_proof_ocr.py --data output/ocr-1163 --font C:/Windows/Fonts/simkai.ttf --report output/proof-after.json --baseline-report output/proof-before.json
~~~

在修改识别逻辑前保存第一份报告，修改后运行第二条命令。浏览器测试脚本 [browser-proof-lines-check.js](../../scripts/browser-proof-lines-check.js) 使用第一条命令导出的三个测试输入，默认连接本机 8872 端口的隔离实例。它检查按行选择、合并、撤销、空等号、保留错误原文及未授权不调用 AI，结束时删除本次访客。

## v1.23.0 矩阵、易混字符与整页手写证明

比对基准为 v1.22.2。直接输出和单个待确认候选分开统计。候选必须整式或全部行匹配，且不得进入已填写的步骤。两种以上读法中有一个与标注一致，只计为可供选择。所有测试均为固定样本上的工程回归，不能用来推断任意手机上的识别率。

| 样本 | 上版完整匹配（含单候选） | 本版直接匹配 | 本版单候选匹配 | 本版额外可选 |
| --- | ---: | ---: | ---: | ---: |
| 原实拍和笔迹 36 | 29 | 5 | 25 | 5 |
| 追加的实拍、手写与排版 35 | 27 | 6 | 27 | 0 |
| 新增实拍裁剪 16 | 1 | 0 | 6 | 0 |
| 新增真人笔迹 10 | 0 | 0 | 4 | 0 |

- 原先未匹配的 7 张和追加组的 7 张手写中，7 张现有单候选完整匹配，5 张需辨别大小写、字母或数字。余下两张是左边界看不到标注负号的绝对值不等式与含希腊字母、双下标、列向量的等式。请核对原稿，系统不从答案补笔画。追加组还有一张单独的黑板微分式未通过。
- 合成公式 214 张中，199 张直接匹配、11 张待确认匹配。30 张手机变体均通过。手写布局 27 张有 25 张完整匹配。按上版逐项对照，不允许已匹配项降为未匹配或从直接匹配降为待确认。
- 新增组包含已有计算纸、绿板、白板的 12 个局部（有重叠），另有一张不同的低对比度板书 [MathKnight 的 Math01.jpg](https://commons.wikimedia.org/wiki/File:Math01.jpg) 的 4 个局部，按 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) 署名。后 4 处均未完整匹配。真人笔迹取自 [MathWriting](https://github.com/google-research/google-research/blob/master/mathwriting/README.md) 的 valid 部分，固定序号和人类笔迹标记。使用前请阅读数据许可。
- 整页验证使用 [liigoQi 的高等代数手写笔记](https://github.com/liigoQi/FDU_QihongXie_Advanced_Algebra/tree/d64472260be9b5500bf5eda805c3a81608e9152a) 的《子空间》和《正定型与正定矩阵》全部 11 页。按顺序查找 65 个预先人工转录的短片段，仅忽略空白，从 59 处提高到 64 处。该项不检查整页公式正确性或证明有效性。数学符号、边注和漏行仍需逐行核对。术语候选保留初读，页面同时提供局部原图。
- 测试材料仅在本机读取，仓库不分发图片、PDF 或完整识别原文。先执行上文的公开数据和证明组准备。使用同一版 Poppler 的 pdftoppm 和相同的 OCR 依赖，在两个版本上运行同一份新增脚本。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_ink_pages.py --data output/ocr-1163 --pages output/data123 --download --browser-inputs --report output/ink-before.json
.\.venv\Scripts\python.exe scripts/evaluate_ink_pages.py --data output/ocr-1163 --pages output/data123 --baseline-report output/ink-before.json --report output/ink-after.json
~~~

手机核对流程见 [browser-proof-page-check.js](../../scripts/browser-proof-page-check.js)。只在本机隔离实例运行，检查筛选疑点、定位局部原稿、选择指数后再插入，以及未主动发送时 AI 请求数为零。

## v1.24.0 板书、笔迹与边注

比较基准为 v1.23.1 的同一批原图。直接、单候选和多选互斥。多选只表示列表中有一条与标注整式匹配。所有新增候选都要对照原图，点击后才能编辑，确认后才写入。测试按图像哈希和标注一一比较。已直接匹配的样例不能退到候选，已单候选匹配的样例不能退到多选，已有的正确选项也需要保留。

| 固定组 | 张数 | 直接匹配 | 单候选完整 | 多选中包含正确读法 | 未完整 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 初始手机照片和真人笔迹 | 36 | 5 | 25 | 5 | 1 |
| 混合照片、真实笔迹和多行证明 | 35 | 6 | 28 | 1 | 0 |
| 上版新增板书与笔迹 | 26 | 0 | 20 | 6 | 0 |
| 本次另增照片局部和真人笔迹 | 18 | 0 | 6 | 0 | 12 |

最初两个遗留手写样例中，一个可选择 m 或 n 后再核对，另一个的左端负号在图中不可见，只展示可编辑片段，仍计未完整。上一版新增的 16 个难例有 10 个单候选完整，6 个多选包含正确读法。此外，混合组有一张另计的粉笔微分式，本版也有了可供核对的完整单候选。27 张版式样例仍有 25 张完整。214 张合成公式仍为 199 张直接、11 张单候选，30 张移动变体均通过。

### 新样例和适用范围

- [Joxemai 拍摄的绿板](https://commons.wikimedia.org/wiki/File:Central_limit_theorem_problem_blackboard_001.JPG)按 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) 署名。[Skullovitch 的白板](https://commons.wikimedia.org/wiki/File:White_board_with_math.jpg)按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 署名。从两张原图本地裁取 6 个局部，4 个单候选完整。另选 MathWriting 的 valid 集中 12 条人类原始轨迹，2 个单候选完整。其余包括带帽字母、连笔绝对值、复合根式和易混上下标。轨迹不是真机相机拍摄的照片。使用这些材料调试过，不能当成独立泛化准确率。
- 复测原 11 页手稿，65 个按序片段中保留 64 个。再从同一版本的 [liigoQi 高等代数手写笔记](https://github.com/liigoQi/FDU_QihongXie_Advanced_Algebra/tree/d64472260be9b5500bf5eda805c3a81608e9152a)取《基变换与过渡矩阵》和《线性映射》各前 5 页。手工标记的 9 个公式点位有 8 个落在相应识别框，7 个框含目标短串。19 个边注点位均落在相应识别框，18 个框含目标短串。短串有的只有一个字母或运算符，不能代表完整公式、边注或整页正确率。主要定位红色笔迹，黑色同色批注、夹行注释和裁断的矩阵仍需人工核对。
- 所有原图、全文和验收报告只用于本地验证。补充区域最多对 3 个公式片段和 6 个红笔区域再读一次，不启动第二个整页模型。整页原稿和带图片的笔记不会自动发给答疑模型。

### 复测新增组

先按上文准备原有三组公开材料和 pdftoppm，在两个版本的代码上分别运行相同的评测脚本。发布前使用 v1.23.1 的归档运行第一条。原始笔迹和照片只留在本机。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_board_notes.py --data output/ocr-1163 --pages output/data124 --download --report output/board-before.json
.\.venv\Scripts\python.exe scripts/evaluate_board_notes.py --data output/ocr-1163 --pages output/data124 --browser-inputs --baseline-report output/board-before.json --report output/board-after.json
~~~

[手机核对脚本](../../scripts/browser-board-notes-check.js)只接受本地测试实例，检查两种筛选、保留原行号、编辑片段和选择嵌套下标，退出时清理测试账号。

## v1.25.0 连笔根式与黑白手稿

沿用 v1.24.2 的输入、标注和匹配规则。所有结果仅描述指定样例，开发时查看过原稿。单候选和多候选都需要用户确认。

| 组别 | 张数 | 直接 | 完整单候选 | 多选中有完整读法 | 未完整 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 最初手机照片和笔迹 | 36 | 5 | 25 | 5 | 1 |
| 混合照片、真实笔迹和多行证明 | 35 | 6 | 28 | 1 | 0 |
| 原板书和笔迹 | 26 | 0 | 20 | 6 | 0 |
| 上版追加组 | 18 | 0 | 10 | 7 | 1 |
| 新增实拍局部 | 9 | 0 | 4 | 0 | 5 |
| 新增真人笔迹 | 14 | 0 | 3 | 4 | 7 |

上版遗留的 13 项中 4 项得到完整单候选，7 项能选到完整读法。另两项保留原标注且继续按失败统计。

- MathWriting test 83 的原标签开头是空分式 `\frac{}{}`，规范化为负号，手写轨迹中未看到独立负号。仅显示可编辑片段，负号由学生自己决定是否补写。
- valid 97 的标签是带帽的等式，原稿只有两笔，呈斜划圆形。仅提示可能的单字符读法和重新取景，不自动补出等式。

本轮另标注 [Jonathan5566 的演算纸](https://commons.wikimedia.org/wiki/File:Calculation_paper_with_the_process_of_math_problem.jpg)、[Kurt Kaiser 的代数作业](https://commons.wikimedia.org/wiki/File:Algebra_Homework_and_Review.jpg)、[Luc Comeau-Montasse 的白板](https://commons.wikimedia.org/wiki/File:%C3%89quations-modifications.jpg)三个已缓存实拍来源中的 9 个新区域，原图授权见前文。新增 [MathWriting](https://github.com/google-research/google-research/blob/master/mathwriting/README.md) excerpt 中的 14 份人写轨迹，按固定笔宽重绘。未完整的包括连笔坐标、多项式、根式分母和嵌套上下标。原图、笔迹和手稿不随代码分发。

从固定版本的[高代手稿](https://github.com/liigoQi/FDU_QihongXie_Advanced_Algebra/tree/d64472260be9b5500bf5eda805c3a81608e9152a)取《二次型的化简与矩阵的合同》《线性空间 向量间的线性关系》各前 8 页。彩色原图转为灰度，专测不能靠红笔颜色区分的注释。14 个边注点定位到 11 个，9 个夹注点定位到 6 个，这 17 个区域含预先标出的短串。16 个正文对照点未被标记，逐页主文本与原版一致。部分短串只有一个字，测的是局部定位与片段保留。灰度转写不能替代黑色墨水实拍，点位也不能代表全文准确率。分组仅帮助人工核对，短结论、紧排矩阵附近仍可能误分。

### 复测

先按前文准备带 OCR 依赖的环境、pdftoppm 和公开样例。仅在首次需要下载公开材料时加 `--download`。在两份源码中使用相同的评测脚本和数据，先在旧版生成基线报告，再给新版命令加 `--baseline-report 旧报告路径`。输出路径需要不同。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_pen_details.py --data output/ocr-1163 --download --report output/pen.json
.\.venv\Scripts\python.exe scripts/evaluate_dark_notes.py --pages output/data125 --download --report output/mono.json
~~~

继续运行前文的既有回归组。先导出上版 `--browser-inputs`，然后在本地隔离服务用 [手机检查脚本](../../scripts/browser-board-notes-check.js) 复检，第三个参数为 true 时改用灰度手稿，检查三种筛选、选中按钮文字、缺笔补写和不自动请求 AI。

## v1.26.0 根式分母与密集夹注

用同一批像素和标注逐项比对。完整单候选也需要学生确认。多选只表示其中一项完整匹配，首选不一定正确。没有把补出的符号、单字或部分片段计为正确整式。

| 旧集 | 数量 | 直接 | 单候选 | 多选含完整式 | 未完整 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 最初实拍及手写 | 36 | 5 | 25 | 5 | 1 |
| 混合与多行 | 35 | 6 | 28 | 1 | 0 |
| 板书与笔迹 | 26 | 0 | 20 | 6 | 0 |
| 后续板书与笔迹 | 18 | 0 | 10 | 7 | 1 |
| v1.25.0 实拍局部及笔迹 | 23 | 0 | 12 | 11 | 0 |

上次未完整的 14 张中有 5 张得到单候选，7 张可在多选中找到原式。点名坐标末位疑似 7，保留原标注 1 并展示两种读法。MathWriting test 83 和 valid 97 仍缺少可见依据，保持未完整。用户可以自己确认开头和下标，或选中读到的字符加帽。程序不会自行补出缺失的等式。

16 页灰度笔记保留全部主文本。先前 11/14 个边注点和 6/9 个夹注点可独立筛选，本版为 14/14、9/9，均含原有短串。16 个正文对照点没有被当成注释。短串最短只有一个字，这不能衡量完整转写率或全页误标率。

### 新样本及局限

| 分组 | 数量 | v1.25.0 完整 | 本版完整单候选 | 本版多选含完整式 | 未完整 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 新手机照片局部 | 12 | 2 | 5 | 0 | 7 |
| 新真人轨迹重绘 | 10 | 0 | 3 | 3 | 4 |

取本页前文三张手机原图的其他选区，原始相机型号由 EXIF 核对，分别是 SHARP AQUOS S3、OnePlus A6013 和 vivo 1935。手写来自 [MathWriting](https://github.com/google-research/google-research/blob/master/mathwriting/README.md) 的 train 摘录。部分新图参与调试，不能当作盲测。未读全的包括有邻行干扰的多项式、斜分式、指数塔和多层根号。遇到明显异常的长串重复符号会提示重新框选，仍按未完整统计。

另有 12 个实物黑墨水的字符对照，来自 Mountain of Ink 的 [Pilot Black](https://mountainofink.com/blog/pilot-black) 和 [TWSBI Black](https://mountainofink.com/blog/twsbi-black) 笔测正面页。每页取 6 个位置，含字母数字混写、连写和不同笔尖宽度。两版文字识别都严格匹配 5/12，大小写、漏字或多字均算错。用于检查笔迹，与公式、灰度转换的中文手稿分开统计。缺少真实黑墨水整页中文证明样本。

### 复测补充

先按前文缓存三张手机原图和 MathWriting 摘录。脚本默认只读本地文件。如有上述笔测原图，可将 pi-black-7.jpg 与 tws-black-7.jpg 放在 output 并加参数 --pen-dir output。脚本检查原图摘要，仓库不分发原图。在旧版上使用相同评测脚本创建基线，再在本版运行同一命令并用 --baseline-report 指定基线。另存结果，避免覆盖。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_camera_ink.py --data output/ocr-1163 --report output/camera126.json
~~~

继续执行前述七组公式、灰度手稿与手机检查。使用手机浏览器时还需验证缺笔处不默认补号，选中字符后能加帽，嵌套分式按键能保留光标，空分母不可直接插入。

## v1.27.0 指数塔、根式与相邻行

### 先区分三种读法

直接匹配指首个公式输出符合原标注。单候选指要确认的那一条符合原标注。多候选指正确式在列表中，必须由用户选择。三类互斥。所有结果仍需对照原稿，后两类在确认前正文和步骤均为空。表中数字用于定位回归，不代表新照片识别率。

| 固定回归集 | 数量 | 直接匹配 | 单候选 | 多候选含完整式 | 未完整 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 前五组手机及手写公式 | 138 | 11 | 95 | 30 | 2 |
| 上版新增手机照片局部 | 12 | 0 | 9 | 3 | 0 |
| 上版新增真人轨迹重绘 | 10 | 0 | 3 | 7 | 0 |
| 合计 | 160 | 11 | 107 | 40 | 2 |

上版新增的 11 个未完整样本中，4 个得到单候选，7 个需要选择。按原图摘要和标注逐个比较，原有 147 个匹配均未降级。用连通笔画和相对高度区分逐层上升的指数，分别检查长分数线、根号覆盖范围及内层短线。只支持部分版式。照片中的上下行交叠会改变分组，字母读法可能有歧义，尤其要核对 v/u 和希腊字母。

MathWriting test 83 的左侧负号与 valid 97 的尖帽、等号和右边仍缺少图像依据。保留部分读法和重新取景提示。补画横线或尖帽的对照实验没有计入原图结果。另测 27 个排版样例保留 25 个完整式。214 张合成图中直接匹配 199 张，单候选匹配 11 张，30 项手机变换检查通过。

两页黑墨水短词复用上版的 12 处选区，字符接口由 5/12 到 12/12。新加的整图文字入口也得到 12/12，调整过的行保留初读可撤销。词汇重复，含格纸和字母数字混写，不能外推至任意英文、公式或整页中文。灰度手稿中 14 个边注点与 9 个夹注点均保留，16 个正文对照点未被标成注释。

### 独立留出测试

先固定[区域、原图摘要和评分程序](https://github.com/mian309/kadian-coach/commit/5c4070f5640a6776a188b736a9db3fc29cd619e2)，再固定 [OCR 代码](https://github.com/mian309/kadian-coach/commit/b797f53145be0eda74aba92c69c5acb0a3559ff1)，最后用相同输入依次测 v1.26.1 和本版。标注时人工看过图片。留出指未用这批识别结果调参，中文手稿为同一来源的新页，书写者没有隔离。两份首次结果的 SHA-256 均为 `96cfd4c4660eb81357e4bf4c5d8708bb93f821ea52ed9847afa8e9e453122a90`。

| 首次测试 | v1.26.1 | v1.27.0 |
| --- | ---: | ---: |
| 新手机实拍的完整公式匹配，含候选 | 0/25 | 0/25 |
| 整页中文手稿按序命中短语 | 13/24 | 13/24 |

5 张不同原图共 25 个局部，包含手写加减、并列分数、除法和偏导。没有一个局部读全，部分输出含与原稿无关的长公式。不要直接采用。6 页中文证明和推导按整页送入，每页 4 处短语，依次命中 3、1、3、1、2、3 处。只忽略空白，不能说明全页转写正确。后续应优先处理相机背景和相邻笔画，已公开结果的这组图以后只能用于回归。

### 在本地复测

请按来源的使用条款自行取得原图。仓库、应用及部署包不包含这些原件。放到本地目录 `output/hold127`。评测依赖本项目 OCR 环境和 Poppler 的 pdftoppm。

- [Nexdata 数学手写公开示例](https://github.com/Nexdata-AI/5156-Images-Mathematical-Formula-Handwriting-OCR-Data)中的 2.jpg 至 5.jpg，依次命名 nx2.jpg 至 nx5.jpg。只使用公开预览，未获得整库。
- SucreRouge 的 [Mathnote894462.jpg](https://commons.wikimedia.org/wiki/File:Mathnote894462.jpg) 使用原文件名。脚本检查文件摘要和 EXIF 机型。
- [liigoQi 高等代数手稿](https://github.com/liigoQi/FDU_QihongXie_Advanced_Algebra/tree/d64472260be9b5500bf5eda805c3a81608e9152a)的《线性映射》和《二次型的化简与矩阵的合同》，命名 mapping-source.pdf 和 quad-source.pdf。前者取第 6、9、12、15 页，后者取第 10、11 页，长边缩放至 2140 像素。

~~~powershell
.\.venv\Scripts\python.exe scripts/evaluate_holdout.py --data output/hold127 --report output/holdout-new.json
.\.venv\Scripts\python.exe scripts/evaluate_camera_ink.py --data output/ocr-1163 --pen-dir output --report output/camera-new.json
~~~

首次报告请留存。比较版本时在各版本中使用同一份评测脚本、模型与渲染器，新版另选输出路径并追加 `--baseline-report 旧结果路径`。留出程序逐个检查输入、标注、匹配等级和短语位置，不允许用其他样例的改善抵消退步。
