# install-terminal-statusline

![The status line in green, yellow and red](example.svg)

`/install-terminal-statusline` writes `~/.claude/statusline.sh` and registers it
as the `statusLine` in `~/.claude/settings.json`, so every terminal session
shows the project, the git status (branch and file counts), the model, a
traffic-light context bar with its percentage and the tokens used. It asks
before overwriting a different script and keeps the rest of the settings
untouched.

The script lives inside [SKILL.md](SKILL.md). Run it again after changing the
script there.
