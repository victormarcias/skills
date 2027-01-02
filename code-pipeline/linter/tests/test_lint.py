"""Tests of which files lint.py and the push hook take."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LINTER = Path(__file__).resolve().parents[1]
BAD = "#!/bin/sh\necho $1\n"
GOOD = '#!/bin/sh\necho "$1"\n'


class LintTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL="/dev/null",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.com",
        )
        self.run_in_repo("git", "init", "-q", "-b", "main")

    def run_in_repo(self, *command: str, text: str = "") -> tuple[int, str]:
        result = subprocess.run(
            command,
            cwd=self.repo,
            env=self.env,
            input=text,
            capture_output=True,
            text=True,
        )
        return result.returncode, result.stdout + result.stderr

    def lint(self, *arguments: str, text: str = "") -> tuple[int, str]:
        script = str(LINTER / "lint.py")
        return self.run_in_repo(sys.executable, "-I", script, *arguments, text=text)

    def commit(self) -> None:
        self.run_in_repo("git", "add", "-A")
        self.assertEqual(self.run_in_repo("git", "commit", "-qm", "x")[0], 0)

    def test_a_missing_file_is_a_problem(self) -> None:
        (self.repo / "a.txt").write_text("a")
        (self.repo / "b.txt").write_text("b")
        self.assertEqual(self.lint("--check", "a.txt", "b.txt"), (0, ""))
        # Two names that arrive as one
        code, output = self.lint("--check", "a.txt b.txt")
        self.assertEqual(code, 2)
        self.assertIn("a.txt b.txt:\nThere is no such file.", output)

    def test_without_files_there_is_nothing_to_do(self) -> None:
        self.assertEqual(self.lint(), (0, ""))

    def test_the_payload_of_a_deleted_file_is_ignored(self) -> None:
        payload = '{"tool_input": {"file_path": "/gone.sh"}}'
        self.assertEqual(self.lint(text=payload), (0, ""))

    def test_all_skips_a_deleted_file(self) -> None:
        (self.repo / "a.txt").write_text("a")
        self.commit()
        (self.repo / "a.txt").unlink()
        self.assertEqual(self.lint("--all"), (0, ""))

    def staged(self, name: str) -> str:
        return self.run_in_repo("git", "show", f":{name}")[1]

    def git_commit(self, *arguments: str) -> tuple[int, str]:
        """A real commit, with the hook of the linter."""
        hooks = f"core.hooksPath={LINTER / 'hooks'}"
        command = ("git", "-c", hooks, "commit", "-m", "x", *arguments)
        return self.run_in_repo(*command)

    def put(self, name: str, text: str) -> None:
        (self.repo / name).write_text(text)

    def test_a_commit_formats_what_is_staged(self) -> None:
        self.put("a.json", '{"a":1}')
        self.put("other.json", '{"b":2}')
        self.run_in_repo("git", "add", "a.json")
        code, output = self.git_commit()
        self.assertEqual(code, 0, output)
        self.assertIn("Formatted a.json", output)
        formatted = '{ "a": 1 }\n'
        self.assertEqual(self.run_in_repo("git", "show", "HEAD:a.json")[1], formatted)
        self.assertEqual((self.repo / "a.json").read_text(), formatted)
        self.assertEqual((self.repo / "other.json").read_text(), '{"b":2}')
        status = self.run_in_repo("git", "status", "--porcelain")[1]
        self.assertEqual(status, "?? other.json\n")

    def test_changes_that_are_not_staged_stay_out(self) -> None:
        self.put("a.json", '{"a":1}')
        self.run_in_repo("git", "add", "a.json")
        self.put("a.json", '{"a":1,"later":2}')
        self.assertEqual(self.git_commit()[0], 0)
        head = self.run_in_repo("git", "show", "HEAD:a.json")[1]
        self.assertEqual(head, '{ "a": 1 }\n')
        self.assertEqual((self.repo / "a.json").read_text(), '{"a":1,"later":2}')

    def test_commit_all_formats_too(self) -> None:
        self.put("a.json", "{}\n")
        self.commit()
        self.put("a.json", '{"a":1}')
        self.assertEqual(self.git_commit("-a")[0], 0)
        self.assertEqual(self.run_in_repo("git", "status", "--porcelain")[1], "")
        self.assertEqual((self.repo / "a.json").read_text(), '{ "a": 1 }\n')

    def test_a_commit_of_some_paths_only_checks(self) -> None:
        self.put("a.json", "{}\n")
        self.commit()
        self.put("a.json", '{"a":1}')
        code, output = self.git_commit("--", "a.json")
        self.assertEqual(code, 1)
        self.assertIn("a.json", output)
        self.assertEqual((self.repo / "a.json").read_text(), '{"a":1}')

    def test_check_rewrites_nothing_that_is_staged(self) -> None:
        self.put("a.json", '{"a":1}')
        self.run_in_repo("git", "add", "a.json")
        self.assertEqual(self.lint("--check", "--staged")[0], 2)
        self.assertEqual(self.staged("a.json"), '{"a":1}')
        self.assertEqual((self.repo / "a.json").read_text(), '{"a":1}')

    def test_what_cannot_be_fixed_blocks_the_commit(self) -> None:
        self.put("a.sh", BAD)
        self.put("name with ñ.json", '{"a":1}')
        self.run_in_repo("git", "add", "-A")
        code, output = self.git_commit()
        self.assertEqual(code, 1)
        self.assertIn("a.sh", output)
        self.assertEqual(self.staged("name with ñ.json"), '{ "a": 1 }\n')

    def test_keeps_the_mode_and_skips_links(self) -> None:
        self.put("target.txt", '{"a":1}')
        (self.repo / "link.json").symlink_to(self.repo / "target.txt")
        self.put("run", "#!/bin/sh\necho ok\n")
        self.put("a.json", '{"a":1}')
        (self.repo / "a.json").chmod(0o755)
        self.run_in_repo("git", "add", "-A")
        self.assertEqual(self.git_commit()[0], 0)
        self.assertEqual((self.repo / "target.txt").read_text(), '{"a":1}')
        tree = self.run_in_repo("git", "ls-tree", "HEAD", "a.json")[1]
        self.assertTrue(tree.startswith("100755"), tree)

    def push(self) -> int:
        hook = str(LINTER / "hooks" / "pre-push")
        head = self.run_in_repo("git", "rev-parse", "HEAD")[1].strip()
        line = f"refs/heads/main {head} refs/heads/main {'0' * 40}\n"
        return self.run_in_repo(hook, "origin", "url", text=line)[0]

    def test_a_script_is_checked_with_its_own_dependencies(self) -> None:
        header = '# /// script\n# dependencies = ["pypdf"]\n# ///\n'
        self.put("a.py", header + "from pypdf import PdfWriter\n\nPdfWriter()\n")
        self.assertEqual(self.lint("--check", "a.py"), (0, ""))

    def test_a_push_skips_a_file_deleted_by_a_later_commit(self) -> None:
        (self.repo / "a.sh").write_text(BAD)
        self.commit()
        self.assertEqual(self.push(), 1)
        (self.repo / "a.sh").unlink()
        (self.repo / "b.sh").write_text(GOOD)
        self.commit()
        self.assertEqual(self.push(), 0)


if __name__ == "__main__":
    unittest.main()
