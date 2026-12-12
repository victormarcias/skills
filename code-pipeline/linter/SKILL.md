---
name: linter
description: Format and lint the changed files of the current repo with one standard tool per language (Ruff for Python, Prettier for web and data files). Also runs after every file the agent writes, through a hook. Use when the user runs /linter or asks to format, lint or tidy code like VS Code does.
model: haiku
metadata:
  author: Victor Marcias
---

# Linter

Formats and lints the uncommitted files of the current repo with the same
tool every time. With `all` (`/linter all`), it covers every tracked file of
the repo instead, and does nothing in a fork:

- Python (`.py`, `.pyi`): Ruff, `format` then `check`, 88 columns, then
  Pyright in strict mode for types.
- JS, TS, JSON, CSS, HTML, YAML: Prettier, 80 columns.

A project's own Ruff, Pyright or Prettier config wins over these defaults. Other
files are left alone.

1. List the changed and untracked files (skip this with `all`):

   ```bash
   git status --porcelain | cut -c4-
   ```

2. Run the script next to this file on them, or with `--all`:

   ```bash
   python3 -I <this skill's folder>/lint.py <file>...
   python3 -I <this skill's folder>/lint.py --all
   ```

   It rewrites each file in place and prints the lint problems Ruff or
   Prettier could not fix. No output means nothing to fix: say so in one
   line and stop.
3. Fix each reported problem in the code, then run the script again until
   it prints nothing.

Never commit.

## Check mode

`lint.py --check <file>...` rewrites nothing: a file that needs formatting is
reported as a problem and the exit code is 2. A pre-commit hook uses it through
the `lint` command, linked once per machine:

```bash
mkdir -p ~/.local/bin
ln -sf ~/.claude/skills/linter/lint.py ~/.local/bin/lint
```

## Hook

`lint.py` also runs as a global `PostToolUse` hook on `Write|Edit|MultiEdit`
in `~/.claude/settings.json`, so every file the agent writes is formatted and
its lint problems come back to the agent right away.
