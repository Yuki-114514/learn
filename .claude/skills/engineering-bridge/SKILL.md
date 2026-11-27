---
name: engineering-bridge
description: 学习者在真实仓库读写代码、运行/解释构建测试、诊断或检查diff时，判断baseline、工程练习和防饿死调度；纯概念、课程地图及教师系统维护不触发。
---

# 工程能力桥接

`engineering-workflow` 是可选的独立能力轨道，不是外部课程官方内容，不占 primary/secondary 角色或新内容配额。普通 `bridge` 补“没有就无法继续”的先修；`engineering-bridge` 借真实课程任务练可复用的工程能力。

## 开始与调度

当前实例未启用 `engineering-workflow` 轨道，或轨道状态为 `paused` 时，不启动 bridge、不结算计数，真实代码任务照常协助（PROTOCOL §9）；以下各条只在轨道已启用且未暂停时执行。

1. 从 `MEMORY.md` 的生成摘要检查 baseline、当前工程目标和连续无证据计数，细节按需读 state 指针。baseline 为 pending 时，在提供路径答案、导航快捷键或新代码指导**之前**，完整读工程课程契约并执行其 baseline。
2. baseline 完成后，真实任务有自然载体就默认插入一个单目标短 bridge：定位符号、追调用、验证、诊断、diff、所有权或组件数据流等。仅在真实具备时以 `python3 scripts/learning_state.py plan --carrier <载体>` 取观察项。
3. 真实 deadline、不可中断调试或过高认知负担可跳过，记录 `skip_reason`。连续两次实质代码会话无有效工程证据，第三次必须做 bridge；确无自然载体则安排独立真实代码练习，不得静默跳过。明确继续课程的请求按复习/防饿死规则留痕延期，不记完成。
4. 每次实质代码会话只结算一次：有符合标准的工程输出则计数归零，否则加一。baseline 诊断只初始化目标/计数；教师代操作、安装可用不算掌握。纯概念、地图和教师维护系统不计数。

## 练习与观察

练习只训练一个动作或判断：说明目标、与课程任务的联系、返回点；完成最小动作/工件即回原官方节点，不变成工具百科，也不按题数/时长延长。

**观察自发动作时不提前声明被测动作**，目标说明也不能泄露它。练习可提醒预测/验证/diff，观察则只给真实任务；连“自己决定从哪个验证入口开始”也提示了验证动作，不能记作无提示。无真实 carrier 就等待，不改成暴露动作的问答。

环境可用、教师验证通过、学习者口述与独立导航/修改/验证分别判定；一个工件可支持多个已有 criterion，须逐项记录，不临时追加一串考试。同一输出支持课程与工程时，各自注明支持与不支持什么。

阶段晋级取决于契约要求的陌生代码独立工作闭环，不取决于 bridge 次数。

## 独立会话与日志

以下才需要独立工程会话：首次 baseline；编辑器阶段门控/陌生代码迁移；到期工程 repair/retention/weave；防饿死触发且课程无载体；需集中间隔练习；学习者明确要求。不设固定每周次数，启动/门控时完整读取已启用的 `curriculum/engineering-workflow/COURSE.md`（随仓模板见 [工程契约示例](../../../curriculum/examples/engineering-workflow/COURSE.md)）。

每次实质 bridge 记录：
`origin_course / origin_node / ability_target / task_trigger / learner_action / artifact_or_result / hint_level / evidence_supported / evidence_not_supported / return_point`。

证据与观察污染按 [learn-workspace](../learn-workspace/SKILL.md)，复习按 [review-queue](../review-queue/SKILL.md)，边界继续/收尾按 [session-close](../session-close/SKILL.md)。
