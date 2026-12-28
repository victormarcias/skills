# pr-agent

A GitHub workflow that reviews each pull request with PR Agent. It also answers
the comments that the repo's owner addresses to it on a pull request.

## Before an install

Stop if the repo has no GitHub remote or is a fork
(`gh repo view --json isFork`).

## After an install

1. Run `gh secret list` and look for `DEEPSEEK_API_KEY`. Never read, ask for or
   handle the key itself.
2. If it is missing, set it the way the user's rules say. With no such rule,
   tell the user to run `! gh secret set DEEPSEEK_API_KEY`, which prompts for
   the value. Each repo of a personal account needs its own.
3. Say in one line whether the secret is set, and that the reviews start once
   the workflow is pushed.

## After a remove

If `gh secret list` shows `DEEPSEEK_API_KEY`, ask whether to delete it, and warn
that GitHub can't show or recover its value. Only after a yes, run
`gh secret delete DEEPSEEK_API_KEY`.

## Review effort

The review runs with `low` effort. The line `Review effort: high` in the
description of a pull request asks for a deeper and slower one.

## Upgrades

The action is pinned to the commit of a PR Agent release. To upgrade it, replace
the SHA and the version in its comment with those of a newer release.
