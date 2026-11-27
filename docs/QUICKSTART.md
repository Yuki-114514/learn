# 5 分钟快速开始

本指南以**自带课程**为主路径，带你从零搭建属于自己的私有学习工作区。

> 运行环境：macOS 或 Linux（Windows 请使用 WSL），需要 `git` 与 Python 3.9+（核心脚本零第三方依赖）。

---

## 1. 克隆模板并绑定自己的私有仓库

推荐用 `git clone` 配合 `upstream` 远程分支，以便日后无冲突合并上游模板改进（详见 [UPGRADE.md](./UPGRADE.md)）：

```bash
git clone https://github.com/Yuki-114514/learn.git my-learn
cd my-learn

# 把模板设为 upstream，把你自己的空私有仓库设为 origin
git remote rename origin upstream
git remote add origin <你的私有仓库地址>
```

> 也可以在 GitHub 上点 **Use this template** 创建私有仓库，但该方式不会保留模板提交历史，日后同步上游更新时需手工对照文件（见 [UPGRADE.md](./UPGRADE.md)）。

---

## 2. 初始化零课程工作区

运行一次初始化命令：

```bash
python3 scripts/learning_state.py init
```

- 脚本会按 `--timezone` → 环境变量 `TZ` → `/etc/localtime` → `/etc/timezone` 的顺序自动识别你的本机 IANA 时区；若环境未能识别则暂用 `UTC` 并提示，你可随时传 `--timezone Asia/Tokyo` 等显式指定。
- 初始化会生成以下**属于你个人实例**的文件：
  - `state/current.json`、`state/reviews.json`、`state/details/misconceptions.md`
  - `config/preferences.md`（从 `system/preferences.template.md` 复制，可手改个人偏好与收尾开关）
  - `curriculum/registry.md`（从 `curriculum/templates/registry.md` 复制）
  - `learning-log/system/decisions-archive.md`
  - `MEMORY.md`（自动生成的恢复摘要视图，不要手改）

验证初始化结果：

```bash
python3 scripts/learning_state.py check
```

看到 `"ok": true` 即表示工作区健康。

---

## 3. 注册你的第一门课程

以自学或修读《线性代数》为例，先建立课程骨架：

```bash
python3 scripts/learning_state.py course-add linear-algebra \
  --role primary \
  --status onboarding \
  --title "Linear Algebra" \
  --scaffold
```

该命令会：
1. 在 `curriculum/linear-algebra/` 下生成 `COURSE.md`（从 `curriculum/templates/COURSE.md` 复制）与空的 `sources.json`；
2. 创建 `learning-log/linear-algebra/evidence.md`；
3. 自动登记进 `curriculum/registry.md` 并将 `focus_course` 设为 `linear-algebra`；
4. 重新生成 `MEMORY.md`。

再次校验：

```bash
python3 scripts/learning_state.py check
python3 scripts/materials.py check
```

如果你手头已经有教材或讲义文件，可以用 `materials.py` 登记进本地的 `materials/` 目录（默认已被 `.gitignore` 忽略，不会误提交版权资料）：

```bash
python3 scripts/materials.py add linear-algebra /path/to/notes.pdf --category 讲义 --title "第 1 讲 讲义"
```

如需在开场面板里追踪作业截止，零 API 手填只需两条命令（事实源保存在可入私有 git 的 `config/deadlines.manual.json`）：

```bash
python3 scripts/deadlines.py add linear-algebra --name "HW1" --due "2026-09-20T23:59:00+08:00"
python3 scripts/deadlines.py render --write
```

如果你是在校大学生、希望自动同步本校学习平台（Canvas 或任意校内平台）的课件与作业截止，请阅读 [ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md)。

---

## 4. 启动第一场学习会话

在工作区根目录打开你的编码代理：

- **Claude Code**：自动读取根目录的 `CLAUDE.md`（指向 `AGENTS.md`）与 `.claude/skills/`；
- **Codex**：自动读取根目录的 `AGENTS.md` 与 `.agents/skills/`；
- **其他代理工具**：请先让代理读取 `AGENTS.md`，再按其指引加载 `system/PROTOCOL.md` 与命中条件对应的 skill 文件。

你可以直接发出第一条消息：

> “我想开始学 `linear-algebra`，教材用的是 Gilbert Strang《Introduction to Linear Algebra》第 5 版，官方课程主页是 MIT 18.06。请按 `course-onboarding` 帮我核对官方顺序、补全课程契约，再做起点诊断。”

之后的日常学习中：
- 没想好今天学什么时，直接说“开始今天的学习”——代理会调用 `panel` 展示四个注意力档位（轻 / 常 / 深 / 托管）与近期任务；
  - 终端纯文本环境可用：`python3 scripts/learning_state.py panel --format text`
  - 浏览器/预览环境可用：`python3 scripts/learning_state.py panel --render-html start --out output/start-panel.html`
- 随时需要中断时，直接说 **“先停”** 即可走快收流程，代理会保留当前停点并预出下一场的开场题。
- 会话收尾落盘后默认**不会自动 `git commit`**（也不会自动 `git push`），由你自行决定何时提交到私有仓库；如需开启自动本地提交，可在 `config/preferences.md` 中将 `auto_commit_on_close` 设为 `true`。

---

## 5. 可选：参照随仓示例课程

`curriculum/examples/` 下附带 4 份只读示例（不占用你的学习状态）：

| 示例 ID | 类型 | 说明 |
|---|---|---|
| `algorithms-princeton` | 公开课（`primary`/`secondary`） | Princeton Algorithms Part I & II，含 27 个模块覆盖索引 |
| `stanford-cs144` | 公开课（`primary`/`secondary`） | Stanford CS 144，含 Checkpoint 0 完整原子概念与 weave 地图 |
| `engineering-workflow` | 能力轨道（`independent`） | 借真实代码任务练习代码阅读、验证与排障 |
| `obsidian` | 工具轨道（`tooling`） | 8 项实操清单与简化启动例外 |

如需启用某门示例课，通过 `--from-example` 复制到自己的实例目录，**不要直接修改 `curriculum/examples/`**：

```bash
python3 scripts/learning_state.py course-add algorithms-princeton \
  --role primary \
  --from-example algorithms-princeton
```

也可以在初始化时直接指定：`python3 scripts/learning_state.py init --course algorithms-princeton`。

---

## 6. 想先试玩演示数据？（务必在独立克隆中进行）

如果你想先完整体验复习队列、逾期调度、观察项和统计面板，请在**独立的一次性临时目录**里克隆并运行 `--demo`：

```bash
TMP_DEMO=$(mktemp -d)
git clone https://github.com/Yuki-114514/learn.git "$TMP_DEMO"
cd "$TMP_DEMO"
python3 scripts/learning_state.py init --demo
python3 scripts/learning_state.py check
python3 scripts/learning_state.py resume --mode new
python3 scripts/learning_state.py panel --format text
python3 scripts/learning_state.py metrics
```

> **安全保护**：`init --demo` 只要检测到当前目录已存在 `state/current.json` 或 `state/reviews.json`，**即使加上 `--force` 也会一律拒绝执行**，避免误覆盖真实学习记录。试玩结束后直接删除临时目录即可。

---

## 下一步阅读

- 大学学习平台同步、手填截止与适配器编写：[ADAPTER-GUIDE.md](./ADAPTER-GUIDE.md)
- 模板更新、文件归属与个人偏好定制：[UPGRADE.md](./UPGRADE.md)
- 状态引擎 Schema 与全部 CLI 命令：[state/README.md](../state/README.md)
- 完整教学与证据运行协议：[system/PROTOCOL.md](../system/PROTOCOL.md)
