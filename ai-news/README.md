# ai-news

![The news viewer with one item open](example.svg)

Gathers the last 14 days of important AI updates from DeepSeek, Google
(Gemini), OpenAI and Anthropic: new models, API features, product features,
deprecations and price changes. It reads only their official docs,
changelogs, release notes and GitHub releases (through `gh`), never blogs,
news sites or social media.

The items are written to `~/.cache/ai-news/news.json` and shown by
`viewer.py` in a new iTerm tab (or Terminal window): an arrow-key table with
date, vendor and headline, where a row opens to its summary and official
link. Breakthrough features are magenta, token breakthroughs cyan and
pricing changes green. Opened items are
kept in `seen.json` and hidden on later runs; `/ai-news clear` empties it.
Instructions and sources: [SKILL.md](SKILL.md).
