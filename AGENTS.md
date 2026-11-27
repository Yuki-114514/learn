# 学习项目入口

本文件只负责分流，不含教学或记录规则。按本次会话要做的事选一条，只读那一条指到的东西。

## 首次使用（尚未初始化）

如果当前工作区还没有 `state/current.json` 或 `curriculum/registry.md`，说明这是一个尚未初始化的学习实例。请先运行：

```bash
python3 scripts/learning_state.py init
```

该命令会自动探测本机 IANA 时区并生成零课程初始状态、`config/preferences.md`、`curriculum/registry.md` 与 `MEMORY.md`（详见 `state/README.md`）。如需直接启用随仓示例课程，可加 `--course <example-id>`；否则直接按 `course-onboarding` 接入第一门课程。

## 学一门课

完整读取 `system/PROTOCOL.md`，按其中 §3 启动。

学习者分享手写草稿、公式推导或截图时，先核对图像内容；辨认不清的符号先向学习者确认，不把未核实的识别当作已通过证据。

## 其他工作

| 要做的事 | 从哪里开始 |
|---|---|
| 系统维护、审计、修改规则或脚本 | `system/PROTOCOL.md` |
| 接入新课程、阶段考核、课程项目启动 | `system/PROTOCOL.md` |
| 管理课程本地资料、平台同步与作业截止 | `scripts/materials.py` 与 `docs/ADAPTER-GUIDE.md`（规则见 `system/PROTOCOL.md` §12） |
| 看一下手写（可选，仅 macOS） | `tools/ipad-handwriting/read-current.py`（规则见 `system/PROTOCOL.md` §11） |
| Obsidian 工具轨道短会话 | `system/PROTOCOL.md` §3 的简化启动例外 |
| 学习者要看进度或做复盘 | `MEMORY.md`，需要细节时再读 `system/PROTOCOL.md` |
