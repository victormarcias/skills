---
name: agnostic
description: Find and remove agent, model and vendor names (Claude, Codex, Gemini, ChatGPT, Copilot, Cursor, DeepSeek, Anthropic, OpenAI…) and other needless proper names from skills, code and docs across every repo under PROJECTS_ROOT, so they read as agent-agnostic. Use when the user runs /agnostic or asks to make repos, skills or docs agnostic or free of agent names.
model: opus
metadata:
  author: Victor Marcias
---

# Agnostic

Skills, code and docs describe what something does, not which agent runs it.
A name that ties text to one agent or vendor is replaced by a neutral term, so
switching agents never means rewriting anything. When in doubt, lean to
neutral: the user prefers it even where a skill only works with one agent.

## Scope

- With no argument: every git repo under `$PROJECTS_ROOT`, plus the
  skills linked into `~/.claude/skills/` (resolve the links to their repos).
  If `$PROJECTS_ROOT` is empty, stop and ask the user to export it in
  `~/.zshenv` as the folder that holds the repos.
- With an argument: only the repos or paths it names (`/agnostic skills`,
  `/agnostic <repo>/scripts`).
- Every skill folder in scope counts as a whole: its `SKILL.md` and its
  `README.md` alike. A skill without a `README.md` is reported as such.
- Skip forks (`gh repo view --json isFork` or an `upstream` remote): they keep
  the upstream's text.
- Skip gitignored files, `.git/`, dependency and build folders
  (`node_modules`, `.venv`, `dist`, `build`), vendored third-party code
  (bundled frameworks and headers), lockfiles and binaries.
- Before touching a repo, check `git status --short`. If it already has
  uncommitted changes in a file to edit, leave that file alone and say so.

## What to look for

Search with `git grep -n -I -i -P`, one pass per repo, with word boundaries
(`\b(claude|gemini|…)\b`) so words in other languages that contain a name
(Spanish "llama") don't match. Match "Cursor" case-sensitively, since the
lowercase word is a common identifier.

- Agents and assistants: Claude, Claude Code, Claude in Chrome, Claude Docs,
  Codex, Gemini, ChatGPT, GPT, Copilot, Cursor, Windsurf, Aider, DeepSeek,
  Grok, Llama, Mistral.
- Vendors: Anthropic, OpenAI, Google AI, Microsoft Copilot.
- Model ids and tiers: Opus, Sonnet, Haiku, `claude-*`, `gpt-*`, `o1`-style
  ids.
- People's real names in comments, docs and examples, when the role would
  read the same.

Drop the obvious keeps before classifying: `CLAUDE.md`, `.claude/` paths,
`model:` values, `mcp__…` tool names, `claude.ai` URLs.

## Keep

Keep the name when removing it would break something or lose meaning:

- File and folder names a tool requires (`CLAUDE.md`, `.claude/`,
  `GEMINI.md`, `.cursor/`) and links or paths that point to them.
- Literal identifiers: frontmatter a tool reads (`model: sonnet`), MCP tool
  names (`mcp__claude-in-chrome__*`), env var names (`GEMINI_API_KEY`).
- Code that really calls a vendor's API or SDK: imports, model ids,
  endpoints, config keys, price tables.
- Text whose topic is the vendor itself: notes comparing providers, their
  prices or history; a skill that tracks a vendor's release notes.
- Product names in a curated list of tool links.
- Data, not prose: merchant names matched against senders, keywords a skill
  searches for.
- Interview or company material that names the tools a team really uses, and
  names of people in a private repo where the person is the key to find it.
- A command that is the only way to run something (a CLI flag for loading a
  plugin), when the text exists to show it.
- Licenses, copyright lines, third-party quotes and the user's own name as
  author.

## Replace

Everything else goes neutral, including changelog entries and skills that
only work with one agent:

- An agent named in prose → "the agent", "a coding agent" or "an agent
  skill".
- An agent's feature → the generic concept: "the agent's status line",
  "an agent worktree", "agent session ids", "the agent subscription".
- "Claude in Chrome" → "the Chrome extension" (the tool names stay).
- A model tier in prose ("runs on Haiku") → "the cheapest model",
  "a mid-tier model", "the top model". `model:` values stay.
- A vendor API in docs → its role ("the image API", "PR-Agent"), naming the
  vendor at most once where its key is set up. Code and env vars stay.
- Setup steps built on one agent's CLI (`claude mcp add`, `/mcp`) → the
  settings any agent needs: server name, transport, URL or command, and env
  vars.
- A rule that quotes a forbidden attribution line → the generic pattern ("no
  `Co-Authored-By` trailer naming an agent, no 'Generated with…' line").
- A list of agents given only as examples → drop the list.
- A product named only as an example ("Google Docs, Claude Docs...") →
  "Google Docs or similar", or drop it.
- A person's name → their role ("the user", "a teammate", "the owner").

Rewrite the sentence so it reads naturally, not just a word swap. Keep the
file's language and mirror every change in a bilingual twin (`<name>.es.md`).
A change to a skill's `SKILL.md` is checked against its `README.md`, so the
README never names what the `SKILL.md` no longer does.
If a renamed field or heading also lives in a gitignored local file (a real
profile next to its tracked example, a test that checks it), update that copy
too so they still match.

## Steps

1. List the repos in scope and grep each one. Collect hits per file.
2. Classify every hit as keep or replace, by the rules above.
3. Show a short table per repo of the replacements: file, line, current text,
   proposed text. Then list the kept hits grouped by reason, each group with
   a few sample lines, so the user sees what stays.
4. Go through the kept groups one at a time with `AskUserQuestion`, as
   `/breakdown` does: the recommended option first, apply each answer before the
   next question. Then ask for the go-ahead on the replacement table; the
   user may approve all, some repos or drop single rows.
5. Apply the approved changes with exact edits, one file at a time.
6. Re-wrap every touched paragraph to the repo's line limit (80 columns by
   default): reflow the whole paragraph, not only the edited line, so no
   following line runs over. Files that already use one long line per item
   keep that style.
7. Run the repo's cheap checks (JSON parse, `python -m py_compile`,
   `bash -n`, `node --check`, linters), since a replaced identifier can break
   code.

Never commit, push, rename files or folders, or touch branches. The changes
stay uncommitted so the user reviews the diff. End with one line per repo
that changed, and name any file left alone because it had other uncommitted
changes or a check failed.
