# Curriculum Contracts

这里保存课程契约模板、随仓示例以及学习者自己的实例课程目录。

## 模板与实例边界

- `curriculum/templates/`（模板拥有）：新课程契约模板 `COURSE.md` 与实例注册表模板 `registry.md`。
- `curriculum/examples/`（模板拥有，只读参照）：随仓附带的 4 个完整示例，用来展示公开课契约、覆盖表、能力轨道与工具轨道的写法：
  - `curriculum/examples/stanford-cs144/` — Stanford CS 144: Introduction to Computer Networking
  - `curriculum/examples/algorithms-princeton/` — Princeton Algorithms, Part I and II
  - `curriculum/examples/engineering-workflow/` — Engineering Workflow and Systems Practice（非官方能力轨道）
  - `curriculum/examples/obsidian/` — Obsidian Note Workflow（非官方工具轨道）
- `curriculum/registry.md` 与 `curriculum/<course-id>/`（实例拥有，模板仓不跟踪）：学习者初始化实例后生成自己的 `registry.md`；需要接入自己的课程或启用某门示例课时，新建或从 `curriculum/examples/<id>/` 复制到 `curriculum/<id>/` 再编辑本地路径与 `sources.json`，这样升级模板时不会产生合并冲突。

## 设计原则

- 每门课程拥有稳定、唯一的 `course-id`。
- 每门课程使用独立目录：`curriculum/<course-id>/COURSE.md`。
- `registry.md` 只负责发现课程，不复制完整大纲。
- `COURSE.md` 与 `coverage/` 只保存课程本身的稳定定义，不保存个人学习进度。
- 个人进度写入 `state/current.json` 与 `state/progress/<course>.json`，复习写入 `state/reviews.json`，`MEMORY.md` 从中生成；详细证据写入 `learning-log/`。
- 新课程从 `templates/COURSE.md` 创建；资料清单保存在 `curriculum/<course-id>/sources.json`。

课程数量增加时，只读取当前课程的契约。只有存在明确先修关系时，才额外读取其他课程。

## 接入完成的最低标准

课程只有满足以下条件，才能从 `onboarding` 进入 `ready`：

1. 官方名称和来源已核验（无官方课程采用 AI 生成大纲时，已核验官方文档/规范/教材或目标仓库并经学习者确认，标明 `Outline origin: ai-generated`）；
2. 版本、学期或来源核验日期已记录；
3. 有序大纲已从可靠来源固化（AI 生成大纲经学习者确认固化）；
4. 已创建覆盖清单，至少首模块已展开到原子概念与验收项（官方课程需对账官方模块、视频、阅读、练习、测验和项目）；
5. 作业和项目节点已记录；
6. 本地材料与缺失项已映射（并登记到 `sources.json`）；
7. 每个核心节点有学习目标或可验收产出；
8. 课程完成标准已定义。
