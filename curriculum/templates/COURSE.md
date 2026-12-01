# <Course Name>

## Identity

- Course ID: `<course-id>`
- Official title:
- Provider / institution:
- Instructor / authors:
- Version / term:
- Scheduling role: `<role>`
- Outline origin: official
- Contract state: <status>
- Local materials: `materials/<course-id>/`

## Official Sources

无官方课程采用 AI 生成大纲时，将 `Outline origin` 改为 `ai-generated`（附确认日期），并在下表列出实际打开核验过的官方文档、规范、教材/论文或目标仓库链接。

| Source | URL or local path | What it proves | Verified on |
|---|---|---|---|

## Scope and Learning Outcomes

完成课程后，学习者应能够：

1.

## Prerequisites

| Prerequisite | Required level | Diagnostic |
|---|---|---|

## Ordered Official Outline

不得根据代码文件名自行补全这一部分。官方课程每项应能追溯到官方来源；AI 生成大纲每项写明可验收产出并追溯到已核验来源，找不到来源的标为 `gap/unverified`。

| Unit ID | Official unit | Type | Prerequisites | Required mastery | Source |
|---|---|---|---|---|---|

Type 可使用 `lecture`、`reading`、`exercise`、`assignment`、`project`、`exam` 或 `bridge`。

## Goal Map and Concept Weaves

- North star:
- Current module role:
- Upstream capabilities or artifacts:
- Downstream capabilities, modules, or projects:
- Entry point（首个教学节点；个人当前位置只在 state）:

每个 required 原子概念必须在对应模块覆盖文件中建立最小关系记录：

| Concept ID | Depends on | Enables | Supports goal | Project role |
|---|---|---|---|---|

模块内相关概念必须组织成可验收的 concept weave：

| Weave ID | Overall capability | Required concepts | Trigger point | Transfer task | Required mastery | Evidence |
|---|---|---|---|---|---|---|

每个模块至少设置一个中途 weave 和一个结束 weave。关系若来自课程设计推断而非官方明示，必须显式标记，不得写成官方事实。

## Visual Plan

不设置图像生成次数配额。为阶段目标图、concept weave 和空间/动态关系预先记录最合适的视觉形式；实际教学仍可根据学习者障碍调整。

| Visual ID | Stage / module | Trigger | Visual target | Preferred type | Learner action | Evidence boundary |
|---|---|---|---|---|---|---|

`Preferred type` 使用 `deterministic`、`interactive` 或 `imagegen`。目标图和 weave 默认采用可核对的确定性图；空间类比或物理直觉可主动使用图像生成。`Evidence boundary` 必须说明该图能帮助观察什么，以及仅凭看图仍不能证明什么。

## Engineering Bridge Opportunities

这里只预登记由真实课程任务自然触发的跨项目工程能力练习，不为了填表强行插入。它们属于项目自定义教学关系，不得写成官方课程内容。

| Bridge ID | Source task / trigger | Engineering ability target | Learner action or artifact | Return point | Evidence boundary |
|---|---|---|---|---|---|

## Coverage Inventory

- Coverage file:
- Official module count:
- Official item counts:
- Last source reconciliation:
- Unavailable sources:

覆盖文件必须继续展开到 lesson、reading、atomic concept、exercise / assessment 和 project。未完成来源对账时，不得声称课程内容已经完整覆盖。

## Projects and Gates

| Project ID | Official position | Start gate | Completion evidence |
|---|---|---|---|

## Assessment and Completion Standard

- Required units:
- Required projects:
- Comprehensive transfer task:
- Delayed reassessment:

## Review Targets

这里只记录课程层面必须长期保持的核心 target 和课程特定间隔；个人 due date 与复习状态进入 `state/reviews.json`，详细结果进入 `learning-log`；`MEMORY.md` 只展示生成摘要。

| Target ID | Concepts / weaves | Review kind | Entry trigger | Course-specific interval override | Completion evidence |
|---|---|---|---|---|---|

## Known Gaps and Uncertainties

-

## Change Log

| Date | Change | Evidence |
|---|---|---|
