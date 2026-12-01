# 学习状态的读写入口

`current.json` 保存当前焦点、各课程摘要、计数和门控；`reviews.json` 保存复习记录；`MEMORY.md` 是生成视图，详细学习证据仍以 `learning-log/` 为准。`details/<course>-status.md`（字段 `status_detail`）是由该课 `progress/<course>.json` 生成的当前状态页，MEMORY 表格只放一句结论并在行内指向它。

- 新建工作区允许**零课程初始态**（`courses: []`、`focus_course: null`）；注册至少一门课程后，`focus_course` 必须指向其中一门已注册课程。
- `migration_snapshot` 为可选字段（仅用于旧版迁移存档；新建实例省略或置 `null`）。
- 若某门能力轨道课程启用了基线与防饿死追踪（声明 `baseline` 或 `consecutive_coding_sessions_without_evidence` 之一），则需同时具备 `baseline`、`consecutive_coding_sessions_without_evidence`（非负整数）和 `details`（有效工作区路径）。

## 初始化

全新克隆仓库后尚未包含个人状态文件；运行以下命令创建属于本人的零课程工作区（未初始化时直接运行 `check`/`resume`/`panel` 会给出相同指引）：

```bash
python3 scripts/learning_state.py init
python3 scripts/learning_state.py init --timezone Asia/Tokyo
python3 scripts/learning_state.py init --course algorithms-princeton --course stanford-cs144
```

- **时区探测顺序**：`--timezone` → 环境变量 `TZ` → `/etc/localtime` 的 `zoneinfo/` → `/etc/timezone` → 回退 `UTC` 并输出提示；每一步均用 `ZoneInfo` 校验合法性。
- **生成文件**：`state/current.json`、`state/reviews.json`、`state/details/misconceptions.md`、`learning-log/system/decisions-archive.md`、`config/preferences.md`（复制自 `system/preferences.template.md`）、`curriculum/registry.md`（复制自 `curriculum/templates/registry.md`）以及 `MEMORY.md`。
- **防误覆写**：已存在 `state/current.json` 或 `state/reviews.json` 时默认拒绝执行，需显式传 `--force` 才会重新初始化。
- 若传入 `--course <example-id>`，会从 `curriculum/examples/<id>/` 复制到 `curriculum/<id>/`，并按覆盖表自动初始化 `state/progress/<id>.json`（全部置为 `untaught`）与状态页。
- **演示沙箱（`init --demo`）**：在独立克隆或临时目录中可运行 `python3 scripts/learning_state.py init --demo`，直接复用 `scripts/fixtures/demo/` 与 `curriculum/examples/` 生成带示例课程与复习队列的体验环境。为防止误删真实学习数据，只要检测到 `state/current.json` 或 `state/reviews.json` 已存在，`init --demo` **即使传入 `--force` 也一律拒绝执行**。

## 逐项进度

每门有覆盖文件的课都有 `progress` 字段：每个知识点和 weave 的教学状态只写在 `progress/<course>.json`，状态页由 `render --write` 生成，不手改；覆盖文件只写课程定义，不写任何个人进度。

- 每项：`state`（`unrecorded` 未核 / `untaught` 未教 / `taught` 已教，含讲后应用和当场正确 / `verified` 有独立或间隔证据，必须填 `level` M0–M6）、`level`、`note`（≤240 B 的当前结论，不写流水）、`updated_on`、`evidence`（日志路径）。
- `unrecorded` 表示从历史记录导入但尚未逐项核对的条目。教学或复习碰到未核条目时，先查该课日志和 evidence 索引核对，再改成实际状态；查不到就按本场表现记录。
- 覆盖表里每个非 context 的完整 ID 都必须有条目，progress 里也不能有覆盖表之外的 ID；接入新模块时同时加 `untaught` 条目。
- `modules.<覆盖文件名>.notes` 记模块级备注，`pages` 按讲义记页码区间（如 `{"slides.pdf": {"covered": "4-10,12"}}`），`course_notes` 记课程级备注；状态页显示当前覆盖文件的逐项、备注和讲义页数，其他模块只显示计数。
- check 报告：字段错误、页码区间重叠、ID 不一致、覆盖文件里出现 `you_are_here`、状态页与 progress 不一致。

## 恢复

```bash
python3 scripts/learning_state.py check
python3 scripts/learning_state.py resume
python3 scripts/learning_state.py resume --course <course-id>
```

`resume` 默认 `--mode continuing`，以所选课程的 `current_unit/next_action/materials` 为主线；`--course` 仅选择本次输出，不改 `focus_course`。全局 objective 是旁注，可能属于另一条 tooling 轨道。输出是读取导航与恢复材料，仍需按 `system/PROTOCOL.md` §3 的启动协议完整读取契约和当前覆盖；不是课程教学、复习执行或掌握验收。

普通 resume 在返回前仅预检实际输出的所选 `materials` 引用，拒绝缺失、越界及外部/坏符号链接，不读取材料正文或检查其他课程材料。课程 ID 统一使用小写字母/数字及分隔用的 `-`、`_`；不能 UTF-8 编码的文本在对应字段位置报错。

| 模式 | 行为 |
|---|---|
| `continuing`（默认） | 只读导航，不调用 plan、不排复习；讲课、作业与续场均用此模式，续场沿用原会话日志。 |
| `new` | 保留兼容，嵌入所选课程的 plan；现在讲课开场不排复习，做题会话直接用 `plan --course <课程>` 取全部到期项。 |
| `maintenance` | 系统维护导航，不选复习、不增加学习计数；与课程 status=maintenance 区分。 |
| `tooling` | 必须显式指定 `--course`；只读工作区内 `curriculum/<safe-id>/COURSE.md` 并核对明确的 tooling 角色，不加载 current/reviews/MEMORY，不选复习。 |

```bash
# 讲课/作业会话（不排复习）：只读导航
python3 scripts/learning_state.py resume --course <course-id>
# 做题会话：导航后另跑 plan 取该课全部排序到期项
python3 scripts/learning_state.py plan --course <course-id>
# 系统维护：不启动课程复习
python3 scripts/learning_state.py resume --mode maintenance
# tooling 专门短会话：直接走简化例外，不先运行 check 或常规恢复
python3 scripts/learning_state.py resume --mode tooling --course obsidian
```

tooling 即使全局 JSON 缺失/损坏仍可使用；课程 ID 禁止路径穿越，契约不能是外部符号链接，非 tooling 契约拒绝此入口。正常模式选到 tooling 时返回简化路由提示，不排复习。返回路径后完整读取该契约。

`plan` 是只读调度工具，默认按 state 的 focus 课选题，`--course` 查看别的课；做题会话用它取本课全部排序到期项（`selected_questions` 加 `remaining_due_questions`）。`counts` 仍是全局计数，`due_by_course` 是各课到期问答数；观察项随真实载体走，不分课。默认使用 `state/current.json` 中声明的 IANA `timezone` 当天日期；复盘可以显式传 `--on YYYY-MM-DD`，不要把历史日期写进日常启动命令。

课程 `status` 为 `paused` 时，它的开放复习项计入 plan 的 `counts.frozen` 和 `frozen_by_course`，不进入选题、逾期计数和 MEMORY 的队列表，日期和内容都不改。`resume --course <暂停的课>` 额外返回 `paused.frozen_review_ids`，供复课时的重入诊断取范围；制度见 `system/PROTOCOL.md` §9。

只在需要选中项的教师材料时运行 `python3 scripts/learning_state.py review <review-id>`。review 只加载一个目标及证据指针，可能含旧答案；若材料向学习者暴露了被测规则，应如实记录提示程度，不能将紧接的回答算作冷启动独立证据。

真实任务具备对应载体时，再在 `plan`（或兼容模式 `resume --mode new`）中增加可重复的 `--carrier <载体标签>`。载体标签说明实际将发生的任务，不是为了清队列而宣称具备的条件。观察目标不能在学习者行动前作为提醒展示。

## 作业截止数据（来源无关）

`materials/DEADLINES.md` 存在时，`resume`（`continuing` 和 `new` 模式）返回其路径指针，不读内容。`panel` 读取 `materials/deadlines.json` 汇总近期截止；若文件不存在，返回 `{"available": false, "configured": false}`（非错误）。

`materials/deadlines.json` 与数据源解耦，可由 `scripts/deadlines.py`（合并可入私有 git 的手填源 `config/deadlines.manual.json` 与可选平台缓存，详见 `docs/ADAPTER-GUIDE.md`）或任意外部脚本生成，最小结构如下：

```json
{
  "schema_version": 1,
  "checked_at": "2026-09-05T08:00:00+00:00",
  "source": "manual",
  "owed": [
    {
      "course": "linear-algebra",
      "name": "HW1",
      "due_at": "2026-09-10T23:59:00+00:00",
      "lock_at": null
    }
  ],
  "courses": {
    "linear-algebra": {"status": "ok"}
  }
}
```

- `checked_at` 与 `due_at` 使用带时区偏移或 `Z` 后缀的 ISO-8601 时间；`source`、`lock_at` 与 `courses` 均可选。
- 截止快照只保存作业名、时间与状态摘要，不保存分数、评语或题面。

## 更新与发布视图

1. 先把本场题目、学习者原话、提示程度、criterion 结果和证据边界写进课程日志。历史记录不重写；纠正时追加新证据。
2. 只修改 `current.json` 中受到本场证据影响的课程摘要/计数/下一步。三格各是一句话结论，UTF-8 上限 `current_unit` 150 B、`mastery_summary` 300 B、`next_action` 240 B；写成看得出不完整的形式（如“模块 1 部分 M2，多项未验”），不写成“已掌握”这类终结判断。线上作业截止建议走 `materials/DEADLINES.md` 而不是硬写进 `next_action`；考试等线下日期可以写，过期后 `check` 的 `warnings` 会提醒改。按概念的等级与未决项原地改写进该课 `status_detail`，带日期的历史只进 learning-log。`last_learning_update` 只随真实学习证据改变。
3. 更新 `reviews.json` 中实际执行的目标，保留未测部分。一次新的复测周期设置 `first_due_on = due_on`、`defer_count = 0`、`deferrals = []`、`must_next_session = false`，在本场日志保留上一周期结算。新周期的 `evidence_paths`/`last_evidence_on` 指向最新证据，`remaining_criteria` 指向下一次确实要测的关系。
4. 延期不视为执行：保留 `first_due_on`，修改 `due_on`，累积已知 `defer_count`，并向 `deferrals` 追加 `{recorded_on, previous_due_on, due_on, reason, evidence_path}`。调度器自动识别延期过的 high；`must_next_session` 只用于额外的明确承诺，只能由真实执行或有据的新计划解除。
5. 第 2–4 步用下节的写命令完成，它们会重新生成视图；手动恢复过 state 时先运行 `render --write`。最后运行 `check`，校验失败先修状态再结束，不把失败当作晋级许可：

```bash
python3 scripts/learning_state.py render --write
python3 scripts/learning_state.py check
```

render 只改变视图日期和生成的 MEMORY，不改变学习等级。`render --write` 在写入前完成结构、引用/链接、渲染及 15 KB 体量预检；无效输入/引用不会改写 `current.json` 或 `MEMORY.md`，也不创建临时文件。合法状态搭配旧或缺失 `MEMORY.md` 可以重新生成，不要求旧视图先通过一致性检查。

每个文件使用同目录唯一临时文件替换，失败清理本次临时文件，不覆盖既有固定 `.tmp`。这不是跨文件原子事务：若多文件写入中途发生 I/O 故障，用 `check` 定位并在故障修复后重新生成，不提交半更新的状态。

## 写命令

`state/` 下的状态文件只用下列命令修改（不手改 JSON）。它们在内存里改好，按 `check` 的规则校验，通过后才连同 `MEMORY.md` 和状态页一起写入；任何一步失败都不写。`--on` 记证据日期，默认当天。

| 命令 | 作用 |
|---|---|
| `course-add <课> --role R [--status S] [--unit] [--summary] [--next] [--scaffold \| --from-example ID] [--with-baseline] [--focus]` | 注册新课程并写入 `curriculum/registry.md`；`--scaffold` 生成契约与空 `sources.json`，`--from-example` 从 `curriculum/examples/` 复制启用；原 `focus_course` 为 `null` 时自动设为焦点 |
| `course <课> [--unit] [--summary] [--next] [--status S] [--role R] [--focus]` | 改看板三格、课程状态（如 `paused`/`active`/`archived`）或角色；`--focus` 设为本场焦点（暂停/归档的课需同时或先改回非暂停状态） |
| `objective <文字>` | 改全局旁注 |
| `item <课> <知识点> --state S --note N [--level L] [--evidence 日志]` | 改一条 progress；不给 `--level` 时保留原等级，`--level none` 清空 |
| `progress-sync <课>` | 扫描 `curriculum/<课>/coverage/*.md` 新增的非 context 条目并自动补齐为 `untaught`，刷新状态页与 `MEMORY.md`；孤立条目只报告不静默删除证据 |
| `review-add <id> --course C --target T --kind K --priority P --due D --criterion ID=目标 --evidence 日志 --context 摘要` | 开一个复习项；该课开放项到上限（8）时拒绝，改用 `--merge` 把 criterion 并入已有项（传入更严格的 `--priority`/`--kind` 会自动抬升原项） |
| `review-settle <id> <criterion> --condition C --support S --result R --evidence 日志 [--close] [--next-due D]` | 结算一次作答并开始新周期；关掉最后一条即完成；同时记一条作答 |
| `review-defer <id> --to D --reason R --evidence 日志` | 延期；暂停课程的项拒绝 |
| `attempt <课> <知识点或 review_id/criterion_id> --condition C --support S --result R --evidence 日志 [--flagged N --self-found M]` | 记一次作答 |
| `session start --course C --tier T [--kind lecture\|practice\|homework]`；`session tier <id> <T>`；`session end <id> --log 日志` | 记会话开始、换档、结束；结束时把日志放到 `recent_logs` 最前；`panel` 的 `last_tier` 跳过 `practice` 场 |

作答三字段：条件 `after-teaching`（刚讲完或刚给过提示）、`exit-test`（同场换情境、不看材料）、`cold`（隔场、未先重讲）；提示 `none`、`light`、`heavy`、`given`；结果 `correct`、`slip`（方法对，算错或抄错）、`wrong`。档位 `light`、`standard`、`deep`、`delegate` 对应 `system/PROTOCOL.md` §5.3 的轻、常、深、托管。

`metrics [--since D] [--course C]` 汇总两份日志：冷测无提示通过率、笔误占比、自查发现率、同一目标冷测失败两次以上的清单、各档和各课用时；每个比例都附样本数，小样本不要当结论。`panel [--at 时间] [--format json|text] [--render-html start|close --out 路径 --extra-json JSON]` 给开场面板和收尾面板的事实（截止、队列与各课到期复习数、知识点计数、本周各档用时、各课上一场非做题的档、`output/prep/` 里已备好的前置串讲页和备课包）；在纯文本或终端代理环境里可用 `--format text` 输出编号文字选项，支持 HTML 预览或独立浏览器时可用 `--render-html start|close --out output/start-panel.html` 直接生成安全转义后的 HTML 文件。

## Review 字段

- `review_id / course / target / kind / priority`：稳定身份、关联课程和复习类型。
- `lifecycle`：`open` / `completed`；相对日期状态只在 `plan`/`render` 中计算。外部环境故障仍记录在门控/材料状态，不进入这里。
- `due_on / first_due_on / defer_count / deferrals`：本轮实际安排日、首次到期日和延期历史。新建项目必须提供已知的 `first_due_on` 与 `defer_count`（`null` 仅允许配合历史导入的 `import_source`）。
- `evidence_paths / last_evidence_on / context`：触发与最近证据、未通过边界、提示限制。日志承担完整事件历史。
- `remaining_criteria`：待验证的小目标，包含稳定 `criterion_id` 与具体 `target`。选中一个 review 时只取 `next_criterion_id`；不要一次把所有剩余项抛给学习者。
- `delegated_criteria`：已转交子项的 `criterion_id` 与 `review_id`；父项不得继续测同一个目标。
- `mode / carrier`：`question` 或 `observation`；后者必须有真实任务载体。
- `must_next_session`：到期时兑现明确的下一场承诺；不得为抢排序无依据地添加。
- `import_source / imported_status`：可选的历史导入追溯字段，不能覆盖当前字段。

保留同一 `review_id` 的身份；repair 转 retention 可继续使用同一 ID 并记录周期变化，也可显式完成旧项并创建有证据的后继项。完成 30 天档或课程要求的延迟验证后才结束 retention。不得因为日期逾期而降级或关闭。

## 检查与观测边界

check 先按 root → container → element → field → relations 校验，结构失败后不继续解引用；错误包含字段路径。它检查重复 ID、日期/时区、非负整数计数（排除 bool）、独立载体、criterion 转交、失效或越界路径、坏符号链接、技能入口、注册表及生成视图。缺失 `MEMORY.md` 会被报告。它不检查学习者原话语义，也不自动判掌握。

摘要里手写了看板会自动追加的“完整状态”指针属于错误。`warnings` 列出需要人判断的漂移，不影响退出码：`next_action` 里已经过去两天以上的日期（只认补零的 `MM-DD` 或完整日期）、progress 备注写了 M2–M6 但状态不是 `verified` 的条目数。暂停和归档的课不报。

```bash
python3 scripts/learning_state.py metrics
python3 -B -m unittest discover -s scripts/tests -v
python3 scripts/validate_gate_evidence.py --self-test
```

check 也校验两份日志：每行的字段与取值、作答目标在该课存在、会话的开始/换档/结束顺序。metrics 测启动材料的字节数并汇总两份日志，不能推出真实延迟或 token 费用。真实学习会话在日志记录实际执行的 review/criterion、主线是否开始/完成、学习者是否结束会话、队列新增/关闭。延迟复测效果需要真实学习者输出，系统维护、测试用例和代理演练都不晋级。
