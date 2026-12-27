# addon

`/addon install <name>` and `/addon remove <name>` add a tool to the current
repo or take it out. Run it again to update the tool. It asks before touching a
modified file or a hook the repo already has.

It writes the addon's files, `addons.json`, `.githooks/` and the repo's Git
config. A `core.hooksPath` set outside the repo is removed from its file. It
needs Python 3 and Git.
