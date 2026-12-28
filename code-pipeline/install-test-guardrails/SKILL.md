---
name: install-test-guardrails
description: Install a human-in-the-loop barrier against weak tests and fragile features in the current repo (test linter, coverage, mutation testing, pre-commit hook and an external second opinion), asking about each incompatibility. Use when the user runs /install-test-guardrails or asks to guard a repo's tests.
model: opus
metadata:
  author: Victor Marcias
---

# Install test guardrails

The barrier has three gates. The user decides at each one; the agent never
lowers one on its own.

| Gate           | When                                | Checks                              |
| -------------- | ----------------------------------- | ----------------------------------- |
| Commit hook    | every commit, local, no AI          | `lint --staged`, test linter, tests |
| Second opinion | on demand, before a commit          | `/second-opinion`                   |
| Mutation       | every push, local, and pull request | score above the floor               |

Run from the repo's root. Leave everything uncommitted.

Tests, fixtures, the hooks, test tool config and any script this install writes
go in `tests/`. Only files a tool requires elsewhere stay out: workflows,
package manifests, config shared with application code, and `AGENTS.md`.

## 1. Inventory

Stop if it is not a git repo, is a fork, or holds neither JavaScript /
TypeScript nor Python. Find out: languages, package manager, test runner,
existing tests and whether they pass, linter, `core.hooksPath` and hook
managers, workflows, GitHub remote and visibility, uncommitted changes in files
this install touches, and what `lint --check` reports on the tracked files. The
hook checks each staged file whole, so an old problem in a file blocks the next
commit that touches it. Then read [js.md](js.md), [python.md](python.md) or
both.

Done when each item above has an answer.

## 2. Settle incompatibilities

Ask **one question per incompatibility**, one at a time, as multiple choice:
what was found, what each option costs, and the recommended one first. Include a
healthier alternative whenever one exists, even if nobody asked. Typical ones:

- tests, fixtures, hooks, test scripts or test tool config outside `tests/`:
  move them and fix their references, or leave them where they are
- another test runner or assertion library than the rules name: migrate, or keep
  it and adapt the rules
- failing tests: fix first, or stop
- files that already fail `lint --check`: fix them, or leave them and accept
  blocked commits
- code that must be renamed, converted or restyled before the tools can check
  it: do it as a prerequisite, or leave that code unguarded
- an existing hook manager or `core.hooksPath`: join it, or replace it
- sources the mutation tool can't parse or reach
- files that are mostly data: leave them out of mutation, or keep them
- uncommitted changes in a file to be edited
- external review of a repo with private or personal data: the code leaves the
  machine

Done when every incompatibility has an answer from the user.

## 3. Install

A prerequisite migration comes first, apart from the guardrails: its own commit
or pull request, merged before the hook is enabled. It changes no behavior,
proven by comparing the syntax trees before and after. The hook path is local
config, so once set it also runs on branches that lack the tests.

1. **Tools**, per the language reference: linter, coverage, mutation.
2. **Rules.** Write [testing-rules.md](testing-rules.md) into the repo's
   `AGENTS.md` under `## Testing`, filling its placeholders and applying the
   answers. Merge with an existing section.
3. **Hook.** Copy [pre-commit](pre-commit) to `tests/hooks/pre-commit`, fill its
   command, make it executable and run `git config core.hooksPath tests/hooks`.
   The template already runs `lint --staged`, which formats the staged files;
   the `lint` command is linked once per machine, see [linter](../linter/).
4. **Mutation floor.** Add one local command that runs mutation testing, the
   same one the pull request check runs. Run it once, show the score per file,
   ask for the floor (recommended: the current score, rounded down) and make the
   command fail below it. Copy [pre-push](pre-push) to `tests/hooks/pre-push`,
   fill its paths (an extended regex of the code, the tests and the package
   manifests) and that command, and make it executable.
5. **Second opinion.** Run `/second-opinion` to install its command, unless the
   user declined external review.

## 4. Prove the local gates

The hook counts only once seen failing. Stage a temporary test file that is
skipped and has no assertion, run the hook and confirm it fails; unstage and
delete the file and confirm it passes. Prove the push hook the same way in a
scratch clone with a local remote: a commit that weakens a test is blocked. If
the second opinion was installed, run
`second-opinion --dry-run` and show the list of files it would send.

## Report

One line per gate: working, skipped or pending, with the command to run mutation
testing locally. Then what only the user can do: set secrets, push, and require
the checks on the protected branch if the repo's plan allows it. State that
`--no-verify` skips the hooks.
