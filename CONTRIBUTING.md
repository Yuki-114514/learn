# 贡献指南

欢迎向本公开模板仓库提交问题报告、协议改进、脚本修复、脱敏示例课程契约以及开源学习平台适配器。提交前请先阅读以下边界与验证要求。

---

## 一、适合提交的贡献

- **协议与技能改进**：优化 `system/PROTOCOL.md`、`.claude/skills/`、`.agents/skills/` 中的教学纪律、证据规则或文档清晰度。
- **脚本修复与测试**：改进 `scripts/` 下的状态引擎、资料清单、平台同步、截止管理、门控校验或隐私守卫，并补充离线单元测试。
- **公开课示例契约**：向 `curriculum/examples/<course-id>/` 补充来源可核验、结构完整的公开课契约与覆盖索引（不含个人学习记录）。
- **学习平台适配器与文档**：补充遵循 Adapter Protocol v1（见 `docs/ADAPTER-GUIDE.md`）的通用参考适配器、脱敏合成夹具及文档勘误。

---

## 二、严禁提交的内容（红线）

请始终遵守 [docs/UPGRADE.md](./docs/UPGRADE.md) 的模板/实例归属边界，**绝不提交**以下内容：

1. **个人实例与本地工作目录**：`MEMORY.md`、`config/**`、`state/*.json`、`state/*.jsonl`、`state/progress/**`、`state/details/**`、`learning-log/**`、`curriculum/registry.md`、`notes/**`、`plans/**`、`inspiration/**`、`.kilo/**`、`.obsidian/**`、`.tmp.drivedownload/**`、`.tmp.driveupload/**`。
2. **凭据与隐私信息**：任何 API Token、Cookie、密码、带签名的临时下载链接（如 `verifier=` / `access_token=`）、本机家目录路径或个人真实邮箱/学号/姓名。
3. **受版权或学术诚信保护的材料**：教材或讲义 PDF/PPT/DOC 原件、未授权镜像以及课程作业解答。

---

## 三、开发与提交约定

- **零第三方 Python 依赖 + Python 3.9 兼容**：`scripts/` 下的全部核心与同步脚本仅使用 Python 3.9+ 标准库；请避免使用 Python 3.10+ 专属语法（如 `X | Y` 类型注解、`match`/`case`）。
- **保持符号链接有效**：不要破坏根目录 `CLAUDE.md -> AGENTS.md` 及全部 9 个 `.agents/skills/*`（含 `learn`）指向 `../../.claude/skills/*` 的相对符号链接。
- **纯离线测试**：所有单测与合规检查必须完全离线、可重复，严禁在测试中访问真实学校平台或依赖真实凭据；未经实机/真实平台验证的能力须在文档中如实标注。
- **原子提交（Conventional Commits）**：每次提交只做一件事，主题行使用祈使语气且不超过 72 字符（如 `fix(state): handle empty local materials field`）。

---

## 四、PR 前必跑校验清单

在本地提交与发起 Pull Request 前，请按顺序运行并确认全部通过：

```bash
# 1. 隐私与模板卫生守卫（全仓 + 暂存区）
python3 scripts/check_public_safety.py
python3 scripts/check_public_safety.py --staged

# 2. 硬门控自测与资料清单校验
python3 scripts/validate_gate_evidence.py --self-test
python3 scripts/materials.py check

# 3. 适配器离线样本合规校验与脚本语法检查
python3 scripts/check_adapter.py --fixture-dir scripts/tests/fixtures/adapter_sample
bash -n scripts/nightly-sync.sh
bash -n tools/ipad-handwriting/build.sh tools/ipad-handwriting/install.sh \
  tools/ipad-handwriting/启动手写共享.command tools/ipad-handwriting/重启iPad.command

# 4. 全量离线单元测试（建议同时在 Python 3.9 与最新稳定版运行）
python3 -B -m unittest discover -s scripts/tests -v
python3 -B -m unittest tools/ipad-handwriting/test_read_current.py \
  tools/ipad-handwriting/test_restart_script.py -v
```

### 额外检查（按改动类型）

- **新增/修改 `curriculum/examples/<id>/`**：确认无个人学习日期、个人作答原话、`learning-log/` 个人路径、`you_are_here` 标记或本机绝对路径，并在独立临时克隆中验证 `python3 scripts/learning_state.py init --course <id>` 与 `check` 均通过。
- **新增/修改平台适配器**：确认仅通过环境变量读取凭据、剥离分数/评语/题面且不持久化签名 URL，并提供脱敏合成夹具通过 `scripts/check_adapter.py`。
