---
name: scaffolding
description: Tidy the folder structure of an existing project, creating the folders it needs (source, scripts, assets, docs, public, config, tests), following the framework's conventions and showing a move plan before touching files. Use when the user runs /scaffolding or asks to scaffold, organize or restructure a project's folders.
model: opus
metadata:
  author: Victor Marcias
---

# Scaffolding

Orders the project in the current directory around a base layout:

| Folder     | Holds                                                 |
| ---------- | ----------------------------------------------------- |
| `source/`  | application code                                      |
| `scripts/` | build, deploy and maintenance scripts                 |
| `assets/`  | images, fonts, audio and icons the code or build uses |
| `docs/`    | documentation and the images only it shows            |
| `public/`  | files served as they are, web projects only           |
| `config/`  | configuration files                                   |
| `tests/`   | tests                                                 |

## Rules

- **The framework wins.** Where the language, framework or tool has its own
  convention for a folder, use that name and place. The base layout applies
  only where there is none.
- **Only folders with a use.** Create a folder only when files move into
  it.
- **Images follow their references.** Before moving an image, one already in
  `assets/` included, find what references it. Used only by documentation,
  it goes in `docs/`; used by code or the build, it goes in `assets/`.
- **`public/` is exposed.** Everything in it can be downloaded by anyone:
  never move secrets, local config or private data there.
- **Frequent scripts stay at the root.** Scripts run all the time, like
  build and deploy, are not moved to `scripts/`.
- **Tools keep their files.** A file a tool expects in a fixed place (usually
  the root) stays there, unless the tool has a setting for the new path.
- **Ignored stays ignored.** A move never leaves an ignored file visible to
  Git: update the ignore files and check each one with `git check-ignore`.
- **Mixed folders split by module.** A folder whose loose files clearly
  belong to more than one module, with several files each, gets a subfolder
  per module. A single file never gets its own. The framework's layout comes
  first.
- **Extra folders stay.** A folder outside the base layout that makes sense
  is left as it is.

## Steps

1. **Check the project.** Run from its root. Stop if it is a fork
   (`gh repo view --json isFork`); with no GitHub remote, skip that check.
   In a git repo with uncommitted changes, stop and say so. Without Git,
   warn in step 4 that moves have no easy undo.
2. **Read it.** Identify the stack, its conventions, the mixed folders at
   any depth, and every place that holds a path: imports, build and tool
   config, CI workflows, deploy settings, ignore files, docs.
3. **Plan.** Show a table with each folder to create and each move (from, to,
   references to update), plus what stays out of place and why. If nothing
   needs to move, say so and stop.
4. **Confirm** with one multiple-choice question: apply the plan or cancel.
   Wait for the answer.
5. **Apply.** Move tracked files with `git mv` and the rest with `mv`, never
   overwriting. Update every reference from step 2.
6. **Verify.** Search for the old paths and run the project's build, tests or
   linter, whichever exist. Report any failure with its output.
7. **Leave it uncommitted.** Report the paths that live outside the repo
   (hosting dashboards, symlinks, scheduled jobs) and need a manual change.
