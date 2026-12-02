# learn

A local AI-assisted learning workspace that explains courses in plain language, tracks your weak spots, and keeps your progress across sessions.

[![CI](https://github.com/Yuki-114514/learn/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuki-114514/learn/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B%20%7C%20zero%20deps-3776AB)](./docs/AGENT-SETUP.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](./LICENSE)

[中文](./README.md) | **English** · [What It Does](#what-it-does) · [How It Works](#how-it-works-day-to-day) · [Getting Started](#getting-started) · [Agents](#which-agent-to-use) · [Layout](#repository-layout) · [Make It Your Own](#make-it-your-own) · [Docs](#documentation)

> Detailed protocols and guides in this repository are currently maintained in Chinese.

---

## What It Does

- **Plain-language & visual explanations**: Explains how an idea works in everyday language before introducing formulas, and generates interactive step-by-step animations for abstract structures and processes.
- **Mistake & weak-spot tracking**: Records where you got stuck, how many times you missed a step, and whether you needed hints, making it easy to review weak areas later or generate targeted mock exams before tests.
- **Persistent progress & flexible pacing**: Saves each course's progress in local files so you can pick up across new chat windows or different agents; adjust intensity to match your energy that day, and pause anytime.
- **Source search & custom study outlines**: When there is no existing course for what you want to learn, the agent can check official docs, textbooks, or source code and put together a study outline first.
- **University course & deadline sync (optional)**: If you are in college, connect your school LMS to import current-term course files, convert slides to PDF, and list upcoming assignment deadlines in your panel (includes a Canvas adapter tested on my own university's Canvas; other platforms can be added via custom adapters or managed manually). macOS also supports live [USB iPad handwriting snapshots](./tools/ipad-handwriting/README.md).

## Why I Built This

I have always been a fairly lazy person who hates formalism. To me, you should set a clear goal first, and once it is set, cut out every extra motion unrelated to that goal. After starting college, though, I felt lost for a long time—unsure what these courses meant, what those pointless activities were for, or what I should be doing. Even when I forced myself to follow the classes, most instructors, textbooks, and slides did not speak plainly—they sounded bureaucratic and skipped steps. I felt mental energy should go to the words that actually get to the heart of an idea rather than filtering out fluff and filling in missing steps, so in the end I just crammed exam question patterns to get by. After two years like that, it felt like I had learned nothing in college and wasted good years, so I wrote this project to actually learn something for real.

For me, whether I have truly learned something is decided by something inside. Once it crosses the threshold, you can feel with real confidence that you have got it.

When studying in a regular chat window, it is easy to feel like you understand everything during the conversation and still draw a blank when doing problems on your own—and once you open a new window, your progress and past questions are gone. So I wrote down how I want an AI to explain material, track progress, and organize reviews as a set of local scripts and rules for agents to run.

## How It Works Day to Day

```text
Set an outline (follow an existing syllabus, or confirm an outline drafted from real sources)
   │
   ├─► Lecture session (Standard): recap prerequisites → explanation & step animations → marked `taught`
   │
   └─► Practice session (Deep):    later · new problem · solve without notes or hints
                                      ├─► Solved independently: marked `verified`
                                      └─► Stuck or wrong:       fill in the missing step, queue for later review
```

- **Separate lecture and practice sessions**: Lecture sessions focus on explaining new material clearly. Topics you just heard—or problems solved with hints or leaked answers—are only marked **`taught`**. They are marked **`verified`** once you solve a new problem on your own without notes in a later practice session.
- **Prerequisite recap & room to spot your own mistakes**: Before starting a new topic, the agent briefly reviews the prerequisites needed in plain language and fills in anything you forgot; "why" questions are explained thoroughly from concepts you already know. For calculations and homework, the agent tells you how many point-losing mistakes exist first so you can check your own work.
- **Adjust to your daily energy, and pause when busy**: Say *"drop a tier"* mid-session to slow down, or *"stop for now"* (`先停`) to save where you are. During exam weeks or busy periods, pausing a course freezes its review queue so overdue items do not pile up:

  | Tier | When to use | What happens in the session | How it is recorded |
  |---|---|---|---|
  | **Light (`轻`)** | Low energy, short breaks | Replay past animations, quick recall questions, preview the next section | Correct answers count; wrong answers are not logged as failures |
  | **Standard (`常`)** | Regular lessons or homework | New material + practice problems; error-count feedback on homework | Logs `taught` items and homework check results |
  | **Deep (`深`)** | Focused practice sessions | Unassisted problem solving, derivations, transfer problems, timed mocks | Confirms `verified` mastery and clears review items |
  | **Delegated (`托管`)** | Offloading prep & admin work | Agent prepares study materials, mock questions, PDF conversions, file organization | Not counted as study progress; outputs a checklist for you to review |

## Getting Started

This is a public template repository with no personal data. Your progress, logs, and settings are generated locally and kept separate from template files, so `git merge upstream/main` updates stay conflict-free. Requires **Python 3.9+** (standard library only, no third-party dependencies) on macOS or Linux (use WSL on Windows).

**1. Send this prompt to your AI agent**

```text
I want to set up my own learning workspace from https://github.com/Yuki-114514/learn. First ask me which local directory to put it in, whether I have my own private repo, and what I want to learn first; then clone the repo and follow docs/AGENT-SETUP.md inside it to initialize the workspace and onboard my first course. Never ask for or store any of my platform passwords or tokens, and never push personal records to the public repository.
```

**2. Open the new directory and start a fresh session**

Once initialization finishes, **open the newly cloned directory as your workspace root and start a new chat session** (loading `AGENTS.md` / `CLAUDE.md` and all 9 teaching modules), then send *"What should I study today?"* (`今天学什么`) or *"Start learning \<course\>"*.

> Preview first: browse the [4 example courses](#repository-layout) or run `init --demo` in a temp directory (detailed commands and remote setup notes are in [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)).

## Which Agent to Use

If you are new to this setup, start with **Antigravity**: it is good at generating step-by-step interactive animations, easier to pick up than Claude Code, and speaks naturally. Its downside is tending to agree with the user too easily, which is why this workspace records whether hints were used and whether answers actually worked, avoiding the illusion of understanding from a smooth chat. Day to day, I use **Antigravity + Claude Code** together.

**Tested agents**: The repository includes `AGENTS.md`, `CLAUDE.md` (symlinked), and shared `.claude/skills/` + `.agents/skills/`. The newcomer flow above (send prompt → clone, initialize, build a first course → start a lesson in a new session) has been run end to end with **Antigravity**. **Claude Code**, which I use alongside it daily, reads the same `CLAUDE.md` and `.claude/skills/`, though I did not re-run the newcomer setup flow with it separately. Codex and other agents that read `AGENTS.md` should work in principle, but have not been tested individually.

## Repository Layout

```text
learn/
├── AGENTS.md / CLAUDE.md       # Agent routing entry point (symlinked to a single source)
├── system/                     # Core PROTOCOL.md, HTML start/close panel & config templates
├── .claude/skills/             # 9 trigger-loaded teaching modules (mirrored via .agents/skills/)
├── curriculum/
│   ├── templates/              # Starter templates for COURSE.md and course registry
│   └── examples/               # 4 sanitized read-only example contracts (copied on enable)
├── scripts/                    # Zero-dep state scripts, materials/deadlines, stage checks, Canvas adapter
├── tools/ipad-handwriting/     # Optional (macOS 14+): live USB iPad handwriting snapshot reader
└── docs/                       # Agent setup, LMS adapter guide, template upgrades & FAQ
```

Example courses ([`curriculum/examples/`](./curriculum/examples/)):

- [`stanford-cs144`](./curriculum/examples/stanford-cs144/COURSE.md) — Stanford CS144 Computer Networking (lab stage checks and module coverage tables)
- [`algorithms-princeton`](./curriculum/examples/algorithms-princeton/COURSE.md) — Princeton Algorithms, Part I & II (lectures, readings, and programming assignments)
- [`engineering-workflow`](./curriculum/examples/engineering-workflow/COURSE.md) — Engineering capability track (practicing code navigation, testing, and diff review)
- [`obsidian`](./curriculum/examples/obsidian/COURSE.md) — Lightweight tooling track (simplified startup, no review queue)

## Make It Your Own

The default rules in this repo were set up around my own study habits, and they will not fit everyone the same way. Since the protocol, teaching modules, and scripts are all plain Markdown and standard-library Python, changing them is straightforward:

- If a default habit does not work for you, turn it off or change it in your local `config/preferences.md` (see [docs/UPGRADE.md](./docs/UPGRADE.md) Section 4) without causing merge conflicts on future updates.
- If you want to connect your own school's platform, adjust the panels, or change the study workflow, just ask your AI agent to modify it—feel free to DIY.

If you run into issues or have ideas to improve it, feel free to open an [Issue](https://github.com/Yuki-114514/learn/issues) or PR (see [CONTRIBUTING.md](./CONTRIBUTING.md)). Hope this helps you put together a learning system that genuinely fits you.

## Documentation

- Agent setup and guardrails (Chinese): [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)
- University LMS sync, manual deadlines & adapter guide (Chinese): [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- Template upgrades, file ownership & preferences (Chinese): [docs/UPGRADE.md](./docs/UPGRADE.md)
- Glossary & FAQ (Chinese): [docs/FAQ.md](./docs/FAQ.md)
- Full protocol & state reference (Chinese): [system/PROTOCOL.md](./system/PROTOCOL.md) · [state/README.md](./state/README.md)
- Contributing & license: [CONTRIBUTING.md](./CONTRIBUTING.md) · [MIT License](./LICENSE) (the protocol docs, templates, and scripts in this repository are MIT-licensed; any textbooks, slides, or assignments you import remain subject to their own copyrights and course academic-integrity policies)
