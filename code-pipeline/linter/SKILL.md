---
name: linter
description: Format and lint the changed files of the current repo with one standard tool per language (Ruff for Python, ESLint for JS and TS, Prettier for Markdown and other web and data files, ShellCheck for bash). Also runs after every file the agent writes, through a hook. Use when the user runs /linter or asks to format, lint or tidy code like VS Code does.
model: haiku
metadata:
  author: Victor Marcias
---

# Linter

Formats and lints the uncommitted files of the current repo with the same tool
every time. With `all` (`/linter all`), it covers every tracked file of the repo
instead, and does nothing in a fork:

- Python (`.py`, `.pyi`): Ruff, `format` then `check`, 88 columns, then Pyright
  in strict mode for types.
- JS, TS: ESLint, recommended and style rules, 80 columns.
- Markdown: Prettier. Prose is re-wrapped at 80 columns only when a changed line
  is longer; otherwise line breaks are kept. Code blocks are left as written.
  Skipped in a fork. Changed lines that stay over 80 columns, as in code blocks,
  are reported.
- JSON, CSS, HTML, YAML: Prettier, 80 columns.
- Bash and sh (`.sh`, `.bash`, or the shebang): ShellCheck, which reports and
  rewrites nothing. zsh is not covered.

A project's own Ruff, Pyright, ESLint, Prettier or ShellCheck config wins over
these defaults. A project with a Prettier config and no ESLint config keeps
Prettier as the formatter of its JS and TS. Other files are left alone.

The default ESLint packages and Prettier are installed once per machine:

```bash
npm ci --prefix <this skill's folder>
```

1. List the changed and untracked files (skip this with `all`):

   ```bash
   git status --porcelain | cut -c4-
   ```

2. Run the script next to this file on them, or with `--all`:

   ```bash
   python3 -I <this skill's folder>/lint.py <file>...
   python3 -I <this skill's folder>/lint.py --all
   ```

   It rewrites each file in place and prints the lint problems the tools could
   not fix. No output means nothing to fix: say so in one line and stop.

3. Fix each reported problem in the code, then run the script again until it
   prints nothing.
4. If the repo has JS or TS files, a Prettier config and no ESLint config, end
   by suggesting ESLint as the best option, in one line. Change no config
   without a yes.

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

`lint.py` also runs as a global `PostToolUse` hook on `Write|Edit|MultiEdit` in
`~/.claude/settings.json`, so every file the agent writes is formatted and its
lint problems come back to the agent right away.
