# readable

`/readable` finds every line over 80 columns in the uncommitted changes of
the current repo, or of every repo with `all`, and re-wraps the paragraph
or code each one belongs to. It also re-wraps a changed Markdown line cut well
short of the limit. Emoji count as 2 columns; forks, table rows, frontmatter
and unbreakable lines are skipped.

It checks with [long_lines.py](long_lines.py), edits only the files it
reports and never commits. Instructions: [SKILL.md](SKILL.md).
