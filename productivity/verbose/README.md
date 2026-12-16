# verbose

`/verbose 2` lists what was done in the last 2 messages of the session, as a
table with one row per step: tool calls, failures, memory writes,
cancellations, safety blocks, failed hooks and the reply. Without a number it
shows the last message.
`/verbose full` adds each step's time, duration, exact call and first output
lines, plus model, tokens and hooks.

It reads the session transcript under `~/.claude/projects/` with a local script,
and changes nothing.
