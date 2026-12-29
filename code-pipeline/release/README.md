# release

`/release` cuts a [Gitflow][gitflow] release. From a clean `develop` it creates
`release/<tag>`, promotes the changelog's Unreleased section into a dated
version, pushes the branch and opens its PR into `main`. After you merge it with
a merge commit, `/release` again tags `main`, publishes the GitHub Release and
merges `main` back into `develop`. `/release hotfix` creates `hotfix/<tag>` from
`main` for an urgent fix; commit it there and go on with `/release`.

It needs a repo set up with `/addon install gitflow` and `gh` signed in. Pass a
bump or version (`/release major`, `/release 2.0.0`) to override the automatic
guess. It never pushes to `main` or deletes branches. Instructions:
[SKILL.md](SKILL.md).

[gitflow]: https://nvie.com/posts/a-successful-git-branching-model/
