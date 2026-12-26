# JavaScript / TypeScript

- **Linter:** `eslint` with `@vitest/eslint-plugin`: its recommended rules
  plus `no-focused-tests`, `no-disabled-tests` and `expect-expect` as errors,
  on test files only. Script: `lint:tests`.
- **Coverage:** `@vitest/coverage-v8`. Script: `test:cov`.
- **Mutation:** `@stryker-mutator/core`. Use the runner plugin matching the test
  runner, which runs only the tests that cover each mutant. The `command` runner
  starts every test again per mutant: only when no plugin fits. Script:
  `test:mutation`. The floor is `thresholds.break`. Copy
  [progress-reporter.mjs](progress-reporter.mjs) to `tests/`, name it in
  `appendPlugins` as `./tests/progress-reporter.mjs` and add `progress-file` to
  `reporters`.
- **Config:** `tests/eslint.config.mjs` and `tests/stryker.config.json`.
  ESLint 10 finds its config from each linted file's folder, with `files`
  patterns relative to it; older versions need `-c`. Stryker takes the path:
  `stryker run tests/stryker.config.json`, with `$schema` pointing to
  `../node_modules/`. An ESLint config that also lints application code stays
  where it is.
- **PR check:** `.github/workflows/mutation.yml` on `pull_request`, with
  `contents: read`: checkout, setup Node, `npm ci`, `npm run test:mutation`.
- **Hook command:** `npm run lint:tests && npm test`. Give clones the hook with
  this `prepare` script, which fails when Git can't set it and does nothing
  outside a repo:

  ```bash
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git config core.hooksPath tests/hooks
  fi
  ```

  In `package.json` it goes on one line.

## Sources the tools can't read

Mutation tools and linters skip unknown extensions. When the platform also
accepts `.js` (Apps Script runs `.js` and `.gs` alike), rename the sources as a
prerequisite, together with every ignore file, script and doc that names them,
and leave vendored libraries as they are. Otherwise have a mutation script in
`tests/` copy the sources to a temporary directory with a `.js` extension and
run there.

Scripts that share one global scope, with no imports or exports, load through a
Vite plugin in `tests/`: it appends to each source an `export` of its top-level
declarations and assigns them to `globalThis`. Skip the names starting with
`stry`, which Stryker injects. Platform services are stubbed with
`vi.stubGlobal`.

In Stryker's `ignorePatterns`, list each excluded path. A catch-all with
negated exceptions can leave the sandbox without sources.

Code evaluated with `node:vm` needs `__stryker__: globalThis.__stryker__` in its
context for mutants to activate, and `"vitest": { "related": false }` when the
tests don't import the sources.
