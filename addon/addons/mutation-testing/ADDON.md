# mutation-testing

Mutation testing of a repo, for JavaScript / TypeScript with Stryker and for
Python with mutmut: it changes the code on purpose and expects the tests to
fail. Each language has a minimum score. It runs by hand, with this command,
which tests every installed language and fails when a score is below its
minimum:

```bash
python3 -I scripts/mutation-testing/run.py
```

It installs no hooks and no workflows.

## Before an install

1. Name the languages of the repo, from its root:

   ```bash
   python3 -I <skill folder>/addons/mutation-testing/detect.py
   ```

   When there is no `supported` line, warn the user and don't install. Name each
   `unsupported` language in a warning, without offering it.

2. Ask which languages to install, as a multiple-selection question, with the
   detected ones as recommended. One alone is a valid answer. When `addons.json`
   already has `mutation-testing`, offer only the supported languages missing
   from its `languages`; to take one out, `remove` the addon and install it
   again.

3. Run the tests of each chosen language. Skip a language that has no tests and
   warn the user; when none is left, don't install. When the tests of any chosen
   language fail, stop without touching anything.

Pass each language to the install:

```bash
python3 -I <skill folder>/addon.py install mutation-testing \
  --language javascript --language python
```

JavaScript / TypeScript needs `npm`, a root `package.json` and, without Vitest,
Jest or Mocha, a `test` script. Python needs tests that pytest runs, and runs
from `.venv`, `venv` or the `PATH`.

## After an install

1. Add what is missing to the project's development dependencies, with its own
   package manager, so that the manifest and the lockfile record it. Note which
   ones were added. A Python repo with no manifest gets a
   `requirements-dev.txt`. Running the install again adds no dependency that is
   already there.

   | Uses       | Dependencies                        |
   | ---------- | ----------------------------------- |
   | JavaScript | `@stryker-mutator/core@^9`          |
   | Vitest     | `@stryker-mutator/vitest-runner@^9` |
   | Jest       | `@stryker-mutator/jest-runner@^9`   |
   | Mocha      | `@stryker-mutator/mocha-runner@^9`  |
   | Python     | `mutmut>=3.5,<4`, `pytest`          |

2. Store the minimum of each new language, without asking, and report it:

   ```bash
   python3 -I scripts/mutation-testing/run.py floor
   ```

   It is the current score, rounded down, in
   `scripts/mutation-testing/floor.json`, a file to commit. The minimums already
   stored stay as they are. When a run fails it stores nothing for that
   language: tell the user, and run it again once it works.

While it runs, `scripts/mutation-testing/progress.json` holds the progress.

## Before a remove

Note which dependencies the install added. The Git history of the manifests and
lockfiles tells.

## Remove

The stored minimums go with the addon:

```bash
python3 -I <skill folder>/addon.py remove mutation-testing \
  --delete scripts/mutation-testing/floor.json
```

## After a remove

Uninstall only the dependencies the install added, with the project's package
manager, so that they leave the manifest and the lockfile. Delete a
`requirements-dev.txt` only if the install created it and nothing else is in it.
Leave the project's tests as they are.
