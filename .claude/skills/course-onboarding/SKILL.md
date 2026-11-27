---
name: course-onboarding
description: 接入新课程、展开或核对官方覆盖、审计来源变化、判定模块/课程完成时使用；普通教学轮次不加载。
---

# 课程接入与覆盖

## 新课程

教学前完成：分配稳定唯一的 course-id → 注册 `curriculum/registry.md` → 从 `curriculum/examples/<course-id>/` 复制随仓示例或用 `curriculum/templates/COURSE.md` 建契约 → 记录官方名称、来源/版本、材料位置与缺失项 → 固化有序大纲、目标、作业/项目节点、完成标准和门控 → 起点诊断 → 确定第一单元。

资料文件一律登记在 `curriculum/<course-id>/sources.json`：课程平台文件由平台同步流程登记，其余用 `python3 scripts/materials.py add` 归入 `materials/`；契约指定但手头没有的教材、习题集用 `materials.py want` 记为 `wanted`，契约的 Local materials 只写项目内路径。作业题号引用的教材（题源）与讲义节号不一致时，在契约里写明对照。

无可靠官方来源时可盘点材料或补先修，但推断顺序须标为推断，不能声称严格按官方大纲。更新/换学期先审计差异，保留旧版本和原学习轨迹。

## 覆盖审计

active 课程按契约维护 `course → module → lesson/reading → atomic concept → exercise/assessment → project`，模块标题清单不能证明完整覆盖。

- 每个条目有稳定 ID、`required / optional / unverified`、来源、核验日和版本；可得时记录官方项目/页面条目数量并逐项对账。课程有 progress 文件时，同时为每个新条目加 `untaught` 记录，覆盖表不写教学状态。
- 模块开始前展开全部官方视频、阅读、练习、测验和项目；从讲义/transcript/正文/目标提取原子概念，不凭标题猜测。
- optional 可不作完成门槛但不能漏列；来源不可访问或只有标题时标 `blocked / unverified` 并说明边界。
- required 必须全部教学并验收，模块才能完成。模块结束审计一次，课程结束从官方导航反向核对；页面变化保留旧版、先 diff 再决定补学。
- 报告实际已审计层级及未展开/不可访问项；未完成来源对账不声称“覆盖全部知识点”。

刷新 Algorithms 来源时，另读 [source-refresh](references/source-refresh.md)；其他课程无需加载。

## 完成判定

课程完成须同时满足：官方必修覆盖；核心单元达到契约等级；必做练习/项目验收；能解释关键取舍或推理链；综合迁移通过；延迟复测仍能独立完成。使用 [project-gate](../project-gate/SKILL.md) 验收，材料覆盖不能替代掌握。不承诺永不遗忘，报告已满足的可验证标准。
