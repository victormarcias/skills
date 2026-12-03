# scaffolding

![A flat project before /scaffolding and its folder tree after](example.svg)

`/scaffolding` orders the folders of the project you are in around `source`,
`scripts`, `assets`, `docs`, `public`, `config` and `tests`. The framework's
own conventions take priority, frequent scripts stay at the root, and folders
that mix modules are split. Images only the documentation shows go in `docs/`,
and those the code or build uses go in `assets/`.

It shows a move plan and waits for approval, then moves files, updates the
paths that point to them and runs the project's checks. Nothing is
committed. Instructions: [SKILL.md](SKILL.md).
