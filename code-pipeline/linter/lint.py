#!/usr/bin/env -S python3 -I
"""Formats a file with the standard formatter of its language and reports lint.

Usage: lint.py <file>..., lint.py --all (every tracked file of the repo in
the current directory, none in a fork), or as a PostToolUse hook (payload on
stdin). With --check first, nothing is rewritten: a file that needs formatting
is reported as a problem. lint.py --staged is for a pre-commit hook: it formats
the staged content and stages the result.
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
MINIFIED = re.compile(r"\.min\.(js|mjs|css)$")
# The header of a script that declares its own dependencies.
SCRIPT_BLOCK = re.compile(r"^# /// script$", re.MULTILINE)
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
    if declares_dependencies(path) and shutil.which("uv"):
        # Pyright runs in the environment that holds the script's packages
        installed = ["uv", "run", "--no-project", "--with-requirements", path]
        pyright, venv = [*installed, "--with", "pyright", "pyright"], []
    else:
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
        return (result.stdout or result.stderr).strip()
    return None


def declares_dependencies(path: str) -> bool:
    with open(path, encoding="utf-8") as f:
        return SCRIPT_BLOCK.search(f.read()) is not None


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
    # Minified files are built by others: nothing to fix by hand.
    if not os.path.isfile(path) or MINIFIED.search(path):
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
    paths = [os.path.join(top, name) for name in files]
    # A tracked file may be deleted in the working tree
    return [path for path in paths if os.path.lexists(path)]


def edited_file() -> list[str]:
    """The file of a hook's payload. Empty without a payload."""
    text = "" if sys.stdin.isatty() else sys.stdin.read()
    if not text.strip():
        return []
    payload = cast("dict[str, Any]", json.loads(text))
    tool_input = cast("dict[str, Any]", payload.get("tool_input") or {})
    return [str(tool_input.get("file_path", ""))]


def git_bytes(*arguments: str, text: bytes = b"") -> bytes:
    command = ["git", *arguments]
    return subprocess.run(
        command, input=text, stdout=subprocess.PIPE, check=True
    ).stdout


def staged_files() -> dict[str, str]:
    """The mode of each regular file of the commit. Links are left out."""
    changed = git_bytes("diff", "--cached", "-z", "--name-only", "--diff-filter=ACMR")
    names = set(filter(None, changed.split(b"\0")))
    found: dict[str, str] = {}
    for entry in filter(None, git_bytes("ls-files", "--stage", "-z").split(b"\0")):
        info, name = entry.split(b"\t", 1)
        if name in names and info.startswith(b"100"):
            found[os.fsdecode(name)] = info[:6].decode()
    return found


def read(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def restage(root: str, name: str, mode: str, before: bytes, after: bytes) -> None:
    """Stages the formatted content. The working file follows, unless it has
    changes that are not staged."""
    blob = git_bytes("hash-object", "-w", "--stdin", f"--path={name}", text=after)
    git_bytes("update-index", "--cacheinfo", f"{mode},{blob.decode().strip()},{name}")
    working = os.path.join(root, name)
    if os.path.isfile(working) and read(working) == before:
        with open(working, "wb") as handle:
            handle.write(after)


def lint_staged() -> list[str]:
    """Works on a copy of the staged content, so the rest is never touched."""
    global check_only
    root = os.fsdecode(git_bytes("rev-parse", "--show-toplevel")).strip()
    os.chdir(root)
    if is_fork(root):
        return []
    files = staged_files()
    if not files:
        return []
    where = ("rev-parse", "--path-format=absolute")
    git_dir = os.fsdecode(git_bytes(*where, "--git-dir")).strip()
    index = os.fsdecode(git_bytes(*where, "--git-path", "index")).strip()
    # A commit of only some paths uses an index of its own, and the real one
    # would keep the old content: nothing is rewritten there
    partial = os.path.basename(index).startswith("next-index-")
    check_only = check_only or partial
    with tempfile.TemporaryDirectory() as folder:
        copy = os.path.join(os.path.realpath(folder), "staged")
        git_bytes("checkout-index", "-a", f"--prefix={copy}/")
        for dependencies in ("node_modules", ".venv"):
            source = os.path.join(root, dependencies)
            target = os.path.join(copy, dependencies)
            if os.path.isdir(source) and not os.path.lexists(target):
                os.symlink(source, target)
        before = {name: read(os.path.join(copy, name)) for name in files}
        # The linter compares the copy with HEAD to tell which lines changed
        outside = dict(os.environ)
        index_copy = os.path.join(folder, "index")
        shutil.copyfile(index, index_copy)
        os.environ.update(
            GIT_DIR=git_dir, GIT_WORK_TREE=copy, GIT_INDEX_FILE=index_copy
        )
        os.chdir(copy)
        try:
            problems = lint_each(list(files))
        finally:
            os.environ.clear()
            os.environ.update(outside)
            os.chdir(root)
        for name, mode in files.items():
            after = read(os.path.join(copy, name))
            if after != before[name]:
                restage(root, name, mode, before[name], after)
                print(f"Formatted {name}")
    return problems


def lint_each(paths: list[str]) -> list[str]:
    found = ((path, lint(path)) for path in filter(None, paths))
    return [f"{path}:\n{message}" for path, message in found if message]


def main() -> int:
    global check_only
    paths: list[str] = sys.argv[1:]
    if paths[:1] == ["--check"]:
        check_only = True
        paths = paths[1:]
    problems: list[str] = []
    if paths == ["--staged"]:
        problems, paths = lint_staged(), []
    elif paths == ["--all"]:
        paths = tracked_files()
    elif not paths:
        paths = edited_file()
    else:
        # A wrong path must not pass as a clean file
        missing = [path for path in paths if not os.path.lexists(path)]
        problems += [f"{path}:\nThere is no such file." for path in missing]
    problems += lint_each(paths)
    if not problems:
        return 0
    print("\n".join(problems), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
