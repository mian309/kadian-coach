# 补弱与迁移 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** 学生能够从历次检测发现需要补的内容，理解知识关联，并在计划中练合适的题。

**Architecture:** 原有数据只读聚合，任务 JSON 增加 exercise_id，公开自编知识扩展；无新增模型服务或数据库表。

**Tech Stack:** React 19、TypeScript、FastAPI、SQLAlchemy、SymPy。

**Spec:** docs/superpowers/specs/2026-12-03-remediation-design.md

## Global Constraints

- 17 条辨析、6 个案例；保留 72 道练习、68 道检测、旧数据和既有任务时间。
- 补弱数据仅来自本人已提交检测；同题以最近结果为准，不把阅读或原题记忆当独立掌握。
- 旧计划缺少 exercise_id 时回退旧固定题；新选题在重排中固定，独立任务跟随同题。
- 例题与辨析公开、原创建写；任意中文证明不自动认证。

## Review Focus

- 不同题同 ID 但内容更新，不能串改历史；相同时间排序要确定。
- 草稿不能泄漏题目答案到补弱列表；其他账号不得影响推荐。
- 完成其他题或看过答案不能完成指定计划任务。
- 旧版计划、预算、已完成日期和异步导航继续生效。
- 综合案例的具体数值与所述一般条件一致。

## Tasks

- [x] 1. 内容：新建 backend/coach/remediation_content.py、backend/tests/test_remediation_content.py。17 条 MISCONCEPTIONS 与 6 个 SYNTHESIS_CASES；独立 SymPy 计算与内容关系检查。
- [x] 2. 补弱：新建 remediation.py、test_remediation.py；先测试最新题目/内容摘要/顺序/草稿/证据时间，再实现；exam.dashboard 派生 remediation。
- [x] 3. 选题：新建 practice_selection.py、test_practice_selection.py；近期错误/样例/未练题/旧任务回退及绑定测试；修改 exam.save_plan/decorate。
- [x] 4. UI：RemediationDesk.tsx、SynthesisStudio.tsx、remediation.css，接入 ExamCenter/LearningLibrary/CourseLesson、API 类型；验证筛选与入口。
- [x] 5. 回归：全部后端/前端、真实浏览器新增流程与旧流程；独立审查修复。
- [x] 6. 发布：v1.10.0/code12；备份部署、服务器回归、APK、公开 GitHub 及源码包。

## Interfaces

MISCONCEPTIONS: dict[id, {claim,missing_condition,counterexample,correction,question,answer}]（全部字符串）。

SYNTHESIS_CASES: list[{id,chapter_id,title,summary,concept_ids:[3合法ID],minutes:int,context,given:LaTeX,steps:[{title,explanation,latex}]（4步）,transfer:{question,answer},exercise_ids:[2合法ID],sources:[{label,url}]}]。

build_remediation(attempts,sessions,variants) 返回可 JSON 序列化数据；只读且纯 Python，metadata 引用 course_catalog。

choose_practice(concept_id,sessions) -> {exercise_id,selection_reason}；不变更 sessions，get_exercise 校验与选题字段服务端管理。

## Execution Ledger

用户持续授权实施；采用现有干净工作区，按文件划分内容与代码职责。发布前必须完成整套验证。

本地后端 793 项、前端 33 项通过，生产构建通过；新增补弱专项和既有六章、期末、知识、布局、保存进度浏览器流程全部通过。内容专项 44 项验证 17 个反例、6 个案例及 30 条公式。独立只读审查另跑 63 项专项及内存计划回归，核对全部 17 个旧入口、选题冻结、异题证据隔离和预算。

审查发现并修复：正交变换条件不能写成必要条件；变式首答原按秒截断，同秒稍晚作答可能漏计。前者新增非正交但偶然相等的反例，后者仅对作答时间保存微秒，以检测前、同时、稍后三种 API 用例验证，不放宽时间比较。历史秒级记录无法恢复同秒先后，保守不计该边界证据。当前无遗留 P1/P2。

发布完成：应用及前端版本 `1bda5a6edd808890964acac98fdcb5b5f13e9092`；[公开 v1.10.0](https://github.com/mian309/kadian-coach/releases/tag/v1.10.0)。服务器 792 项通过、1 项 Node/KaTeX 开发依赖检查跳过；相同公式已在本地及公网浏览器通过。公网六组流程通过，测试账号均清理。112 个部署文件与发布版本逐一一致，SOURCE_REVISION/UI_REVISION 均已登记。备份 `/opt/kadian/backups/before-v1.10-20261203145702` 权限 700，kadian/yingxu 正常。

Android 1.10.0/code12 已校验 v2/v3 签名及 64 个网页资源。公开 APK 为 1,141,214 字节、SHA256 `7d857499bcb0061eea5c92456843d9001d9b206f351a1b4b261689adef9daabb`；源码包为 6,828,168 字节、SHA256 `2013af28241c0650af26e824bb0a039ce1ae155044c5c8bd29ecc05bd2467e08`。两个远端附件大小及摘要已核对；源码包未含私有数据或密钥。本次收尾提交只记录验收结果，发布与部署继续对应上述应用提交。
