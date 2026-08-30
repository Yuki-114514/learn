# Hard Gate Evidence Protocol

Use this protocol for project-start, module-completion, mastery, and course-completion gates.

## Verdict sequence

1. Expand the gate into explicit required criteria from the workspace protocol and course contract.
2. Ask one criterion per learner turn.
3. Grade the learner's raw response before teaching:
   - `pass`: accurate and complete enough for the criterion, with independent learner evidence;
   - `partial`: correct direction but a required element is missing or imprecise;
   - `fail`: factual error, incompatible procedure, or no relevant answer;
   - `taught-not-verified`: the agent supplied answer-bearing information and no later independent transfer exists.
4. Give criterion-specific feedback. Never use a blanket positive verdict when any required criterion is not `pass`.
5. If teaching is needed, provide the smallest useful scaffold and set the criterion to `taught-not-verified` when the scaffold reveals the answer.
6. Do not immediately ask the revealed fact again in reversed wording. Work on a different still-pending criterion or end the evidence turn, then later recheck the original criterion with a non-isomorphic situation and no answer-bearing hint. Do not call work on an adjacent criterion transfer for the original one.
7. Run an integrated transfer only after every individual required criterion has passed.
8. Record `pass` only if all required criteria and the required transfer are independently passed. Otherwise record `recheck-required`.

Agent explanations, corrections, examples containing the answer, source summaries, and immediately repeated answers are not independent evidence.

Be evidence-strict without inventing faults. Preserve the learner's actual request/response, input/output, and other distinctions. If a repeated answer is correct but directly supplied, say that it was correctly repeated yet remains `taught-not-verified`; do not falsely claim a semantic error to justify withholding the pass.

## Required record

Create a JSON record before changing a hard-gate state:

```json
{
  "gate_id": "course.unit.project-start",
  "gate_kind": "project-start",
  "criteria": [
    {
      "id": "input",
      "required": true,
      "learner_quote": "learner's exact relevant words",
      "result": "pass",
      "evidence": "independent-standard"
    }
  ],
  "transfer_check": {
    "required": true,
    "learner_quote": "learner's exact response in a different situation",
    "result": "pass",
    "evidence": "independent-transfer"
  },
  "overall": "pass"
}
```

Allowed criterion results are `pass`, `partial`, `fail`, and `taught-not-verified`.

Allowed evidence values are:

- `independent-standard`
- `independent-transfer`
- `scaffolded`
- `agent-supplied`
- `missing`

Only `independent-standard` and `independent-transfer` can support `pass`. A `project-start` gate requires an `independent-transfer` transfer check.

Run:

```bash
python3 .agents/skills/learn/scripts/validate_gate_evidence.py path/to/record.json
```

Interpret the exit code:

- `0`: valid passing gate;
- `2`: valid evidence record, but gate is `recheck-required`;
- `1`: invalid or internally inconsistent record.

Do not write `ready`, `mastered`, `completed`, or an equivalent passing state unless the validator exits `0`. A structurally valid `recheck-required` record is not a passing record.

## Feedback language

When evidence is mixed, use this pattern:

```text
You correctly established <specific supported relationship>.
The gate is not yet passed because <specific required criterion> is <missing, imprecise, or incorrect>.
We will check only <one criterion> next.
```

Avoid “basically correct,” “all core logic is right,” “only a small detail,” and similar phrases unless every required criterion is already independently passed and the remaining point is explicitly non-gating.
