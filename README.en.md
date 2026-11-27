# learn — Evidence-Based AI Learning Protocol & State Engine

[中文](./README.md) | **English**

> **Public protocol & template repository (no personal learning data).** Clone once, run `init` to create your own private state layer, and stay up to date with `git merge upstream/main` without conflicts. Detailed protocol and workflow docs are currently written in Chinese.

---

## What It Solves

Long-term learning in a plain chat window tends to confuse smooth explanations with mastery, lose cross-session context, skip official syllabus order, and rush into projects without verified prerequisites.

This system enforces four auditable constraints:

1. **Course Contracts (`COURSE.md`)**: Lock official syllabus order, coverage checklists, assignments, and project milestones. Agents cannot silently drop or reorder units; missing prerequisites run as explicit short `bridge` detours.
2. **Evidence Discipline**: Distinguishes `untaught`, `taught`, and `verified` (`M0`–`M6`). If the agent reveals an answer during correction, that attempt is marked `taught-not-verified` and requires an independent non-isomorphic retest; leaked prompts are marked `invalid-contaminated`.
3. **Local State Engine (`scripts/learning_state.py`)**: Validates and writes focus course, progress, spaced review queues, attempt/session logs, and generated `MEMORY.md` views rather than relying on model memory.
4. **Hard Gate Verification (`scripts/validate_gate_evidence.py`)**: Project starts and module/course completions require structured evidence JSON validated with exit code `0`.

---

## 5-Minute Quickstart (Bring Your Own Course)

```bash
# 1. Clone the template and bind your own private repo as origin
git clone https://github.com/Yuki-114514/learn.git my-learn
cd my-learn
git remote rename origin upstream
git remote add origin <your-private-repo-url>

# 2. Initialize a zero-course workspace (auto-detects local IANA timezone)
python3 scripts/learning_state.py init

# 3. Scaffold your first course contract & manifest
python3 scripts/learning_state.py course-add linear-algebra \
  --role primary --status onboarding --title "Linear Algebra" --scaffold

# 4. Validate state and manifests
python3 scripts/learning_state.py check
python3 scripts/materials.py check
```

- **Read-only examples**: `curriculum/examples/` includes 4 sanitized reference courses (`algorithms-princeton`, `stanford-cs144`, `engineering-workflow`, `obsidian`). Copy one into your own instance via `--from-example <id>` (never edit `curriculum/examples/` directly).
- **Isolated demo sandbox**: To preview populated review queues and metrics, clone into a **separate temporary directory** and run `python3 scripts/learning_state.py init --demo`. For safety, `init --demo` refuses to run (even with `--force`) whenever `state/current.json` or `state/reviews.json` already exists.
- **Session habits**: Start undecided sessions with the 4 attention tiers (`light` / `standard` / `deep` / `delegate`) via `panel --format text` or `--render-html`; pause anytime to save a resume point and pre-generate next session's opening problem. `auto_commit_on_close` defaults to `false` in `config/preferences.md` (and never auto-pushes).

---

## Materials, Manual Deadlines & University LMS Sync

- **Zero-API manual path**: Archive local PDFs/slides into git-ignored `materials/` via `scripts/materials.py add`, track missing textbooks via `want`, and manage deadlines in git-tracked `config/deadlines.manual.json` via `scripts/deadlines.py add` / `done` / `render --write`.
- **University LMS adapter layer (Adapter Protocol v1)**: `scripts/platform_sync.py`, `scripts/deadlines.py`, `scripts/download_guard.py`, `scripts/convert_materials.py`, `scripts/check_adapter.py`, and `scripts/nightly-sync.sh` decouple generic sync/safety logic from school-specific adapters.
  - Ships with a reference Canvas REST adapter (`scripts/adapters/canvas_rest.py`); custom school adapters live in instance-owned `config/adapters/`.
  - Supports offline paper hand-in markers (`deadlines.py mark-offline`), channel failure isolation, numeric-only `supersede_new_ids_below` + `supersede_before_date`, and optional Office-to-PDF conversion (`macos-office` / opt-in `libreoffice` / `none`).
  - See [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md) for the security warnings, protocol spec, and AI-assisted adapter authoring workflow.

---

## Supported Agents & Requirements

- **Claude Code**: Auto-loads `CLAUDE.md` (symlink to `AGENTS.md`) and `.claude/skills/`.
- **Codex**: Auto-loads `AGENTS.md` and `.agents/skills/`.
- **Other coding agents**: Direct the agent to read `AGENTS.md` first, then load `system/PROTOCOL.md` and relevant skills on demand.
- **OS**: macOS and Linux (use WSL on Windows).
- **Runtime**: All core, sync, deadline, and adapter scripts use **Python 3.9+ standard library only** (zero third-party Python dependencies). `scripts/build-algorithms-coverage.mjs` requires Node.js only if refreshing the example Algorithms index offline.

---

## Template vs. Instance Isolation

- **Template-owned** (updated via `git merge upstream/main`): `AGENTS.md`, `CLAUDE.md`, `system/`, `.claude/skills/`, `.agents/skills/`, `.github/`, `scripts/`, `tools/ipad-handwriting/` (optional, macOS 14+ USB iPad handwriting bridge), `state/README.md`, `curriculum/templates/`, `curriculum/examples/`, `docs/`, `CONTRIBUTING.md`, `README*.md`, `.gitignore`.
- **Instance-owned** (tracked only in your private repo, never in the public template): `MEMORY.md`, `config/` (`preferences.md`, `platform.json`, `deadlines.manual.json`, `adapters/` — never store tokens/cookies/passwords), `state/{current.json,reviews.json,*.jsonl,progress/,details/}`, `curriculum/registry.md`, `curriculum/<your-course>/`, `learning-log/`, `notes/`.
- **Git-ignored local artifacts**: `materials/`, `output/`, `tmp/`, `*.pdf`, `*.ppt*`, `*.doc*`, `.privacy-patterns.local`.

---

## Quick Command Reference

| Command | Purpose |
|---|---|
| `python3 scripts/learning_state.py init [--timezone TZ] [--course ID]` | Initialize zero-course workspace (or copy an example course) |
| `python3 scripts/learning_state.py course-add <id> --role R --scaffold` | Create a new course contract/manifest and register it |
| `python3 scripts/learning_state.py course <id> --status paused\|active` | Pause (freeze reviews), resume, or update dashboard cells |
| `python3 scripts/learning_state.py progress-sync <id>` | Backfill new coverage items as `untaught` without deleting evidence |
| `python3 scripts/learning_state.py check` | Validate state schema, references, length caps, logs, and views |
| `python3 scripts/learning_state.py panel --format text` | Render numbered plain-text opening panel for terminal agents |
| `python3 scripts/learning_state.py metrics` | Summarize cold-test pass rates, slip ratios, and tier time |
| `python3 scripts/materials.py add <id> <file> --category C --title T` | Archive and hash local course materials |
| `python3 scripts/deadlines.py add <id> --name N --due ISO && ... render --write` | Track manual deadlines in `config/deadlines.manual.json` |
| `python3 scripts/check_adapter.py --fixture-dir <dir> \| --config <cfg>` | Verify adapter protocol & privacy compliance offline |
| `python3 scripts/validate_gate_evidence.py <record.json>` | Validate hard gate JSON before project start or completion |
| `python3 scripts/check_public_safety.py [--staged]` | Public-repo maintainer privacy & hygiene guard |

---

## Documentation (Chinese)

- Quickstart: [docs/QUICKSTART.md](./docs/QUICKSTART.md)
- University LMS Sync & Adapter Guide: [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- Upgrade, File Ownership & Maintainer Checklist: [docs/UPGRADE.md](./docs/UPGRADE.md)
- Glossary & FAQ: [docs/FAQ.md](./docs/FAQ.md)
- State Schema & CLI Reference: [state/README.md](./state/README.md)
- Full Operating Protocol: [system/PROTOCOL.md](./system/PROTOCOL.md)
- Contributing Guide: [CONTRIBUTING.md](./CONTRIBUTING.md)

---

## Safety & Boundaries

- Never commit tokens, cookies, passwords, personal identifiers, or unredacted `MEMORY.md` / `learning-log/` to a public repository.
- Never distribute copyrighted textbooks, slides, or honor-code-protected homework solutions.
- Passing static checks or code tests is distinct from independent learner mastery.

## License

The protocols, scripts, and template files in this repository are licensed under the [MIT License](./LICENSE). Referenced third-party public course materials, textbooks, and external tools remain subject to their respective copyrights and terms.
