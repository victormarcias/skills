# unit-testing

Guards a repo's unit tests, for Vitest, pytest and unittest. `pre-commit` lints
the test files of the commit: a test that asserts nothing or is skipped blocks
it. A GitHub workflow runs the tests of each pull request and of each push to
`main` and `develop`. It fails when one fails, when there is no test or when the
coverage is below the stored minimum. No local hook runs the tests.

Test files follow each runner's default names: `*.test.*` and `*.spec.*` for
Vitest, `test*.py` and `*_test.py` for Python. Vitest is read from the root
`package.json`, and Python runs from `.venv`, `venv` or the `python3` in use.

## Before an install

Warn the user and don't install when the repo uses none of the three runners:
no `vitest` in the root `package.json`, no pytest configuration, dependency or
test, and no `unittest.TestCase` test.

The workflow installs the dependencies with npm, from the root `package.json`,
and with uv, from the root `pyproject.toml` or `requirements*.txt`. When the
repo uses another package manager, warn that the workflow won't find them, and
ask before going on.

## After an install

1. Add what is missing to the project's development dependencies, with its own
   package manager, so that the manifest and the lockfile record it. Note which
   ones were added. A Python repo with no manifest gets a
   `requirements-dev.txt`.

   | Runner   | Dependencies                                             |
   | -------- | -------------------------------------------------------- |
   | Vitest   | `eslint`, `@vitest/eslint-plugin`, `@vitest/coverage-v8` |
   | pytest   | `ruff`, `pytest-cov`                                     |
   | unittest | `coverage`                                               |

   A repo with TypeScript tests also needs `typescript-eslint`.
   `@vitest/coverage-v8` has the version of `vitest`.

2. Add this line to `AGENTS.md`, creating the file if there is none. Skip it
   when a line already links the rules.

   ```markdown
   - Follow the [testing rules](scripts/unit-testing/testing-rules.md).
   ```

3. Measure and store the minimum coverage, and report it:

   ```bash
   python3 scripts/unit-testing/check.py floor
   ```

   It keeps the minimums already stored in
   `scripts/unit-testing/coverage-floor.json`, a file to commit. When a test
   fails it stores nothing for that runner: tell the user, and run it again
   once the test passes.

4. When another workflow already runs the same tests, name it and ask whether to
   delete it: they would run twice.

## Before a remove

Note what the install added: the dependencies, the `AGENTS.md` line and whether
`AGENTS.md` was created for it. The Git history of those files tells.

## Remove

The stored minimum goes with the addon:

```bash
python3 -I <skill folder>/addon.py remove unit-testing \
  --delete scripts/unit-testing/coverage-floor.json
```

## After a remove

1. Take the testing rules line out of `AGENTS.md`. Delete the file only if the
   install created it and nothing else is in it.
2. Uninstall only the dependencies the install added, with the project's package
   manager, so that they leave the manifest and the lockfile. The ones the
   project already had stay.
3. Leave the project's tests as they are.
