# 手机拍照、手写与可选的公式识别

## 给学习者

在「开始一次练习」或模拟卷的计算题、证明题中打开拍照或手写。先选择识别方式，再拍照、从相册选图或在画布上写。多行推导优先选文字，单个公式、矩阵或整组方程选公式。一次拍清一题，保留完整括号和分数线。超过 1600 万像素或 10 MiB 的常见大图会尝试在浏览器中缩小。极大图片、无效图片或浏览器内存不足时，请先裁剪。

- 用手指在原稿上拖出矩形，再点「重新识别选区」。切换模式本身不发新请求。轻点或第二根手指触碰不会清除原选区。「使用整图」清除选区。
- 「继续手写」能在本次作答中取回笔迹。修改过识别文字后，重新识别、返回画布或丢弃原稿前会提示。手写笔迹和待核对的预览在刷新后不会恢复。
- 练习里要核对识别内容，特别是分数、负号、上下标、矩阵行列和容易混淆的字母。模拟卷要点「确认并追加」，计算结果仍需写入相应的得分格。识别和评分分开，OCR 不会根据标准答案更改笔迹。
- 图片由学习服务器处理，按本站 30 天策略清理。公式识别不请求云端 AI。选用 AI 讲解是另一次独立操作。

## 小内存 Linux 部署

此可选配置适用于仓库现有的 Ubuntu 24.04 x86_64、Python 3.12、单进程 systemd 部署。原有本地安装及 Compose 的进程内模型路径保持不变。若使用其他系统、CPU 架构或 Python 版本，应先独立验证依赖、模型及资源峰值。不要把公式依赖直接安装进正在使用的服务环境。

主程序仅将完成 EXIF 旋转、裁剪和缩放的 RGB 像素送到本机 Unix 套接字。最长边 1440 像素，原稿文件不受影响。单个 worker 每次只接一个任务，完成即退出，不常驻模型。主服务仍用单线程 OCR 队列。服务只允许本机连接，未开放新端口。隔离进程使用动态账户，不读取数据目录和云端配置，不访问网络。

启动前及加载模型前检查 /proc/meminfo。可用内存不足 704 MiB 时返回忙碌提示，保留文字识别和手动输入。公式进程内存上限 432 MiB，CPU 上限为单个核心的 45%，低优先级，65 秒超时。以上限制不会预留内存，同机程序在识别时仍可能增大占用。请持续监测可用内存和各服务的 memory.events。若主服务扩大或有新的同机业务，请重新评估或停用公式识别。

### 准备与验收

先把待部署版本放入独立目录。在该版本的根目录操作，提前确认现有 /opt/kadian/venv 中的文字 OCR 可用并且 RapidOCR 本地模型已准备好。另建一个私有暂存目录作为 STAGE。可在兼容的 Linux 环境用以下命令下载后离线传入，下载阶段和运行阶段分开。

```bash
: "${STAGE:?请先设置独立暂存目录 STAGE}"
mkdir -p "$STAGE/models"
/opt/kadian/venv/bin/python -m pip download --no-deps --only-binary=:all: --require-hashes \
  -r deploy/requirements-formula-linux.txt --dest "$STAGE"
while read -r hash name; do
  curl --fail --location --proto '=https' --proto-redir '=https' \
    "https://github.com/RapidAI/RapidLaTeXOCR/releases/download/v0.0.0/$name" -o "$STAGE/models/$name"
done < deploy/formula-models.sha256
bash deploy/prepare-formula.sh "$STAGE"
```

准备脚本需管理员权限，核验五个 wheel 和四个模型文件，拒绝覆盖现有运行目录。可从已校验的本地模型缓存拷贝同名文件。无需更改 /opt/kadian/venv 或云端配置。公式路径锁定 NumPy 1.26.4、OpenCV 4.11.0.86。线上文字服务使用 NumPy 2.x，直接加入旧公式库时会在图像尺寸预测中触发数组转标量异常。

在发布前备份当前应用及数据。确认没有排队或执行中的识别任务，按[服务器部署说明](server-deployment.md)完成新代码和前端的配套替换。以下步骤仅用于首次启用，先核实同名文件不存在。只启用 socket，避免常驻模型。若目录或账号变动，请先同步检查 unit 的路径与权限。

```bash
cd /opt/kadian/app
install -m 0644 deploy/kadian-formula.{service,socket} /etc/systemd/system/
install -d /etc/systemd/system/kadian.service.d
install -m 0644 deploy/60-formula.conf /etc/systemd/system/kadian.service.d/
systemctl daemon-reload
systemctl enable --now kadian-formula.socket
systemctl restart kadian.service
systemctl is-active kadian.service kadian-formula.socket
```

在保留完整仓库的验收机上执行 `python scripts/check_deployment.py https://你的地址/kadian --require-formula`。脚本会新建并清理临时访客，验证分数矩阵选区、手写错等式原样录入、普通文字识别和答卷流程。健康接口只表示套接字是否可见，需用实图验证模型能启动。空闲时 `kadian-formula.service` 应为 inactive，socket 应为 active。

### 停用与回退

若实图识别失败或影响同机余量，先停用套接字并将本次新增的 60-formula.conf 移出配置目录，保留其他配置。等现有任务结束后再单独重启主应用。下例专用于首次启用后的回退。

```bash
systemctl disable --now kadian-formula.socket
systemctl stop kadian-formula.service
mv /etc/systemd/system/kadian.service.d/60-formula.conf /opt/kadian/backups/60-formula-$(date +%s).conf
systemctl daemon-reload
systemctl restart kadian.service
```

重新检查文字识别及学习流程。此版本不新增数据库字段。完整应用回滚时按原发布流程恢复上一版本的程序、前端及版本标记，避免覆盖用户在部署后产生的记录。
