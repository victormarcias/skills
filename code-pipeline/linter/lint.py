#!/usr/bin/env -S python3 -I
"""Formats a file with the standard formatter of its language and reports lint.

Usage: lint.py <file>..., lint.py --all (every tracked file of the repo in
the current directory, none in a fork), or as a PostToolUse hook (payload on
stdin). With --check first, nothing is rewritten: a file that needs formatting
is reported as a problem.
Python goes through Ruff (format, then check) and Pyright (strict). JS and TS
go through ESLint. Other web and data files go through Prettier. Bash and sh
scripts go through ShellCheck, which only reports. A project's own config
wins over the defaults. Exits with 2 when the linter finds problems or a tool
is missing, so the agent fixes them.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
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
    if tool == "prettier" and shutil.which("npx"):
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
    config: list[str] = []
    if not find_up(path, PYRIGHT_FILES, "[tool.pyright"):
        config = ["--project", PYRIGHT_DEFAULTS]
    result = run(pyright + [*config, path])
    if result.returncode:
        return result.stdout.strip()
    return None


def lint_prettier(path: str) -> str | None:
    prettier = runner("prettier")
    if not prettier:
        return "Prettier is missing: install Node, then `npm i -g prettier`."
    result = run(prettier + ["--check" if check_only else "--write", path])
    if result.returncode:
        return (result.stderr or result.stdout).strip()
    return None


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
    if not os.path.isfile(path):
        return None
    ext = os.path.splitext(path)[1]
    if ext in (".py", ".pyi"):
        return lint_python(path)
    if ext in ESLINT:
        return lint_eslint(path)
    if is_shell(path):
        return lint_shell(path)
    if ext in PRETTIER:
        return lint_prettier(path)
    return None


def tracked_files() -> list[str]:
    remotes = run(["git", "remote"]).stdout.split()
    if "upstream" in remotes:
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
