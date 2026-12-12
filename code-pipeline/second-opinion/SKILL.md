---
name: second-opinion
description: Send the uncommitted changes of the current repo to an external reviewer and show its critique, after listing the files that would leave the machine. Use when the user runs /second-opinion or asks for an outside review of a change before committing.
model: haiku
metadata:
  author: Victor Marcias
---

# Second opinion

An external reviewer reads the uncommitted changes and answers as a skeptic
(the instructions are in [review.md](review.md)). Its answer is advice: the
user decides what to apply.

## Install the command

Run once per machine. Link the script as a command:

```bash
mkdir -p ~/.local/bin
ln -sf ~/.claude/skills/second-opinion/second-opinion.py \
  ~/.local/bin/second-opinion
```

The user stores `DEEPSEEK_API_KEY` in `~/.config/second-opinion/.env`. Never
read, ask for or handle the key.

## Run

1. Run `second-opinion --dry-run` from the repo's root and show the list of
   files it would send. Secret files and lock files are never in it.
2. If the repo holds private or personal data, say that the code leaves the
   machine and wait for a clear yes. Otherwise continue.
3. Run `second-opinion "<what was asked>"` and show its answer as it is.

Never commit, and never apply the reviewer's advice without the user's
approval.
