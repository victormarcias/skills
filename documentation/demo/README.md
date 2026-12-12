# demo

`/demo [folder]` adds a self-contained demo to the current repo, or to one
of its subfolders when the repo holds several projects: the repo's own
stack, built to static files, with every backend replaced by a mock adapter
over invented fixtures. If `demo/` already exists, it prepares the deploy
instead.

It writes `<project>/demo/` and one `.github/workflows/demo.yml` that
publishes every demo of the repo, each under its own path. It never commits,
pushes or enables Pages: you set the Pages source to GitHub Actions and
push.
