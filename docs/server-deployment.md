# 阿里云部署交接

访问地址：https://112.126.95.49/kadian/ 。GitHub 公开仓库：https://github.com/mian309/kadian-coach 。

## 实际配置

- Ubuntu 24.04，独立系统用户 kadian；systemd 服务 kadian.service，开机启动。
- 应用 /opt/kadian/app；虚拟环境 /opt/kadian/venv；私有数据库和文件 /opt/kadian/data，目录权限 700。
- 后端只监听 127.0.0.1:4312，Nginx 使用原有已验证的 IP HTTPS 证书代理 /kadian/。
- 原有映序的 / 路由、4311 服务和证书续期配置保留。只在其 HTTPS server 块中增加一个独立片段 include。
- Nginx 限制每 IP 每秒 10 请求（突发 30）；上传限额 21 MB。服务内存上限 700 MB、CPU 上限一个核心、单进程 OCR 队列。
- RapidOCR 文字识别模型已经部署，无需运行时下载。公式 OCR、Ollama 未启用；不代表完整双模型版本上线。
- GitHub 不包含 SSH 私钥、令牌、环境文件、学习数据库、模型或工具缓存。现有用户作业没有上传。

## 验证

本机和服务器分别通过 183 项后端测试；19 项前端测试涵盖身份切换、路径前缀、复盘与推荐。实际 HTTPS 验证访客账号、首错定位、提示、修订、变式和图片 OCR，测试账号随后删除。印刷测试图识别为 `det(A) = 2 * 4 - 3 * 1`，不代表手写准确率。原映序入口同时返回 HTTP 200。

真实 Edge 桌面和 390px 手机宽度下完成公网诊断，页面无横向溢出、KaTeX 错误或 JavaScript 异常。测试时 OCR 后服务常驻约 358 MiB，峰值约 698 MiB，未发生重启；峰值接近 700 MiB 上限，较大图片或并发仍需进一步容量验证。

## 管理与更新

SSH 使用原部署交接文件指定的本机专用身份和已记录的主机指纹；本仓库不保存私钥。

```bash
systemctl status kadian
journalctl -u kadian -n 100 --no-pager
systemctl restart kadian
```

本地先运行 `npm --prefix frontend ci`、`npm --prefix frontend test` 和 `npm --prefix frontend run build`。打包 backend、frontend/dist、deploy 三个目录为 deploy.tar.gz，模型压缩包包含三个文字 ONNX 模型文件。上传到 /opt/kadian/，初次部署先 `python3 -m venv /opt/kadian/venv`，再执行 deploy/install.sh。

更新前将 /opt/kadian/app 备份到 /opt/kadian/backups 下的新目录；数据库需要使用 SQLite 在线备份，或暂停 kadian 后复制整个 data 目录（包括 WAL 文件）。更新仅替换 app，不覆盖 data。服务器依赖版本固定在 deploy/requirements-server-lock.txt。

2026-12-05 起，仓库的 `deploy/install.sh` 自带这些步骤：先检查部署包、模型包、虚拟环境、Nginx 配置及归档路径；全部通过才停止 kadian，并在 `backups/before-install-*`（权限 700）备份 app、venv、完整 data/WAL、三个 Nginx 文件和 systemd 单元。锁定依赖安装后执行 pip check。备份空间不足时，在尚未修改应用的阶段恢复原服务；开始修改后失败则停止 kadian、恢复 Nginx/systemd 配置并报告备份位置，保留当前 data，等待检查和恢复 app/venv。这不是无停机原子部署。

使用这一新版安装器时，不要再套用旧的、无条件在 EXIT 时启动 kadian 的外部包装脚本，否则会违背失败时停止服务的保护。根据输出核对备份完整性后恢复 app/venv，再启动 kadian；不要直接恢复旧 data 覆盖新学习记录。首次部署仍需提前准备 `/opt/kadian/venv`、模型包及已验证的 yingxu-acme HTTPS 主配置；本脚本不是通用空服务器初始化器。

运行 `python scripts/check_deployment.py` 可做公网完整冒烟检查，需要本地 output/ocr-printed-fixture.png 测试图（模型准备脚本可生成）。

## 回滚

应用回滚：停止 kadian，用更新前备份恢复 app，然后启动；数据库结构变化需单独执行匹配的迁移或恢复策略。

撤下入口：从 /etc/nginx/sites-available/yingxu-acme 删除且仅删除 `include /etc/nginx/snippets/kadian.conf;`，执行 `nginx -t` 通过后 reload，再 `systemctl disable --now kadian`。保留私有 data 目录。不要覆盖映序其他配置。初次修改前的 Nginx 备份在 /opt/kadian/backups；若期间有其他配置更新，不应直接用旧备份覆盖。

当前属于试运行部署：尚未执行持续高并发/容量压力测试，也没有替代人工学习效果实验。

## 仅更新页面（v1.2 起）

前端构建后执行 `tar -czf output/ui-deploy.tar.gz -C frontend dist`，将压缩包和 deploy/update_ui.py 上传至 /opt/kadian/，运行 `python3 /opt/kadian/update_ui.py`。

脚本备份当前页面到 /opt/kadian/backups/ui-before-*，先复制新资源，再原子替换入口 HTML；不重启后端，不中断 OCR。旧哈希资源暂时保留，保证已打开页面可以继续加载。

仅回滚页面时，将对应 ui-before-* 中的 index.html 复制成当前 dist 目录内的临时文件，再用 mv 替换 index.html；旧哈希资源仍在原位置。不要操作 data 或映序目录。

## v1.3 更新记录（2026-12-02）

本次同步后端教学内容与针对性提示，执行完整部署。更新前停止 kadian，备份 app 及完整 data 到 `/opt/kadian/backups/before-v1.3-20261202201317`，备份目录权限 700。数据库结构未改变。

服务器 142 项测试通过；公网五节课程、例题展开、15 道自测、练习跳转、零矩阵提示、讲解往返和手机布局通过。kadian、yingxu 均为 active，映序根入口返回 HTTP 200。此次验证未重复执行 OCR 性能或并发压力测试。

## v1.4 更新记录（2026-12-02）

同步概念规则、符号解释、反例、知识搜索与分区阅读。完整 app/data 备份保存在 `/opt/kadian/backups/before-v1.4-20261202203628`（目录权限 700），不修改数据库结构。

服务器 157 项测试通过；公网知识专项和 v1.3 学习流程回归通过。kadian、yingxu 为 active，映序入口 HTTP 200。Android 1.4.0 与网页前端一致，知识内容从同一 API 获取。

## v1.5 更新记录（2026-12-02）

新增入门三课、二维几何实验与完整消元训练。消元接口要求身份，固定题目、最多 40 步，以精确分数从原题重放，不写入用户学习数据库。

完整 app/data 备份位于 `/opt/kadian/backups/before-v1.5-20261202211156`，目录权限 700。服务器 183 项测试通过；公网三组浏览器流程全部通过。kadian 与 yingxu 为 active，映序入口 HTTP 200。没有修改数据库结构或启用额外模型。

## v1.6 更新记录（2026-12-02）

新增 workshop_progress 表，按 owner_id/task_id/mode 唯一，updated_at 有清理索引；复合唯一索引的 owner_id 前缀支持账号查询与级联删除。保存服务器核验历史、版本、错误和提示统计。GET 不创建记录，POST 使用版本条件更新；并发初次创建由唯一约束裁决，冲突返回 409。现有表不变，旧无状态消元接口保留。

停止 kadian 后备份 app 和完整 data 到 `/opt/kadian/backups/before-v1.6-20261202214436`（权限 700），再部署和启动。服务器 190 项测试、公网四组浏览器流程通过；kadian/yingxu 均 active，以公网域名访问映序根入口 HTTP 200。生产限流保持原值。

回滚应用时可保留新增表，v1.5 会忽略该表；旧版消元仍不保存。不要为应用回滚直接覆盖更新后的 data，除非已经另行核对新增用户数据并明确决定恢复数据库。新版导出包含 workshop_progress，删除账号级联清除训练进度；30 天未更新的数据按定时清理策略删除。

## v1.6.1 页面更新（2026-12-03）

使用 update_ui.py 仅发布前端，备份为 `/opt/kadian/backups/ui-before-20261203000404459868`。原子替换 HTML，保留旧哈希资源；未重启后端、修改数据库或改动映序配置。kadian/yingxu 均为 active，健康接口正常，映序根入口 HTTP 200。公网 40 个页面布局、20 个知识模块布局和消元保存/独立挑战流程通过。

SOURCE_REVISION 保持 v1.6 后端版本，UI_REVISION 记录本次前端提交。回滚时按前文“仅更新页面”恢复该备份的入口 HTML。

## v1.7 内容与页面更新（2026-12-03）

新增公开的知识拓展内容和对应阅读分区，知识 API 增加 extension 字段，原有 lesson/guide 字段不变。数据库结构不变，未启用额外模型或更改数据保留策略。

完整 app/data 备份保存在 `/opt/kadian/backups/before-v1.7-20261203002224`（目录权限 700），停止 kadian 后复制完整 data，再部署启动。服务器 202 项测试通过，公网六组浏览器验收通过；kadian/yingxu 为 active，映序根入口 HTTP 200。回滚应用时恢复本次 app 备份并保留当前 data 即可；不要用旧数据库覆盖新增学习记录。

## v1.8 期末复习与学习计划（2026-12-03）

完整 app/data 备份位于 `/opt/kadian/backups/before-v1.8-20261203010119`（权限 700），在停止 kadian 后复制 data，再安装并重启本应用。新增 `exam_attempts` 和 `study_plans` 两表，旧表结构不变；账号删除级联清理，导出含 exam_review，新增数据按最后更新时间保留 30 天。

服务器 218 项测试通过。公网期末专项通过：摸底保存续答、信心分类、重排保留、推导完成证据、独立题跳转、慢响应不覆盖导航、考试当天预算、导出删除以及手机布局。Android Origin 的 PUT 预检返回 HTTP 200；kadian、yingxu 均为 active，映序根入口 HTTP 200。

公网已有功能回归也通过：45 组页面尺寸、20 组知识模块布局、键盘跳转、移动导航、消元保存续练、双窗口冲突与独立挑战。三个浏览器验收流程结束后均删除各自的测试账号。

应用回滚可保留新增表，由 v1.7 忽略；不要直接覆盖当前 data。核验成功时间写入既有 events JSON，用于按完成日期预留任务估算，未改变旧表列或启用额外模型。

## v1.9 六章课程与范围检测（2026-12-03）

完整 app/data 备份位于 `/opt/kadian/backups/before-v1.9-20261203014324`，目录权限 700；停止 kadian 后复制 data，再部署启动。新增 `exam_papers` 表，以 attempt_id 关联检测并级联删除，不修改旧表列。新检测保存完整题目快照，没有快照的旧十题检测继续读取原题库；账号导出仍隐藏未提交解析。

服务器 730 项测试通过（另有一条测试客户端依赖的弃用提示）。公网六章专项、原十题复习、45 组页面布局和消元跨窗口保存均通过，测试账号已清理。Android Origin 的 PUT / DELETE 预检均为 HTTP 200；kadian、yingxu 为 active，映序根入口 HTTP 200。未启用额外模型或更改保留时间。

回滚到 v1.8 时保留当前 data；新增表可保留。v1.8 无法处理新专题的学习记录和范围检测，因此出现需要回滚的情况时，应优先修复并重新发布 v1.9；若确需运行旧版本，先限制新功能入口并评估这些新记录，不可直接把用户数据库替换为发布前备份。备份只用于有明确数据恢复决定时恢复。

## v1.10 补弱与综合串讲（2026-12-03）

完整 app/data 备份位于 `/opt/kadian/backups/before-v1.10-20261203145702`，权限 700；停止 kadian 后复制完整 data，再更新启动。没有新增表，计划题号写入既有 tasks JSON，补弱清单从本人已提交报告只读聚合。新首答时间保存微秒，旧 ISO 时间仍可读取。

服务器 792 项测试通过、1 项公式渲染测试因没有 Node/KaTeX 开发依赖跳过；该检查已在本地及公网浏览器通过。公网补弱、六章、期末、布局、旧知识、消元进度六组流程全部通过，临时账号已清理。Android Origin 的 PUT/DELETE 预检均为 HTTP 200，kadian/yingxu 均 active，映序根入口 HTTP 200。

回滚应用时保留当前 data。v1.9 不识别新计划绑定的 exercise_id，会按旧固定题计算完成，因此确需回滚时应暂时关闭计划入口并优先修复升级；不能使用旧 data 覆盖发布后的学习记录。本轮未更改保留期、生产限流或启用额外模型。

## v1.12.0 做题指引、学习计划与期末复习（2026-12-12）

[试用站](https://112.126.95.49/kadian/) 从 v1.10 升级到 v1.12.0。[操作说明和现场截图](release-v1.12.0.md#线上续学与复习)使用临时测试身份。

### 发布与校验

1. 逐项核对服务器依赖锁、现有反向代理和服务配置。在隔离目录用现有虚拟环境运行候选后端测试，1019 项通过。服务器缺少 Node 和 KaTeX 开发依赖，跳过一项渲染检查。本地后端含该项共 1020 项、前端 41 项和前后端联合判题 288 条均通过。
2. 确认队列空闲，只暂停卡点教练。完整 app 和 data 含 SQLite WAL 保存在 `/opt/kadian/backups/before-v1.12-20261212165712`，目录权限 700。复用现有虚拟环境和数据目录，切换到 [7c224a3](https://github.com/mian309/kadian-coach/commit/7c224a3db2028df057160dd60e63ef5f2f838965) 并启动，切换与就绪检查约 1.8 秒。启动时新增图解进度表 `visual_progress`。健康接口和 OpenAPI 都报告 1.12.0。
3. 根据公网手机宽度复现的问题单独更新页面到 [3e02c30](https://github.com/mian309/kadian-coach/commit/3e02c30332e499122635201c7ece7b30b7844a28)。先保留上一版资源，再原子替换首页，未重启后端。第一次校验发现 Windows 与 Linux 的首页换行差异，已自动恢复旧入口。按更新器的写入方式重新核对后切换成功，前端备份为 `/opt/kadian/backups/ui-before-20261212171220413764`。
4. 已比对本次构建的 74 个文件。比对首页时，先将构建产物的 CRLF 转成 LF，再补上 `coach-api-base` 的 `/kadian` 前缀。其余文件按原始字节核对。公网另核对首页、14 个脚本、样式、清单和图标文件，以及 Android 来源的 POST、PUT、DELETE 预检。入口返回 `Cache-Control: no-cache`。已打开的旧标签页可继续加载原有哈希资源。

如需核对实际版本，可分别读取 `/opt/kadian/SOURCE_REVISION` 和 `/opt/kadian/UI_REVISION`。本次未改 Nginx、systemd、虚拟环境、保留期限和模型设置。生产继续使用 SQLite、本地队列及文字 OCR，未启用公式模型或 Ollama。

### 公网验收

| 场景 | 结果 |
| --- | --- |
| 做题指引 | 320 像素宽逐题展开 72 道练习的三种指引，检查 40 道同类题。浏览示例未生成成绩。实际完成首错修订、分数列向量核验和独立变式，刷新后两项完成记录保留。 |
| 学习计划 | 单专题 5 项、常规范围 21 项、全六章 74 项均可生成。验证短时预算、阅读勾选、重排保留进度、错题优先和题号匹配。 |
| 期末复习 | 验证 10 题摸底、6 题范围检测、51 个速记问题、补弱清单、综合串讲与定向复测。保存后可续答，取消草稿要确认，已有报告保留。 |
| 页面和导航 | 切换栏目保留当前输入，计划编辑器只在日程中显示。生成计划、换题、交卷和重排后定位正确。手机宽度的 10 项针对性检查全部通过。5 种屏宽共 45 个页面布局、20 个实验室布局均无横向溢出或公式渲染错误。 |
| 访客转注册 | 在两个独立 HTTPS 客户端验证保存的答案和把握程度、4 题交卷、阅读进度、20 分钟重排与报告同步。测试身份已删除。手机布局使用浏览器模拟屏宽。 |

### 恢复

若只有页面需要回退，可先核对前端备份里的入口脚本和对应哈希资源，再原子替换入口并同步前端版本记录。保留新旧资源供已打开的页面加载。若需恢复应用，先复核当前数据和队列状态、另做备份，再停止卡点教练并恢复匹配的应用版本。v1.10 无法展示新增图解进度，回退后应暂时关闭依赖新接口的功能。请保留发布后新增的学习记录，不能直接用发布前的数据库覆盖当前数据。
