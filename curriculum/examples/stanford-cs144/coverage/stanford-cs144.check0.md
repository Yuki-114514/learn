# stanford-cs144.check0 - Lab Checkpoint 0: networking warmup

## Official Source

- Handout: https://cs144.github.io/assignments/check0.pdf
- Term: Fall 2025
- Verified: 2026-08-11
- Local starter: `cs144/minnow/` at `8cabf8830b79c316eb65912a3bb45909ea637367`

## Official Section Inventory

| Item ID | Type | Requirement | Official section / artifact |
|---|---|---|---|
| `cs144.c0.s00` | policy | required-context | Collaboration Policy |
| `cs144.c0.s01` | environment | required | Set up GNU/Linux on your computer |
| `cs144.c0.s02` | environment | required | Install the required packages |
| `cs144.c0.s03` | exercise | required | Networking by hand |
| `cs144.c0.s03.1` | exercise | required | Fetch a Web page |
| `cs144.c0.s03.2` | exercise | required | Send yourself an email |
| `cs144.c0.s03.3` | exercise | required | Listening and connecting |
| `cs144.c0.s04` | project | required | Writing a network program using an OS stream socket |
| `cs144.c0.s04.1` | setup | required | Repository setup |
| `cs144.c0.s04.2` | build | required | Compiling the starter code |
| `cs144.c0.s04.3` | reading | required | Modern C++ style and RAII |
| `cs144.c0.s04.4` | reading | required | Minnow socket/file-descriptor public interfaces |
| `cs144.c0.s04.5` | project | required | Writing `webget` |
| `cs144.c0.s05` | project | required | An in-memory reliable byte stream |
| `cs144.c0.s06` | submission | required-context | Submit and final checks |

Official section reconciliation: all 7 top-level numbered sections registered; subsections 3.1–3.3 and 4.1–4.5 registered.

## Atomic Concept Inventory

| Concept ID | Atomic concept / relationship | Evidence target |
|---|---|---|
| `cs144.c0.k01` | 应用常用的抽象是可靠、双向、有序的字节流 | 独立解释 + 新情境识别 |
| `cs144.c0.k02` | Internet 核心只尽力交付带地址元数据的 datagram | 独立解释 best-effort 的含义 |
| `cs144.c0.k03` | datagram 可能丢失、乱序、损坏或重复 | 根据故障现象分类 |
| `cs144.c0.k04` | TCP 由端系统协作，把不可靠 datagram 转成可靠字节流 | 解释机制责任边界 |
| `cs144.c0.k05` | 主机名/IP 地址与服务名/端口是两组不同标识 | 将 URL 映射到 host、IP、service、port |
| `cs144.c0.k06` | HTTP/1.1 请求由请求行、Host、Connection 和终止空行组成 | 预测缺少字段或空行的后果 |
| `cs144.c0.k07` | 客户端主动连接，服务器监听；连接建立后字节流双向 | 用 telnet/netcat 情境辨别角色 |
| `cs144.c0.k08` | stream socket 对程序表现为文件描述符式 I/O 抽象 | 区分 socket API 与底层 datagram |
| `cs144.c0.k09` | EOF 表示对端已结束其输出；一次 `read` 不保证读完整响应 | 设计完整读取循环的停止条件 |
| `cs144.c0.k10` | RAII 用对象生命周期配对资源获取与释放 | 解释相对手工 paired operations 的价值 |
| `cs144.c0.k11` | ByteStream 的 capacity 限制当前内存占用，不限制累计流长度 | 容量 1 的超长流迁移题 |
| `cs144.c0.k12` | `bytes_buffered = bytes_pushed - bytes_popped` | 状态追踪题 |
| `cs144.c0.k13` | `available_capacity = capacity - bytes_buffered` | 状态追踪题 |
| `cs144.c0.k14` | `push` 只能接收当前容量允许的前缀 | 部分写入边界题 |
| `cs144.c0.k15` | `peek` 查看但不移除，`pop` 移除已缓冲前缀 | API 行为迁移题 |
| `cs144.c0.k16` | `close` 表示输入结束，不等于缓冲区立即清空 | 关闭后仍有缓冲的状态题 |
| `cs144.c0.k17` | `is_finished` 要求 writer 已关闭且缓冲已全部弹出 | EOF/完成边界题 |
| `cs144.c0.k18` | 累计 pushed/popped 计数与当前 buffered 数量不能混用 | 多轮 push/pop 追踪 |
| `cs144.c0.k19` | `std::string_view` 是对已有连续字符的非拥有视图 | 解释生命周期与连续前缀约束 |
| `cs144.c0.k20` | 自动化测试、速度门槛、format/tidy 分别验证不同质量维度 | 根据失败输出定位阶段 |

Atomic concept reconciliation: 20 concepts extracted from the full Checkpoint 0 handout and mapped to an evidence target.

## Goal Map and Concept Weaves

Relationship status: the official checkpoint order and artifacts come from the Fall 2025 handouts; the concept edges and weave grouping below are course-design relationships derived from those artifacts and learning objectives, not quoted official prerequisite claims.

- `north_star`: explain and progressively build the path that gives applications a reliable ordered byte stream over a datagram network.
- `module_role`: ground the application-to-OS-stream-socket boundary with `webget`, then implement and validate the bounded FIFO ByteStream abstraction used by later transport components.
- `upstream`: basic C++, command-line/build/test literacy, and the distinction between application requirements and best-effort datagrams.
- `downstream`: Checkpoint 1 Reassembler stitches substrings into a ByteStream; Checkpoint 2 TCP Receiver builds on that reassembly path.

```mermaid
flowchart LR
  G["CS144 north star<br/>reliable application byte stream"]
  C0["Checkpoint 0<br/>socket boundary + ByteStream"]
  W["webget<br/>application → socket → TCP"]
  B["bounded FIFO ByteStream"]
  A["capacity and accounting<br/>k11-k14"]
  L["read and lifecycle<br/>k15-k18"]
  R["representation and validation<br/>k19-k20 + implementation"]
  C1["Checkpoint 1<br/>Reassembler"]
  C2["Checkpoint 2<br/>TCP Receiver"]

  G --> C0
  C0 --> W
  C0 --> B
  A --> B
  L --> B
  R --> B
  B --> C1
  C1 --> C2
```

### Concept relationship map

| Concept ID | Depends on | Enables | Supports goal | Project role |
|---|---|---|---|---|
| `k01` | none | `k04`, Checkpoint framing | reliable-stream problem | names the application-facing target abstraction |
| `k02` | none | `k03`, `k04` | network-substrate boundary | states what the Internet core does not guarantee |
| `k03` | `k02` | `k04` | failure model | supplies the failures reliable transport must handle |
| `k04` | `k01`, `k02`, `k03` | later TCP checkpoints | responsibility boundary | assigns reliability work to communicating endpoints/TCP |
| `k05` | none | `k06`, `k07`, `k08` | webget target selection | maps host/service/path information to connection and request roles |
| `k06` | `k05` | webget request bytes | webget application protocol | defines the HTTP request and its framing boundary |
| `k07` | `k05` | `k08`, `k09` | connection roles | separates listener/connector roles from later bidirectional I/O |
| `k08` | `k04`, `k05`, `k07` | `k09`, `k10` | OS transport boundary | exposes the kernel stream socket through file-descriptor-style I/O |
| `k09` | `k07`, `k08` | complete webget receive loop | stream termination | prevents one-read and temporary-silence mistakes |
| `k10` | `k08` | robust resource handling | engineering correctness | binds socket/file-descriptor cleanup to object lifetime |
| `k11` | `k01` | `k12`, `k14`, `k15` | bounded ByteStream contract | establishes FIFO behavior and current-occupancy capacity |
| `k12` | `k11` | `k13`, `k17`, `k18` | ByteStream accounting | relates cumulative input/output to current buffered state |
| `k13` | `k12` | `k14` | ByteStream accounting | derives the amount that a writer may currently accept |
| `k14` | `k11`, `k13` | `k18`, Writer implementation | bounded write behavior | defines capacity-limited prefix acceptance |
| `k15` | `k11`, `k12`, `k19` | `k16`, `k17`, `k18` | Reader behavior | separates observing the front from consuming it |
| `k16` | `k11`, `k15` | `k17`, `k18` | stream lifecycle | closes future input without discarding buffered bytes |
| `k17` | `k12`, `k15`, `k16` | `k18`, downstream EOF reasoning | stream lifecycle | defines completion as closed and fully consumed |
| `k18` | `k11`–`k17` | integrated ByteStream use | integrated state model | combines capacity, counters, FIFO operations and lifecycle |
| `k19` | basic C++ lifetime | `k15`, zero-copy Reader implementation | representation safety | constrains `peek()` to a valid contiguous non-owning region |
| `k20` | implementation and test entry points | module closure | validation boundary | separates behavior, performance, formatting and static-analysis evidence |

### Concept weaves

| Weave ID | Overall capability | Required concepts | Trigger point | Transfer task | Required mastery |
|---|---|---|---|---|---|
| `c0.w01` | explain why reliable transport is needed | `k01`–`k04` | after `k04` | assign responsibility in a changed failure scenario | M3 |
| `c0.w02` | trace a web request across application and OS stream boundaries | `k05`–`k10` | after `k09`, close after `k10` | trace target selection, request framing, repeated reads, EOF and cleanup | M3 |
| `c0.w03` | derive bounded FIFO accounting and partial acceptance | `k11`–`k14` | after `k14` | unseen multi-round state/accounting trace without a field template | M3 |
| `c0.w04` | connect Reader/Writer lifecycle to representation constraints | `k11`–`k19` | after `k18` | compare an unseen representation and trace API lifecycle/invariants | M3/M4 |
| `c0.w05` | distinguish evidence dimensions and project boundaries | `k20` plus artifacts/tests | after implementation validation | classify changed failures and state exactly what each result proves | M3/M4 |
| `c0.w06` | explain Checkpoint 0's role in the later TCP path | `c0.w01`–`c0.w05` | module closure | connect HTTP/socket observations and ByteStream design to Reassembler and TCP Receiver | M4 |

## Local Artifact and Test Map

| Artifact / test group | Local path |
|---|---|
| `webget` implementation | `cs144/minnow/apps/webget.cc` |
| ByteStream interface | `cs144/minnow/src/byte_stream.hh` |
| ByteStream implementation | `cs144/minnow/src/byte_stream.hh` and `.cc` |
| ByteStream behavior tests | `cs144/minnow/tests/byte_stream_*.cc` |
| `webget` test | `cs144/minnow/tests/webget_t.sh` via test configuration |
| no-skip test | `cs144/minnow/tests/no_skip.cc` |
| aggregate target | `cmake --build <build-dir> --target check0` (GNU/Linux) |

## Current Teaching Sequence

1. Present the stage map: official position, purpose, content boundary, evidence target and project gate.
2. Diagnose the reliable-stream versus best-effort-datagram distinction (`k01`–`k04`).
3. Use manual HTTP/socket behavior to ground the abstraction (`k05`–`k09`).
4. Check C++/RAII and interface-reading prerequisites (`k10`, `k19`).
5. Build the ByteStream state model and invariants (`k11`–`k18`).
6. Only after the project gate passes, let the learner implement `webget` and ByteStream.
7. Run behavior, boundary, performance, format and optional tidy checks in GNU/Linux.

## Module Closure Checklist

- [x] Fall 2025 official handout and local starter are identified.
- [x] Every official top-level section and subsection is registered.
- [x] Atomic concepts are extracted from the full handout rather than inferred from its title.
- [ ] GNU/Linux build/test environment is available.
- [ ] Every required accessible exercise and reading is covered; inaccessible SUNet-only work is explicitly substituted or waived with rationale.
- [ ] Every atomic concept has learner-output evidence at the required level.
- [ ] Learner-written `webget` and ByteStream pass official and extra boundary tests.
- [ ] Learner explains design, complexity and alternatives.
- [ ] Final source reconciliation reports no silent omissions.
