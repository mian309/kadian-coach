# Docker Compose 部署与验收（2026-12-05）

## 实际验证范围

在 GitHub 托管 `ubuntu-latest` x86_64 运行器执行真实 Docker 多阶段构建与 Compose 联调，没有替换数据库、队列或 OCR 模型。环境为 Node 22 构建前端、Python 3.12 运行后端；本次服务日志记录 PostgreSQL 17.12、Redis 7.4.12。Python 安装沿用仓库的 requirements 约束。镜像标签仍可能随上游更新，后续变更由 CI 重新验收。

- [首次完整构建与冷启动](https://github.com/mian309/kadian-coach/actions/runs/47484650880)：提交 `926ed4d`，通过。
- [特殊字符密码、模型准备与 Redis 故障恢复](https://github.com/mian309/kadian-coach/actions/runs/47485012685)：提交 `b8311ee`，通过。
- [最终复验，含中文目录下的新人配置](https://github.com/mian309/kadian-coach/actions/runs/47485331730)：提交 `ca23c5b`，完整构建与全部联调再次通过。
- 完整后端回归：**799 passed**，包含 4 项数据库配置回归；本地日志 `output/compose-backend-tests.log`。

每次工作流使用唯一的 `kadian-ci-运行编号-尝试次数` 项目名和随机临时密码。联调后仅删除该测试项目的容器与数据卷，未改动线上服务或线上数据。

| 检查 | 实际验证方式 |
| --- | --- |
| 完整镜像构建 | 前端 npm ci/build，后端基础与 OCR 依赖安装，pip check |
| 新建环境 | PostgreSQL、Redis 健康检查通过后启动 API/worker |
| PostgreSQL | HTTP 创建账号与学习记录，psql 直接查询记录，隔离另一账号的访问 |
| 密码 | 使用含 `:@/#%+` 的随机密码完成实际连接；单元测试额外覆盖问号及空格 |
| OCR 模型与权限 | 镜像的非 root 用户在空模型卷完成模型准备；文字及公式任务由真实 worker 执行 |
| 队列持久化 | 停止 worker，提交任务并确认 Redis 队列非空；重启 Redis 后由 worker 消费 |
| 容器重建 | down 后 up，保留账号令牌、学习记录、识别结果、上传图片；原图片再次识别成功 |
| Redis 暂时不可用 | 停止 worker/Redis，OCR 提交在 20 秒内返回 failed，学习记录仍可访问；重新 up 后新 OCR 成功 |
| 删除账号 | 原令牌失效，PostgreSQL 的 users/tokens/uploads/learning_sessions/jobs 测试记录清零 |

证据在每次 Actions 页的 `compose-evidence` 附件中：`compose-check.log` 为断言结果，`compose-services.log` 为服务日志，`compose-status.log` 为容器状态。附件受 GitHub 保留期限限制，完整构建输出可查看对应任务日志。

## 修复内容

1. Compose 原先直接拼接 `DATABASE_URL`，密码含 `@`、`/` 等字符时可能解析成错误的主机或路径。现在传递独立 PostgreSQL 配置，由 SQLAlchemy URL 构造器统一编码；保留显式 `DATABASE_URL` 的优先级及本地 SQLite 默认行为。
2. `.env.example` 明确 `COMPOSE_PROJECT_NAME=kadian-coach`，避免使用“卡点教练”等中文目录名推导项目名。已有部署应保留原项目名，多个实例应各自使用不同项目名及端口。[项目名规则](https://docs.docker.com/compose/how-tos/project-name/)
3. 新增真正执行构建、队列与模型的 CI；Docker、依赖、前端、Compose 配置及检查脚本变更均触发，支持手动运行。README 补齐首次模型准备、环境变量、检查及数据保留步骤。

## 部署与日常操作

首次部署按 [README](../README.md#docker-compose) 逐行执行。Compose 配置仅暴露 API 的 8765 端口，数据库与 Redis 不发布宿主机端口。8765 当前绑定宿主机所有接口，部署在局域网时应由防火墙控制访问。公开互联网部署继续使用 HTTPS 反向代理与备份策略。

模型准备命令在一次性 worker 容器里执行，结果保存到与正式 worker 共用的命名卷；容器退出不会丢失模型。无需以 root 身份手动修改宿主机 site-packages。模型下载失败时，先解决出网/下载错误，再重跑同一命令；准备成功后再启动并实际识别图片。

```text
# 查看服务与最近日志（不要把含个人信息的原始日志公开上传）
docker compose ps -a
docker compose logs --tail 100 api worker db redis
# 验证数据库和 Redis 的基础连接
docker compose exec db pg_isready -U coach -d coach
docker compose exec redis redis-cli PING
# 停止；随后再次启动同一项目
docker compose stop
docker compose up -d --wait --wait-timeout 180
# 更新源码后重建应用镜像并应用配置；沿用同一项目名和数据卷
docker compose build
docker compose up -d --wait --wait-timeout 180
```

`up --wait` 只覆盖配置的健康检查或运行状态，worker 没有独立业务健康检查；实际 OCR 完成才证明它能够消费任务。[Compose 启动顺序说明](https://docs.docker.com/compose/how-tos/startup-order/)

### 数据与密码

命名卷 `postgres` 保存数据库，`redis` 保存队列 AOF，`private` 保存上传文件，`text_models`/`formula_models` 保存模型缓存。实际卷名包含项目名前缀。`down` 保留它们，`down -v` 会删除它们；测试工作流的清理命令不能照搬到真实部署。命名卷持久化不等于离线备份。

已有 PostgreSQL 数据卷初始化后，修改 `.env` 的 `POSTGRES_PASSWORD` 不会自动修改数据库角色密码，见 [官方镜像的初始化说明](https://hub.docker.com/_/postgres)。需要维护时先备份，在旧服务可用时用 `docker compose exec db psql -U coach -d coach` 进入数据库，执行交互式 `\password coach` 修改角色密码，再同步 `.env` 并重新 `up`；不要把明文密码写在 shell 命令历史中，不要为了恢复连接删除数据卷。期间应用连接可能中断，应安排维护窗口。

如果更新后出现空账号/空数据，先检查 `docker compose ls` 和 `docker volume ls`，确认没有改变 `COMPOSE_PROJECT_NAME`。不要在未确认旧卷归属时清理数据。已有本地 SQLite 数据不会因为启动 Compose 自动迁入 PostgreSQL。

### 故障定位

- `project name must not be empty`：检查 `.env` 是否在 Compose 文件旁，以及项目名是否为合法英文名称。
- `POSTGRES_PASSWORD` 缺失：设置 `.env`；同名 shell 环境变量优先于文件。含 `$` 的值按 Compose dotenv 语法使用单引号。需要检查配置时用 `config --quiet`，普通 `config` 会输出展开后的密码。
- 数据库认证失败：检查密码是否误作 URL 编码、是否只改了 `.env` 而未改旧数据库密码、是否用了错误项目的数据卷。
- `8765` 占用：先停止占用该端口的本项目本地启动实例，或为 Compose 明确设置另一个宿主端口；不要同时启动两套服务争用端口。
- OCR 长时间 queued：查看 worker 是否在运行及其日志，确认 Redis 可连接；执行 `up` 恢复服务后再尝试新任务。
- OCR failed：查看失败信息和 worker 日志；下载不通时先完成模型准备。Redis 停止期间提交失败的任务不会因为恢复连接自动重试，需要重新提交识别。
- Redis 日志出现 `Memory overcommit must be enabled`：本次托管运行器也记录此警告，基础读写和 AOF 重启测试通过，但未覆盖低内存下的后台保存。长期 Linux 部署由主机管理员核查 `vm.overcommit_memory`，按 [Redis 官方管理指南](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) 配置为 1 并评估内存余量；这是宿主机内核设置，项目没有自动修改共享主机。

## 验证边界

当前证据覆盖 Linux x86_64 GitHub 托管运行器；未在本机 Docker Desktop、ARM 或低内存线上服务器执行容器验收。未测试 Ollama 语义增强（CI 显式关闭），未做并发压测、内存上限测量或生产崩溃恢复演练；Redis 测试是正常停止/重启，不是断电测试。

合成测试图片为清晰印刷体 `det(A) = 2 * 4 - 3 * 1`。文字 OCR 返回同一表达式，公式 OCR 返回 `\operatorname{Qet}(\mathbb{A})=2\ast4-3\ast1`，其中存在字符误识别。联调断言验证“真实模型执行并返回非空结果”，不宣称手写准确率或公式识别准确率达标，用户仍需校对识别内容。

`scripts/check_compose.py` 会启停整套服务并创建/删除测试账号，只允许 `kadian-ci-` 前缀的隔离项目；不要连接真实数据部署。完整复现优先使用仓库 Actions 的手动运行入口，宿主 Python 依赖和测试字体由该 Linux 工作流提供。
