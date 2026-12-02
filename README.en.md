# learn

A local learning workspace that puts guardrails on AI agents: explain courses in plain language first, then judge mastery only from unassisted, verifiable work.

[![CI](https://github.com/Yuki-114514/learn/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuki-114514/learn/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B%20%7C%20zero%20deps-3776AB)](./docs/AGENT-SETUP.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](./LICENSE)

[中文](./README.md) | **English** · [How It Works](#how-it-works-day-to-day) · [Getting Started](#getting-started) · [Agents](#which-agent-to-use) · [Layout](#repository-layout) · [Make It Your Own](#make-it-your-own) · [Docs](#documentation)

> Detailed protocols and guides in this repository are currently maintained in Chinese.

---

## Why I Built This

I have always been a fairly lazy person who hates formalism. To me, you should set a clear goal first, and once it is set, cut out every extra motion unrelated to that goal. After starting college, though, I felt lost for a long time—unsure what these courses meant, what those pointless activities were for, or what I should be doing. Even when I forced myself to follow the classes, most instructors, textbooks, and slides did not speak plainly—they sounded bureaucratic and skipped steps. I felt mental energy should go to the words that actually get to the heart of an idea rather than filtering out fluff and filling in missing steps, so in the end I just crammed exam question patterns to get by. After two years like that, it felt like I had learned nothing in college and wasted good years, so I wrote this project to actually learn something for real.

For me, whether I have truly learned something is decided by something inside. Once it crosses the threshold, you can feel with real confidence that you have got it.

Learning directly in a raw chat window usually falls into two traps: the AI nods along so smoothly that following an explanation feels like mastery, and as soon as a thread grows long or you open a new window, all context about where you stand or where you got stuck disappears. This repository turns both halves of the problem—explaining dense material in plain human language, and proving you actually crossed that threshold—into a local state engine and teaching protocol that AI agents follow.

## How It Works Day to Day

```text
Lock in a syllabus (official course order, or an AI-drafted outline you approve from real sources)
   │
   ├─► Lecture session (Standard): plain-language prereqs → intuitive breakdown + step animations → marked `taught`
   │
   └─► Practice session (Deep):    later · fresh scenario · no notes or hints
                                      ├─► Solved on your own: marked `verified`
                                      └─► Stuck or wrong:     patch only the missing step, queue for re-check
```

- **Plain language before jargon and symbols**: Before starting a new topic, the agent recaps the 3–5 prerequisite ideas you will need in one plain sentence each and fills in only what feels rusty. New concepts start from concrete intuition, examples, or contrasts with what you just learned before introducing formal names and equations; processes that are hard to picture are shown with step-by-step interactive animations; and "why" questions are traced all the way down from tools you already know instead of being brushed off as "not on the exam."
- **Lectures and practice stay separate—"following along" does not count**: Finishing a lesson or solving a problem with hints only marks an item as **`taught`**; if the agent accidentally gives away an answer while correcting you, that attempt no longer counts as independent proof. An item only becomes **`verified`** when you solve a fresh, non-isomorphic problem on your own in a later **practice session** without notes or hints. By default, homework and calculation checks tell you *how many* point-losing mistakes exist first so you can spot them yourself.
- **Pick an attention tier for the day, and stop anytime**: Energy fluctuates, and forcing yourself through heavy derivations on a tired brain only creates busywork. Every session runs at one of four tiers—say *"drop a tier"* mid-session to downshift, or say *"stop for now"* (`先停`) to save your exact stopping point immediately. During exam weeks or busy stretches, pausing a course freezes its review queue so overdue items never pile up into guilt debt.

  | Tier | Best for | What happens in the session | How progress is recorded |
  |---|---|---|---|
  | **Light (`轻`)** | Low energy, short breaks | Replay past animations, quick factual recall, preview the next map | Right answers count; **wrong answers are not logged as failures** |
  | **Standard (`常`)** | Normal lessons or homework | First-pass explanations + post-lesson application; error count feedback | Logged as `taught` plus homework check results |
  | **Deep (`深`)** | Sharp focus, practice sessions | Cold recall, unassisted derivations, transfer problems, timed mocks | **The only tier that can mark mastery `verified`** and clear review items |
  | **Delegated (`托管`)** | Zero mental load, admin tasks | Agent prepares study packs, mock exams, PDF conversions, file tidy-up | Produces a review checklist for you; never counts as learning evidence |

- **State lives in local files, not chat memory**: Every course contract, per-concept status, error log, and review queue item is validated and written to disk by a zero-dependency Python engine (`scripts/learning_state.py`), which renders `MEMORY.md` as a compact recovery view. Close the window, start a fresh thread, or switch to another agent and pick up right where you left off.
- **Any subject, plus optional university & handwriting tools**: Official courses lock in their syllabus so the agent cannot silently skip topics; for self-directed topics, papers, or codebases without a course, the agent verifies real sources and drafts an outline for your sign-off first. Students can optionally connect their university LMS to sync slides to PDF and surface assignment deadlines in the session panel (the bundled Canvas reference adapter has been tested read-only on my own university's Canvas instance; other schools are untested and require a smoke test first—manual local file and deadline tracking works offline with zero API setup). macOS 14+ users can also use the optional [USB iPad handwriting bridge](./tools/ipad-handwriting/README.md) so the agent can read live scratchpad derivations on request.

## Getting Started

This is a public template repository containing zero personal data. Your own state, logs, and configuration are generated locally and stay isolated from template-owned paths in your local folder or private repository, so `git merge upstream/main` upgrades stay conflict-free. All you need is **Python 3.9+** (standard library only, zero third-party dependencies) on macOS or Linux (use WSL on Windows).

**1. Let your AI agent set up the workspace**

No need to memorize CLI commands or clone manually. Open your AI coding agent, click the copy button on the block below, and send it:

```text
I want to set up my own learning workspace from https://github.com/Yuki-114514/learn. First ask me which local directory to put it in, whether I have my own private repo, and what I want to learn first; then clone the repo and follow docs/AGENT-SETUP.md inside it to initialize the workspace and onboard my first course. Never ask for or store any of my platform passwords or tokens, and never push personal records to the public repository.
```

**2. Open the new directory and start a fresh session**

Once the agent finishes cloning, locking the template push remote, and onboarding your first course, **open the newly cloned directory as your workspace root and start a new chat session** (so the agent automatically loads `AGENTS.md` / `CLAUDE.md` and all 9 teaching skills). Then simply send *"What should I study today?"* (`今天学什么`) or *"Start learning \<course\>"* to begin.

> Want to look around before setting up? Browse the [4 bundled example courses](#repository-layout), or run `init --demo` in a temporary directory (see Section 7 of [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)) to explore sample state and panels. Exact setup commands, push-safety steps, and guardrails are documented in [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md).

## Which Agent to Use

If you are new to this setup, start with **Antigravity**: it is strong at generating step-by-step interactive animations, has a lower entry barrier than Claude Code, and explains ideas in natural, plain language. Its weakness is being too eager to agree with the user—which is why this system logs conditions, hint levels, and outcomes as hard evidence before granting mastery. In my own daily workflow, pairing **Antigravity + Claude Code** works best.

**Verified agent support**: The repository ships `AGENTS.md`, `CLAUDE.md` (symlinked), and shared `.claude/skills/` + `.agents/skills/` side by side. The full newcomer flow above (one-prompt setup → clone, initialize, and build a first course → start a lesson in a new session) has been verified end to end with **Antigravity**. **Claude Code**, which I use alongside it every day, reads the same `CLAUDE.md` and `.claude/skills/`, though I have not re-run it separately through the newcomer prompt. Codex and other agents that read `AGENTS.md` should work in principle, but have not been tested one by one.

## Repository Layout

```text
learn/
├── AGENTS.md / CLAUDE.md       # Agent routing entry point (symlinked to a single source)
├── system/                     # Core PROTOCOL.md, HTML start/close panel & config templates
├── .claude/skills/             # 9 trigger-loaded teaching skills (mirrored via .agents/skills/)
├── curriculum/
│   ├── templates/              # Starter templates for COURSE.md and course registry
│   └── examples/               # 4 sanitized read-only example contracts (copied on enable)
├── scripts/                    # Zero-dep state engine, materials/deadlines, gate checks, Canvas adapter
├── tools/ipad-handwriting/     # Optional (macOS 14+): live USB iPad handwriting snapshot reader
└── docs/                       # Agent setup, LMS adapter guide, template upgrades & FAQ
```

Bundled read-only course contracts and coverage examples ([`curriculum/examples/`](./curriculum/examples/)):

- [`stanford-cs144`](./curriculum/examples/stanford-cs144/COURSE.md) — Stanford CS144 Computer Networking (lab hard gates and module coverage tables)
- [`algorithms-princeton`](./curriculum/examples/algorithms-princeton/COURSE.md) — Princeton Algorithms, Part I & II (lectures, textbook readings, and programming assignments)
- [`engineering-workflow`](./curriculum/examples/engineering-workflow/COURSE.md) — Independent engineering capability track (practicing code navigation, testing, and diff inspection in real repos)
- [`obsidian`](./curriculum/examples/obsidian/COURSE.md) — Lightweight tooling track example (simplified startup, excluded from review queues)

## Make It Your Own

The default rules in this repo were shaped around my own habits and rough edges—they are a starting point, not gospel. Everything here, from the protocol and 9 teaching skills to the state engine, is plain Markdown and zero-dependency Python with no black boxes:

- If a default teaching habit gets in your way (say, writing a quick plan before problems, or only getting an error count first), turn it off or rewrite it in your local `config/preferences.md` (see Section 4 of [docs/UPGRADE.md](./docs/UPGRADE.md)) without causing merge conflicts on future template updates.
- Want to wire up your own school's platform, tweak the HTML panels, or tear up part of the protocol and try a different workflow? Just ask your AI agent to edit it—**feel free to DIY and bend the whole setup to how you work**.

If you hit a bug, find a rule that feels clunky in practice, or come up with a better workflow, feel free to open an [Issue](https://github.com/Yuki-114514/learn/issues) or PR (see [CONTRIBUTING.md](./CONTRIBUTING.md)). Hopefully this gives you a solid base to build the learning system that fits *you* best.

## Documentation

- Agent setup and guardrails (Chinese): [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)
- University LMS sync, manual deadlines & adapter guide (Chinese): [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- Template upgrades, file ownership & preferences (Chinese): [docs/UPGRADE.md](./docs/UPGRADE.md)
- Glossary & FAQ (Chinese): [docs/FAQ.md](./docs/FAQ.md)
- Full protocol & state reference (Chinese): [system/PROTOCOL.md](./system/PROTOCOL.md) · [state/README.md](./state/README.md)
- Contributing & license: [CONTRIBUTING.md](./CONTRIBUTING.md) · [MIT License](./LICENSE) (the protocol docs, templates, and scripts in this repository are MIT-licensed; any textbooks, slides, or assignments you import remain subject to their own copyrights and course academic-integrity policies)
