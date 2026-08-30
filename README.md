# learn

给自己搭的长期学习系统。

这个仓库放的不是笔记，是**制度**——一套让 AI coding agent（Claude Code / Codex）按规矩带我学习的运行协议：课程怎么接入、掌握程度凭什么判定、什么时候该复习、什么时候允许开始课程项目。

核心的一条：**用可核查的证据判断掌握程度**。每条记录都标明学习者是无提示独立产出，还是在重度支架下答出来的；「看完了」「讲过了」「感觉懂了」都不能单独触发晋级。

## 为什么要做成协议

一个人学一门长课，最容易出问题的不是听不懂，是自欺：讲解听着顺就以为会了，隔两周全忘，翻回去发现从没独立做出过一道题。让 agent 来教也一样——它天然倾向于把你哄高兴，你答不上来它就给答案，然后皆大欢喜地记一笔「已掌握」。

所以这套东西的重点全在约束上：

- **课程原貌不可篡改**：官方大纲的顺序不许擅自删改、合并、重排。缺先修就插一段标为 `bridge` 的补充，补完必须回到原节点。
- **答案一旦被 agent 说出口，这道题就作废**：记为 `taught-not-verified`，之后要用一道非同构的新题重测，不能把刚给过的答案换个说法再问一遍。
- **掌握等级可以降**：新证据暴露缺口就降级。降级是诊断，不是惩罚。
- **状态写在文件里**，不依赖模型记忆——跨会话、跨工具（Claude Code 和 Codex 读同一份制度）都接得上。

## 目录结构

```text
AGENTS.md                        # 系统制度：会话启动协议、五层学习系统、掌握等级、并行课程规则
CLAUDE.md                        # → AGENTS.md 的符号链接，两个工具读同一份，不维护两份副本
curriculum/
├── registry.md                  # 课程注册表：只负责发现课程，不复制大纲
├── <course-id>/COURSE.md        # 单门课程的课程契约：来源核验、有序大纲、验收标准
└── templates/COURSE.md          # 新课程模板
.claude/skills/<module>/SKILL.md # 按触发条件加载的协议模块
.agents/skills/                  # 同一批模块在 Codex 侧的入口（符号链接，同一份文件）
scripts/                         # 覆盖清单构建、门控证据校验等工具
```

**这个仓库里没有个人学习数据。** 进度索引（`MEMORY.md`）、逐次会话的证据日志（`learning-log/`）、以及课程本身的材料和代码都留在本地，不公开。所以 `curriculum/registry.md` 和各课程契约里写的本地材料路径（`algorithms/`、`cs144/`、`notes/`）在这个仓库里并不存在，制度和契约本身是完整的。

## 制度是怎么组织的

`AGENTS.md` 只保留每次会话都必须生效的条文，剩下的低频条文迁进 skill，按触发条件加载——这样单次会话不用把整套制度塞进上下文。路由表在 `AGENTS.md` §2.1，命中即为硬性加载要求：

| 触发条件 | 加载 |
|---|---|
| 接入新课程 / 对账官方条目 / 判定完成 | `course-onboarding` |
| 进入课程、模块或阶段 | `goal-map` |
| 判断要不要出图、出哪种图 | `visual-teaching` |
| 本次会话要读或改真实代码 | `engineering-bridge` |
| 执行项目门控或掌握硬验收 | `project-gate` |
| 挑选、执行或重排复习 | `review-queue` |
| 会话结束、证据落盘 | `session-close` |
| 任何可能改变掌握等级或写入学习状态的教学 | `learn-workspace` |
| 实际讲解课程内容 | `learn` |

`learn` 是通用的诊断式教学 skill（管怎么教）；`learn-workspace` 是这个仓库的证据纪律（管什么算数、什么时候可以晋级）。教学会话两个一起加载，前者不承担后者的职责。

## 掌握等级

所有课程共用一套等级。具体课程可以在自己的契约里提高验收要求，但不能降低等级含义。

| 等级 | 名称 | 最低证据 |
|---|---|---|
| M0 | 未评估 | 没有可靠证据 |
| M1 | 已接触 | 能识别主题和基本术语 |
| M2 | 能解释 | 能用自己的语言说明核心关系 |
| M3 | 能应用 | 能独立完成标准问题或步骤 |
| M4 | 能迁移 | 能处理未见过的变式并解释选择 |
| M5 | 能综合 | 能在项目、设计或综合任务中使用 |
| M6 | 延迟掌握 | 间隔复测后仍达到课程目标 |

晋级必须记录日期、任务、提示程度和证据位置。

## 硬门控

开始课程项目、判定模块完成、判定课程完成，走的是硬门控：把门控展开成明确的验收条目，一次问一条，**先判分再教学**，全部条目独立通过并另做一次整合迁移题，才能记 `pass`。判定要落成一份 JSON 记录，schema 和完整流程见 `.claude/skills/learn-workspace/references/gate-evidence.md`。

校验这份记录：

```bash
python3 scripts/validate_gate_evidence.py <record.json>   # 输出 verdict 和 blockers
python3 scripts/validate_gate_evidence.py --self-test
```

退出码：`0` 通过，`2` 需要重测，`1` 记录本身有问题。

## 课程

| Course ID | 课程 | 角色 / 状态 |
|---|---|---|
| `algorithms-princeton` | Princeton Algorithms, Part I & II | active |
| `stanford-cs144` | Stanford CS 144: Introduction to Computer Networking | active |
| `engineering-workflow` | 工程能力轨道（项目自定义，非官方课程） | independent，ready |
| `obsidian` | 笔记工作流（项目自定义工具轨道，非官方课程） | tooling，ready |

同一时刻最多一门 `primary` 加一门 `secondary`，独立轨道不占新内容配额。项目自定义的轨道在契约里明确标注了「非官方课程」，不会被当成 Stanford / Princeton 的东西。

## 接入一门新课程

1. 从 `curriculum/templates/COURSE.md` 复制出 `curriculum/<course-id>/COURSE.md`，ID 用稳定的短横线命名，之后改课名也不改 ID。
2. 按 `course-onboarding` 的最低标准填：核验官方名称与来源、记录版本/学期、固化有序大纲、建立可对账的覆盖清单、记录作业与项目节点、映射本地材料、给每个核心节点写验收方式、定义课程完成标准。
3. 在 `curriculum/registry.md` 登记，八条全部满足后才能从 `onboarding` 转 `ready`。

课程契约只存课程本身的稳定事实，不存个人进度。

## 脚本

| 脚本 | 作用 |
|---|---|
| `scripts/validate_gate_evidence.py` | 校验门控证据记录 |
| `scripts/build-algorithms-coverage.mjs` | 从抓取的官方材料生成 Algorithms 的覆盖清单和 `AUDIT.json` |
| `scripts/refresh-algorithms-coverage.sh` | 重抓 Coursera / Princeton 官方页面与讲义 PDF，重建覆盖清单并断言审计通过（需要 `pdftotext`） |
| `scripts/cs144-linux` | 在 Linux 虚拟机里跑 CS144 的构建与测试（需要 OrbStack） |

## 说明

- 这里不放受课程规则保护的作业解答，也不放平台密钥或个人身份信息。
- `.agents/skills/learn/SKILL.md` 是 Anthropic 的 `learn` skill，随仓库带一份是为了让 Codex 侧也能加载同一版本。
