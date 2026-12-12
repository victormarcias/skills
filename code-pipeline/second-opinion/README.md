# second-opinion

`/second-opinion` sends the uncommitted changes of the current repo to an
external reviewer that answers as a skeptic: simpler designs, behavior the
change can break, tests that would pass on garbage. It lists the files first,
and secret and lock files never go.

It links `second-opinion` into `~/.local/bin` and reads `DEEPSEEK_API_KEY` from
`~/.config/second-opinion/.env`. The code leaves the machine for DeepSeek.
Instructions: [SKILL.md](SKILL.md).
