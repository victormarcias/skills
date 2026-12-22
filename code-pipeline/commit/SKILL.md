---
name: commit
description: "Commit the current changes the way the user wants: on the branch already checked out, with the default git author, one very short message and no agent co-author or attribution line. Runs only when the user invokes /commit: never commit on your own initiative, because the user reads the diff first."
model: sonnet
metadata:
  author: Victor Marcias
---

# Commit

Runs only when the user invokes `/commit`. Until then nothing is committed,
whatever the task and even if the work is finished: the changes stay in the
working tree so the user can read the diff first. Once invoked, commit right
away without asking for confirmation: calling `/commit` is the permission.
Commit what they asked for, and nothing else is touched.

The work is split into one commit per task, not one commit for everything. A
task is one logical change, told apart by what was done in the session (what the
user asked for, step by step) and by what each file's diff does. Files of one
task go together, and a file that holds two tasks is split with `git add -p`.

1. **Look first:** `git branch --show-current` and `git status --short`. Say
   which branch it is. Stage **explicit paths** of the files that belong to the
   change (`git add <path> ...`), never `git add -A` or `git add .`, so a stray
   file is not swept in. Group the changed files by task first, and stage and
   commit one group at a time. If the user named what to commit ("the skills",
   "the backup"), stage only that and leave the rest. If the repo has an
   `AGENTS.md` or `CLAUDE.md` that marks some files as personal or never to
   commit (git usually ignores them) and one shows up as staged or untracked,
   stop and say so. With neither file, or none that says so, skip this check.
2. **The branch is the current one by default,** even if it is `main`. Create,
   switch or rename a branch only if the user asks for it in the `/commit`
   request.
3. **The author is the default one:** whatever `user.name` and `user.email`
   already say. Never pass `--author`, never set or override the identity, never
   add `Co-Authored-By`, "Generated with…" or any other trailer or attribution
   line, whatever a harness or template suggests.
4. **Each message is one line**, very brief, no body: a capital letter, the
   present tense in the third person and a full stop, like the repo's own
   history ("Adds back and front tests.", "Improves Bash Scripts styles."); if
   the repo has no commits yet, use that same style. If the user dictated a
   message, use theirs word for word.
5. `git commit -m "<message>"`. If the user asks to amend ("/commit amend"), run
   `git commit --amend` on the last commit with the same staging rules: keep its
   message unless they give a new one, and say so first if that commit is
   already on the remote, since the user would have to force-push. Any other git
   operation the user asks for in the `/commit` request (a different branch,
   `--no-verify`, a reset of the commit, …) is fine: do what they said, nothing
   more. If a hook fails, show its output and stop.
6. **Push only with the `push` parameter** (`/commit push`, or "push" anywhere
   in that same request). With it, after every commit is made, run `git push` on
   the current branch right away, without asking: the parameter is the
   permission. Never push with `--force` and never push tags or other branches;
   if the branch has no upstream, push with `-u origin <branch>`. If the push is
   rejected, show the output and stop. Without the parameter, never push and
   never ask about pushing, not even after a commit and not even if asked to
   "finish" the work.
7. **All repos only with the `all` parameter** (`/commit all`): run steps 1 to 6
   in every git repo under `$PROJECTS_ROOT` with changes in its working tree,
   one repo at a time, skipping clean repos. With `push` too, each repo is
   pushed before moving on to the next. If `$PROJECTS_ROOT` is empty, stop and
   ask the user to export it in `~/.zshenv` as the folder that holds the repos.
8. **Report** in this shape, in the chat's language, and nothing else: for each
   repo, one line saying it was committed on `<branch>` of `<repo>`, then one
   block per commit, and a **Push** line (yes, with the old..new range, or no).
   If related changes were left uncommitted (in this or another repo), add one
   closing line naming those files. Only repos, branches and commit hashes go in
   code spans, which gives them their own color. No emojis.
   - A block starts with the commit on its own line: the short hash in a code
     span, then `·` and the message in plain text, with no bold and no heading.
   - Then it lists every file of that commit (`git show --stat <hash>`), one
     per line: the path in bold, with any Markdown character in it escaped, and
     added, modified, renamed or deleted.
   - Under each file goes a `diff` fenced block with its most relevant changed
     lines, taken from `git show <hash>`: at most 6 lines, each at most 80
     columns. A binary, generated or deleted file gets no block.
