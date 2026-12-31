# code-pipeline

Skills for the path of a change, from the working tree to a published version.
Hooks are quick, and what is heavy runs on the pull request or by hand.

![The stages of code-pipeline and the skill of each one](pipeline.svg)

## Stages

| Stage   | Where                                | Skills                                                                                                                 |
| ------- | ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------- |
| Checks  | pre-commit, pull request and by hand | [linter](linter/), [addon mutation-testing](../addon/), [addon pr-agent](../addon/), [second-opinion](second-opinion/) |
| Commit  | local                                | [addon gitflow](../addon/), [commit](commit/)                                                                          |
| Release | `main`                               | [release](release/)                                                                                                    |
| Deploy  | hosting                              | [addon firebase](../addon/)                                                                                            |

## Checks

Three steps check a change, from the cheapest and most objective to the most
subjective. Steps 1 and 2 give a clear answer: a problem is a defect to fix.
Step 3 only advises, and the user decides.

| Step             | Runs         | Skill                               | Result                  | Checks                         |
| ---------------- | ------------ | ----------------------------------- | ----------------------- | ------------------------------ |
| 1 Language       | pre-commit   | [linter](linter/)                   | fixes and reports       | Ruff, Pyright strict, Prettier |
| 2 Tests          | by hand      | [addon mutation-testing](../addon/) | fails below the minimum | mutation score                 |
| 3 Second opinion | pull request | [second-opinion](second-opinion/)   | advice                  | skeptical review of the diff   |

### Step 1: Language (pre-commit)

The [linter](linter/) formats and lints the changed files, and checks Python
types in strict mode. It is a set of hooks, with nothing to run by hand. One
fixes every file the agent writes, so problems come back right away. The
pre-commit hook formats what is staged, and blocks the commit only on what it
cannot fix.

### Step 2: Tests (by hand)

[/addon install mutation-testing](../addon/) adds mutation testing to a repo. It
changes the code on purpose and expects the tests to fail. One command, run by
hand, fails when the score of a language is below its minimum.

### Step 3: Second opinion (pull request)

An AI reviewer reads the pull request and comments on it: simpler designs,
behavior the change can break, tests that would pass on garbage. Examples are
PR Agent, which [/addon install pr-agent](../addon/) adds to a repo, and
CodeRabbit. `/second-opinion` runs the same kind of review on the uncommitted
changes. It lists the files first, and secret files never go.
