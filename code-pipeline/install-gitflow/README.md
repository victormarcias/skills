# install-gitflow

`/install-gitflow` sets up the current repo for
[Gitflow](https://nvie.com/posts/a-successful-git-branching-model/): work goes
on `develop` or `feature/*`, and `main` only gets `release/*` and `hotfix/*`. It
creates `develop` from `main`, makes it the default on GitHub and checks it
out. The repo needs a first commit pushed to `main`.

On GitHub it allows merge commits and squash, deletes merged branches, and adds
a ruleset so that `main` only takes pull requests with a merge commit. Rulesets
need a public repo or a paid plan; without them, the script says so and does the
rest. Instructions: [SKILL.md](SKILL.md).
