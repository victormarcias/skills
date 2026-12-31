// Takes screenshots of a running app or a static page with headless Chrome:
//   node shoot.mjs <out dir> <width>x<height> <name>=<url> [<name>=<url>...]
// Set CHROME to the browser binary when it is not the macOS default.
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = process.env.CHROME
  ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = 9333;
const [out, size, ...screens] = process.argv.slice(2);
const [width, height] = size.split("x").map(Number);
const profile = mkdtempSync(join(tmpdir(), "docs-images-"));
mkdirSync(out, { recursive: true });

const chrome = spawn(CHROME, [
  "--headless=new",
  "--hide-scrollbars",
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${profile}`,
  "about:blank",
], { stdio: "ignore" });
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
// Chrome keeps writing to its profile until it exits, so wait before removing
const done = async () => {
  const closed = new Promise((resolve) => chrome.once("exit", resolve));
  chrome.kill();
  await closed;
  rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
};

let page;
for (let i = 0; i < 50 && !page; i++) {
  await sleep(200);
  try {
    const list = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
    page = list.find((target) => target.type === "page");
  } catch {
    // Chrome is not listening yet
  }
}
if (!page) {
  await done();
  throw new Error("Chrome did not start");
}

const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve) => socket.addEventListener("open", resolve));
let id = 0;
const waiting = {};
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (waiting[message.id]) waiting[message.id](message.result);
});
const send = (method, params = {}) => new Promise((resolve) => {
  waiting[++id] = resolve;
  socket.send(JSON.stringify({ id, method, params }));
});

// The viewport is emulated: the window alone can't go that narrow
await send("Emulation.setDeviceMetricsOverride", {
  width,
  height,
  deviceScaleFactor: 2,
  mobile: width < 600,
});

for (const screen of screens) {
  const split = screen.indexOf("=");
  const [name, url] = [screen.slice(0, split), screen.slice(split + 1)];
  await send("Page.navigate", { url });
  // Lets the entry animations finish
  await sleep(2500);
  const shot = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(out, `${name}.png`), Buffer.from(shot.data, "base64"));
  console.log(join(out, `${name}.png`));
}

socket.close();
await done();
