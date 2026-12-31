---
name: prune-stale-branches
description: Delete the local git branches whose pull request was merged, in the current repo, or in every repo under PROJECTS_ROOT with the all parameter. Use when the user runs /prune-stale-branches or asks to clean up gone or merged local branches.
model: haiku
metadata:
  author: Victor Marcias
---

# Prune stale branches

Git cleanup only. Working trees stay untouched.

Scope: the current repo. With `all`, every git repo under
`$PROJECTS_ROOT`, forks included.
With `all` and `$PROJECTS_ROOT` empty, stop and ask the user to export it in
`~/.zshenv` as the folder that holds the repos.

For each repo in scope, run `prune-stale-branches.sh -y <repo>` (next to
this file). It deletes the local branches whose pull request was merged, without
asking, and keeps the ones with commits that the pull request lacks. It needs
`gh` signed in.

## Report

Paste the script's output as it is, emojis included and without the color
codes, in one code block, keeping the blank line the script leaves between
repos. Nothing is summarized or reworded. Repos with nothing to prune are
shown too.
