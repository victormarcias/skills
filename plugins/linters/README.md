# linters

A plugin with one standard linter and formatter per language: Ruff and Pyright
(strict) for Python, ESLint for JS and TS, Prettier for Markdown, JSON, CSS,
HTML and YAML, and ShellCheck for bash. A project's own config wins over the
defaults.

| Skill             | What it does                                     |
| ----------------- | ------------------------------------------------ |
| `/linters:add`    | Installs or updates the linters and their hooks. |
| `/linters:remove` | Takes out what `add` installed.                  |

## Install

```bash
claude plugin marketplace add victormarcias/skills
claude plugin install linters@victor-skills --scope project
```

## What a repo gets

- `tools/linters/`: the linter, its default configs and the Git hooks.
- An agent hook that formats and lints every file the agent writes.
- A commit hook that blocks on a problem.
- A push hook that checks the outgoing commits and runs `run-tests.sh` when
  there is one.
- `.plugins/linters.json`: the version and the hash of each installed file.

Git hooks are local config: in a new clone, run `/linters:add` again.

To lint without a hook, run `tools/linters/lint.py <file>...`, or with `--all`
for every tracked file.
