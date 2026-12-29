#!/usr/bin/env -S python3 -I
"""Installs, updates and removes an addon in the repo of the current directory.

Usage: addon.py install <name> [--language <language>]...
                               [--overwrite <path>]... [--keep <path>]...
                               [--join <hook>]... [--replace <hook>]...
       addon.py remove <name> [--delete <path>]... [--keep <path>]... [--yes]
                              [--restore <option>]... [--keep <option>]...

An addon is a folder of `addons/`: `addon.json` holds its version and `template/`
mirrors the repo it installs into. Each folder of its `languages/` mirrors it
too, and is installed only when chosen. An addon with a `github` key in
`addon.json` configures the repo on GitHub and has no `template/`. Exits with 3, having
written nothing, when an answer is needed, and with 1 when it fails.
"""

from __future__ import annotations

import argparse
import base64
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, cast

ADDONS = Path(__file__).resolve().parent / "addons"
TEMPLATE = "template"
LANGUAGES = "languages"
NAMESPACE = "victormarcias"
SOURCE = "https://github.com/victormarcias/skills"
SCHEMA = 1
MANIFEST = "addons.json"
HOOKS = ".githooks"
SCRIPTS = "scripts"
IGNORED = {".DS_Store", "__pycache__"}
NEEDS_ANSWERS = 3
# The grammar of SemVer 2.0.0: core, then the optional pre-release and build.
NUMBER = r"(?:0|[1-9][0-9]*)"
PRERELEASE = rf"(?:{NUMBER}|[0-9]*[a-zA-Z-][0-9a-zA-Z-]*)"
SEMVER = re.compile(
    rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
    rf"(?:-{PRERELEASE}(?:\.{PRERELEASE})*)?"
    r"(?:\+[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?"
)
# The client-side hooks Git knows.
GIT_HOOKS = (
    "applypatch-msg",
    "pre-applypatch",
    "post-applypatch",
    "pre-commit",
    "pre-merge-commit",
    "prepare-commit-msg",
    "commit-msg",
    "post-commit",
    "pre-rebase",
    "post-checkout",
    "post-merge",
    "pre-push",
    "pre-auto-gc",
    "post-rewrite",
    "sendemail-validate",
    "fsmonitor-watchman",
    "p4-changelist",
    "p4-prepare-changelist",
    "p4-post-changelist",
    "p4-pre-submit",
    "post-index-change",
    "reference-transaction",
)
MAIN_HOOKS = ("pre-commit", "pre-push")
DISPATCH_MARK = "# Runs every script of the folder named after this hook."
DISPATCHER = f"""#!/bin/sh
{DISPATCH_MARK}
# Each one gets the arguments and the input Git gives. Any failure fails.
folder="$(dirname "$0")/$(basename "$0").d"
input="$(mktemp)" || exit 1
trap 'rm -f "$input"' EXIT
[ -t 0 ] || cat >"$input"
status=0
for script in "$folder"/*; do
  [ -f "$script" ] && [ -x "$script" ] || continue
  "$script" "$@" <"$input" || status=1
done
exit "$status"
"""
WRAPPER_MARK = "# Runs the hook the repo had before."
README = f"""# Git hooks

Run this once in every clone to turn the hooks on:

```bash
git config core.hooksPath {HOOKS}
```
"""


class Failure(Exception):
    """A problem to report to the user."""


def git(*args: str, check: bool = True) -> str:
    """The output of a Git command; empty when it fails and `check` is off."""
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if result.returncode:
        if check:
            raise Failure(f"git {' '.join(args)}: {result.stderr.strip()}")
        return ""
    return result.stdout.rstrip("\n")


def sri(data: bytes) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode()


def mode_for(executable: bool) -> int:
    return 0o755 if executable else 0o644


def is_executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def hook_event(name: str) -> str | None:
    """The Git hook that runs the file, when it is an addon's hook script."""
    parts = PurePosixPath(name).parts
    if len(parts) != 3 or parts[0] != HOOKS or not parts[1].endswith(".d"):
        return None
    return parts[1][:-2]


def events_of(entries: dict[str, Any]) -> set[str]:
    found: set[str] = set()
    for entry in entries.values():
        for name in cast("dict[str, str]", entry["files"]):
            event = hook_event(name)
            if event:
                found.add(event)
    return found


# Addons


Files = dict[str, tuple[bytes, int]]


@dataclass
class Addon:
    version: str
    common: Files
    languages: dict[str, Files]
    github: GitHubConfig | None = None

    def files(self, chosen: list[str] | None = None) -> Files:
        """The common files and those of the chosen languages, or of all."""
        found = dict(self.common)
        for language in self.languages if chosen is None else chosen:
            found.update(self.languages[language])
        return found


@dataclass
class GitHubConfig:
    """How an addon leaves the repo on GitHub."""

    base: str
    branch: str
    settings: dict[str, bool]
    ruleset: dict[str, Any]


def github_config(data: Any) -> GitHubConfig:
    return GitHubConfig(
        str(data["base"]),
        str(data["branch"]),
        {str(key): bool(value) for key, value in data["settings"].items()},
        {**data["ruleset"], "name": str(data["ruleset"]["name"])},
    )


def payload(source: Path) -> Files:
    """The content and mode of each file of a folder that mirrors the repo."""
    found: dict[str, tuple[bytes, int]] = {}
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not path.is_file() or IGNORED & set(relative.parts):
            continue
        data = path.read_bytes()
        executable = is_executable(path) or data.startswith(b"#!")
        found[relative.as_posix()] = (data, mode_for(executable))
    return found


def load_addon(name: str) -> Addon | None:
    folder = ADDONS / name
    if not (folder / "addon.json").is_file():
        return None
    try:
        data: Any = json.loads((folder / "addon.json").read_text(encoding="utf-8"))
        version = str(data["version"])
        if not SEMVER.fullmatch(version):
            raise ValueError(version)
        github = github_config(data["github"]) if "github" in data else None
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise Failure(f"The addon.json of {name} is not valid.") from error
    common = payload(folder / TEMPLATE)
    languages = {
        source.name: payload(source)
        for source in sorted((folder / LANGUAGES).glob("*"))
        if source.is_dir()
    }
    paths = [path for files in (common, *languages.values()) for path in files]
    if github and paths:
        raise Failure(f"The addon {name} has both files and GitHub settings.")
    if len(paths) != len(set(paths)):
        raise Failure(f"The addon {name} ships the same path twice.")
    return Addon(version, common, languages, github)


def used_events(root: Path, entries: dict[str, Any]) -> set[str]:
    """The Git hooks the addons use. A script that was already in the repo is not
    recorded, so what each addon ships counts too."""
    found = events_of(entries)
    for name in entries:
        addon = load_addon(name)
        for path in addon.files() if addon else {}:
            event = hook_event(path)
            if event and (root / path).is_file():
                found.add(event)
    return found


# Paths


def is_unsafe(name: str) -> bool:
    """Whether a path could mean something other than a file of the repo, on any
    system."""
    path = PurePosixPath(name)
    # Windows also splits on backslashes and has drives and streams.
    if "\\" in name or ":" in name or PureWindowsPath(name).drive:
        return True
    if path.is_absolute() or not path.parts:
        return True
    # Windows drops the dots and spaces that end a name. This covers `..` too.
    return any(p.casefold() == ".git" or p.endswith((".", " ")) for p in path.parts)


def repo_path(root: Path, name: str) -> Path:
    """Where a path of the repo is, when reading or changing it stays inside."""
    if is_unsafe(name):
        raise Failure(f"{name} is an unsafe path.")
    path = root
    for part in PurePosixPath(name).parts:
        path /= part
        if path.is_symlink():
            raise Failure(f"{name} goes through a symlink.")
    # Other kinds of links only show when resolved.
    if not path.resolve().is_relative_to(root.resolve()):
        raise Failure(f"{name} leads out of the repo.")
    return path


# addons.json


def read_manifest(root: Path) -> dict[str, Any]:
    path = repo_path(root, MANIFEST)
    if not path.is_file():
        return {}
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise Failure(f"{MANIFEST} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise Failure(f"{MANIFEST} is not a JSON object.")
    return cast("dict[str, Any]", data)


def entries_of(manifest: dict[str, Any]) -> dict[str, Any]:
    """The addons of this namespace, after checking their shape and paths."""
    space: Any = manifest.get(NAMESPACE, {"schemaVersion": SCHEMA, "addons": {}})
    try:
        if space["schemaVersion"] != SCHEMA:
            raise Failure(f"{MANIFEST} has an unknown schemaVersion.")
        entries = cast("dict[str, Any]", dict(space["addons"]))
        for entry in entries.values():
            for name in cast("dict[str, str]", dict(entry["files"])):
                if is_unsafe(name):
                    raise Failure(f"{MANIFEST} has an unsafe path: {name}")
    except (KeyError, TypeError, ValueError) as error:
        raise Failure(f"{MANIFEST} does not have the expected shape.") from error
    return entries


def with_entries(manifest: dict[str, Any], entries: dict[str, Any]) -> dict[str, Any]:
    result = dict(manifest)
    if entries:
        space = cast("dict[str, Any]", manifest.get(NAMESPACE, {}))
        result[NAMESPACE] = {
            **space,
            "schemaVersion": SCHEMA,
            "source": SOURCE,
            "addons": entries,
        }
    else:
        result.pop(NAMESPACE, None)
    return result


# Editing JSON text


@dataclass
class Member:
    """Where a member of a JSON object is in the text."""

    key: str
    start: int
    value: int
    end: int


def skip_space(text: str, at: int) -> int:
    return len(text) - len(text[at:].lstrip(" \t\r\n"))


def members(text: str, start: int) -> list[Member]:
    """The members of the object that opens at `start`, in valid JSON."""
    decoder = json.JSONDecoder()
    found: list[Member] = []
    at = skip_space(text, start + 1)
    while text[at] != "}":
        key, end = decoder.raw_decode(text, at)
        value = skip_space(text, skip_space(text, end) + 1)
        end = decoder.raw_decode(text, value)[1]
        found.append(Member(str(key), at, value, end))
        at = skip_space(text, end)
        if text[at] == ",":
            at = skip_space(text, at + 1)
    return found


def cut_member(text: str, start: int, key: str) -> str:
    """Takes a member out. It is the exact reverse of adding it."""
    found = members(text, start)
    index = max(i for i, member in enumerate(found) if member.key == key)
    member = found[index]
    if index:
        first, last = found[index - 1].end, member.end
    elif len(found) > 1:
        first, last = member.start, found[1].start
    else:
        first = start + 1
        last = member.end + text.startswith("\n", member.end)
    return text[:first] + text[last:]


def patch(text: str, start: int, new: dict[str, Any], depth: int = 1) -> str:
    """Turns the object at `start` into `new`, rewriting only what differs."""
    for key in [m.key for m in members(text, start) if m.key not in new]:
        text = cut_member(text, start, key)
    pad = "  " * depth
    for key, value in new.items():
        found = members(text, start)
        match = next((m for m in reversed(found) if m.key == key), None)
        dumped = json.dumps(value, indent=2, ensure_ascii=False)
        dumped = dumped.replace("\n", "\n" + pad)
        if not match:
            member = f"{pad}{json.dumps(key, ensure_ascii=False)}: {dumped}"
            at = found[-1].end if found else start + 1
            added = f",\n{member}" if found else f"\n{member}\n"
            text = text[:at] + added + text[at:]
            continue
        current: object = json.loads(text[match.value : match.end])
        if current == value:
            continue
        if isinstance(current, dict) and isinstance(value, dict):
            inner = cast("dict[str, Any]", value)
            text = patch(text, match.value, inner, depth + 1)
        else:
            text = text[: match.value] + dumped + text[match.end :]
    return text


# All or nothing


class Transaction:
    """Remembers what it changes, so that all of it can be undone."""

    def __init__(self) -> None:
        self.files: dict[Path, tuple[bytes, int] | None] = {}
        self.created: list[Path] = []
        self.pruned: list[tuple[Path, int]] = []
        self.aside: list[tuple[Path, Path]] = []
        self.bin: Path | None = None

    def save(self, path: Path) -> None:
        if path in self.files:
            return
        self.files[path] = None
        if path.is_file():
            self.files[path] = (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))

    def write(self, path: Path, data: bytes, mode: int) -> None:
        self.save(path)
        missing: list[Path] = []
        folder = path.parent
        while not folder.exists():
            missing.append(folder)
            folder = folder.parent
        for folder in reversed(missing):
            folder.mkdir()
            self.created.append(folder)
        path.write_bytes(data)
        path.chmod(mode)

    def delete(self, path: Path) -> None:
        self.save(path)
        path.unlink(missing_ok=True)

    def discard(self, root: Path, path: Path) -> None:
        """Moves a file or a whole folder out of the way until the end."""
        if not self.bin:
            self.bin = Path(tempfile.mkdtemp(prefix=".addon-", dir=root))
        target = self.bin / str(len(self.aside))
        path.rename(target)
        self.aside.append((path, target))

    def finish(self) -> None:
        if self.bin:
            shutil.rmtree(self.bin, ignore_errors=True)

    def prune(self, folder: Path) -> bool:
        if not folder.is_dir() or any(folder.iterdir()):
            return False
        mode = stat.S_IMODE(folder.stat().st_mode)
        folder.rmdir()
        self.pruned.append((folder, mode))
        return True

    def rollback(self) -> None:
        # What is new goes first: it can sit where an old file has to return.
        for path, before in self.files.items():
            if before is None and path.is_file():
                path.unlink()
        for folder in reversed(self.created):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
        for folder, mode in reversed(self.pruned):
            folder.mkdir(exist_ok=True)
            folder.chmod(mode)
        for path, before in self.files.items():
            if before is None:
                continue
            if not path.is_file() or path.read_bytes() != before[0]:
                path.write_bytes(before[0])
            path.chmod(before[1])
        for path, target in reversed(self.aside):
            target.rename(path)
        self.finish()


# Git hooks


@dataclass
class Setting:
    """The core.hooksPath in effect."""

    scope: str
    file: Path
    value: str


def hooks_setting(root: Path) -> Setting | None:
    out = git(
        "config",
        "--null",
        "--show-scope",
        "--show-origin",
        "--get",
        "core.hooksPath",
        check=False,
    )
    if not out:
        return None
    scope, origin, value = out.split("\0")[:3]
    if scope == "command" or not origin.startswith("file:"):
        raise Failure("core.hooksPath is set by the environment: unset it first.")
    return Setting(scope, root / origin[len("file:") :], value)


def common_dir(root: Path) -> Path:
    return (root / git("rev-parse", "--git-common-dir")).resolve()


def is_outside(root: Path, setting: Setting) -> bool:
    """Whether the setting comes from a file that is not part of the repo."""
    if setting.scope in ("global", "system"):
        return True
    file = setting.file.resolve()
    inside = (root, common_dir(root))
    return not any(file.is_relative_to(folder) for folder in inside)


def own_hooks_folder(root: Path, setting: Setting | None) -> Path:
    """Where the hooks of the repo itself live."""
    if setting and not is_outside(root, setting):
        return (root / os.path.expanduser(setting.value)).resolve()
    return common_dir(root) / "hooks"


def is_active(root: Path) -> bool:
    setting = hooks_setting(root)
    if not setting or is_outside(root, setting):
        return False
    return own_hooks_folder(root, setting) == (root / HOOKS).resolve()


def has_dispatchers(root: Path) -> bool:
    """Whether the hooks folder is already set up."""
    paths = (root / HOOKS / event for event in GIT_HOOKS)
    mark = DISPATCH_MARK.encode()
    return any(path.is_file() and mark in path.read_bytes() for path in paths)


def scope_flag(root: Path) -> str:
    setting = hooks_setting(root)
    return "--worktree" if setting and setting.scope == "worktree" else "--local"


def set_config(flag: str, key: str, value: str) -> None:
    """Sets the key, or unsets it when the value is empty."""
    if value:
        git("config", flag, "--replace-all", key, value)
    elif git("config", flag, "--get-all", key, check=False):
        git("config", flag, "--unset-all", key)


def save_config(tx: Transaction, root: Path) -> None:
    for name in ("config", "config.worktree"):
        tx.save(root / git("rev-parse", "--git-path", name))


def activate(tx: Transaction, root: Path) -> None:
    """Points Git to the hooks folder, keeping what is needed to go back."""
    setting = hooks_setting(root)
    while setting and is_outside(root, setting):
        print(f"removing core.hooksPath={setting.value} from {setting.file}")
        tx.save(setting.file.resolve())
        git("config", "--file", str(setting.file), "--unset-all", "core.hooksPath")
        setting = hooks_setting(root)
    flag = scope_flag(root)
    previous = git("config", flag, "--get", "core.hooksPath", check=False)
    set_config("--local", "addon.previoushookspath", previous)
    set_config(flag, "core.hooksPath", HOOKS)
    if not is_active(root):
        raise Failure(f"core.hooksPath could not be pointed to {HOOKS}.")


def deactivate(root: Path) -> None:
    if is_active(root):
        previous = git(
            "config", "--local", "--get", "addon.previoushookspath", check=False
        )
        set_config(scope_flag(root), "core.hooksPath", previous)
    set_config("--local", "addon.previoushookspath", "")
    set_config("--local", "addon.joinedhookspath", "")


def wrapper(root: Path, folder: Path, event: str) -> tuple[bytes, str]:
    """A script that runs a previous hook from where it is, and the folder to
    record when its path cannot be written in the script."""
    record = ""
    if folder == (root / HOOKS).resolve():
        target = shlex.quote(f"./{HOOKS}/previous/{event}")
    elif folder == common_dir(root) / "hooks":
        target = f'"$(git rev-parse --git-common-dir)/hooks/{event}"'
    elif folder.is_relative_to(root):
        target = shlex.quote(f"./{folder.relative_to(root).as_posix()}/{event}")
    else:
        record = str(folder)
        target = f'"$(git config --get addon.joinedhookspath)/{event}"'
    text = (
        f"#!/bin/sh\n{WRAPPER_MARK}\nhook={target}\n"
        '[ -x "$hook" ] || exit 0\nexec "$hook" "$@"\n'
    )
    return text.encode(), record


# Plans


@dataclass
class Answers:
    accept: set[str] = field(default_factory=set[str])
    keep: set[str] = field(default_factory=set[str])
    join: set[str] = field(default_factory=set[str])
    replace: set[str] = field(default_factory=set[str])
    restore: set[str] = field(default_factory=set[str])


@dataclass
class Plan:
    """What a command is going to change, and what it still has to ask."""

    writes: dict[str, tuple[bytes, int]] = field(
        default_factory=dict[str, "tuple[bytes, int]"]
    )
    deletes: list[str] = field(default_factory=list[str])
    discards: list[str] = field(default_factory=list[str])
    questions: list[str] = field(default_factory=list[str])
    activate: bool = False
    deactivate: bool = False
    joined_folder: str = ""


def regular_file(root: Path, name: str) -> Path | None:
    path = repo_path(root, name)
    if path.exists() and not path.is_file():
        raise Failure(f"{name} is not a regular file.")
    return path if path.is_file() else None


def only_holds(root: Path, name: str, deletes: list[str]) -> bool:
    """Whether it is a folder that goes away with the files to delete."""
    folder = repo_path(root, name)
    if not folder.is_dir():
        return False
    held = {p.relative_to(root).as_posix() for p in folder.rglob("*") if not p.is_dir()}
    return bool(held) and held <= set(deletes)


def diff(name: str, old: bytes, new: bytes) -> str:
    lines = difflib.unified_diff(
        old.decode(errors="replace").splitlines(),
        new.decode(errors="replace").splitlines(),
        f"{name} (in the repo)",
        f"{name} (after)",
        lineterm="",
    )
    return "\n".join(lines) or "(only the permissions change)"


def uncommitted(name: str) -> bool:
    committed = subprocess.run(
        ["git", "cat-file", "-e", f"HEAD:{name}"], capture_output=True
    )
    changed = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", name], capture_output=True
    )
    return bool(committed.returncode or changed.returncode)


def plan_write(
    plan: Plan,
    root: Path,
    name: str,
    new: tuple[bytes, int],
    recorded: str | None,
    answers: Answers,
) -> str | None:
    """Plans one file. Returns the hash to record for it, if any."""
    data, mode = new
    gives_way = only_holds(root, name, plan.deletes)
    path = None if gives_way else regular_file(root, name)
    if not path:
        plan.writes[name] = new
        return sri(data)
    current = path.read_bytes()
    same = current == data and (is_executable(path) or mode != 0o755)
    if same:
        # A file that was already there is not the addon's to remove later.
        return sri(data) if recorded else None
    if recorded == sri(current) or name in answers.accept:
        plan.writes[name] = new
        return sri(data)
    if name in answers.keep:
        return recorded
    note = f"modified {name}"
    if not recorded:
        note = f"existing {name}: `remove` will not bring it back"
        if uncommitted(name):
            note += "; it has changes that are not committed"
    plan.questions.append(f"{note}\n{diff(name, current, data)}")
    return recorded


def plan_delete(
    plan: Plan, root: Path, name: str, recorded: str, answers: Answers
) -> bool:
    """Plans the removal of a recorded file. False when the file stays."""
    path = regular_file(root, name)
    if not path:
        return True
    current = path.read_bytes()
    if name in answers.keep:
        return False
    if sri(current) == recorded or name in answers.accept:
        plan.deletes.append(name)
        return True
    plan.questions.append(f"modified {name}\n{diff(name, current, b'')}")
    return False


def plan_leftovers(
    plan: Plan, root: Path, folder: Path, files: dict[str, str], answers: Answers
) -> None:
    """Plans the removal of what the addon did not record in its own folder. What
    Git ignores was generated there. Anything else needs an answer."""
    for path in sorted(folder.iterdir()):
        name = path.relative_to(root).as_posix()
        if name in files:
            continue
        is_folder = path.is_dir() and not path.is_symlink()
        if is_folder and any(file.startswith(f"{name}/") for file in files):
            plan_leftovers(plan, root, path, files, answers)
        elif name in answers.keep:
            continue
        elif name in answers.accept or not git(
            "ls-files", "--cached", "--others", "--exclude-standard", "--", name
        ):
            plan.discards.append(name)
        else:
            plan.questions.append(f"extra {name}: the addon did not write it")


def plan_own_folder(
    plan: Plan, root: Path, addon: str, files: dict[str, str], answers: Answers
) -> None:
    """Plans the removal of the rest of the folder of the addon's scripts."""
    own = f"{SCRIPTS}/{addon}"
    folder = root / own
    if folder.is_dir() and folder.resolve() == folder:
        if any(name.startswith(f"{own}/") for name in files):
            plan_leftovers(plan, root, folder, files, answers)


def plan_previous_hooks(
    plan: Plan, root: Path, events: set[str], answers: Answers
) -> None:
    """Asks what to do with each hook of the repo, and plans the answers."""
    folder = own_hooks_folder(root, hooks_setting(root))
    ours = (root / HOOKS).resolve()
    for event in GIT_HOOKS:
        hook = folder / event
        if not hook.is_file() or not os.access(hook, os.X_OK):
            continue
        if folder == ours and DISPATCH_MARK.encode() in hook.read_bytes():
            continue
        shown = os.path.relpath(hook, root)
        if event not in answers.join | answers.replace:
            plan.questions.append(f"hook {event} {shown}: join or replace")
            continue
        if event in answers.join:
            events.add(event)
            text, record = wrapper(root, folder, event)
            name = f"{HOOKS}/{event}.d/previous"
            plan_write(plan, root, name, (text, 0o755), None, answers)
            plan.joined_folder = record or plan.joined_folder
        if folder == ours:
            # The file moves aside. A dispatcher takes its name only if needed.
            kept = f"{HOOKS}/previous/{event}"
            if (root / kept).exists():
                raise Failure(f"{kept} already exists.")
            mode = stat.S_IMODE(hook.stat().st_mode)
            plan.writes[kept] = (hook.read_bytes(), mode)
            if event in events | set(MAIN_HOOKS):
                plan.writes[f"{HOOKS}/{event}"] = (DISPATCHER.encode(), 0o755)
            else:
                plan.deletes.append(f"{HOOKS}/{event}")


def plan_shared(plan: Plan, root: Path, events: set[str], answers: Answers) -> None:
    """Plans the files of the hooks folder that no addon owns."""
    for event in sorted(events | set(MAIN_HOOKS)):
        name = f"{HOOKS}/{event}"
        if name not in plan.writes:
            new = (DISPATCHER.encode(), 0o755)
            plan_write(plan, root, name, new, None, answers)
    readme = (README.encode(), 0o644)
    plan_write(plan, root, f"{HOOKS}/README.md", readme, None, answers)


def plan_dispatcher_delete(
    plan: Plan, root: Path, event: str, answers: Answers
) -> None:
    path = regular_file(root, f"{HOOKS}/{event}")
    if path and DISPATCH_MARK.encode() in path.read_bytes():
        recorded = sri(DISPATCHER.encode())
        plan_delete(plan, root, f"{HOOKS}/{event}", recorded, answers)


def plan_teardown(plan: Plan, root: Path, answers: Answers) -> None:
    """Plans taking out the hooks folder once no addon uses it."""
    plan.deactivate = True
    for event in GIT_HOOKS:
        name = f"{HOOKS}/{event}"
        previous = regular_file(root, f"{HOOKS}/{event}.d/previous")
        if previous and WRAPPER_MARK.encode() in previous.read_bytes():
            plan.deletes.append(f"{HOOKS}/{event}.d/previous")
        plan_dispatcher_delete(plan, root, event, answers)
        moved = regular_file(root, f"{HOOKS}/previous/{event}")
        if moved and (name in plan.deletes or not (root / name).exists()):
            if name in plan.deletes:
                plan.deletes.remove(name)
            mode = stat.S_IMODE(moved.stat().st_mode)
            plan.writes[name] = (moved.read_bytes(), mode)
            plan.deletes.append(f"{HOOKS}/previous/{event}")
    readme = regular_file(root, f"{HOOKS}/README.md")
    if readme and readme.read_bytes().startswith(README.splitlines()[0].encode()):
        recorded = sri(README.encode())
        plan_delete(plan, root, f"{HOOKS}/README.md", recorded, answers)


def plan_unused_hooks(
    plan: Plan, root: Path, entries: dict[str, Any], answers: Answers
) -> None:
    """Plans taking out what only the hooks that are gone needed."""
    needed = used_events(root, entries)
    if not needed:
        plan_teardown(plan, root, answers)
        return
    for event in GIT_HOOKS:
        joined = (root / HOOKS / f"{event}.d" / "previous").is_file()
        if event not in needed and event not in MAIN_HOOKS and not joined:
            plan_dispatcher_delete(plan, root, event, answers)


# Applying


def empty_parents(root: Path, names: list[str]) -> list[str]:
    """Folders that hold nothing yet and are about to receive files."""
    found: set[str] = set()
    for name in names:
        for parent in PurePosixPath(name).parents:
            folder = root / parent
            if folder != root and folder.is_dir() and not any(folder.iterdir()):
                found.add(parent.as_posix())
    return sorted(found)


def kept_folders() -> list[str]:
    out = git("config", "--local", "--get-all", "addon.keptdir", check=False)
    return out.splitlines()


def save_manifest(tx: Transaction, root: Path, manifest: dict[str, Any]) -> None:
    path = root / MANIFEST
    if manifest == read_manifest(root):
        return
    existed = path.is_file()
    if NAMESPACE not in manifest:
        kept = git("config", "--local", "--get", "addon.keptmanifest", check=False)
        set_config("--local", "addon.keptmanifest", "")
        if not manifest and not kept:
            tx.delete(path)
            return
    elif existed and NAMESPACE not in read_manifest(root):
        # A file that was already there stays, even when nothing is left in it.
        set_config("--local", "addon.keptmanifest", "true")
    mode = stat.S_IMODE(path.stat().st_mode) if existed else 0o644
    if existed:
        text = path.read_bytes().decode("utf-8")
        text = patch(text, skip_space(text, 0), manifest)
    else:
        text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    tx.write(path, text.encode(), mode)


def apply(root: Path, plan: Plan, manifest: dict[str, Any]) -> None:
    # Every path is checked before the first change.
    for name in (*plan.deletes, *plan.writes, MANIFEST):
        repo_path(root, name)
    tx = Transaction()
    try:
        save_config(tx, root)
        already = kept_folders()
        for folder in empty_parents(root, list(plan.writes)):
            if folder not in already:
                git("config", "--local", "--add", "addon.keptdir", folder)
        for name in plan.discards:
            tx.discard(root, root / name)
            print(f"removed {name}")
        for name in plan.deletes:
            tx.delete(root / name)
            print(f"removed {name}")
        for name, (data, mode) in plan.writes.items():
            target = root / name
            if target.is_dir():
                # A folder of dropped files makes room for a file.
                inner = [p for p in target.rglob("*") if p.is_dir()]
                for folder in [*sorted(inner, reverse=True), target]:
                    tx.prune(folder)
            tx.write(root / name, data, mode)
            print(f"written {name}")
        kept = set(kept_folders())
        for name in plan.deletes:
            for parent in PurePosixPath(name).parents:
                if parent.as_posix() in (".", *kept):
                    break
                if not tx.prune(root / parent):
                    break
        if plan.joined_folder:
            set_config("--local", "addon.joinedhookspath", plan.joined_folder)
        if plan.activate:
            activate(tx, root)
        if plan.deactivate:
            deactivate(root)
        if not entries_of(manifest):
            set_config("--local", "addon.keptdir", "")
        save_manifest(tx, root, manifest)
    except BaseException:
        tx.rollback()
        raise
    tx.finish()


def ask(plan: Plan) -> int:
    print("Nothing was changed. Answers needed:")
    print("\n".join(plan.questions))
    return NEEDS_ANSWERS


# GitHub settings


def gh(*args: str, body: object = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["gh", *args],
            input=None if body is None else json.dumps(body),
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        raise Failure("gh is missing: install it and run `gh auth login`.") from error


def gh_json(*args: str, body: object = None) -> Any:
    """The JSON a `gh` command answers with; None when it answers nothing."""
    result = gh(*args, body=body)
    if result.returncode:
        raise Failure(f"gh {' '.join(args)}: {result.stderr.strip()}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def origin_repo() -> tuple[str, bool]:
    """The `owner/name` of origin on GitHub, and whether it is a fork."""
    url = git("remote", "get-url", "origin", check=False)
    if not url:
        raise Failure("The repo has no origin remote.")
    found = gh_json("repo", "view", url, "--json", "isFork,nameWithOwner")
    return str(found["nameWithOwner"]), bool(found["isFork"])


def read_settings(slug: str, config: GitHubConfig) -> dict[str, Any]:
    found = gh_json("api", f"repos/{slug}")
    keys = ("default_branch", *config.settings)
    if any(found.get(key) is None for key in keys):
        raise Failure("GitHub hides the settings of the repo: admin access is needed.")
    return {key: found[key] for key in keys}


def read_rulesets(slug: str, config: GitHubConfig) -> list[Any] | None:
    """The rulesets with the addon's name, or None when the plan has none."""
    result = gh("api", f"repos/{slug}/rulesets?per_page=100")
    if result.returncode:
        if "Upgrade to GitHub" in result.stdout + result.stderr:
            return None
        raise Failure(f"Could not read the rulesets: {result.stderr.strip()}")
    name = config.ruleset["name"]
    return [found for found in json.loads(result.stdout) if found["name"] == name]


def own_rulesets(found: list[Any] | None) -> list[Any]:
    """Those that belong to the repo, not to its organization."""
    return [r for r in found or [] if r.get("source_type") != "Organization"]


def fingerprint(slug: str, rulesets: list[Any]) -> str | None:
    """A hash of what the rulesets enforce, or None without any."""
    keys = ("target", "enforcement", "conditions", "rules", "bypass_actors")
    found: list[Any] = []
    for ruleset in own_rulesets(rulesets):
        detail = gh_json("api", f"repos/{slug}/rulesets/{ruleset['id']}")
        found.append({key: detail.get(key) for key in keys})
    return sri(json.dumps(found, sort_keys=True).encode()) if found else None


def change_settings(slug: str, current: dict[str, Any], wanted: dict[str, Any]) -> None:
    changed = {key: value for key, value in wanted.items() if current[key] != value}
    if not changed:
        return
    gh_json("api", "-X", "PATCH", f"repos/{slug}", "--input", "-", body=changed)
    for key, value in changed.items():
        print(f"set {option_name(key)} to {json.dumps(value)}")


def option_name(key: str) -> str:
    return key.removeprefix("allow_").replace("_", "-")


def record_of(entry: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """The settings before the install and as it left them."""
    if entry is None:
        return None
    try:
        record = entry["github"]
        return dict(record["previous"]), dict(record["applied"])
    except (KeyError, TypeError, ValueError) as error:
        raise Failure(f"{MANIFEST} does not have the expected shape.") from error


def check_gitflow_repo(config: GitHubConfig) -> str:
    """Stops before any change when the repo is not ready. Returns its slug."""
    slug, fork = origin_repo()
    if fork:
        raise Failure("The repo is a fork.")
    git("fetch", "--quiet", "--prune", "origin")
    base, branch = config.base, config.branch
    if not has_ref(f"refs/remotes/origin/{base}"):
        raise Failure(f"GitHub has no {base} branch yet: push the first commit to it.")
    # Those commits would stay behind, on a branch that takes no direct ones.
    if has_ref(f"refs/heads/{base}") and git(
        "rev-list", f"refs/remotes/origin/{base}..refs/heads/{base}"
    ):
        raise Failure(f"The local {base} has commits that are not on GitHub.")
    if has_ref(f"refs/heads/{branch}") and not has_ref(f"refs/remotes/origin/{branch}"):
        raise Failure(f"{branch} exists only on this machine: push it first.")
    return slug


def has_ref(ref: str) -> bool:
    return bool(git("rev-parse", "--verify", "--quiet", ref, check=False))


def check_out_branch(config: GitHubConfig) -> None:
    """Creates the branch on GitHub when it is missing, and switches to it."""
    base, branch = config.base, config.branch
    if not has_ref(f"refs/remotes/origin/{branch}"):
        source = f"refs/remotes/origin/{base}"
        git("push", "--quiet", "origin", f"{source}:refs/heads/{branch}")
        print(f"created {branch} from {base}")
    if has_ref(f"refs/heads/{branch}"):
        git("switch", "--quiet", branch)
    else:
        git("switch", "--quiet", "--track", "-c", branch, f"origin/{branch}")


def save_entry(root: Path, name: str, entry: dict[str, Any] | None) -> None:
    """Records the addon in addons.json, or takes it out."""
    manifest = read_manifest(root)
    entries = entries_of(manifest)
    if entry is None:
        entries.pop(name, None)
    else:
        entries[name] = entry
    save_manifest(Transaction(), root, with_entries(manifest, entries))


def install_github(root: Path, name: str, version: str, config: GitHubConfig) -> int:
    entries_of(read_manifest(root))
    slug = check_gitflow_repo(config)
    current = read_settings(slug, config)
    rulesets = read_rulesets(slug, config)
    check_out_branch(config)
    record = record_of(entries_of(read_manifest(root)).get(name))
    wanted = {"default_branch": config.branch, **config.settings}
    previous, applied = record or (current, {**wanted, "ruleset": None})

    def save(applied: dict[str, Any]) -> None:
        github = {"previous": previous, "applied": applied}
        entry = {"version": version, "files": {}, "github": github}
        save_entry(root, name, entry)

    # Recorded before the first change, so that a failure can still be undone.
    save(applied)
    try:
        change_settings(slug, current, wanted)
        ruleset = config.ruleset["name"]
        if rulesets is None:
            print(
                f"skipped the ruleset {ruleset}: it needs a public repo or a paid plan"
            )
        elif not rulesets:
            path = f"repos/{slug}/rulesets"
            gh_json("api", "-X", "POST", path, "--input", "-", body=config.ruleset)
            print(f"added the ruleset {ruleset}")
            rulesets = read_rulesets(slug, config)
        save({**wanted, "ruleset": fingerprint(slug, rulesets or [])})
    except Failure as error:
        raise Failure(
            f"{error}\nGitHub may be partly configured: run `install` again to "
            "finish, or `remove` to go back."
        ) from error
    git("remote", "set-head", "origin", config.branch)
    print(f"on {config.branch}, the default branch")
    return 0


def remove_github(
    root: Path, name: str, config: GitHubConfig, answers: Answers, confirmed: bool
) -> int:
    record = record_of(entries_of(read_manifest(root)).get(name))
    slug, _ = origin_repo()
    current = read_settings(slug, config)
    rulesets = own_rulesets(read_rulesets(slug, config))
    previous, applied = record or ({}, {})
    wanted: dict[str, Any] = {
        "default_branch": config.base,
        **{key: previous[key] for key in config.settings if key in previous},
    }
    questions: list[str] = []
    for key, value in list(wanted.items()):
        option, now = option_name(key), current[key]
        if not record or now in (value, applied.get(key)):
            continue
        if option in answers.keep:
            del wanted[key]
        elif option not in answers.restore:
            questions.append(
                f"option {option}: it is {json.dumps(now)}, install left it "
                f"{json.dumps(applied.get(key))}, remove sets {json.dumps(value)}"
            )
    doomed = rulesets
    if record and rulesets and fingerprint(slug, rulesets) != applied.get("ruleset"):
        if "ruleset" in answers.keep:
            doomed = []
        elif "ruleset" not in answers.restore:
            questions.append(
                f"option ruleset: {config.ruleset['name']} is not as install left "
                "it, remove deletes it"
            )
    if not record:
        if current["default_branch"] == config.base and not rulesets:
            raise Failure(f"Nothing of the addon {name} is in this repo.")
        if not confirmed:
            print("Nothing was changed: there is no record of this addon.")
            if current["default_branch"] != config.base:
                print(f"would-remove default branch {current['default_branch']}")
            if rulesets:
                print(f"would-remove ruleset {config.ruleset['name']}")
            return NEEDS_ANSWERS
    if questions:
        return ask(Plan(questions=questions))
    change_settings(slug, current, wanted)
    for ruleset in doomed:
        gh_json("api", "-X", "DELETE", f"repos/{slug}/rulesets/{ruleset['id']}")
        print(f"removed the ruleset {ruleset['name']}")
    if wanted.get("default_branch") == config.base:
        git("remote", "set-head", "origin", config.base, check=False)
    save_entry(root, name, None)
    print(f"{config.branch} is still there: no branch was deleted")
    return 0


def chosen_languages(
    name: str, addon: Addon, entry: dict[str, Any], chosen: set[str]
) -> list[str]:
    """Those already installed plus those chosen now: none is ever taken out."""
    if chosen and not addon.languages:
        raise Failure(f"The addon {name} has no languages to choose.")
    unknown = sorted(chosen - set(addon.languages))
    if unknown:
        raise Failure(f"The addon {name} does not support {', '.join(unknown)}.")
    installed = cast("list[str]", entry.get("languages", []))
    return sorted((chosen | set(installed)) & set(addon.languages))


def install(root: Path, name: str, answers: Answers, chosen: set[str]) -> int:
    addon = load_addon(name)
    if not addon:
        raise Failure(f"There is no addon named {name}.")
    entry: dict[str, Any] = entries_of(read_manifest(root)).get(name, {})
    languages = chosen_languages(name, addon, entry, chosen)
    if addon.languages and not languages:
        return ask(Plan(questions=[f"language {each}" for each in addon.languages]))
    shipped = addon.files(languages)
    if addon.github:
        return install_github(root, name, addon.version, addon.github)
    manifest = read_manifest(root)
    entries = entries_of(manifest)
    had_hooks = bool(used_events(root, entries))
    old = cast("dict[str, str]", entry.get("files", {}))
    plan = Plan()
    files: dict[str, str] = {}
    # Dropped files go first: a new file can take the place of their folder.
    for path, recorded in old.items():
        if path not in shipped:
            if not plan_delete(plan, root, path, recorded, answers):
                files[path] = recorded
    for path, new in shipped.items():
        recorded = plan_write(plan, root, path, new, old.get(path), answers)
        if recorded:
            files[path] = recorded
    chosen_entry = {"languages": languages} if languages else {}
    entries[name] = {"version": addon.version, **chosen_entry, "files": files}
    events = used_events(root, entries)
    if any(hook_event(path) for path in shipped):
        events |= {e for e in map(hook_event, shipped) if e}
        if not (is_active(root) and has_dispatchers(root)):
            plan.activate = True
            setting = hooks_setting(root)
            if setting and is_outside(root, setting):
                print(f"will remove core.hooksPath={setting.value} from {setting.file}")
            plan_previous_hooks(plan, root, events, answers)
        plan_shared(plan, root, events, answers)
    if had_hooks:
        plan_unused_hooks(plan, root, entries, answers)
    if plan.questions:
        return ask(plan)
    apply(root, plan, with_entries(manifest, entries))
    return 0


def remove(root: Path, name: str, answers: Answers, confirmed: bool) -> int:
    addon = load_addon(name)
    if addon and addon.github:
        return remove_github(root, name, addon.github, answers, confirmed)
    manifest = read_manifest(root)
    entries = entries_of(manifest)
    recorded = name in entries
    if not recorded:
        # Deduced from what the addon ships and the repo holds.
        files = {
            path: sri(data)
            for path, (data, _) in (addon.files() if addon else {}).items()
            if (root / path).is_file()
        }
        if not files:
            raise Failure(f"Nothing of the addon {name} is in this repo.")
        entries[name] = {"version": "", "files": files}
    had_hooks = bool(used_events(root, entries))
    files = cast("dict[str, str]", entries.pop(name)["files"])
    plan = Plan()
    for path, expected in files.items():
        plan_delete(plan, root, path, expected, answers)
    plan_own_folder(plan, root, name, files, answers)
    if had_hooks:
        # Without a record, scripts nobody accounts for keep the hooks alive.
        others = [
            script
            for script in (root / HOOKS).glob("*.d/*")
            if script.name != "previous"
            and script.relative_to(root).as_posix() not in files
        ]
        if recorded or not others:
            plan_unused_hooks(plan, root, entries, answers)
    if not recorded and not confirmed:
        print("Nothing was changed: there is no record of this addon.")
        for path in files:
            print(f"would-remove {path}")
        for path in [*plan.discards, *plan.deletes]:
            if path not in files:
                print(f"would-remove {path}")
        if plan.deactivate and is_active(root):
            print("would-remove core.hooksPath")
        return NEEDS_ANSWERS
    if plan.questions:
        return ask(plan)
    apply(root, plan, with_entries(manifest, entries))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("install", "remove"))
    parser.add_argument("name")
    flags = ("--overwrite", "--delete", "--keep", "--join", "--replace", "--restore")
    for flag in flags:
        parser.add_argument(flag, action="append", default=[])
    parser.add_argument("--language", action="append", default=[])
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    name = str(args.name)
    answers = Answers(
        accept=set(cast("list[str]", args.overwrite + args.delete)),
        keep=set(cast("list[str]", args.keep)),
        join=set(cast("list[str]", args.join)),
        replace=set(cast("list[str]", args.replace)),
        restore=set(cast("list[str]", args.restore)),
    )
    try:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name == "previous":
            raise Failure(f"{name} is not a valid addon name.")
        top = git("rev-parse", "--show-toplevel", check=False)
        root = Path.cwd().resolve()
        if not top or Path(top).resolve() != root:
            raise Failure("Run from the root of a Git repo.")
        if args.command == "install":
            chosen = set(cast("list[str]", args.language))
            return install(root, name, answers, chosen)
        return remove(root, name, answers, cast("bool", args.yes))
    except (Failure, OSError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
