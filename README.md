# skills

Victor's own [Claude Code skills](https://code.claude.com/docs/en/skills), kept in one repo instead of one copy per project.

## Skills

| Skill | What it does |
| --- | --- |
| [agnostic](agnostic/) | `/agnostic`: finds agent, model and vendor names in skills, code and docs across all repos and replaces them with neutral wording, after you approve. |
| [ai-news](ai-news/) | `/ai-news`: shows the last 14 days of AI updates from DeepSeek, Gemini, OpenAI and Anthropic, read only from their official docs, in an arrow-key viewer; opened items stay hidden until `clear`. |
| [brand-name-check](brand-name-check/) | `/brand-name-check`: scores proposed brand names against their purpose: brand fit, recall, audience, eyeballing, domains and SEO, with variants and a clear winner. |
| [commit](commit/) | `/commit`: commits the current changes on the checked-out branch with one short message and no co-author line; pushes only if you say so. |
| [groom](groom/) | `/groom`: walks through the open questions one at a time as multiple-choice questions, with tables or charts when they help, and applies each answer. |
| [install-pr-agent](install-pr-agent/) | `/install-pr-agent`: adds the PR Agent workflow to the current repo, so every pull request gets a review from PR-Agent on DeepSeek. |
| [install-skills](install-skills/) | `/install-skills`: symlinks every skill of the folder you are in into `~/.claude/skills/` so they load in any project. |
| [install-sponsor](install-sponsor/) | `/install-sponsor`: adds `.github/FUNDING.yml` to the current repo, so GitHub shows the Sponsor button with GitHub Sponsors and Cafecito. |
| [install-terminal-statusline](install-terminal-statusline/) | `/install-terminal-statusline`: writes the status line script and registers it in `~/.claude/settings.json`, so the terminal shows project, model and tokens. |
| [printable](printable/) | `/printable`: turns a file (slideshow, doc, PDF) into an ink-saving PDF for a black and white laser printer, without sending anything to the printer. |
| [release](release/) | `/release`: promotes the changelog's Unreleased section into a version, tags `main`, and publishes a GitHub Release with a short Highlights summary. |

## Layout

One folder per skill, named after the skill:

```
<skill-name>/
├── SKILL.md    # the instructions Claude Code loads
└── README.md   # a short summary for people skimming the repo
```

Every skill has both files. The README summarizes; the instructions live only in `SKILL.md`. Everything here is written in English.

## How Claude Code picks a skill up

Claude Code loads a skill from `<skills dir>/<skill-name>/SKILL.md`. The
personal skills directory, `~/.claude/skills/`, is loaded in every project on
this machine. So each skill here is exposed by a symlink in that directory,
from the root of this repo:

```bash
ln -s "$PWD/<skill-name>" ~/.claude/skills/<skill-name>
```

The link is live: a change to a skill here takes effect without installing
again. A skill added after Claude Code started may need `/reload-skills` the
first time.

## Adding a skill

1. Create `<skill-name>/SKILL.md` and `<skill-name>/README.md`.
2. Link it into `~/.claude/skills/` as above, or run `/install-skills`.
3. Add a row to the table in this README.
