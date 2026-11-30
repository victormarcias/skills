# agnostic

`/agnostic` sweeps skills, code and docs in every repo under
`~/Documents/GitHub` for agent, model and vendor names (and needless real
names of people), and proposes neutral wording such as "the agent" or "the
cheapest model". Each skill's `README.md` is checked along with its
`SKILL.md`. It keeps what really needs the name, like `CLAUDE.md`,
`model:` values, API code, vendor-topic notes and data, and skips forks.

It shows the replacements per repo and the kept names grouped by reason,
asks about each kept group one at a time, applies only what you approve,
re-wraps the touched paragraphs and leaves the changes uncommitted. Pass a
repo or path to limit the sweep, as in `/agnostic skills`. Instructions:
[SKILL.md](SKILL.md).
