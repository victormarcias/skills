#!/usr/bin/env python3
"""The checks of the unit tests, for the Git hooks and by hand.

Usage: check.py commit      lints the staged test files
       check.py push        tests and coverage of the commits of a pre-push
       check.py coverage    tests and coverage of the working tree
       check.py floor       stores the coverage of each runner as its minimum,
                            for the runners that have none
"""

from __future__ import annotations

import ast
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional, cast

HERE = Path("scripts") / "unit-testing"
FLOOR = HERE / "coverage-floor.json"
NO_TESTS = 5
SKIPPED_FOLDERS = {"node_modules", "venv", "__pycache__"}
JS_TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
PYTHON_TEST = re.compile(r"(^|/)(test[^/]*|[^/]*_test)\.py$")
PYTEST_FILES = {"pytest.ini", ".pytest.ini", "conftest.py"}
PYTEST_SETTINGS = ("pyproject.toml", "setup.cfg", "tox.ini", "Pipfile")
# A runner and its percentage of covered code, or None when it has no tests.
Coverage = dict[str, Optional[float]]


class Failure(Exception):
    """Why the commit or the push is blocked."""


def git(*args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        env={**os.environ, **(env or {})},
    )
    if result.returncode:
        raise Failure(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> int:
    sys.stdout.flush()
    return subprocess.run(
        command, cwd=cwd, env={**os.environ, **(env or {})}
    ).returncode


def leave_the_repo() -> None:
    """Git commands run by the tests must not reach this repo."""
    for name in git("rev-parse", "--local-env-vars").split():
        os.environ.pop(name, None)


# Copies of the repo


@contextmanager
def workspace(root: Path) -> Generator[Path]:
    """A temporary folder inside the repo, so that its dependencies resolve."""
    cache = root / HERE / ".cache"
    cache.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=cache))
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        if not any(cache.iterdir()):
            cache.rmdir()


def checkout(target: Path, index: Path | None = None) -> None:
    env = {"GIT_INDEX_FILE": str(index)} if index else {}
    git("checkout-index", "-a", f"--prefix={target}/", env=env)


def copy_working_tree(root: Path, target: Path) -> None:
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    target.mkdir()
    for name in filter(None, listed.split("\0")):
        source = root / name
        if source.is_file() and not source.is_symlink():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target / name)


# Detection


def files_of(folder: Path) -> list[str]:
    found: list[str] = []
    for current, folders, files in os.walk(folder):
        folders[:] = [
            name
            for name in folders
            if name not in SKIPPED_FOLDERS
            and not name.startswith(".")
            and Path(current, name) != folder / HERE
        ]
        here = Path(current).relative_to(folder)
        found.extend((here / name).as_posix() for name in files)
    return sorted(found)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def parse(path: Path) -> ast.Module:
    try:
        return ast.parse(path.read_bytes())
    except (SyntaxError, ValueError):
        # The runner and the linter report it.
        return ast.Module(body=[], type_ignores=[])


def imports(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            found.add((node.module or "").split(".")[0])
    return found


def has_test_case(tree: ast.Module) -> bool:
    if "unittest" not in imports(tree):
        return False
    bases = (
        base
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        for base in node.bases
    )
    return any(name_of(base).endswith("TestCase") for base in bases)


def name_of(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def uses_vitest(folder: Path) -> bool:
    manifest = folder / "package.json"
    if not manifest.is_file():
        return False
    try:
        data = cast("dict[str, Any]", json.loads(read(manifest)))
    except ValueError as error:
        raise Failure(f"package.json is not valid: {error}") from error
    return any(
        "vitest" in data.get(key, {}) for key in ("dependencies", "devDependencies")
    )


def uses_pytest(folder: Path, files: list[str]) -> bool:
    for name in files:
        base = name.rsplit("/", 1)[-1]
        if base in PYTEST_FILES:
            return True
        settings = base in PYTEST_SETTINGS or (
            base.startswith("requirements") and base.endswith(".txt")
        )
        if settings and re.search(r"\bpytest\b", read(folder / name)):
            return True
        if PYTHON_TEST.search(name):
            tree = parse(folder / name)
            functions = (ast.FunctionDef, ast.AsyncFunctionDef)
            # Only pytest runs the test functions outside a class.
            loose = any(
                isinstance(node, functions) and node.name.startswith("test_")
                for node in tree.body
            )
            if loose or "pytest" in imports(tree):
                return True
    return False


def unittest_files(folder: Path, files: list[str]) -> list[str]:
    return [
        name
        for name in files
        if PYTHON_TEST.search(name) and has_test_case(parse(folder / name))
    ]


def runners(folder: Path) -> list[str]:
    files = files_of(folder)
    found = {
        "vitest": uses_vitest(folder),
        "pytest": uses_pytest(folder, files),
        "unittest": bool(unittest_files(folder, files)),
    }
    return [name for name, used in found.items() if used]


# Tools


def python_of(root: Path) -> str:
    for name in (".venv", "venv"):
        found = root / name / "bin" / "python"
        if found.exists():
            return str(found)
    return shutil.which("python3") or sys.executable


def node_tool(root: Path, name: str) -> str:
    found = root / "node_modules" / ".bin" / name
    if not found.exists():
        raise Failure(f"{name} is not installed: run `npm install`.")
    return str(found)


def ruff_of(root: Path) -> str:
    for name in (".venv", "venv"):
        found = root / name / "bin" / "ruff"
        if found.exists():
            return str(found)
    tool = shutil.which("ruff")
    if not tool:
        raise Failure("ruff is not installed: add it to the project.")
    return tool


# Commit


def lint_commit(root: Path) -> None:
    staged = git("diff", "--cached", "-z", "--name-only", "--diff-filter=ACMR")
    names = [
        name
        for name in staged.split("\0")
        if name and not name.startswith(f"{HERE.as_posix()}/")
    ]
    javascript = [name for name in names if JS_TEST.search(name)]
    python = [name for name in names if PYTHON_TEST.search(name)]
    if not javascript and not python:
        return
    with workspace(root) as work:
        copy = work / "staged"
        copy.mkdir()
        checkout(copy)
        leave_the_repo()
        found = runners(copy)
        failed = False
        if javascript and "vitest" in found:
            command = [node_tool(root, "eslint"), "--no-config-lookup"]
            command += ["--config", str(root / HERE / "eslint-tests.mjs")]
            command += ["--no-warn-ignored", *javascript]
            failed |= bool(run(command, copy))
        python = [name for name in python if (copy / name).is_file()]
        if python and {"pytest", "unittest"} & set(found):
            script = str(root / HERE / "assertions.py")
            failed |= bool(run([python_of(root), "-I", "-B", script, *python], copy))
            if "pytest" in found:
                config = str(root / HERE / "ruff-tests.toml")
                command = [ruff_of(root), "check", "--no-cache", "--config", config]
                failed |= bool(run([*command, *python], copy))
        if failed:
            raise Failure("Commit blocked: the test linter found problems.")


# Tests and coverage


def load_json(path: Path) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(read(path)))


def coverage_options(copy: Path) -> list[str]:
    """Counts the sources no test loads, unless the project says what counts."""
    configs = [*copy.glob("vite.config.*"), *copy.glob("vitest.config.*")]
    if any("coverage" in read(path) for path in configs):
        return []
    # Vitest matches against whole paths, and the copy is under the folder of
    # these scripts: a folder is excluded only when it is inside the copy.
    inside = re.sub(r"([*?\[\]{}()!+@|])", r"\\\1", copy.as_posix())
    excluded = (
        "**/node_modules/**",
        f"{inside}/**/tests/**",
        f"{inside}/**/__tests__/**",
        "**/*.{test,spec}.*",
        "**/*.config.*",
        "**/*.d.ts",
        "**/scripts/unit-testing/*.mjs",
    )
    return [
        "--coverage.include=**/*.{js,jsx,mjs,cjs,ts,tsx,mts,cts,vue,svelte}",
        *(f"--coverage.exclude={pattern}" for pattern in excluded),
    ]


def run_vitest(root: Path, copy: Path, out: Path) -> float | None:
    report = out / "vitest.json"
    command = [node_tool(root, "vitest"), "run", "--passWithNoTests"]
    command += ["--reporter=default", "--reporter=json"]
    command += [f"--outputFile.json={report}", "--coverage.enabled"]
    command += ["--coverage.reporter=text-summary"]
    command += ["--coverage.reporter=json-summary"]
    command += [f"--coverage.reportsDirectory={out / 'vitest-coverage'}"]
    command += coverage_options(copy)
    if run(command, copy, {"CI": "true"}):
        raise Failure("the vitest tests fail.")
    if not load_json(report)["numTotalTests"]:
        return None
    summary = load_json(out / "vitest-coverage" / "coverage-summary.json")
    percent: object = summary["total"]["lines"]["pct"]
    # There is no number when there is nothing to cover.
    return float(percent) if isinstance(percent, (int, float)) else 100.0


def python_environment(copy: Path, out: Path) -> dict[str, str]:
    paths = [str(copy), str(copy / "src")]
    return {
        # The copy wins over an editable install of the repo.
        "PYTHONPATH": os.pathsep.join(paths),
        "PYTHONDONTWRITEBYTECODE": "1",
        "UNIT_TESTING_ROOT": str(copy),
        "COVERAGE_FILE": str(out / ".coverage"),
    }


def percent_of(report: Path) -> float:
    return float(load_json(report)["totals"]["percent_covered"])


def run_pytest(root: Path, copy: Path, out: Path) -> float | None:
    report = out / "pytest.json"
    command = [python_of(root), "-m", "pytest", "--rootdir=."]
    command += ["-p", "no:cacheprovider", "--cov"]
    command += [f"--cov-config={root / HERE / 'coveragerc'}"]
    command += ["--cov-report=term", f"--cov-report=json:{report}"]
    status = run(command, copy, python_environment(copy, out))
    if status == NO_TESTS:
        return None
    if status:
        raise Failure("the pytest tests fail.")
    return percent_of(report)


def import_root(copy: Path, name: str) -> tuple[str, str]:
    """The folder to import a test file from, and its module name."""
    path = Path(name)
    top = path.parent
    while top != Path(".") and (copy / top / "__init__.py").is_file():
        top = top.parent
    return top.as_posix(), ".".join(path.relative_to(top).with_suffix("").parts)


def run_unittest(root: Path, copy: Path, out: Path) -> float | None:
    groups: dict[str, list[str]] = {}
    for name in unittest_files(copy, files_of(copy)):
        top, module = import_root(copy, name)
        groups.setdefault(top, []).append(module)
    env = python_environment(copy, out)
    python = python_of(root)
    config = f"--rcfile={root / HERE / 'coveragerc'}"
    script = str(root / HERE / "run_unittest.py")
    ran = False
    for top, modules in groups.items():
        command = [python, "-m", "coverage", "run", config, "--parallel-mode"]
        status = run([*command, script, top, *modules], copy, env)
        if status not in (0, NO_TESTS):
            raise Failure("the unittest tests fail.")
        ran = ran or not status
    if not ran:
        return None
    report = out / "unittest.json"
    for arguments in (["combine"], ["json", "-q", "-o", str(report)]):
        action, *rest = arguments
        if run([python, "-m", "coverage", action, config, *rest], copy, env):
            raise Failure("the unittest coverage cannot be measured.")
    run([python, "-m", "coverage", "report", config], copy, env)
    return percent_of(report)


RUNNERS = {"vitest": run_vitest, "pytest": run_pytest, "unittest": run_unittest}


def measure(root: Path, copy: Path, names: list[str]) -> Coverage:
    found: Coverage = {}
    for name in names:
        with workspace(root) as out:
            found[name] = RUNNERS[name](root, copy, out)
    return found


def floors(folder: Path) -> dict[str, int]:
    path = folder / FLOOR
    return cast("dict[str, int]", load_json(path)) if path.is_file() else {}


def judge(found: Coverage, minimum: dict[str, int]) -> None:
    if all(percent is None for percent in found.values()):
        raise Failure("the repo has no tests.")
    low: list[str] = []
    for name, percent in found.items():
        floor = minimum.get(name, 0)
        # A runner with a minimum and no tests covers nothing.
        value = 0.0 if percent is None else percent
        shown = math.floor(value * 100) / 100
        print(f"{name} coverage: {shown:g}% (minimum {floor}%)")
        if value < floor:
            low.append(name)
    if low:
        raise Failure(f"the {', '.join(low)} coverage is below the minimum.")


# Commands


def outgoing() -> list[str]:
    """The commits of the lines Git gives to a pre-push."""
    found: list[str] = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) < 2 or not parts[1].strip("0"):
            continue
        commit = git("rev-parse", f"{parts[1]}^{{commit}}").strip()
        if commit not in found:
            found.append(commit)
    return found


def push(root: Path) -> None:
    commits = outgoing()
    leave_the_repo()
    # Git commands run by the tests stop here, before reaching this repo.
    os.environ["GIT_CEILING_DIRECTORIES"] = str(root / HERE / ".cache")
    for commit in commits:
        with workspace(root) as work:
            copy, index = work / "commit", work / "index"
            git("read-tree", commit, env={"GIT_INDEX_FILE": str(index)})
            copy.mkdir()
            checkout(copy, index)
            try:
                judge(measure(root, copy, runners(copy)), floors(copy))
            except Failure as error:
                raise Failure(f"Push blocked: {error}") from error


def on_working_tree(root: Path, store: bool) -> None:
    with workspace(root) as work:
        copy = work / "tree"
        copy_working_tree(root, copy)
        leave_the_repo()
        os.environ["GIT_CEILING_DIRECTORIES"] = str(root / HERE / ".cache")
        stored = floors(root)
        names = runners(copy)
        if not store:
            judge(measure(root, copy, names), stored)
            return
        missing = [name for name in names if name not in stored]
        for name, percent in measure(root, copy, missing).items():
            stored[name] = math.floor(percent or 0)
            print(f"{name} minimum coverage: {stored[name]}%")
        if missing or not (root / FLOOR).is_file():
            text = json.dumps(stored, indent=2, sort_keys=True) + "\n"
            (root / FLOOR).write_text(text, encoding="utf-8")


def main() -> int:
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command not in ("commit", "push", "coverage", "floor"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        root = Path(git("rev-parse", "--show-toplevel").strip()).resolve()
        os.chdir(root)
        if command == "commit":
            lint_commit(root)
        elif command == "push":
            push(root)
        else:
            on_working_tree(root, store=command == "floor")
    except Failure as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
