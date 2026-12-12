# linter

`/linter` formats and lints the uncommitted files of the current repo with
one standard tool per language: Ruff and Pyright (strict) for Python, and
Prettier for JS, TS, JSON, CSS, HTML and YAML. A project's own Ruff, Pyright
or Prettier config wins.

With `all` it covers every tracked file of the repo, to lint existing code
in one pass.

The same [lint.py](lint.py) runs as a `PostToolUse` hook after every file the
agent writes. It rewrites files in place and never commits. With `--check`
it rewrites nothing and fails on unformatted files, for a pre-commit hook.
Instructions: [SKILL.md](SKILL.md).
