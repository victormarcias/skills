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
- JS, TS: ESLint, recommended and style rules, 80 columns. HTML written to the
  page must be a literal or go through `escapeHtml` or `DOMPurify.sanitize`.
- Markdown: Prettier. Line breaks are kept and code blocks are left as written.
  Changed lines over 80 columns are reported, except those Prettier keeps
  whole. Skipped in a fork.
- JSON, CSS, HTML, YAML: Prettier, 80 columns.
- Bash and sh (`.sh`, `.bash`, or the shebang): ShellCheck, which reports and
  rewrites nothing. zsh is not covered.

A project's own Ruff, Pyright, ESLint, Prettier or ShellCheck config wins over
these defaults. A project with a Prettier config and no ESLint config keeps
Prettier as the formatter of its JS and TS. Other files, and minified ones,
are left alone.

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

## Hooks

There are three global hooks, one for the agent and two for Git:

- **Agent, on every edit:** `lint.py` runs as a `PostToolUse` hook on
  `Write|Edit|MultiEdit` in `~/.claude/settings.json`. It formats the file and
  returns its lint problems to the agent.
- **Git, on every commit:** [hooks/pre-commit](hooks/pre-commit) runs
  `lint.py --check` on the staged files and blocks the commit on a problem. It
  covers every repo under `$PROJECTS_ROOT` except forks.
- **Git, on every push:** [hooks/pre-push](hooks/pre-push) lints the files of
  the outgoing commits, so a commit made with `--no-verify` is caught, then runs
  the repo's `run-tests.sh` when there is one. A failure blocks the push.

Turn on the Git hooks once per machine, by pointing `core.hooksPath` to the
`hooks` folder in a config file included for that folder only:

```bash
git config --file <config file> core.hooksPath "~/.claude/skills/linter/hooks"
git config --global "includeIf.gitdir:$PROJECTS_ROOT/.path" <config file>
```

A repo with its own `core.hooksPath` uses only its own hooks, which have to call
`lint --check`. To leave a repo out: `git config lint.hook false`.
