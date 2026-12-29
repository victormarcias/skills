"""Mutation testing of Python, with mutmut, on a copy of the repo."""

from __future__ import annotations

import configparser
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, cast

TESTS = re.compile(r"(^|/)(tests?/|test[^/]*\.py$|[^/]*_test\.py$|conftest\.py$)")
SKIPPED = re.compile(r"(^|/)(\.|venv/|setup\.py$)")
# The exit codes mutmut records for each mutant.
TIMEOUTS = (-24, 24, 36, 152, 255)
DETECTED = (1, 3, *TIMEOUTS)
SURVIVED = 0
# It survived, no test covers it, or the tests did not tell.
UNDETECTED = (SURVIVED, 5, 33, 35)
UNFINISHED = (None, 2)


def listed(root: Path) -> list[str]:
    """The files of the repo that Git does not ignore."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    result = subprocess.run(
        command, cwd=root, capture_output=True, text=True, check=True
    )
    return [
        name
        for name in result.stdout.split("\0")
        if name and (root / name).is_file() and not (root / name).is_symlink()
    ]


def load(path: Path) -> dict[str, Any]:
    """The JSON object of the file, empty while it is missing or half written."""
    try:
        return cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def addon_folders(root: Path) -> tuple[str, ...]:
    """The folders of the scripts of the addons, which are not code to mutate."""
    return tuple(
        f"scripts/{name}/"
        for space in load(root / "addons.json").values()
        if isinstance(space, dict)
        for name in cast("dict[str, Any]", space).get("addons", {})
    )


def sources_of(root: Path, names: list[str]) -> list[str]:
    skipped = ("scripts/mutation-testing/", *addon_folders(root))
    return [
        name
        for name in names
        if name.endswith(".py")
        and not name.startswith(skipped)
        and not TESTS.search(name)
        and not SKIPPED.search(name)
    ]


def others(folder: Path, tree: Path, sources: set[str]) -> list[str]:
    """What mutmut has to copy besides the sources: whole folders when they hold
    none of them."""
    found: list[str] = []
    for path in sorted(folder.iterdir()):
        name = path.relative_to(tree).as_posix()
        if name in sources:
            continue
        if path.is_dir() and any(each.startswith(f"{name}/") for each in sources):
            found += others(path, tree, sources)
        else:
            found.append(name)
    return found


def prepare(root: Path, tree: Path) -> None:
    """Copies the repo and tells mutmut what to mutate, unless the project does."""
    shutil.rmtree(tree, ignore_errors=True)
    names = listed(root)
    for name in names:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, tree / name)
    sources = sources_of(root, names)
    if not sources:
        raise RuntimeError("there is nothing to mutate.")
    project = tree / "pyproject.toml"
    if project.is_file() and "[tool.mutmut]" in project.read_text(encoding="utf-8"):
        return
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(tree / "setup.cfg", encoding="utf-8")
    if settings.has_section("mutmut"):
        return
    listed_sources = "\n".join(["", *sources])
    settings["mutmut"] = {
        # The name of the setting depends on the version of mutmut.
        "source_paths": listed_sources,
        "paths_to_mutate": listed_sources,
        "also_copy": "\n".join(["", *others(tree, tree, set(sources))]),
    }
    with (tree / "setup.cfg").open("w", encoding="utf-8") as handle:
        settings.write(handle)


def mutmut_of(root: Path) -> str:
    for name in (".venv", "venv"):
        found = root / name / "bin" / "mutmut"
        if found.exists():
            return str(found)
    tool = shutil.which("mutmut")
    if not tool:
        raise RuntimeError("mutmut is not installed: add it to the project.")
    return tool


def now() -> int:
    return int(time.time() * 1000)


class Progress:
    """Keeps the progress of the run in a file, for a viewer outside it."""

    def __init__(self, file: Path, mutants: Path) -> None:
        self.file = file
        self.mutants = mutants
        self.codes: dict[str, int | None] = {}
        self.state: dict[str, str | int] = {
            "phase": "preparing",
            "tested": 0,
            "total": 0,
            "survived": 0,
            "timedOut": 0,
            "mutant": "",
            "test": "",
            "startedAt": now(),
            "updatedAt": 0,
        }
        self.write()

    def read(self) -> None:
        """Takes in what mutmut has recorded so far."""
        for path in self.mutants.rglob("*.meta"):
            for key, code in load(path).get("exit_code_by_key", {}).items():
                if code is not None and self.codes.get(key) is None:
                    self.tested(key)
                self.codes[key] = code
        codes = list(self.codes.values())
        if codes:
            self.state["phase"] = "running"
        self.state["total"] = len(codes)
        self.state["tested"] = sum(code is not None for code in codes)
        self.state["survived"] = codes.count(SURVIVED)
        self.state["timedOut"] = sum(code in TIMEOUTS for code in codes)
        self.write()

    def tested(self, key: str) -> None:
        stats = load(self.mutants / "mutmut-stats.json")
        tests = cast(
            "dict[str, list[str]]", stats.get("tests_by_mangled_function_name", {})
        )
        found = sorted(tests.get(key.split("__mutmut_")[0], []))
        self.state["mutant"] = key
        self.state["test"] = found[0] if found else ""

    def write(self) -> None:
        self.state["updatedAt"] = now()
        try:
            self.file.write_text(json.dumps(self.state), encoding="utf-8")
        except OSError:
            # The progress is a courtesy: failing to write it never stops the run.
            return


def measure(root: Path, here: Path) -> tuple[int, int]:
    """The mutants the tests detect, and all the valid ones."""
    work = here / ".tmp"
    tree = work / "python"
    mutmut = mutmut_of(root)
    try:
        prepare(root, tree)
        progress = Progress(here / "progress.json", tree / "mutants")
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        with subprocess.Popen([mutmut, "run"], cwd=tree, env=env) as process:
            while process.poll() is None:
                progress.read()
                time.sleep(0.2)
        if process.returncode:
            raise RuntimeError("mutmut failed: check that the tests pass.")
        progress.read()
        codes = list(progress.codes.values())
        if any(code in UNFINISHED for code in codes):
            raise RuntimeError("mutmut did not test every mutant.")
        progress.state["phase"] = "done"
        progress.write()
    finally:
        shutil.rmtree(tree, ignore_errors=True)
    detected = sum(code in DETECTED for code in codes)
    return detected, detected + sum(code in UNDETECTED for code in codes)
