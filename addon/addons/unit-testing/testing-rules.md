## Testing

- Tests, fixtures and test scripts live in `tests/`.
- Tests use the runner the repo already has and its assertions.
- Every test asserts on a concrete value. Skipped or focused tests, trivial
  assertions and existence checks as the only assertion don't count.
- The unit under test is never mocked. Only external dependencies are:
  network, database, clock and filesystem.
- Every function covers the happy path, edge cases (empty, missing, zero,
  negative) and errors (invalid input, failing dependency).
- A task is done when the tests and the coverage check pass and every new branch
  is covered.
- Coverage minimums, test linter rules and hooks change only after the user
  approves that exact change.
