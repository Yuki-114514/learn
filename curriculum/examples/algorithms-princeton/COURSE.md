# Princeton Algorithms, Part I and II

> 随仓示例课程契约（模板拥有，只读参照）。启用时复制到 `curriculum/algorithms-princeton/` 再按本机路径配置。

## Identity

- Course ID: `algorithms-princeton`
- Official title: Algorithms, Part I / Algorithms, Part II
- Provider / institution: Princeton University / Coursera
- Instructors / authors: Robert Sedgewick and Kevin Wayne
- Primary outline: 当前 Coursera Part I 和 Part II 模块顺序
- Reference curriculum: Algorithms, 4th Edition booksite
- Version snapshot: 官方网页于 2026-07-31 核验
- Contract state: ready
- Local materials: `algorithms/`
- Coverage audit: `curriculum/algorithms-princeton/COVERAGE.md`
- Learning coverage index: `curriculum/algorithms-princeton/coverage/index.md`
- Generated source inventory: `curriculum/algorithms-princeton/source-inventory/index.md`（来源刷新不覆盖学习进度）

## Official Sources

| Source | What it proves | Verified on |
|---|---|---|
| https://www.coursera.org/learn/algorithms-part1 | Part I 当前有 13 个模块，覆盖基础数据结构、排序和查找；给出模块与 programming assignment 顺序 | 2026-07-31 |
| https://www.coursera.org/learn/algorithms-part2 | Part II 当前有 14 个模块，覆盖图和字符串算法及复杂性主题；给出模块与 programming assignment 顺序 | 2026-07-31 |
| https://algs4.cs.princeton.edu/lectures/ | 23 个官方讲次的顺序、主题和讲义链接；适用于自学 | 2026-07-31 |
| https://algs4.cs.princeton.edu/home/ | 教材网站的六章结构、代码、练习、讲义和 programming assignments 定位 | 2026-07-31 |
| https://github.com/kevin-wayne/algs4 | 《Algorithms, 4th Edition》官方 Java 参考实现与工具库 | 2026-07-31 |

Coursera 模块顺序是本课程的教学顺序。Booksite 的教材章节和 23 个讲次用于解释、补充阅读和练习映射，不替换 Coursera 顺序。

## Scope and Learning Outcomes

完成 Part I 和 Part II 后，学习者应能够：

1. 从 API、表示、不变量、算法和客户端应用五个层次理解数据结构；
2. 使用实验和数学模型分析时间、空间以及增长数量级；
3. 实现并比较课程中的核心数据结构和算法；
4. 根据输入特征、正确性与性能约束选择算法；
5. 将算法迁移到未见过的问题；
6. 独立完成课程 programming assignments，并解释设计取舍。

## Entry Prerequisites

| Prerequisite | Required level | Diagnostic |
|---|---|---|
| Java 基础语法、数组、类和方法 | M3 | 编译并解释一个小型状态型 Java 类 |
| 基本离散数学与对数直觉 | M2 | 解释常见增长数量级的相对趋势 |
| 调试与命令行基础 | M2 | 能根据编译器或测试输出定位失败阶段 |

缺口可以通过 `bridge` 单元补齐，不改变官方课程模块顺序。

## Ordered Official Outline

### Part I

| Unit ID | Official module | Type | Required mastery | Project at this point |
|---|---|---|---|---|
| `alg-p1.m00` | Course Introduction | lecture | M2 | Hello, World |
| `alg-p1.m01` | Union–Find | lecture | M4 | Percolation |
| `alg-p1.m02` | Analysis of Algorithms | lecture | M4 | — |
| `alg-p1.m03` | Stacks and Queues | lecture | M4 | Deques and Randomized Queues |
| `alg-p1.m04` | Elementary Sorts | lecture | M4 | — |
| `alg-p1.m05` | Mergesort | lecture | M4 | Collinear Points |
| `alg-p1.m06` | Quicksort | lecture | M4 | — |
| `alg-p1.m07` | Priority Queues | lecture | M4 | 8 Puzzle |
| `alg-p1.m08` | Elementary Symbol Tables | lecture | M4 | — |
| `alg-p1.m09` | Balanced Search Trees | lecture | M4 | — |
| `alg-p1.m10` | Geometric Applications of BSTs | lecture | M4 | Kd-Trees |
| `alg-p1.m11` | Hash Tables | lecture | M4 | — |
| `alg-p1.m12` | Symbol Table Applications | lecture | M4 | — |

### Part II

| Unit ID | Official module | Type | Required mastery | Project at this point |
|---|---|---|---|---|
| `alg-p2.m00` | Introduction | lecture | M2 | — |
| `alg-p2.m01` | Undirected Graphs | lecture | M4 | — |
| `alg-p2.m02` | Directed Graphs | lecture | M4 | WordNet |
| `alg-p2.m03` | Minimum Spanning Trees | lecture | M4 | — |
| `alg-p2.m04` | Shortest Paths | lecture | M4 | Seam Carving |
| `alg-p2.m05` | Maximum Flow and Minimum Cut | lecture | M4 | Baseball Elimination |
| `alg-p2.m06` | Radix Sorts | lecture | M4 | — |
| `alg-p2.m07` | Tries | lecture | M4 | — |
| `alg-p2.m08` | Substring Search | lecture | M4 | Boggle |
| `alg-p2.m09` | Regular Expressions | lecture | M4 | — |
| `alg-p2.m10` | Data Compression | lecture | M4 | Burrows–Wheeler |
| `alg-p2.m11` | Reductions | lecture | M4 | — |
| `alg-p2.m12` | Linear Programming (optional) | lecture | M3 | — |
| `alg-p2.m13` | Intractability | lecture | M4 | — |

## Programming Assignments and Gates

| Project ID | Official position | Start gate | Completion evidence |
|---|---|---|---|
| `alg-p1.hello` | Course Introduction | Java 与命令行起点诊断完成；当前 specification 的必修性待核对 | 本地编译和运行通过，能解释程序入口与依赖 |
| `alg-p1.percolation` | Union–Find | `alg-p1.m01` 达到 M3；能陈述 UF API 与表示不变量 | 官方测试或等价测试通过；能解释模型、复杂度和 backwash 等边界 |
| `alg-p1.deques` | Stacks and Queues | `alg-p1.m03` 达到 M3 | 功能、迭代器、异常和性能要求通过 |
| `alg-p1.collinear` | Mergesort | `alg-p1.m05` 达到 M3 | 正确性与复杂度要求通过；能解释排序如何消除重复 |
| `alg-p1.8puzzle` | Priority Queues | `alg-p1.m07` 达到 M3 | A* 行为与测试通过；能解释优先级、可解性与搜索状态 |
| `alg-p1.kdtrees` | Geometric Applications of BSTs | `alg-p1.m10` 达到 M3 | 范围和最近点查询通过；能比较 brute force 与 k-d tree |
| `alg-p2.wordnet` | Directed Graphs | `alg-p2.m02` 达到 M3 | SAP/WordNet 测试通过；能解释 DAG 约束 |
| `alg-p2.seam` | Shortest Paths | `alg-p2.m04` 达到 M3 | 能量、seam 搜索和删除行为通过 |
| `alg-p2.baseball` | Maximum Flow and Minimum Cut | `alg-p2.m05` 达到 M3 | elimination 与证书验证通过 |
| `alg-p2.boggle` | Substring Search | `alg-p2.m08` 达到 M3 | 字典与棋盘搜索正确，性能要求通过 |
| `alg-p2.burrows` | Data Compression | `alg-p2.m10` 达到 M3 | transform/inverse 与 move-to-front round trip 通过 |

项目正式开始前，还必须取得对应学期的官方 specification 和测试入口。不得仅凭项目名称生成替代题目。Hello, World specification 页面同时标记 “UNDER CONSTRUCTION” 和 optional，与 Coursera 模块列表存在冲突；核对前不把它作为课程完成硬门槛。

## Local Material Layout

个人当前停止点与练习证据由 `state/current.json`、`state/progress/algorithms-princeton.json` 和 `learning-log/` 维护，不写在本契约中。本地资料登记在 `curriculum/algorithms-princeton/sources.json`：

| Official unit | Suggested local path | Notes |
|---|---|---|
| 通用参考实现 | `algorithms/algs4/` | 独立 Git 仓库（`kevin-wayne/algs4`）；不在根仓库重复追踪 |
| 作业资源 | `algorithms/resources/<assignment>/` | 各项目启动前下载对应的官方 specification 和测试数据 |
| 来源清单 | `curriculum/algorithms-princeton/source-inventory/` | 按需运行 `scripts/refresh-algorithms-coverage.sh` 生成，不覆写 `coverage/` |

## Assessment and Completion Standard

- 所有非 optional 模块至少达到 M4；
- 所有列出的 programming assignments 由学习者独立完成并通过测试，达到 M5；
- 对核心算法进行跨主题综合选择与复杂度说明；
- Part I、Part II 各完成一次综合迁移评估；
- 课程结束后进行抽样延迟复测，核心主题达到 M6；
- optional Linear Programming 不作为完成课程的硬性门槛，但完成时仍按 M3 验收。

## Entry Point

- 默认起点为 `alg-p1.m00` Course Introduction，先做 Java 与命令行起点诊断；
- 起点诊断等个人进度仅在 `state/current.json` 及对应学习日志中维护，不写回本契约。

## Known Gaps and Uncertainties

- Coursera 视频正文、transcript 和部分作业材料可能需要免费登录课程页面；无法访问时必须阻塞相应条目；
- Hello, World specification 的必修性在官方页面与模块列表之间存在冲突；
- 当前课程网页可能继续更新，项目启动前需重新核对对应页面；
- 全部 27 个模块、200 个 Coursera 官方条目和 1,421 个 Princeton 讲义页已建立可审计覆盖索引，来源变化可通过 `scripts/refresh-algorithms-coverage.sh` 生成到 `source-inventory/` 对账。

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-07-31 | 按 Coursera Part I/II 与 Princeton booksite 官方网页固化 13+14 模块、项目节点及 27 模块覆盖索引 | Coursera Part I/II 与 Princeton 官方课程页 |
| template | 将自动刷新产物分离至 `source-inventory/`，与学习覆盖 `coverage/` 解耦 | `scripts/build-algorithms-coverage.mjs` |
