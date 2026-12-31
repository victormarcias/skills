---
model: sonnet
---

# linter

Format and lint on every commit, with the standard tools of each language. It
installs their config and a `pre-commit` hook: no hook of the agent's edits and
none on push.

## Look

Find the languages of the repo, the package manager, the config of any linter or
formatter, and the hook tool in use (husky, lint-staged, pre-commit,
`core.hooksPath`). Skip a fork: its style belongs to upstream.

## Install

Add only what the repo's files call for, as development dependencies.

| Files                  | Tools                             | Config       |
| ---------------------- | --------------------------------- | ------------ |
| Python                 | Ruff (format and check), Pyright  | 88 cols      |
| JavaScript, TypeScript | ESLint, Prettier when it formats  | 80 cols      |
| JSON, CSS, HTML, YAML  | Prettier                          | 80 cols      |
| Markdown               | Prettier, keeping the line breaks | 80 cols      |
| Bash, sh               | ShellCheck                        | reports only |

- A config the repo has wins: don't change its rules.
- With no config: Ruff selects `E`, `F`, `I` and `B`; Pyright is `strict`;
  ESLint takes the recommended rules of `@eslint/js` and `typescript-eslint`.
- Minified, generated and vendored files are left out.

The hook goes in the repo's hook tool. With none, use `.githooks/pre-commit` and
`git config core.hooksPath .githooks`, keeping what that hook already does, and
say in the README how to turn it on in a clone. It works like this:

1. It takes only the files staged for the commit.
2. It formats the staged content and applies the safe fixes, then stages the
   result. Changes that are not staged never enter the commit and are never
   lost: use a tool that guarantees it, such as `lint-staged` or `pre-commit`.
3. It blocks the commit only on what it can't fix, and shows it. A formatting
   difference never blocks.

Run the formatters once over the whole repo only if the user says so.

## Check

In a scratch file of each language, stage a badly formatted line and run the
hook: the staged content comes out formatted. Stage an error it can't fix: the
hook fails. Leave another change unstaged and see that it stays out. Unstage and
delete the scratch files.

## Remove

Look for the tool configs, their dependencies, the hook lines and the hook tool
when nothing else uses it, `core.hooksPath` when `.githooks/` ends up empty, and
their mention in the docs. A config or dependency that the tests, a workflow or
an editor setup of the repo uses stays.
