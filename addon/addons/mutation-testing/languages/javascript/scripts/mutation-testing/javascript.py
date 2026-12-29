"""Mutation testing of JavaScript and TypeScript, with Stryker."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, cast

DETECTED = ("Killed", "Timeout")
UNDETECTED = ("Survived", "NoCoverage")


def measure(root: Path, here: Path) -> tuple[int, int]:
    """The mutants the tests detect, and all the valid ones."""
    stryker = root / "node_modules" / ".bin" / "stryker"
    if not stryker.exists():
        raise RuntimeError("Stryker is not installed: run `npm install`.")
    report = here / "report-javascript.json"
    report.unlink(missing_ok=True)
    config = (here / "stryker.config.mjs").relative_to(root)
    command = [str(stryker), "run", config.as_posix()]
    if subprocess.run(command, cwd=root).returncode:
        raise RuntimeError("Stryker failed: check that the tests pass.")
    if not report.is_file():
        return 0, 0
    data = cast("dict[str, Any]", json.loads(report.read_text(encoding="utf-8")))
    statuses = [
        str(mutant["status"])
        for file in data["files"].values()
        for mutant in file["mutants"]
    ]
    detected = sum(status in DETECTED for status in statuses)
    return detected, detected + sum(status in UNDETECTED for status in statuses)
