"""Tests of the gitflow addon, on a simulated `gh` and a local bare remote."""

from __future__ import annotations

import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from typing import Any, cast

# Discovery puts this folder on the import path.
from test_addon import ROOT, SKILL, Case, git, put

FAKE_GH = """
import json, os, sys

path = os.environ["FAKE_GH_STATE"]
with open(path) as handle:
    state = json.load(handle)
args = sys.argv[1:]
body = json.load(sys.stdin) if "--input" in args else None


def done(value=None):
    with open(path, "w") as handle:
        json.dump(state, handle)
    if value is not None:
        print(json.dumps(value))
    sys.exit(0)


if args[:2] == ["repo", "view"]:
    done({"isFork": state["fork"], "nameWithOwner": "owner/repo"})
method = args[args.index("-X") + 1] if "-X" in args else "GET"
url = next(a for a in args if a.startswith("repos/")).split("?")[0]
parts = url.split("/")[3:]
if method == state["fail"]:
    sys.exit("gh: it broke (HTTP 500)")
if not parts:
    if method == "PATCH":
        state["repo"].update(body)
    done(state["repo"])
if not state["plan"]:
    sys.exit("gh: Upgrade to GitHub Pro or make it public (HTTP 403)")
rulesets = state["rulesets"]
if method == "POST":
    state["last"] += 1
    rulesets.append({**body, "id": state["last"], "source_type": "Repository"})
    done(rulesets[-1])
if len(parts) == 1:
    done(rulesets)
found = next(r for r in rulesets if str(r["id"]) == parts[1])
if method == "DELETE":
    rulesets.remove(found)
    done()
done(found)
"""

PLAIN_REPO = {
    "default_branch": "main",
    "allow_merge_commit": True,
    "allow_squash_merge": False,
    "allow_rebase_merge": True,
    "delete_branch_on_merge": False,
}
GITFLOW_REPO = {
    "default_branch": "develop",
    "allow_merge_commit": True,
    "allow_squash_merge": True,
    "allow_rebase_merge": False,
    "delete_branch_on_merge": True,
}


class GitflowCase(Case):
    def setUp(self) -> None:
        super().setUp()
        source = SKILL / "addons" / "gitflow"
        shutil.copytree(source, self.skill / "addons" / "gitflow")
        put(self.tmp / "bin" / "gh", f"#!{sys.executable}\n{FAKE_GH}", 0o755)
        self.github = self.tmp / "github.json"
        os.environ["PATH"] = f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}"
        os.environ["FAKE_GH_STATE"] = str(self.github)
        self.remote = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(self.remote))
        git(self.repo, "remote", "add", "origin", str(self.remote))
        git(self.repo, "push", "-q", "origin", "main")
        self.set_github(
            fork=False,
            plan=True,
            fail="",
            last=0,
            repo=dict(PLAIN_REPO),
            rulesets=[],
        )

    def hub(self) -> dict[str, Any]:
        return cast("dict[str, Any]", json.loads(self.github.read_text()))

    def set_github(self, **values: Any) -> None:
        old = self.hub() if self.github.is_file() else {}
        put(self.github, json.dumps({**old, **values}))

    def change_repo(self, **values: Any) -> None:
        self.set_github(repo={**self.hub()["repo"], **values})

    def branches(self, repo: Path | None = None) -> str:
        return git(
            repo or self.repo,
            "for-each-ref",
            "--format=%(refname) %(objectname)",
            "refs/heads",
        )

    def entry(self) -> dict[str, Any]:
        return self.manifest()["victormarcias"]["addons"]["gitflow"]

    def install(self, code: int = 0) -> str:
        return self.addon("install", "gitflow", code=code)

    def remove(self, *args: str, code: int = 0) -> str:
        return self.addon("remove", "gitflow", *args, code=code)


class GitflowInstallTest(GitflowCase):
    def test_sets_up_the_branch_and_github(self) -> None:
        main = git(self.repo, "rev-parse", "main")
        self.install()
        self.assertEqual(git(self.remote, "rev-parse", "develop"), main)
        self.assertEqual(git(self.repo, "branch", "--show-current"), "develop")
        head = git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD")
        self.assertEqual(head, "refs/remotes/origin/develop")
        self.assertEqual(self.hub()["repo"], GITFLOW_REPO)
        (ruleset,) = self.hub()["rulesets"]
        self.assertEqual(ruleset["name"], "Protect main")
        self.assertEqual(ruleset["enforcement"], "active")
        ref = ruleset["conditions"]["ref_name"]
        self.assertEqual(ref["include"], ["refs/heads/main"])
        rules = [rule["type"] for rule in ruleset["rules"]]
        self.assertEqual(rules, ["deletion", "non_fast_forward", "pull_request"])
        parameters = ruleset["rules"][2]["parameters"]
        self.assertEqual(parameters["allowed_merge_methods"], ["merge"])
        self.assertEqual(self.entry()["version"], "1.0.0")
        self.assertEqual(self.entry()["github"]["previous"], PLAIN_REPO)

    def test_uses_the_develop_github_already_has(self) -> None:
        git(self.repo, "commit", "-qm", "second", "--allow-empty")
        git(self.repo, "push", "-q", "origin", "main", "main~1:refs/heads/develop")
        develop = git(self.remote, "rev-parse", "develop")
        self.install()
        self.assertEqual(git(self.remote, "rev-parse", "develop"), develop)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), develop)

    def test_twice_is_the_same_as_once(self) -> None:
        self.install()
        once = self.state()[0], self.hub(), self.branches()
        remote = self.branches(self.remote)
        self.install()
        self.assertEqual((self.state()[0], self.hub(), self.branches()), once)
        self.assertEqual(self.branches(self.remote), remote)

    def test_leaves_a_ruleset_that_was_there(self) -> None:
        mine: dict[str, Any] = {"id": 7, "name": "Protect main", "rules": []}
        self.set_github(rulesets=[mine])
        self.install()
        self.assertEqual(self.hub()["rulesets"], [mine])

    def test_does_the_rest_without_rulesets(self) -> None:
        self.set_github(plan=False)
        self.assertIn("skipped the ruleset", self.install())
        self.assertEqual(self.hub()["repo"], GITFLOW_REPO)
        self.remove()
        self.assertEqual(self.hub()["repo"], PLAIN_REPO)

    def test_keeps_the_record_when_github_fails(self) -> None:
        self.set_github(fail="POST")
        self.assertIn("partly configured", self.install(code=1))
        self.assertEqual(self.entry()["github"]["previous"], PLAIN_REPO)
        self.set_github(fail="")
        self.install()
        self.assertEqual(self.entry()["github"]["previous"], PLAIN_REPO)
        self.remove()
        self.assertEqual(self.hub()["repo"], PLAIN_REPO)

    def refused(self, message: str) -> None:
        before = self.state()[0], self.hub(), self.branches(self.remote)
        self.assertIn(message, self.install(code=1))
        after = self.state()[0], self.hub(), self.branches(self.remote)
        self.assertEqual(after, before)

    def test_refuses_a_repo_without_origin(self) -> None:
        git(self.repo, "remote", "remove", "origin")
        self.refused("no origin remote")

    def test_refuses_a_fork(self) -> None:
        self.set_github(fork=True)
        self.refused("is a fork")

    def test_refuses_without_main_on_github(self) -> None:
        git(self.remote, "update-ref", "-d", "refs/heads/main")
        self.refused("no main branch")

    def test_refuses_unpushed_commits_on_main(self) -> None:
        git(self.repo, "commit", "-qm", "local", "--allow-empty")
        self.refused("not on GitHub")

    def test_refuses_a_develop_only_on_this_machine(self) -> None:
        git(self.repo, "branch", "develop")
        self.refused("only on this machine")


class GitflowRemoveTest(GitflowCase):
    def test_leaves_github_as_it_was_and_keeps_develop(self) -> None:
        self.install()
        local, remote = self.branches(), self.branches(self.remote)
        output = self.remove()
        self.assertIn("develop is still there", output)
        self.assertEqual(self.hub()["repo"], PLAIN_REPO)
        self.assertEqual(self.hub()["rulesets"], [])
        self.assertEqual(self.branches(), local)
        self.assertEqual(self.branches(self.remote), remote)
        self.assertFalse((self.repo / "addons.json").exists())

    def test_takes_gitflow_out_of_a_repo_that_had_it(self) -> None:
        git(self.repo, "push", "-q", "origin", "main:refs/heads/develop")
        mine: dict[str, Any] = {"id": 7, "name": "Protect main", "rules": []}
        self.set_github(repo=GITFLOW_REPO, rulesets=[mine])
        self.install()
        self.remove()
        self.assertEqual(self.hub()["repo"], {**GITFLOW_REPO, "default_branch": "main"})
        self.assertEqual(self.hub()["rulesets"], [])

    def modify(self) -> None:
        self.install()
        self.change_repo(default_branch="other", allow_rebase_merge=True)
        self.change_repo(delete_branch_on_merge=False, allow_squash_merge=True)
        (ruleset,) = self.hub()["rulesets"]
        self.set_github(rulesets=[{**ruleset, "enforcement": "disabled"}])

    def test_asks_about_each_modified_option(self) -> None:
        self.modify()
        before = self.state(), self.hub()
        output = self.remove(code=3)
        self.assertIn("option default-branch", output)
        self.assertIn("option ruleset", output)
        # These are already as remove would leave them.
        self.assertNotIn("option rebase-merge", output)
        self.assertNotIn("option delete-branch-on-merge", output)
        self.assertEqual((self.state(), self.hub()), before)
        self.remove("--keep", "ruleset", code=3)
        self.assertEqual((self.state(), self.hub()), before)

    def test_restores_what_was_modified(self) -> None:
        self.modify()
        self.remove("--restore", "default-branch", "--restore", "ruleset")
        self.assertEqual(self.hub()["repo"], PLAIN_REPO)
        self.assertEqual(self.hub()["rulesets"], [])

    def test_keeps_what_was_modified(self) -> None:
        self.modify()
        (ruleset,) = self.hub()["rulesets"]
        self.remove("--keep", "default-branch", "--keep", "ruleset")
        self.assertEqual(self.hub()["repo"], {**PLAIN_REPO, "default_branch": "other"})
        self.assertEqual(self.hub()["rulesets"], [ruleset])
        self.assertFalse((self.repo / "addons.json").exists())

    def test_asks_about_a_merge_method_and_the_branch_deletion(self) -> None:
        self.set_github(repo={**GITFLOW_REPO, "default_branch": "main"})
        self.install()
        self.change_repo(allow_squash_merge=False, delete_branch_on_merge=False)
        output = self.remove(code=3)
        self.assertIn("option squash-merge", output)
        self.assertIn("option delete-branch-on-merge", output)
        self.remove("--keep", "squash-merge", "--restore", "delete-branch-on-merge")
        self.assertFalse(self.hub()["repo"]["allow_squash_merge"])
        self.assertTrue(self.hub()["repo"]["delete_branch_on_merge"])

    def test_without_a_record_lists_and_waits(self) -> None:
        self.install()
        (self.repo / "addons.json").unlink()
        before = self.hub()
        output = self.remove(code=3)
        self.assertIn("would-remove default branch develop", output)
        self.assertIn("would-remove ruleset Protect main", output)
        self.assertEqual(self.hub(), before)
        self.remove("--yes")
        self.assertEqual(self.hub()["repo"]["default_branch"], "main")
        self.assertEqual(self.hub()["rulesets"], [])
        self.assertIn("Nothing of the addon", self.remove(code=1))


class GitflowRepoTest(unittest.TestCase):
    def test_replaces_the_install_skill(self) -> None:
        old = "install-" + "gitflow"
        self.assertFalse((ROOT / "code-pipeline" / old).exists())
        skipped = {".git", "node_modules", "__pycache__", ".ruff_cache"}
        found = [
            path.relative_to(ROOT).as_posix()
            for path in ROOT.rglob("*")
            if path.is_file()
            and not skipped & set(path.parts)
            and old.encode() in path.read_bytes()
        ]
        self.assertEqual(found, [])

    def test_the_skill_says_how_to_answer(self) -> None:
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for text in ("`option <name>`", "`--restore <name>`", "`--keep <name>`"):
            self.assertIn(text, skill)
        self.assertIn("GitHub", (SKILL / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
