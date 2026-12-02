# 给 AI 代理的初始化与配置指引

本文件写给接管初始化或日常协作的 AI 编码代理（人类学习者不必背诵这里的命令）。目标是安全初始化一个独立的私有学习工作区，并在不触碰任何敏感信息或公开仓的前提下接入第一门课。

> **运行前提**：macOS 或 Linux（Windows 请在 WSL 中执行）；核心、同步、截止与校验脚本仅依赖 **Python 3.9+ 标准库**，零第三方 Python 依赖。

---

## 一、必须遵守的红线

1. **绝不索要或保存凭据**：不得向学习者索要、代填、保存或回显任何学校平台 API Token、Cookie、密码或私钥。凭据只由学习者本人在终端通过环境变量或系统钥匙串配置。
2. **绝不误推公开模板仓**：只要基于公开模板克隆，必须立刻将模板远程改名为 `upstream`、禁用 `upstream` 的 push 地址并解除本地分支对 `upstream` 的上游跟踪，防止个人记录（`MEMORY.md`、`state/`、`learning-log/`、`config/`）被推到公开仓库。
3. **不直接修改模板拥有路径**：不得修改 `curriculum/examples/`、`curriculum/templates/`、`system/` 或 `scripts/` 来记录个人进度；个人数据只落在实例路径（完整归属表见 [UPGRADE.md](./UPGRADE.md)）。
4. **不手改生成视图与 JSON**：`state/` 下只用 `scripts/learning_state.py` 写命令修改，`MEMORY.md` 与 `state/details/<course>-status.md` 均由脚本生成。
5. **不在真实工作区跑 `--demo`**：`init --demo` 只用于独立临时克隆试玩；检测到已有 `state/current.json` 或 `state/reviews.json` 时脚本会自动拒绝（即使带 `--force`）。

---

## 二、第 1 步：准备学习者本地工作区

**克隆之前先问学习者 3 个问题**（不要直接往未知目录克隆或擅自推送）：

1. 仓库准备放在本机哪个目录（如 `~/learn` 或 `~/Projects/my-learn`）？
2. 有没有自己的空私有仓库？（有则走路径 A；没有也完全可以，先走路径 B 本地使用，以后随时能补。）
3. 第一门想学什么？（有现成学校/公开课，还是无现成课程的自学专题/代码库/项目？）

拿到目录与仓库选项后，按以下两条路径之一克隆并锁死公开模板远程：

### 路径 A：绑定学习者自己的私有仓库（推荐，便于换机备份）

```bash
git clone https://github.com/Yuki-114514/learn.git <目标目录>
cd <目标目录>

# 保留公开模板为 upstream（仅拉取），彻底禁用向公开模板推送
git remote rename origin upstream
git remote set-url --push upstream DISABLED
git branch --unset-upstream

# 绑定学习者自己的空私有仓库为 origin（代理只配远程，不代推）
git remote add origin <学习者的私有仓库地址>
```

首次推送由学习者本人在终端确认后执行 `git push -u origin main`，代理不要代为推送。

### 路径 B：暂不建私有仓库，仅本地使用

```bash
git clone https://github.com/Yuki-114514/learn.git <目标目录>
cd <目标目录>

git remote rename origin upstream
git remote set-url --push upstream DISABLED
git branch --unset-upstream
```

之后随时可以补 `git remote add origin <私有仓库地址>`；日后合并模板更新均运行 `git fetch upstream && git merge upstream/main`（见 [UPGRADE.md](./UPGRADE.md)）。

### 环境与符号链接自检

克隆后立刻检查 Python 版本与仓内符号链接是否完整：

```bash
python3 --version                                  # 需 Python 3.9+
test -L CLAUDE.md && readlink CLAUDE.md            # 应指向 AGENTS.md
ls -l .agents/skills                               # 9 个 skill 均应指向 ../../.claude/skills/<name>
```

如果任何符号链接变成了普通文本文件（例如在禁用 symlink 的环境里克隆），先提醒学习者在 macOS / Linux / WSL 下开启 symlink 重新克隆，不要手动复制两份 skill。

---

## 三、第 2 步：初始化零课程工作区

在工作区根目录运行：

```bash
python3 scripts/learning_state.py init
python3 scripts/learning_state.py check
```

- 脚本按 `--timezone` → `TZ` → `/etc/localtime` → `/etc/timezone` 自动探测本机 IANA 时区；若回退为 `UTC` 且与学习者所在时区不符，补传 `--timezone <IANA-TZ>`（如 `Asia/Shanghai`、`America/New_York`）配合 `--force` 重跑一次即可。
- 初始化会生成属于学习者实例的 `state/current.json`、`state/reviews.json`、`state/details/misconceptions.md`、`config/preferences.md`、`curriculum/registry.md`、`learning-log/system/decisions-archive.md` 与 `MEMORY.md`。
- 确认 `check` 输出 `"ok": true`。

---

## 四、第 3 步：接入第一门课

先问清学习者想学什么，再按以下三种情况走对应路径（完整接入纪律见 `.claude/skills/course-onboarding/SKILL.md`）：

### 情况 A：有官方课程（学校课程 / 公开课 / 指定教材）

1. 生成课程契约骨架与空资料清单（示例 ID `linear-algebra`）：
   ```bash
   python3 scripts/learning_state.py course-add linear-algebra \
     --role primary --status onboarding --title "Linear Algebra" --scaffold
   python3 scripts/learning_state.py check
   python3 scripts/materials.py check
   ```
2. 加载 `course-onboarding` skill：核验官方来源与版本、补全 `curriculum/<id>/COURSE.md` 有序大纲与完成标准、展开首个模块覆盖表，然后执行起点诊断确定首单元。

### 情况 B：无现成课程（自学专题 / 研读代码库 / 做项目）

1. 加载 `course-onboarding` skill，按其中的「无官方课程：AI 自建大纲」执行：
   - 先问清学习者的最终产出/理解深度、已有基础与可用时间，不提前开讲；
   - 检索官方文档、规范、经典教材/论文或目标仓库，**只列实际打开核实过的链接与核验日**，查不到来源的标 `gap/unverified`，严禁编造；
   - 输出带顺序、先修依赖、目标等级、可验收产出与来源的大纲草案，交学习者审核修改。
2. 学习者确认后：
   - 写入 `curriculum/<id>/COURSE.md`（标明 `Outline origin: ai-generated` 与确认日并记入 `Change Log`），并为首个模块展开 `curriculum/<id>/coverage/index.md` 与首模块覆盖表；
   - 运行 `python3 scripts/learning_state.py course-add <id> --role primary --status onboarding --scaffold`（会保留已有 `COURSE.md`、补齐 `sources.json` 并自动初始化 `state/progress/<id>.json`）；后续展开新模块时运行 `python3 scripts/learning_state.py progress-sync <id>`；
   - 运行 `check` 与 `materials.py check`，再执行起点诊断。

> **覆盖表 ID 格式要求（情况 A 与情况 B 通用）**：覆盖表第一列条目 ID 须使用带点的至少三段编号 `<课程前缀>.<模块>.<条目>`（前缀可以是课程 ID 或固定短名，如 `rust-async.m01.k01`、`cs144.c0.s00`），完整格式参照 [stanford-cs144.check0.md](../curriculum/examples/stanford-cs144/coverage/stanford-cs144.check0.md)。使用非带点或不足三段的格式（如 `m01-k1`）会导致 `progress` 解析为 0 条；运行 `learning_state.py check` 时若看到 0 条目告警，先修正覆盖表 ID 再重跑 `progress-sync <id>`。

### 情况 C：参照随仓只读示例课程

`curriculum/examples/` 提供 4 份只读示例：`algorithms-princeton`、`stanford-cs144`、`engineering-workflow`（能力轨道）、`obsidian`（工具轨道）。需要启用时复制到学习者实例目录，**不要直接改示例目录**：

```bash
python3 scripts/learning_state.py course-add algorithms-princeton \
  --role primary --from-example algorithms-princeton
```

如后续本地克隆示例课配套代码仓（如 `algorithms/algs4/`、`cs144/minnow/`）到工作区内，请将其路径写入 `.git/info/exclude`，避免污染根仓库。

---

## 五、第 4 步：完成交接，进入日常学习

初始化和首门课接入完成后，做最后两项收尾再交给学习者：

1. 核对 `.claude/skills/` 下 9 个 skill（及 `.agents/skills/` 下对应符号链接）完整存在，且 `python3 scripts/learning_state.py check` 返回 `"ok": true`（无未解释的 0 条目告警）。
2. **明确提醒学习者**：接下来请在你的 AI 代理里**把刚克隆好的这个仓库目录设为工作区根目录，新开一个会话**，这样代理才会自动加载根目录的 `AGENTS.md` / `CLAUDE.md` 和全部 9 个 skill；之后直接发“开始学 `<课程>`”或“今天学什么”就能进入正式学习。

---

## 六、日常会话速查（供代理执行）

正式教学会话必须先完整读取 `system/PROTOCOL.md` 并按 §3 启动：

- **讲课 / 作业会话**（开场不出题、不做复习）：
  ```bash
  python3 scripts/learning_state.py check
  python3 scripts/learning_state.py resume --course <course-id>
  python3 scripts/learning_state.py session start --course <course-id> --tier standard --kind lecture
  ```
  讲新内容前先做 3–5 条白话前置串讲（若 `output/prep/<id>/prereq.html` 存在且主题匹配则优先展示）。
- **做题会话**（单独清理到期复习、抽测已教未验点或限时模拟，默认深档）：
  ```bash
  python3 scripts/learning_state.py resume --course <course-id>
  python3 scripts/learning_state.py plan --course <course-id>
  python3 scripts/learning_state.py session start --course <course-id> --tier deep --kind practice
  ```
- **开场面板**（学习者未说明今天做什么时）：
  - 纯文本/终端代理：`python3 scripts/learning_state.py panel --format text`
  - 支持内联 HTML 渲染或浏览器预览：`python3 scripts/learning_state.py panel --render-html start --out output/start-panel.html`
- **随时中断**：学习者说“先停”时按 `session-close`「快收」保存停点与记录，不等完整收尾流程。
- **个人偏好与本地提交**：个人覆写放在 `config/preferences.md`；`auto_commit_on_close` 默认 `false`（绝不自动推送）。

全部状态写命令与字段定义见 [state/README.md](../state/README.md)。

---

## 七、可选能力与当前验证边界

- **本地资料与手填作业截止（已离线测试）**：
  - 本地 PDF/讲义归档：`python3 scripts/materials.py add <id> <file> --category 讲义 --title "..."`
  - 缺书/缺资料登记：`python3 scripts/materials.py want <id> --category 教材 --title "..." --note "..."`
  - 零 API 手填截止：`python3 scripts/deadlines.py add <id> --name "HW1" --due "<ISO-8601>"` 后运行 `python3 scripts/deadlines.py render --write`
- **高校学习平台同步与参考适配器（见 [ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md)）**：
  - 随仓附带 `scripts/adapters/canvas_rest.py` 与 Adapter Protocol v1 流水线。**需如实告知学习者**：`canvas_rest.py` 只在作者所在学校的一个 Canvas 实例上实测过（只读同步、单课下载、截止拉取），**其他学校未验证**；接入前须由学习者本人在终端按 [ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md) 第六节跑冒烟测试，代理不得索要或代填令牌。
- **Office 转 PDF（`scripts/convert_materials.py`）**：
  - `macos-office` 依赖本机 Microsoft PowerPoint / Word；`libreoffice` 后端**目前仅通过模拟单测验证，未经跨平台实机批量验证**，且导出含 SmartArt 的 PPTX 可能错位，使用后建议抽查关键页。
- **USB iPad 手写共享（可选，仅 macOS 14+）**：详见 [tools/ipad-handwriting/README.md](../tools/ipad-handwriting/README.md)；无 iPad 或非 macOS 直接发截图/照片即可。
- **独立临时目录试玩演示数据**：
  ```bash
  TMP_DEMO=$(mktemp -d)
  git clone https://github.com/Yuki-114514/learn.git "$TMP_DEMO"
  cd "$TMP_DEMO"
  python3 scripts/learning_state.py init --demo
  python3 scripts/learning_state.py check
  python3 scripts/learning_state.py resume
  python3 scripts/learning_state.py plan
  python3 scripts/learning_state.py panel --format text
  python3 scripts/learning_state.py metrics
  ```
  试玩结束后直接删除 `$TMP_DEMO` 即可。
