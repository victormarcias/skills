# linter

`/linter` formats and lints the uncommitted files of the current repo with one
standard tool per language: Ruff and Pyright (strict) for Python, ESLint for JS
and TS, Prettier for Markdown, JSON, CSS, HTML and YAML, and ShellCheck for
bash. A project's own config wins, and a JS or TS repo on Prettier alone gets
ESLint suggested as the best option. ESLint and Prettier need `npm ci` once in
this folder.

With `all` it covers every tracked file of the repo, to lint existing code in
one pass.

The same [lint.py](lint.py) runs in three global hooks. After every file the
agent writes, it fixes the file in place. On every Git commit, the
[pre-commit](hooks/pre-commit) blocks on a problem. On every push, the
[pre-push](hooks/pre-push) checks the outgoing commits and runs the repo's
`run-tests.sh`. It never commits. Instructions: [SKILL.md](SKILL.md).
