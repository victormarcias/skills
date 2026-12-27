#!/usr/bin/env -S python3 -I
"""Formats a file with the standard formatter of its language and reports lint.

Usage: lint.py <file>..., lint.py --all (every tracked file of the repo in
the current directory, none in a fork), or as a PostToolUse hook (payload on
stdin). With --check first, nothing is rewritten: a file that needs formatting
is reported as a problem.
Python goes through Ruff (format, then check) and Pyright (strict). JS and TS go
through ESLint. Markdown goes through Prettier, which keeps the line breaks, and
changed lines that are too long are reported, except in forks. Other web and
data files go through Prettier. Bash and sh scripts go through ShellCheck, which
only reports. A project's own config wins over the defaults. Exits with 2 when
the linter finds problems or a tool is missing, so the agent fixes them.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from typing import Any, cast

HERE = os.path.dirname(os.path.realpath(__file__))
RUFF_DEFAULTS = os.path.join(HERE, "ruff.toml")
PYRIGHT_DEFAULTS = os.path.join(HERE, "pyrightconfig.json")
ESLINT_DEFAULTS = os.path.join(HERE, "eslint.config.mjs")
ESLINT = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}
PRETTIER = {
    ".json",
    ".css",
    ".scss",
    ".html",
    ".yml",
    ".yaml",
}
LINE_WIDTH = 80
# Folders a plugin writes: their files are left as installed.
VENDORED = re.compile(r"/(tools/linters|\.plugins)/")
MINIFIED = re.compile(r"\.min\.(js|mjs|css)$")
LINK_DEFINITION = re.compile(r"\[[^\]]+\]: \S+$")
# Zero width joiner and variation selectors.
ZERO_WIDTH = "\u200d\ufe0e\ufe0f"
# A project's Prettier config wins over these.
MARKDOWN_OPTIONS = (
    f"--print-width={LINE_WIDTH}",
    "--embedded-language-formatting=off",
    "--prose-wrap=preserve",
    "--config-precedence=prefer-file",
)
RUFF_FILES = ("ruff.toml", ".ruff.toml")
PYRIGHT_FILES = ("pyrightconfig.json",)
ESLINT_FILES = (
    "eslint.config.js",
    "eslint.config.mjs",
    "eslint.config.cjs",
    "eslint.config.ts",
    "eslint.config.mts",
    "eslint.config.cts",
)
PRETTIER_FILES = (
    ".prettierrc",
    ".prettierrc.json",
    ".prettierrc.yml",
    ".prettierrc.yaml",
    ".prettierrc.js",
    ".prettierrc.cjs",
    ".prettierrc.mjs",
    "prettier.config.js",
    "prettier.config.cjs",
    "prettier.config.mjs",
)


def find_up(
    path: str,
    names: tuple[str, ...],
    pyproject_key: str | None = None,
    package_key: str | None = None,
) -> str | None:
    """Closest folder above the file that holds one of the names or keys."""
    folder = os.path.dirname(os.path.abspath(path))
    while True:
        if any(os.path.isfile(os.path.join(folder, n)) for n in names):
            return folder
        for file, key in (
            ("pyproject.toml", pyproject_key),
            ("package.json", package_key),
        ):
            full = os.path.join(folder, file)
            if key and os.path.isfile(full):
                with open(full, encoding="utf-8") as handle:
                    if key in handle.read():
                        return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def runner(tool: str) -> list[str] | None:
    if shutil.which(tool):
        return [tool]
    if tool == "ruff" and shutil.which("uvx"):
        return ["uvx", "ruff"]
    if tool == "pyright" and shutil.which("uvx"):
        return ["uvx", "pyright"]
    if tool == "prettier":
        local = os.path.join(HERE, "node_modules", ".bin", "prettier")
        if os.path.isfile(local):
            return [local]
        if shutil.which("npx"):
            return ["npx", "--yes", "prettier"]
    return None


check_only = False


def run(
    command: list[str],
    cwd: str | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        cwd=cwd,
        env={**os.environ, **(env or {})},
    )


def lint_python(path: str) -> str | None:
    ruff = runner("ruff")
    if not ruff:
        return "Ruff is missing: install it with `brew install ruff`."
    config = []
    if not find_up(path, RUFF_FILES, "[tool.ruff"):
        config = ["--config", RUFF_DEFAULTS]
    problems: list[str] = []
    if check_only:
        unformatted = run(ruff + ["format", "--check", *config, path])
        if unformatted.returncode:
            problems.append(f"{path} needs formatting.")
    else:
        run(ruff + ["format", *config, path])
    check = run(ruff + ["check", *config, "--output-format=concise", path])
    if check.returncode:
        problems.append(check.stdout.strip())
    types = run_pyright(path)
    if types:
        problems.append(types)
    return "\n".join(problems) or None


def run_pyright(path: str) -> str | None:
    pyright = runner("pyright")
    if not pyright:
        return "Pyright is missing: install it with `brew install pyright`."
    venv = project_python(path)
    if find_up(path, PYRIGHT_FILES, "[tool.pyright"):
        result = run(pyright + [*venv, path])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            config = os.path.join(tmp, "pyrightconfig.json")
            with open(config, "w", encoding="utf-8") as f:
                f.write(pyright_defaults(path))
            result = run(pyright + ["--project", config, *venv, path])
    if result.returncode:
        return result.stdout.strip()
    return None


def project_python(path: str) -> list[str]:
    """The --pythonpath of the nearest .venv above the file, so Pyright sees
    the packages it installs; empty when there is none."""
    folder = os.path.dirname(os.path.realpath(path))
    while True:
        interpreter = os.path.join(folder, ".venv", "bin", "python")
        if os.path.exists(interpreter):
            return ["--pythonpath", interpreter]
        parent = os.path.dirname(folder)
        if parent == folder:
            return []
        folder = parent


def pyright_defaults(path: str) -> str:
    """The default Pyright config, with the file's folder on the import path,
    so sibling modules resolve."""
    with open(PYRIGHT_DEFAULTS, encoding="utf-8") as f:
        config = json.load(f)
    config["extraPaths"] = [os.path.dirname(os.path.realpath(path))]
    return json.dumps(config)


def lint_prettier(path: str, options: tuple[str, ...] = ()) -> str | None:
    prettier = runner("prettier")
    if not prettier:
        return "Prettier is missing: install Node, then `npm i -g prettier`."
    mode = "--check" if check_only else "--write"
    result = run(prettier + [mode, *options, path])
    if result.returncode:
        return (result.stderr or result.stdout).strip()
    return None


def is_fork(folder: str) -> bool:
    return "upstream" in run(["git", "remote"], cwd=folder).stdout.split()


def width(line: str) -> int:
    """Columns a line takes: wide characters and emoji take two."""
    total = 0
    for char in line:
        if unicodedata.combining(char) or char in ZERO_WIDTH:
            continue
        total += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return total


def changed_lines(path: str) -> set[int] | None:
    """Line numbers changed against HEAD, or None when every line is new."""
    folder, name = os.path.split(os.path.abspath(path))
    if run(["git", "ls-files", "--error-unmatch", name], cwd=folder).returncode:
        return None
    diff = run(["git", "diff", "-U0", "HEAD", "--", name], cwd=folder).stdout
    lines: set[int] = set()
    for start, count in re.findall(r"^@@ .*\+(\d+)(?:,(\d+))? @@", diff, re.M):
        lines.update(range(int(start), int(start) + int(count or 1)))
    return lines


def long_lines(path: str) -> str | None:
    """Changed lines the formatter cannot wrap, such as code blocks."""
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    first = 0
    if lines[:1] == ["---"] and "---" in lines[1:]:
        first = lines.index("---", 1) + 1
    changed = changed_lines(path)
    found: list[str] = []
    for number, line in enumerate(lines[first:], start=first + 1):
        if changed is not None and number not in changed:
            continue
        text = line.strip()
        if text.startswith("|") or " " not in text or width(line) <= LINE_WIDTH:
            continue
        # Prettier keeps a link definition on one line.
        if LINK_DEFINITION.match(text):
            continue
        found.append(f"  line {number} ({width(line)} cols)")
    if not found:
        return None
    return f"Changed lines over {LINE_WIDTH} columns:\n" + "\n".join(found)


def lint_markdown(path: str) -> str | None:
    """Formats keeping line breaks, reports long changed lines. Skips forks."""
    if is_fork(os.path.dirname(os.path.abspath(path))):
        return None
    formatted = lint_prettier(path, MARKDOWN_OPTIONS)
    return "\n".join(filter(None, (formatted, long_lines(path)))) or None


def lint_eslint(path: str) -> str | None:
    path = os.path.abspath(path)
    problems: list[str] = []
    env: dict[str, str] = {}
    command: list[str] = []
    project = find_up(path, ESLINT_FILES)
    if project:
        cwd = project
        modules = find_up(path, ("node_modules/.bin/eslint",))
        if not modules:
            return "The project's ESLint is not installed: run `npm install`."
    else:
        cwd = os.path.dirname(path)
        modules = HERE
        command = ["--config", ESLINT_DEFAULTS, "--max-warnings=0"]
        if not os.path.isdir(os.path.join(HERE, "node_modules")):
            return f"ESLint is missing: run `npm ci --prefix {HERE}`."
        if find_up(path, PRETTIER_FILES, package_key='"prettier"'):
            env["LINT_NO_STYLE"] = "1"
            formatted = lint_prettier(path)
            if formatted:
                problems.append(formatted)
        if find_up(path, ("appsscript.json",)):
            env["LINT_APPS_SCRIPT"] = "1"
    binary = os.path.join(modules, "node_modules", ".bin", "eslint")
    fix = [] if check_only else ["--fix"]
    result = run([binary, *command, *fix, "--no-warn-ignored", path], cwd=cwd, env=env)
    if result.returncode:
        problems.append((result.stdout or result.stderr).strip())
    return "\n".join(problems) or None


def is_shell(path: str) -> bool:
    """Bash or sh, by extension or, without one, by shebang. Not zsh."""
    ext = os.path.splitext(path)[1]
    if ext:
        return ext in (".sh", ".bash")
    with open(path, "rb") as handle:
        words = handle.readline(100).split()
    if not words or not words[0].startswith(b"#!"):
        return False
    return words[-1].rsplit(b"/", 1)[-1].lstrip(b"#!") in (b"bash", b"sh")


def lint_shell(path: str) -> str | None:
    shellcheck = runner("shellcheck")
    if not shellcheck:
        return "ShellCheck is missing: install it with `brew install shellcheck`."
    follow = ["--external-sources", "--source-path=SCRIPTDIR"]
    result = run(shellcheck + [*follow, "--format=gcc", path])
    if result.returncode:
        return (result.stdout or result.stderr).strip()
    return None


def lint(path: str) -> str | None:
    # Minified and installed files are built by others: nothing to fix by hand.
    if not os.path.isfile(path) or MINIFIED.search(path):
        return None
    if VENDORED.search(os.path.abspath(path)):
        return None
    ext = os.path.splitext(path)[1]
    if ext in (".py", ".pyi"):
        return lint_python(path)
    if ext in ESLINT:
        return lint_eslint(path)
    if is_shell(path):
        return lint_shell(path)
    if ext == ".md":
        return lint_markdown(path)
    if ext in PRETTIER:
        return lint_prettier(path)
    return None


def tracked_files() -> list[str]:
    if is_fork(os.getcwd()):
        return []
    top = run(["git", "rev-parse", "--show-toplevel"]).stdout.strip()
    files = run(["git", "-C", top, "ls-files"]).stdout.splitlines()
    return [os.path.join(top, name) for name in files]


def main() -> int:
    global check_only
    paths: list[str] = sys.argv[1:]
    if paths[:1] == ["--check"]:
        check_only = True
        paths = paths[1:]
    if paths == ["--all"]:
        paths = tracked_files()
    elif not paths:
        payload = cast("dict[str, Any]", json.load(sys.stdin))
        tool_input = cast("dict[str, Any]", payload.get("tool_input") or {})
        paths = [str(tool_input.get("file_path", ""))]
    problems: list[str] = []
    for path in filter(None, paths):
        message = lint(path)
        if message:
            problems.append(f"{path}:\n{message}")
    if not problems:
        return 0
    print("\n".join(problems), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
