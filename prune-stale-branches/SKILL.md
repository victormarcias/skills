---
name: prune-stale-branches
description: Delete the local git branches whose upstream was deleted on the remote, in the current repo, or in every repo under ~/Documents/GitHub with the all parameter. Use when the user runs /prune-stale-branches or asks to clean up gone or merged local branches.
model: sonnet
metadata:
  author: Victor Marcias
---

# Prune stale branches

Git cleanup only. Working trees stay untouched.

Scope: the current repo. With `all`, every git repo under
`~/Documents/GitHub`, forks included.

For each repo in scope, run `prune-stale-branches.sh -y <repo>` (next to
this file). It deletes the local branches whose upstream was deleted on the
remote, without asking.

## Report

Paste the script's output as it is, emojis included and without the color
codes, in one code block, keeping the blank line the script leaves between
repos. Nothing is summarized or reworded. Repos with nothing to prune are
shown too.
