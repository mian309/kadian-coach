# v1.12.0　从读题到验算

打开「练习题库」，选一道分步练习。题目下方的「做题指引」在第一次核验前就能用。也可以直接在「卡点诊断」中换题。独立检验和期末摸底保留原来的独立作答方式。

## 用二元方程组走一遍

1. 选择「二元方程组的唯一解」，点「带我起步」。想想为什么第二个方程要减去两倍第一个方程。
2. 先算常数列的 `8-2*3`。把算出的数填入框中，点「写入推导」。检查这一行后再点「找到我的卡点」。
3. 若这一步不成立，点「查看第 1 步的指引」回去改。若成立，接着对系数做同一操作，回代求出两个未知数。只算好第一步还不能完成全题。
4. 点「整理结果」，按变量顺序填写列向量。核验前先代回两个原方程。确认推导通过后，再进「独立检验」尝试新题。

![在二元方程组题中填写消元后的常数](solve-guides/guides-desktop.png)

## 方法想不起来时

点「看同类题」，先选一个做法再看解释。比如正交投影要用方向向量长度的平方作分母。看懂后，试着解释为什么投影误差必须和这个方向垂直。点「回到本题」继续原来的推导。

<img src="solve-guides/guides-mobile.png" alt="手机端的同类题用另一组数演示如何找投影系数" width="320">

[打印版六章做题指南](solve-guides/linear-algebra-guide.pdf) 每章一页。先遮住讲解独立计算，再对照分步推导。每章末尾两道自测，参考解答在第 7、8 页，页脚可以找到对应的题库题名。纸上作答无需联网，也不会更新软件内的学习记录。

| 章节 | 例题练什么 | 自查时问自己 |
| --- | --- | --- |
| 行列式 | 用倍加造零、跟踪换行与倍乘 | 我动了一行，还是动了所有行？ |
| 矩阵与初等变换 | 从尺寸和点积求出 AB | 若两行成比例，乘积的两行有什么关系？ |
| 线性方程组 | 分辨矛盾行、特解和通解 | 我产生了新约束，还是重复了旧约束？ |
| 向量与空间 | 从正交条件建立正规方程 | 最后要交的是系数、投影还是残差？ |
| 特征值与对角化 | 对重根求特征空间 | 拼起来的特征向量够不够、是否独立？ |
| 二次型 | 平分交叉项、顺序主子式与配方 | 我证明了所有非零方向都为正，还是只检查了几个方向？ |

## 数据和判分边界

- 六章 17 个知识点共 72 道分步练习，每题都有读题、推导和自查三段内容。40 道同类小题按方法复用，选择仅保留在当前练习的页面内。它们和打印自测都不计入独立首答、期末分数或计划完成次数。
- 提示内容按题目预先编写。数字框只整理学生填的整数或分数。行变换的倍数框填写正整数，基向量的列数由学生选。若想写其他等价过程，仍可手动编辑步骤。中文证明、自由书写的推理和超出规则的表达式仍可能需要人工核对。
- 「写入推导」把新内容放到最后一条非空步骤之后，已有的同一行可直接编辑。课堂错例有独立标记，覆盖已有步骤前会提示。OCR 原稿仍需先确认。切题、离开页面或刷新会清掉尚未写入的指引填空，重要步骤请写入并核验。
- 改动较早的步骤时，受影响的后续判定会隐藏，重新核验后再显示。新的指引按需加载，判分和学习记录沿用原接口。

## 开发验证

在仓库根目录使用已按 README 配置好的环境。前端测试和跨端检查使用支持 TypeScript 的 Node 版本，建议 Node 24。

```powershell
npm --prefix frontend test
npm --prefix frontend run build
.venv/Scripts/python.exe -m pytest backend/tests -q
.venv/Scripts/python.exe scripts/check_solve_guides.py
node scripts/build_solve_handout.mjs
```

- 前端 41 项、后端 1019 项通过。[跨端检查脚本](../scripts/check_solve_guides.py) 用 TypeScript 的真实格式化函数生成步骤，再交给 Python 判题器。每题验证正确起步、错误起步、正确全解、首步有错但结论正确四种情形，合计 288 条。这个检查覆盖判题路径，讲解文本的教学效果仍需学生实测。
- [浏览器检查](../scripts/browser-guides-check.js) 在 320 像素宽度逐题展开三种指引，验证 72 道练习、40 道同类题和公式布局，并在电脑及手机视口操作修改、行变换、判断题、基础解系、错例保护、图片确认和独立检验。生产构建的首页 JavaScript 解码后共 313,068 字节，指引在进入做题页后加载。已验证本地模拟的 `/kadian/` 子路径。
- 讲义生成命令会将含字体和公式的离线 HTML 写到 `output/pdf/linear-algebra-guide.html`。用 Chromium 按 A4 导出 PDF，启用背景并关闭浏览器页眉页脚。仓库里的 PDF 已检查 8 页的中文、公式、分页与跳转，并用 SymPy 复核 6 例和 12 题的计算。

浏览器测试请只用独立本地数据库和全新浏览器会话。下列命令使用 8769 端口，启动服务后在另一个终端运行 Playwright CLI。

```powershell
$env:DATA_DIR = Join-Path (Get-Location) 'output/guide-acceptance'
$env:DATABASE_URL = ''
$env:POSTGRES_HOST = ''
$env:REDIS_URL = ''
$env:SEMANTIC_ENABLED = '0'
.venv/Scripts/python.exe -m uvicorn coach.main:app --app-dir backend --host 127.0.0.1 --port 8769
```

```powershell
playwright-cli -s=guide-check open about:blank
playwright-cli -s=guide-check run-code --filename scripts/browser-guides-check.js
playwright-cli -s=guide-check close
```

## 回归与部署范围

[GitHub Actions 的 Compose 联调](https://github.com/mian309/kadian-coach/actions/runs/48951588098) 对应网页版本 [2785e45](https://github.com/mian309/kadian-coach/commit/2785e450b7c3faaa8d24d01d7b29103be570a1d9)。镜像构建、PostgreSQL 持久化、Redis 队列重启、故障恢复与 OCR worker 通过。公式识别在 214 张标注合成图片中有 173 张完整匹配，本次沿用原有模型和基线，未评估真实手写作业。

另已在本地回归期末计划、错题复盘、五个基础专题的例题展开和迁移自测、图解、课程切换、延迟诊断与识别结果的处理。浏览器测试使用隔离数据。这些检查没有更新云端试用站。

## Android

本次本地调试包 `output/kadian-coach-v1.12.0-debug.apk` 使用版本号 1.12.0、版本码 14，大小为 1,183,044 字节。已检查 v2 和 v3 签名及内置前端文件，未做 Android 真机试用。题库、判分与登录仍需要连接后端。

本次调试包 SHA-256 为 `FFCD26D332872204977F5B75B7E48777228884BC1536883FC2E260DD90B946E1`。重新打包可能产生不同摘要。
