#!/usr/bin/env python3
"""Render personal dotfiles with chezmoi, then preview, verify or install them."""

import argparse
import json
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from scripts import tools

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class File:
    data: bytes
    executable: bool


def render(tmp, bootstrap=False, skills=None, system=None):
    """Keep state, rendered templates and optional skill installation off the live home."""
    tool = tools.chezmoi(tmp, bootstrap)
    stage = tmp / "home"
    stage.mkdir()
    config = tmp / "empty.toml"
    config.touch()
    command = [
        tool, "--source", str(ROOT), "--destination", str(stage), "--config", str(config),
        "--cache", str(tmp / "cache"), "--persistent-state", str(tmp / "state"),
        "--no-tty", "--no-pager",
    ]
    if system:  # Exercise the other platform templates in tests.
        command += ["--override-data", json.dumps({"chezmoi": {"os": system}})]
    subprocess.run(command + ["apply", "--exclude", "scripts,externals"], check=True)
    if skills:
        installer = skills.expanduser().resolve() / "install.py"
        if not installer.is_file():
            raise ValueError(f"Missing skills installer: {installer}")
        subprocess.run([sys.executable, "-B", str(installer), "--home", str(stage)],
                       check=True, stdout=subprocess.DEVNULL)
    return stage


def inspect_file(home, relative):
    path = home
    for part in relative.parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        attrs = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Refusing to follow a symlink or junction: {path}")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular file: {path}")
    return File(path.read_bytes(), bool(info.st_mode & stat.S_IXUSR) and os.name != "nt")


def compare(stage, home):
    changes = {}
    for path in sorted(stage.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        relative = path.relative_to(stage)
        desired = inspect_file(stage, relative)
        current = inspect_file(home, relative)
        if current != desired:
            changes[relative] = (current, desired)
    return changes


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".dotfiles-")
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content.data)
        if os.name != "nt":
            os.chmod(temp, 0o700 if content.executable else 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def missing_only(changes):
    # Keep a customized skill and its picker metadata together.
    keep = {key.parts[:3] for key, (old, _) in changes.items()
            if old and key.parts[:2] == (".agents", "skills")}
    return {key: pair for key, pair in changes.items()
            if pair[0] is None and key.parts[:3] not in keep}


def apply(home, changes, replace):
    conflicts = [key for key, (old, _) in changes.items() if old is not None]
    if conflicts and not replace:
        raise ValueError("Local files differ. Nothing written. Choose --keep-existing or review before --replace.")
    home.mkdir(parents=True, exist_ok=True)
    if conflicts:
        backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime(".dotfiles-backup-%Y%m%d-%H%M%S-"), dir=home))
        print(f"Backup: {backup}", flush=True)
        for key in conflicts:
            write(backup / key, changes[key][0])

    completed = []
    try:
        for key, (old, new) in changes.items():
            if inspect_file(home, key) != old:
                raise ValueError(f"File changed during installation: {key}")
            write(home / key, new)
            completed.append(key)
    except (OSError, ValueError, KeyboardInterrupt):
        for key in reversed(completed):
            old, installed = changes[key]
            if inspect_file(home, key) != installed:
                print(f"Kept concurrent change to {key}", file=sys.stderr)
            elif old is None:
                (home / key).unlink()
            else:
                write(home / key, old)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "apply", "check"):
        sub = commands.add_parser(action)
        sub.add_argument("--home", type=Path, default=Path.home(), help="target home directory")
        sub.add_argument("--bootstrap", action="store_true", help="fetch temporary chezmoi if missing")
        sub.add_argument("--skills", type=Path, help="also run the installer from this trusted skills checkout")
        if action == "apply":
            policy = sub.add_mutually_exclusive_group()
            policy.add_argument("--replace", action="store_true", help="back up differing files before replacing")
            policy.add_argument("--keep-existing", action="store_true", help="install only missing files")
    commands.add_parser("doctor", help="show local tool availability")
    packages = commands.add_parser("packages", help="preview platform dependencies")
    packages.add_argument("--group", choices=["core", "mobile", "agents"], default="core")
    packages.add_argument("--install", action="store_true", help="actually run the package manager")
    args = parser.parse_args()
    if args.action == "doctor":
        return tools.doctor()
    if args.action == "packages":
        return tools.packages(args.group, args.install)
    home = args.home.expanduser().absolute()
    with tempfile.TemporaryDirectory(prefix="dotfiles-") as tmp:
        stage = render(Path(tmp), args.bootstrap, args.skills)
        changes = compare(stage, home)
        for key, (old, _) in changes.items():
            print(f"{'DIFF' if old else 'NEW ':4}  {key}")
        if not changes:
            print("All managed files are current.")
            return 0
        if args.action == "check":
            return 1
        if args.action == "apply":
            if args.keep_existing:
                selected = missing_only(changes)
                print(f"Skipped {len(changes) - len(selected)} paths to keep existing settings.")
                changes = selected
            apply(home, changes, args.replace)
            if changes.keys() & compare(stage, home).keys():
                raise ValueError("Post-install verification failed. Run check for details.")
            print(f"Installed and verified {len(changes)} files.")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Setup failed: {error}")
