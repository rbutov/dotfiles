"""Run with Python 3.9+ and chezmoi on PATH. No network or real home writes."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import setup
from scripts import tools


class LaptopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.home = self.tmp / "New laptop"

    def run_cli(self, command, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(setup.ROOT / "setup.py"), command,
             "--home", str(self.home), *args],
            cwd=self.tmp, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_platforms(self):
        for system in ("darwin", "linux", "windows"):
            with self.subTest(system=system):
                tmp = self.tmp / system
                tmp.mkdir()
                stage = setup.render(tmp, system=system)
                files = {key.as_posix() for key in setup.compare(stage, self.home)}
                self.assertIn(".config/git/config", files)
                self.assertNotIn(".gitconfig", files)
                self.assertNotIn(".zshrc", files)
                self.assertFalse(any(p.startswith(".agents/") for p in files))
                self.assertFalse(any("README" in p or "packages/" in p for p in files))
                self.assertEqual(".local/bin/dev" in files, system != "windows")
                self.assertEqual(".config/fish/conf.d/work.fish" in files, system != "windows")
                self.assertEqual("Documents/PowerShell/Microsoft.PowerShell_profile.ps1" in files,
                                 system == "windows")
                config = "AppData/Local" if system == "windows" else ".config"
                self.assertIn(config + "/nvim/init.lua", files)
                lazy = "Library/Application Support" if system == "darwin" else config
                self.assertEqual([p for p in files if p.endswith("/lazygit/config.yml")],
                                 [lazy + "/lazygit/config.yml"])

    def test_plan_apply_repeat(self):
        self.run_cli("plan")
        self.run_cli("check", status=1)
        self.assertFalse(self.home.exists())
        self.run_cli("apply")
        self.run_cli("check")
        self.run_cli("apply", "--replace")
        self.assertFalse(list(self.home.glob(".dotfiles-backup-*")))
        if os.name != "nt":
            self.assertTrue(os.access(self.home / ".local/bin/dev", os.X_OK))

    def test_conflict_policies_and_backups(self):
        path = self.home / ".config/git/ignore"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"personal")
        untouched = self.home / ".gitconfig"
        untouched.write_bytes(b"user-owned")
        self.run_cli("apply", status=1)
        self.assertFalse((path.parent / "config").exists())
        self.run_cli("apply", "--keep-existing")
        self.assertTrue((path.parent / "config").is_file())
        self.assertEqual(path.read_bytes(), b"personal")
        self.run_cli("check", status=1)
        self.run_cli("apply", "--replace")
        backup, = self.home.glob(".dotfiles-backup-*")
        self.assertEqual((backup / ".config/git/ignore").read_bytes(), b"personal")
        self.assertEqual(untouched.read_bytes(), b"user-owned")
        self.run_cli("check")

    def test_links_are_refused(self):
        self.home.mkdir()
        outside = self.tmp / "external"
        outside.mkdir()
        try:
            (self.home / ".config").symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.run_cli("apply", "--replace", status=1)
        self.assertEqual(list(outside.iterdir()), [])

    def test_concurrent_change_rolls_back_other_writes(self):
        self.home.mkdir()
        for name in ("one", "two"):
            (self.home / name).write_bytes(b"original")
        old, new = setup.File(b"original", False), setup.File(b"changed", False)
        plan = {Path("one"): (old, new), Path("insert"): (None, new), Path("two"): (old, new)}
        (self.home / "two").write_bytes(b"concurrent")
        with self.assertRaises(ValueError), redirect_stdout(StringIO()):
            setup.apply(self.home, plan, True)
        self.assertEqual((self.home / "one").read_bytes(), b"original")
        self.assertFalse((self.home / "insert").exists())
        self.assertEqual((self.home / "two").read_bytes(), b"concurrent")

    def test_missing_catalog_stops_before_writing(self):
        self.run_cli("apply", "--skills", str(self.tmp / "absent"), status=1)
        self.assertFalse(self.home.exists())

    def test_combined_install(self):
        skill_repo = setup.ROOT.parent / "skills"
        if not (skill_repo / "install.py").is_file():
            self.skipTest("Clone the skills checkout beside dotfiles to test combined installation.")
        args = ("--skills", str(skill_repo))
        self.run_cli("apply", *args)
        self.run_cli("check", *args)
        for name in ("feature-team", "research-team"):
            path = self.home / ".agents/skills" / name
            source = skill_repo / "skills" / name
            self.assertEqual((path / "SKILL.md").read_bytes(), (source / "SKILL.md").read_bytes())
        (path / "SKILL.md").write_bytes(b"customized")
        (path / "agents/openai.yaml").unlink()
        self.run_cli("apply", *args, "--keep-existing")
        self.assertFalse((path / "agents/openai.yaml").exists())

    def test_checksum_mismatch_stops_bootstrap(self):
        from io import BytesIO
        with mock.patch.object(shutil, "which", return_value=None), \
             mock.patch.object(tools.urllib.request, "urlopen", return_value=BytesIO(b"bad")), \
             mock.patch.object(tools.platform, "machine", return_value="arm64"), \
             mock.patch.object(tools.platform, "system", return_value="Darwin"), \
             redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "checksum mismatch"):
            tools.chezmoi(self.tmp, True)
        self.assertFalse((self.tmp / "chezmoi").exists())

    def test_package_preview_never_installs(self):
        with mock.patch.object(subprocess, "run") as runner, \
             mock.patch.object(tools.platform, "system", return_value="Windows"), \
             redirect_stdout(StringIO()):
            tools.packages("core", False)
            runner.assert_not_called()
