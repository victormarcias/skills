# linter

`/linter` formats and lints the uncommitted files of the current repo with one
standard tool per language: Ruff and Pyright (strict) for Python, ESLint for JS
and TS, Prettier for Markdown, JSON, CSS, HTML and YAML, and ShellCheck for
bash. A project's own config wins, and a JS or TS repo on Prettier alone gets
ESLint suggested as the best option. ESLint and Prettier need `npm ci` once in
this folder.

With `all` it covers every tracked file of the repo, to lint existing code in
one pass.

The same [lint.py](lint.py) runs as a `PostToolUse` hook after every file the
agent writes. It rewrites files in place and never commits. With `--check` it
rewrites nothing and fails on unformatted files, for a pre-commit hook.
Instructions: [SKILL.md](SKILL.md).
