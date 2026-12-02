# 常见问题与核心术语速查

> 注意力四档完整规则见 [system/PROTOCOL.md](../system/PROTOCOL.md) §5.3，通用掌握等级（`M0`–`M6`）见 §6，这里只保留日常查阅高频术语与问答。

---

## 一、核心术语速查

| 术语 | 含义 |
|---|---|
| `untaught` / `unrecorded` | `untaught` 表示覆盖表新增条目尚未教过；`unrecorded` 表示从历史导入但未逐项核对，遇到时先查日志再改写 |
| `taught` / `verified` | `taught` 表示已讲过（含讲后应用或当场答对），尚未独立复测；`verified` 表示有隔场无提示或非同构独立证据，须附等级 `M0`–`M6` |
| `taught-not-verified` | 教师已在纠错中说出答案；该题不再计为独立通过，须稍后换非同构情境复测 |
| `invalid-contaminated` | 题面、代码注释或教师提前泄露了被测答案，或题图歧义导致无法判定；只记在日志 `attempt validity`，不晋级、不降级、不单独建 `repair` |
| **讲课 / 做题分场** | 讲课和作业会话开场不出题、不做复习；到期复习、已教未验点抽测和考前模拟单开做题会话（默认深档），一场只做一门课 |
| **前置串讲** | 讲新内容最前面用 3–5 条白话串一遍本节要用的旧知识（或先展示备课包生成的 `output/prep/<课>/prereq.html`），只展开学习者没印象的，不算证据也不入队 |
| **备课包** | 收尾面板勾选（至多 3 项）后，教师在托管档提前备好的讲解要点、分步动画、前置串讲页或换情境套题（存于 `output/prep/<课>/pack.md`），下一场核对停点后直接复用 |
| **`bridge` / `engineering-bridge`** | `bridge` 补“缺了就推不下去”的课程先修，补完回原节点；`engineering-bridge` 是可选能力轨道，借真实代码任务练定位、验证、查 diff 等工程习惯 |
| **`weave`** | 完成约 2–4 个强相关概念后的关系编织检查：先由学习者凭记忆连线并给理由，再对照覆盖文件的关系图 |
| **`observation`** | 观察真实操作中的自发习惯（如改前预测、改后看 diff），不占问答名额，必须具备真实载体并用 `plan --carrier <载体>` 筛查，不得提前点名提醒 |

---

## 二、高频问答

### Q1：支持哪些操作系统？Windows 可以用吗？

核心、同步、截止与校验脚本仅依赖 **Python 3.9+ 标准库**，在 **macOS** 与 **Linux** 上开箱即用。Windows 用户推荐使用 **WSL（Ubuntu 等）**，在 WSL 终端内克隆仓库、运行脚本并打开代理，可完整保留仓库中的 `CLAUDE.md` 和 `.agents/skills/*` 符号链接。

### Q2：想学的内容没有现成课程（例如自学某框架、读代码库或做项目），怎么用？

直接告诉代理你的最终目标、已有基础和可用时间。代理会按 `course-onboarding`「无官方课程：AI 自建大纲」检索并打开核实官方文档、规范、经典教材/论文或目标仓库（查不到的标 `gap/unverified`，不编造），先拟一份有序大纲草案交你审核；你确认后再写入 `COURSE.md`（标明 `Outline origin: ai-generated`）并展开首模块覆盖表，之后按同样的大纲与证据纪律推进。

### Q3：怎么调整默认教学习惯或开启收尾自动提交？

修改你的实例文件 `config/preferences.md`（不要改 `system/PROTOCOL.md` 或 `system/preferences.template.md`，否则合并上游更新时会冲突）：

- 按 `system/PROTOCOL.md` §5.2 条目名覆写：
  - `- 关闭：看懂后先手写路线`
  - `- 改写：先说有几处错 → 直接指到出错步骤，仍由我自己改`
- 在 `### 新增` 下写个人偏好。
- 收尾开关 `auto_commit_on_close` 默认 `false`；设为 `true` 后也只本地提交本场学习记录，**绝不自动 `git push`**，也不会混入未提交的规则或代码修改。

### Q4：不接学校平台能用吗？学校平台同步和 Office 转 PDF 实测到什么程度？

- **零 API 纯手动路径**：完全可用，且已全量离线单测。本地 PDF/讲义用 `scripts/materials.py add/want` 管理，作业截止用 `scripts/deadlines.py add/done/render --write` 存在可入私有 git 的 `config/deadlines.manual.json`；不配置截止时开场面板自动隐藏截止块。
- **高校平台同步（[ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md)）**：随仓附带标准 Canvas REST 参考适配器（`scripts/adapters/canvas_rest.py`）。需如实说明：该参考适配器除单元测试外，只在作者所在学校的一个 Canvas 实例上实测过（只读同步、单课下载、截止拉取），**其他学校未验证**；接入真实平台前请按 [ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md) 第六节在自己终端跑冒烟测试。
- **Office 转 PDF（`scripts/convert_materials.py`）**：`macos-office` 需本机安装 Microsoft Office；`libreoffice` 后端**目前仅通过模拟单测验证**，且导出含 SmartArt 的 PPTX 可能错位，使用后建议抽查关键页。

### Q5：因为考试周或工作暂停了几周，回来怎么恢复而不被逾期压垮？

按 `system/PROTOCOL.md` §9 使用 `paused` 状态冻结复习队列（保留停点、不计逾期、不降级）：

```bash
python3 scripts/learning_state.py course <course-id> --status paused
# 准备复课时查看冻结项，再改回 active 做一次重入诊断合并/重排
python3 scripts/learning_state.py resume --mode maintenance --course <course-id>
python3 scripts/learning_state.py course <course-id> --status active --focus
```

### Q6：这套系统和 Anki 冲突吗？

不冲突，定位互补：**Anki** 适合高频、短颗粒度的定义、公式与术语提取；**本系统** 负责长课程或项目的大纲防漏、因果推导、非同构变式迁移、真实代码/项目硬门控与跨会话证据。

### Q7：为什么不能手改 `MEMORY.md` / `state/*.json`，以及为什么测试通过不等于掌握？

- `MEMORY.md` 与 `state/details/<course>-status.md` 是生成视图，手改会被下次 `render --write` 覆盖并被 `check` 报错；`state/*.json` 须通过 `scripts/learning_state.py` 写命令在校验通过后原子写入。
- 本协议区分四层证据：**结构层**（`check` 通过）→ **环境层**（工具可跑）→ **工件层**（代码/测试跑通）→ **掌握层**（学习者脱离提示独立解释、完成非同构迁移并经间隔复测通过）。只有掌握层证据能触发晋级或门控通过。
