---
model: opus
---

# unit-testing

Guards the repo's unit tests: rules, a linter of the tests, a minimum coverage,
a commit hook and a GitHub workflow. Tests never run in a local hook.

## Look

Find each test runner and its config, the package manager, the test files, the
current coverage settings, the hooks and the workflows. A language with code
and no tests gets the runner its ecosystem expects; ask when there is more than
one. When a repo has no tests at all, say so and ask before going on.

Settle what clashes with the install before writing, one question each, with
what was found, what each option costs and the recommended one first. Offer a
healthier option when there is one. Typical clashes:

- tests, fixtures or test tool config outside `tests/`: move them and fix their
  references, or leave them and adapt the rules;
- another test runner or assertion library than the rest of the repo;
- failing tests: fix them first, or stop;
- test files that already fail the linter: fix them, or accept blocked commits;
- code that must be renamed or converted before the tools can check it: do it
  as a prerequisite, or leave it unguarded;
- an existing hook manager or `core.hooksPath`: join it, or replace it;
- uncommitted changes in a file to be edited.

A prerequisite migration goes apart from the addon, in its own pull request,
merged before the hook is on. It changes no behavior: prove it by comparing the
syntax trees before and after.

## Install

New test config, fixtures and scripts go in `tests/`. Only what a tool requires
elsewhere stays out: workflows, manifests, `AGENTS.md` and config shared with
the application code.

1. **Dependencies.** Add the linter plugins and the coverage tool to the
   development dependencies with the project's package manager, so that the
   manifest and the lockfile record them.

2. **Rules.** Put `testing-rules.md`, next to this file, where the repo keeps
   its docs, naming the command of step 4 in it. Link it from `AGENTS.md`,
   creating the file if there is none.

3. **Test linter**, on the test files only:
   - Vitest or Jest: the recommended rules of its ESLint plugin, with focused
     and disabled tests and tests without assertions as errors, and
     `noInlineConfig` so that a comment can't turn a rule off. Its script is
     `lint:tests`. ESLint 10 finds its config from each linted file's folder,
     with `files` patterns relative to it; older versions need `-c`. A config
     that also lints application code stays where it is.
   - pytest: Ruff's `PT` rules, without the ones that reject `unittest`
     assertions when the repo has them.
   - pytest and unittest: a check that fails on a test with no assertion, an
     assertion on a constant or a skipped test, when no linter rule covers it.
   - Another runner: its standard equivalent.

4. **Minimum coverage.** Measure the line coverage, and the branch coverage
   where the tool has it (`pytest-cov`, `@vitest/coverage-v8`), counting the
   source files no test imports, and store it rounded down, per runner, as the
   threshold of the runner or of the coverage tool. One command, documented in
   the repo, runs the tests and fails when one fails, when there is none or
   when the coverage drops. An existing threshold that is higher stays. When a
   test fails, store no minimum and report it.

5. **Hook.** `pre-commit` runs the test linter on the staged test files, and
   nothing else. Add it to the hook tool the repo has. With none, use
   `.githooks/pre-commit` and `git config core.hooksPath .githooks`, and say in
   the README how to turn it on in a clone. A package with a manifest turns it
   on by itself, with a `prepare` script that does nothing outside a repo and
   fails when Git can't set it:

   ```bash
   if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
     git config core.hooksPath .githooks
   fi
   ```

   In `package.json` it goes on one line. The hook path is local config: once
   set, it also runs on branches that lack the tests, so it must pass there.

6. **Workflow.** It runs the test linter and the command of step 4 on each pull
   request and each push to the main and development branches, with
   `permissions: contents: read`. When a workflow already runs the tests, extend
   it instead of adding another.

## Check

Run the command of step 4: it passes. Raise a threshold for one run: it fails.
Stage a skipped test with no assertion in a scratch file: the hook blocks it.
Unstage and delete the file: the hook passes.

Report each gate as working, skipped or pending, with the command that runs the
tests. Then say what only the user can do: push, and require the check on the
protected branch if the repo's plan allows it. `--no-verify` skips the hook.

## Remove

Look for the testing rules and their line in `AGENTS.md`, the test linter
config, the coverage thresholds and their command, the hook lines, the workflow
and its steps, the dependencies only these use (the Git history of the manifests
tells which were added) and a `scripts/unit-testing/` folder. The tests stay.
