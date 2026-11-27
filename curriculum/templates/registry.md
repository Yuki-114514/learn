# Course Registry

| Course ID | Course | Contract | Local materials | Contract state |
|---|---|---|---|---|

## 状态

- `onboarding`：来源或完整大纲尚未核验完毕。学期课在此状态下只教已展开且来源已核的部分（见 `system/PROTOCOL.md` §9）；展开范围看各课契约和覆盖索引，这里不写。
- `planned`：已确认要建立，但模块顺序、材料或启动门槛仍在设计，不参与当前新内容调度。
- `ready`：可以严格按已固化的大纲教学。
- `active`：当前正在教学。
- `paused`：保留停止点，暂不推进；开放复习项冻结。
- `completed`：达到课程契约中的完成标准。
- `archived`：仅保留历史，不参与当前计划。

新增课程时，使用稳定的短横线 ID；课程改名时不改变已有 ID。每门课的资料清单位于 `curriculum/<course-id>/sources.json`。
