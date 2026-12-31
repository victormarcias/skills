---
model: haiku
---

# pr-agent

A GitHub workflow that reviews each pull request with PR Agent. It also answers
the comments that the repo's owner addresses to it on a pull request.

## Look

Stop if the repo has no GitHub remote or is a fork
(`gh repo view --json isFork`).

## Install

1. Copy `template/.github/workflows/pr_agent.yml`, next to this file, to
   `.github/workflows/pr_agent.yml`, exactly as it is. If that file exists and
   differs, show the diff and ask before overwriting.
2. Run `gh secret list` and look for `DEEPSEEK_API_KEY`. Never read, ask for or
   handle the key itself. If it is missing, set it the way the user's rules say.
   With no such rule, tell the user to run
   `! gh secret set DEEPSEEK_API_KEY`, which prompts for the value. Each repo of
   a personal account needs its own.

## Check

The copy is identical to the original. Say in one line whether the secret is
set, and that the reviews start once the workflow is pushed.

The review runs with `low` effort. The line `Review effort: high` in the
description of a pull request asks for a deeper and slower one. The action is
pinned to the commit of a PR Agent release.

## Remove

Look for `.github/workflows/pr_agent.yml` and, with `gh secret list`, for
`DEEPSEEK_API_KEY`. Ask about the secret apart, warning that GitHub can't show
or recover its value. Only after a yes, run
`gh secret delete DEEPSEEK_API_KEY`.
