# add

`/linters:add` installs one standard linter and formatter per language in the
current repo, under `tools/linters/`, with an agent hook and Git hooks. Run it
again to update: untouched files are replaced, and changed ones are shown and
asked about.

It writes `tools/linters/`, `.plugins/linters.json`, `.claude/settings.json`,
the local `core.hooksPath` and, with approval, `.gitignore`, existing Git hooks
and the code it fixes. It downloads the JS tools with npm. It never commits.
