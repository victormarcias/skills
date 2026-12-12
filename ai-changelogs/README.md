# ai-changelogs

![The news viewer with one item open](example.svg)

Gathers the last 14 days of important AI updates from Anthropic, OpenAI, Google
(Gemini), DeepSeek, Qwen, Kimi, GLM (Z.ai), MiniMax and Mistral: new models, API
features, product features, deprecations and price changes. It reads only their
official docs, changelogs, release notes and GitHub releases (through `gh`),
never blogs, news sites or social media.

The items are written to `~/.cache/ai-changelogs/news.json` and shown by
`viewer.py` in a new Orca terminal, iTerm tab or Terminal window, the first one
available: an arrow-key table with date, vendor and headline, where a row opens
to its summary and official link. Breakthrough features are magenta, token
breakthroughs cyan and pricing changes green. Opened items are kept in
`seen.json` and shown struck through on later runs, so they can be read again;
`/ai-changelogs clear` empties it and forces a new fetch. Run again the same
day, it reopens the viewer without fetching. In an Orca terminal, Esc or q also
closes the tab.
Instructions and sources: [SKILL.md](SKILL.md).
