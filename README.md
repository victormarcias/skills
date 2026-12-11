# skills

Victor's own agent skills.

## Skills

| Skill | What it does |
| --- | --- |
| [agnostic](agnostic/) | `/agnostic`: finds agent, model and vendor names in skills, code and docs across all repos and replaces them with neutral wording, after you approve. |
| [ai-news](ai-news/) | `/ai-news`: shows the last 14 days of AI updates from DeepSeek, Gemini, OpenAI and Anthropic, read only from their official docs, in an arrow-key viewer; opened items stay hidden until `clear`. |
| [brand-name-check](brand-name-check/) | `/brand-name-check`: scores proposed brand names against their purpose: brand fit, recall, audience, eyeballing, domains and SEO, with variants and a clear winner. |
| [commit](commit/) | `/commit`: commits the current changes on the checked-out branch with one short message and no co-author line; with `push`, also pushes, and with `all`, runs on every repo. |
| [demo](demo/) | `/demo`: creates a self-contained demo with mocked data in the current repo, or prepares the existing one for deploy on GitHub Pages. |
| [demo-screenshots](demo-screenshots/) | `/demo-screenshots`: takes one screenshot per feature of the repo's `demo/` with headless Chrome, retaking the ones the README already shows. |
| [groom](groom/) | `/groom`: walks through the open questions one at a time as multiple-choice questions, with tables or charts when they help, and applies each answer. |
| [install-firebase](install-firebase/) | `/install-firebase`: sets up a new Firebase project for the current repo, with a script you run that installs, sets secrets and deploys. |
| [install-pr-agent](install-pr-agent/) | `/install-pr-agent`: adds the PR Agent workflow to the current repo, so every pull request gets a review from PR-Agent. |
| [install-skills](install-skills/) | `/install-skills`: symlinks every skill of the folder you are in into `~/.claude/skills/` so they load in any project. |
| [install-sponsor](install-sponsor/) | `/install-sponsor`: adds `.github/FUNDING.yml` to the current repo, so GitHub shows the Sponsor button with GitHub Sponsors and Cafecito. |
| [install-terminal-statusline](install-terminal-statusline/) | `/install-terminal-statusline`: writes the status line script and registers it in `~/.claude/settings.json`, so the terminal shows project, model and tokens. |
| [install-test-guardrails](install-test-guardrails/) | `/install-test-guardrails`: guards the current repo against weak tests with a local pre-commit hook, mutation testing and an on-demand second opinion, asking about each incompatibility. |
| [links](links/) | `/links`: lists the APIs, consoles and admin or test pages of the current repo in the terminal, grouped and clickable. |
| [linter](linter/) | `/linter`: formats and lints the changed files with one tool per language (Ruff for Python, Prettier for web and data files); also runs as a hook after every file the agent writes. |
| [prune-stale-branches](prune-stale-branches/) | `/prune-stale-branches`: deletes the local branches whose upstream was deleted on the remote, in the current repo or in all with `all`, and shows the script's output with each hash. |
| [printable](printable/) | `/printable`: turns a file (slideshow, doc, PDF) into an ink-saving PDF for a black and white laser printer, without sending anything to the printer. |
| [project-diagram](project-diagram/) | `/project-diagram`: draws a holistic architecture diagram of the current repo, colored by module type, with arrows from input to output. |
| [readable](readable/) | `/readable`: finds changed lines over 80 columns, or cut short, in the current repo, or in all with `all`, and re-wraps them. |
| [release](release/) | `/release`: promotes the changelog's Unreleased section into a version, tags `main`, and publishes a GitHub Release with a short Highlights summary. |
| [scaffolding](scaffolding/) | `/scaffolding`: orders a project's folders, following the framework's conventions, after you approve the move plan. |

## Layout

One folder per skill, named after the skill:

```
<skill-name>/
├── SKILL.md    # the instructions the agent loads
└── README.md   # a short summary for people skimming the repo
```

Every skill has both files. The README summarizes; the instructions live only in `SKILL.md`. Everything here is written in English.

## How the agent picks a skill up

The agent loads a skill from `<skills dir>/<skill-name>/SKILL.md`. The
personal skills directory, `~/.claude/skills/`, is loaded in every project on
this machine. So each skill here is exposed by a symlink in that directory,
from the root of this repo:

```bash
ln -s "$PWD/<skill-name>" ~/.claude/skills/<skill-name>
```

The link is live: a change to a skill here takes effect without installing
again. A skill added after the agent started may need `/reload-skills` the
first time.

## Adding a skill

1. Create `<skill-name>/SKILL.md` and `<skill-name>/README.md`.
2. Link it into `~/.claude/skills/` as above, or run `/install-skills`.
3. Add a row to the table in this README.
