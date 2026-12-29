#!/usr/bin/env python3
"""Mutation testing of every language installed.

Usage: run.py         fails when a score is below its minimum
       run.py floor   stores the score as the minimum, for the languages that
                      have none
"""

from __future__ import annotations

import json
import math
import os
import runpy
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FLOOR = HERE / "floor.json"
# A language is installed when its module is here.
LANGUAGES = ("javascript", "python")
# The mutants the tests detect, and all the valid ones.
Measure = Callable[[Path, Path], "tuple[int, int]"]


def installed() -> list[str]:
    return [name for name in LANGUAGES if (HERE / f"{name}.py").is_file()]


def score_of(language: str) -> float:
    module = runpy.run_path(str(HERE / f"{language}.py"))
    detected, total = cast("Measure", module["measure"])(ROOT, HERE)
    if not total:
        raise RuntimeError("there is nothing to mutate.")
    return 100 * detected / total


def floors() -> dict[str, int]:
    if not FLOOR.is_file():
        return {}
    return cast("dict[str, int]", json.loads(FLOOR.read_text(encoding="utf-8")))


def check(language: str, minimum: int | None) -> None:
    if minimum is None:
        raise RuntimeError("it has no minimum: run `run.py floor`.")
    score = score_of(language)
    shown = math.floor(score * 100) / 100
    print(f"{language} mutation score: {shown:g}% (minimum {minimum}%)")
    if score < minimum:
        raise RuntimeError("the score is below the minimum.")


def store(language: str) -> None:
    minimum = math.floor(score_of(language))
    stored = {**floors(), language: minimum}
    text = json.dumps(stored, indent=2, sort_keys=True) + "\n"
    FLOOR.write_text(text, encoding="utf-8")
    print(f"{language} minimum mutation score: {minimum}%")


def main() -> int:
    arguments = sys.argv[1:]
    if arguments not in ([], ["floor"]):
        print(__doc__, file=sys.stderr)
        return 2
    os.chdir(ROOT)
    # Git commands run by the tests stop before reaching this repo.
    os.environ["GIT_CEILING_DIRECTORIES"] = str(HERE / ".tmp")
    stored = floors()
    status = 0
    for language in installed():
        if arguments and language in stored:
            continue
        sys.stdout.flush()
        try:
            if arguments:
                store(language)
            else:
                check(language, stored.get(language))
        except (RuntimeError, OSError, subprocess.SubprocessError) as error:
            print(f"{language}: {error}", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
