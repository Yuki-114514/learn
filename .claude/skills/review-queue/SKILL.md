---
name: review-queue
description: 选择、执行、创建、重排或延期学习复习时使用。管理repair/retention/weave、会话预算和真实载体观察；环境或来源阻塞不作为学习复习。
---

# 复习调度与更新

只从本场课程的队列选取：别课到期项不在本场出现，保留原日期、不记延期，等该课下一场；各课到期数只在开场/收尾面板显示，要不要开一场某课的复习由学习者定。用主动回忆、新情境和混合练习验证；证据判定按 [learn-workspace](../learn-workspace/SKILL.md)。外部服务、环境、来源 blocked 进入门控/材料状态，不创建 repair。

## 开场与预算

开场按 PROTOCOL §3 第 6 步运行 `resume --mode new --course <本场课程>` 取得调度（不带 `--course` 会按 state 里留下的 focus 选课），它与 `plan` 是同一算法，不要两者各跑一次重复分配；再用 `review <review-id>` 只取选中条目及证据。真实任务已具备载体才加 `--carrier`，工具材料含旧答案时遵守提示污染规则。

- 优先兑现到期 `must_next_session` 承诺，再处理延期过的 high；普通排序为 overdue → due、priority、repair → weave → retention、first_due_on（未知用 due_on）、ID。由脚本计算，不用旧摘要/到期数量手排。
- 默认开场1个 criterion；本课到期 question 达3项时预算2个；本课 high 等待超过7天时最多3个。每条只做 `next_criterion_id`，不是一次完成全部 remaining_criteria。
- 上一场留下的开场题（session-close「开场题」）先做，占开场预算的 1 项；预算为 1 时只做开场题。题里放进的本课到期复习项按小问分别 `review-settle`，不再单独出题。
- 预算到即回主线；污染、答错或更新后重新 plan 不追加开场题，跨午夜/上下文恢复的同一会话不重开预算。会话中途切到另一门课也不重新分配：原课已选未做的不带进新课，保留原到期日、不记延期。必要的大 bridge 另记实质补学，不伪装短复习。
- 未选中项保留原日期，不批量顺延。检查净新增/完成与主线推进是否改善积压；可合并真实练习载体，不可为减少数量关闭未验证目标。
- 暂停课程的复习项由脚本冻结（plan 的 `counts.frozen`）：不选、不记延期、不改日期。复课按 PROTOCOL §9 先做一次重入诊断，用 `resume --course <课程>` 返回的 `frozen_review_ids` 取范围，按诊断证据合并或重排后才回到普通队列。
- `observation` 不占开场问答名额、不阻塞主线；有真实 carrier 才观察，不能伪造载体或提前提醒被测动作。无载体等待不算失败或延期。
- 预算约束教师安排，不给学习者答题倒计时。

## 生成与间隔

| 证据/情况 | 动作 |
|---|---|
| 答错、重支架、混淆重现、必要先修缺口 | 创建/更新 `repair`，默认 high，下一次该课会话或第1天 |
| 核心关系无提示通过 | 按重要性建 `retention`，默认第3天，高遗忘风险可第1天 |
| weave通过或阶段结束 | 建 `weave`，默认第3天，验证联系和总体作用 |
| 无提示非同构迁移正确 | 从1/3/7/14/30天候选档进入下一档 |
| 轻提示 | 保持或退回一档 |
| 再次混淆/不能迁移 | 回 repair，按新证据决定是否降级、开 bridge |
| 第30天或契约要求的延迟复测通过 | retention可 completed；核心关系可由后续项目重新激活 |

常档里讲后应用不单独建复习项，由下一场的开场题决定：没过的才建（见 session-close「开场题」）。每门课开放复习项上限 8（脚本常量 `REVIEW_CAP`）：到上限后新缺口用 `review-add --merge` 并入同章已有项，不新建；超出上限的现有项碰到时就近合并，不为凑数关闭未验证的目标。

已通过关系可由真实项目的无提示表现覆盖，记录情境差异后调整，不机械重做同题。逾期只表示待测，不支持降级。`taught-not-verified` 的关键先修挂入已有 criterion 或最近自然任务，避免每次讲解新增独立排期；父项已转交子项的目标不得双测。一个练习覆盖多 criterion 时分别判，只关闭有证据的部分。

## 延期与写入

学习者要求主线、真实 deadline 或不可中断上下文允许有据延期；保留 first_due_on，记原因、新 due_on、次数和历史。high 再到期自动优先，继续延期需学习者明确的新计划；must_next_session 是额外承诺，不能被普通排序覆盖或无依据添加。

唯一可写源为 `state/reviews.json`，`MEMORY.md` 是生成视图。只用 `review-add`、`review-settle`、`review-defer` 写入，它们按 [state/README.md](../../../state/README.md) 的周期重置与延期步骤改字段，未知历史保留 null；记录具体触发证据，不猜历史。结算写入 [session-close](../session-close/SKILL.md) 指定的会话日志。
