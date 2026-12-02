# learn

[中文](./README.md) | **English**

> Detailed protocols and guides in this repository are currently maintained in Chinese.

## Why I Built This

I have always been a fairly lazy person who hates formalism. To me, you should set a clear goal first, and once it is set, cut out every extra motion unrelated to that goal. After starting college, though, I felt lost for a long time—unsure what these courses meant, what those pointless activities were for, or what I should be doing. Even when I forced myself to follow the classes, most instructors, textbooks, and slides did not speak plainly—they sounded bureaucratic and skipped steps. I felt mental energy should go to the words that actually get to the heart of an idea rather than filtering out fluff and filling in missing steps, so in the end I just crammed exam question patterns to get by. After two years like that, it felt like I had learned nothing in college and wasted good years, so I wrote this project to actually learn something for real.

For me, whether I have truly learned something is decided by something inside. Once it crosses the threshold, you can feel with real confidence that you have got it.

What this system does is help you tell whether you have actually crossed that threshold: following along smoothly does not count—working it out on your own later without notes or hints does. Lectures and practice sessions stay separate, and where each course stands or gets stuck is tracked in local files; if what you want to learn has no existing course, you can ask the agent to check real sources and draft an outline for your approval first. If you are in school, you can also connect your university LMS to sync course files to PDF and pull assignment deadlines into the panel (the bundled Canvas reference adapter has only been tried on the author's own university Canvas; other schools are untested).

## Getting Started

This is a public template repository with no personal data; your own progress and logs stay in your local directory or private repository. It requires Python 3.9+ (standard library only, zero third-party Python dependencies) on macOS or Linux (use WSL on Windows).

You do not need to memorize CLI commands or clone the repo by hand. Open your AI coding agent and send it this prompt:

> I want to set up my own learning workspace from `https://github.com/Yuki-114514/learn`. First ask me which local directory to put it in, whether I have my own private repo, and what I want to learn first; then clone the repo and follow `docs/AGENT-SETUP.md` inside it to initialize the workspace and onboard my first course. Never ask for or store any of my platform passwords or tokens, and never push personal records to the public repository.

Exact setup commands, push-safety steps, and guardrails are in [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md).

## Which Agent to Use

If you are new to this setup, start with **Antigravity**: it is strong at generating step-by-step animations, has a lower entry barrier than Claude Code, and explains things in plain language. Its weakness is being too eager to agree with the user, which is exactly why this repo logs every attempt and hint level as evidence. In my own workflow, pairing Antigravity with Claude Code works best.

Agent support: the whole flow above (one-line prompt → clone, initialize and build your first course → start a lesson in a new session) has been run end to end with Antigravity. Claude Code, which the author uses alongside it every day, reads the same `CLAUDE.md` and `.claude/skills/`, but was not re-run through this newcomer flow. Other agents that read `AGENTS.md` should work in principle but have not been tested one by one.

## Documentation

- Agent setup and guardrails (Chinese): [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)
- University LMS sync, manual deadlines & adapter guide (Chinese): [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- Template upgrades, file ownership & preferences (Chinese): [docs/UPGRADE.md](./docs/UPGRADE.md)
- Glossary & FAQ (Chinese): [docs/FAQ.md](./docs/FAQ.md)
- Full protocol & state reference (Chinese): [system/PROTOCOL.md](./system/PROTOCOL.md) · [state/README.md](./state/README.md)
- Contributing & license: [CONTRIBUTING.md](./CONTRIBUTING.md) · [MIT License](./LICENSE) (the protocol docs and scripts in this repository are MIT-licensed; any textbooks, slides, or assignments you import remain subject to their own copyrights and course academic-integrity policies)
