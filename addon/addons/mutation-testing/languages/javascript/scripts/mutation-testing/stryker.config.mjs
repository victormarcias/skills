// What Stryker mutates, how it runs the tests and where it writes.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const OWN = "scripts/mutation-testing";
const RUNNERS = ["vitest", "jest", "mocha"];
const SOURCE = /\.([cm]?[jt]sx?|vue|svelte)$/;
// Tests, settings, type declarations and hidden files.
const SKIPPED
  = /(^|\/)(tests?|__tests__|__mocks__|node_modules)\/|\.(test|spec)\./;
const SETTINGS = /\.config\.|\.d\.[cm]?ts$|(^|\/)\./;

function read(path) {
  return existsSync(path) ? JSON.parse(readFileSync(path, "utf8")) : {};
}

const manifest = read("package.json");
const dependencies = {
  ...manifest.dependencies,
  ...manifest.devDependencies,
};
const testRunner = RUNNERS.find((name) => dependencies[name]) ?? "command";

// The scripts of the addons are not code of the project.
const spaces = Object.values(read("addons.json"));
const addons = spaces.flatMap((space) => Object.keys(space?.addons ?? {}));
const skipped = [OWN, ...addons.map((name) => `scripts/${name}`)];

const listed = execFileSync(
  "git",
  ["ls-files", "-z", "--cached", "--others", "--exclude-standard"],
  { encoding: "utf8", maxBuffer: 1 << 28 },
);
const mutate = listed
  .split("\0")
  .filter(
    (name) =>
      SOURCE.test(name)
      && !SKIPPED.test(name)
      && !SETTINGS.test(name)
      && !skipped.some((folder) => name.startsWith(`${folder}/`))
      && existsSync(name),
  )
  // Stryker reads each entry as a pattern.
  .map((name) => name.replace(/[*?[\]{}()!+@|]/g, "\\$&"));

export default {
  testRunner,
  ...(testRunner === "command" && { commandRunner: { command: "npm test" } }),
  mutate,
  appendPlugins: [`./${OWN}/progress-reporter.config.mjs`],
  reporters: ["clear-text", "json", "progress-file"],
  jsonReporter: { fileName: `${OWN}/report-javascript.json` },
  tempDirName: `${OWN}/.tmp/stryker`,
  cleanTempDir: "always",
  ignorePatterns: [".venv", "venv", "mutants"],
};
