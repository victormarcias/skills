"""Tests of the unit-testing addon, with the three real runners.

Once per run they install the runners in temporary folders, so they need npm and
the network.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple, cast

from test_addon import ROOT, SKILL, Case, git, hook, put, run

ADDON = SKILL / "addons" / "unit-testing"
OWN = "scripts/unit-testing"
FLOOR = f"{OWN}/coverage-floor.json"
PRE_COMMIT = ".githooks/pre-commit.d/unit-testing"
PRE_PUSH = ".githooks/pre-push.d/unit-testing"
WORKFLOW = ".github/workflows/unit-testing.yml"
NPM = {
    "private": True,
    "devDependencies": {
        "@vitest/coverage-v8": "^4",
        "@vitest/eslint-plugin": "^1",
        "eslint": "^10",
        "vitest": "^4",
    },
}
PIP = ("pytest", "pytest-cov", "coverage", "ruff")
# Where the runners are installed, for every test.
installed: dict[str, Path] = {}


class Project(NamedTuple):
    """A small project of one runner."""

    files: dict[str, str]
    test: str
    passing: str
    # A test with no assertion, and the same one with it
    empty: str
    asserting: str
    failing: str
    source: str
    # More code that no test runs
    untested: str


JS_HEAD = 'import { expect, test } from "vitest";\nimport { add } from "../add.js";\n'
JS_SOURCE = """export function add(a, b) {
  return a + b;
}

export function sub(a, b) {
  return a - b;
}

export function mul(a, b) {
  return a * b;
}
"""


def js_test(body: str) -> str:
    return f'{JS_HEAD}\ntest("adds", () => {{\n  {body}\n}});\n'


PY_SOURCE = """def add(a, b):
    return a + b


def sub(a, b):
    return a - b


def mul(a, b):
    return a * b
"""
PY_UNTESTED = "\n\ndef div(a, b):\n    result = a / b\n    return result\n"


def pytest_test(body: str) -> str:
    return f"from app import add\n\n\ndef test_add():\n    {body}\n"


def unittest_test(body: str) -> str:
    return (
        "import unittest\n\nfrom app import add\n\n\n"
        "class AddTest(unittest.TestCase):\n"
        f"    def test_add(self):\n        {body}\n"
    )


PROJECTS = {
    "vitest": Project(
        files={
            "package.json": json.dumps(
                {"type": "module", "devDependencies": {"vitest": "^4"}}
            )
        },
        test="tests/add.test.js",
        passing=js_test("expect(add(1, 2)).toBe(3);"),
        empty=js_test("add(1, 2);"),
        asserting=js_test("expect(add(2, 2)).toBe(4);"),
        failing=js_test("expect(add(1, 2)).toBe(4);"),
        source="add.js",
        untested="\nexport function div(a, b) {\n  const r = a / b;\n  return r;\n}\n",
    ),
    "pytest": Project(
        files={"requirements.txt": "pytest\n"},
        test="tests/test_add.py",
        passing=pytest_test("assert add(1, 2) == 3"),
        empty=pytest_test("add(1, 2)"),
        asserting=pytest_test("assert add(2, 2) == 4"),
        failing=pytest_test("assert add(1, 2) == 4"),
        source="app.py",
        untested=PY_UNTESTED,
    ),
    "unittest": Project(
        files={},
        test="tests/test_add.py",
        passing=unittest_test("self.assertEqual(add(1, 2), 3)"),
        empty=unittest_test("add(1, 2)"),
        asserting=unittest_test("self.assertEqual(add(2, 2), 4)"),
        failing=unittest_test("self.assertEqual(add(1, 2), 4)"),
        source="app.py",
        untested=PY_UNTESTED,
    ),
}


def setUpModule() -> None:
    temporary = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temporary.cleanup)
    folder = Path(temporary.name).resolve()
    put(folder / "package.json", json.dumps(NPM))
    venv = folder / ".venv"
    commands = (
        ["npm", "install", "--no-audit", "--no-fund"],
        [sys.executable, "-m", "venv", str(venv)],
        [str(venv / "bin" / "python"), "-m", "pip", "install", "-q", *PIP],
    )
    for command in commands:
        result = run(folder, *command)
        if result.returncode:
            raise AssertionError(f"{command}: {result.stderr}")
    installed.update(node_modules=folder / "node_modules", venv=venv)


class AddonCase(Case):
    def setUp(self) -> None:
        super().setUp()
        shutil.copytree(ADDON, self.skill / "addons" / "unit-testing")
        put(self.repo / ".gitignore", "node_modules\n.venv\n")
        (self.repo / "node_modules").symlink_to(installed["node_modules"])
        (self.repo / ".venv").symlink_to(installed["venv"])
        self.remote = self.tmp / "remote.git"
        git(self.tmp, "init", "-q", "--bare", str(self.remote))
        git(self.repo, "remote", "add", "origin", str(self.remote))

    def project(self, name: str, test: str | None = None) -> Project:
        """Writes and commits a project, before the addon is there."""
        project = PROJECTS[name]
        for path, text in project.files.items():
            put(self.repo / path, text)
        source = JS_SOURCE if name == "vitest" else PY_SOURCE
        put(self.repo / project.source, source)
        put(self.repo / project.test, project.passing if test is None else test)
        self.save()
        return project

    def save(self, code: int = 0) -> str:
        git(self.repo, "add", "-A")
        result = run(self.repo, "git", "commit", "-qm", "change")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, code == 0, output)
        return output

    def push(self, code: int = 0) -> str:
        result = run(self.repo, "git", "push", "origin", "HEAD:main")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, code == 0, output)
        return output

    def check(self, command: str, code: int = 0) -> str:
        result = run(self.repo, "python3", f"{OWN}/check.py", command)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        return output

    def install(self) -> None:
        """The script and the measure that ADDON.md asks for after it."""
        self.addon("install", "unit-testing")
        self.check("floor")

    def floor(self) -> dict[str, int]:
        text = (self.repo / FLOOR).read_text(encoding="utf-8")
        return cast("dict[str, int]", json.loads(text))


class CommitTest(AddonCase):
    def test_blocks_a_test_without_assertions(self) -> None:
        for name in PROJECTS:
            with self.subTest(runner=name):
                project = self.project(name)
                self.addon("install", "unit-testing")
                put(self.repo / project.test, project.empty)
                output = self.save(code=1)
                self.assertIn("Commit blocked", output)
                self.assertRegex(output, "asserts nothing|expect-expect")
                put(self.repo / project.test, project.asserting)
                self.save()
                committed = git(self.repo, "show", f"HEAD:{project.test}")
                self.assertEqual(committed, project.asserting.strip())
                self.reset()

    def reset(self) -> None:
        """A clean repo for the next runner."""
        self.addon("remove", "unit-testing")
        for name in ("package.json", "requirements.txt", "add.js", "app.py"):
            (self.repo / name).unlink(missing_ok=True)
        shutil.rmtree(self.repo / "tests")
        self.save()

    def test_looks_only_at_the_staged_tests(self) -> None:
        for name in PROJECTS:
            with self.subTest(runner=name):
                project = self.project(name)
                self.addon("install", "unit-testing")
                # Neither the unstaged change nor the new file is in the commit
                put(self.repo / project.test, project.empty)
                other = project.test.replace("add", "other")
                put(self.repo / other, project.empty)
                put(self.repo / "notes.txt", "notes\n")
                git(self.repo, "add", "notes.txt")
                self.assertEqual(self.commit(), 0)
                # What is staged counts, not what the file holds now
                git(self.repo, "add", project.test)
                put(self.repo / project.test, project.asserting)
                self.assertNotEqual(self.commit(), 0)
                git(self.repo, "add", project.test)
                (self.repo / other).unlink()
                self.assertEqual(self.commit(), 0)
                self.reset()

    def test_runs_neither_tests_nor_coverage(self) -> None:
        for name in PROJECTS:
            with self.subTest(runner=name):
                project = self.project(name)
                self.addon("install", "unit-testing")
                put(self.repo / project.test, project.failing)
                output = self.save()
                self.assertNotIn("coverage", output)
                self.assertFalse((self.repo / OWN / ".cache").exists())
                self.reset()

    def test_rejects_skipped_and_trivial_python_tests(self) -> None:
        self.project("pytest")
        self.addon("install", "unit-testing")
        skip = "import pytest\n\n\n@pytest.mark.skip\n"
        cases = {
            "def test_a():\n    assert True\n": "asserts nothing",
            f"{skip}def test_a():\n    assert f()\n": "is skipped",
        }
        for text, message in cases.items():
            with self.subTest(message=message):
                put(self.repo / "tests" / "test_more.py", text)
                self.assertIn(message, self.save(code=1))
        helper = "def check(a):\n    assert a\n\n\ndef test_a():\n    check(f())\n"
        put(self.repo / "tests" / "test_more.py", helper)
        self.save()


class CoverageTest(AddonCase):
    def test_fails_with_a_failing_test(self) -> None:
        for name in PROJECTS:
            with self.subTest(runner=name):
                project = self.project(name)
                self.install()
                put(self.repo / project.test, project.failing)
                self.save()
                # No local hook runs the tests
                self.assertNotIn("coverage", self.push())
                output = self.check("coverage", code=1)
                self.assertIn(f"the {name} tests fail.", output)
                put(self.repo / project.test, project.passing)
                self.assertIn(f"{name} coverage:", self.check("coverage"))
                self.assertFalse((self.repo / OWN / ".cache").exists())
                self.restart()

    def test_fails_with_coverage_below_the_minimum(self) -> None:
        minimums = {"vitest": 33, "pytest": 66, "unittest": 66}
        for name, minimum in minimums.items():
            with self.subTest(runner=name):
                project = self.project(name)
                self.install()
                self.assertEqual(self.floor(), {name: minimum})
                self.assertIn(f"(minimum {minimum}%)", self.check("coverage"))
                source = self.repo / project.source
                before = source.read_text(encoding="utf-8")
                put(source, before + project.untested)
                output = self.check("coverage", code=1)
                self.assertIn(f"the {name} coverage is below the minimum", output)
                # Higher than the minimum passes too
                put(source, before.split("\n\n")[0] + "\n")
                self.assertIn(f"{name} coverage: 100%", self.check("coverage"))
                self.restart()

    def test_fails_without_tests(self) -> None:
        for name in ("vitest", "pytest"):
            with self.subTest(runner=name):
                project = self.project(name)
                (self.repo / project.test).unlink()
                self.save()
                self.install()
                self.assertEqual(self.floor(), {name: 0})
                output = self.check("coverage", code=1)
                self.assertIn("the repo has no tests.", output)
                self.restart()
        # Without tests, nothing tells that a repo uses unittest
        put(self.repo / "app.py", PY_SOURCE)
        self.install()
        self.assertEqual(self.floor(), {})
        self.assertIn("the repo has no tests", self.check("coverage", code=1))

    def test_runs_every_runner_it_finds(self) -> None:
        self.project("vitest")
        self.project("unittest")
        put(self.repo / "tests" / "test_loose.py", pytest_test("assert add(1, 1)"))
        self.install()
        self.assertEqual(set(self.floor()), {"vitest", "pytest", "unittest"})
        output = self.check("coverage")
        for name in PROJECTS:
            self.assertIn(f"{name} coverage:", output)

    def restart(self) -> None:
        """A new repo and remote for the next runner."""
        for path in (self.repo, self.remote):
            shutil.rmtree(path)
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        put(self.repo / ".gitignore", "node_modules\n.venv\n")
        (self.repo / "node_modules").symlink_to(installed["node_modules"])
        (self.repo / ".venv").symlink_to(installed["venv"])
        git(self.tmp, "init", "-q", "--bare", str(self.remote))
        git(self.repo, "remote", "add", "origin", str(self.remote))


class InstallTest(AddonCase):
    def test_installs_its_files_and_records_them(self) -> None:
        self.addon("install", "unit-testing")
        entry = self.manifest()["victormarcias"]["addons"]["unit-testing"]
        template = ADDON / "template"
        shipped = {
            p.relative_to(template).as_posix()
            for p in template.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        self.assertEqual(set(entry["files"]), shipped)
        self.assertIn(PRE_COMMIT, shipped)
        self.assertIn(WORKFLOW, shipped)
        self.assertNotIn(PRE_PUSH, shipped)
        self.assertIn(f"{OWN}/testing-rules.md", shipped)
        for name in shipped:
            self.assertTrue(
                name.startswith((f"{OWN}/", ".githooks/", ".github/")), name
            )
            text = (self.repo / name).read_text(encoding="utf-8")
            for absent in (str(ROOT), "/Users/", "/home/", "/opt/", "/addon"):
                self.assertNotIn(absent, text, name)
        rules = (self.repo / OWN / "testing-rules.md").read_text().lower()
        for absent in ("mutation", "lint --staged"):
            self.assertNotIn(absent, rules)

    def test_twice_is_the_same_as_once(self) -> None:
        self.project("pytest")
        self.install()
        once = self.state()
        # More coverage now than the stored minimum
        put(self.repo / "app.py", "def add(a, b):\n    return a + b\n")
        self.install()
        put(self.repo / "app.py", PY_SOURCE)
        self.assertEqual(self.state(), once)

    def test_an_update_drops_the_push_hook(self) -> None:
        shipped = self.skill / "addons" / "unit-testing" / "template"
        put(shipped / PRE_PUSH, hook("old-push"))
        self.project("pytest")
        self.install()
        self.assertTrue((self.repo / PRE_PUSH).is_file())
        (shipped / PRE_PUSH).unlink()
        self.install()
        self.assertFalse((self.repo / PRE_PUSH).exists())
        self.save()
        self.push()
        self.assertNotIn("old-push", self.ran())

    def test_the_workflow_runs_the_scripts_it_ships(self) -> None:
        self.addon("install", "unit-testing")
        text = (self.repo / WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("\n  pull_request:\n", text)
        self.assertIn("\n  push:\n    branches: [main, develop]\n", text)
        steps = [
            line.split("run: ")[1] for line in text.splitlines() if "- run: " in line
        ]
        self.assertEqual(
            steps,
            [
                f"{OWN}/dependencies.sh",
                f"python3 -I -B {OWN}/check.py coverage",
            ],
        )
        self.assertTrue(os.access(self.repo / OWN / "dependencies.sh", os.X_OK))

    def test_stores_no_minimum_when_the_tests_fail(self) -> None:
        self.project("unittest", PROJECTS["unittest"].failing)
        self.addon("install", "unit-testing")
        self.check("floor", code=1)
        self.assertFalse((self.repo / FLOOR).exists())

    def test_the_instructions(self) -> None:
        text = (ADDON / "ADDON.md").read_text(encoding="utf-8")
        for part in (
            "don't install",
            "@vitest/eslint-plugin",
            "@vitest/coverage-v8",
            "pytest-cov",
            "(scripts/unit-testing/testing-rules.md)",
            "check.py floor",
            "--delete scripts/unit-testing/coverage-floor.json",
            "only if the\n   install created it",
            "only the dependencies the install added",
            "lockfile",
        ):
            self.assertIn(part, text)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        row = next(x for x in readme.splitlines() if x.startswith("| [addon]"))
        self.assertIn("`unit-testing`", row)


class DependenciesTest(AddonCase):
    """The commands that install the dependencies, with fake tools."""

    def commands(self, files: dict[str, str]) -> list[str]:
        folder = self.tmp / "project"
        shutil.rmtree(folder, ignore_errors=True)
        script = ADDON / "template" / OWN / "dependencies.sh"
        put(folder / OWN / script.name, script.read_text(encoding="utf-8"), 0o755)
        for name, text in files.items():
            put(folder / name, text)
        log, tools = self.tmp / "log", self.tmp / "tools"
        put(log, "")
        for tool in ("npm", "uv"):
            fake = f'#!/bin/sh\necho "{tool} $*" >>"{log}"\n'
            fake += '[ "$1" != venv ] || mkdir .venv\n'
            put(tools / tool, fake, 0o755)
        path = f"{tools}{os.pathsep}{os.environ['PATH']}"
        result = run(folder, "env", f"PATH={path}", str(folder / OWN / script.name))
        self.assertEqual(result.returncode, 0, result.stderr)
        return log.read_text(encoding="utf-8").splitlines()

    def test_uses_what_the_project_has(self) -> None:
        project = "[project]\nname = 'a'\n"
        sync = "--all-extras --all-groups"
        cases: list[tuple[dict[str, str], list[str]]] = [
            ({}, []),
            ({"package.json": "{}"}, ["npm install"]),
            ({"package.json": "{}", "package-lock.json": "{}"}, ["npm ci"]),
            (
                {"pyproject.toml": project, "uv.lock": "", "requirements.txt": ""},
                [f"uv sync --locked {sync}"],
            ),
            ({"pyproject.toml": project}, [f"uv sync {sync}"]),
            # Settings only: there is no project to install
            ({"pyproject.toml": "[tool.ruff]\n"}, []),
            (
                {"requirements.txt": "", "requirements-dev.txt": ""},
                [
                    "uv venv",
                    "uv pip install -r requirements-dev.txt",
                    "uv pip install -r requirements.txt",
                ],
            ),
        ]
        for files, expected in cases:
            with self.subTest(files=sorted(files)):
                self.assertEqual(self.commands(files), expected)


class RemoveTest(AddonCase):
    def remove(self) -> subprocess.CompletedProcess[str]:
        """As ADDON.md says."""
        script = str(self.skill / "addon.py")
        command = (sys.executable, "-I", "-B", script, "remove", "unit-testing")
        return run(self.repo, *command, "--delete", FLOOR)

    def test_leaves_the_repo_as_it_was(self) -> None:
        self.project("pytest")
        before = self.state()
        self.install()
        # What an interrupted hook leaves behind
        put(self.repo / OWN / ".cache" / "tmp1" / "left", "left\n")
        result = self.remove()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.state(), before)

    def test_keeps_the_hooks_of_another_addon(self) -> None:
        self.make(
            "other",
            {
                ".githooks/pre-commit.d/other": hook("other-commit"),
                ".githooks/pre-push.d/other": hook("other-push"),
            },
        )
        self.project("unittest")
        self.addon("install", "other")
        before = self.state()[0]
        self.install()
        self.assertEqual(self.remove().returncode, 0)
        after = self.state()[0]
        after.pop("addons.json")
        before.pop("addons.json")
        self.assertEqual(after, before)
        self.ran()
        self.save()
        self.push()
        log = self.ran()
        self.assertIn("other-commit", log)
        self.assertIn("other-push", log)


if __name__ == "__main__":
    unittest.main()
