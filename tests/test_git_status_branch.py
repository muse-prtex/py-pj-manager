"""Tests for branch names containing dots in `git_status`.

Branch names may contain single dots (`release/1.2.3`), but the
`## branch...upstream` header parser used to stop at the first dot,
so `status` / `list` / `check` reported the branch as `release/1`
and the push/pull upstream hint named a branch that does not exist.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pj_manager import core


def _git(*args, cwd):
    subprocess.run(["git", *args], cwd=str(cwd), check=True,
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", timeout=120)


class GitStatusBranchTestCase(unittest.TestCase):
    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        _git("init", "-b", "main", cwd=self.repo)
        _git("config", "user.email", "test@example.com", cwd=self.repo)
        _git("config", "user.name", "Test", cwd=self.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def commit_file(self, name="a.txt"):
        (self.repo / name).write_text("x", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-m", "commit", cwd=self.repo)

    def test_dotted_branch_without_upstream(self):
        self.commit_file()
        _git("checkout", "-b", "release/1.2.3", cwd=self.repo)
        self.assertEqual(core.git_status(self.repo)["branch"],
                         "release/1.2.3")

    def test_dotted_branch_with_upstream_and_ahead(self):
        self.commit_file()
        _git("checkout", "-b", "release/1.2.3", cwd=self.repo)
        bare = self.tmp / "remote.git"
        _git("init", "--bare", str(bare), cwd=self.tmp)
        _git("remote", "add", "origin", str(bare), cwd=self.repo)
        _git("push", "-u", "origin", "release/1.2.3", cwd=self.repo)
        self.commit_file("b.txt")
        status = core.git_status(self.repo)
        self.assertEqual(status["branch"], "release/1.2.3")
        self.assertEqual(status["ahead"], 1)

    def test_dotted_branch_with_no_commits_yet(self):
        _git("checkout", "-b", "release/1.2.3", cwd=self.repo)
        self.assertEqual(core.git_status(self.repo)["branch"],
                         "release/1.2.3")

    def test_plain_branch_still_reported(self):
        self.commit_file()
        self.assertEqual(core.git_status(self.repo)["branch"], "main")

    def test_detached_head_still_reported_as_head(self):
        self.commit_file()
        _git("checkout", "--detach", "HEAD", cwd=self.repo)
        self.assertEqual(core.git_status(self.repo)["branch"], "HEAD")


if __name__ == "__main__":
    unittest.main()
