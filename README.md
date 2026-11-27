# learn — 证据式 AI 学习协议与状态引擎

**中文** | [English](./README.en.md)

一套让 AI 编码代理按可审计规则辅助长期学习的本地化学习系统：它通过课程契约固定官方顺序、通过本地状态引擎调度复习与注意力档位、通过学习日志与硬门控校验区分“讲过”“会做”与“真正掌握”。

> **这是公开的协议与模板仓库，不含任何个人学习数据。** 克隆后运行一条 `init` 命令即可生成属于你自己的私有状态层；个人记录与模板文件在路径上完全隔离，便于长期通过 `git merge upstream/main` 获取模板更新。

---

## 它解决什么问题

直接用聊天窗口学长课程，常见问题是：对话顺畅被误当成“学会了”、模型代答后又记成掌握、跨会话丢失上下文、复习靠感觉、官方顺序被悄悄跳步，以及没打牢基础就仓促开始写项目。

本系统用四类硬约束解决这些问题：

1. **课程约束**：官方顺序、范围、作业与项目节点写入课程契约（`COURSE.md`），代理不得擅自删除、合并或重排；缺先修时显式插入短 `bridge`，补完回原节点。
2. **证据约束**：区分 `untaught` / `taught` / `verified`（`M0`–`M6`）；一旦代理说出答案，当题记为 `taught-not-verified`，必须换非同构情境独立复测；提示泄露记为 `invalid-contaminated`。
3. **状态约束**：焦点、进度、复习队列、作答日志与会话用时由 `scripts/learning_state.py` 校验写入 `state/` 并自动生成 `MEMORY.md`，不依赖模型原生记忆。
4. **门控约束**：启动课程项目或判定模块/课程完成前，逐项建立证据记录并经 `scripts/validate_gate_evidence.py` 校验（退出 `0` 才可写通过）。

---

## 5 分钟快速开始（自带课程主路径）

详细步骤见 [docs/QUICKSTART.md](./docs/QUICKSTART.md)，模板升级与文件归属见 [docs/UPGRADE.md](./docs/UPGRADE.md)。

### 1. 克隆模板并绑定自己的私有仓库

```bash
git clone https://github.com/Yuki-114514/learn.git my-learn
cd my-learn

# 保留模板为 upstream（便于日后 merge 升级），把你自己的空私有仓库设为 origin
git remote rename origin upstream
git remote add origin <你的私有仓库地址>
```

> 也可使用 GitHub 的 **Use this template** 建仓，但不保留上游提交历史，日后同步需按目录对照（见 [docs/UPGRADE.md](./docs/UPGRADE.md)）。

### 2. 初始化零课程工作区并接入第一门课

```bash
# 自动识别本机 IANA 时区，生成零课程状态、config/preferences.md、curriculum/registry.md 与 MEMORY.md
python3 scripts/learning_state.py init

# 为自己的课程生成契约骨架与空资料清单（以 linear-algebra 为例）
python3 scripts/learning_state.py course-add linear-algebra \
  --role primary --status onboarding --title "Linear Algebra" --scaffold

# 校验工作区状态与资料清单
python3 scripts/learning_state.py check
python3 scripts/materials.py check
```

如果想参照随仓附带的只读示例课程（`curriculum/examples/` 中的 `algorithms-princeton`、`stanford-cs144`、`engineering-workflow`、`obsidian`），可用 `--from-example <id>` 复制到你的实例目录 `curriculum/<id>/`，切勿直接修改 `curriculum/examples/`。

> **想先试玩带完整复习队列的演示环境？** 请在**独立的一次性临时目录**里克隆后再运行 `python3 scripts/learning_state.py init --demo`。`init --demo` 检测到已有 `state/current.json` 或 `state/reviews.json` 时**即使加 `--force` 也会拒绝执行**，不会覆盖你的真实学习状态。

---

## 首轮对话示例

初始化并注册课程后，在工作区根目录打开代理，直接发出首轮消息：

> “我想开始学 `linear-algebra`，教材用 Strang《Introduction to Linear Algebra》第 5 版，官方主页是 MIT 18.06。请按 `course-onboarding` 核对官方大纲、补全课程契约，再做起点诊断。”

日常进入学习时：
- **没决定今天做什么**：说“开始今天的学习”，代理会结合注意力四档（**轻 / 常 / 深 / 托管**）展示开场面板（支持内联 HTML 渲染或终端编号文本）。
- **随时中断**：说 **“先停”** 走快收流程，代理保留停点并预出本课下一场开场题。
- **偏好与提交开关**：在个人实例文件 `config/preferences.md` 中按 `system/PROTOCOL.md` §5.2 条目名写 `关闭：` / `改写：` 或调整 `auto_commit_on_close`（默认 `false`，绝不自动推送）。

---

## 支持的代理入口与运行环境

- **Claude Code**：自动读取根目录 `CLAUDE.md`（指向 `AGENTS.md` 的符号链接）与 `.claude/skills/`。
- **Codex**：自动读取根目录 `AGENTS.md` 与 `.agents/skills/`（与 `.claude/skills/` 共享同一批协议文件，另含 `.agents/skills/learn/SKILL.md`）。
- **其他编码代理**：不假定自动加载；手动引导代理先读取 `AGENTS.md`，再按其路由表加载 `system/PROTOCOL.md` 与对应 skill 即可使用。
- **运行平台**：macOS、Linux（Windows 请使用 WSL）。
- **依赖要求**：核心脚本（`learning_state.py`、`materials.py`、`validate_gate_evidence.py`、`check_public_safety.py` 以及平台同步/截止/适配器脚本）仅需 **Python 3.9+ 标准库**，零第三方 Python 依赖。Office 转 PDF（可选）支持 macOS Microsoft Office 或 LibreOffice（配合 `pdfinfo`/`pdftoppm`）；`scripts/build-algorithms-coverage.mjs` 仅在离线刷新示例课 Algorithms 来源时需要 Node.js。

---

## 仓库结构（模板与实例隔离）

```text
AGENTS.md                         # 模板：极简分流入口（CLAUDE.md 符号链接至此）
system/
├── PROTOCOL.md                   # 模板：常驻制度、注意力四档、默认教学偏好与路由表
├── preferences.template.md       # 模板：个人偏好覆写与开关起点（复制到 config/preferences.md）
├── platform.template.json        # 模板：学习平台同步配置起点（复制到 config/platform.json）
├── start-panel.html              # 模板：开场面板 HTML（支持亮/暗色与剪贴板降级）
└── close-panel.html              # 模板：收尾备课勾选面板 HTML
.claude/skills/ & .agents/skills/ # 模板：按需触发的 9 个教学与状态协议模块
scripts/
├── learning_state.py             # 模板：初始化、校验、调度、面板、统计与写命令引擎
├── materials.py                  # 模板：按课资料清单与外部引用校验 CLI
├── download_guard.py             # 模板：安全下载器（HTTPS/白名单/去鉴权重定向/魔数/独占落盘）
├── platform_sync.py              # 模板：平台无关课程资料同步引擎（Adapter Protocol v1）
├── deadlines.py                  # 模板：平台同步 + 手填截止合并与线下提交打标 CLI
├── convert_materials.py          # 模板：可插拔 Office 转 PDF（macOS Office / LibreOffice / none）
├── check_adapter.py              # 模板：适配器离线协议与隐私合规校验器
├── nightly-sync.sh               # 模板：夜间无界面同步串联脚本
├── adapters/canvas_rest.py       # 模板：标准 Canvas LMS REST 参考适配器
├── validate_gate_evidence.py     # 模板：项目启动/完成硬门控 JSON 校验器
├── check_public_safety.py        # 模板：通用公开仓隐私与模板卫生守卫
├── fixtures/demo/                # 模板：合成演示/测试夹具（供单测与 init --demo 复用）
└── tests/                        # 模板：全量离线单元测试套件
state/README.md                   # 模板：状态 Schema、来源无关截止格式与 CLI 手册
curriculum/
├── README.md                     # 模板：课程目录与模板/示例边界说明
├── templates/                    # 模板：registry.md 与 COURSE.md 起点模板
└── examples/                     # 模板：4 份脱敏只读示例（不直接在此记录进度）
tools/
└── ipad-handwriting/             # 模板（可选，仅 macOS 14+）：USB iPad 手写实时共享与按需读图
docs/                             # 模板：QUICKSTART.md、UPGRADE.md、ADAPTER-GUIDE.md、FAQ.md
```

以下路径归**学习者实例**所有（公开模板永不跟踪，保存在你自己的私有仓库中）：`MEMORY.md`、`config/preferences.md`、`config/platform.json`、`config/deadlines.manual.json`、`config/adapters/`（不含凭据）、`state/{current.json,reviews.json,*.jsonl,progress/,details/}`、`curriculum/registry.md`、`curriculum/<你的课程>/`、`learning-log/`、`notes/`。

版权课程资料、生成 HTML 与临时产物默认由 `.gitignore` 忽略：`materials/`、`output/`、`tmp/`、`*.pdf`、`*.ppt*`、`*.doc*`、`.privacy-patterns.local`。

---

## 常用命令速查

| 命令 | 用途 |
|---|---|
| `python3 scripts/learning_state.py init [--timezone TZ] [--course ID]` | 初始化零课程工作区（或复制指定示例课） |
| `python3 scripts/learning_state.py course-add <id> --role R --scaffold` | 新建自有课程骨架并登记注册表（也支持 `--from-example <id>`） |
| `python3 scripts/learning_state.py course <id> --status paused\|active` | 暂停冻结复习队列、复课、改角色或更新看板三格 |
| `python3 scripts/learning_state.py progress-sync <id>` | 覆盖表扩写后自动补齐新增条目为 `untaught`（不删孤立证据） |
| `python3 scripts/learning_state.py check` | 校验状态结构、引用、字数上限、日志顺序与生成视图一致性 |
| `python3 scripts/learning_state.py resume --mode new --course <id>` | 新课程会话恢复导航并按本场课程分配开场复习预算 |
| `python3 scripts/learning_state.py panel --format text` | 在纯文本/终端代理中输出编号开场选项 |
| `python3 scripts/learning_state.py panel --render-html start --out output/start-panel.html` | 生成可直接在浏览器或预览区打开的开场/收尾面板 HTML |
| `python3 scripts/learning_state.py metrics` | 汇总启动文档体量、冷测无提示通过率、笔误占比与各档用时 |
| `python3 scripts/materials.py add <id> <file> --category C --title T` | 归档并校验课程本地资料（清单在 `curriculum/<id>/sources.json`） |
| `python3 scripts/deadlines.py add <id> --name N --due ISO && ... render --write` | 零 API 手填作业截止（事实源 `config/deadlines.manual.json`）并刷新视图 |
| `python3 scripts/platform_sync.py [--apply]` / `scripts/nightly-sync.sh` | 同步高校学习平台课件、截止并可选转换 Office 为 PDF |
| `python3 scripts/check_adapter.py --fixture-dir <dir> \| --config <cfg>` | 离线验证平台适配器协议与隐私红线 |
| `python3 scripts/validate_gate_evidence.py <record.json>` | 校验项目启动/模块完成硬门控 JSON（退出 `0` 才可写通过） |
| `python3 scripts/check_public_safety.py [--staged]` | 公开仓维护者隐私守卫（仅通用规则；支持 `.privacy-patterns.local`） |

---

## 文档导航

- 5 分钟上手（自带课程主路径）：[docs/QUICKSTART.md](./docs/QUICKSTART.md)
- 大学学习平台同步与适配器编写指南：[docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- 模板升级、文件归属与维护检查表：[docs/UPGRADE.md](./docs/UPGRADE.md)
- 术语表与高频问答：[docs/FAQ.md](./docs/FAQ.md)
- 状态引擎 Schema 与命令手册：[state/README.md](./state/README.md)
- 完整运行协议：[system/PROTOCOL.md](./system/PROTOCOL.md)

---

## 安全与边界

- 绝不提交密码、API Token、Cookie、个人身份信息或未脱敏的 `MEMORY.md` / `learning-log/` 到公开仓库；
- 绝不分发受版权保护的教材、讲义 PDF 或受课程诚信规则保护的作业答案；
- 静态校验通过、代码测试通过与学习者独立掌握属于不同证据层，互不替代；
- 历史学习记录以追加更正为主，不为美化进度删除失败记录。

## 许可证

本仓库中的协议文档、脚本与模板文件按 [MIT License](./LICENSE) 许可开源；所引用的第三方公开课程材料、教材及外部工具仍遵循其各自版权与使用条款。
