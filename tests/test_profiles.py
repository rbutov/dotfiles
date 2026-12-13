"""Profile selection, package isolation and the files actually rendered for each OS."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import setup
from scripts import tools


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / "laptop home"

    def cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(setup.ROOT / "setup.py"), *args, "--home", str(self.home)],
            cwd=self.base, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_work_renders_only_shared_config(self):
        for system in ("darwin", "linux", "windows"):
            with self.subTest(system=system):
                tmp = self.base / system
                tmp.mkdir()
                stage = setup.render(tmp, system=system, profile="work")
                self.assertTrue((stage / ".config/git/config").is_file())
                self.assertFalse((stage / ".config/ghostty").exists())
                self.assertFalse((stage / ".agents").exists())
                content = b"\n".join(p.read_bytes().lower() for p in stage.rglob("*") if p.is_file())
                for token in (b"t3-code", b"claude", b"codex", b"ghostty", b"mise activate", b"android_home"):
                    self.assertNotIn(token, content)
                if system != "windows":
                    self.assertIn(b"bind-key g new-window", content)
                    self.assertTrue((stage / ".local/bin/dev").is_file())

    def test_personal_retains_existing_templates(self):
        for system in ("darwin", "linux", "windows"):
            with self.subTest(system=system):
                tmp = self.base / system
                tmp.mkdir()
                stage = setup.render(tmp, system=system, profile="personal")
                self.assertIn(".claude/", (stage / ".config/git/ignore").read_text())
                if system != "windows":
                    keys = (stage / ".config/tmux/tmux.conf").read_text()
                    self.assertIn("-n codex codex", keys)
                    self.assertIn("-n claude claude", keys)
                    self.assertTrue((stage / ".config/ghostty/config.ghostty").exists())

    def test_remember_work_without_touching_local_agents(self):
        self.cli("plan", "--profile", "work")
        self.assertFalse(self.home.exists())
        custom = self.home / ".agents/skills/company/SKILL.md"
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b"leave alone")
        self.cli("--profile", "work", "apply")
        self.assertEqual((self.home / setup.PROFILE_PATH).read_text().strip(), "work")
        self.cli("check")
        self.assertIn("All managed files are current", self.cli("apply"))
        self.assertEqual(custom.read_bytes(), b"leave alone")
        self.assertEqual(list(custom.parent.parent.iterdir()), [custom.parent])
        self.assertIn("work", self.cli("packages", "--group", "agents", status=1))
        self.cli("packages", "--group", "mobile", status=1)
        self.cli("apply", "--profile", "personal", status=1)
        self.assertIn("uses the work profile", self.cli("packages", "--profile", "personal", "--install", status=1))
        doctor = self.cli("doctor")
        for item in ("codex", "claude", "t3", "ghostty", "mise"):
            self.assertNotIn(item, [line.split()[0] for line in doctor.splitlines()])

    def test_work_refuses_skills_before_running_any_installer(self):
        with mock.patch.object(setup.tools, "chezmoi") as tool, mock.patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "Omit --skills"):
                setup.render(self.base, bootstrap=True, skills=self.base, profile="work")
            tool.assert_not_called()
            run.assert_not_called()
        self.assertIn("Omit --skills", self.cli("apply", "--profile", "work", "--skills", status=1))
        self.assertFalse(self.home.exists())

    def test_personal_runtime_defaults_are_optional_and_respect_existing_config(self):
        config = self.home / ".config/mise/config.toml"
        self.cli("apply", "--profile", "personal")
        self.assertFalse(config.exists())
        self.cli("plan", "--runtimes")
        self.assertFalse(config.exists())
        self.cli("apply", "--runtimes")
        self.assertEqual(config.read_bytes(), (tools.PACKAGES / "mise.toml").read_bytes())
        self.cli("check", "--runtimes")
        config.write_bytes(b"# custom")
        self.cli("apply", "--runtimes", "--keep-existing")
        self.assertEqual(config.read_bytes(), b"# custom")
        self.cli("check", "--runtimes", status=1)

    def test_work_refuses_runtime_defaults(self):
        self.assertIn("Omit --runtimes", self.cli("apply", "--profile", "work", "--runtimes", status=1))
        self.assertFalse(self.home.exists())
        self.cli("apply", "--profile", "work")
        self.assertIn("Omit --runtimes", self.cli("apply", "--runtimes", status=1))
        self.assertFalse((self.home / ".config/mise").exists())

    def test_bad_profile_fails_closed(self):
        marker = self.home / setup.PROFILE_PATH
        marker.parent.mkdir(parents=True)
        marker.write_text("typo")
        self.assertIn("Invalid profile", self.cli("packages", status=1))

    def test_work_package_install_invokes_only_work_manifest(self):
        with mock.patch.object(tools.platform, "system", return_value="Darwin"), \
             mock.patch.object(subprocess, "run") as run, redirect_stdout(StringIO()):
            tools.packages(None, True, "work")
            run.assert_called_once()
            workfile = Path(run.call_args.args[0][-1])
            self.assertEqual(workfile, tools.PACKAGES / "work/Brewfile")
            self.assertIn('brew "tmux"', workfile.read_text())
            self.assertNotIn("cask ", workfile.read_text())
            for item in ("t3-code", "claude", "codex", "ghostty", "mise", "fastlane", "android"):
                self.assertNotIn(item, workfile.read_text())
            for group in ("agents", "mobile"):
                with self.assertRaises(ValueError):
                    tools.packages(group, True, "work")
            run.assert_called_once()

    def test_package_selection_on_all_systems(self):
        personal = tools.package_commands("darwin", None, "personal")
        self.assertEqual([Path(x[-1]).name for x in personal], ["Brewfile", "Brewfile.agents"])
        self.assertIn('cask "t3-code@nightly"', Path(personal[1][-1]).read_text())
        self.assertEqual(len(tools.package_commands("darwin", "core", "personal")), 1)
        work_ids = {row[-2] for row in tools.package_commands("windows", None, "work")}
        self.assertIn("Git.Git", work_ids)
        self.assertNotIn("Microsoft.WindowsTerminal", work_ids)
        with mock.patch.object(tools.shutil, "which", return_value="/usr/bin/apt-get"), \
             mock.patch.object(os, "geteuid", return_value=1000, create=True):
            work = tools.package_commands("linux", None, "work")
            self.assertIn("tmux", work[-1])
            self.assertNotIn("build-essential", work[-1])
