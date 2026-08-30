---
name: review-queue
description: |
  选择、执行、生成或重排复习任务时加载。含 repair / retention / weave 三种复习类型、Review Queue 的结构化字段、生成与重排规则、全局调度与清积压模式、以及延期留痕规则。

  加载时机：会话启动后要挑选本次到期复习；一项复习执行完毕要更新结果和下一个 due；本次教学产生了答错、重支架、无提示通过或 weave 结果，需要创建复习项；学习者要求延期一项复习。

  外部服务故障、环境问题或课程来源 blocked 不进入复习队列。
---

# 复习协议

## 7. 复习协议

默认候选复习间隔为学习后的第 1、3、7、14、30 天，但必须根据表现调整：

- 无提示、迁移正确：延长间隔；
- 需要轻微提示：保持或略缩短；
- 概念混淆、无法迁移：回到针对性教学，并重新计算复习节点。

复习优先使用主动回忆、混合练习和新情境，不重复播放原讲解。

### 7.1 复习类型

每个复习任务必须明确属于以下一种，不能只写模糊的“以后复习”：

- `repair`：由答错、反复混淆、重度支架或先修缺口触发，目标是修复具体薄弱关系；
- `retention`：由核心概念或操作无提示通过触发，目标是验证间隔后仍能独立完成；
- `weave`：由 concept weave 或一组相关概念完成触发，目标是验证多个知识点之间的联系、总体作用和跨接口因果链。

外部服务不可用、环境故障或课程来源 blocked 不是学习者复习任务；它们继续进入项目门控或材料状态，不能伪装成 `repair`。

### 7.2 可执行 Review Queue

`MEMORY.md` 的 Review Queue 必须使用结构化表，每项至少包含：

`review_id / course / target / kind / trigger_evidence / last_evidence / due / priority / status / last_result / next_action`

- `priority` 使用 `high`、`normal`、`low`；同一课程先按 `overdue`、`due`、`scheduled` 排序，再按 priority 和 due date 排序；
- `status` 使用 `scheduled`、`due`、`overdue`、`rescheduled`、`blocked`、`completed`；
- 会话启动时必须按当前日期校准状态，不能让已过期的 `scheduled` 静默留在表中；
- `trigger_evidence` 必须指向具体日志、题目、学习者输出或测试，不从宽泛的掌握摘要凭空生成；`last_evidence` 记录最近一次证据的日期，详细结果和证据位置进入对应学习日志及 `last_result`；
- 复习完成后保留历史证据，更新当前行的 last result、due/status 和 next action，不删除旧日志。

### 7.3 生成与重排规则

1. 答错、重度支架或同一混淆再次出现：创建/更新 `repair`，默认 `high`，安排在下一次该课程学习会话或第 1 天；
2. 核心关系无提示通过：按重要性创建 `retention`，默认从第 3 天开始；高遗忘风险可从第 1 天开始；
3. concept weave 通过或模块阶段结束：创建 `weave`，默认第 3 天复测；
4. 无提示且非同构迁移正确：进入下一间隔档；
5. 需要轻提示：维持当前间隔或退回上一档；
6. 再次混淆或无法迁移：回到 `repair`，必要时降低当前掌握等级并打开 bridge；
7. 完成第 30 天或课程契约要求的延迟复测后，可标为 `completed`；核心概念仍可被后续项目重新激活。

### 7.4 会话预算与延期

- Review Queue 是全局的，不按 focus course 过滤。排序先按 `overdue`、`due`、`scheduled`，再按 priority 和 due date；
- 每次学习会话默认消费一项到期复习，目标约 3–5 分钟或一个核心关系/weave，以先到者为准；
- 存在逾期超过 7 天的 `high` 项时进入清积压模式：无论本次 focus 是哪门课都必须先执行，单次上限临时提高到 3 项或约 10 分钟（先到者为准）。执行另一门课程的复习不切换 session focus，也不推进那门课的新内容。积压清空后自动回到每次一项。理由：把复习绑在 focus course 上，会让非 focus 课程的逾期项在任何会话里都轮不到，这正是 2026-08-01 与 2026-08-13 两项逾期三周的直接原因；
- `repair` 优先于 `weave`，`weave` 优先于普通 `retention`；
- 学习者明确要求继续主线、存在真实 deadline 或当前任务有不可中断的上下文时，可以延期一次；必须把状态写成 `rescheduled`、记录原因和新 due，不得静默跳过；
- `high` 项不得连续延期两次。再次到期时先执行，或由学习者明确决定改变学习计划；
- 短复习不消耗 primary : secondary 的新内容配额；若复习暴露缺口并转为实质补学，则按该课程的实质学习单元记录。

