# readable-docstrings

`/readable-docstrings` finds every line over 80 columns in the changed
docstrings, doc comments, comments and code of the current repo, or of every
repo with `all`, and re-wraps the text or splits the code each one belongs to. Markdown files go through
[readable-markdowns](../readable-markdowns/). Emoji count as 2 columns; Python,
forks and unbreakable lines are skipped.

It checks with [long_lines.py](long_lines.py), which `/readable-markdowns` also
uses, edits only the files it
reports and never commits. Instructions: [SKILL.md](SKILL.md).
