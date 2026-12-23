---
name: demo
description: "Create a self-contained demo with mocked data inside the current repo if it has none, or prepare the existing demo for GitHub Pages when it does. Use when the user runs /demo or asks to add or publish a demo of a repo."
model: opus
metadata:
  author: Victor Marcias
---

# Demo

`/demo [folder]` works on the repo in the current directory. Without a
folder, the project is the repo root. With one, it is that subfolder: a
repo that holds several projects gets one demo per project. The demo
lives in `<project>/demo/` and runs on GitHub Pages, which only serves
static files.

Never commit, push, create branches or turn Pages on: the user does the
deploy. Leave every change in the working tree.

## 1. Look first

Read the project's `AGENTS.md`, README and manifests to learn its stack
and what a user sees. Check whether `<project>/demo/` already exists. If
it does, go to step 3. If not, go to step 2.

## 2. Create the demo

- Reuse the project's own stack and front end, built to static files.
- Replace every backend, API, database and external service with a mock
  adapter that reads local fixtures. Nothing in the demo calls the network.
- Fixtures are realistic but invented: no real names, emails or secrets,
  and nothing copied from private data.
- The demo is self-contained: its own dependencies, build and README live
  under `<project>/demo/`. The rest of the project does not import from it.
- Use relative asset paths, so it works under any subpath on Pages.
- Check with type check, lint, build and one headless screenshot. Do not
  drive a browser.

## 3. Prepare the deploy

Pages serves one site per repo, so a single workflow publishes every demo
of the repo.

- Add `.github/workflows/demo.yml` if missing, and make sure it covers
  every `demo/` folder in the repo, this one included. It builds each demo
  and joins the outputs into one site, then publishes it with the official
  Pages actions (`upload-pages-artifact`, `deploy-pages`).
- A repo with one demo at the root publishes it at `/`. With several, each
  goes at `/<project folder name>/`; if two projects share a name, use the
  path from the repo root. Add a root `index.html` that links to each.
- It triggers on pushes to the default branch with `paths` listing every
  `<project>/demo/**` and the workflow file, so a push that changes
  nothing there deploys nothing, and on manual dispatch.
- Pin every action to its latest major, read from its latest release
  (`gh api repos/<action>/releases/latest`), and check that its
  `action.yml` runs on Node 24 or is composite.
- Do not call the Pages API and do not push.
- Tell the user the two steps left: set Pages source to "GitHub Actions"
  in the repo settings, and push. Give the final URL in full:
  `https://<owner>.github.io/<repo>/`, plus `<project>/` when the repo has
  several demos.
