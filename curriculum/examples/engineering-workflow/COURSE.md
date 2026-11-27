# Engineering Workflow and Systems Practice

## Identity and authority boundary

- Course ID: `engineering-workflow`
- Source type: project-designed capability track
- Official provider / institution: none
- Version: initial architecture, 2026-08-21
- Contract state: ready
- Scheduling role: independent; does not automatically occupy primary or secondary
- Local materials: authentic tasks and code from the learner's active projects

This is not an official Stanford, Princeton, VS Code, Vim or Neovim curriculum. Its eventual order is a project design decision and must remain labeled as such. Vendor documentation and real project artifacts may support individual modules, but they do not turn the track into an official external course.

## Purpose

Develop reusable engineering ability alongside subject-matter courses so the learner becomes able to navigate unfamiliar code, make and verify changes, diagnose failures, and reason about systems and architecture rather than only completing isolated local snippets.

## Capability domains

The domains are agreed scope, not yet an agreed teaching order:

1. editor and navigation fluency;
2. code-reading and call-chain tracing;
3. build, test, diff and debugging workflow;
4. state, ownership, data-flow and system-boundary reasoning;
5. component, interface and architecture judgment across unfamiliar modules.

The full post-baseline task sequence remains adaptive and unresolved. The starting diagnostic is fixed below and was executed on 2026-08-27; its result established the first stage-1 target, so this track is now `ready`. Learner-side baseline findings and the current target live in `MEMORY.md` and the learning log, not in this contract.

## Agreed editor progression

The editor path is fixed as a staged transfer sequence:

| Stage ID | Stage | Core scope | Exit evidence |
|---|---|---|---|
| `eng.editor.s01` | VS Code core workflow | file and symbol search; definition and reference navigation; diagnostics; running the relevant test; inspecting the resulting diff | independently complete one authentic `locate → read → change → verify → inspect diff` loop and explain what each step established |
| `eng.editor.s02` | Vim motions inside VS Code | mode awareness; movement; operators; text objects; search and repeat, while retaining the stage-1 project workflow | complete a changed authentic editing task with the selected motions, without step-by-step key prompts, then run the same verification loop |
| `eng.editor.s03` | minimal nvim workflow | project/file navigation; LSP definition/references; diagnostics; editing; test and diff access with a deliberately small configuration | independently reproduce the full workflow in an unfamiliar small module and explain which abilities transferred from the first two stages |

Rules for this progression:

- nvim remains the intended destination, but it is not a prerequisite for beginning engineering practice.
- Stage completion is based on an authentic workflow loop, not shortcut count, typing speed, installed extensions or configuration size.
- The concrete VS Code Vim integration and nvim configuration are implementation choices to be made when their stages begin; they are not silently installed during curriculum design.
- Accuracy, navigation choice and verification come before speed. Efficiency can be measured later on repeated comparable tasks without turning the track into a typing benchmark.

## Agreed two-axis structure

The editor stages form a **tool-transfer axis**. Code reading, debugging/testing and architecture form a **practice-depth axis** that begins in stage 1 and deepens throughout the track.

| Practice ability | Early practice in VS Code | Deeper practice while learning Vim motions | Transfer practice in nvim / unfamiliar modules |
|---|---|---|---|
| `eng.read` code reading | locate an entry, definition and references; identify local state and the nearby test | trace entry → call chain → state/invariant → error path → relevant tests | reconstruct the same chain across an unfamiliar component boundary and identify missing evidence |
| `eng.debug` test and diagnosis | run a specified build/test entry and classify what its result proves | select a relevant test, use diagnostics, state one hypothesis and check it | reproduce, minimise, instrument, repair and regression-check an unfamiliar failure when the task authorises a fix |
| `eng.arch` system and architecture reasoning | name one object's owner, state, input, output and local responsibility | explain module interfaces, ownership transfer, data flow and error boundaries | compare multi-component designs, predict change impact and defend a trade-off with code/test evidence |

These columns are default contexts, not lockstep prerequisites for the practice abilities. A learner may deepen code reading while still using VS Code; installing nvim does not promote code reading, debugging or architecture.

Every authentic task declares exactly one `primary_ability_target`. Other abilities used during the task are recorded as supporting practice unless the learner produces separate evidence for them. This prevents one successful edit from being counted as simultaneous mastery of the editor, code reading, debugging and architecture.

## Starting baseline diagnostic

Before stage-1 teaching or editor changes, run a two-sample, read-only baseline in the learner's current VS Code setup.

| Diagnostic ID | Sample | Primary target | Authentic navigation task | Evidence boundary |
|---|---|---|---|---|
| `eng.diag.a` | familiar ByteStream code | current VS Code navigation workflow | start from the `ByteStream` public interface; locate the implementation and references of `available_capacity`; find the learner's capacity-zero test and inspect the relevant diff | familiarity with ByteStream reduces concept load, so this diagnoses navigation and evidence-finding; it does not prove transfer to unfamiliar code |
| `eng.diag.b` | unfamiliar `util/debug.hh` / `.cc` plus the small use in `tests/common.hh` | code-navigation transfer and local call/lifetime reading | start from `debug()` / `debug_str`; locate the implementation, the handler replacement, and the RAII reset site; explain the resulting local call/lifetime chain | the sample is real support code and reuses already-taught RAII without entering a future checkpoint implementation; difficulty with function-pointer syntax is recorded as a prerequisite finding, not silently graded as editor failure |

Diagnostic rules:

- Do not install a Vim extension, change nvim configuration, edit source, or teach shortcut answers before the attempt.
- Present one navigation goal at a time. Record the learner's chosen route, keyboard/mouse use when observable or self-reported, outcome, hint level, approximate time and explanation.
- Time is a baseline only. The first diagnostic has no speed pass/fail threshold and does not by itself promote mastery.
- Keep editor-operation findings separate from C++/code-reading findings. A missed symbol caused by unfamiliar syntax is not automatically a VS Code navigation failure.
- After both samples, identify the smallest stage-1 starting target and preserve already fluent actions instead of reteaching them.

## Activation trigger

The baseline ran on 2026-08-27 at the start of the CS144 §4.3/§4.4 source-reading session, before any navigation guidance was given. Rule retained for future re-baselining: the baseline runs at the beginning of the next learning session that will require the learner to read or modify real code. It must finish before the tutor supplies navigation shortcuts, exact symbol paths or new code-edit guidance.

Pure concept tutoring and learning-system design do not trigger it. The pending baseline must not be silently skipped once a real-code session begins. After the two samples, create the smallest stage-1 target from observed evidence before continuing the session's code task.

## Anti-starvation scheduling

After the baseline, use opportunity-first practice with a hard anti-starvation threshold:

1. At the start of every substantive real-code session, inspect the current engineering target.
2. When the real task provides a natural carrier, attach one short `engineering-bridge` with one `primary_ability_target`.
3. A real deadline, uninterruptible debugging context or excessive cognitive load may defer the bridge, but the session records a `skip_reason` and increments `consecutive_coding_sessions_without_engineering_evidence`.
4. After two consecutive substantive coding sessions without engineering evidence, the third must include a bridge. If the current task has no natural carrier, use an independent authentic-code exercise instead.
5. Valid engineering evidence resets the counter to zero. Baseline diagnosis, tutor demonstration, installation and agent-performed work do not.
6. Bridge count never promotes a stage. Stage progression still requires the specified independent workflow loop on unfamiliar code.

A substantive real-code session requires learner work in a real repository: reading implementation, editing source, running/interpreting build or tests, diagnosing a failure, or inspecting a diff. Pure concept and system-design sessions do not increment the counter.

## Standalone session policy

Standalone engineering sessions are evidence-triggered, not assigned a fixed weekly quota. They open only for:

- the initial baseline;
- an editor-stage gate or unfamiliar-code transfer check;
- a due engineering `repair`, `retention` or cross-ability `weave` review;
- an anti-starvation obligation with no natural carrier in the current course task;
- concentrated or spaced practice needed for an operation such as initial Vim modal fluency;
- an explicit learner request to focus on engineering ability.

Ordinary practice remains embedded in authentic course/project work. A standalone engineering session has its own engineering evidence and review updates but does not become a third active course, consume CS144 : Algorithms new-content cadence, or silently reorder either official course. A mainline request may reschedule it under the existing review/anti-starvation rules; rescheduling is not completion.

## Relationship to official courses

- Official course order remains authoritative for CS144, Algorithms and future external courses.
- This track owns the reusable engineering ability model, progression, review tasks and delayed evidence.
- A course may provide an authentic context for an `engineering-bridge`; the bridge is explicitly project-designed and is never added to the official-source inventory as official material.
- A short bridge does not change the current focus course or consume primary : secondary new-content cadence.

## Engineering bridge contract

An `engineering-bridge` is a short, contextual practice opportunity created by a real course task. It differs from a prerequisite `bridge`: the latter repairs a blocker required to continue, while an engineering bridge deliberately strengthens a reusable workflow skill.

Each bridge must record:

- `origin_course` and `origin_node`;
- `ability_target`;
- `task_trigger`;
- `learner_action`;
- `artifact_or_result`;
- `hint_level`;
- `evidence_supported` and `evidence_not_supported`;
- `return_point` in the original course.

The bridge ends after one clear action or judgment and returns to the official node. It must not expand into shortcut memorization, editor configuration work or a detached architecture lecture unless this track has explicitly become the session focus.

## Evidence boundary

Valid evidence includes the learner independently:

- locating files, symbols, definitions, references or diagnostics;
- tracing entry point → call chain → state/invariant → error path → tests;
- running and interpreting an appropriate test or build step;
- inspecting a diff and explaining its behavioral scope;
- diagnosing a failure with reproducible evidence;
- drawing and defending a component, ownership, state or data-flow model;
- transferring the same workflow to an unfamiliar module.

An installed editor, available command, agent-performed navigation, tutor-created diagram or successful environment setup is not learner mastery evidence.

## Open design decisions

1. Concrete authentic tasks used after the baseline in stage 1.

## Change Log

| Date | Change | Evidence |
|---|---|---|
| 2026-08-21 | Registered an independent project-designed engineering track with contextual `engineering-bridge` insertions | learner-approved system design decision |
| 2026-08-21 | Fixed editor progression as VS Code core workflow → Vim motions inside VS Code → minimal nvim workflow, with authentic workflow-loop gates | learner-approved editor-route decision |
| 2026-08-21 | Adopted a two-axis structure: editor tool transfer interleaved with independently evidenced code-reading, debugging/testing and architecture depth | learner-approved interleaving decision |
| 2026-08-21 | Adopted a read-only two-sample baseline using familiar ByteStream navigation and unfamiliar debug-handler/RAII navigation | learner-approved diagnostic design plus local-code audit |
| 2026-08-21 | Scheduled the pending baseline at the start of the next real-code learning session, before navigation hints or edit guidance | learner-approved activation decision |
| 2026-08-21 | Added opportunity-first engineering bridges with a hard rule that the third substantive coding session cannot follow two consecutive no-evidence sessions without practice | learner-approved anti-starvation decision |
| 2026-08-21 | Chose evidence-triggered standalone engineering sessions instead of a fixed weekly quota | learner-approved standalone scheduling decision |
| 2026-08-27 | Executed both baseline samples read-only and set the first stage-1 target; contract state `planned` → `ready` | `learning-log/engineering-workflow/2026/2026-08-27-baseline-diagnostic.md` |
