# learn

[中文](./README.md) | **English**

> Detailed protocols and guides in this repository are currently maintained in Chinese.

## Why I Built This

I have always been a fairly lazy person who hates formalism. To me, you should set a clear goal first, and once it is set, cut out every extra motion unrelated to that goal. After starting college, though, I felt lost for a long time—unsure what these courses meant, what those pointless activities were for, or what I should be doing. Even when I forced myself to follow the classes, most instructors, textbooks, and slides did not speak plainly—they sounded bureaucratic and skipped steps. I felt mental energy should go to the words that actually get to the heart of an idea rather than filtering out fluff and filling in missing steps, so in the end I just fit myself to exam question patterns and got by. After two years like that, it felt like I had learned nothing in college and wasted good years, so I wrote this project to actually learn something for real.

For me, whether I have truly learned something is decided by something inside. Once it crosses the threshold, you can feel with real confidence that you have got it.

What this setup does is help you tell whether you have actually crossed that threshold: following along smoothly does not count—working it out on your own without hints does. In day-to-day use, lectures and practice sessions are kept separate. Before a new topic starts, the prerequisites it relies on are briefly reviewed in plain language; new ideas are explained before introducing names and symbols, and processes that are hard to picture are walked through with step-by-step animations. Finishing a lesson only marks it as taught; it only counts as verified when you solve a fresh problem on your own in a later practice session without looking at notes or hints. Where each course stands, what is still shaky, and which review items are waiting all live in local files rather than chat memory. If you want to learn something without an existing course, you can ask the agent to check real sources and draft an outline for your approval first. If you are in school, you can also hook up your school platform to sync course files, convert slides to PDF, and surface upcoming assignment deadlines in the session panel.

## Getting Started

This is a public template repository with no personal data; your own progress and logs stay in your local directory or private repository. It requires Python 3.9+ (standard library only, zero third-party Python dependencies) on macOS or Linux (use WSL on Windows).

You do not need to memorize any CLI commands. Clone this repository, open your AI coding agent in the repo root, and send it this prompt:

> Please read `docs/AGENT-SETUP.md` first, initialize this learning workspace for me, and help me onboard my first course. If what I want to learn has no official course, ask about my goals, background, and time first, then check real sources and draft an outline for me to review. Never ask for or store any of my platform passwords or tokens, and never push personal records to the public repository.

Exact setup commands, push-safety steps, and guardrails are in [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md).

## Which Agent to Use

If you are new to this setup, start with **Antigravity**: it is strong at generating step-by-step animations, has a lower entry barrier than Claude Code, and explains things in plain language. Its weakness is being too eager to agree with the user, which is exactly why this repo logs every attempt and hint level as evidence. In my own workflow, pairing Antigravity with Claude Code works best.

Agent support: [Pending end-to-end verification]

## Documentation

- Agent setup and guardrails (Chinese): [docs/AGENT-SETUP.md](./docs/AGENT-SETUP.md)
- University LMS sync, manual deadlines & adapter guide (Chinese): [docs/ADAPTER-GUIDE.md](./docs/ADAPTER-GUIDE.md)
- Template upgrades, file ownership & preferences (Chinese): [docs/UPGRADE.md](./docs/UPGRADE.md)
- Glossary & FAQ (Chinese): [docs/FAQ.md](./docs/FAQ.md)
- Full protocol & state reference (Chinese): [system/PROTOCOL.md](./system/PROTOCOL.md) · [state/README.md](./state/README.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [MIT License](./LICENSE)
