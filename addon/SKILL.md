---
name: addon
description: Install, update or remove an addon in the current repo with `/addon install <name>` or `/addon remove <name>`. Use when the user runs /addon or asks to add or take out one of these tools.
model: sonnet
metadata:
  author: Victor Marcias
---

# Addon

`/addon install <name>` puts a tool in the current repo, or updates it.
`/addon remove <name>` takes it out. When the action or the name is missing, ask
for it. The addons are the folders of `addons/`, next to this file.

## 1. Check Python 3

Before anything else:

```bash
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))'
```

If it fails, stop without touching anything and tell the user to install Python
3.9 or later (`brew install python`, or the installer from python.org).

## 2. Run the script

Read the addon's `ADDON.md` first, and follow what it says to do before an
install or a remove. From the repo's root, with the path of this skill's folder:

```bash
python3 -I <skill folder>/addon.py install <name>
python3 -I <skill folder>/addon.py remove <name>
```

Exit code 0 means done. 1 means it failed and the repo is as it was, except
when the message says GitHub may be partly configured. A `remove` that fails
while changing GitHub keeps its record: run it again. 3 means nothing was
changed and answers are needed: ask one multiple-choice question per line, then
run again with every answer.

| Line                  | What to ask                        | Answer flag                       |
| --------------------- | ---------------------------------- | --------------------------------- |
| `language <name>`     | which ones, several allowed        | `--language <name>`, once each    |
| `modified <path>`     | show the diff: overwrite or keep   | `--overwrite` or `--keep`         |
| `existing <path>`     | show the diff and the warning      | `--overwrite` or `--keep`         |
| `modified` on remove  | delete or keep                     | `--delete` or `--keep`            |
| `extra <path>`        | not from the addon: delete or keep | `--delete` or `--keep`            |
| `hook <event> <path>` | join or replace                    | `--join <event>` or `--replace …` |
| `would-remove <path>` | show the whole list: remove or not | `--yes`                           |

On `remove`, an `option <name>` line is a GitHub setting that changed after the
install. Show the whole line and ask whether to restore it, which leaves it as
`remove` would, or keep it as it is now.

| Line            | What to ask     | Answer flag                           |
| --------------- | --------------- | ------------------------------------- |
| `option <name>` | restore or keep | `--restore <name>` or `--keep <name>` |

For each `hook` line, read the hook and say what it does. Recommend one option:
replace it when the addon does the same or better, join it otherwise. A joined
hook runs from where it is. A replaced one stops running and its file is not
deleted. Hooks that already live in `.githooks` move to `.githooks/previous/`
either way, so check that they don't depend on their own location.

A `removing core.hooksPath` line means a setting from outside the repo is taken
out of that file, and `remove` does not put it back. Tell the user the value and
the file.

When the script is done, follow what `ADDON.md` says to do after an install or a
remove. Leave the changes uncommitted.

## Addon format

```
addons/<name>/
├── addon.json   # {"version": "1.0.0"}
├── ADDON.md     # instructions for the agent
├── template/    # mirrors the root of the target repo
└── languages/   # optional: one folder per language, each like template/
```

- An addon with `languages/` installs `template/`, which is common to all, and
  the folders of the chosen languages, passed as `--language <name>`. A path
  ships in one folder only. A later install adds the languages passed to the
  ones already installed, and updates them all; only `remove` takes one out.

- An addon either writes files, from `template/`, or changes settings of the
  repo on GitHub, declared in the `github` key of `addon.json`: the `base`
  branch, the `branch` that becomes the default, the merge `settings` and the
  `ruleset`.

- Everything under `template/` and each chosen language folder is copied to the
  same path in the repo. A file that starts with `#!` is made executable.
- Its scripts and their config go together in `scripts/<name>/`. Only what Git,
  GitHub or another tool needs in a fixed place goes elsewhere.
- It generates temporary files only in `scripts/<name>/`, and ships a
  `.gitignore` there that names them. `remove` deletes what Git ignores in that
  folder without asking.
- A hook script goes in `template/.githooks/<event>.d/<name>`. Git's arguments
  and input reach it. A hook only runs what takes seconds, on the files of the
  commit. Tests and anything slower go in a GitHub workflow.
- What an addon installs works without this skill: no absolute paths and no
  references to it. An addon does one thing and needs no other addon or skill.
- `version` is SemVer: patch fixes something; minor adds something without
  breaking the project; major can stop the project or asks it to do something.
  It goes up once per pull request, and only when `template/`, `languages/` or
  the `github` key changes.

## What the repo keeps

`addons.json`, at the root, records each addon's version, its installed
languages and the hash of every file it wrote. For an addon that changes
GitHub, it records the settings from before the first install and as the last
install left them.
`.githooks/README.md` says how to turn the hooks on in a clone.
The script fails on a path that leaves the repo or goes through a symlink.
