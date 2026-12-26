---
name: install-gitflow
description: Set up the current repo for Gitflow. Creates develop from main, makes it the default branch on GitHub, sets the merge methods, protects main there when the plan allows it and checks develop out. Use when the user runs /install-gitflow or asks to set up Gitflow, create develop or protect main in a repo.
model: haiku
metadata:
  author: Victor Marcias
---

# Install Gitflow

Run `install-gitflow.sh <repo root>`, next to this file. It creates the
`develop` branch, locally and on GitHub, and changes the repo's settings
without asking: running the skill is the permission. A step that is already
done is skipped, so it can run again.

If the script stops, show its message and do nothing else. Never commit, push,
stash or switch branches to get past it.

## Report

Paste the script's output as it is, in one code block.
