---
name: add
description: Install one standard linter and formatter per language in the current repo, with an agent hook and Git hooks, or update an earlier install. Use when the user runs /linters:add or asks to add or update linting in a repo.
model: sonnet
metadata:
  author: Victor Marcias
---

# Add the linters

Installs the linters into the current repo. Run again, it updates them. Run
from the repo's root. Leave everything uncommitted.

Stop in a fork (a repo with an `upstream` remote): it keeps the upstream's
conventions.

1. Run the installer:

   ```bash
   python3 -I ${CLAUDE_PLUGIN_ROOT}/plugin.py add
   ```

2. For each `modified <path> <source>` line, the repo's file differs from the
   installed one. Show `diff <path> <source>` and ask whether to replace it.
   `modified-hook <path>` means the agent hook was edited: show it and ask.
   `obsolete <path>` is an edited file that is no longer shipped: ask whether
   to delete it. Then run the command again with `--replace <path>` for each
   yes.
3. On `hooks-taken <folder>`, the repo already has Git hooks. Ask whether to
   add the linters to them. With a yes, add these calls to the hooks in that
   folder, creating the missing ones as executable `sh` scripts. A hook that
   already has its call stays as it is:

   - `pre-commit`: `tools/linters/hooks/pre-commit || exit 1`
   - `pre-push`: `tools/linters/hooks/pre-push "$@" || exit 1`

   The push hook reads standard input. A hook that also reads it saves it to
   a file first and gives a copy to each reader.

   On `hooks-shared <folder>`, the hooks in place also serve other repos:
   never edit them. Ask whether to run
   `git config core.hooksPath tools/linters/hooks`, which turns the shared
   ones off in this repo.

4. Install the JS tools: `npm ci --prefix tools/linters`. Make sure
   `node_modules/` is in `.gitignore`.
5. Run `tools/linters/lint.py --all` and report how many files have problems.
   Fix them only with a yes: the commit hook checks each staged file whole.

If it rejects a JSON file, nothing was changed: show the error and
stop.

Ruff, Pyright and ShellCheck come from the machine. When one is missing, the
linter says how to install it.
