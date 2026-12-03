# install-test-guardrails

`/install-test-guardrails` guards a JavaScript / TypeScript or Python repo
against weak tests: a local test linter and the tests on every commit, with no
AI, mutation testing on every pull request and on demand locally, and a
`second-opinion` command. It asks about each incompatibility before touching
anything.

It writes to the repo's `tests/`, `AGENTS.md`, workflows and config, and links
`second-opinion` into `~/.local/bin`. The second opinion sends code to
DeepSeek. Instructions: [SKILL.md](SKILL.md).
