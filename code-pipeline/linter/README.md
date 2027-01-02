# linter

Hooks that format and lint every change, with nothing to run by hand. They share
[lint.py](lint.py), which uses one standard tool per language: Ruff and Pyright
(strict) for Python, ESLint for JS and TS, Prettier for Markdown, JSON, CSS,
HTML and YAML, and ShellCheck for bash. A script with its own dependency header
is type-checked with those packages installed by uv. A project's own config
wins. Forks are left alone.

## Hooks

- **On every edit of the agent:** `lint.py` formats the file and returns to the
  agent the problems it has to fix. It is a `PostToolUse` hook on
  `Write|Edit|MultiEdit` in `~/.claude/settings.json`.
- **On every commit:** [pre-commit](hooks/pre-commit) formats the staged files,
  stages the result and blocks only on what it cannot fix. Changes that are not
  staged stay out of the commit. `git commit <path>` is only checked.
- **On every push:** [pre-push](hooks/pre-push) checks the files of the outgoing
  commits. A failure blocks the push.

The Git hooks cover every repo under `$PROJECTS_ROOT`. A repo with its own
`core.hooksPath` uses only its own hooks, which have to call `lint --staged`. To
leave a repo out: `git config lint.hook false`.

## Setup, once per machine

From this folder:

```bash
npm ci
mkdir -p ~/.claude/skills ~/.local/bin
ln -s "$PWD" ~/.claude/skills/linter
ln -s ~/.claude/skills/linter/lint.py ~/.local/bin/lint
git config --file <config file> core.hooksPath "~/.claude/skills/linter/hooks"
git config --global "includeIf.gitdir:$PROJECTS_ROOT/.path" <config file>
```

## The command

`lint <file>...` fixes the files in place and prints what it cannot fix, with
exit code 2. `lint --check` rewrites nothing. `lint --staged` is the one for a
pre-commit hook. `lint --all` covers every tracked file of the repo.
