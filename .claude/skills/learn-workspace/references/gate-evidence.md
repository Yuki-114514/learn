# Gate evidence record

仅在硬门控首题/判定及写入时读取。流程由 [project-gate](../../project-gate/SKILL.md) 定义，提示与证据有效性由 [learn-workspace](../SKILL.md) 定义。

写入前建立 JSON，保留每项相关原话。下面仅展示格式，不能作为实际通过证据：

```json
{
  "gate_id": "course.unit.project-start",
  "gate_kind": "project-start",
  "criteria": [
    {
      "id": "input",
      "required": true,
      "learner_quote": "学习者相关原话",
      "result": "pass",
      "evidence": "independent-standard"
    }
  ],
  "transfer_check": {
    "required": true,
    "learner_quote": "学习者在不同情境中的原话",
    "result": "pass",
    "evidence": "independent-transfer"
  },
  "overall": "pass"
}
```

- `result`：`pass / partial / fail / taught-not-verified`。
- `evidence`：`independent-standard / independent-transfer / scaffolded / agent-supplied / missing`；只有前两种支持单项 `pass`。
- `overall`：`pass / recheck-required`，必须与所有 required criteria 及必需迁移一致。
- `project-start` 必须有 `transfer_check`，通过时 evidence 必须为 `independent-transfer`；其他门控按契约声明迁移要求。
- `invalid-contaminated` 只记日志中的 attempt validity，不填入 result；教师提示后的即时复述不是独立 evidence。

从**项目根目录**运行：

```bash
python3 scripts/validate_gate_evidence.py path/to/record.json
```

| 退出码 | 含义与动作 |
|---|---|
| `0` | 结构有效且整体通过，核对原话语义后可写通过状态 |
| `2` | 记录有效但仍需复核，保持 `recheck-required` |
| `1` | 文件/结构/内部一致性无效，修正后重验 |

没有退出 `0`，不能写入 `ready / mastered / completed` 等通过状态。validator 不验证学习者是否实际独立，也不能让教师提供的示例成为证据。
