# 安装、启停与部署专项检查（2026-12-05）

基于依赖安装修复提交 3d27a77，继续核对 README、PowerShell、CMD 入口、Docker/Compose、阿里云安装脚本及源码分享流程。本轮未修改应用接口、课程或数据库结构，也没有重启或替换线上服务。

## 已修复

1. setup 在安装依赖前检查 Node.js 22.12+/npm；已有虚拟环境必须为 Python 3.12。没有 uv/py 但有 Python 3.12 命令时支持直接创建环境。引导错误不会继续执行后续安装。
2. 启动不再根据端口上类似的健康响应认领其他服务。记录 PID、创建时间及完整命令行；重复启动复用本项目实例，改端口或 LAN 模式时停止旧实例，避免覆盖记录后留下后台服务。
3. 启停使用文件独占锁；失败启动清理本次创建的服务。停止校验进程身份，PID 复用不会误停无关进程。已失效旧记录自动归档；仍有活动 PID 的旧记录需人工核对，不自动停止。
4. 相对 DATA_DIR 新安装按项目根目录解析；已有 backend 相对目录继续使用。新旧目录同时存在时，在停止当前服务之前拒绝自动选择，要求设置绝对路径。没有自动移动、合并或覆盖数据库。
5. 安装器先检查完整归档、路径安全、模型包、虚拟环境和 Nginx 前置状态；普通 tar 的 ./ 前缀可接受。前置失败不停止现有服务。停服后备份 app、venv、完整 data/WAL、Nginx 配置和 systemd 单元，备份目录权限 700。
6. 备份失败且未修改应用时恢复原服务；开始修改后失败则停止 kadian，恢复 Nginx/systemd 配置，保留当前数据并报告手工恢复 app/venv 的位置。修复原先只恢复主配置、遗漏片段和限流配置的问题。部署依赖安装后增加 pip check。
7. 保留 .gitattributes 既有的 shell/service/conf LF 规则，补充 Docker/YAML 规则，并将该文件纳入分享源码包。源码包排除嵌套 data/.env/缓存、数据库、WAL/SHM/journal 与密钥文件，目录和文件名按大小写不敏感处理；保留公开 .env.example。
8. 文档明确仅 start.ps1 和 Compose 使用各自的 .env 规则，手动 uvicorn 不会自动加载；解释旧状态处理、数据目录兼容和新版部署失败边界，禁止再套无条件 EXIT 重启的旧发布包装脚本。

## 实际验证

- 全量后端 **795 passed**，包含依赖版本和合成私有文件的源码打包回归；前端 **33 passed**。
- 隔离副本的 setup.ps1 -SkipOCR 正常安装和生产构建通过；模拟旧 Node 版本，在开始安装前明确拒绝。
- Windows 实际启动与 HTTP 专项通过：重复启动 PID 不变、外部端口拒绝且保留旧服务、换端口旧监听关闭、LAN 切换、模拟过期 PID 不误杀、重复停止、后端启动失败清理、真实账号跨重启保留、失效旧记录归档、相对目录兼容及冲突不停止旧服务。所有测试服务结束时停止，使用独立数据目录。
- Linux 临时目录的 **6 项部署测试通过**：成功备份包含 WAL/venv；缺模型包时不动服务；拒绝路径穿越；允许 ./ 前缀；Nginx 失败恢复配置和单元；备份失败恢复旧服务且不改 app。测试替换全部生产路径，并用替身代替 systemctl/nginx/curl，没有调用生产服务管理操作。测试后只读确认 kadian/yingxu 仍 active。
- 独立只读审阅提出相对数据目录迁移、tar 前缀、WAL/大小写排除三个问题，均修复后复核；无遗留 P1/P2。审阅者额外运行源码包专项及四个 PowerShell 文件语法检查。

证据：output/lifecycle-tests.log、setup-preflight-check.log、lifecycle-backend-tests.log、deploy-isolated-tests.log。

## 验证边界

本次安装专项检查当时未执行容器构建或完整 Compose 联调；随后用户完成 workflow 授权，已在 GitHub 托管运行器补做真实构建、PostgreSQL/Redis/OCR 测试，见 [后续 Compose 验收](compose-validation-2026-12-05.md)。本机仍没有 Docker。Linux 安装器测试使用服务替身，不等同于真实故障停机演练；安装器是既有阿里云结构的更新脚本，不是通用空机初始化器，也不是无停机发布。Clean installation 配置仍为模板，Compose 工作流已启用。
