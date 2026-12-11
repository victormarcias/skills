# links

`/links` lists the APIs, local servers, consoles and admin or test pages of
the repo you are in, grouped and clickable. Use it to test a project in the
browser. `full` lists every link, docs and repo pages included. `refresh`
redoes the agent pass.

Its `links.py` reads the repo's tracked files and config files, never
secrets. The first run in a repo saves what the agent adds in
`.claude/memory/links.md`. Instructions: [SKILL.md](SKILL.md).
