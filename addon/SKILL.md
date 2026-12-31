---
name: addon
description: Install or remove an addon in the current repo with `/addon install <name>` or `/addon remove <name>`. Use when the user runs /addon or asks to add or take out one of these tools.
model: haiku
metadata:
  author: Victor Marcias
---

# Addon

`/addon install <name>` puts a tool in the current repo. `/addon remove <name>`
takes it out. Each addon is a folder of `addons/`, next to this file, with its
guide, `ADDON.md`, and the files the guide copies as they are. When the action
or the name is missing, ask for it.

| Addon              | What it puts in the repo                        |
| ------------------ | ----------------------------------------------- |
| `firebase`         | a Firebase project and its deploy               |
| `sponsor`          | the Sponsor button of GitHub                    |
| `pr-agent`         | a review of every pull request                  |
| `gitflow`          | Gitflow branches and their protection on GitHub |
| `unit-testing`     | test rules, test linter and minimum coverage    |
| `mutation-testing` | mutation testing with a minimum score           |
| `linter`           | format and lint on every commit                 |
| `demo`             | a demo with mocked data for GitHub Pages        |
| `docs-images`      | the screenshots of the README and the docs      |

## Run it

1. Read `model:` in the frontmatter of the addon's `ADDON.md`.
2. Launch a subagent with that model. Give it the action, the root of the repo,
   the path of the addon's folder and the sections of this file from "Rules"
   down.
3. The subagent never talks to the user. When it needs an answer or a
   confirmation, it stops and returns the question, with what the user needs to
   decide. Ask the user, then continue that same subagent with the answer.
4. Show the user the subagent's report.

## Rules

Follow the guide. Look at the repo before changing anything: its languages,
package managers, manifests, hooks, workflows and the config of its tools. Stop
and return every question for the user.

What gets installed works on its own: no absolute paths, and nothing in the
repo names `/addon` or this skill. Leave the changes uncommitted: never commit,
and push only what the guide orders.

## Install

1. Read the current documentation of the tools before writing their config, and
   pin the current versions.
2. Respect the config the repo already has: extend it, don't replace it.
3. Ask only when there is more than one reasonable way, or when something of
   the user's would be overwritten.
4. Test that what was installed works, as the guide says, and report the result.

Installing again reviews what is there and fixes what is missing, without
duplicating anything.

## Remove

1. Search the repo for what the guide says the addon leaves.
2. Leave out whatever another tool of the repo uses.
3. Return the list of what goes and ask for confirmation.
4. Delete only after the user confirms, then check that nothing else broke.

Leave the project's own code and tests as they are.
