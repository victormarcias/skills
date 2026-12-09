---
name: demo-screenshots
description: "Take screenshots of the repo's demo/ with headless Chrome and save them where the docs show them. Use when the user runs /demo-screenshots or asks to retake the README screenshots after a UI change."
model: haiku
metadata:
  author: Victor Marcias
---

# Demo screenshots

Works on the repo in the current directory. The demo already holds its
own mock data, so the screenshots never need real data or services.

1. **Find the screens:** list the repo's features from the README and
   the demo's own code and menus. Each feature the demo shows gets one
   screen: its URL (a route, a query string or a page), the state that
   shows it best, and a viewport size. Screens the README already embeds
   keep their image name and folder. The rest go in `docs/`, named after
   the feature.
2. **Serve the demo:** a static build is opened with `file://`. A demo
   that needs a server or a build is built and served first, on a free
   local port, and stopped at the end.
3. **Shoot:** run
   `node <skill dir>/shoot.mjs <out dir> <width>x<height> <name>=<url> ...`
   with one `name=url` per screen. It needs Google Chrome and Node.js;
   `CHROME` points to another browser binary.
4. **Check:** read each new image. Every screen must fit the width and
   show the demo rows. A large empty area (about a third of the image, in
   one flat color) at the side or at the bottom is a defect: shoot that
   screen again with a narrower or shorter viewport, or with a state that
   fills it, and check again. If one still looks wrong, say what, and
   stop.
5. Leave the changes uncommitted.
