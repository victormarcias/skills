"""Tests of the mutation-testing addon, with the real Stryker and mutmut.

Once per run they install both in temporary folders, so they need npm and the
network.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, NamedTuple, cast

from test_addon import ROOT, SKILL, Case, git, put, run

ADDON = SKILL / "addons" / "mutation-testing"
OWN = "scripts/mutation-testing"
FLOOR = f"{OWN}/floor.json"
PROGRESS = f"{OWN}/progress.json"
NPM = {
    "private": True,
    "devDependencies": {
        "@stryker-mutator/core": "^9",
        "@stryker-mutator/vitest-runner": "^9",
        "vitest": "^4",
    },
}
PIP = ("mutmut>=3.5,<4", "pytest")
# The newest Python may have no build of what mutmut needs yet, so uv, when it
# is there, gets this one.
PYTHON = "3.12"
FIELDS = {
    "phase",
    "tested",
    "total",
    "survived",
    "timedOut",
    "mutant",
    "test",
    "startedAt",
    "updatedAt",
}
# Where the tools are installed, for every test.
installed: dict[str, Path] = {}


class Project(NamedTuple):
    """A small project of one language, with a strong test and a weak one."""

    files: dict[str, str]
    test: str
    strong: str
    weak: str
    command: tuple[str, ...]


def js_test(arguments: str, result: int) -> str:
    return (
        'import { expect, test } from "vitest";\n'
        'import { add } from "../add.js";\n\n'
        f'test("adds", () => {{\n  expect(add({arguments})).toBe({result});\n}});\n'
    )


def py_test(arguments: str, result: int) -> str:
    return (
        "from app import add\n\n\n"
        f"def test_add():\n    assert add({arguments}) == {result}\n"
    )


PROJECTS = {
    "javascript": Project(
        files={
            "package.json": json.dumps(
                {"type": "module", "devDependencies": {"vitest": "^4"}}
            ),
            "add.js": "export function add(a, b) {\n  return a + b;\n}\n",
        },
        test="tests/add.test.js",
        strong=js_test("1, 2", 3),
        weak=js_test("0, 0", 0),
        command=("node_modules/.bin/vitest", "run"),
    ),
    "python": Project(
        files={"app.py": "def add(a, b):\n    return a + b\n"},
        test="tests/test_add.py",
        strong=py_test("1, 2", 3),
        weak=py_test("0, 0", 0),
        command=(".venv/bin/python", "-B", "-m", "pytest", "-p", "no:cacheprovider"),
    ),
}


def install_python_tools(folder: Path) -> Path:
    """A virtual environment with mutmut and pytest."""
    venv = folder / ".venv"
    python = str(venv / "bin" / "python")
    create = [sys.executable, "-m", "venv", str(venv)]
    add = [python, "-m", "pip", "install", "-q"]
    if shutil.which("uv"):
        create = ["uv", "venv", "-q", "--python", PYTHON, str(venv)]
        add = ["uv", "pip", "install", "-q", "--python", python]
    for command in (create, [*add, *PIP]):
        result = run(folder, *command)
        if result.returncode:
            # The end says why; a failed build prints far more before it
            raise AssertionError(f"{command}: {result.stderr[-3000:]}")
    return venv


def setUpModule() -> None:
    temporary = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temporary.cleanup)
    folder = Path(temporary.name).resolve()
    put(folder / "package.json", json.dumps(NPM))
    result = run(folder, "npm", "install", "--no-audit", "--no-fund")
    if result.returncode:
        raise AssertionError(result.stderr)
    venv = install_python_tools(folder)
    installed.update(node_modules=folder / "node_modules", venv=venv)


class AddonCase(Case):
    def setUp(self) -> None:
        super().setUp()
        shutil.copytree(ADDON, self.skill / "addons" / "mutation-testing")
        put(self.repo / ".gitignore", "node_modules\n.venv\n")
        (self.repo / "node_modules").symlink_to(installed["node_modules"])
        (self.repo / ".venv").symlink_to(installed["venv"])

    def project(self, *languages: str) -> None:
        """Writes and commits a project, before the addon is there."""
        for language in languages:
            project = PROJECTS[language]
            for path, text in project.files.items():
                put(self.repo / path, text)
            put(self.repo / project.test, project.strong)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "project")

    def mutate(self, *arguments: str, code: int = 0) -> str:
        result = run(self.repo, "python3", "-I", f"{OWN}/run.py", *arguments)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        return output

    def install(self, *languages: str) -> None:
        """The script and the measure that ADDON.md asks for after it."""
        flags = [flag for name in languages for flag in ("--language", name)]
        self.addon("install", "mutation-testing", *flags)
        self.mutate("floor")

    def read_json(self, name: str) -> dict[str, Any]:
        text = (self.repo / name).read_text(encoding="utf-8")
        return cast("dict[str, Any]", json.loads(text))

    def remove(self) -> subprocess.CompletedProcess[str]:
        """As ADDON.md says."""
        script = str(self.skill / "addon.py")
        command = (sys.executable, "-I", "-B", script, "remove", "mutation-testing")
        return run(self.repo, *command, "--delete", FLOOR)

    def entry(self) -> dict[str, Any]:
        return self.manifest()["victormarcias"]["addons"]["mutation-testing"]


class ScoreTest(AddonCase):
    def check_language(self, language: str) -> None:
        project = PROJECTS[language]
        self.project(language)
        self.install(language)
        self.assertEqual(self.read_json(FLOOR), {language: 100})
        self.assertIn(f"{language} mutation score: 100%", self.mutate())
        progress = self.read_json(PROGRESS)
        self.assertEqual(set(progress), FIELDS)
        self.assertEqual(progress["phase"], "done")
        self.assertGreater(progress["total"], 0)
        self.assertEqual(progress["tested"], progress["total"])
        self.assertEqual(progress["survived"], 0)
        ignored = run(self.repo, "git", "check-ignore", "-q", PROGRESS)
        self.assertEqual(ignored.returncode, 0)
        cache = self.tmp / "home" / ".cache" / "mutation-progress.json"
        self.assertFalse(cache.exists())
        # The weaker test still passes, and detects fewer mutants
        put(self.repo / project.test, project.weak)
        passing = run(self.repo, *project.command)
        self.assertEqual(passing.returncode, 0, passing.stdout + passing.stderr)
        self.assertIn("below the minimum", self.mutate(code=1))

    def test_javascript(self) -> None:
        self.check_language("javascript")

    def test_python(self) -> None:
        self.check_language("python")


class InstallTest(AddonCase):
    def test_installs_only_the_chosen_language(self) -> None:
        self.project(*PROJECTS)
        for language in PROJECTS:
            with self.subTest(language=language):
                self.addon("install", "mutation-testing", "--language", language)
                self.assertEqual(self.entry()["languages"], [language])
                other = next(name for name in PROJECTS if name != language)
                source = ADDON / "languages" / other
                for path in source.rglob("*"):
                    if path.is_file() and "__pycache__" not in path.parts:
                        installed_file = self.repo / path.relative_to(source)
                        self.assertFalse(installed_file.exists())
                self.addon("remove", "mutation-testing")

    def test_a_second_language_keeps_the_first_minimum(self) -> None:
        self.project(*PROJECTS)
        self.install("javascript")
        # A measure now would give another minimum
        put(self.repo / PROJECTS["javascript"].test, PROJECTS["javascript"].weak)
        self.install("python")
        self.assertEqual(self.entry()["languages"], ["javascript", "python"])
        self.assertEqual(self.read_json(FLOOR), {"javascript": 100, "python": 100})
        output = self.mutate(code=1)
        self.assertIn("python mutation score: 100%", output)
        self.assertIn("javascript: the score is below the minimum", output)

    def test_twice_is_the_same_as_once(self) -> None:
        self.project(*PROJECTS)
        self.install(*PROJECTS)
        once = self.state()
        self.install(*PROJECTS)
        self.assertEqual(self.state(), once)

    def test_adds_no_hooks_and_no_workflows(self) -> None:
        self.project(*PROJECTS)
        before = self.hooks_path()
        self.addon(
            "install",
            "mutation-testing",
            "--language",
            "javascript",
            "--language",
            "python",
        )
        self.assertFalse((self.repo / ".githooks").exists())
        self.assertFalse((self.repo / ".github").exists())
        self.assertEqual(self.hooks_path(), before)

    def test_the_files_work_without_the_skill(self) -> None:
        self.addon("install", "mutation-testing", "--language", "python")
        self.addon("install", "mutation-testing", "--language", "javascript")
        for name in self.entry()["files"]:
            self.assertTrue(name.startswith(f"{OWN}/"), name)
            text = (self.repo / name).read_text(encoding="utf-8")
            absent = (str(ROOT), "/Users/", "/home/", "/opt/", "/addon", "unit-testing")
            for each in absent:
                self.assertNotIn(each, text, name)

    def test_the_instructions(self) -> None:
        source = (ADDON / "ADDON.md").read_text(encoding="utf-8")
        text = " ".join(source.split())
        for part in (
            "python3 -I scripts/mutation-testing/run.py",
            "addons/mutation-testing/detect.py",
            "multiple-selection",
            "as recommended",
            "offer only the supported languages missing",
            "`remove` the addon and install it",
            "without offering it",
            "warn the user and don't install",
            "Skip a language that has no tests",
            "stop without touching anything",
            "run.py floor",
            "--delete scripts/mutation-testing/floor.json",
            "only the dependencies the install added",
            "adds no dependency that is already there",
        ):
            self.assertIn(part, text)
        self.assertNotIn("unit-testing", text)
        for name in ("README.md", "addon/README.md"):
            listed = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("`mutation-testing`", listed, name)


def shape(path: Path) -> list[str]:
    """The kind of each line of a Markdown file: heading, row, item or text."""
    lines = path.read_text(encoding="utf-8").splitlines()
    marks = (line.split(" ")[0] for line in lines if line)
    kinds = ("![", "#", "|", "-")
    return [
        "![" if mark.startswith("![") else mark
        for mark in marks
        if mark.startswith(kinds)
    ]


class RepoTest(unittest.TestCase):
    def test_the_old_skill_is_gone(self) -> None:
        # Split, so that this file does not name it either
        name = "install-" + "test-guardrails"
        self.assertFalse((ROOT / "code-pipeline" / name).exists())
        found = run(ROOT, "git", "grep", "--untracked", "-l", name)
        self.assertEqual((found.returncode, found.stdout), (1, ""))

    def test_the_pipeline_docs(self) -> None:
        folder = ROOT / "code-pipeline"
        cases = {"README.md": "by hand", "README.es.md": "a mano"}
        for name, by_hand in cases.items():
            text = (folder / name).read_text(encoding="utf-8")
            row = next(x for x in text.splitlines() if x.startswith("| 2 Tests"))
            self.assertIn("mutation-testing", row)
            self.assertIn(by_hand, row)
            for absent in ("pre-commit", "pull request", "test linter"):
                self.assertNotIn(absent, row)
        self.assertEqual(shape(folder / "README.md"), shape(folder / "README.es.md"))
        drawing = (folder / "pipeline.svg").read_text(encoding="utf-8")
        self.assertIn("addon mutation-testing", drawing)
        self.assertIn(">By hand<", drawing)
        self.assertNotIn("test linter", drawing)


class DetectTest(AddonCase):
    def test_names_the_languages(self) -> None:
        both = ["supported javascript", "supported python"]
        cases: list[tuple[list[str], list[str]]] = [
            (["a.ts"], ["supported javascript"]),
            (["a.py", "eslint.config.mjs"], ["supported python"]),
            (["a.jsx", "b.py"], both),
            (["main.go", "README.md"], ["unsupported Go"]),
            # Files the tools do not mutate do not make a language supported
            (["types.d.ts", "types.d.mts", "a.py"], ["supported python"]),
            (["a.test.ts", "b.spec.js", "tests/c.js", "__mocks__/d.js"], []),
            (["test_a.py", "a_test.py", "tests/b.py", "conftest.py", "setup.py"], []),
        ]
        for files, expected in cases:
            with self.subTest(files=files):
                folder = self.tmp / "detect"
                shutil.rmtree(folder, ignore_errors=True)
                folder.mkdir()
                git(folder, "init", "-q")
                for name in files:
                    put(folder / name, "x\n")
                script = str(ADDON / "detect.py")
                result = run(folder, sys.executable, "-I", "-B", script)
                self.assertEqual(result.stdout.splitlines(), expected, result.stderr)


class RemoveTest(AddonCase):
    def test_leaves_the_repo_as_it_was(self) -> None:
        self.project(*PROJECTS)
        before = self.state()
        self.install(*PROJECTS)
        self.mutate()
        # What an interrupted run leaves behind
        put(self.repo / OWN / ".tmp" / "left", "left\n")
        result = self.remove()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.state(), before)
        for project in PROJECTS.values():
            tests = run(self.repo, *project.command)
            self.assertEqual(tests.returncode, 0, tests.stdout + tests.stderr)


if __name__ == "__main__":
    unittest.main()
