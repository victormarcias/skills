# JavaScript / TypeScript

- **Linter:** `eslint` with `@vitest/eslint-plugin`: its recommended rules
  plus `no-focused-tests`, `no-disabled-tests` and `expect-expect` as errors,
  on test files only. Script: `lint:tests`.
- **Coverage:** `@vitest/coverage-v8`. Script: `test:cov`.
- **Mutation:** `@stryker-mutator/core`. Prefer the runner plugin matching the
  test runner; the `command` runner works with any. Script: `test:mutation`.
  The floor is `thresholds.break`.
- **PR check:** `.github/workflows/mutation.yml` on `pull_request`, with
  `contents: read`: checkout, setup Node, `npm ci`, `npm run test:mutation`.
- **Hook command:** `npm run lint:tests && npm test`. Add
  `git config core.hooksPath tests/hooks || true` to the `prepare` script, so
  clones get the hook.

## Sources the tools can't read

Mutation tools skip unknown extensions. Have a mutation script in `tests/`
copy the sources to a temporary directory with a `.js` extension and run there.

Code evaluated with `node:vm` needs `process: { env: process.env }` in its
context, and the `command` runner, for mutants to activate.
