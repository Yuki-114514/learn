# Stanford CS144 Coverage Audit

## Audit Result

Official checkpoint inventory: **PASS**

Current-module atomic expansion (`stanford-cs144.check0`): **PASS**

Whole-course atomic expansion: **PENDING BY MODULE**

Learning completion: **NOT STARTED**

这些状态必须分开。当前已对账 Fall 2025 的 8 个官方 checkpoint，并完整展开即将开始的 Checkpoint 0；后续模块尚未开始前，不提前把标题猜成原子知识点。

## Reconciled Inventory

| Layer | Official count | Registered count | Result |
|---|---:|---:|---|
| Fall 2025 checkpoints | 8 | 8 | PASS |
| Official checkpoint PDFs | 8 | 8 | PASS |
| Checkpoint 0 handout top-level sections | 7 | 7 | PASS |
| Checkpoint 0 project artifacts | 2 | 2 | PASS |
| Checkpoint 0 mapped automated-test groups | 3 | 3 | PASS |
| Future-checkpoint atomic concepts | not yet expanded | not yet expanded | PENDING |

## Source and Learning Boundaries

- 官方课程站与 Fall 2025 PDF 用于证明顺序、名称、内容和依赖。
- 本地 `minnow` starter 用于证明当前代码、接口和测试入口，不单独证明完整官方大纲。
- Checkpoint 0 的 SUNet/SMTP 实操对外部自学者不可用，显式标为 blocked；HTTP、socket 和可靠字节流概念仍可用官方材料与本地平行实验验收。
- 官方 handout 明确禁止查看或提交他人/AI 生成的解决方案，因此教学只提供概念、平行示例、诊断与代码审查，不代写核心实现。
- 模块只有在 required source units、原子概念、项目测试和学习者输出都通过后才能关闭。

## Files

- 全课程索引：`coverage/index.md`
- 当前模块：`coverage/stanford-cs144.check0.md`
- 单模块约定：`coverage/<unit-id>.md`

跨会话只读取本文件、`coverage/index.md` 和当前模块文件；到达下一个 checkpoint 前，先从对应官方 PDF 展开其完整 source units 和原子知识点。
