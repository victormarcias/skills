# remove

`/linters:remove` takes out what `/linters:add` installed, following
`.plugins/linters.json`: `tools/linters/`, the manifest, the agent hook in
`.claude/settings.json`, the local `core.hooksPath` and calls left in other Git
hooks. It asks about each file changed since the install.

Without a manifest, it lists what it found and asks first. It never commits.
