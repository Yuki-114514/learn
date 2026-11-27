# Obsidian Note Workflow

> 随仓示例工具轨道契约（模板拥有，只读参照）。启用时复制到 `curriculum/obsidian/` 再按本机路径配置。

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

- **不产生 §5.4 意义上的学习证据。**`notes/` 默认采用开卷随手写，不满足 §5.4 的「学习者脱离原文独立解释」。因此 `notes/` 的任何内容都不能触发掌握等级晋升，不能作为门控证据。
- **不进入全局 Review Queue。**本轨道永远不产生复习项，永远不消耗 §3 第 6 步的单场复习额度。代价是工具技能本身没有遗忘保护，只能靠高频真实使用维持。
- **不替代学习者的独立闭卷输出。**开卷记笔记属于整理与回看手段，独立提取与迁移仍由教学循环承担。
- 不设 M0–M6 掌握等级，不设 project gate。

## Capability checklist

八条全部勾掉即触发硬退出。验收一律为**真实任务验收**：在学习者自己的 `notes/` 或 `learning-log/` 上完成，不查文档、无逐键提示。

| ID | 能力 | 验收任务 | 证据边界 | 状态 |
|---|---|---|---|---|
| `ob.01` | vault 与文件模型 | 说出 vault 是什么、笔记在磁盘上是什么格式；在 Obsidian 之外（终端或编辑器）新建一个 `.md`，说明它为什么不需要导入就会出现在 vault 里 | 证明理解 vault 不是数据库；不证明会组织笔记 | `open` |
| `ob.02` | 排除与降噪 | 自行配置 Excluded files，把本地大型课程代码或资料目录排出视图（点开头的隐藏目录如 `.claude/` 默认不被 Obsidian 索引，无需额外排除）；说明排除后这些文件是否还在磁盘上、搜索还能不能命中 | 证明理解排除是视图层操作 | `open` |
| `ob.03` | 快速跳转 | 不用鼠标、不用文件树，用快速切换打开一门在学课程的 `learning-log/<course-id>/evidence.md` | 证明 quick switcher 的使用；不证明知道该找哪个文件 | `open` |
| `ob.04` | 双链三形态 | 在一篇笔记中写出 `[[文件]]`、`[[文件#标题]]`、`[[文件\|显示文字]]` 各一条，其中至少一条指向 `learning-log/` 某文件的**具体标题**，一条用别名；三条都能正确跳转 | 证明语法；不证明链接组织合理 | `open` |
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
- **触发**：由实例的 `config/preferences.md` 控制是否在课程会话收尾时提醒写笔记（默认关闭，何时写由学习者自行决定）。学习者告知新增笔记时，代理按本契约更新 `confirmed_note_count`；内容全部由学习者自己写，代理不提供要点清单。
- **vault 根目录**：整个学习仓库根目录 `<你的 learn 仓库根目录>`。这样笔记可以 `[[learning-log/...#小节]]` 并吃到反链，是 `ob.05` 成立的前提。
- **硬规则**：vault 覆盖整个仓库，因此在 Obsidian 中对 `learning-log/`、`state/` 与 `MEMORY.md` **只读、只链，绝不编辑**。学习证据与状态由 `session-close` 流程与 `scripts/learning_state.py` 写入，`MEMORY.md` 从 `state/` 生成；手改会造成漂移，且 §10 禁止改写历史学习记录。
- **版本控制**：`notes/` 进私有 git；`.obsidian/` 不进（含本地路径与工作区状态，不需要跨机器复现）。

## Session protocol

Obsidian 教学采用**专门的短会话**，不插进课程会话，时间不从课程配额里出。

短会话使用**简化启动**，是 `system/PROTOCOL.md` §3 启动协议的显式例外：

1. 读 `system/PROTOCOL.md` §2.1 模块路由表；
2. 读本文件（含能力清单当前勾选状态）；
3. **跳过** `MEMORY.md` 全文、焦点课程契约、覆盖文件；
4. **跳过** §3 第 6 步的 Review Queue 挑选——本轨道不消耗复习额度。

## Exit standard

八条能力全部 `done` 时：

1. 在 `learning-log/obsidian/` 记录最后一条验收证据；
2. `curriculum/registry.md` 中本课程状态改为 `archived`；
3. 在 `state/current.json` 中将本轨道记为 `archived`，重新生成 `MEMORY.md`；保留历史证据，不直接手改生成表。

退出后笔记继续写，但不再是一条学习线。

## Known gaps and uncertainties

- 工具技能不进 Review Queue，无遗忘保护，依赖高频真实使用维持。
- 未开启收尾提醒时，笔记累计完全取决于学习者习惯，满 20 篇解锁社区插件的门槛可能长期达不到。
- vault 覆盖整个仓库带来手改 `learning-log/`、`state/` 与 `MEMORY.md` 的风险，目前靠硬规则与 `learning_state.py check` 约束。

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-08-29 | 建立工具轨道架构：定位、非目标、八条能力清单、插件封锁、简化启动与硬退出 | 系统设计 |
| template | 修正 `ob.02`（Obsidian 默认不索引 `.claude/`），将 `state/` 纳入只读硬规则并对接 `state/current.json` 退出流程 | 实测修正与状态层同步 |
