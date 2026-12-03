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

| Gate | When | Checks |
| --- | --- | --- |
| Hook | every commit, local, no AI | test linter and tests |
| Second opinion | on demand, before a commit | external reviewer |
| Mutation | every pull request, and local on demand | score above the floor |

Run from the repo's root. Leave everything uncommitted.

Tests, fixtures, the hook, test tool config and any script this install
writes go in `tests/`. Only files a tool requires elsewhere stay out:
workflows, package manifests, config shared with application code, and
`AGENTS.md`.

## 1. Inventory

Stop if it is not a git repo, is a fork, or holds neither JavaScript /
TypeScript nor Python. Find out: languages, package manager, test runner,
existing tests and whether they pass, linter, `core.hooksPath` and hook
managers, workflows, GitHub remote and visibility, and uncommitted changes
in files this install touches. Then read [js.md](js.md), [python.md](python.md)
or both.

Done when each item above has an answer.

## 2. Settle incompatibilities

Ask **one question per incompatibility**, one at a time, as multiple choice:
what was found, what each option costs, and the recommended one first.
Include a healthier alternative whenever one exists, even if nobody asked.
Typical ones:

- tests, fixtures, hooks, test scripts or test tool config outside `tests/`:
  move them and fix their references, or leave them where they are
- another test runner or assertion library than the rules name: migrate, or
  keep it and adapt the rules
- failing tests: fix first, or stop
- an existing hook manager or `core.hooksPath`: join it, or replace it
- sources the mutation tool can't parse or reach
- files that are mostly data: leave them out of mutation, or keep them
- uncommitted changes in a file to be edited
- external review of a repo with private or personal data: the code leaves
  the machine

Done when every incompatibility has an answer from the user.

## 3. Install

1. **Tools**, per the language reference: linter, coverage, mutation.
2. **Rules.** Write [testing-rules.md](testing-rules.md) into the repo's
   `AGENTS.md` under `## Testing`, filling its placeholders and applying the
   answers. Merge with an existing section.
3. **Hook.** Copy [pre-commit](pre-commit) to `tests/hooks/pre-commit`, fill
   its command, make it executable and run
   `git config core.hooksPath tests/hooks`.
4. **Mutation floor.** Add one local command that runs mutation testing, the
   same one the pull request check runs. Run it once, show the score per
   file, ask for the floor (recommended: the current score, rounded down) and
   make the command fail below it.
5. **Second opinion.** Link [second-opinion.py](second-opinion.py) as
   `~/.local/bin/second-opinion`. The user stores `DEEPSEEK_API_KEY` in
   `~/.config/second-opinion/.env`; never read, ask for or handle the key.

Skip the second opinion if the user declined external review.

## 4. Prove the local gates

The hook counts only once seen failing. Stage a temporary test file that is
skipped and has no assertion, run the hook and confirm it fails; unstage and
delete the file and confirm it passes. If the second opinion was installed, run
`second-opinion --dry-run` and show the list of files it would send.

## Report

One line per gate: working, skipped or pending, with the command to run
mutation testing locally. Then what only the user can do: set secrets, push,
and require the checks on the protected branch if the repo's plan allows it.
State that `--no-verify` skips the hook.
