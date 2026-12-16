"""Tests for `config set-root` with a relative path.

`set-root` stores the value, so a relative path used to be kept
verbatim: `config set-root relroot` in one directory and a later
`create` from another directory put the project under a different
folder than the one just set. The stored root is now resolved to an
absolute path at set time, like `register` and `create` already do
for the paths they store.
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


class ConfigRootTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.env = dict(os.environ)
        self.env["PYTHONPATH"] = str(SRC)
        self.env["PJ_MANAGER_DATA_DIR"] = str(self.tmp / "data")

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *argv, cwd=None):
        return subprocess.run(
            [sys.executable, "-m", "pj_manager.cli", *argv],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=self.env, timeout=120,
            cwd=str(cwd) if cwd is not None else None,
        )

    def test_relative_root_is_stored_absolute(self):
        base = self.tmp / "home"
        base.mkdir()
        r = self.run_cli("config", "set-root", "relroot", "--json", cwd=base)
        self.assertEqual(r.returncode, 0, r.stderr)
        body = json.loads(r.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual(body["config"]["projects_root"],
                         str(base / "relroot"))
        # config show reads back the same absolute path.
        r = self.run_cli("config", "show", "--json", cwd=self.tmp)
        self.assertEqual(json.loads(r.stdout)["config"]["projects_root"],
                         str(base / "relroot"))

    def test_relative_root_with_dotdot_is_resolved(self):
        base = self.tmp / "home"
        (base / "sub").mkdir(parents=True)
        r = self.run_cli("config", "set-root", "sub/../root", "--json",
                         cwd=base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["config"]["projects_root"],
                         str(base / "root"))

    def test_create_from_another_cwd_uses_resolved_root(self):
        base = self.tmp / "home"
        base.mkdir()
        r = self.run_cli("config", "set-root", "relroot", "--json", cwd=base)
        self.assertEqual(r.returncode, 0, r.stderr)
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        r = self.run_cli("create", "reltest", "--no-venv", "--no-git",
                         "--json", cwd=elsewhere)
        self.assertEqual(r.returncode, 0, r.stderr)
        path = Path(json.loads(r.stdout)["project"]["path"])
        # create stores the resolved path; on Windows the temp dir can
        # use the 8.3 short form (RUNNER~1) while resolve() returns the
        # long form, so compare canonical forms, not raw strings.
        self.assertEqual(path, (base / "relroot" / "reltest").resolve())
        self.assertTrue(path.is_dir())
        self.assertFalse((elsewhere / "relroot").exists())

    def test_absolute_root_is_stored_unchanged(self):
        target = self.tmp / "Projects"
        r = self.run_cli("config", "set-root", str(target), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["config"]["projects_root"],
                         str(target))

    def test_relative_root_human_output_shows_absolute(self):
        base = self.tmp / "home"
        base.mkdir()
        r = self.run_cli("config", "set-root", "relroot", cwd=base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(),
                         f"projects_root: {base / 'relroot'}")

    def test_missing_root_value_fails_friendly(self):
        r = self.run_cli("config", "set-root", "--json")
        self.assertEqual(r.returncode, 1)
        body = json.loads(r.stdout)
        self.assertFalse(body["ok"])
        self.assertIn("config set-root", body["error"])
        self.assertNotIn("TypeError", body["error"])

    def test_empty_root_value_fails_and_keeps_config(self):
        target = self.tmp / "Projects"
        r = self.run_cli("config", "set-root", str(target), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("config", "set-root", "", "--json")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])
        # The previously stored root is unchanged (not the cwd).
        r = self.run_cli("config", "show", "--json")
        self.assertEqual(json.loads(r.stdout)["config"]["projects_root"],
                         str(target))

    def test_whitespace_root_value_fails_friendly(self):
        r = self.run_cli("config", "set-root", "   ", "--json")
        self.assertEqual(r.returncode, 1)
        body = json.loads(r.stdout)
        self.assertFalse(body["ok"])
        self.assertIn("config set-root", body["error"])

    def test_missing_root_value_english(self):
        r = self.run_cli("config", "set-language", "en", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("config", "set-root", "--json")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Specify a folder", json.loads(r.stdout)["error"])

    def test_missing_root_value_human_output(self):
        r = self.run_cli("config", "set-root")
        self.assertEqual(r.returncode, 1)
        self.assertIn("config set-root", r.stderr)
        self.assertNotIn("TypeError", r.stderr)


if __name__ == "__main__":
    unittest.main()
