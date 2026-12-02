# 卡点教练

一个可以本地运行的线性代数学习辅助项目，根据《卡点教练—立项提案》实现。

云端试用：[打开卡点教练](https://112.126.95.49/kadian/)。源码仓库：[mian309/kadian-coach](https://github.com/mian309/kadian-coach)（公开）。服务器部署、更新与回滚见 [部署说明](docs/server-deployment.md)。

云端已启用数学规则与文字 OCR；受服务器内存限制，公式 OCR 和 Ollama 语义模型未启用。新版 Android 可将服务地址填写为 `https://112.126.95.49/kadian`，使用云端时不需要连接电脑。

学生写出自己的推导，系统先找需要核对的第一步，再逐层给概念、方法和关键步骤提示。修改后重新核验，最后用一题新变式检验能否独立完成。

**当前实现范围：矩阵与初等变换，一个章节、五个知识点、24 道引导题及随机变式。** 这是可操作的研究原型，尚未完成提案提出的真实学生实验和手写作业准确率验收。

## 直接运行

本机依赖与前端构建已放在项目文件夹中。双击根目录的 **启动项目.cmd**，浏览器打开：

http://127.0.0.1:8765

默认创建访客学习空间。可在“账号与设置”注册，把当前记录保留到账号下；另一个浏览器或手机登录同一账号后可继续查看。访客身份只保存在当前浏览器，请在清除浏览器数据之前注册或导出。

初次体验建议：

1. 点“开始一次练习”，选择“核对一次行列式展开”。
2. 点“先体验一个教学示例”，再点“找到我的卡点”。
3. 查看第 2 步提示，依次打开“回忆概念”“看看方法”。
4. 自己改写错误步骤，点“修改好了，再核验”。
5. 进入“独立检验”，提交一道新题的答案。
6. 到“学习记录”查看提示使用与修订过程；三天后可做独立复测。

停止服务：双击 **停止项目.cmd**。这些脚本只管理本项目启动的进程。

分享给队友可用 `output/卡点教练-源码.zip`，内含源码、已构建前端、APK、使用文档及验收证据，不含学习账号数据、模型、虚拟环境或依赖缓存。换电脑后按下文“换一台电脑安装”准备依赖。

## Android

安装包：`output/卡点教练-debug.apk`。

Android 8.0 及以上，原生 WebView 外壳，内置网页界面，提供相机/相册选择、手写画布、PDF/JSON/原图分享。**计算、OCR、账号与数据库仍运行在电脑服务器上，不是在手机离线运行模型。**

1. 如电脑正在以普通模式运行，先双击“停止项目.cmd”。
2. 双击 **手机联机启动.cmd**，与手机连接同一个 Wi-Fi。
3. 安装 APK，首次打开填写脚本显示的电脑地址，例如 `http://192.168.1.10:8765`。
4. 本地网络模式需要 Windows 防火墙允许这个 Python 服务在专用网络通信。

安装包是开发签名包，已经构建并校验签名；未连接 Android 真机验收。原生代码可用 Android Studio 打开 `android/`。手机触控布局的浏览器验收结果见验收记录。

## v1.1 新增内容

- 24 道引导练习：8 道行列式、6 道矩阵乘法、5 道行变换、4 道秩和 1 道前提辨析。
- 练习题库支持关键词搜索、知识点及难度筛选，显示真实完成状态。
- 知识实验室提供五个概念的分解讲解、常见误区和即时自测。
- 矩阵乘法互动示例可以点击结果位置，观察对应的行、列和计算过程。
- 深蓝导航、清晰的标题层级、手机布局与更易阅读的练习卡片。

## 已有功能

| 模块 | 实际行为 |
|---|---|
| 原稿输入 | 文字分步、相机/图片上传、手写画布；图像与文本分开保留 |
| 本地识别 | RapidOCR 的 Paddle 系列 ONNX 文字识别；RapidLaTeXOCR 的 pix2tex ONNX 单行公式识别；可拖动框选区域 |
| 识别核对 | 识别后必须人工确认；低分文本提醒；识别失败保留手动录入入口，不填入假结果 |
| 步骤诊断 | 有界 AST 解析 + SymPy，顺序定位首个问题；后续受影响步骤不继续断言；不能验证的写法保留待核对 |
| 双通道 | 可选本地 Ollama/Qwen 检查语义前提；与确定性核验冲突时降级为可疑；模型断言不能单独证明步骤正确 |
| 提示 | 三层渐进提示、30 秒自主思考计时、知识来源卡片，不返回完整解题过程 |
| 纠错 | 修订保存、重新诊断、判断异议留档与导出 |
| 独立练习 | 随机同类题，答案仅服务端保存；首次正确与多次尝试后正确分开统计；三日复测独立计数 |
| 学习记录 | 七天活动、概念卡点、提示层数、修订时间线、JSON 导出 |
| 课程资料 | 导入有文字层的 PDF，按关键词检索真实原文页码；内置卡片明确标注“项目自编知识卡” |
| 私有数据 | 访客/账号隔离、鉴权读取文件、删除作业或全部账号数据；启动后及每小时清理 30 天前内容 |

## 可识别的数学范围

当前24 道题使用固定题设。图片应是**所选题目的推导原稿**，不是任意题目的通用搜题入口。

- 二阶行列式：`det(A) = 2*4 - 3*1`、`det(A) = 5`。
- 矩阵乘法：`AB = [[4,6],[1,3]]`，矩阵用双层方括号填写。
- 初等行变换：先写 `R2 <- R2 - 2*R1`，再写 `A = [[1,2],[0,1]]`。
- 秩：`rank(A) = 1`。
- 可逆前提：能确认若干明确的中文结论，例如“所以 A 可逆”“不能推出 A 可逆”。自由中文证明一般保留为待核对。
- 支持数值、分数、基本四则运算、矩阵、转置 `.T`；不执行用户代码，长度、矩阵尺寸、AST 节点和指数受限。

等式自反如 `det(A)=det(A)` 不算完成。等式成立也不表示任意证明已经充分；本原型只核验上述有限题型。后续扩章应同步增加规则、题设数据和人标测试。

## 换一台电脑安装

需要 Node.js 22.12+ 与 Python 3.12，或安装 uv 代管 Python。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
.\.venv\Scripts\python.exe scripts\prepare_models.py
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

仅想体验文字输入，可给 `setup.ps1` 加 `-SkipOCR`。模型下载发生在电脑本地，用户原稿不会提交到外部识别服务。首次准备模型需要联网，下载后可本地推理。

可选语义通道：

```powershell
ollama pull qwen2.5:3b
```

启动脚本会尝试启动本机已安装的 Ollama，默认监听 `127.0.0.1:11435`。默认配置使用本地模型；自行修改 OLLAMA_URL 后，推导会发送到该配置地址。其他系统可自行启动 Ollama，然后复制 `.env.example` 为 `.env` 并设置 URL。没有模型时，数学规则与学习流程仍可用，界面会披露语义通道未完成。

普通手写、模糊照片和复杂排版仍可能识别错误。已实测：文字 OCR 读出了程序生成的印刷公式；公式 OCR 对同一普通字体图片存在明显错识别，因此必须保留核对步骤。这项连通性测试不代表手写识别准确率。

## 开发

```powershell
# 后端：终端一
cd backend
..\.venv\Scripts\python.exe -m uvicorn coach.main:app --host 127.0.0.1 --port 8765

# 前端：终端二
cd frontend
npm run dev

# 后端测试（在 backend 下）
..\.venv\Scripts\python.exe -m pytest

# 前端发布构建（在 frontend 下）
npm run build
npm test
```

本地接口文档：`http://127.0.0.1:8765/docs`。前端开发地址 `http://127.0.0.1:5173` 会代理 `/api`。

`backend/requirements-lock.txt` 记录本机验证过的完整 Python 依赖，`frontend/package-lock.json` 固定前端依赖。常规安装使用按主版本约束的 requirements；若要精确重建本机环境，可改为安装 requirements-lock。

## Docker Compose

提供 PostgreSQL + Redis/RQ + API + OCR worker 配置，本机没有 Docker，**尚未实机验证这条部署路径**。

1. 复制 `.env.example` 为 `.env`，更改数据库密码。密码建议使用长随机字母数字，包含 URI 特殊字符时需先编码。
2. 如未配置宿主机可访问的 Ollama，将 `SEMANTIC_ENABLED=0`。容器内默认通过 `host.docker.internal:11434` 访问，可用 `DOCKER_OLLAMA_URL` 调整；宿主机需允许容器连接。
3. 运行 `docker compose up --build -d`，访问 8765 端口。

该配置是本地/受控局域网部署基础。公开互联网部署还需要 HTTPS、代理限流、备份策略和隐私管理；当前默认不提供找回密码、老师审核后台或运营权限管理。

## 项目结构

```text
frontend/                 React + TypeScript 界面
backend/coach/            FastAPI、数学引擎、数据库、本地模型适配
backend/tests/            功能及边界测试
android/                  Android 原生壳与 Studio 工程
scripts/                  启停、安装、模型准备、APK 构建、评测
evaluation/               人工标注模板与明确标记的合成冒烟样例
docs/                     方案、架构、验收与试验计划
docs/reference/           用户提供的立项提案副本
data/                     运行时私有文件与 SQLite（不纳入源码）
output/                   APK、测试记录、页面截图
```

## 重新构建 APK

```powershell
.\.venv\Scripts\python.exe scripts\prepare_android_tools.py
cd frontend
npm run build
cd ..
.\.venv\Scripts\python.exe scripts\build_android.py
```

构建工具只下载到 `.tools/`，来源为 [Adoptium 官方 API](https://adoptium.net/installation/ci-scripts) 和 [Android 官方工具](https://developer.android.com/tools)，下载后校验上游摘要。构建脚本使用 aapt、javac、D8、zipalign 和 apksigner，避免额外下载 Gradle。正式发布时需要自己的签名密钥。

## 提案里仍需真实开展的工作

100 份人工标注作业、真实手写错误率、30 名学生两周试用、提示依赖变化和三日保持效果都不能由软件生成出来。项目提供了标注模板、评测脚本、真实事件记录和复测机制，但不会声称这些研究已经完成。

详细对应关系与试验方法见 `docs/architecture.md`、`docs/pilot-plan.md` 和 `docs/acceptance.md`。
