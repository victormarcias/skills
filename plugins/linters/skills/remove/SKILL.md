---
name: remove
description: Take out of the current repo the linters and hooks that /linters:add installed. Use when the user runs /linters:remove or asks to remove linting from a repo.
model: sonnet
metadata:
  author: Victor Marcias
---

# Remove the linters

Run from the repo's root. Leave everything uncommitted.

1. Run:

   ```bash
   python3 -I ${CLAUDE_PLUGIN_ROOT}/plugin.py remove
   ```

2. On `would-remove` lines, the repo has no manifest and nothing was removed.
   Show the list and ask. With a yes, run it again with `--yes`.
3. On `modified <path>` lines, those files changed after the install and were
   kept. Ask whether to remove them too. Run it again with `--also <path>` for
   each yes. With a no, stop: the hooks and the manifest stay.
4. Delete any call to `tools/linters/hooks/` left in the repo's other Git
   hooks.
