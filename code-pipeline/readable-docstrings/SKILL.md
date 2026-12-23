---
name: readable-docstrings
description: Find every changed line over 80 columns in the docstrings, doc comments, comments and code of the uncommitted changes of the current repo (or of every repo with the all parameter) and re-wrap or split them. Markdown files go through /readable-markdowns. Use when the user runs /readable-docstrings or asks to check line width in docstrings, comments or code.
model: sonnet
metadata:
  author: Victor Marcias
---

# Readable docstrings

Checks the repo of the current directory. With the `all` parameter
(`/readable-docstrings all`), it checks every repo under `$PROJECTS_ROOT`.
With `all` and `$PROJECTS_ROOT` empty, stop and ask the user to export it in
`~/.zshenv` as the folder that holds the repos.

1. Run the script next to this file:

   ```bash
   python3 -I <this skill's folder>/long_lines.py --code [--all]
   ```

   It prints `path:line: width` for each changed or untracked line over
   80 columns in a file that is not Markdown. It skips Python, forks and
   lines with no spaces. No output means nothing to fix: say so in one line and
   stop.

2. For each reported line, read the file around it and fix it:
   - Docstrings, doc comments and comments: re-wrap the whole block the line
     belongs to, so every line stays at or under 80 columns and the block
     reads evenly. Keep the wording.
   - Code: split with the language's own continuation (parentheses,
     argument lists), or move a trailing comment above the line.
   - A repo whose own formatter or linter sets another limit keeps that
     limit: leave its lines alone.
3. Run the script again the same way. Repeat step 2 until it prints
   nothing.

Edit only the reported files. Never commit.

Report one line per fixed file: its path and how many lines changed.
