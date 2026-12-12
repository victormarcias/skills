---
name: readable-markdowns
description: Find every changed Markdown line over 80 columns, or cut short, in the uncommitted changes of the current repo (or of every repo with the all parameter) and re-wrap the paragraphs they belong to. Use when the user runs /readable-markdowns or asks to check line width in READMEs, docs or skills.
model: haiku
metadata:
  author: Victor Marcias
---

# Readable markdowns

Checks the Markdown files of the repo of the current directory. With the `all`
parameter (`/readable-markdowns all`), it checks every repo under
`$PROJECTS_ROOT`. With `all` and `$PROJECTS_ROOT` empty, stop and ask the user
to export it in `~/.zshenv` as the folder that holds the repos.

1. Run the script of the `readable-docstrings` skill with its Markdown filter:

   ```bash
   python3 -I ~/.claude/skills/readable-docstrings/long_lines.py --markdown [--all]
   ```

   It prints `path:line: width` for each changed or untracked `.md` line
   over 80 columns, and `path:line: short` for a changed line that ends
   before column 60 when the next word would still fit. It skips forks,
   table rows, frontmatter and lines with no spaces. No output means nothing
   to fix: say so in one line and stop.
2. For each reported line, read the file around it and re-wrap the whole
   paragraph or list item it belongs to, so every line stays at or under 80
   columns and the paragraph reads evenly. Keep the wording. A code block
   keeps its content: split a long line with the language's own continuation
   or move a trailing comment above it. A repo whose own formatter or linter
   sets another limit keeps that limit: leave its lines alone.
3. Run the script again the same way. Repeat step 2 until it prints
   nothing.

Edit only the reported files. Never commit.

Report one line per fixed file: its path and how many lines changed.
