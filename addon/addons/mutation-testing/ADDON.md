---
model: opus
---

# mutation-testing

Mutation testing: it changes the code on purpose and expects the tests to fail.
Stryker for JavaScript and TypeScript, mutmut for Python, the standard tool for
another language. It runs by hand: it installs no hook and no workflow.

## Look

Find the languages with code, their tests and test runner, the package manager
and any mutation config. Run the tests of each language. Warn about a language
without tests or without a mutation tool, and leave it out. When tests fail,
stop without touching anything. With several languages, ask which ones, several
allowed, with all the ones found as recommended.

Ask too, one question each, with the recommended option first, when the tool
can't parse or reach some sources, when files are mostly data (leave them out,
or keep them) and when a file to be edited has uncommitted changes.

## Install

1. Add the tools to the development dependencies, with the project's package
   manager. A Python repo with no manifest gets a `requirements-dev.txt`.
2. Configure what gets mutated: the project's source, never tests, mocks, type
   declarations, config files, generated or vendored code.
3. Ignore in Git the reports and temporary folders of the tools.
4. Set one command, documented in the repo, that runs every installed language
   and fails when a score is below its minimum. Use what the repo has for
   commands (an npm script, a Makefile), or a script in `scripts/`.
5. The minimum of each language is its current score rounded down, stored
   without asking. A minimum already stored stays, unless it is 0. When a run
   fails or its score is 0, store nothing for that language: fix the cause, as
   the check says, or report it.

The score is the killed and timed out mutants over the killed, timed out,
survived and uncovered ones. No valid mutant is a failure, not a pass.

## JavaScript and TypeScript

- **Stryker runner.** `@stryker-mutator/core` with the runner of the repo's
  framework (`vitest-runner`, `jest-runner`, `mocha-runner`), same major.
  Without one, such as with `node --test`, use the `command` runner with the
  repo's test command: it starts every test again for each mutant, so only when
  no plugin fits. pnpm needs the runner listed in `plugins`.
- `thresholds.break` holds the minimum. Point `$schema` of a JSON config to the
  schema in `node_modules/`.
- List each excluded path in `ignorePatterns`: a catch-all with negated
  exceptions can leave the sandbox without sources.
- **`.gs` files** (Apps Script). Check which extensions the instrumenter parses.
  When `.gs` is not one, the mutation command works on a temporary copy with the
  files renamed to `.js`, and the tests load the extension they find there. The
  repo's files keep their names. When the platform also takes `.js`, renaming
  them for good is the other option: ask, and update every ignore file, script
  and doc that names them. Vendored libraries stay as they are.
- **Global scope.** Files that share one global scope have no exports. Don't add
  exports for the tool: the tests load each file as the runtime does, in the
  order it needs. With Vitest, a plugin next to the tests can append to each
  source, as it loads it, an assignment of its top-level declarations to
  `globalThis`. Skip the names starting with `stry`, which Stryker injects, and
  stub the platform services with `vi.stubGlobal`.
- **`node:vm`.** Code that tests run with `node:vm` gets a new global, so it
  never sees which mutant is active and every mutant survives. Pass
  `__stryker__: globalThis.__stryker__` and `process` into the context, or run
  it with `runInThisContext`. Read the file by a path relative to the test, so
  that it is the instrumented copy of the sandbox. When the coverage per test
  still misses these files, set `coverageAnalysis` to `"off"`. With the Vitest
  runner, tests that don't import the sources also need
  `"vitest": { "related": false }`.

## Python

- mutmut runs the tests with pytest, which also runs `unittest` ones.
- Its settings go in `pyproject.toml` or `setup.cfg`, with the names the
  installed version uses for the source paths. It works on a copy under
  `mutants/`: list in `also_copy` what the tests need besides the sources.
- It has no threshold: the command of step 4 computes the score from its
  results and compares it. A mutant left untested is a failed run.

## Check

Run the command: it passes and reports a score per language. A score of 0 or
with every mutant surviving means the tests don't load the mutated code: fix
that before storing a minimum. Raise a minimum above the score for one run: the
command fails.

## Remove

Look for the tool configs, the stored minimums, the command and its mention in
the docs, the dependencies the install added (the Git history of the manifests
tells), the lines of `.gitignore`, the reports, `mutants/`, `.stryker-tmp/` and
a `scripts/mutation-testing/` folder. The tests stay.
