## Testing

- Tests, fixtures and test scripts live in `tests/`.
- Tests use `<runner>` and its assertions.
- Every test asserts on a concrete value. Skipped or focused tests, trivial
  assertions and existence checks as the only assertion don't count.
- The unit under test is never mocked. Only external dependencies are:
  network, database, clock and filesystem.
- Every function covers the happy path, edge cases (empty, missing, zero,
  negative) and errors (invalid input, failing dependency).
- A task is done when `<coverage command>` passes and every new branch is
  covered.
- Thresholds, linter rules, hooks, mutation scope and reviewer instructions
  change only after the user approves that exact change.
