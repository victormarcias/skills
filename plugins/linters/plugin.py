#!/usr/bin/env -S python3 -I
"""Installs the linters into the repo of the current directory, or removes them.

Usage: plugin.py add [--replace <path>]...
       plugin.py remove [--also <path>]... [--yes]

`add` copies the files next to this script into tools/linters/, registers the
agent hook and points Git to the hooks. It writes a manifest with the plugin
version and the hash of each file. A file changed since then is reported as
`modified` and kept, unless named with --replace.

`remove` takes out what the manifest lists, keeping modified files unless named
with --also. Without a manifest, it only lists what it would remove, unless
--yes is given.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

PLUGIN = Path(__file__).resolve().parent
SOURCE = PLUGIN / "files"
TARGET = Path("tools/linters")
HOOKS = str(TARGET / "hooks")
MANIFEST = Path(".plugins/linters.json")
SETTINGS = Path(".claude/settings.json")
# Created by the tools inside the target folder.
GENERATED = ("node_modules", ".ruff_cache")
AGENT_HOOK: dict[str, Any] = {
    "matcher": "Write|Edit|MultiEdit",
    "hooks": [
        {
            "type": "command",
            "command": f'python3 -I "$CLAUDE_PROJECT_DIR/{TARGET}/lint.py"',
            "timeout": 60,
        }
    ],
}


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout.strip()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payload() -> list[Path]:
    """The files to install, relative to the source folder."""
    found: list[Path] = []
    for path in sorted(SOURCE.rglob("*")):
        relative = path.relative_to(SOURCE)
        if path.is_file() and not set(relative.parts) & set(GENERATED):
            found.append(relative)
    return found


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def post_tool_use(settings: dict[str, Any]) -> list[Any]:
    hooks = cast("dict[str, Any]", settings.setdefault("hooks", {}))
    return cast("list[Any]", hooks.setdefault("PostToolUse", []))


def has_agent_hook() -> bool:
    return AGENT_HOOK in post_tool_use(read_json(SETTINGS))


def save_settings(settings: dict[str, Any]) -> None:
    """Writes the settings, or deletes the file when nothing is left in it."""
    if not settings["hooks"]["PostToolUse"]:
        del settings["hooks"]["PostToolUse"]
    if not settings["hooks"]:
        del settings["hooks"]
    if not settings:
        SETTINGS.unlink()
        return
    write_json(SETTINGS, settings)
    # The pre-commit hook checks this file, so it is left formatted.
    subprocess.run([str(SOURCE / "lint.py"), str(SETTINGS)], capture_output=True)


def add_agent_hook() -> None:
    settings = read_json(SETTINGS)
    entries = post_tool_use(settings)
    if AGENT_HOOK not in entries:
        entries.append(AGENT_HOOK)
        save_settings(settings)


def add_git_hooks() -> bool:
    """Points Git to the hooks. False when other hooks are already in place."""
    current = git("config", "--get", "core.hooksPath")
    if current:
        return current == HOOKS
    default = Path(git("rev-parse", "--git-path", "hooks"))
    if any((default / name).is_file() for name in ("pre-commit", "pre-push")):
        return False
    git("config", "core.hooksPath", HOOKS)
    return True


def add(replace: list[str]) -> None:
    old = cast("dict[str, str]", read_json(MANIFEST).get("files", {}))
    files: dict[str, str] = {}
    for relative in payload():
        source, target = SOURCE / relative, TARGET / relative
        name = str(target)
        new = digest(source)
        if target.is_file():
            current = digest(target)
            if current not in (new, old.get(name)) and name not in replace:
                print(f"modified {name} {source}")
                if name in old:
                    files[name] = old[name]
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target)
        files[name] = new
        print(f"written {name}")
    for name, recorded in old.items():
        # Files an earlier version installed and this one no longer ships.
        path = Path(name)
        if name not in files and path.is_file() and digest(path) == recorded:
            if path.relative_to(TARGET) not in payload():
                path.unlink()
                print(f"removed {name}")
    add_agent_hook()
    joined = add_git_hooks()
    if not joined:
        print(f"hooks-taken {git('config', '--get', 'core.hooksPath') or '.git'}")
    version = read_json(PLUGIN / ".claude-plugin/plugin.json")["version"]
    write_json(MANIFEST, {"plugin": "linters", "version": version, "files": files})


def remove(also: list[str], confirmed: bool) -> None:
    manifest = read_json(MANIFEST)
    recorded = cast("dict[str, str]", manifest.get("files", {}))
    names = list(recorded) or [str(TARGET / f) for f in payload()]
    present = [name for name in names if Path(name).is_file()]
    ours = git("config", "--get", "core.hooksPath") == HOOKS
    if not manifest and not confirmed:
        for name in present:
            print(f"would-remove {name}")
        if has_agent_hook():
            print(f"would-remove agent hook in {SETTINGS}")
        if ours:
            print("would-remove core.hooksPath")
        return
    kept = False
    for name in present:
        path = Path(name)
        if manifest and digest(path) != recorded[name] and name not in also:
            print(f"modified {name}")
            kept = True
            continue
        path.unlink()
        print(f"removed {name}")
    # Kept files stay in the manifest, so a later run still knows them.
    if kept:
        left = {n: h for n, h in recorded.items() if Path(n).is_file()}
        write_json(MANIFEST, {**manifest, "files": left})
        return
    settings = read_json(SETTINGS)
    entries = post_tool_use(settings)
    if AGENT_HOOK in entries:
        entries.remove(AGENT_HOOK)
        save_settings(settings)
        print(f"removed agent hook in {SETTINGS}")
    if ours:
        git("config", "--unset", "core.hooksPath")
        print("removed core.hooksPath")
    for name in GENERATED:
        shutil.rmtree(TARGET / name, ignore_errors=True)
    MANIFEST.unlink(missing_ok=True)
    for folder in (
        TARGET / "hooks",
        TARGET,
        TARGET.parent,
        MANIFEST.parent,
        SETTINGS.parent,
    ):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("add", "remove"))
    parser.add_argument("--replace", action="append", default=[])
    parser.add_argument("--also", action="append", default=[])
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    top = git("rev-parse", "--show-toplevel")
    if not top or Path(top) != Path.cwd().resolve():
        print("Run from the root of a Git repo.", file=sys.stderr)
        return 1
    if args.command == "add":
        add(cast("list[str]", args.replace))
    else:
        remove(cast("list[str]", args.also), cast("bool", args.yes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
