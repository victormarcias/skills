"""Tests of the /addon skill and its guides."""

from __future__ import annotations

import hashlib
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "addon"
ADDONS = SKILL / "addons"
MODELS = {
    "firebase": "sonnet",
    "sponsor": "haiku",
    "pr-agent": "haiku",
    "gitflow": "sonnet",
    "unit-testing": "opus",
    "mutation-testing": "opus",
    "linter": "sonnet",
    "demo": "opus",
    "readme-images": "haiku",
}
# Bytes of the skill each addon comes from, READMEs aside.
WEIGHTS = {
    ("firebase",): 5440,
    ("sponsor",): 1080,
    ("pr-agent",): 3023,
    ("gitflow",): 4437,
    ("unit-testing", "mutation-testing"): 13758,
    ("demo",): 2868,
    ("readme-images",): 4370,
    ("linter",): 3000,
}
# How far from its reference an addon may be and still weigh almost the same.
MARGIN = 0.25
# Built in pieces, so that this file does not match its own search.
GONE = (
    "addon" + ".py",
    "addon" + ".json",
    "addons" + ".json",
    "install-" + "firebase",
    "install-" + "sponsor",
    "demo-" + "screenshots",
)
COPIED = (
    "sponsor/FUNDING.yml",
    "pr-agent/template/.github/workflows/pr_agent.yml",
    "unit-testing/testing-rules.md",
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def guide(name: str) -> str:
    return read(ADDONS / name / "ADDON.md")


def model_of(text: str) -> str:
    found = re.match(r"---\n(?:.*\n)*?model: (\S+)\n(?:.*\n)*?---\n", text)
    return found.group(1) if found else ""


def flat(text: str) -> str:
    return " ".join(text.split())


class Guides(unittest.TestCase):
    def test_there_are_nine_addons(self) -> None:
        found = sorted(path.name for path in ADDONS.iterdir() if path.is_dir())
        self.assertEqual(found, sorted(MODELS))

    def test_each_guide_declares_its_model(self) -> None:
        found = {name: model_of(guide(name)) for name in MODELS}
        self.assertEqual(found, MODELS)

    def test_each_guide_has_its_four_parts(self) -> None:
        for name in MODELS:
            titles = re.findall(r"^## (.+)$", guide(name), re.M)
            for title in ("Look", "Install", "Check", "Remove"):
                with self.subTest(addon=name, part=title):
                    self.assertIn(title, titles)

    def test_each_addon_weighs_about_its_reference(self) -> None:
        for names, reference in WEIGHTS.items():
            weight = sum(
                path.stat().st_size
                for name in names
                for path in (ADDONS / name).rglob("*")
                if path.is_file() and path.name != "README.md"
            )
            with self.subTest(addons=names, weight=weight):
                self.assertLessEqual(abs(weight - reference), reference * MARGIN)

    def test_the_copied_files_stand_alone(self) -> None:
        for name in COPIED:
            text = read(ADDONS / name)
            with self.subTest(file=name):
                self.assertNotRegex(text, r"/addon|/Users/|/home/|~/|skill")


class Skill(unittest.TestCase):
    def test_runs_with_the_cheapest_model(self) -> None:
        self.assertEqual(model_of(read(SKILL / "SKILL.md")), "haiku")

    def test_is_short(self) -> None:
        self.assertAlmostEqual((SKILL / "SKILL.md").stat().st_size, 3000, delta=600)

    def test_allows_the_pushes_a_guide_orders(self) -> None:
        text = flat(read(SKILL / "SKILL.md"))
        self.assertIn("push only what the guide orders", text)
        self.assertNotIn("Never commit or push", text)
        self.assertIn("git push origin", guide("gitflow"))

    def test_states_how_it_delegates_installs_and_removes(self) -> None:
        text = flat(read(SKILL / "SKILL.md"))
        for rule in (
            "Launch a subagent with that model",
            "continue that same subagent",
            "current documentation",
            "Respect the config the repo already has",
            "more than one reasonable way",
            "without duplicating",
            "uncommitted",
            "Delete only after the user confirms",
            "another tool of the repo uses",
            "no absolute paths",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)


class Addons(unittest.TestCase):
    def test_pr_agent_workflow_is_unchanged(self) -> None:
        path = ADDONS / "pr-agent/template/.github/workflows/pr_agent.yml"
        own = ROOT / ".github/workflows/pr_agent.yml"
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            hashlib.sha256(own.read_bytes()).hexdigest(),
        )

    def test_guides_keep_their_key_rules(self) -> None:
        rules = {
            "firebase": ("addon/addons/firebase/setup.sh", "is not touched"),
            "gitflow": (
                "Protect main",
                "`allow_rebase_merge` are `true`",
                "`delete_branch_on_merge` is `false`",
                "No branch is deleted",
            ),
            "unit-testing": ("Tests never run in a local hook",),
            "mutation-testing": (
                "`.gs`",
                "Global scope",
                "`node:vm`",
                "Stryker runner",
                "no hook and no workflow",
                "current score rounded down",
            ),
            "linter": (
                "Ruff",
                "Pyright",
                "ESLint",
                "Prettier",
                "ShellCheck",
                "only the files staged",
                "only on what it can't fix",
                "none on push",
            ),
            "demo": ("mocked data", "GitHub Pages"),
            "readme-images": ("no `demo/`, say so and stop", "retakes them"),
        }
        for name, expected in rules.items():
            text = flat(guide(name))
            for rule in expected:
                with self.subTest(addon=name, rule=rule):
                    self.assertIn(rule, text)

    def test_the_linter_copies_no_script(self) -> None:
        found = [path.name for path in (ADDONS / "linter").iterdir()]
        self.assertEqual(found, ["ADDON.md"])


class Repo(unittest.TestCase):
    def files(self) -> list[Path]:
        command = ["git", "ls-files", "-z", "--cached", "--others"]
        listed = subprocess.run(
            [*command, "--exclude-standard"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        paths = (ROOT / name for name in listed.split("\0") if name)
        return [path for path in paths if path.is_file()]

    def test_the_installer_and_the_old_skills_are_gone(self) -> None:
        for name in (
            "addon/" + GONE[0],
            "addon/tests",
            "addon/addons/unit-testing/template",
            "addon/addons/mutation-testing/template",
            "addon/addons/mutation-testing/languages",
            "addon/addons/mutation-testing/detect.py",
            "code-pipeline/" + GONE[3],
            GONE[4],
            "documentation/demo",
            "documentation/" + GONE[5],
        ):
            with self.subTest(path=name):
                left = [p for p in self.files() if p.is_relative_to(ROOT / name)]
                self.assertEqual(left, [])

    def test_nothing_names_what_is_gone(self) -> None:
        for path in self.files():
            text = path.read_bytes().decode("utf-8", errors="replace")
            with self.subTest(file=path.relative_to(ROOT).as_posix()):
                self.assertEqual([name for name in GONE if name in text], [])

    def test_the_readme_lists_the_addons(self) -> None:
        row = next(
            line
            for line in read(ROOT / "README.md").splitlines()
            if line.startswith("| [addon](addon/)")
        )
        for name in MODELS:
            with self.subTest(addon=name):
                self.assertIn(f"`{name}`", row)


if __name__ == "__main__":
    unittest.main()
