---
model: sonnet
---

# docs-images

The screenshots of the README and the other docs, taken from the running app
with headless Chrome. The app shows invented data only. Installing again
retakes them.

## Look

Learn from the README, the manifests and the code how the app runs, which
screens it has, and where its data comes from. If it has no interface that a
browser can open, say so and stop.

Each main feature gets one screen: its URL (a route, a query string or a page),
the state that shows it best, and a viewport size. Screens the docs already
embed keep their image name and folder. The rest go in `docs/`, named after the
feature.

## Install

1. **Prepare the data**, in a temporary folder outside the repo. Start from the
   app's own seeds, fixtures or mocks when it has them, and invent the rest: no
   real names, emails, amounts or secrets. Point the app to that data with its
   own settings: a temporary database, a local emulator or a local server that
   answers for its services. Never read `.env` files, and never connect to the
   real services or data. When the app can't run this way without a change in
   its code, stop and return the options.
2. **Run the app** the way the repo does, on a free local port. A static page
   that needs no server is opened with `file://`.
3. **Shoot:**
   `node <addon folder>/shoot.mjs <out dir> <width>x<height> <name>=<url> ...`
   with one `name=url` per screen. It needs Google Chrome and Node.js; `CHROME`
   points to another browser binary. Shoot into the temporary folder.
4. **Place the images** that pass the check in their folder, and embed by
   relative path the ones the docs don't show yet.
5. **Clean up:** stop what was started and delete the temporary folder.

## Check

Read each image before it enters the repo:

- It shows the feature with its invented data: no error, login, loading or empty
  screen, and nothing private.
- It fits the width. A large empty area (about a third of the image, in one flat
  color) at the side or at the bottom is a defect.

Shoot a screen that fails again, with another viewport or state. If it still
looks wrong, say what, and leave it out. At the end, `git status` shows only the
images and the docs that embed them.

## Remove

Look for the screenshots of the app that the docs embed, and their lines in the
docs. Images of another origin stay.
