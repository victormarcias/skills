---
name: release
description: "Cut a new Gitflow release or hotfix of the current repo. Creates the release branch from develop (or, with hotfix, a hotfix branch from main), promotes the CHANGELOG's Unreleased section (English and Spanish) and opens a \"Release <tag>\" PR into main. Run again after the PR is merged: tags main, publishes the GitHub Release and merges main back into develop."
model: opus
metadata:
  author: Victor Marcias
---

# Release

Runs only when the user invokes `/release`. It follows Gitflow: `main` only
changes through the pull request of a `release/<tag>` or `hotfix/<tag>` branch,
and what reaches `main` goes back to `develop`. The user merges that pull
request, so the same command runs more than once and works out what is next:

- **Prepare:** creates `release/<tag>` from `develop`, promotes the changelog on
  it, pushes it and opens its PR into `main`.
- **Start a hotfix** (`/release hotfix`): creates `hotfix/<tag>` from `main` and
  leaves it checked out for the user to commit the fix. `/release` then prepares
  it like a release.
- **Publish**, after the user merged the PR: tags `main`, publishes the GitHub
  Release and merges `main` into `develop`.

It never pushes to `main`, forces, deletes a branch or merges anything but
`main` into `develop`.

Follows the [Keep a Changelog](https://keepachangelog.com/) format already
used in `CHANGELOG.md` / `CHANGELOG.es.md`: categories `Added`, `Changed`,
`Deprecated`, `Removed`, `Fixed`, `Security` (and their Spanish names,
already present in the file), under a running `## [Unreleased]` section
that gets promoted at release time. If a repo has no changelog yet, create
both files in this format on first use.

## Which step

Check these in order:

1. There must be a `github.com` remote, `gh auth status` must succeed and
   `git status --short` must be clean. Otherwise stop and say so.
2. `git fetch origin --tags`. Without `origin/develop`, stop: the repo is not
   set up for Gitflow, which `/addon install gitflow` does.
3. Read the first `## [x.y.z]` heading of `CHANGELOG.md` on `origin/main`
   (`git show origin/main:CHANGELOG.md`). If that version has no tag, or its
   tag is not in `origin/develop`
   (`git merge-base --is-ancestor <tag>^{commit} origin/develop`), its PR was
   merged: **Publish**, from the first step that is missing. If only the merge
   into `develop` was missing, do it and keep checking this list.
4. If `gh pr list --base main --json headRefName,url` shows an open
   `release/*` or `hotfix/*` PR, give its link and stop: the user merges it
   first. The exception is `/release hotfix` with only a `release/*` open: a
   hotfix does not wait for it.
5. `/release hotfix`: **Start a hotfix**.
6. On a `release/*` or `hotfix/*` branch: **Prepare**, from step 3.
7. On `develop`: **Prepare**, from step 1. On any other branch, stop and say
   so.

## Start a hotfix

1. The version is the last tag with the patch bumped. Without a tag, stop:
   nothing was released yet.
2. `git switch --no-track -c hotfix/<tag> origin/main`.
3. **Report**: the branch, and that the user commits the fix there, with its
   line under `## [Unreleased]` in the changelog, and runs `/release` again.

## Prepare

1. **Bring `develop` up to date:** `git merge --ff-only origin/develop`. If
   `develop` has commits that are not on GitHub, stop and say so. If
   `git log --oneline <last-tag>..develop` is empty, there is nothing to
   release: say so and stop. If `origin/main` has commits that `develop` lacks
   (`git log develop..origin/main`), other than merge commits with no changes
   of their own, stop and say so.

2. **Decide the version** and create the branch from `develop`:
   `git switch -c release/<tag>`. The last tag is
   `git describe --tags --abbrev=0 origin/main`. Match its exact style (prefix,
   digit count). If there is none, this is the first release: start at `0.1.0`.
   A version or bump the user gave (`/release minor`, `/release 2.0.0`) wins.
   Otherwise it depends on which categories of Unreleased have content:
   - While the major version is still `0` (pre-1.0, unstable API): any
     `Added` → bump the minor version; `Fixed`/`Changed`/`Security` only →
     bump the patch version. `Removed`/breaking content does **not** force
     a major bump before `1.0.0`.
   - Once the major version is `1` or higher: `Removed` with a breaking
     change → major; `Added` → minor; everything else → patch.
     When more than one applies, use the highest bump it implies.

3. **Read the changelog's `## [Unreleased]` section** in `CHANGELOG.md`
   (and the mirrored one in `CHANGELOG.es.md`). It was written as the work
   happened, so don't regenerate it from `git log`. Only if it is empty or the
   files don't exist yet, build it from `git log <last-tag>..HEAD --oneline`,
   grouped into the same categories, each entry a bold lead-in label plus a
   short sentence, matching the house style already in the file. On a hotfix
   branch, the version is the one in its name, and with no commits since
   `origin/main` there is nothing to release: say so and stop. If the heading
   of this version already exists, a previous run promoted it: go to step 7.

4. **Promote the section:** rename `## [Unreleased]` to
   `## [<tag>] - <YYYY-MM-DD>`, keep its categories and bullets as they are,
   and add a fresh, empty `## [Unreleased]` above it. Do the same, mirrored,
   in `CHANGELOG.es.md`.

5. **Update the compare-link footer** at the bottom of both files:
   `[Unreleased]: <repo-url>/compare/<tag>...HEAD` and
   `[<tag>]: <repo-url>/compare/<previous-tag>...<tag>` (or
   `<repo-url>/releases/tag/<tag>` when there is no previous tag).

6. **Commit the changelog files** on the branch, one short message
   (`Updates CHANGELOG for <tag>.`), following the `commit` skill's
   conventions.

7. **Push the branch and open the PR.** Invoking `/release` is the permission:
   `git push -u origin <branch>`. Write the description to a temp file and run
   `gh pr create --base main --head <branch> --title "🤖 Release <tag>"
--body-file <file>`. The description has no agent attribution
   ("Generated with…") line and contains:
   - `## Highlights`: a short summary, not a copy of the changelog section:
     one bullet per notable change, bold lead-in label like the changelog,
     each starting with a fitting emoji (✨ added, 🔧 changed, 🗑️ removed,
     🐛 fixed, 🔒 security), skipping minor items.
   - A closing block:

     ```markdown
     **Full changelog:** [CHANGELOG.md](<repo-url>/blob/<branch>/CHANGELOG.md) ·
     [Español](<repo-url>/blob/<branch>/CHANGELOG.es.md)

     **Compare:** <repo-url>/compare/<previous-tag>...<branch>
     ```

   - A last line: merge with "Create a merge commit".

8. **Report**, in the chat's language and nothing else: the new tag, the
   previous tag (or "first release"), the bump level chosen and why, and the
   PR link. Tell the user to merge it with a merge commit and run `/release`
   again.

## Publish

1. **Tag `main`** without checking it out: `git tag -a <tag> origin/main -m
"<tag>"`, then `git push origin <tag>`, where `<tag>` is the version found
   in "Which step".

2. **Publish the GitHub Release** with the same `## Highlights` summary as
   the PR (`gh pr list --base main --head <branch> --state merged --limit 1
--json body,mergeCommit`), closing with the full-changelog and compare
   links, pointing at `main` and at the tag. Write it to a temp file and run
   `gh release create <tag> --title "<tag>" --notes-file <file>`.

3. **Merge `main` back into `develop`:** `git switch develop`,
   `git merge --ff-only origin/develop`, then
   `git merge --no-ff origin/main -m "Merges <tag> into develop."`.
   - If only the changelog files conflict, keep both sides: the Unreleased
     entries of `develop` on top, then the released versions in order, without
     repeating in Unreleased an entry that was released. Then commit.
   - If anything else conflicts, `git merge --abort`, say which files, and
     stop.

   Then `git push origin develop`. If `develop` had commits that were not on
   GitHub, don't push: say so.

4. **Report**: the tag, the release URL `gh` returns and that `develop` is up
   to date. If the PR was not merged with a merge commit (its `mergeCommit` has
   a single parent), say it. If a `release/*` PR is still open after a hotfix,
   say that its branch lacks the hotfix until the user merges `main` into it.
