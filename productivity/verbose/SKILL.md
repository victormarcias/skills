---
name: verbose
description: Show what was done in the last N messages of the session, as a table with one row per step (tool calls, failures, memory writes, cancellations, blocks, failed hooks and the reply). Use when the user runs /verbose or asks for a step by step log of the session.
model: haiku
metadata:
  author: Victor Marcias
---

# verbose

Run the script with the number of messages asked for, 1 when none is given, and
`full` when asked for:

```bash
python3 "${CLAUDE_SKILL_DIR}/verbose.py" "${CLAUDE_SESSION_ID}" $ARGUMENTS
```

Reply with the script's output, verbatim, as Markdown so the tables render:
no code block around it. Add nothing before or after it: no summary, no
explanation, no extra steps. If the script fails, show its error instead.
