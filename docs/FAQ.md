# 常见问题与核心术语速查

---

## 一、核心术语速查

### 1. 通用掌握等级（M0–M6）

| 等级 | 名称 | 最低证据要求 |
|---|---|---|
| `M0` | 未评估 | 尚无可靠作答或工件证据 |
| `M1` | 已接触 | 能识别主题与基本术语 |
| `M2` | 能解释 | 脱离原文，用自己的话说明核心因果关系 |
| `M3` | 能应用 | 能独立完成标准问题或实现步骤 |
| `M4` | 能迁移 | 能处理未见过的情境/变式并解释取舍 |
| `M5` | 能综合 | 能在课程项目、系统设计或综合诊断中使用 |
| `M6` | 延迟掌握 | 间隔一段时间后冷启动复测仍达到目标 |

### 2. 逐项进度状态与证据标记

| 术语 | 含义 |
|---|---|
| `untaught` | 尚未教过（覆盖表新增条目的初始状态） |
| `unrecorded` | 从历史记录导入但尚未逐项核对，教学或复习遇到时先查日志再改写 |
| `taught` | 已教过（含讲后应用或当场答对），尚缺隔场无提示或非同构独立验证 |
| `verified` | 已有独立或间隔证据支持，必须同时填写具体等级（`M0`–`M6`） |
| `taught-not-verified` | 教师已在纠错中说出答案；该题不再计为独立通过，须稍后换非同构情境复测 |
| `invalid-contaminated` | 题面、代码注释或教师提前泄露了被测答案，或题图歧义导致无法判定；只记在日志的 `attempt validity`，不晋级、不降级、不单独建 `repair` |

### 3. 注意力四档（`system/PROTOCOL.md` §5.3）

| 档位 | 适用精力 | 做什么 | 能产出什么 |
|---|---|---|---|
| **轻**（`light`） | 低注意力 | 回放已学动画、事实类快问、预览下一段地图 | 答对照常记；答错不记失败、不建 `repair` |
| **常**（`standard`） | 中等注意力 | 开场做上一场开场题；首讲加讲后应用；作业自做、先报错误处数 | `taught` 记录与开场题冷测结果 |
| **深**（`deep`） | 高注意力 | 冷测、自己推导、限时模拟、迁移题 | 唯一能晋升 `verified` 与关闭复习项的档 |
| **托管**（`delegate`） | 不占注意力 | 教师独自准备：出模拟卷、整理资料、排版、备课包 | 一份待你查看的清单，不产生任何学习证据 |

### 4. 会话节奏与教学机制

| 术语 | 含义 |
|---|---|
| **开场题** | 收尾时为本课下一场预出的冷提取题（存于 `output/prep/<课>/opening.html`），替代传统同场出门测；下一场一开场先做，同时盖住上下文加载时间 |
| **备课包** | 收尾面板勾选（至多 3 项）后，教师在托管档提前准备的讲解要点、分步动画与平行例题（存于 `output/prep/<课>/pack.md`），下一场核对停点后直接复用 |
| **`bridge` / `engineering-bridge`** | `bridge` 补“缺了就推不下去”的课程先修，补完立即回原官方节点；`engineering-bridge` 是可选能力轨道，借真实课程代码任务练定位、验证、查 diff 等工程动作 |
| **`weave`** | 完成约 2–4 个强相关概念后的关系编织检查：先由学习者凭记忆连线并给理由，再对照覆盖文件的权威关系图 |
| **`observation`** | 观察真实操作中的自发习惯（如改前预测、改后看 diff），不占开场问答预算，必须有真实载体，不得提前点名提醒 |

---

## 二、高频问答

### Q1：支持哪些操作系统？Windows 可以用吗？

核心脚本（`scripts/learning_state.py`、`scripts/materials.py`、`scripts/validate_gate_evidence.py`、`scripts/check_public_safety.py`）仅依赖 **Python 3.9+ 标准库**，在 **macOS** 与 **Linux** 上开箱即用。

Windows 用户推荐使用 **WSL（Ubuntu 等）**，在 WSL 终端内克隆仓库、运行 Python 脚本并打开编码代理即可获得与 Linux 一致的体验（也能正确保留仓库中的 `CLAUDE.md` 和 `.agents/skills/*` 符号链接）。

### Q2：我想调整默认教学习惯或开启收尾自动提交，应该改哪里？

修改你的实例文件 `config/preferences.md`（不要改 `system/PROTOCOL.md` 或 `system/preferences.template.md`，否则合并上游更新时会冲突）：

- 按 `system/PROTOCOL.md` §5.2 的条目名写覆写：
  - `- 关闭：看懂后先手写路线`
  - `- 改写：先说有几处错 → 直接指到出错步骤，仍由我自己改`
- 在 `### 新增` 下写你自己的额外偏好。
- 收尾自动提交开关 `auto_commit_on_close` 默认 `false`；设为 `true` 后，收尾仅自动暂存本场学习记录文件并创建本地 commit，**绝不自动 `git push`**，也不会混入未提交的规则或代码修改。

### Q3：没有自动同步学校平台时，怎么使用作业截止视图？

作业截止视图与具体学校平台解耦：

- 如果你暂时不需要截止提醒，什么都不用做——缺少 `materials/deadlines.json` 时，`panel` 返回 `{"available": false, "configured": false}`，开场面板自动隐藏截止块，不会报错。
- 如果你想零 API 手动管理截止，用 `scripts/deadlines.py add <course-id> --name "..." --due "..."` 写入可入私有 git 的 `config/deadlines.manual.json`，再运行 `python3 scripts/deadlines.py render --write` 生成 `materials/deadlines.json` 与 `materials/DEADLINES.md`，`panel` 与 `resume` 会自动联动；完成后可用 `deadlines.py done` 勾销。
- 如果你想把本校学习平台（Canvas 或任意其他教务/LMS 平台）接到同一套同步流水线上，或给平台看不到的纸质作业打“已线下提交”标记（`deadlines.py mark-offline`），请参阅 [ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md)。

### Q4：因为考试周或工作暂停学习了几周，回来怎么恢复而不被逾期复习压垮？

按 `system/PROTOCOL.md` §9 使用 `paused` 状态而不是放任逾期：

```bash
# 暂停前冻结该课复习队列（保留停点、不计逾期、不降级）
python3 scripts/learning_state.py course <course-id> --status paused

# 准备复课时，先看冻结了哪些复习项
python3 scripts/learning_state.py resume --mode maintenance --course <course-id>

# 改回 active 后，与代理做一次重入诊断，按实际遗忘情况合并/重排，不机械逐项补做
python3 scripts/learning_state.py course <course-id> --status active --focus
```

### Q5：这套系统和 Anki 冲突吗？应该怎么分工？

不冲突，定位互补：

- **Anki** 擅长高频、短颗粒度的事实、公式、术语与语法记忆提取；
- **本系统** 负责长课程的官方大纲防漏、因果推导、非同构变式迁移、真实代码/项目硬门控以及跨会话可审计证据。

需要背诵的基础定义和常用变换可以继续放进 Anki，把理解、推导、编织与项目实战留在本系统。

### Q6：为什么不能直接手改 `MEMORY.md` 或 `state/*.json`？

- `MEMORY.md` 与 `state/details/<course>-status.md` 是由 `scripts/learning_state.py` 渲染的生成视图，手改会在下一次 `render --write` 时被覆盖，并被 `check` 报为视图漂移。
- `state/current.json`、`state/reviews.json`、`state/progress/*.json` 与 `state/*.jsonl` 通过写命令修改时，会先在内存中执行完整的结构、引用、字数上限与日志顺序校验，通过后才原子替换写入；直接手改容易破坏不变量或丢失引用一致性。

### Q7：为什么“脚本通过 `check`”或“课程代码测试通过”不等于“我已经掌握”？

本协议严格区分四层证据：
1. **结构层**：文件存在、`check` 通过、符号链接有效；
2. **环境层**：依赖安装完好、编译器/测试入口可运行；
3. **工件层**：代码通过官方或边界测试（教师跑通或代改不算学习者独立能力）；
4. **掌握层**：学习者脱离提示独立解释、完成非同构迁移题并在间隔复测后仍能独立完成。

只有第 4 层证据（配合对应课程契约要求）才能触发掌握等级晋升或门控通过。
