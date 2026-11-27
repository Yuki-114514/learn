# Princeton Algorithms, Part I and II

## Identity

- Course ID: `algorithms-princeton`
- Official title: Algorithms, Part I / Algorithms, Part II
- Provider / institution: Princeton University / Coursera
- Instructors / authors: Robert Sedgewick and Kevin Wayne
- Primary outline: 当前 Coursera Part I 和 Part II 模块顺序
- Reference curriculum: Algorithms, 4th Edition booksite
- Version snapshot: 官方网页于 2026-07-31 核验
- Contract state: active
- Local materials: `algorithms/`
- Coverage audit: `curriculum/algorithms-princeton/COVERAGE.md`
- Generated module index: `curriculum/algorithms-princeton/coverage/index.md`

## Official Sources

| Source | What it proves | Verified on |
|---|---|---|
| https://www.coursera.org/learn/algorithms-part1 | Part I 当前有 13 个模块，覆盖基础数据结构、排序和查找；给出模块与 programming assignment 顺序 | 2026-07-31 |
| https://www.coursera.org/learn/algorithms-part2 | Part II 当前有 14 个模块，覆盖图和字符串算法及复杂性主题；给出模块与 programming assignment 顺序 | 2026-07-31 |
| https://algs4.cs.princeton.edu/lectures/ | 23 个官方讲次的顺序、主题和讲义链接；适用于自学 | 2026-07-31 |
| https://algs4.cs.princeton.edu/home/ | 教材网站的六章结构、代码、练习、讲义和 programming assignments 定位 | 2026-07-31 |
| `algorithms/algs4/README.md` | 本地仓库是《Algorithms, 4th Edition》的 Java 算法源码，并明确供 Coursera Part I/II 学生使用 | 2026-07-31 |

Coursera 模块顺序是本项目的教学顺序。Booksite 的教材章节和 23 个讲次用于解释、补充阅读和练习映射，不替换 Coursera 顺序。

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

项目正式开始前，还必须取得对应学期的官方 specification 和测试入口。不得仅凭项目名称生成替代题目。Hello, World specification 已于 2026-07-31 找到，但页面同时标记 “UNDER CONSTRUCTION” 和 optional，与当前 Coursera 模块列表的未标注 programming assignment 存在冲突；核对前不把它作为课程完成硬门槛。

## Current Local Material Map

| Official unit | Local path | State | Notes |
|---|---|---|---|
| 通用参考实现 | `algorithms/algs4/` | available | 独立 Git 仓库；由作者维护；不在根仓库重复追踪 |
| Union–Find | `algorithms/practice/MyQuickFindUF.java` | partial | 很久以前的历史练习；当前有 Java 编译错误，但不用于推断当前起点或掌握程度 |
| Union–Find | `algorithms/practice/MyQuickUnionUF.java` | partial | 很久以前的历史练习；不用于推断当前起点或掌握程度 |
| Union–Find | `algorithms/practice/MyWeightedQuickUnionUF.java` | partial | 很久以前的历史练习；不用于推断当前起点或掌握程度 |
| Coursera assignments | 尚无本地路径 | partial | Hello, World specification 可在线访问但状态冲突；其余项目开始前获取对应官方 specification 和测试材料 |

## Assessment and Completion Standard

- 所有非 optional 模块至少达到 M4；
- 所有列出的 programming assignments 由学习者独立完成并通过测试，达到 M5；
- 对核心算法进行跨主题综合选择与复杂度说明；
- Part I、Part II 各完成一次综合迁移评估；
- 课程结束后进行抽样延迟复测，核心主题达到 M6；
- optional Linear Programming 不作为完成课程的硬性门槛，但完成时仍按 M3 验收。

## Current Starting Point

- 主线从 `alg-p1.m00` Course Introduction 开始；
- 按学习者要求，将当前起点视为完全没有学过本课程；
- 第一项从最基础的课程定位、Java、命令行与算法思维开始；
- 2026-07-31 已验证本机 OpenJDK/Javac 17 可用；
- 现有 Union–Find 文件只作为历史草稿保存，不作为当前诊断证据。

## Known Gaps and Uncertainties

- Coursera 视频和部分作业材料可能需要登录课程页面；
- Hello, World specification 已定位但标记 under construction / optional，与 Coursera 模块列表存在必修性冲突；其余 programming assignment specification 和测试材料尚未保存到本地；
- 当前课程网页可能继续更新，项目启动前需重新核对对应页面；
- 全部 27 个模块、200 个 Coursera 官方条目和 1,421 个 Princeton 讲义页已经建立可审计索引；
- Coursera 完整视频正文、transcript 和 assignment specification 可能要求免费登录或加入课程；无法访问时必须阻塞相应条目；
- 尚未完成学习者起点诊断。

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-07-31 | 创建初始课程契约，保持 onboarding | 本地只读盘点 |
| 2026-07-31 | 选定当前 Coursera Part I/II 为主大纲，固化 13＋14 模块和项目节点，切换为 active | Coursera Part I/II 与 Princeton booksite 官方网页 |
| 2026-07-31 | 将学习起点重置为完全零基础，并加入覆盖清单门槛 | 学习者明确要求 |
| 2026-07-31 | 完成全课程 source-inventory audit：27 个模块、200 个 Coursera 条目、26 份讲义和 1,421 个物理页面 | 生成式覆盖索引与 `AUDIT.json` |
| 2026-07-31 | 完成 `alg-p1.m00` 讲义页审计；定位 Hello, World specification 并记录 optional / module-list 来源冲突 | 官方 `00Intro.pdf`、Coursera 课程页、Princeton assignment specification |
| 2026-08-11 | 为启动 CS144 暂停主线，保留 Union–Find 精确恢复点 | 学习者请求开始计算机网络 |
| 2026-08-11 | 作为 secondary 恢复 active，继续从 Quick-Find 前的停止点推进 | 学习者确认 Algorithms 也继续学习新内容 |
