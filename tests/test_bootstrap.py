"""Exercise the standalone public installer without network access."""

from contextlib import redirect_stderr
from io import BytesIO, StringIO
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap


def snapshot(*paths):
    data = BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for path in paths:
            archive.writestr(path, b"contents")
    data.seek(0)
    return data


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / "new laptop"
        quiet = mock.patch.object(bootstrap, "print", create=True)
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_download_uses_public_main_and_regular_files(self):
        archive = snapshot("dotfiles-main/", "dotfiles-main/home/space here/file")
        with mock.patch.object(bootstrap, "urlopen", return_value=archive) as fetch:
            bootstrap.download("dotfiles", self.base)
        fetch.assert_called_once_with(
            "https://codeload.github.com/rbutov/dotfiles/zip/refs/heads/main", timeout=60)
        self.assertEqual((self.base / "home/space here/file").read_bytes(), b"contents")

    def test_untrusted_archive_never_runs(self):
        link = zipfile.ZipInfo("dotfiles-main/link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name in ("../setup.py", "dotfiles-main/../outside", "/root", "other/file",
                     "dotfiles-main/C:/outside", "dotfiles-main/a\\b", link):
            with self.subTest(name=name), mock.patch.object(bootstrap, "urlopen", return_value=snapshot(name)), \
                    mock.patch.object(bootstrap.subprocess, "run") as run, self.assertRaises(ValueError):
                bootstrap.main(["work"])
            run.assert_not_called()

    def test_oversize_download_and_expansion_rejected(self):
        for limit in ("MAX_DOWNLOAD", "MAX_EXPANDED"):
            with self.subTest(limit=limit), mock.patch.object(bootstrap, limit, 1), \
                    mock.patch.object(bootstrap, "urlopen", return_value=snapshot("dotfiles-main/a")), \
                    self.assertRaisesRegex(ValueError, "Oversized"):
                bootstrap.download("dotfiles", self.base)
        self.assertFalse((self.base / "a").exists())

    def test_work_is_separate_and_plan_does_not_install(self):
        with mock.patch.object(bootstrap, "download") as fetch, mock.patch.object(bootstrap.subprocess, "run") as run:
            bootstrap.main(["work", "--plan", "--packages", "--home", str(self.home)])
        self.assertEqual([call.args[0] for call in fetch.call_args_list], ["dotfiles"])
        plan, packages = run.call_args_list
        self.assertIn("plan", plan.args[0])
        self.assertNotIn("--skills", plan.args[0])
        self.assertIn("packages", packages.args[0])
        self.assertNotIn("--install", packages.args[0])
        for call in (plan, packages):
            self.assertIn("work", call.args[0])
            self.assertIn(str(self.home), call.args[0])
            self.assertTrue(call.kwargs["check"])
            self.assertFalse(call.kwargs["cwd"].exists())

    def test_personal_keeps_local_files_and_installs_packages_only_on_request(self):
        with mock.patch.object(bootstrap, "download") as fetch, mock.patch.object(bootstrap.subprocess, "run") as run:
            bootstrap.main(["personal", "--runtimes", "--oh-my-zsh", "--packages"])
        self.assertEqual({call.args[0] for call in fetch.call_args_list}, {"dotfiles", "skills"})
        apply, packages = run.call_args_list
        for token in ("apply", "personal", "--keep-existing", "--skills", "--oh-my-zsh", "--runtimes"):
            self.assertIn(token, apply.args[0])
        self.assertIn("--install", packages.args[0])

    def test_skills_only(self):
        for flag, expected in (("--plan", "--dry-run"), ("--check", "--check")):
            with mock.patch.object(bootstrap, "download") as fetch, mock.patch.object(bootstrap.subprocess, "run") as run:
                bootstrap.main(["skills", flag])
            self.assertEqual([call.args[0] for call in fetch.call_args_list], ["skills"])
            self.assertEqual(run.call_args.args[0][-2:], ["skills/install.py", expected])

    def test_invalid_combinations_fail_before_download(self):
        for flags in (["work", "--runtimes"], ["skills", "--packages"], ["work", "--packages", "--check"],
                      ["personal", "--packages", "--home", str(self.home)]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()), \
                    mock.patch.object(bootstrap, "download") as fetch, self.assertRaises(SystemExit):
                bootstrap.main(flags)
            fetch.assert_not_called()
