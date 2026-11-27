# alg-p1.m01 - Union−Find

## Official Module Items

Source: https://www.coursera.org/learn/algorithms-part1

| Item ID | Type | Requirement | Official item | Duration |
|---|---|---|---|---|
| `alg-p1.m01.v01` | video | required | Dynamic Connectivity | 10 minutes |
| `alg-p1.m01.v02` | video | required | Quick Find | 10 minutes |
| `alg-p1.m01.v03` | video | required | Quick Union | 8 minutes |
| `alg-p1.m01.v04` | video | required | Quick-Union Improvements | 13 minutes |
| `alg-p1.m01.v05` | video | required | Union−Find Applications | 9 minutes |
| `alg-p1.m01.r01` | reading | required | Overview | 1 minute |
| `alg-p1.m01.r02` | reading | required | Lecture Slides | 0 minutes |
| `alg-p1.m01.e01` | assessment | required | Interview Questions: Union–Find (ungraded) | 0 minutes |
| `alg-p1.m01.p01` | programming assignment | required | Percolation | 480 minutes |

Official item reconciliation: 9 parsed, 9 registered.

## Official Slide Source Units

Every listed PDF page is an auditable source unit. Teaching may group adjacent pages, but a module cannot close while any required source unit remains uncovered.

### 15UnionFind.pdf

Source: https://algs4.cs.princeton.edu/lectures/keynote/15UnionFind.pdf

Mapped pages: 1-58 of 58.

| Page | Extracted slide title |
|---:|---|
| 1 | Algorithms R OBERT S EDGEWICK \| K EVIN W AYNE |
| 2 | Subtext of today’s lecture (and this course) |
| 3 | 1.5 U NION -F IND |
| 4 | Dynamic connectivity problem |
| 5 | A larger connectivity example |
| 6 | Modeling the objects |
| 7 | Modeling the connections |
| 8 | Implementing the operations |
| 9 | Union-find data type (API) |
| 10 | Dynamic-connectivity client |
| 11 | 1.5 U NION -F IND |
| 12 | Quick-find [eager approach] |
| 13 | Quick-find [eager approach] |
| 14 | Quick-find demo |
| 15 | Quick-find demo |
| 16 | Quick-find: Java implementation |
| 17 | Quick-find is too slow |
| 18 | Quadratic algorithms do not scale |
| 19 | 1.5 U NION -F IND |
| 20 | Quick-union [lazy approach] |
| 21 | Quick-union [lazy approach] |
| 22 | Quick-union demo |
| 23 | Quick-union demo |
| 24 | Quick-union: Java implementation |
| 25 | Quick-union is also too slow |
| 26 | 1.5 U NION -F IND |
| 27 | Improvement 1: weighting |
| 28 | Weighted quick-union demo |
| 29 | Weighted quick-union demo |
| 30 | Quick-union and weighted quick-union example |
| 31 | Weighted quick-union: Java implementation |
| 32 | Weighted quick-union analysis |
| 33 | Weighted quick-union analysis |
| 34 | Weighted quick-union analysis |
| 35 | Improvement 2: path compression |
| 36 | Improvement 2: path compression |
| 37 | Improvement 2: path compression |
| 38 | Improvement 2: path compression |
| 39 | Improvement 2: path compression |
| 40 | Path compression: Java implementation |
| 41 | Weighted quick-union with path compression: amortized analysis |
| 42 | Summary |
| 43 | 1.5 U NION -F IND |
| 44 | Union-find applications |
| 45 | Percolation |
| 46 | Percolation |
| 47 | Likelihood of percolation |
| 48 | Percolation phase transition |
| 49 | Monte Carlo simulation |
| 50 | Dynamic connectivity solution to estimate percolation threshold |
| 51 | Dynamic connectivity solution to estimate percolation threshold |
| 52 | Dynamic connectivity solution to estimate percolation threshold |
| 53 | Dynamic connectivity solution to estimate percolation threshold |
| 54 | Dynamic connectivity solution to estimate percolation threshold |
| 55 | Dynamic connectivity solution to estimate percolation threshold |
| 56 | Dynamic connectivity solution to estimate percolation threshold |
| 57 | Percolation threshold |
| 58 | Subtext of today’s lecture (and this course) |

## Module Closure Checklist

- [ ] Official Coursera item count still matches the snapshot.
- [ ] Every required video, reading, assessment, and programming assignment is covered.
- [ ] Every mapped slide page is covered or explicitly classified as duplicate/context-only.
- [ ] Concepts extracted during teaching have learner-output evidence.
- [ ] Module mastery target in `COURSE.md` is met.
- [ ] Final source reconciliation reports no silent omissions.

## 路径压缩阶段目标图

以下关系为依据官方 p.35–41 组织的课程设计，不作为学习者已掌握的证据。

| Field | Stage map |
|---|---|
| north_star | 用可验证且高效的数据结构回答动态连通性问题。 |
| module_role | Union–Find 维护连通分量；本阶段通过缩短查根路径减少后续操作成本。 |
| upstream | 父链接/根/connected 表示、加权论证及基础 Java UF 实现。 |
| downstream | 完整压缩与路径折半的实现/测试，p.41 序列成本，之后 UF 应用与 Percolation 门控。 |

阶段范围：p.35–39 状态变化，p.40 两遍完整压缩及单遍折半，p.41 成本边界；暂不启动 Percolation。完成证据为学习者预测路径改动、解释正确性、修改并验证实现及处理变式；模块总目标 M4，项目门控另行执行。

| Local concept ID | depends_on | enables | supports_goal | project_role |
|---|---|---|---|---|
| alg.uf.pc.path | 已有 root 与父链接表示 | 压缩后路径预测 | 缩短后续查根路径 | 标识本次查找经过的 id 项 |
| alg.uf.pc.invariant | alg.uf.pc.path、连通分量表示 | 正确性说明与判别测试 | 改变树形同时保持 UF 语义 | 检查重定向的目标仍在同一分量 |
| alg.uf.pc.implementation | 前两项、Java 循环 | 完整压缩/折半实现 | 让概念落到可运行工件 | root/find 内的更新顺序及终止 |
| alg.uf.pc.cost | alg.uf.pc.path、摊还概念 | p.41 操作序列分析 | 分清单次、序列与实例统计 | 评估优化成本；进入分析前确认所需摊还先修 |

- `alg.uf.pc.mid`：p.35–39 后连接 `alg.uf.pc.path` 与 `alg.uf.pc.invariant`，检验学习者能否独立说明路径重定向为何不改变连通分量语义，并落实到标准路径压缩实现。
- `alg.uf.pc.end`：p.41 后，连接上述四个 concept，通过实现、状态变式与成本说明达到阶段应用/迁移要求（M3/M4）；不替代模块完成门控。

## 应用阶段目标图

以下关系为依据官方 p.44–57 组织的课程设计，不作为学习者已掌握的证据。

| Field | Stage map |
|---|---|
| north_star | 把实际连通性问题建模为可高效维护与查询的对象关系。 |
| module_role | 用已有UF支撑渗流实验，连接模型、算法性能和科学估计。 |
| upstream | root/connected/union、加权与压缩；随机概率和期望在本阶段定点确认。 |
| downstream | 规模分析、独立变式、官方阅读及Percolation启动门控。 |

范围：应用概览→渗流模型→概率/相变→模拟→动态连通性方案；不提前生成项目实现。证据目标为学习者自己对应实际连接规则、解释边界查询并整合模拟；项目/模块通过另走硬门控。

| Local concept ID | depends_on | enables | supports_goal | project_role |
|---|---|---|---|---|
| alg.uf.apps.open-path | 网格与正交邻接 | 区分开放、连通与渗流 | 保持模型语义 | open与邻居更新条件 |
| alg.uf.apps.simulation | 随机开放、首次渗流、比例 | 多次实验估计 | 用随机样本回答阈值问题 | 单次停止/统计量及重复实验 |
| alg.uf.apps.boundary | UF连通性、开放路径 | T/B一次查询 | 减少重复顶底配对 | 边界连接与percolates |
| alg.uf.apps.scale | UF成本、网格对象映射 | 估计可运行实验规模 | 联结快速算法与数值精度 | 对象数、操作数和存储量 |

- `alg.uf.apps.end`：p.44–57 后，连接上述四个 concept，综合检验网格建模、边界虚拟节点方案、动态连通性操作成本与模拟实验规模的关系，并处理删除或边界变式；目标 M3/M4，不替代模块或 Percolation 项目门控。
