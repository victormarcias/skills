#!/usr/bin/env python3
"""Names the languages of the repo in the current directory.

Prints `supported <language>` for each one the addon installs, with the name of
its folder, and `unsupported <language>` for each other one.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any, cast

SUPPORTED = {
    "javascript": (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
    + (".vue", ".svelte"),
    "python": (".py",),
}
UNSUPPORTED = {
    "C": (".c",),
    "C#": (".cs",),
    "C++": (".cc", ".cpp", ".cxx"),
    "Dart": (".dart",),
    "Elixir": (".ex", ".exs"),
    "Go": (".go",),
    "Java": (".java",),
    "Kotlin": (".kt",),
    "PHP": (".php",),
    "Ruby": (".rb",),
    "Rust": (".rs",),
    "Scala": (".scala",),
    "Shell": (".sh", ".bash"),
    "Swift": (".swift",),
}
# The tests and type declarations of a supported language, which its tool does not
# mutate.
NOT_MUTATED = {
    "javascript": re.compile(
        r"(^|/)(tests?|__tests__|__mocks__)/|\.(test|spec)\.|\.d\.[cm]?ts$"
    ),
    "python": re.compile(
        r"(^|/)(tests?/|test[^/]*\.py$|[^/]*_test\.py$|conftest\.py$|setup\.py$)"
    ),
}
# Settings of tools and hidden files say nothing about the language of the repo.
SKIPPED = re.compile(r"(^|/)\.|\.config\.|(^|/)(node_modules|venv)/")


def addon_folders() -> tuple[str, ...]:
    """The folders of the scripts the addons installed."""
    path = Path("addons.json")
    if not path.is_file():
        return ()
    data = cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))
    return tuple(
        f"scripts/{name}/"
        for space in data.values()
        if isinstance(space, dict)
        for name in cast("dict[str, Any]", space).get("addons", {})
    )


def main() -> int:
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(command, capture_output=True, text=True)
    if listed.returncode:
        print(listed.stderr.strip(), file=sys.stderr)
        return 1
    skipped = addon_folders()
    names = [
        name
        for name in listed.stdout.split("\0")
        if name and not name.startswith(skipped) and not SKIPPED.search(name)
    ]
    for kind, languages in (("supported", SUPPORTED), ("unsupported", UNSUPPORTED)):
        for language, extensions in languages.items():
            excluded = NOT_MUTATED.get(language)
            if any(
                PurePosixPath(name).suffix in extensions
                and not (excluded and excluded.search(name))
                for name in names
            ):
                print(f"{kind} {language}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
