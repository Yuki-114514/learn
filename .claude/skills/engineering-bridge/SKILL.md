---
name: engineering-bridge
description: |
  实质代码会话开始时加载：学习者需要在真实仓库中阅读实现、修改源码、运行或解释构建/测试、诊断故障或检查 diff。含 engineering-workflow 能力轨道定义、baseline 触发规则、机会优先加防饿死调度、独立工程会话触发条件与 bridge 日志字段。

  加载时机：本次会话将要求学习者读或改真实代码；需要判断是否插入 engineering-bridge；baseline 尚未执行而即将给出导航或修改指导；防饿死计数可能触发。

  不要为纯概念题、只读课程地图或系统设计会话加载。
---

# 工程能力轨道与情境桥接

### 5.2.4 工程能力轨道与情境桥接

编辑器熟练度、代码阅读、测试调试、系统理解和架构判断属于独立的项目自定义能力轨道 `engineering-workflow`，不是 Stanford、Princeton 或其他外部课程的官方内容。该轨道可以建立自己的模块、练习、复习和掌握证据，但不得伪装成官方大纲，也不自动占用 primary / secondary 课程角色。

正式课程中的真实任务出现高价值工程训练机会时，可以插入一个显式标记的 `engineering-bridge`。它与用于补先修缺口的普通 `bridge` 不同：普通 `bridge` 修复“没有它就无法继续”的先修；`engineering-bridge` 借当前任务训练可跨项目复用的工程能力。

执行规则：

1. 只在真实课程任务提供自然载体时触发，例如需要定位符号、追踪调用链、运行测试、阅读诊断、检查 diff、解释状态所有权或绘制组件/数据流图；
2. 每次只训练一个明确动作或判断，不把课程会话变成快捷键百科、编辑器配置课或脱离当前代码的架构讲座；
3. bridge 开始时说明工程能力目标、与当前课程任务的关系和返回点；完成最小动作或工件后立即回到原官方节点，不改变课程顺序；
4. 独立能力轨道负责长期进阶和复习；课程内 bridge 只提供情境化练习与证据，不替代完整轨道；
5. 编辑器、命令、测试入口或环境“可用”只是环境证据。只有学习者独立导航、修改、验证、调试或解释，才能形成工程能力掌握证据；
6. 同一次输出若同时支持正式课程概念与工程能力，必须分别写清各自支持和不支持的结论，不能用一份笼统的“做完了”同时晋级两条轨道。
7. 若 `engineering-workflow` 的起点 baseline 仍为 pending，而本次会话即将要求学习者阅读或修改真实代码，必须在给出导航快捷键、路径答案或新代码修改指导之前先执行课程契约中的 baseline；纯概念会话和系统设计会话不触发。

baseline 完成后采用“机会优先 + 硬性防饿死”调度：

1. **实质代码会话**指学习者需要在真实仓库中阅读实现、修改源码、运行或解释构建/测试、诊断故障或检查 diff 的会话；纯概念题、只读课程地图和系统设计不计入；
2. 每次实质代码会话开始时检查 `MEMORY.md` 的 Engineering Practice State。当前任务有自然载体时，默认加入一个只含单一 `primary_ability_target` 的短 `engineering-bridge`；
3. 真实 deadline、不可中断的调试上下文或当次认知负担已过高时可以跳过，但必须记录 `skip_reason`，并把连续无工程证据计数加一；
4. 连续两次实质代码会话没有产生工程能力证据后，第三次不得再次静默跳过：必须执行一个与当前任务结合的 bridge；若确无自然载体，则安排一个独立的真实代码练习；
5. 产生了符合证据标准的工程输出后计数归零。单纯展示、安装、教师代操作或 baseline 诊断不算掌握证据；baseline 完成时只初始化 target 和计数；
6. bridge 以完成一个明确动作或判断为停止条件，不按消息数或固定时长机械延长，也不消耗 primary : secondary 的新内容配额；
7. bridge 次数不触发阶段晋级；阶段通过仍要求在陌生代码中无逐键提示完成课程契约规定的真实工作闭环。

独立 `engineering-workflow` 会话不采用固定每周次数，只在证据需要时触发：

- 执行首次 baseline；
- 进行 VS Code、Vim motions 或 nvim 阶段门控及陌生代码迁移；
- 工程能力的 `repair`、`retention` 或跨能力 `weave` 到期；
- 防饿死规则已经触发，而当前课程任务没有自然 bridge 载体；
- 某项操作需要集中、间隔练习；
- 学习者明确要求专门训练工程能力。

独立工程会话不自动成为第三门 active 课程，也不改变 primary : secondary 调度。它产生自己的工程证据和 Review Queue 更新；若学习者明确要求继续课程主线，可以按复习/防饿死规则留痕延期，但不能把延期记成完成。

每次实质 `engineering-bridge` 至少记录：

`origin_course / origin_node / ability_target / task_trigger / learner_action / artifact_or_result / hint_level / evidence_supported / evidence_not_supported / return_point`

