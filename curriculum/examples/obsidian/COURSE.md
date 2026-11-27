# Obsidian Note Workflow

## Identity and authority boundary

- Course ID: `obsidian`
- Source type: project-designed tooling track
- Official provider / institution: none
- Version: initial architecture, 2026-08-29
- Contract state: ready
- Scheduling role: `tooling`; 独立轨道，不占用 `primary` / `secondary`，不参与新内容配额
- Local materials: Obsidian 官方文档 + 学习者自己的 `notes/` 与 `learning-log/`

这不是任何官方 Obsidian 课程。能力顺序与验收标准都是本项目的设计决策，必须保持这一标注。官方文档可以作为单条能力的支撑材料，但不会把本轨道变成外部正式课程。

## Purpose

两件事，都成立：

1. 掌握 Obsidian 这个工具本身；
2. 给 `learning-log/` 一个学习者真的会回看的载体。

## Non-purpose

本轨道**不做**以下事情，任何会话都不得反过来声称它做了：

- **不产生 §5.4 意义上的学习证据。**`notes/` 采用开卷随手写（学习者 2026-08-29 决定，代理反对过一次，学习者重申），不满足 §5.4 的「学习者脱离原文独立解释」。因此 `notes/` 的任何内容都不能触发掌握等级晋升，不能作为门控证据。
- **不进入全局 Review Queue。**本轨道永远不产生复习项，永远不消耗 §3 第 6 步的单场复习额度。代价是工具技能本身没有遗忘保护，只能靠高频真实使用维持。
- **不解决「缺学习者自己的输出」。**该问题在 2026-08-29 被识别为学习者的首要诉求，但开卷写不构成输出。它已挂起，解法属于教学循环的修改，与本轨道无关。
- 不设 M0–M6 掌握等级，不设 project gate。

## Capability checklist

八条全部勾掉即触发硬退出。验收一律为**真实任务验收**：在学习者自己的 `notes/` 或 `learning-log/` 上完成，不查文档、无逐键提示。

| ID | 能力 | 验收任务 | 证据边界 | 状态 |
|---|---|---|---|---|
| `ob.01` | vault 与文件模型 | 说出 vault 是什么、笔记在磁盘上是什么格式；在 Obsidian 之外（终端或 VS Code）新建一个 `.md`，说明它为什么不需要导入就会出现在 vault 里 | 证明理解 vault 不是数据库；不证明会组织笔记 | `open` |
| `ob.02` | 排除与降噪 | 自行配置 Excluded files，把 `algorithms/`、`cs144/`、`.claude/` 排出视图；说明排除后这些文件是否还在磁盘上、搜索还能不能命中 | 证明理解排除是视图层操作 | `open` |
| `ob.03` | 快速跳转 | 不用鼠标、不用文件树，打开 `learning-log/stanford-cs144/evidence.md` | 证明 quick switcher 的使用；不证明知道该找哪个文件 | `open` |
| `ob.04` | 双链三形态 | 在一篇笔记中写出 `[[文件]]`、`[[文件#标题]]`、`[[文件\|显示文字]]` 各一条，其中至少一条指向 `learning-log/` 某文件的**具体标题**，一条用中文别名；三条都能正确跳转 | 证明语法；不证明链接组织合理 | `open` |
| `ob.05` | 反链面板 | 打开 `learning-log/` 中某条被引用过的证据文件，**只靠反链面板**说出哪几篇笔记引用了它，不使用搜索 | 本轨道「让日志被回看」目标的核心验收点 | `open` |
| `ob.06` | 搜索操作符 | 用一条组合查询找出 `notes/` 下提到某概念但**没有**链接到对应日志的笔记（`path:` + 关键词 + `-` 排除） | 证明操作符组合；不证明会用它做定期维护 | `open` |
| `ob.07` | 模板 | 自建「一场一篇」模板并用它生成一篇新笔记；说明模板里哪些是固定骨架、哪些必须每次手写 | 证明 Templates 核心插件的使用 | `open` |
| `ob.08` | Graph view / Local graph | 打开某篇笔记的 local graph，说出它显示了什么，**以及在当前笔记规模下它没有告诉你任何新东西的理由** | **信息价值低**，纯为覆盖工具的标志性功能。勾掉它不代表本轨道产生了任何回看收益。排在最后，不得插队 | `open` |

状态取值：`open` / `done`。勾选必须同时记录日期与验收所用的具体文件或查询，写入 `learning-log/obsidian/`。

## Anti-scope lockdown

Obsidian 最大的失败模式不是学不会，是把搭系统本身变成爱好。

- **社区插件（Community plugins）与第三方主题：封锁，直到 `notes/` 满 20 篇。**
- **核心插件（Core plugins）不在封锁范围内**，可按能力清单需要启用（`ob.07` 需要 Templates，`ob.08` 需要 Graph view）。
- 20 篇达成后解锁**只解除封锁**，不自动新增能力条目。想学某个具体插件，必须单独新增一条带真实任务验收的条目。

## Note protocol

- **粒度**：一场学习会话一篇。系统设计会话、环境配置会话、纯 Obsidian 教学短会话不计入。
- **写法**：开卷随手写。不要求闭卷，不要求完整，不要求质量。见 Non-purpose 第一条的后果说明。
- **触发**：`session-close` 时代理提醒，提醒只包含建议文件名 + 本场 `learning-log` 条目的 `[[链接]]` + 一句本场主题。内容全部由学习者自己写，代理不提供要点清单。
- **vault 根目录**：整个仓库 `/Users/yuki/Projects/learn`。这样笔记可以 `[[learning-log/...#小节]]` 并吃到反链，是 `ob.05` 成立的前提。
- **硬规则**：vault 覆盖整个仓库，因此代理与学习者在 Obsidian 中对 `learning-log/` 与 `MEMORY.md` **只读、只链，绝不编辑**。这两处由 `session-close` 流程写入，手改会造成状态漂移，且 §10 禁止改写历史学习记录。
- **版本控制**：`notes/` 进 git；`.obsidian/` 不进（含本地路径与工作区状态，本轨道不需要跨机器复现）。

## Session protocol

Obsidian 教学采用**专门的短会话**，不插进课程会话，时间不从课程配额里出。

短会话使用**简化启动**，是 §3 启动协议的显式例外：

1. 读 `AGENTS.md` §2.1 模块路由表；
2. 读本文件（含能力清单当前勾选状态）；
3. **跳过** `MEMORY.md` 全文、焦点课程契约、覆盖文件；
4. **跳过** §3 第 6 步的 Review Queue 挑选——本轨道不消耗复习额度。

## Exit standard

八条能力全部 `done` 时：

1. 在 `learning-log/obsidian/` 记录最后一条验收证据；
2. `curriculum/registry.md` 中本课程状态改为 `archived`；
3. `MEMORY.md` Course Dashboard 中删除本行。

退出后笔记继续写，但不再是一条学习线。

## Known gaps and uncertainties

- 工具技能不进 Review Queue，无遗忘保护。参考先例：`webget` 2026-08-14 实现，2026-08-28 学习者自述「基本忘了之前自己写的东西」。本轨道赌的是高频真实使用能替代复习，这是**未经检验的假设**。
- 「一场一篇」的写作习惯完全依赖 `session-close` 提醒。提醒环节一旦失效，本轨道没有第二道保险。
- vault 覆盖整个仓库带来手改 `learning-log/` 与 `MEMORY.md` 的风险，目前只靠上面的硬规则约束，没有技术性防护。

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-08-29 | 建立本轨道。定位、非目标、八条能力清单、零插件封锁、笔记协议、简化启动与硬退出均由 2026-08-29 的设计会话逐题确认 | 本次会话；`AGENTS.md` §9 同日新增 `tooling` 独立轨道条款 |
