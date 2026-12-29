# addon

`/addon install <name>` and `/addon remove <name>` add a tool to the current
repo or take it out. Run it again to update the tool. It asks before touching a
modified file or a hook the repo already has. An addon with several languages
asks which ones to install, and running it again adds the missing ones.

It writes the addon's files, `addons.json`, `.githooks/` and the repo's Git
config. A `core.hooksPath` set outside the repo is removed from its file. It
needs Python 3 and Git.

An addon can also change the settings of the repo on GitHub, through `gh`. The
previous ones are recorded in `addons.json`, and `remove` restores them.

- `pr-agent`: a review of every pull request.
- `unit-testing`: a linter of the tests on each commit, and the tests and their
  coverage on GitHub.
- `mutation-testing`: mutation testing with a minimum score per language, for
  JavaScript / TypeScript and Python, run by hand.
- `gitflow`: `develop` as the default branch, the merge methods and a protected
  `main`.
