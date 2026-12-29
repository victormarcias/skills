"""Tests of addon.py, on temporary repos and a temporary global Git config."""

from __future__ import annotations

import ast
import base64
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any, cast
from unittest import mock

TESTS = Path(__file__).resolve().parent
SKILL = TESTS.parent
ROOT = SKILL.parent
DEMO = "scripts/demo/check.sh"
DEMO_HOOK = ".githooks/pre-commit.d/demo"


def load(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("addon_under_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run(cwd: Path, *command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True)


def git(cwd: Path, *args: str) -> str:
    result = run(cwd, "git", *args)
    if result.returncode:
        raise AssertionError(f"git {args}: {result.stderr}")
    return result.stdout.strip()


def put(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)


def hook(label: str) -> str:
    """A hook that logs its name, arguments and input inside the Git folder."""
    return (
        "#!/bin/sh\n"
        'log="$(git rev-parse --git-common-dir)/ran"\n'
        f'echo "{label} $*" >>"$log"\n'
        '[ -t 0 ] || cat >>"$log"\n'
    )


class Case(unittest.TestCase):
    """A repo, a copy of the skill and a Git configuration, all temporary."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name).resolve()
        self.global_config = self.tmp / "home" / ".gitconfig"
        put(self.global_config, "[init]\n\tdefaultBranch = main\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            HOME=str(self.tmp / "home"),
            XDG_CONFIG_HOME=str(self.tmp / "home"),
            GIT_CONFIG_GLOBAL=str(self.global_config),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.com",
        )
        patched = mock.patch.dict(os.environ, env, clear=True)
        patched.start()
        self.addCleanup(patched.stop)
        self.skill = self.tmp / "skill"
        self.skill.mkdir()
        shutil.copy(SKILL / "addon.py", self.skill)
        shutil.copytree(TESTS / "fixtures" / "demo", self.skill / "addons" / "demo")
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        put(self.repo / "app.txt", "app\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "first")

    def addon(
        self,
        *args: str,
        code: int = 0,
    ) -> str:
        script = str(self.skill / "addon.py")
        result = run(self.repo, sys.executable, "-I", "-B", script, *args)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        return output

    def make(self, name: str, files: dict[str, str], version: str = "1.0.0") -> None:
        folder = self.skill / "addons" / name
        shutil.rmtree(folder, ignore_errors=True)
        put(folder / "addon.json", json.dumps({"version": version}))
        for path, text in files.items():
            put(folder / "template" / path, text)

    def manifest(self) -> dict[str, Any]:
        text = (self.repo / "addons.json").read_text(encoding="utf-8")
        return cast("dict[str, Any]", json.loads(text))

    def state(self) -> tuple[dict[str, object], str, str]:
        """Every file and folder, plus the Git configuration."""
        tree: dict[str, object] = {}
        for path in sorted(self.repo.rglob("*")):
            name = path.relative_to(self.repo).as_posix()
            if name == ".git" or name.startswith(".git/"):
                continue
            mode = stat.S_IMODE(path.stat().st_mode)
            tree[name] = (mode, path.read_bytes() if path.is_file() else None)
        local = git(self.repo, "config", "--local", "--list")
        return tree, local, self.global_config.read_text(encoding="utf-8")

    def hooks_path(self) -> str:
        return run(self.repo, "git", "config", "core.hooksPath").stdout.strip()

    def commit(self, repo: Path | None = None) -> int:
        repo = repo or self.repo
        return run(repo, "git", "commit", "--allow-empty", "-qm", "x").returncode

    def ran(self, repo: Path | None = None) -> str:
        log = (repo or self.repo) / ".git" / "ran"
        text = log.read_text(encoding="utf-8") if log.is_file() else ""
        log.unlink(missing_ok=True)
        return text


class InstallTest(Case):
    def test_records_files_with_version_and_sri_hashes(self) -> None:
        self.addon("install", "demo")
        files: dict[str, str] = {}
        for name in (DEMO_HOOK, DEMO):
            data = (self.skill / "addons" / "demo" / "template" / name).read_bytes()
            self.assertEqual((self.repo / name).read_bytes(), data)
            digest = base64.b64encode(hashlib.sha256(data).digest()).decode()
            files[name] = f"sha256-{digest}"
        self.assertEqual(
            self.manifest(),
            {
                "victormarcias": {
                    "schemaVersion": 1,
                    "source": "https://github.com/victormarcias/skills",
                    "addons": {"demo": {"version": "1.0.0", "files": files}},
                }
            },
        )

    def test_twice_is_the_same_as_once(self) -> None:
        self.addon("install", "demo")
        once = self.state()
        self.addon("install", "demo")
        self.assertEqual(self.state(), once)

    def test_keeps_other_namespaces_and_addons(self) -> None:
        other = {"someone": {"kept": [1, 2]}}
        put(self.repo / "addons.json", json.dumps(other))
        self.make("plain", {"plain.txt": "plain\n"})
        self.addon("install", "plain")
        entry = self.manifest()["victormarcias"]["addons"]["plain"]
        self.addon("install", "demo")
        self.addon("remove", "demo")
        manifest = self.manifest()
        self.assertEqual(manifest["someone"], other["someone"])
        self.assertEqual(manifest["victormarcias"]["addons"], {"plain": entry})
        self.addon("remove", "plain")
        self.assertEqual(self.manifest(), other)

    def test_update_replaces_and_drops_intact_files(self) -> None:
        self.make("plain", {"a.txt": "one\n", "old/b.txt": "b\n"})
        self.addon("install", "plain")
        self.make("plain", {"a.txt": "two\n"}, "2.0.0")
        self.addon("install", "plain")
        self.assertEqual((self.repo / "a.txt").read_text(), "two\n")
        self.assertFalse((self.repo / "old").exists())
        entry = self.manifest()["victormarcias"]["addons"]["plain"]
        self.assertEqual((entry["version"], list(entry["files"])), ("2.0.0", ["a.txt"]))

    def test_update_asks_about_each_modified_file(self) -> None:
        self.make("plain", {"a.txt": "one\n", "b.txt": "b\n", "c.txt": "c\n"})
        self.addon("install", "plain")
        put(self.repo / "a.txt", "mine\n")
        put(self.repo / "b.txt", "mine too\n")
        self.make("plain", {"a.txt": "two\n", "c.txt": "new\n"}, "2.0.0")
        before = self.state()
        output = self.addon("install", "plain", code=3)
        for text in ("modified a.txt", "-mine", "+two", "modified b.txt"):
            self.assertIn(text, output)
        self.assertEqual(self.state(), before)
        self.addon("install", "plain", "--overwrite", "a.txt", code=3)
        self.assertEqual(self.state(), before)
        self.addon("install", "plain", "--overwrite", "a.txt", "--keep", "b.txt")
        self.assertEqual((self.repo / "a.txt").read_text(), "two\n")
        self.assertEqual((self.repo / "b.txt").read_text(), "mine too\n")

    def test_update_swaps_files_and_folders(self) -> None:
        self.make("plain", {"a": "file\n", "b/c/d": "nested\n"})
        self.addon("install", "plain")
        self.make("plain", {"a/c/d": "nested\n", "b": "file\n"}, "2.0.0")
        self.addon("install", "plain")
        self.assertEqual((self.repo / "a" / "c" / "d").read_text(), "nested\n")
        self.assertEqual((self.repo / "b").read_text(), "file\n")

    def test_asks_before_overwriting_a_file_it_did_not_write(self) -> None:
        put(self.repo / DEMO, "mine\n")
        before = self.state()
        output = self.addon("install", "demo", code=3)
        for text in (f"existing {DEMO}", "-mine", "will not bring", "not committed"):
            self.assertIn(text, output)
        self.assertEqual(self.state(), before)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "mine")
        self.assertNotIn("not committed", self.addon("install", "demo", code=3))
        self.addon("install", "demo", "--overwrite", DEMO)
        self.addon("remove", "demo")
        self.assertFalse((self.repo / DEMO).exists())

    def test_fails_cleanly_on_a_malformed_addon_json(self) -> None:
        before = self.state()
        for text in ("{", "[]", "{}"):
            with self.subTest(text=text):
                put(self.skill / "addons" / "demo" / "addon.json", text)
                output = self.addon("install", "demo", code=1)
                self.assertEqual(output, "The addon.json of demo is not valid.\n")
                self.assertEqual(self.state(), before)

    def test_requires_a_semver_version(self) -> None:
        before = self.state()
        for version in ("1.0", "v1.0.0", "latest", "01.0.0", "1.0.0-", "1.0.0\n"):
            with self.subTest(version=version):
                self.make("plain", {"plain.txt": "plain\n"}, version)
                output = self.addon("install", "plain", code=1)
                self.assertEqual(output, "The addon.json of plain is not valid.\n")
                self.assertEqual(self.state(), before)
        for version in ("0.1.0", "10.20.30", "1.0.0-rc.1", "1.0.0+build.5"):
            with self.subTest(version=version):
                self.make("plain", {"plain.txt": "plain\n"}, version)
                self.addon("install", "plain")


class RemoveTest(Case):
    def test_leaves_the_repo_as_it_was(self) -> None:
        (self.repo / "scripts").mkdir()
        for previous in ("", "my-hooks"):
            with self.subTest(previous=previous):
                if previous:
                    git(self.repo, "config", "core.hooksPath", previous)
                before = self.state()
                self.addon("install", "demo")
                self.addon("remove", "demo")
                self.assertEqual(self.state(), before)

    def test_leaves_a_previous_addons_json_byte_for_byte(self) -> None:
        self.make("plain", {"plain.txt": "plain\n"})
        path = self.repo / "addons.json"
        for previous in (
            "{}",
            "{}\n",
            "{ }\n",
            "{\r\n}\r\n",
            '{"someone": 1}\n',
            '{\n    "someone": {"kept": [1,2]},\n    "other": "\\u00e9"\n}',
        ):
            with self.subTest(previous=previous):
                path.write_bytes(previous.encode())
                path.chmod(0o600)
                before = self.state()
                self.addon("install", "demo")
                self.addon("install", "plain")
                self.addon("remove", "demo")
                self.addon("remove", "plain")
                self.assertEqual(self.state(), before)

    def test_leaves_a_reformatted_entry_of_another_addon(self) -> None:
        self.make("plain", {"plain.txt": "plain\n"})
        self.addon("install", "plain")
        put(self.repo / "addons.json", json.dumps(self.manifest()))
        before = self.state()
        self.addon("install", "demo")
        self.addon("remove", "demo")
        self.assertEqual(self.state(), before)

    def test_asks_about_each_modified_file(self) -> None:
        self.addon("install", "demo")
        put(self.repo / DEMO, "mine\n")
        put(self.repo / DEMO_HOOK, "mine\n")
        before = self.state()
        output = self.addon("remove", "demo", code=3)
        self.assertIn(f"modified {DEMO}", output)
        self.assertIn(f"modified {DEMO_HOOK}", output)
        self.addon("remove", "demo", "--delete", DEMO, code=3)
        self.assertEqual(self.state(), before)
        self.addon("remove", "demo", "--delete", DEMO, "--keep", DEMO_HOOK)
        self.assertFalse((self.repo / DEMO).exists())
        self.assertEqual((self.repo / DEMO_HOOK).read_text(), "mine\n")

    def test_empties_the_folder_of_its_scripts(self) -> None:
        put(self.repo / ".gitignore", "node_modules/\n")
        put(self.repo / "scripts" / "mine.sh", "mine\n")
        before = self.state()
        self.addon("install", "demo")
        own = self.repo / "scripts" / "demo"
        put(own / "node_modules" / "a" / "b.js", "generated\n")
        put(own / ".cache" / ".gitignore", "*\n")
        put(own / ".cache" / "data", "generated\n")
        self.addon("remove", "demo")
        self.assertEqual(self.state(), before)

    def test_asks_about_files_it_did_not_write_in_its_folder(self) -> None:
        self.addon("install", "demo")
        own = self.repo / "scripts" / "demo"
        put(own / "notes" / "mine.txt", "mine\n")
        put(own / "other.txt", "other\n")
        before = self.state()
        output = self.addon("remove", "demo", code=3)
        self.assertIn("extra scripts/demo/notes", output)
        self.assertIn("extra scripts/demo/other.txt", output)
        self.assertEqual(self.state(), before)
        answers = ("--keep", "scripts/demo/notes", "--delete", "scripts/demo/other.txt")
        self.addon("remove", "demo", *answers)
        left = [p.name for p in own.rglob("*")]
        self.assertEqual(sorted(left), ["mine.txt", "notes"])

    def test_leaves_a_folder_with_its_name_that_is_not_its_own(self) -> None:
        self.make("plain", {"plain.txt": "plain\n"})
        put(self.repo / "scripts" / "plain" / "mine.txt", "mine\n")
        before = self.state()
        self.addon("install", "plain")
        self.addon("remove", "plain")
        self.assertEqual(self.state(), before)

    def test_without_a_record_lists_and_waits(self) -> None:
        clean = self.state()
        self.addon("install", "demo")
        (self.repo / "addons.json").unlink()
        before = self.state()
        output = self.addon("remove", "demo", code=3)
        for name in (DEMO, DEMO_HOOK, ".githooks/pre-commit", "core.hooksPath"):
            self.assertIn(f"would-remove {name}", output)
        self.assertEqual(self.state(), before)
        self.addon("remove", "demo", "--yes")
        self.assertEqual(self.state()[0], clean[0])
        self.assertEqual(self.hooks_path(), "")


class HooksTest(Case):
    def test_folder_lives_while_an_addon_needs_it(self) -> None:
        self.make("plain", {"plain.txt": "plain\n"})
        self.addon("install", "plain")
        self.assertFalse((self.repo / ".githooks").exists())
        self.assertEqual(self.hooks_path(), "")
        self.make("other", {".githooks/pre-commit.d/other": hook("other")})
        self.addon("install", "demo")
        self.addon("install", "other")
        self.assertEqual(self.hooks_path(), ".githooks")
        self.assertEqual(self.commit(), 0)
        self.assertIn("demo", self.ran())
        self.addon("remove", "demo")
        self.assertFalse((self.repo / DEMO_HOOK).exists())
        self.assertEqual(self.commit(), 0)
        self.assertEqual(self.ran(), "other \n")
        self.addon("remove", "other")
        self.assertFalse((self.repo / ".githooks").exists())
        self.assertEqual(self.hooks_path(), "")

    def test_a_clone_needs_only_the_command_of_the_readme(self) -> None:
        self.addon("install", "demo")
        readme = (self.repo / ".githooks" / "README.md").read_text()
        command = "git config core.hooksPath .githooks"
        self.assertIn(command, readme)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "addon")
        clone = self.tmp / "clone"
        git(self.tmp, "clone", "-q", str(self.repo), str(clone))
        shutil.rmtree(self.skill)
        git(clone, *command.split()[1:])
        self.assertEqual(self.commit(clone), 0)
        self.assertEqual(self.ran(clone), "demo\n")

    def test_runs_every_script_with_arguments_and_input(self) -> None:
        for event in ("pre-commit", "pre-push"):
            with self.subTest(event=event):
                folder = f".githooks/{event}.d"
                files = {
                    f"{folder}/a": hook("a") + "exit 1\n",
                    f"{folder}/b": hook("b"),
                }
                self.make("two", files)
                self.addon("install", "two")
                result = subprocess.run(
                    [f".githooks/{event}", "origin", "url"],
                    cwd=self.repo,
                    input="ref line\n",
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                expected = "a origin url\nref line\nb origin url\nref line\n"
                self.assertEqual(self.ran(), expected)
                self.addon("remove", "two")

    def check_previous_hooks(self, folder: str) -> None:
        """Joins commit-msg, replaces pre-commit, then goes back."""
        put(self.repo / folder / "pre-commit", hook("old-pre"), 0o700)
        put(self.repo / folder / "commit-msg", hook("old-msg"), 0o775)
        before = self.state()
        output = self.addon("install", "demo", code=3)
        self.assertIn("hook pre-commit", output)
        self.assertIn("hook commit-msg", output)
        self.addon("install", "demo", "--join", "commit-msg", code=3)
        self.assertEqual(self.state(), before)
        answers = ("--join", "commit-msg", "--replace", "pre-commit")
        self.addon("install", "demo", *answers)
        self.assertEqual(self.commit(), 0)
        log = self.ran()
        self.assertIn("demo", log)
        self.assertIn("old-msg", log)
        self.assertNotIn("old-pre", log)
        kept = folder if folder != ".githooks" else ".githooks/previous"
        self.assertTrue((self.repo / kept / "pre-commit").is_file())
        self.addon("remove", "demo")
        self.assertEqual(self.state(), before)
        self.assertEqual(self.commit(), 0)
        self.assertIn("old-pre", self.ran())

    def test_previous_hooks_in_the_git_folder(self) -> None:
        self.check_previous_hooks(".git/hooks")

    def test_previous_hooks_in_the_repo_hooks_path(self) -> None:
        git(self.repo, "config", "core.hooksPath", "my-hooks")
        self.check_previous_hooks("my-hooks")

    def test_previous_hooks_in_the_hooks_folder_itself(self) -> None:
        git(self.repo, "config", "core.hooksPath", ".githooks")
        self.check_previous_hooks(".githooks")

    def test_a_replaced_hook_in_the_hooks_folder_stays_out(self) -> None:
        git(self.repo, "config", "core.hooksPath", ".githooks")
        put(self.repo / ".githooks" / "commit-msg", hook("old-msg"), 0o755)
        before = self.state()
        self.addon("install", "demo", "--replace", "commit-msg")
        once = self.state()
        self.addon("install", "demo", "--replace", "commit-msg")
        self.assertEqual(self.state(), once)
        self.make("other", {".githooks/pre-commit.d/other": hook("other")})
        self.addon("install", "other")
        self.assertEqual(self.commit(), 0)
        self.assertNotIn("old-msg", self.ran())
        self.addon("remove", "other")
        self.addon("remove", "demo")
        self.assertEqual(self.state(), before)

    def test_a_hook_script_already_there_survives_remove(self) -> None:
        script = self.skill / "addons" / "demo" / "template" / DEMO_HOOK
        put(self.repo / DEMO_HOOK, script.read_text(), 0o755)
        before = self.state()
        self.addon("install", "demo")
        once = self.state()
        self.addon("install", "demo")
        self.assertEqual(self.state(), once)
        self.make("plain", {"plain.txt": "plain\n"})
        self.addon("install", "plain")
        self.addon("remove", "plain")
        self.assertEqual(self.state(), once)
        self.addon("remove", "demo")
        self.assertEqual(self.state(), before)

    def test_install_again_after_losing_the_record(self) -> None:
        git(self.repo, "config", "core.hooksPath", "my-hooks")
        self.addon("install", "demo")
        (self.repo / "addons.json").unlink()
        self.addon("install", "demo")
        self.addon("remove", "demo")
        self.assertEqual(self.hooks_path(), "my-hooks")
        self.assertFalse((self.repo / ".githooks" / "pre-commit").exists())
        self.assertTrue((self.repo / DEMO_HOOK).is_file())

    def test_previous_hooks_outside_the_repo(self) -> None:
        outside = self.tmp / "elsewhere"
        put(outside / "pre-commit", hook("outside"), 0o755)
        git(self.repo, "config", "core.hooksPath", str(outside))
        self.addon("install", "demo", "--join", "pre-commit")
        self.assertEqual(self.commit(), 0)
        self.assertIn("outside", self.ran())


class OutsideHooksPathTest(Case):
    def setting(self, kind: str) -> Path:
        """Sets core.hooksPath from outside the repo. Returns its file."""
        value = self.tmp / "shared"
        put(value / "pre-commit", hook("shared"), 0o755)
        section = f"[core]\n\thooksPath = {value}\n[user]\n\tname = Kept\n"
        if kind == "global":
            put(self.global_config, section)
            return self.global_config
        extra = self.tmp / "home" / "extra"
        put(extra, section)
        head = "include" if kind == "include" else f'includeIf "gitdir:{self.repo}/"'
        put(self.global_config, f"[{head}]\n\tpath = {extra}\n")
        return extra

    def listed(self, file: Path) -> str:
        return git(self.repo, "config", "--file", str(file), "--list")

    def test_only_that_key_is_taken_out_for_good(self) -> None:
        for kind in ("global", "include", "includeIf"):
            with self.subTest(kind=kind):
                file = self.setting(kind)
                value = self.hooks_path()
                self.assertTrue(value)
                rest = [
                    line
                    for line in self.listed(file).splitlines()
                    if not line.startswith("core.hookspath=")
                ]
                self.make("plain", {"plain.txt": "plain\n"})
                self.addon("install", "plain")
                self.addon("remove", "plain")
                self.assertEqual(self.hooks_path(), value)
                output = self.addon("install", "demo")
                self.assertIn(f"removing core.hooksPath={value} from {file}", output)
                self.assertEqual(self.listed(file).splitlines(), rest)
                self.addon("remove", "demo")
                self.assertEqual(self.listed(file).splitlines(), rest)
                self.assertEqual(self.hooks_path(), "")
                self.assertEqual(
                    (self.tmp / "shared" / "pre-commit").read_text(), hook("shared")
                )


class FailureTest(Case):
    def fail_midway(self, function: str, *args: str) -> None:
        """Runs the command, failing when it gets to the function."""
        module = load(self.skill / "addon.py")
        main = cast("Callable[[list[str]], int]", module.__dict__["main"])
        here = Path.cwd()
        os.chdir(self.repo)
        try:
            with mock.patch.object(module, function, side_effect=OSError("boom")):
                self.assertEqual(main(list(args)), 1)
        finally:
            os.chdir(here)

    def test_install_update_and_remove_undo_everything(self) -> None:
        git(self.repo, "config", "core.hooksPath", "my-hooks")
        put(self.repo / "addons.json", '{"someone": 1}\n', 0o600)
        before = self.state()
        for function in ("save_manifest", "activate"):
            self.fail_midway(function, "install", "demo")
            self.assertEqual(self.state(), before)
        self.addon("install", "demo")
        installed = self.state()
        put(self.skill / "addons" / "demo" / "template" / DEMO, "#!/bin/sh\n")
        put(self.skill / "addons" / "demo" / "template" / "new" / "file", "new\n")
        self.fail_midway("save_manifest", "install", "demo")
        self.assertEqual(self.state(), installed)
        for function in ("save_manifest", "deactivate"):
            self.fail_midway(function, "remove", "demo")
            self.assertEqual(self.state(), installed)

    def test_undoes_an_update_that_swaps_files_and_folders(self) -> None:
        self.make("plain", {"a": "file\n", "b/c/d": "nested\n"})
        self.addon("install", "plain")
        before = self.state()
        self.make("plain", {"a/c/d": "nested\n", "b": "file\n"}, "2.0.0")
        self.fail_midway("save_manifest", "install", "plain")
        self.assertEqual(self.state(), before)

    def test_undoes_a_remove_that_took_generated_files(self) -> None:
        self.addon("install", "demo")
        put(self.repo / ".gitignore", "node_modules/\n")
        put(self.repo / "scripts" / "demo" / "node_modules" / "a.js", "generated\n")
        before = self.state()
        self.fail_midway("save_manifest", "remove", "demo")
        self.assertEqual(self.state(), before)

    def test_an_outside_hooks_path_comes_back(self) -> None:
        put(self.global_config, "[core]\n\thooksPath = /somewhere\n")
        before = self.state()
        self.fail_midway("save_manifest", "install", "demo")
        self.assertEqual(self.state(), before)


class PathTest(Case):
    def refused(self, *args: str) -> None:
        """The command fails, leaving the outside folder and Git as they were."""
        outside = self.tmp / "outside"
        outside.mkdir(exist_ok=True)

        def seen() -> dict[str, bytes]:
            found = sorted(outside.rglob("*"))
            return {str(p): p.read_bytes() if p.is_file() else b"" for p in found}

        before = (seen(), git(self.repo, "config", "--local", "--list"))
        self.addon(*args, code=1)
        after = (seen(), git(self.repo, "config", "--local", "--list"))
        self.assertEqual(after, before)

    def test_refuses_unsafe_recorded_paths(self) -> None:
        put(self.tmp / "outside", "kept\n")
        digest = base64.b64encode(hashlib.sha256(b"kept\n").digest()).decode()
        self.make("plain", {"plain.txt": "plain\n"})
        for name in (
            "../outside",
            "..\\outside",
            str(self.tmp / "outside"),
            "C:outside",
            "a/C:/outside",
            ".. /outside",
            ".git/config",
            ".GIT/config",
            "",
        ):
            entry = {"version": "1.0.0", "files": {name: f"sha256-{digest}"}}
            space = {"schemaVersion": 1, "addons": {"plain": entry}}
            put(self.repo / "addons.json", json.dumps({"victormarcias": space}))
            for command in ("install", "remove"):
                with self.subTest(name=name, command=command):
                    output = self.addon(command, "plain", code=1)
                    self.assertIn("unsafe path", output)
                    self.assertEqual((self.tmp / "outside").read_text(), "kept\n")

    def test_refuses_symlinked_folders(self) -> None:
        outside = self.tmp / "outside"
        outside.mkdir()
        for name in (".githooks", "scripts", ".githooks/pre-commit.d"):
            with self.subTest(name=name):
                link = self.repo / name
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(outside, target_is_directory=True)
                self.refused("install", "demo")
                link.unlink()
                self.assertFalse((self.repo / "addons.json").exists())

    def test_refuses_a_symlinked_addons_json(self) -> None:
        put(self.tmp / "outside" / "addons.json", "{}\n")
        link = self.repo / "addons.json"
        for target in ("addons.json", "missing.json"):
            with self.subTest(target=target):
                link.symlink_to(self.tmp / "outside" / target)
                self.refused("install", "demo")
                link.unlink()

    def test_refuses_to_remove_through_a_symlink(self) -> None:
        self.addon("install", "demo")
        (self.tmp / "outside").mkdir()
        (self.repo / "scripts").rename(self.tmp / "outside" / "scripts")
        (self.repo / "scripts").symlink_to(self.tmp / "outside" / "scripts")
        self.refused("remove", "demo")
        self.assertTrue((self.repo / DEMO_HOOK).is_file())

    def test_refuses_to_move_previous_hooks_through_a_symlink(self) -> None:
        (self.tmp / "outside").mkdir()
        git(self.repo, "config", "core.hooksPath", ".githooks")
        put(self.repo / ".githooks" / "commit-msg", hook("old"), 0o755)
        (self.repo / ".githooks" / "previous").symlink_to(self.tmp / "outside")
        self.refused("install", "demo", "--join", "commit-msg")


class IndependenceTest(Case):
    def test_works_without_the_skill(self) -> None:
        self.addon("install", "demo")
        for path in self.repo.rglob("*"):
            if path.is_file() and ".git" not in path.parts:
                text = path.read_text()
                for absent in (str(self.tmp), str(ROOT), "addon.py", "/addon"):
                    if path.name != "addons.json":
                        self.assertNotIn(absent, text)
        self.skill.rename(self.tmp / "gone")
        self.assertEqual(self.commit(), 0)
        self.assertEqual(self.ran(), "demo\n")


def base_commit(folder: Path) -> str:
    """Where the branch left main: HEAD when on main, or when there is no main."""
    found = run(folder, "git", "merge-base", "HEAD", "main")
    return "HEAD" if found.returncode else found.stdout.strip()


def committed_files(folder: Path, commit: str) -> dict[str, tuple[bool, str]]:
    shipped = ("template", "languages")
    listed = git(folder, "ls-tree", "-r", "-z", commit, "--", *shipped)
    found: dict[str, tuple[bool, str]] = {}
    for line in filter(None, listed.split("\0")):
        info, name = line.split("\t", 1)
        mode, _, blob = info.split()
        found[name] = (mode == "100755", blob)
    return found


def semver(text: str) -> tuple[list[int], bool, list[tuple[bool, int, str]]]:
    """The precedence of the version, as SemVer 2.0.0 orders it."""
    # Build metadata does not count, and a pre-release comes before its release
    version = str(json.loads(text)["version"]).split("+")[0]
    core, dash, pre = version.partition("-")
    # Numbers compare by value and come before words
    parts = [
        (not part.isdigit(), int(part) if part.isdigit() else 0, part)
        for part in (pre.split(".") if dash else [])
    ]
    return [int(part) for part in core.split(".")], not dash, parts


def unbumped(skill: Path) -> list[str] | None:
    """Addons whose files differ from the base of the branch without a higher
    version, or None when there is no Git history to compare with."""
    if run(skill, "git", "rev-parse", "--verify", "HEAD").returncode:
        return None
    payload = load(SKILL / "addon.py").__dict__["payload"]
    base = base_commit(skill)
    found: list[str] = []
    for manifest in sorted(skill.glob("addons/*/addon.json")):
        folder = manifest.parent
        previous = run(folder, "git", "show", f"{base}:./addon.json")
        if previous.returncode:
            continue
        now: dict[str, tuple[bool, str]] = {}
        for source in (folder / "template", *sorted(folder.glob("languages/*"))):
            for file in payload(source):
                name = (source.relative_to(folder) / file).as_posix()
                executable = bool((folder / name).stat().st_mode & stat.S_IXUSR)
                now[name] = (executable, git(folder, "hash-object", name))
        higher = semver(manifest.read_text()) > semver(previous.stdout)
        settings = [
            json.loads(text).get("github")
            for text in (manifest.read_text(), previous.stdout)
        ]
        changed = now != committed_files(folder, base) or settings[0] != settings[1]
        if changed and not higher:
            found.append(folder.name)
    return found


class VersionTest(Case):
    def test_every_addon_bumps_its_version(self) -> None:
        found = unbumped(SKILL)
        if found is None:
            self.skipTest("no Git history: addon versions were not checked")
        self.assertEqual(found, [], "raise the version of these addons")

    def source(self) -> Path:
        """A folder with the demo addon, not yet under Git."""
        source = self.tmp / "source"
        shutil.copytree(TESTS / "fixtures" / "demo", source / "addons" / "demo")
        return source

    def commit_all(self, repo: Path) -> None:
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "change")

    def branch(self) -> Path:
        """A repo on a branch just taken from main."""
        source = self.source()
        git(source, "init", "-q")
        self.commit_all(source)
        git(source, "checkout", "-qb", "feature")
        return source

    def test_one_bump_covers_the_whole_branch(self) -> None:
        source = self.branch()
        addon = source / "addons" / "demo"
        put(addon / "template" / "new", "one\n")
        put(addon / "addon.json", '{"version": "1.1.0"}')
        self.commit_all(source)
        put(addon / "template" / "new", "two\n")
        self.commit_all(source)
        self.assertEqual(unbumped(source), [])

    def test_flags_a_committed_change_without_a_bump(self) -> None:
        source = self.branch()
        put(source / "addons" / "demo" / "template" / "new", "new\n")
        self.commit_all(source)
        self.assertEqual(git(source, "status", "--porcelain"), "")
        self.assertEqual(unbumped(source), ["demo"])
        # On main the comparison is with HEAD, which already has the change
        git(source, "checkout", "-q", "main")
        git(source, "merge", "-q", "feature")
        self.assertEqual(unbumped(source), [])

    def test_compares_with_where_the_branch_left_main(self) -> None:
        source = self.branch()
        git(source, "checkout", "-q", "main")
        put(source / "addons" / "demo" / "template" / "new", "new\n")
        self.commit_all(source)
        git(source, "checkout", "-q", "feature")
        self.assertEqual(unbumped(source), [])

    def test_flags_a_language_file_changed_without_a_bump(self) -> None:
        source = self.branch()
        put(source / "addons" / "demo" / "languages" / "go" / "new", "new\n")
        self.commit_all(source)
        self.assertEqual(unbumped(source), ["demo"])

    def test_the_instructions_need_no_bump(self) -> None:
        source = self.branch()
        put(source / "addons" / "demo" / "ADDON.md", "Other instructions.\n")
        self.assertEqual(unbumped(source), [])
        self.commit_all(source)
        self.assertEqual(unbumped(source), [])

    def test_orders_versions_as_semver_does(self) -> None:
        ordered = (
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc-1",
            "1.0.0",
            "1.0.1-rc.1",
            "1.0.1",
            "1.2.0",
            "1.10.0",
        )
        keys = [semver(json.dumps({"version": version})) for version in ordered]
        for index in range(1, len(ordered)):
            with self.subTest(version=ordered[index]):
                self.assertLess(keys[index - 1], keys[index])
        self.assertEqual(
            semver('{"version": "1.0.0+build-5"}'), semver('{"version": "1.0.0"}')
        )

    def test_the_check_itself(self) -> None:
        source = self.source()
        self.assertIsNone(unbumped(source))
        git(source, "init", "-q")
        self.commit_all(source)
        self.assertEqual(unbumped(source), [])
        put(source / "addons" / "demo" / "template" / "new", "new\n")
        self.assertEqual(unbumped(source), ["demo"])
        put(source / "addons" / "demo" / "addon.json", '{"version": "1.1.0"}')
        self.assertEqual(unbumped(source), [])


class PrAgentTest(Case):
    WORKFLOW = ".github/workflows/pr_agent.yml"

    def setUp(self) -> None:
        super().setUp()
        source = SKILL / "addons" / "pr-agent"
        shutil.copytree(source, self.skill / "addons" / "pr-agent")

    def test_installs_only_the_workflow(self) -> None:
        self.addon("install", "pr-agent")
        entry = self.manifest()["victormarcias"]["addons"]["pr-agent"]
        self.assertEqual(list(entry["files"]), [self.WORKFLOW])
        self.assertFalse((self.repo / ".githooks").exists())

    def test_twice_is_the_same_as_once(self) -> None:
        self.addon("install", "pr-agent")
        once = self.state()
        self.addon("install", "pr-agent")
        self.assertEqual(self.state(), once)

    def test_remove_keeps_the_other_workflows(self) -> None:
        put(self.repo / ".github" / "workflows" / "ci.yml", "name: CI\n")
        before = self.state()
        self.addon("install", "pr-agent")
        self.addon("remove", "pr-agent")
        self.assertEqual(self.state(), before)

    def test_the_workflow(self) -> None:
        self.addon("install", "pr-agent")
        text = (self.repo / self.WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("    name: PR Agent\n", text)
        self.assertRegex(text, r"uses: the-pr-agent/pr-agent@[0-9a-f]{40}\n")
        # A line of the pull request asks for more effort than the default
        self.assertIn("'Review effort: high') && 'high'", text)
        self.assertIn("|| 'low' }}", text)
        for path in (SKILL / "addons" / "pr-agent").rglob("*"):
            if path.is_file():
                self.assertNotIn("qodo", path.read_text(encoding="utf-8").lower())


class RepoTest(Case):
    def test_skill_files(self) -> None:
        skill = (SKILL / "SKILL.md").read_text()
        front = skill.split("---")[1]
        for line in ("name: addon", "model: ", "metadata:\n  author: Victor Marcias"):
            self.assertIn(line, front)
        self.assertRegex(front, r"\ndescription: .+\nmodel:")
        for text in ("/addon install <name>", "/addon remove <name>", "addon.json"):
            self.assertIn(text, skill)
        self.assertLess(skill.index("Check Python 3"), skill.index("Run the script"))
        self.assertIn("brew install python", skill)
        self.assertTrue((SKILL / "README.md").is_file())
        self.assertIn("| [addon](addon/)", (ROOT / "README.md").read_text())
        for manifest in SKILL.glob("addons/*/addon.json"):
            self.assertTrue((manifest.parent / "ADDON.md").is_file())

    @unittest.skipIf(sys.version_info < (3, 10), "needs Python 3.10")
    def test_uses_only_the_standard_library(self) -> None:
        tree = ast.parse((SKILL / "addon.py").read_text())
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module or "")
        standard = cast("frozenset[str]", sys.__dict__["stdlib_module_names"])
        self.assertLessEqual({n.split(".")[0] for n in names}, standard)

    def test_runner(self) -> None:
        script = ROOT / "run-tests.sh"
        self.assertTrue(os.access(script, os.X_OK), "run-tests.sh is not executable")
        copy = self.tmp / "copy"
        put(copy / "run-tests.sh", script.read_text(), 0o755)
        test = "import unittest\nclass T(unittest.TestCase):\n"
        folders = ("addon/tests", "code-pipeline/linter/tests")
        # No folder fails, then each one does
        for failing in (None, *folders):
            for folder in folders:
                body = "self.fail()" if folder == failing else "pass"
                put(
                    copy / folder / "test_x.py",
                    f"{test}    def test_x(self):\n        {body}\n",
                )
            result = run(self.tmp, str(copy / "run-tests.sh"))
            self.assertEqual(result.returncode == 0, failing is None, result.stderr)


if __name__ == "__main__":
    unittest.main()
