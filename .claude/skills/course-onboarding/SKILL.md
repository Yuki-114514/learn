---
name: course-onboarding
description: 接入新课程、展开或核对官方覆盖、审计来源变化、判定模块/课程完成时使用；普通教学轮次不加载。
---

# 课程接入与覆盖

## 新课程

教学前完成：分配稳定唯一的 course-id → 注册 `curriculum/registry.md` → 从 `curriculum/examples/<course-id>/` 复制随仓示例或用 `curriculum/templates/COURSE.md` 建契约 → 记录官方名称、来源/版本、材料位置与缺失项 → 固化有序大纲、目标、作业/项目节点、完成标准和门控 → 起点诊断 → 确定第一单元。

资料文件一律登记在 `curriculum/<course-id>/sources.json`：课程平台文件由平台同步流程登记，其余用 `python3 scripts/materials.py add` 归入 `materials/`；契约指定但手头没有的教材、习题集用 `materials.py want` 记为 `wanted`，契约的 Local materials 只写项目内路径。作业题号引用的教材（题源）与讲义节号不一致时，在契约里写明对照。

无可靠官方来源时可盘点材料或补先修，但推断顺序须标为推断，不能声称严格按官方大纲。更新/换学期先审计差异，保留旧版本和原学习轨迹。

## 无官方课程：AI 自建大纲

自学专题、研读代码库或做项目且无现成官方课程时，由代理拟定大纲并经学习者确认后充当事实来源（PROTOCOL §5.1）：

1. **访谈目标**：先问清最终产出/理解深度、已有基础和可用时间，不提前开讲。
2. **核验来源**：检索官方文档、规范、经典教材/论文或目标仓库（README、目录、构建与测试入口）；只列实际打开核实过的链接、版本与核验日，查不到来源的标 `gap/unverified`，严禁编造链接、章节、API 或书目。
3. **草案与固化**：拟定带顺序、先修依赖、目标等级、可验收产出与来源的大纲草案（模块序号写 `m01`、`m02` 或“第 1 单元”，不要写 M1、M2，以免与掌握等级 M0–M5 混淆），交学习者审核（可增删、合并、调序）。确认后写入 `curriculum/<id>/COURSE.md`（标明 `Outline origin: ai-generated` 与确认日并记入 `Change Log`），照下方流程为第一个模块展开覆盖表（`coverage/index.md` 与首模块表；覆盖表第一列条目 ID 须采用带点的至少三段编号 `<课程前缀>.<模块>.<条目>`，前缀可以是课程 ID 或固定短名，如 `rust-async.m01.k01`、`cs144.c0.s00`，格式参照 `curriculum/examples/stanford-cs144/coverage/stanford-cs144.check0.md`，否则 `progress` 会解析为 0 条并由 `check` 给出提醒），再运行 `course-add <id> --role <role> --scaffold` 自动初始化逐项进度（已注册且配置好覆盖表或后续展开新模块时运行 `python3 scripts/learning_state.py progress-sync <id>`），最后做起点诊断确定首单元。
4. **项目类反推与衔接**：从目标仓库或作品反推能力清单（常见分层如：跑通构建与测试 → 追踪数据流与不变量 → 独立实现最小切片 → 完整交付与诊断，按项目调整）；关键里程碑写入 `Projects and Gates` 走 [project-gate](../project-gate/SKILL.md)，真实仓库读写在启用 `engineering-workflow` 时衔接 [engineering-bridge](../engineering-bridge/SKILL.md)。
5. **资料与变更**：备课找到的本地资料用 `materials.py add` 归档，缺书/规范用 `materials.py want` 登记，在线文档与仓库记在 `COURSE.md` 来源表。固化后与官方大纲同等约束，确需调整须说明理由、获学习者同意并记入 `Change Log`。

## 覆盖审计

active 课程按契约维护 `course → module → lesson/reading → atomic concept → exercise/assessment → project`，模块标题清单不能证明完整覆盖。

- 每个条目有稳定 ID（带点的至少三段编号 `<课程前缀>.<模块>.<条目>`，前缀可以是课程 ID 或固定短名，如 `rust-async.m01.k01`、`cs144.c0.s00`，格式参照 `curriculum/examples/stanford-cs144/coverage/stanford-cs144.check0.md`）、`required / optional / unverified`、来源、核验日和版本；可得时记录官方项目/页面条目数量并逐项对账。课程有 progress 文件时，同时为每个新条目加 `untaught` 记录，覆盖表不写教学状态。
- 模块开始前展开全部官方视频、阅读、练习、测验和项目；从讲义/transcript/正文/目标提取原子概念，不凭标题猜测。
- optional 可不作完成门槛但不能漏列；来源不可访问或只有标题时标 `blocked / unverified` 并说明边界。
- required 必须全部教学并验收，模块才能完成。模块结束审计一次，课程结束从官方导航反向核对；页面变化保留旧版、先 diff 再决定补学。
- 报告实际已审计层级及未展开/不可访问项；未完成来源对账不声称“覆盖全部知识点”。

## 完成判定

课程完成须同时满足：官方必修覆盖；核心单元达到契约等级；必做练习/项目验收；能解释关键取舍或推理链；综合迁移通过；延迟复测仍能独立完成。使用 [project-gate](../project-gate/SKILL.md) 验收，材料覆盖不能替代掌握。不承诺永不遗忘，报告已满足的可验证标准。
