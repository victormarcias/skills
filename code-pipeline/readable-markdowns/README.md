# readable-markdowns

`/readable-markdowns` finds every line over 80 columns in the changed `.md`
files of the current repo, or of every repo with `all`, and re-wraps the
paragraph each one belongs to. It also re-wraps a line cut well short of the
limit. Emoji count as 2 columns; forks, table rows and frontmatter are skipped.

It checks with the script of [readable-docstrings](../readable-docstrings/), with its `--markdown`
filter, edits only the files it reports and never commits. Instructions:
[SKILL.md](SKILL.md).
