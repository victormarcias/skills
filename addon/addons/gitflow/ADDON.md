# gitflow

Sets the repo up for
[Gitflow](https://nvie.com/posts/a-successful-git-branching-model/): work goes
on `develop` or `feature/*`, and `main` only gets `release/*` and `hotfix/*`.
It needs `gh` signed in with admin access to the repo, and a first commit
pushed to `main`.

## Install

It creates `develop` from `main` when GitHub lacks it, makes it the default
branch and checks it out. On GitHub it allows merge commits and squash, turns
rebase off, deletes merged branches and adds the `Protect main` ruleset, so
that `main` only takes pull requests with a merge commit. A ruleset of that
name that already exists is left as it is. Rulesets need a public repo or a
paid plan; without them, the script says so and does the rest.

The script changes these settings without asking: running the command is the
permission. When it stops, show its message and do nothing else. Never commit,
push, stash or switch branches to get past it.

## Remove

It makes `main` the default branch, deletes the `Protect main` ruleset and puts
the merge methods and the branch deletion back as `addons.json` recorded them.
No branch is deleted.

## After an install or a remove

Show the script's output as it is, in one code block.
