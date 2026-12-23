"""Tests for empty / whitespace-only path arguments.

`Path("")` is `Path(".")`, so an empty path used to mean the current
folder silently: `register ""` registered the cwd, `init ""`
git-initialized it, `status ""` reported on it, and `create --root
"   "` created a folder whose name is spaces. Blank path arguments
are caller mistakes and now fail (exit 1) with a friendly, localized
message, like the empty `config set-root` value. An explicit `.`
still means the current folder.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


class EmptyPathTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.env = dict(os.environ)
        self.env["PYTHONPATH"] = str(SRC)
        self.env["PJ_MANAGER_DATA_DIR"] = str(self.tmp / "data")
        self.work = self.tmp / "work"
        self.work.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *argv):
        return subprocess.run(
            [sys.executable, "-m", "pj_manager.cli", *argv],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=self.env, timeout=120,
            cwd=str(self.work),
        )

    def assert_fails_friendly(self, r):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        body = json.loads(r.stdout)
        self.assertFalse(body["ok"])
        self.assertTrue(body["error"].strip())
        return body["error"]

    def test_register_empty_does_not_register_cwd(self):
        err = self.assert_fails_friendly(self.run_cli("register", "", "--json"))
        self.assertIn("フォルダを指定", err)
        r = self.run_cli("list", "--json")
        self.assertEqual(json.loads(r.stdout)["projects"], [])

    def test_register_whitespace_fails(self):
        self.assert_fails_friendly(self.run_cli("register", "   ", "--json"))

    def test_status_empty_target_fails(self):
        err = self.assert_fails_friendly(self.run_cli("status", "", "--json"))
        self.assertIn("プロジェクト名かフォルダ", err)

    def test_init_empty_target_does_not_init_cwd(self):
        self.assert_fails_friendly(self.run_cli("init", "", "--json"))
        self.assertFalse((self.work / ".git").exists())

    def test_commit_and_log_empty_target_fail(self):
        self.assert_fails_friendly(
            self.run_cli("commit", "  ", "-m", "x", "--json"))
        self.assert_fails_friendly(self.run_cli("log", "", "--json"))

    def test_create_empty_root_does_not_fall_back(self):
        r = self.run_cli("config", "set-root", str(self.tmp / "root"),
                         "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assert_fails_friendly(
            self.run_cli("create", "blank-root", "--root", "",
                         "--no-venv", "--no-git", "--json"))
        self.assertFalse((self.tmp / "root" / "blank-root").exists())

    def test_create_whitespace_root_creates_no_spaces_folder(self):
        self.assert_fails_friendly(
            self.run_cli("create", "spaces-root", "--root", "   ",
                         "--no-venv", "--no-git", "--json"))
        self.assertEqual(list(self.work.iterdir()), [])

    def test_empty_target_english(self):
        r = self.run_cli("config", "set-language", "en", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        err = self.assert_fails_friendly(self.run_cli("status", "", "--json"))
        self.assertIn("Specify a project name or folder", err)

    def test_explicit_dot_still_registers_cwd(self):
        r = self.run_cli("register", ".", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        body = json.loads(r.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual(Path(body["project"]["path"]),
                         self.work.resolve())


if __name__ == "__main__":
    unittest.main()
