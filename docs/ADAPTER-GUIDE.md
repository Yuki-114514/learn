# 大学学习平台同步与适配器编写指南

本指南说明如何将任何高校学习平台（Canvas、Blackboard、Moodle、超星、雨课堂、学堂在线或校内自研平台）接入本学习系统的资料同步与作业截止流水线，也提供零 API 的纯手动方案。

---

## 一、安全红线（必读）

> **重要安全警告**
> 1. `config/platform.json` 中的 `command` 字段会作为本地可执行命令运行（`subprocess.run`）。**只运行你自己编写或完整审计过的适配器程序**，切勿直接配置来历不明的脚本或二进制文件。
> 2. **编码代理（Antigravity / Claude Code / Codex 等）不得索要、代填、保存或回显你的平台令牌、Cookie 或密码。** 凭据只能由学习者本人在自己的终端中通过环境变量或系统钥匙串配置。
> 3. 绝不把令牌、密码、Cookie 或带签名的临时下载链接写入 `config/platform.json`、`curriculum/<课>/sources.json`、`materials/deadlines.json` 或任何 git 提交中。

---

## 二、两种使用方式速览

### 方式 1：零 API 纯手动路径（不依赖学校平台）

如果学校平台没有开放 API，或你只想手动管理少量课程，不需要配置 `config/platform.json`：

```bash
# 1. 归档本地教材/讲义进 materials/（自动校验 SHA-256，不入 git）
python3 scripts/materials.py add linear-algebra /path/to/slides.pptx --category 讲义 --title "第 1 讲 线性方程组"

# 2. 登记缺件（例如老师指定但尚未获取的教材）
python3 scripts/materials.py want linear-algebra --category 教材 --title "Linear Algebra 5e" --note "作业题源"

# 3. 手填作业截止（事实源保存在可入私有 git 的 config/deadlines.manual.json）
python3 scripts/deadlines.py add linear-algebra --name "HW1" --due "2026-09-20T23:59:00+08:00"
python3 scripts/deadlines.py render --write

# 4. 完成一项手动作业后标记 done 并重新渲染
python3 scripts/deadlines.py done linear-algebra m1
python3 scripts/deadlines.py render --write

# 5. 可选：把本地 Office 文件转 PDF 并生成总览
python3 scripts/convert_materials.py --backend libreoffice
python3 scripts/materials.py status --write
```

- **为什么手填截止保存在 `config/deadlines.manual.json`？** 因为 `materials/` 被 `.gitignore` 忽略；把事实源放在 `config/deadlines.manual.json` 可随私有仓库备份、换机不丢失。`materials/deadlines.json` 与 `materials/DEADLINES.md` 是由 `deadlines.py render --write` 合并平台缓存与手填源文件得出的生成视图，同时供 `learning_state.py resume` 与 `panel` 消费。

### 方式 2：接入学校平台（通用核心 + 可插拔适配器）

本仓库将**平台无关核心**与**平台专属适配器**解耦：

- **核心流水线（模板仓库提供，随上游更新）**：
  - `scripts/download_guard.py`：仅 HTTPS + 域名白名单 + 跨主机重定向剥离 `Authorization`/`Cookie` + 200 MiB 上限 + 拒 HTML 登录页 + `%PDF-` 魔数校验 + `os.link` 独占落盘（保护本地手写批注）。
  - `scripts/platform_sync.py`：按学期起止日期识别本学期（重叠学期拒绝猜测）、完整文件通道隔离（`files`、`folders`、`discussion_topics` 及所有 `folder:*` 均无报错才允许标 `missing_remote`）、5 类自动分类、策略作废、同名替换与版本历史、SHA-256 去重、并发锁（`materials/_sync/sync.lock`）、未接入课程提醒（`unregistered`）。
  - `scripts/deadlines.py`：拉取本学期作业截止并剥离分数/评语/题面、合并 `config/deadlines.manual.json` 与本地“已线下提交”标记、全课失败时不覆盖旧快照。
  - `scripts/convert_materials.py`：可插拔 Office 转 PDF（`macos-office` / `libreoffice` / `none`）、staging 超时保护、非阻塞转换锁（`materials/_sync/convert.lock`，冲突退出码 `2`）、写回清单前加 `sync_lock` 重读，以及页数/可见幻灯片数/非空白抽检与 3 次失败停止重试。
  - `scripts/nightly-sync.sh`：夜间无界面串联脚本（同步或转换遇锁冲突退出码 `2` 时立即中止）。
- **适配器（官方参考实现或学习者自写）**：
  - 随仓附带标准 Canvas LMS REST 参考适配器：`scripts/adapters/canvas_rest.py`（单元测试用合成离线夹具；另在作者所在学校的 Canvas 上做过只读实测，范围见第三节）。
  - 学习者自写的本校适配器放在实例目录 `config/adapters/<school>.py`（不限语言，任何可执行程序均可），合并上游模板更新时零冲突。

---

## 三、开箱配置：Canvas REST 参考适配器

> **当前验证状态**：`scripts/adapters/canvas_rest.py` 除合成离线夹具与单元测试外，2026-12-02 在作者所在学校的 Canvas 上用学生个人令牌做过一次只读实测：课程与学期识别、干跑、单课同步并下载 3 份 PDF、作业截止拉取、总览与开场面板均正常，落盘的清单与截止文件里没有令牌或带签名链接。**只验证了这一所学校的一个学期**，未覆盖加锁文件、超大文件、Office 转 PDF 与夜间定时运行；其他学校的权限设置、目录结构和下载域名可能不同，首次接入本校 Canvas 前请务必按第六节在自己终端先执行干跑与单课冒烟验证。

如果你的学校使用标准 Canvas LMS（且允许学生生成 Personal Access Token）：

1. 复制配置模板到实例路径（不提交敏感值）：
   ```bash
   cp system/platform.template.json config/platform.json
   ```
2. 编辑 `config/platform.json`，将 `base_url` 与 `allowed_download_hosts` 改为本校域名（不要写令牌）：
   ```json
   {
     "schema_version": 1,
     "adapter": "canvas-rest",
     "command": ["python3", "scripts/adapters/canvas_rest.py"],
     "base_url": "https://lms.example.com",
     "allowed_download_hosts": ["lms.example.com", "files.example.com"],
     "token_env": "CANVAS_API_TOKEN",
     "converter": {
       "backend": "auto"
     }
   }
   ```
3. 在你自己的终端中设置环境变量（**不要把真实令牌粘贴给 AI 代理或写入仓库文件**）：
   ```bash
   export CANVAS_API_TOKEN="<token>"
   ```
4. 在对应课程的 `curriculum/<course-id>/sources.json` 中填入 `"platform"` 绑定（`adapter: "canvas-rest"`、`course_id`、`term_id`、`term_start`、`term_end`），然后按第六节执行冒烟测试。

> **已知限制（各高校策略不同，待核）**：部分高校的 Canvas 站点会关闭学生自助生成 Personal Access Token 的权限，或要求走校内统一身份认证 Cookie。若本校未开放个人令牌，可按第五节编写对接本校登录态或本地代理的适配器，或直接使用方式 1 的纯手动路径。

### 平台作业的“已线下提交”标记

对于平台看不到纸质上交状态的作业，可按平台返回的 `remote_id` 在本地打标（写入 `config/deadlines.manual.json`）：

```bash
python3 scripts/deadlines.py mark-offline <course-id> <remote_id> --note "纸质作业已当堂提交"
python3 scripts/deadlines.py render --write
# 如需撤销：
python3 scripts/deadlines.py mark-offline <course-id> <remote_id> --undo
```

---

## 四、Adapter Protocol v1 协议规范

核心引擎按 `config/platform.json` 的 `command` 拉起子进程，并传入 `--config <config/platform.json>`。适配器将结果以单个 UTF-8 JSON 对象输出到标准输出：

| 子命令 | 参数 | 标准输出 JSON Schema（退出码 `0`） |
|---|---|---|
| `capabilities` | `--config <path>` | `{"protocol_version": 1, "adapter": "<slug>", "supports_download_cmd": true\|false, "channels": ["files", ...]}` |
| `courses` | `--config <path>` | `{"courses": [{"remote_id": "<str>", "name": "<str>", "term": {"id": "<str>", "name": "<str>", "start_at": "<ISO>", "end_at": "<ISO>"}}]}` |
| `materials` | `--config <path> --course-ref <id>` `[--ignore-channel <name>]...` | `{"channels": {"<name>": {"status": "ok"\|"error"\|"restricted"\|"ignored", "count": 0, "error": "..."}}, "files": [{"remote_id": "<str>", "title": "<str>", "size": 123, "folder": "<str>", "locked": false, "page_url": "https://...", "download_url": null, "updated_at": "<ISO>"}], "links": [{"remote_id": "<str>", "title": "<str>", "url": "https://..."}], "referenced_file_ids": ["<str>"]}` |
| `download` *(可选)* | `--config <path> --course-ref <id> --file-ref <id> --dest <tmp_path>` | 将文件字节写入 `<tmp_path>` 后输出 `{"ok": true, "size": <int>}`；核心引擎随后统一做扩展名、上限、非 HTML、PDF 魔数、SHA-256 与独占 `os.link` 校验 |
| `assignments` | `--config <path> --course-ref <id>` | `{"assignments": [{"remote_id": "<str>", "name": "<str>", "published": true, "due_at": "<ISO\|null>", "lock_at": "<ISO\|null>", "submission_state": "unsubmitted"\|"submitted"\|"graded"\|"unknown", "submitted_at": "<ISO\|null>", "offline": false, "url": "https://..."}]}` |

### 关键约定与隐私红线

1. **ID 统一为字符串**：`remote_id` 与 `term.id` 统一用字符串。
2. **旧资料作废策略（`sources.json` 的 `policy`）**：
   - `policy.supersede_new_ids_below` **仅在 `remote_id` 与阈值两边都是纯 ASCII 数字串时按整数比较**（如 `"9" < "10"`）；只要任一方不是纯数字串（例如 UUID 或字母编号），该规则**不会按字典序比较**，而是跳过并输出提醒，此时请改用 `policy.supersede_before_date`（`YYYY-MM-DD`）。
3. **失败与重试**：适配器遇到错误时退出非 `0` 并输出 `{"error": "<短摘要>", "transient": true|false}`（核心最多保留 160 字符，仅在 `transient: true` 或超时时自动重试 1 次）。通道查询失败必须写入 `channels.<name>.status = "error"`，绝不能冒充空列表，防止核心误将已有文件标成 `missing_remote`。
4. **隐私红线**：
   - `assignments` **严禁**返回 `score`、`grade`、`comments`、`submission_comments`、`description`、`points_possible`；
   - 持久化字段（`page_url`、`links[].url`、`assignments[].url`、错误摘要）严禁包含 `Bearer` 令牌、Cookie、`verifier=` 或 `access_token=` 签名参数；
   - 建议优先实现 `download` 子命令（`supports_download_cmd: true` 且 `materials` 返回 `download_url: null`），使临时签名下载链接绝不离开适配器进程内存。

---

## 五、用 AI Agent 为本校平台编写适配器

你可以用编码代理（如 Antigravity / Claude Code / Codex 等）在实例目录 `config/adapters/<school>.py` 编写本校适配器：

### 第 1 步：准备脱敏 JSON 样本

在浏览器开发者工具（Network 面板）中，各保存 1 份课程列表、资料列表和作业列表的接口响应 JSON，并**先手动删除所有 Cookie、Authorization 头、学号、姓名与成绩字段**，再放到本地临时目录（不要提交进 git）。

### 第 2 步：把需求交给 AI Agent（提示词模板）

> 请阅读 `docs/ADAPTER-GUIDE.md` 第四节的 Adapter Protocol v1 规范，以及参考实现 `scripts/adapters/canvas_rest.py`。
> 我把本校学习平台脱敏后的 3 份接口响应样本放在 `tmp/lms-samples/`。请在 `config/adapters/my_school.py` 编写一个适配器（零第三方依赖），实现 `capabilities`、`courses`、`materials`、`assignments` 和 `download` 子命令：
> - 令牌/凭据仅从 `config/platform.json` 的 `token_env` 环境变量读取，不要向我索要或写入任何真实令牌；
> - 严禁返回分数、评语、题面或带签名参数的持久化链接；
> - 同时在 `tmp/my_school_fixtures/` 生成一组合成离线夹具与单元测试，并运行 `python3 scripts/check_adapter.py` 验证通过。

### 第 3 步：运行离线合规自检

```bash
# 1. 校验合成录制夹具
python3 scripts/check_adapter.py --fixture-dir scripts/tests/fixtures/adapter_sample

# 2. 用 mock 环境变量或测试配置校验可执行适配器
python3 scripts/check_adapter.py --config config/platform.json --test-download <file_ref>
```

---

## 六、用户自跑真实平台冒烟清单（代理不代执行）

完成配置并在自己的终端导出环境变量后，请由本人按顺序验证：

1. **干跑检查（不下载、不写文件）**：
   ```bash
   python3 scripts/platform_sync.py
   ```
   确认本学期课程识别正确、`unregistered` 列表合理、各通道状态正常。
2. **单课试同步**：
   ```bash
   python3 scripts/platform_sync.py --apply --course <course-id>
   ```
3. **拉取截止并刷新总览**：
   ```bash
   python3 scripts/deadlines.py sync --write
   python3 scripts/materials.py status --write
   python3 scripts/materials.py check
   ```
4. **隐私复核**：人工抽查 `curriculum/<course-id>/sources.json` 与 `materials/deadlines.json`，确认不含令牌、带签参数、分数、评语或题面。
5. **开场面板联动**：运行 `python3 scripts/learning_state.py panel --format text`，确认近期截止正常显示。

---

## 七、Office 转 PDF 与夜间无界面定时运行

### 1. Office 转 PDF 后端选择

在 `config/platform.json` 的 `converter.backend` 或命令行 `--backend` 指定：

- `macos-office`（macOS 优先推荐）：调用本机 Microsoft PowerPoint / Word 沙盒导出，排版还原度最高（受本机 Office 安装与 macOS 沙盒授权影响，内置 30 秒 staging 超时保护）。
- `libreoffice`（Linux / WSL / 无 Office 的 macOS 可显式启用）：使用隔离临时配置的 `soffice --headless --convert-to pdf`。**验证状态与已知限制**：该后端目前**仅通过模拟单元测试验证，未经跨平台实机批量验证**；LibreOffice 导出含 SmartArt 的 PPTX 曾出现元素错位，使用该后端时建议抽查关键图表页。
- `none`：跳过转换。
- 无论哪种后端，都会校验 `pdfinfo` 页数（`.pptx` 核对可见幻灯片数）及 `pdftoppm` 首/中页非空白；连续失败 3 次自动标为 `convert_abandoned`，在 `materials/STATUS.md` 提示人工处理。

### 2. 定时运行 `scripts/nightly-sync.sh`

`scripts/nightly-sync.sh` 无需图形界面，按序执行：平台同步（或手动截止渲染）→ 截止更新 → Office 转 PDF → `materials/STATUS.md` → `materials.py check`。

- **Linux / WSL `crontab` 示例（每晚 23:30 运行，静默记录日志）**：
  ```cron
  30 23 * * * CANVAS_API_TOKEN="$CANVAS_API_TOKEN" /path/to/my-learn/scripts/nightly-sync.sh >> /path/to/my-learn/tmp/nightly-sync.log 2>&1
  ```
  > 如需在 cron 中安全读取凭据，建议从权限 `0600` 的本机环境文件或系统密钥环加载，不要把明文令牌直接写进 crontab。

- **macOS `launchd` 思路**：在 `~/Library/LaunchAgents/` 建一个 `.plist`，`ProgramArguments` 指向 `/path/to/my-learn/scripts/nightly-sync.sh`，设置 `StartCalendarInterval`（例如每日 23:30），配合本机钥匙串（`security find-generic-password`）在包装脚本中导出环境变量。

- **AI Agent 定时任务提示词（无变化安静、有变化简报）**：
  > 运行 `scripts/nightly-sync.sh`，随后检查 `materials/STATUS.md` 与本次同步日志：若无新增资料、无通道错误、无未来 3 天内新截止，则保持安静（仅回一句无变化）；若有新增资料、转换失败或临近截止，仅输出一份简短变更清单（文件名、PDF 路径与截止时间）。
