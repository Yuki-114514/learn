# 模板升级、文件归属与维护指南

本仓库将**模板系统文件**与**学习者个人数据**在路径上彻底分离，使你可以长期把个人学习记录保存在自己的私有仓库中，同时顺畅合并上游模板的规则与脚本更新。

---

## 1. 文件归属清单

以下归属表是升级合并与公开仓安全守卫的共同事实来源：

| 归属 | 路径 | 规则 |
|---|---|---|
| **模板拥有**（由公开模板跟踪，通过 `git merge upstream/main` 更新） | `AGENTS.md`、`CLAUDE.md`、`CONTRIBUTING.md`、`LICENSE`、`system/PROTOCOL.md`、`system/start-panel.html`、`system/close-panel.html`、`system/preferences.template.md`、`system/platform.template.json`、`.claude/skills/**`、`.agents/**`、`.github/**`、`scripts/**`（含 `scripts/adapters/canvas_rest.py` 与同步/转换/合规脚本）、`tools/ipad-handwriting/**`（可选，仅 macOS 14+）、`state/README.md`、`curriculum/README.md`、`curriculum/templates/**`、`curriculum/examples/**`、`docs/AGENT-SETUP.md`、`docs/UPGRADE.md`、`docs/FAQ.md`、`docs/ADAPTER-GUIDE.md`、`README.md`、`README.en.md`、`.gitignore` | 永不含个人进度或私有机密；学习者不要直接修改（示例课程须复制到 `curriculum/<id>/` 后再改） |
| **实例拥有（入个人私有 git）**（公开模板永不跟踪，由 `init` / 写命令 / 会话生成） | `MEMORY.md`、`config/preferences.md`、`config/platform.json`、`config/deadlines.manual.json`、`config/adapters/**`、`state/current.json`、`state/reviews.json`、`state/attempts.jsonl`、`state/sessions.jsonl`、`state/progress/**`、`state/details/**`、`learning-log/**`、`curriculum/registry.md`、`curriculum/<学习者课程>/**`（位于 `templates/` 与 `examples/` 之外）、`notes/**` | 与模板路径零重叠，合并上游更新不产生冲突；`state/` 下只用 `scripts/learning_state.py` 写命令修改，`config/preferences.md` 与 `config/platform.json` 可手改（严禁写入令牌/Cookie/密码） |
| **本地忽略 / 公开仓禁入** | `materials/**`（含 `materials/_sync/**`、`materials/deadlines.json`、`materials/DEADLINES.md`、`materials/STATUS.md`）、`output/**`、`tmp/**`、`__pycache__/**`、`.obsidian/**`、`plans/**`、`inspiration/**`、`.kilo/**`、`.tmp.drivedownload/**`、`.tmp.driveupload/**`、`*.pdf`、`*.ppt`、`*.pptx`、`*.doc`、`*.docx`、`.privacy-patterns.local` | 版权资料、同步缓存、生成视图、临时/云盘产物与个人目录只留在本地或被公开安全守卫拦截 |

---

## 2. 合并上游模板更新（学习者）

如果你按 [AGENT-SETUP.md](./AGENT-SETUP.md) 用 `git clone` 绑定了 `upstream`（且已用 `git remote set-url --push upstream DISABLED` 与 `git branch --unset-upstream` 禁用向公开模板推送），升级只需：

```bash
# 确保工作区干净
git status

# 确认 upstream 推送已禁用（防止误推个人记录到公开模板）
git remote -v

# 拉取并合并公开模板最新提交
git fetch upstream
git merge upstream/main

# 校验个人学习状态与系统单测
python3 scripts/learning_state.py check
python3 scripts/materials.py check
python3 -B -m unittest discover -s scripts/tests -v
```

如果升级新增了字段或改进了视图格式，`check` 提示 `MEMORY.md differs` 时运行一次重新生成即可：

```bash
python3 scripts/learning_state.py render --write
python3 scripts/learning_state.py check
```

> **若你的本地仓库未保留上游提交历史**：可先添加 `git remote add upstream https://github.com/Yuki-114514/learn.git` 并禁用其 push 地址（`git remote set-url --push upstream DISABLED`），拉取后按模板拥有路径审阅差异，手动覆盖或 `git checkout upstream/main -- system/ .claude/ .agents/ scripts/ docs/ AGENTS.md state/README.md curriculum/templates/ curriculum/examples/` 再运行上述校验命令。

---

## 3. 同步随仓示例课程的上游修正

启用示例课程时（`init --course <id>` 或 `course-add <id> --from-example <id>`），系统会把 `curriculum/examples/<id>/` 复制到 `curriculum/<id>/`。这样你修改自己的 `sources.json` 或本机路径时，合并模板更新绝不会冲突。

当 `curriculum/examples/<id>/` 在上游获得修正（如补充覆盖条目或修正勘误）时，你可以按需手动对比并挑取需要的改动：

```bash
diff -ru curriculum/examples/algorithms-princeton/ curriculum/algorithms-princeton/
```

如果向 `curriculum/<id>/coverage/` 合并了新增条目，运行以下命令把新条目补进你的进度文件（不会改动已有进度，也不会删除孤立条目）：

```bash
python3 scripts/learning_state.py progress-sync algorithms-princeton
python3 scripts/learning_state.py check
```

---

## 4. 定制个人偏好（`config/preferences.md`）

- 默认教学偏好只维护在 [`system/PROTOCOL.md`](../system/PROTOCOL.md) §5.2，合并上游时自动获得更新。
- 你自己的覆写与收尾开关放在 `config/preferences.md`（位于 `state/` 之外，允许直接手改；公开模板永不覆盖它）。
- 按 §5.2 条目名写覆写即可：
  - 关闭某条默认偏好：`- 关闭：看懂后先手写路线`
  - 改写某条默认偏好：`- 改写：先说有几处错 → 直接指出错在哪一行，但仍不代写最终答案`
  - 在 `### 新增` 下追加你的个人习惯或环境说明。
- 收尾开关说明：
  - `auto_commit_on_close: false`（默认关闭；设为 `true` 时收尾只本地提交本场学习记录，绝不自动 `git push`）。
  - `obsidian_close_reminder: false`（默认关闭）。

---

## 5. 维护者从私人仓向公开模板同步检查表

如果你在私有仓库中演化协议和脚本，准备回馈或同步到公开模板仓时，请按以下检查表执行：

1. **只同步“模板拥有”路径**：不带入任何“实例拥有”或“本地忽略”文件（`MEMORY.md`、`config/`、`state/*.json`、`learning-log/`、`materials/` 等）。
2. **检查覆盖文件与示例契约**：确认 `curriculum/examples/` 中不包含个人日期、个人答题原话、`learning-log/` 私人路径、`you_are_here` 标记或本机绝对路径。
3. **配置本地补充词表（不入库）**：在公开仓根目录创建 `.privacy-patterns.local`（已在 `.gitignore` 中，每行一条正则），放入你的本机用户名、学校域名或课程私密词项。
4. **运行隐私守卫与全套验证**：
   ```bash
   python3 scripts/check_public_safety.py
   python3 scripts/check_public_safety.py --staged
   python3 scripts/validate_gate_evidence.py --self-test
   python3 scripts/check_adapter.py --fixture-dir scripts/tests/fixtures/adapter_sample
   bash -n scripts/nightly-sync.sh
   python3 -B -m unittest discover -s scripts/tests -v
   python3 -B -m unittest tools/ipad-handwriting/test_read_current.py tools/ipad-handwriting/test_restart_script.py -v
   python3 scripts/materials.py check
   ```
5. **跨 Python 版本确认**：在 Python 3.9 与最新稳定版 Python 上均运行全部测试，确认无 3.10+ 专属语法残留，再推送到公开分支。

### 私人仓 ↔ 公开仓平台同步字段映射（维护者对照）

若维护者在私人仓库维护特定学校的平台脚本，向公开模板回馈通用改进时请对照下表保持脱敏与平台无关命名：

| 维度 | 私人仓常见写法 | 公开模板规范写法 |
|---|---|---|
| 课程清单绑定块（`sources.json` 顶层） | `canvas` | `platform`（含 `adapter`、`course_id`、`term_id`、`term_start`、`term_end`） |
| 清单条目来源类型（`items[].origin.kind`） | `canvas_file` / `canvas_link` | `platform_file` / `platform_link`（配合字符串型 `remote_id`） |
| 旧资料作废策略（`sources.json` 顶层 `policy`） | `supersede_new_canvas_ids_below` | `supersede_new_ids_below`（仅两边均为纯 ASCII 数字串时按整数比，否则跳过提醒）与 `supersede_before_date`（`YYYY-MM-DD`） |
| 本地同步缓存目录 | `materials/_canvas/*` | `materials/_sync/*`（`sync.lock`、`log/`、`deadlines.platform.json`） |
| 手填截止与线下已交事实源 | 直接写进 `materials/`（不进 git） | 实例文件 `config/deadlines.manual.json`（可进私有 git）；`materials/deadlines.json` 与 `materials/DEADLINES.md` 为合并后的生成视图 |
