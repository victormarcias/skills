# remove

`/linters:remove` takes out what `/linters:add` installed, following
`.plugins/linters.json`. Files changed since the install are kept unless you
approve removing them.

Without a manifest, it lists what it found and asks first. It never commits.
