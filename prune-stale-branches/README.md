# prune-stale-branches

`/prune-stale-branches` deletes the local branches whose upstream was deleted
on the remote, in the current repo. With `all`, it does it in every repo under
`~/Documents/GitHub`.

It deletes them without asking, with its own `prune-stale-branches.sh`, and
shows the script's own output, which names each deleted branch and its hash
so it can be restored. It never touches files. Instructions:
[SKILL.md](SKILL.md).
