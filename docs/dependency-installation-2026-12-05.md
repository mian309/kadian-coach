# 依赖安装修复与验证（2026-12-05）

用户报告默认 requirements 解析至 FastAPI 0.165.1 后，TestClient 因 OpenTelemetry get_logger 签名不兼容导致 59 项失败；直接安装锁文件后通过。检查确认 setup.ps1、手动 requirements 安装和 Docker 构建都绕过了已有锁文件，OCR 二次安装也没有版本约束。

修复：基础与 OCR requirements 都内嵌 `-c requirements-lock.txt`。保留需求范围用于表达直接依赖，以已经测试的完整版本清单约束实际解析。setup 将选定依赖一次解析，随后执行 uv pip check/pip check，补充 ensurepip 失败处理；Docker 复制锁文件并检查依赖。纯文字安装不会因约束文件安装 OCR，README 也明确跳过模型准备脚本。

约束文件不触发未选择包的安装，见 [pip 官方说明](https://pip.pypa.io/en/stable/user_guide/#constraints-files) 与 [uv 官方说明](https://docs.astral.sh/uv/pip/compile/#adding-constraints)。阿里云安装原本使用独立服务器锁，本次保持该组合；本地与服务器的 NumPy/OCR 组合不同，不混装。

实际验证：

- 修复前独立环境解析为 FastAPI 0.165.1、OpenTelemetry 1.46.1，原 793 项全部通过；另尝试 0.165.1 + 1.45.3，8 项基础 API 测试通过。本次未复现用户报告的具体 get_logger 异常，不能据此确认其唯一触发版本组合。已确认默认安装会偏离经过验证的锁文件。
- 在 output/install-clean 复制必要源码后，从空虚拟环境执行 setup.ps1 -SkipOCR，安装和生产构建通过；原 793 项通过。接着执行默认 setup.ps1，OCR 依赖检查、模块导入及构建通过，加入新回归后 794 项通过。
- 独立 pip 新环境安装基础 requirements，pip check 通过，794 项后端测试通过；无 OCR 包。纯文字环境仍有 TestClient 的 httpx 弃用提示，不影响测试结果。
- 前端 33 项通过。完整 OCR 环境为 FastAPI 0.165.0、OpenTelemetry 1.45.3、RapidOCR 3.10.0、公式 OCR 0.0.9、NumPy 1.26.4。
- 新增依赖漂移回归比较本地/服务器共同锁定且已安装的包；对 FastAPI 0.165.1 实际失败，重新安装 requirements 后自动降至 0.165.0，测试通过。
- 提供 docs/ci-clean-installation.yml 配置模板，覆盖 Windows setup 的纯文字和默认 OCR 路径，以及 Linux pip。GitHub 拒绝工作流上传：现有 OAuth 登录缺少 workflow scope，因此未启用远程 CI；安装修复及测试照常同步，不将模板存在当作 CI 通过。

本次依赖专项检查当时只检查了 Dockerfile 的构建输入、相对约束路径和指令；随后用户完成 workflow 授权，已在 GitHub 托管运行器完成实际构建、模型准备和完整 Compose 联调，详见 [后续验收记录](compose-validation-2026-12-05.md)。Clean installation 配置仍为模板，Compose 工作流已启用。现有阿里云运行版本已固定依赖，无需因安装入口修复而重启服务。验收日志位于 output/install-clean-*.log、output/install-pip*.log、output/dependency-*.log。
