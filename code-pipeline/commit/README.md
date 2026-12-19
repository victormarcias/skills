# commit

`/commit` commits the current changes on the branch you already have checked
out, with one short message per task under your own git author. It splits the
work into one commit per task, judging by what was done in the session, stages
only the files that belong to each, adds no `Co-Authored-By` or attribution
line, and stops if a file marked as personal in the repo's `AGENTS.md` (or
`CLAUDE.md`) shows up. Besides a plain commit it can do whatever git operation
you ask for in the request, such as `/commit amend`. It ends by listing each
commit's files with their most relevant changed lines.

It runs only when you invoke it. With the `push` parameter (`/commit push`) it
pushes the current branch after committing, without asking and never forced;
without it, it never pushes. It only touches the local git repository, plus the
remote when you pass `push`. With `all` (`/commit all`) it does the same in
every repo under `$PROJECTS_ROOT` with changes. Instructions:
[SKILL.md](SKILL.md).
