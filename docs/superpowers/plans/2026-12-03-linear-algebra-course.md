# 六章线性代数扩展 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 六章内容、题库、检测与学习计划形成可操作且数学准确的学习流程。

**Architecture:** 独立内容与数学核验模块接入现有 React/FastAPI；新增检测快照表兼容旧记录；保留固定题库与解释明确的调度。

**Tech Stack:** React 19、TypeScript、FastAPI、SQLAlchemy、SymPy、SQLite/PostgreSQL。

**Spec:** docs/course-expansion-design.md

## Global Constraints

- 六章、17 个知识点；新增 48 道练习、48 道 A/B 检测题。
- 旧题 ID、旧检测与数据保留；新增模型关闭，不上传用户作业到新服务。
- 用户输入只使用现有受限数学解析器，禁止 eval/sympify/parse_expr。
- 检测前不公开答案；教学实验、阅读确认不增加独立成绩。
- 持续执行；既有发布授权继续有效。沿用当前干净工作区，分文件并行，无需复制依赖和开发工具。

## Review Focus

- 非唯一解的等价答案应通过，零向量与不完整基应拒绝。
- 旧十题草稿应能继续提交，选新范围不应改变旧草稿。
- 多章节计划不能把一章检测当作全科完成，不能超过预算。
- 特征值重根不保证可对角化，非正定不等于不定。
- 晚到请求不得覆盖新页面；跨账号与删除不能留下私有检测快照。

## Tasks

- [x] 1. 创建章节目录 course_catalog.py，定义 17 个稳定 ID 和前置关系，验证无环和完整覆盖。
- [x] 2. 教学内容：course_content.py 与 test_course_content.py。每新专题两个完整例题、三个回忆题、四道 A/B 检测题；核对条件与独立数值计算。
- [x] 3. 数学题库：course_exercises.py 与 test_course_exercises.py。48 道练习与随机变式，先写边界测试，再实现精确核验及等价答案。
- [x] 4. 接入课程 API、旧引擎与提示；验证公开内容去除核验数据，原题全部继续通过。
- [x] 5. 检测快照与计划：新增 ExamPaper，按专题创建、保存、提交和取消草稿；按章节检测、前置顺序调度；旧数据、预算及并发测试。
- [x] 6. 前端章节导航、CourseLesson、三个实验、题库筛选；期末页面动态范围与题数，知识来源与回看前置入口。
- [x] 7. 全套测试、真实浏览器流程和独立审查；修复发现的数学及集成问题。
- [x] 8. 更新说明、版本、备份部署、服务器回归、APK 与源码校验、GitHub 发布。

## Execution Ledger

Ruling: 采用六章核心内容，不将扩展描述成适配所有学校的完整课程 — 校内教学范围不同 — 若需要特定教材，可继续在此目录扩展。

Ruling: 用新增 ExamPaper 表保存题目快照，不改旧表列 — 简化兼容与回滚，旧检测固定为原十题 — 新表按原检测外键级联删除。

Evidence: 2026-12-03 本地/服务器后端各 730 passed，前端 30 passed，构建、APK 签名与 64 文件一致性通过。新课程与旧功能真实浏览器本地/公网通过；独立审查发现的公式转义已修复并复核。发布备份见 server-deployment.md，GitHub v1.9.0 与源码包均已公开发布，附件摘要与本地一致。

Delivery: [v1.9.0](https://github.com/mian309/kadian-coach/releases/tag/v1.9.0) 对应代码提交 `67c305bcf5b320b0915805b5a8065d8a5b92d90b`，与服务器 SOURCE_REVISION / UI_REVISION 一致。本条验收状态在公开发布后单独更新，不改变该版本应用代码或附件。
