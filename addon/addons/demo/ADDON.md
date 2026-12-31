---
model: opus
---

# demo

A self-contained demo with mocked data, ready for GitHub Pages, which only
serves static files. It lives in `<project>/demo/`. The project is the repo
root or, in a repo that holds several projects, the subfolder the user names:
one demo per project.

The user does the deploy: never push, create branches or turn Pages on.

## Look

Read the project's `AGENTS.md`, README and manifests to learn its stack and what
a user sees. When `<project>/demo/` already exists, go to step 2.

## Install

1. **Create the demo.**
   - Reuse the project's own stack and front end, built to static files.
   - Replace every backend, API, database and external service with a mock
     adapter that reads local fixtures. Nothing in the demo calls the network.
   - Fixtures are realistic but invented: no real names, emails or secrets, and
     nothing copied from private data.
   - The demo is self-contained: its own dependencies, build and README live
     under `<project>/demo/`. The rest of the project does not import from it.
   - Use relative asset paths, so it works under any subpath on Pages.

2. **Prepare the deploy.** Pages serves one site per repo, so a single workflow
   publishes every demo of the repo.
   - Add `.github/workflows/demo.yml` if missing, and make sure it covers every
     `demo/` folder in the repo, this one included. It builds each demo and
     joins the outputs into one site, then publishes it with the official Pages
     actions (`upload-pages-artifact`, `deploy-pages`).
   - A repo with one demo at the root publishes it at `/`. With several, each
     goes at `/<project folder name>/`; if two projects share a name, use the
     path from the repo root. Add a root `index.html` that links to each.
   - It triggers on pushes to the default branch with `paths` listing every
     `<project>/demo/**` and the workflow file, so a push that changes nothing
     there deploys nothing, and on manual dispatch.
   - Pin every action to its latest major, read from its latest release
     (`gh api repos/<action>/releases/latest`), and check that its `action.yml`
     runs on Node 24 or is composite.
   - Do not call the Pages API.

## Check

Type check, lint, build and one headless screenshot. Do not drive a browser.
Tell the user the two steps left: set the Pages source to "GitHub Actions" in
the repo settings, and push. Give the final URL in full:
`https://<owner>.github.io/<repo>/`, plus `<project>/` when the repo has several
demos.

## Remove

Look for `<project>/demo/`, its part of `.github/workflows/demo.yml` (the whole
file when no other demo is left), the root `index.html` of the demos and the
links to the demo in the docs. Say that turning Pages off is the user's step.
