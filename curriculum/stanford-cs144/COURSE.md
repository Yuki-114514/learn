# Stanford CS 144: Introduction to Computer Networking

## Identity

- Course ID: `stanford-cs144`
- Official title: CS 144: Introduction to Computer Networking
- Provider / institution: Stanford University
- Version / term: Fall 2025
- Official course site: https://cs144.github.io/
- Contract state: active
- Local materials: `cs144/minnow/`
- Local starter snapshot: `8cabf8830b79c316eb65912a3bb45909ea637367` (`CS144 Lab checkpoint 0`)
- Coverage audit: `curriculum/stanford-cs144/COVERAGE.md`
- Module index: `curriculum/stanford-cs144/coverage/index.md`

## Verified Sources

| Source | What it proves | Verified on |
|---|---|---|
| https://cs144.github.io/ | 现行课程入口、课程身份和 Fall 2025 日程上下文 | 2026-08-11 |
| https://cs144.github.io/assignments/check0.pdf | Fall 2025 Checkpoint 0 内容、环境要求、Web warmup、ByteStream 接口和验收入口 | 2026-08-11 |
| `check1.pdf` through `check7.pdf` under the same official `assignments/` path | Fall 2025 八个 checkpoint 的名称、顺序和逐步依赖；Checkpoint 7 标为 draft | 2026-08-11 |
| `cs144/minnow/README.md` | 本地 starter 的课程身份、官方网站和 build/test/speed/tidy/format 入口 | 2026-08-11 |
| `cs144/minnow/writeups/check0.md` | 当前 checkout 的提交模板只对应 Checkpoint 0 | 2026-08-11 |
| `cs144/minnow/src/byte_stream.hh` and `.cc` | ByteStream 公共接口存在，核心实现仍是 starter 骨架 | 2026-08-11 |

这里的版本判断绑定到 Fall 2025 官方 PDF 与本地 starter commit。未来官网或 starter 更新时，先做差异审计，不静默覆盖本轨迹。

## Scope and Learning Outcomes

完成课程后，学习者应能够：

1. 从应用需要的可靠字节流一路解释到 TCP、IP datagram、Ethernet frame 和物理链路的分层关系；
2. 解释可靠性、顺序、流量控制、重传、超时、地址解析和路由等机制解决的具体问题；
3. 用状态、不变量和接口契约实现 ByteStream、Reassembler、TCP receiver/sender、NetworkInterface 和 Router；
4. 使用真实测量区分吞吐、时延、丢包、乱序和路径变化；
5. 独立调试跨层故障，并能说明故障属于应用、传输、网络还是链路层；
6. 独立完成课程 checkpoint，解释数据结构、复杂度、边界条件和设计取舍。

## Entry Prerequisites

| Prerequisite | Required level | Diagnostic |
|---|---|---|
| C++ 基础：类、方法、字符串、容器、引用和对象状态 | M3 | 追踪并解释一个小型有状态 C++ 对象；随后由学习者独立实现平行练习 |
| 命令行、Git、CMake 和测试输出 | M2 | 区分配置、编译、链接、运行和测试失败阶段 |
| 基本系统 I/O 直觉 | M2 | 用自己的话区分文件/stream 接口、缓冲和 EOF |
| GNU/Linux 课程环境 | available | 能在符合 handout 的 Linux 环境中完成构建并运行 `check0` |

先修缺口使用 `bridge` 单元补齐，不改变官方 Checkpoint 0–7 的顺序。

## Ordered Official Outline

| Unit ID | Official checkpoint | Type | Required mastery | Main artifact |
|---|---|---|---|---|
| `stanford-cs144.check0` | Lab Checkpoint 0: networking warmup | project | M4 | `webget` and in-memory `ByteStream` |
| `stanford-cs144.check1` | Lab Checkpoint 1: stitching substrings into a byte stream | project | M4 | `Reassembler` |
| `stanford-cs144.check2` | Lab Checkpoint 2: the TCP receiver | project | M4 | `TCPReceiver` |
| `stanford-cs144.check3` | Lab Checkpoint 3: the TCP sender | project | M4 | `TCPSender` |
| `stanford-cs144.check4` | Checkpoint 4: measuring the real world | project | M4 | Internet path measurements |
| `stanford-cs144.check5` | Lab Checkpoint 5: down the stack (the network interface) | project | M4 | `NetworkInterface` |
| `stanford-cs144.check6` | Lab Checkpoint 6: building an IP router | project | M4 | IP router |
| `stanford-cs144.check7` | Checkpoint 7 draft: making an Internet + something creative! | capstone | M5 | integrated Internet and creative application |

Dependency boundary:

- Checkpoints 0–3 progressively build the reliable byte-stream/TCP path.
- Checkpoint 4 occurs after TCP but does not use the learner's TCP implementation.
- Checkpoint 5 moves down to the IP/Ethernet network interface.
- Checkpoint 6 directly builds on Checkpoint 5 and does not use the TCP stack.
- Checkpoint 7 integrates artifacts from Checkpoints 0–3, 5, and 6; its official Fall 2025 title is explicitly `draft`.

## Project Gate: Checkpoint 0

正式开始实现前，学习者至少应能：

1. 解释“应用想要可靠有序字节流，但 Internet 核心只尽力交付 datagram”的核心矛盾；
2. 读懂基本 C++ 类接口、`std::string` / `std::string_view`、对象状态和累计计数；
3. 解释有限容量字节流的状态和不变量；
4. 区分累计 `bytes_pushed` / `bytes_popped` 与当前 `bytes_buffered`；
5. 说明 `push`、`peek`、`pop`、`close` 和 `is_finished` 的行为边界；
6. 在 GNU/Linux 课程环境中成功运行当前 checkpoint 的构建和测试入口。

完成证据至少包括：

- 学习者自己的 `webget` 和 ByteStream 实现；
- `check0` 测试通过，且 ByteStream 性能达到官方最低门槛；
- 能说明数据结构选择、复杂度和至少一个替代方案；
- 对容量为零、部分写入、关闭前后、缓冲未清空和超长累计流等边界进行额外验证；
- 能独立解释从 HTTP 请求到 OS TCP stream socket，再到后续自实现 TCP 的抽象链。

## Current Local Material Map

| Official item | Local path | State | Notes |
|---|---|---|---|
| Starter and build entry | `cs144/minnow/README.md` | available | 当前 checkout 是 Checkpoint 0 starter |
| Web client | `cs144/minnow/apps/webget.cc` | starter | `get_URL` 尚未实现 |
| ByteStream interface | `cs144/minnow/src/byte_stream.hh` | available | Writer/Reader 公共接口已给出 |
| ByteStream implementation | `cs144/minnow/src/byte_stream.cc` | starter | 方法均为未实现骨架 |
| Checkpoint 0 tests | `cs144/minnow/tests/` and `etc/tests.cmake` | available | 本地注册 ByteStream 与 `webget` 测试入口 |
| Writeup | `cs144/minnow/writeups/check0.md` | available | 禁止把核心实现或可提交答案交给学习者 |
| Checkpoints 1–7 starter code | current checkout | unavailable | 按官方顺序到达相应节点时再核验和引入对应 starter |

## Environment Status

- 2026-08-11 在当前 macOS/Apple Clang 环境中，CMake 配置成功。
- `check0` 在“compile with bug-checkers”阶段失败，原因包括缺少 `nproc`、`linux/if_packet.h`、glibc `bits/...` 头文件和 Linux 字节序 API；这确认当前 Mac 环境不满足官方 GNU/Linux 门槛。
- 该失败发生在学习者实现之前，不是 ByteStream 正确性测试结果，也不是学习掌握证据。
- 2026-08-14 已建立 OrbStack `cs144` machine：Ubuntu 24.04.4 LTS ARM64、6 CPU、8 GB RAM、40 GB 动态磁盘；安装 CMake 3.28.3、GCC 13.3、Clang/clang-tidy/clang-format 18、GNU Make/coreutils、Linux headers 和 iproute2。
- Linux 独立构建目录为 `/home/yuki/cs144-build`；starter 全量编译通过，`check0` 的 `compile with bug-checkers` 通过并进入 `t_webget`，随后按预期因 `get_URL()` 尚未实现而失败。这证明 GNU/Linux 构建/测试门槛已满足，不证明项目实现正确。
- 从 macOS/Antigravity/Codex 运行课程命令时使用 `scripts/cs144-linux`，避免复用 `cs144/minnow/build` 中的 macOS CMake 缓存；不得为了原生 macOS 编译而改写课程 starter 的平台假设。

## Assessment and Completion Standard

- Checkpoints 0–6 的核心概念至少达到 M4，Checkpoint 7 综合达到 M5；
- 所有 required checkpoint 由学习者独立实现，并在匹配的 GNU/Linux 环境中通过官方测试；
- 每个 checkpoint 都能解释接口契约、表示不变量、复杂度、边界条件和跨层位置；
- 完成一次跨层综合诊断任务，能从应用症状定位到传输、网络或链路机制；
- 课程结束后进行抽样延迟复测，核心主题达到 M6；
- Checkpoint 7 当前带 `draft` 标记，开始前必须重新核验最终官方 handout。

## Current Starting Point

- 当前主线从 `stanford-cs144.check0` 开始，尚无网络课程掌握证据，保持 M0；
- 第一学习关系是：应用使用的“可靠有序字节流”与 Internet 提供的“尽力交付 datagram”并不是同一个抽象；
- 先进行一个起点诊断，再决定是否插入 C++、Linux 或系统 I/O bridge；
- 在项目门控满足前，不开始或代写 `webget` / ByteStream 核心实现。

## Known Gaps and Uncertainties

- macOS 原生环境仍不满足课程平台要求；正式构建和测试固定使用 OrbStack `cs144` Ubuntu machine，当前 `check0` 已可进入功能测试；
- 需要通过起点诊断确认 C++、命令行与系统 I/O 先修水平；
- 官方 SMTP/SUNet ID 练习依赖 Stanford 账号和校园环境，对外部自学者属于 blocked，不作为概念掌握的唯一证据；
- Checkpoint 7 官方标题仍为 draft，开始前必须刷新；
- 未来官网可能切换学期，届时保留 Fall 2025 轨迹并先做差异审计。

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-07-31 | 创建初始课程契约，确认本地 Checkpoint 0 起点 | 本地只读盘点 |
| 2026-08-11 | 核验 Fall 2025 官方 Checkpoint 0–7 顺序和依赖，建立覆盖索引并切换为 active | Stanford 官方课程页与 `assignments/check0.pdf`–`check7.pdf` |
| 2026-08-11 | 记录本地 starter commit 与 macOS 基线构建阻塞 | 本地 Git、CMake 和 `check0` 实测 |
| 2026-08-14 | 建立并验证 OrbStack Ubuntu ARM64 构建环境，解除 Checkpoint 0 平台门槛 | `learning-log/stanford-cs144/2026/2026-08-14-linux-environment.md` |
