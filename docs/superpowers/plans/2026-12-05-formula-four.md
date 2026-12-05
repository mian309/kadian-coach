# 最后四张公式样例修复计划

> **For agentic workers:** Use superpowers:executing-plans to implement these tasks with tests before fixes.

**Goal:** 修复 O/0、极小下标以及分数外层分组问题，原有正确结果不退步。

**Architecture:** 旧结构通道优先，新增补救只在旧通道拒绝后尝试。所有字形来自用户原图，不引入答案模板。LaTeX 仅规范受限语法中完整分数的冗余外组，保留命令参数、上下标及未知命令的作用域。

**Tech Stack:** 现有锁定 RapidOCR / RapidLaTeXOCR、Pillow、OpenCV、pytest、Playwright、GitHub Actions Docker Compose。

**Spec:** 本轮用户要求：四张修复、更多反例、既有成功零退步、仔细验证。

## 约束和审查重点

- 不降低现有置信门槛，不按矩阵位置猜 O，不全局替换 O/0 或 I/1。
- 对照 5866196 冻结代码，保留所有旧图像与期望的摘要。
- 格式等价单独统计；旧模型输出也用新规则重新评估，不能把宽松评分算作识别提升。
- 纯数字、没有可信 I/1 参照、浅笔画、缺失或多位下标、未知 LaTeX 命令均需反例。
- 合成印刷测试不能声称代表手写或真实课堂准确率；继续要求用户核对。

## 执行

- [x] 先测后改：原图微小数字读取（formula_polynomial.py / 新 formula_evidence.py），增加不一致、低置信、额外笔画、非数字测试。
- [x] 先测后改：同图 O/I 和 0/1 上下文读取，仅当相同来源的两种大小均支持，且完整矩阵逐格、逐行证据成立时重建。
- [x] 先测后改：受限 LaTeX 分组规范（formula_notation.py）；格式回归和公平基线比较（evaluate_formula_ocr.py）。
- [x] 扩充固定图片与新旧代码同图实测，保留旧图摘要和拒绝重建控制。214 图、173 必过、15 拒绝重建对照；旧版同口径 168，全量无退步。
- [x] 独立代码审查、全量后端 1013 项、前端 33 项测试与构建、24 类真实浏览器上传。审查发现第三个小零可绕过旧高度检查，先红后绿修复为逐对核对。
- [x] 功能提交 978fcee 推送并通过 Linux Docker/Compose（Actions 47533021240）。Windows/Linux 同为 173/214，24 类队列任务和全部服务生命周期检查通过。报告保留 41 张未完整匹配（含 15 拒绝重建对照），不声称真实课堂准确率。
