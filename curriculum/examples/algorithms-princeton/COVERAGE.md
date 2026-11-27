# Algorithms Coverage Audit

## Audit Result

Source-inventory audit: **PASS**

学习进度见 `coverage/<unit-id>.md` 与根目录 `state/current.json`；本文件只保留 2026-07-31 来源审计快照，不维护个人完成状态。

这两个状态必须分开。PASS 只表示课程来源已经完整建立索引，不表示学习者已经接触或掌握任何内容。

## Reconciled Inventory

| Layer | Official count | Registered count | Result |
|---|---:|---:|---|
| Part I modules | 13 | 13 | PASS |
| Part II modules | 14 | 14 | PASS |
| Coursera videos, readings, assessments, and programming assignments | 200 | 200 | PASS |
| Required Coursera items | 187 | 187 | PASS |
| Explicit optional Coursera items | 13 | 13 | PASS |
| Princeton lecture PDFs | 26 | 26 | PASS |
| Physical slide pages | 1,421 | 1,421 | PASS |
| Empty extracted slide pages | 0 | 0 | PASS |
| Modules with an official slide source | 27 | 27 | PASS |

`00Intro.pdf` 同时映射到 Part I 和 Part II 的 Introduction；`65Reductions.pdf` 按页拆分映射到 Reductions 和 Intractability。因此模块映射后的讲义页单元数为 1,446，而物理 PDF 页数仍为 1,421。

## Source Units and Atomic Knowledge

课程内容采用两层防漏方式：

1. Coursera 的每个视频、阅读、练习和项目都是一个官方条目；
2. Princeton 官方讲义的每一页都是一个 source unit。

每个 source unit 内的定义、机制、证明、代码、复杂度结论和应用，会在该单元备课时提取为原子知识点。模块不能关闭，直到：

- 所有 required Coursera 条目均已覆盖；
- 所有映射的讲义页均已覆盖或被明确标为重复/课程管理信息；
- 原子知识点均有学习者输出和验收证据；
- 模块结束后的官方来源反向对账通过。

这避免把 1,421 页讲义全文复制进仓库，同时仍让每一页都有可追踪状态。

## Files

- 学习覆盖入口：`coverage/index.md`、`coverage/<unit-id>.md`（人工维护学习证据，刷新器不写入）
- 官方来源清单：`source-inventory/index.md`、`source-inventory/inventory.json`
- 机器审计结果：`source-inventory/AUDIT.json`；变更对账：`source-inventory/CHANGES.json`
- 历史来源快照与后续离线刷新分离：`source-inventory/` 由刷新脚本生成，不覆写 `coverage/` 下的学习覆盖定义
- 可重复生成脚本：`scripts/refresh-algorithms-coverage.sh`
- 解析和校验器：`scripts/build-algorithms-coverage.mjs`

跨会话只读取 `coverage/index.md` 和当前模块文件，避免因课程体量导致上下文膨胀。

## Remaining Access Boundary

Coursera 的完整视频正文、transcript 和 assignment specification 可能要求免费登录或加入课程。开始相应条目前必须重新打开官方内容：

- 能访问：将内容与已登记 source units 对账后教学；
- 无法访问：标记该条目 `blocked`，不得用猜测替代，也不得宣布模块完成。

因此系统能保证“没有被静默遗漏的官方条目”；它不能把当前无法访问的内容伪装成已经审计。
