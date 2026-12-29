---
model: haiku
---

# readme-images

The screenshots of the README, taken from the repo's `demo/` with headless
Chrome. The demo holds its own mock data, so they need no real data or
services. Installing again retakes them.

## Look

If the repo has no `demo/`, say so and stop. List the features from the README
and the demo's own code and menus. Each feature the demo shows gets one screen:
its URL (a route, a query string or a page), the state that shows it best, and a
viewport size. Screens the README already embeds keep their image name and
folder. The rest go in `docs/`, named after the feature.

## Install

1. **Serve the demo:** a static build is opened with `file://`. A demo that
   needs a server or a build is built and served first, on a free local port,
   and stopped at the end.
2. **Shoot:**
   `node <addon folder>/shoot.mjs <out dir> <width>x<height> <name>=<url> ...`
   with one `name=url` per screen. It needs Google Chrome and Node.js; `CHROME`
   points to another browser binary.
3. **Embed** in the README the images it doesn't show yet, by relative path.

## Check

Read each new image. Every screen must fit the width and show the demo rows. A
large empty area (about a third of the image, in one flat color) at the side or
at the bottom is a defect: shoot that screen again with a narrower or shorter
viewport, or with a state that fills it, and check again. If one still looks
wrong, say what, and stop.

## Remove

Look for the screenshots the README embeds that come from the demo, and their
lines in the README. The demo stays.
