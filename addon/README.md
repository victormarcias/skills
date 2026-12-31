# addon

`/addon install <name>` and `/addon remove <name>` add a tool to the current
repo or take it out. A subagent follows the addon's guide: it looks at the repo,
picks what fits, respects the config already there and tests the result. It asks
when there is more than one reasonable way or something would be overwritten.
Installing again fixes what is missing. A removal lists what goes and waits for
a confirmation. The changes stay uncommitted.

- `firebase`: a Firebase project, with a script you run that sets it up and
  deploys it.
- `sponsor`: the Sponsor button of GitHub.
- `pr-agent`: a review of every pull request.
- `gitflow`: `develop` as the default branch, the merge methods and a protected
  `main`.
- `unit-testing`: test rules, a test linter and a minimum coverage.
- `mutation-testing`: mutation testing with a minimum score, run by hand.
- `linter`: format and lint on every commit.
- `demo`: a demo with mocked data, ready for GitHub Pages.
- `docs-images`: the screenshots of the README and the docs, taken from the
  running app with invented data.
