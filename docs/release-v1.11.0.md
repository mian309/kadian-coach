# 卡点教练 v1.11 · 从图解到独立推导

2026 年 12 月 12 日。参阅 [调研与取舍](superpowers/specs/2026-12-12-visual-study-design.md)、[实施清单](superpowers/plans/2026-12-12-visual-study.md) 和 [题目源文件](../backend/coach/visual_content.py)。

![卡点教练桌面学习概览](visual-study/study-home-1440.png)

[手机首屏](visual-study/study-home-390.png) · [答错后重练的反馈](visual-study/study-answer.png)

## 两分钟体验

1. 在首页点「交换列」。图形覆盖的区域没变，两支列向量的顺序变了。点「开始答题」尝试选择“面积和行列式都不变”。
2. 看反馈，核对两个行列式为什么分别是 5 和 −5。关闭再打开，首页会先推荐这道待重练的题。
3. 重练并选对后，核对首答 A、最近 B、共 2 次。点「自己写推导」，在另一道题上写步骤。图解不影响独立练习或摸底分数。
4. 回到首页，点「做一次章节摸底」或「制定期末计划」。已有计划时，查看符合范围和当日时间预算的复习任务。近期有未完成的推导时，还能从「最近的推导」接着写。

## 每章各三题

| 章节 | 图形变化与要解决的问题 | 可以自查的关键数值 |
| --- | --- | --- |
| 行列式 | 列交换、沿底边剪切、压成一条线 | 有向面积由 5 变 −5，剪切后仍为 5，共线时为 0 |
| 矩阵与初等变换 | 复合次序、投影降秩、逆变换顺序 | BAp 为 (0, 2)，投影后秩为 1，逆变换给出 (X/2, Y−X) |
| 线性方程组 | 相交、平行、齐次约束重复 | 交点 (1, 1)，矛盾行 0 = 2，最后一题有 1 个自由变量 |
| 向量与空间 | 换基、投影、垂直残差 | 新坐标 (1, 2)，垂足 (2, 2)，最短距离 √2 |
| 特征值与对角化 | 反向、一般向量、带剪切的重根 | 倍率 −1，两个分量没有共同倍率，二重根只给出 1 个独立方向 |
| 二次型 | 混合项、接触横轴、穿过横轴 | 对称元素各取 1，完全平方在 (1, −1) 为 0，差平方在两点异号 |

图解覆盖六章中的 14 个专题。完整课程仍为 17 个专题、72 道分步练习及 68 道 A/B 摸底题。图解采用两幅固定状态的对比。看图和看答案都有提示作用，不能据此推算期末成绩。

## 使用与维护

- 前端用同一份坐标生成图形，横纵坐标单位相同。题面、答案、三条针对选项的反馈、关键推导及对应练习在后端集中维护。若题意或选项顺序变化，应创建新题号，避免旧作答失去含义。
- 登录后读取 /api/visual-study，未作答题目只返回题面。提交 choice 和 expected_attempts 时，由服务端核对当前用户和版本。首次提交依靠联合主键防重，后续用带版本条件的原子更新。两个页面同时提交时一个成功，另一个提示重新读取。
- 图解记录每人每题最多一行，最后作答超过 30 天后按项目清理策略移除。记录可以导出，删除账号时随账号清理。未提交的独立练习答案只保留在本次页面运行期间，刷新或关闭会丢失。
- 升级时同时更新后端和前端。启动时自动增加 visual_progress 表。已有推导、计划和独立练习评分不需要重写。按 [MDN 缓存指令](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) 对入口页设置 no-cache，允许缓存但要求复用前重新验证，API 保持 no-store。

## 本轮检查

| 检查 | 结果 |
| --- | --- |
| 后端 | 1,019 项通过，包括 54 个选项、账号隔离、并发、过期、导出、删除、跨北京时间零点和入口缓存规则 |
| 前端 | 36 项单测通过，TypeScript 和 Vite 生产构建通过 |
| 首次加载 | 相同生产构建方式和浏览器口径，首页解码后 JS 从 675,344 字节降至 310,139 字节，减少 54.1%。不再首屏读取 128,331 字节的讲义接口，新增图解空记录响应 9,689 字节。数据不能直接换算为加载时长 |
| 图解 | 18 题、36 个图形状态、18 条公式，全部走过真实浏览器。检查换题、错题重试、刷新、跨页草稿、冲突、临时接口失败和公式模块下载失败后的恢复 |
| 页面 | 首页宽度 320、360、390、768、1024、1100、1440。9 个主页面在五档宽度检查共 45 组，另有 20 组实验布局。检查键盘焦点、手机侧栏与跳过导航 |
| 旧路径 | 课程、练习筛选、错题复盘、期末草稿、补弱、跨窗口切换账号通过。延迟返回的 OCR 和诊断均未写入新题。浏览器对 24 个指定公式样本的结果和人工确认要求完成核对 |
| 部署路径 | 本机模拟 /kadian/ 前缀，核对四个按需加载模块、API 路径和入口页缓存。没有修改公网服务 |
| Android | 1.11.0，版本号 13，开发签名 v2 和 v3 验证通过。逐个比对安装包内 71 个网页文件与生产构建。未进行实体验机或正式上架签名 |

## 容器与公式回归

[首次联调](https://github.com/mian309/kadian-coach/actions/runs/48946566303) 和 [最终 Web 与后端版本的联调](https://github.com/mian309/kadian-coach/actions/runs/48947271276) 都已通过。最终运行对应 d49e1ad，后续改动仅为 Android 版本与图标、文档和验收截图。

- 验证从空卷初始化 OCR、PostgreSQL 账号隔离及图解进度、冲突响应、Redis 队列重启、停服错误提示、恢复和账号级联删除。重建容器后仍能读取首答与最近答案。
- 两次运行逐项对比 214 个不同的合成印刷公式样本，匹配状态变化 0 项。完整匹配 173 项，仍有 41 项未完整匹配。24 个浏览器流程样本是专门挑选的回归用例，不能替代整套样本，更不能用于推算真实手写准确率。
- 图解浏览器脚本主动制造并发冲突、接口暂时不可用和公式模块下载失败，控制台可见对应的 409、503 和资源加载错误。验收要求能恢复进度、显示原公式并在恢复联网后重新渲染。

## 复现

本地调试安装包位于 output/kadian-coach-v1.11.0-debug.apk，大小 1,158,208 字节，SHA-256 为 `3A406625DCCFE61685E7B7E01C44CF16CDFA3285EB2564D1FD352D3AE18FCB84`。此摘要仅用于核对本次本地打包文件。网页已内置，题库、登录、判分和 OCR 仍需要可访问的后端，手机应填写同局域网电脑的服务地址。

在已按 README 安装依赖的仓库根目录运行下列命令。浏览器脚本会创建或清理测试账号，只对独立测试库和全新浏览器上下文运行。不要连接线上站点。

```powershell
.venv/Scripts/python.exe -m pytest backend/tests -q -o addopts=''
npm --prefix frontend test
npm --prefix frontend run build
$env:DATA_DIR = Join-Path (Get-Location) 'output/visual-acceptance'
$env:DATABASE_URL = ''
$env:POSTGRES_HOST = ''
$env:REDIS_URL = ''
$env:SEMANTIC_ENABLED = '0'
.venv/Scripts/python.exe -m uvicorn coach.main:app --app-dir backend --host 127.0.0.1 --port 8769
```

另开终端，确保已安装 Playwright CLI 和浏览器。若只有 npm，可用 npx --yes --package @playwright/cli playwright-cli 调用下列命令。每次使用全新测试会话。

```powershell
playwright-cli -s=visual-check open about:blank
playwright-cli -s=visual-check run-code --filename scripts/browser-visual-check.js
playwright-cli -s=visual-check run-code --filename scripts/browser-subpath-check.js
playwright-cli -s=visual-check close
```

[浏览器图解检查](../scripts/browser-visual-check.js) 要求生产构建，检查首页脚本总量低于 400,000 字节及首屏未加载的模块。[子路径检查](../scripts/browser-subpath-check.js) 在本地模拟前缀转发。浏览器验收不能代替弱网真机、完整无障碍评估和学生学习效果试验。
