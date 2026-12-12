---
name: links
description: List the APIs, local servers, consoles and admin or test pages of the current repo in the terminal, ready to click. Use when the user runs /links or asks for a project's links, URLs, consoles or admin pages. With full, lists every link, docs and repo pages included. With refresh, redoes the saved agent pass.
model: sonnet
metadata:
  author: Victor Marcias
---

# Links

Run `python3 links.py` (the script next to this file) from the current
repo. It prints one Markdown list, each link marked with the emoji of its
category, and a legend below. With `full`, add `--full`:
docs, skill folders, files not yet tracked, repo pages and third party links
are listed too.

## Agent pass

Only when the output ends with `AGENT PASS PENDING`, or with `refresh`.

1. Find what the script cannot see: URLs built from code or config (base
   URL plus route, subdomains, admin routes of the app), deploy targets in
   scripts and consoles of services the code uses. The script skips docs:
   take from them only the URLs where this project itself runs or is
   managed. Add only APIs, consoles and admin or test pages of the project:
   no docs, repo pages, assets or links inside skill folders. Never open
   secret files. A hosted project gets one console link, its overview: the
   rest is reached from there.
2. Save them in `.claude/memory/links.md` at the repo root, one
   `- Label: URL` line each, under a `## App`, `## API` or
   `## Consoles and admin` heading. Include only URLs backed by something
   in the repo, never guessed ones, and none carrying a token or password.
   With nothing to add, save the file empty.
3. Run the script again.

## Output

Reply with the whole list and its legend as the script printed them:
bullets, emojis, bare URLs, no code block, nothing summarized or left out.
Skip the pending line.
