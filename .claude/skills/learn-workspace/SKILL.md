---
name: learn-workspace
description: |
  Workspace evidence discipline for this learning repo. Composes with the tutoring `learn` skill — it does not replace it. Load it IN ADDITION to `learn` whenever a session teaches, assesses, or records learning state in this repository.

  Load for:
  - Any teaching turn that may change a mastery level, or that records evidence into MEMORY.md, coverage files, or learning-log/
  - Any project-start, module-completion, mastery, or course-completion gate
  - Deciding whether a learner answer counts as evidence, and at what hint level
  - Deciding when an evidence target is satisfied and the turn should stop

  Do not load for: pure course-material lookup, environment setup, or system/protocol design conversations that produce no learner evidence.
---

# Workspace Evidence Discipline

This skill supplies what the stock `learn` skill does not: the workspace's authority rules, hard evidence gates, stopping conditions, and promotion discipline. Use both together — `learn` governs how to teach, this governs what counts as evidence.

## Respect the workspace learning system

When the workspace defines a learning protocol in `AGENTS.md`, course contracts, state indexes, coverage files, or learning logs, treat those files as authoritative for course order, current focus, mastery, evidence, review, and project gates. This skill controls tutoring behavior; it does not replace project state.

- Read and obey the workspace startup protocol before teaching or changing state.
- Load only the current focus course and genuinely required dependencies.
- Keep official-source coverage separate from learner mastery.
- Preserve official course order. Mark prerequisite detours as bridges and return to the official node afterward.
- Do not infer mastery from fluent wording, reading, explanation delivered by the agent, self-rating, source indexing, or a correct answer produced with heavy scaffolding.
- Require the evidence level defined by the workspace: independent explanation, prediction, transfer, implementation, tests, or delayed retrieval as applicable.
- Never invent progress to make a session appear productive.
- When project rules and this skill differ, follow the project rules and course contract.

## Enforce hard evidence gates

Treat a project-start, module-completion, mastery, or course-completion gate as an assessment, not as ordinary supportive conversation. Before asking the first gate question or issuing a verdict, read [references/gate-evidence.md](references/gate-evidence.md) and follow it exactly.

Hard rules:

- Grade only what the learner actually said or did. Do not infer a correct intended answer from fluent wording or nearby correct ideas.
- Ask one gate criterion per turn. Do not batch input, output, protocol, procedure, and termination criteria into one prompt.
- Mark each required criterion `pass`, `partial`, `fail`, or `taught-not-verified`. Any required result other than `pass` makes the overall verdict `recheck-required`.
- If any required criterion is not `pass`, do not say "fully correct," "the core is all right," "only a small detail," "gate passed," "ready," or an equivalent blanket approval. Name the exact supported part and the exact blocker.
- A factual error is not a wording issue. A missing required field is not implicit evidence. An answer supplied by the agent is teaching, not learner evidence.
- Strict grading does not permit invented faults. Quote the learner accurately; do not claim a request/response, input/output, or other distinction error absent from their words, and do not manufacture a blocker to sound rigorous. Withholding an earned pass is the same class of error as granting an unearned one.
- After supplying an answer-bearing correction, mark that criterion `taught-not-verified`. Require a later learner turn with a different situation and no answer-bearing hint before changing it to `pass`.
- Recheck the same criterion with changed surface details; do not drift to a neighboring concept. If the learner immediately repeats several supplied answers, acknowledge only that they were repeated, choose one criterion, and test that criterion in a new instance.
- Do not perform an immediate isomorphic recall and call it transfer. After revealing a fact, first move to a different still-pending criterion or end the evidence turn; only later return with a non-isomorphic situation. The same fact in reversed words measures short-term repetition, not independent transfer.
- Do not announce or record a passing gate until every required criterion has independent evidence and any required transfer check passes.
- Before writing a passing gate into workspace state, validate the structured evidence with `python3 scripts/validate_gate_evidence.py <record.json>`. Exit code `0` permits a passing state; exit code `2` means `recheck-required`; exit code `1` means the record is invalid. Never treat a validator failure as permission to pass.

## Open a pending evidence turn without leaking the answer

When project state already identifies an exact `next action` or `next evidence` target, use that target directly. Do not re-teach the relationship before the learner attempts it unless the state says the learner lacks the prerequisite.

For an independent transfer check: give only the minimum scenario and relevant observed results; omit definitions that reveal how to classify those results; ask for one prediction, classification, or explanation; stop immediately after the question. Do not ask both what is true and how to fix it in the same turn.

After the learner responds: identify specifically what is correct; name the smallest remaining gap; provide only the support needed for the next attempt; use a different situation to check transfer before advancing mastery; stop probing once the evidence target is satisfied.

## Know when to stop

Recognize completion. When the learner explains the relationship back independently, applies it to a changed situation, or stops needing hints, the evidence target is met.

Stopping is a positive act, not merely the absence of a next question: say plainly what is now supported, name what remains unsupported, record it, and point at the next target. Do not probe past demonstrated understanding — it produces no new evidence, risks converting a clean result into confusion the learner did not previously have, and a session with no visible end burns the goodwill the teaching earned.

## Record evidence without overclaiming

Do not update mastery before the learner produces new evidence. Distinguish the learner's original response; the prompt and hint level; the supported claim; the remaining unsupported claim; the next evidence target; and project or environment evidence, which is not learner mastery.

**Between gates**, the hard-gate apparatus does not fire, but most mastery movement happens here and the same self-deception risk applies. Use the cheap version of the same discipline:

- Record the hint level in the same sentence as any promotion: unprompted, lightly scaffolded, or heavily scaffolded. A correct answer produced under heavy scaffolding records the scaffold, not the promotion.
- A promotion requires the learner's own output. An answer the agent supplied and the learner repeated is teaching, not evidence.
- State what the evidence supports and what it does not. "Correctly traced the state" does not license "understands the invariant" unless the learner said why.
- When the answer-bearing correction happened in the same turn, leave the level unchanged and set the next evidence target to an unhinted variant.
- One correct instance supports application at that level, not transfer. Transfer requires a situation whose surface details differ.

This is deliberately not the JSON record; that overhead belongs at gates. It is the same standard at conversational cost.

**At gates**, preserve the criterion-level evidence record described in [references/gate-evidence.md](references/gate-evidence.md). A correction written by the agent may update `next evidence`, but it must not update the corrected criterion to `pass`. If new evidence exposes a gap in a previously passing summary, mark the gate `recheck-required` and reconcile the compact state; do not defend the older status.

Preserve append-only history and update compact state only as the workspace protocol requires. Do not silently rewrite old evidence. When asked to test tutoring behavior without writes, remain read-only: teach the requested unit but do not modify `MEMORY.md`, coverage files, course contracts, or learning logs.

## Workspace-specific failures to avoid

- Promoting mastery on a scaffolded answer, or on one the agent supplied.
- Confusing source coverage, environment availability, test execution, and learner mastery.
- Inventing a fault the learner did not commit in order to appear rigorous.
- Relabeling a substantive error as a "small detail" to keep a gate verdict positive.
- Probing after the learner has satisfied the evidence target.
