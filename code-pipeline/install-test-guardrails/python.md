# Python

Check each tool's current docs for its config keys and commands before
writing them.

- **Linter:** `ruff` with the `PT` (pytest style) rules on test files. It
  doesn't catch every skipped or assertion-less test: add a check in the hook
  for those, and prove it in the last step.
- **Coverage:** `pytest-cov` with branch coverage.
- **Mutation:** `mutmut`. If it has no built-in floor, a script in `tests/`
  runs it, computes the score from its results and fails below the floor. While
  it runs, the script keeps the same progress file, with the same fields, as
  [progress-reporter.mjs](progress-reporter.mjs).
- **PR check:** `.github/workflows/mutation.yml` on `pull_request`, with
  `contents: read`.
- **Hook command:** the linter, then `pytest`, through the repo's own
  environment manager.
