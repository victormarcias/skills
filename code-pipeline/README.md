# code-pipeline

Skills for the path of a change, from the working tree to a published version.
Local stages are quick, and the heavy ones run on the pull request.

![The stages of code-pipeline and the skill of each one](pipeline.svg)

## Stages

| Stage   | Where                       | Skills                                                                                                                                                                                                                                                |
| ------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Checks  | pre-commit and pull request | [linters](../plugins/linters/), [readable-docstrings](readable-docstrings/), [readable-markdowns](readable-markdowns/), [install-test-guardrails](install-test-guardrails/), [install-pr-agent](install-pr-agent/), [second-opinion](second-opinion/) |
| Commit  | local                       | [install-gitflow](install-gitflow/), [commit](commit/)                                                                                                                                                                                                |
| Release | `main`                      | [release](release/)                                                                                                                                                                                                                                   |
| Deploy  | hosting                     | [install-firebase](install-firebase/)                                                                                                                                                                                                                 |

## Checks

Three steps check a change, from the cheapest and most objective to the most
subjective. Steps 1 and 2 give a clear answer: a problem is a defect to fix.
Step 3 only advises, and the user decides.

| Step             | Runs                        | Skill                                                                                                                  | Result                         | Checks                             |
| ---------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------ | ---------------------------------- |
| 1 Language       | pre-commit                  | [linters](../plugins/linters/), [readable-docstrings](readable-docstrings/), [readable-markdowns](readable-markdowns/) | fixes and reports              | Ruff, Pyright strict, Prettier     |
| 2 Tests          | pre-commit and pull request | [install-test-guardrails](install-test-guardrails/)                                                                    | blocks the commit or the merge | test linter, tests, mutation score |
| 3 Second opinion | pull request                | [second-opinion](second-opinion/)                                                                                      | advice                         | skeptical review of the diff       |

### Step 1: Language (pre-commit)

The `linters` plugin formats and lints a repo's files, and checks Python types
in strict mode. It also runs after every file the agent writes, so problems
come back right away. The pre-commit hook runs it in check mode, which rewrites
nothing and fails on a file that needs formatting. `/readable-docstrings`
re-wraps the changed docstrings, comments and code over 80 columns, and
`/readable-markdowns` does the same for Markdown.

### Step 2: Tests (pre-commit and pull request)

`/install-test-guardrails` sets up a repo so that weak tests cannot pass. The
pre-commit hook runs the test linter and the tests. Every pull request runs
mutation testing, which changes the code on purpose and expects the tests to
fail. The score has to stay above a floor.

### Step 3: Second opinion (pull request)

An AI reviewer reads the pull request and comments on it: simpler designs,
behavior the change can break, tests that would pass on garbage. Examples are
PR Agent, which [install-pr-agent](install-pr-agent/) adds to a repo, and
CodeRabbit. `/second-opinion` runs the same kind of review on the uncommitted
changes. It lists the files first, and secret files never go.
