---
model: haiku
---

# sponsor

The Sponsor button of GitHub, with GitHub Sponsors and Cafecito, from the
`FUNDING.yml` next to this file.

## Look

Run from the repo's root. Stop if it is not a git repo, has no GitHub remote,
or is a fork (`gh repo view --json isFork`).

## Install

Copy `FUNDING.yml` to `.github/FUNDING.yml`. If that file exists and is
identical, change nothing. If it differs, show a short diff and ask before
overwriting.

## Check

The copy is identical to the original. The button shows up once the file is
pushed to the default branch, with "Sponsorships" on in the features of the
repo's settings. Report in one line whether the file was added, updated or
already in place.

## Remove

Look for `.github/FUNDING.yml`.
