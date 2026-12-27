#!/usr/bin/env -S python3 -I
"""Installs the linters into the repo of the current directory, or removes them.

Usage: plugin.py add [--replace <path>]...
       plugin.py remove [--also <path>]... [--keep <path>]... [--yes]

`add` copies the files next to this script into tools/linters/, registers the
agent hook and points Git to the hooks. It writes a manifest with the plugin
version and the hash of each file. A file changed since then is reported as
`modified` and kept, unless named with --replace.

`remove` takes out what the manifest lists. Each modified file, and the settings
file when the agent hook was edited, has to be named with --also (delete it) or
--keep (leave it), or nothing is removed. Without a
manifest, it only lists what it would remove, unless --yes is given.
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


def has_shape(settings: object) -> bool:
    """Whether the parts of the settings the hook lives in are as expected."""
    if not isinstance(settings, dict):
        return False
    hooks = cast("dict[str, Any]", settings).get("hooks", {})
    if not isinstance(hooks, dict):
        return False
    entries = cast("dict[str, Any]", hooks).get("PostToolUse", [])
    if not isinstance(entries, list):
        return False
    for entry in cast("list[Any]", entries):
        if not isinstance(entry, dict):
            return False
        inner = cast("dict[str, Any]", entry).get("hooks", [])
        if not isinstance(inner, list):
            return False
        if not all(isinstance(h, dict) for h in cast("list[Any]", inner)):
            return False
    return True


def post_tool_use(settings: dict[str, Any]) -> list[Any]:
    hooks = cast("dict[str, Any]", settings.get("hooks", {}))
    return cast("list[Any]", hooks.get("PostToolUse", []))


def runs_linter(hook: dict[str, Any]) -> bool:
    return f"{TARGET}/lint.py" in str(hook.get("command", ""))


def agent_entries(settings: dict[str, Any]) -> list[dict[str, Any]]:
    """The hook entries that run the installed linter, edited or not."""
    entries = cast("list[dict[str, Any]]", post_tool_use(settings))
    return [e for e in entries if any(runs_linter(h) for h in e.get("hooks", []))]


def drop_agent_hook(settings: dict[str, Any]) -> None:
    """Takes the linter out, keeping any other hook that shares its entry."""
    entries = cast("list[dict[str, Any]]", post_tool_use(settings))
    for entry in agent_entries(settings):
        entry["hooks"] = [h for h in entry["hooks"] if not runs_linter(h)]
        if not entry["hooks"]:
            entries.remove(entry)


def save_settings(settings: dict[str, Any]) -> None:
    """Writes the settings, or deletes the file when nothing is left in it."""
    hooks = cast("dict[str, Any]", settings.get("hooks", {}))
    if not hooks.get("PostToolUse", True):
        del hooks["PostToolUse"]
    if not settings.get("hooks", True):
        del settings["hooks"]
    if not settings:
        SETTINGS.unlink()
        return
    write_json(SETTINGS, settings)
    # The pre-commit hook checks this file, so it is left formatted.
    subprocess.run([str(SOURCE / "lint.py"), str(SETTINGS)], capture_output=True)


def add_agent_hook(recorded: object, replace: bool) -> None:
    """Adds or updates the agent hook. An edited one is kept unless replaced."""
    settings = read_json(SETTINGS)
    found = agent_entries(settings)
    if found == [AGENT_HOOK]:
        return
    if found and found != [recorded] and not replace:
        print(f"modified-hook {SETTINGS}")
        return
    drop_agent_hook(settings)
    hooks = cast("dict[str, Any]", settings.setdefault("hooks", {}))
    cast("list[Any]", hooks.setdefault("PostToolUse", [])).append(AGENT_HOOK)
    save_settings(settings)


def calls_linters(folder: Path) -> bool:
    """Whether both Git hooks in the folder already call the installed ones."""
    for name in ("pre-commit", "pre-push"):
        hook = folder / name
        if not hook.is_file():
            return False
        if f"{HOOKS}/{name}" not in hook.read_text(errors="replace"):
            return False
    return True


def report_taken(folder: Path) -> None:
    # Husky generates the files in `_` and runs the ones written beside it.
    if folder.name == "_" and folder.parent.name == ".husky":
        folder = folder.parent
    if not calls_linters(folder):
        print(f"hooks-taken {folder}")


def add_git_hooks() -> None:
    """Points Git to the hooks, or reports the hooks already in place."""
    current = git("config", "--get", "core.hooksPath")
    if current == HOOKS:
        return
    if current:
        scope = git("config", "--show-scope", "--get", "core.hooksPath").split()[0]
        inside = Path(current).expanduser().resolve().is_relative_to(Path.cwd())
        if scope in ("local", "worktree") and inside:
            report_taken(Path(current))
        else:
            print(f"hooks-shared {current}")
        return
    default = Path(git("rev-parse", "--git-path", "hooks"))
    if default.is_dir() and any(f.suffix != ".sample" for f in default.iterdir()):
        report_taken(default)
        return
    git("config", "core.hooksPath", HOOKS)


def add(replace: list[str]) -> None:
    manifest = read_json(MANIFEST)
    old = cast("dict[str, str]", manifest.get("files", {}))
    files: dict[str, str] = {}
    shipped = {str(TARGET / relative) for relative in payload()}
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
        if name in shipped or not path.is_file():
            continue
        if digest(path) == recorded or name in replace:
            path.unlink()
            print(f"removed {name}")
        else:
            files[name] = recorded
            print(f"obsolete {name}")
    add_agent_hook(manifest.get("agentHook"), str(SETTINGS) in replace)
    add_git_hooks()
    version = read_json(PLUGIN / ".claude-plugin/plugin.json")["version"]
    write_json(
        MANIFEST,
        {
            "plugin": "linters",
            "version": version,
            "files": files,
            "agentHook": AGENT_HOOK,
        },
    )


def remove(also: list[str], keep: list[str], confirmed: bool) -> None:
    manifest = read_json(MANIFEST)
    recorded = cast("dict[str, str]", manifest.get("files", {}))
    names = list(recorded) or [str(TARGET / f) for f in payload()]
    present = [name for name in names if Path(name).is_file()]
    settings = read_json(SETTINGS)
    ours = git("config", "--get", "core.hooksPath") == HOOKS
    if not manifest and not confirmed:
        for name in present:
            print(f"would-remove {name}")
        if agent_entries(settings):
            print(f"would-remove agent hook in {SETTINGS}")
        if ours:
            print("would-remove core.hooksPath")
        return
    # Nothing is removed until every modified file has an answer: a partial
    # removal would leave hooks calling files that are gone.
    undecided = [
        name
        for name in present
        if manifest and digest(Path(name)) != recorded[name] and name not in also + keep
    ]
    found = agent_entries(settings)
    edited = bool(manifest and found) and found != [manifest.get("agentHook")]
    ask_hook = edited and str(SETTINGS) not in also + keep
    for name in undecided:
        print(f"modified {name}")
    if ask_hook:
        print(f"modified-hook {SETTINGS}")
    if undecided or ask_hook:
        return
    for name in present:
        if name not in keep:
            Path(name).unlink()
            print(f"removed {name}")
    if found and str(SETTINGS) not in keep:
        drop_agent_hook(settings)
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
    parser.add_argument("--keep", action="append", default=[])
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    top = git("rev-parse", "--show-toplevel")
    if not top or Path(top) != Path.cwd().resolve():
        print("Run from the root of a Git repo.", file=sys.stderr)
        return 1
    # Checked before writing anything, so a bad file never leaves half a change.
    for path in (SETTINGS, MANIFEST):
        try:
            data: object = read_json(path)
        except json.JSONDecodeError as error:
            print(f"{path} is not valid JSON: {error}", file=sys.stderr)
            return 1
        if not (
            has_shape(data)
            if path == SETTINGS
            else isinstance(cast("object", data), dict)
        ):
            print(f"{path} does not have the expected shape.", file=sys.stderr)
            return 1
    if args.command == "add":
        add(cast("list[str]", args.replace))
    else:
        remove(
            cast("list[str]", args.also),
            cast("list[str]", args.keep),
            cast("bool", args.yes),
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
