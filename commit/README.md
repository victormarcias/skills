# commit

`/commit` commits the current changes on the branch you already have checked
out, with one short message per task under your own git author. It splits the
work into one commit per task, judging by what was done in the session, stages
only the files that belong to each, adds no `Co-Authored-By` or attribution
line, and stops if a file marked as personal in the repo's `AGENTS.md` (or
`CLAUDE.md`) shows up. Besides a plain commit it can do whatever git operation
you ask for in the request, such as `/commit amend`.

It runs only when you invoke it, so you read the diff first. With the `push`
parameter (`/commit push`) it shows the commit messages and asks before pushing
the current branch, never forced; without it, it never pushes. It only touches
the local git repository, plus the remote after you confirm the push.
Instructions: [SKILL.md](SKILL.md).
