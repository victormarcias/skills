# prune-stale-branches

`/prune-stale-branches` deletes the local branches whose pull request was
merged, in the current repo. With `all`, it does it in every repo under
`$PROJECTS_ROOT`. Branches with commits outside a merged pull request are kept
and listed.

It deletes them without asking, with its own `prune-stale-branches.sh` and the
GitHub CLI, and shows the script's own output, which names each deleted branch
and its hash so it can be restored. It never touches files or the branches on
GitHub. Instructions: [SKILL.md](SKILL.md).
