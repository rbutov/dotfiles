#!/usr/bin/env python3
"""Render laptop dotfiles with chezmoi, then preview, verify or install them."""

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
PROFILES = ("personal", "work")
PROFILE_PATH = Path(".config/dotfiles/profile")


@dataclass(frozen=True)
class File:
    data: bytes
    executable: bool


def render(tmp, bootstrap=False, skills=None, system=None, oh_my_zsh=False, profile="personal"):
    """Keep state, rendered templates and optional skill installation off the live home."""
    if profile == "work" and skills is not None:
        raise ValueError("The work profile skips personal team skills. Omit --skills.")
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
    data = {"laptopProfile": profile}
    if system:  # Exercise the other platform templates in tests.
        data["chezmoi"] = {"os": system}
    command += ["--override-data", json.dumps(data)]
    subprocess.run(command + ["apply", "--exclude", "scripts,externals"], check=True)
    if oh_my_zsh:
        if not (stage / ".config/terminal/work.sh").is_file():
            raise ValueError("The Oh My Zsh hook is available on macOS and Linux.")
        hook = stage / ".oh-my-zsh/custom/work.zsh"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text('if [ -r "$HOME/.config/terminal/work.sh" ]; then\n'
                        '    . "$HOME/.config/terminal/work.sh"\nfi\n', encoding="utf-8")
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
        if relative == Path(".config/git/ignore") and current:
            # Local rules come last so user exceptions still take precedence.
            existing = set(current.data.splitlines())
            missing = [rule for rule in desired.data.splitlines() if rule not in existing]
            prefix = b"".join(rule + b"\n" for rule in missing)
            desired = File(prefix + current.data, current.executable)
        if relative in (Path(".config/nvim/init.lua"), Path("AppData/Local/nvim/init.lua")):
            legacy = relative.with_suffix(".vim")
            previous = inspect_file(home, legacy)
            if previous:
                # A second startup file breaks Neovim even if init.lua matches.
                changes[legacy] = (previous, None)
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
    blocked = {key.with_suffix(".lua") for key, (_, new) in changes.items() if new is None}
    return {key: pair for key, pair in changes.items()
            if pair[0] is None and key.parts[:3] not in keep and key not in blocked}


def apply(home, changes, replace):
    conflicts = [key for key, (old, _) in changes.items() if old is not None]
    if conflicts and not replace:
        raise ValueError("Local files differ. Nothing written. Choose --keep-existing or review before --replace.")
    home.mkdir(parents=True, exist_ok=True)
    if conflicts:
        backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime(".dotfiles-backup-%Y%m%d-%H%M%S-"), dir=home))
        print(f"Backup: {backup}", flush=True)
        for key in conflicts:
            if changes[key][1] is None:
                (backup / key).parent.mkdir(parents=True, exist_ok=True)
            else:
                write(backup / key, changes[key][0])

    completed = []
    try:
        for key, (old, new) in changes.items():
            if inspect_file(home, key) != old:
                raise ValueError(f"File changed during installation: {key}")
            if new is None:
                (home / key).rename(backup / key)
            else:
                write(home / key, new)
            completed.append(key)
    except (OSError, ValueError, KeyboardInterrupt):
        for key in reversed(completed):
            old, installed = changes[key]
            if inspect_file(home, key) != installed:
                print(f"Kept concurrent change to {key}", file=sys.stderr)
            elif installed is None:
                (backup / key).rename(home / key)
            elif old is None:
                (home / key).unlink()
            else:
                write(home / key, old)
        raise


def selected_profile(home, args):
    """Keep the saved profile for unqualified reruns, including package installs."""
    existing = inspect_file(home, PROFILE_PATH)
    saved = existing.data.decode("utf-8").strip() if existing else None
    if existing and saved not in PROFILES:
        raise ValueError(f"Invalid profile in {home / PROFILE_PATH}. Expected personal or work.")
    if saved and args.profile and saved != args.profile:
        if (args.action == "apply" and not args.replace) or (args.action == "packages" and args.install):
            raise ValueError(f"This home uses the {saved} profile. Review plan before switching with apply --replace.")
    return args.profile or saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, help="laptop profile, remembered on apply")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "apply", "check"):
        sub = commands.add_parser(action)
        sub.add_argument("--bootstrap", action="store_true", help="fetch temporary chezmoi if missing")
        sub.add_argument("--skills", type=Path, nargs="?", const=ROOT.parent / "skills",
                         help="use the trusted sibling skills checkout or give its path")
        sub.add_argument("--oh-my-zsh", action="store_true", help="load shortcuts via the default custom folder")
        sub.add_argument("--runtimes", action="store_true",
                         help="include the personal mise config for Node, pnpm and Python")
        if action == "apply":
            policy = sub.add_mutually_exclusive_group()
            policy.add_argument("--replace", action="store_true", help="back up differing files before replacing")
            policy.add_argument("--keep-existing", action="store_true", help="install only missing files")
    commands.add_parser("doctor", help="show local tool availability")
    packages = commands.add_parser("packages", help="preview platform dependencies")
    packages.add_argument("--group", choices=["core", "mobile", "agents"],
                          help="install only one package group instead of the profile defaults")
    packages.add_argument("--install", action="store_true", help="actually run the package manager")
    for sub in commands.choices.values():
        sub.add_argument("--profile", choices=PROFILES, default=argparse.SUPPRESS,
                         help="profile to use instead of the default")
        sub.add_argument("--home", type=Path, default=Path.home(), help="home for configuration and profile")
    args = parser.parse_args()
    home = args.home.expanduser().absolute()
    choice = selected_profile(home, args)
    profile = choice or "personal"
    print(f"Profile: {profile}")
    if args.action == "doctor":
        return tools.doctor(profile)
    if args.action == "packages":
        if args.install and home.resolve() != Path.home().resolve():
            raise ValueError("Packages install on this computer. Omit --home or preview without --install.")
        # Keep old unprofiled installs on the original core-only default.
        group = args.group if choice else (args.group or "core")
        return tools.packages(group, args.install, profile)

    if args.runtimes and profile == "work":
        raise ValueError("The work profile skips personal mise defaults. Omit --runtimes.")
    with tempfile.TemporaryDirectory(prefix="dotfiles-") as tmp:
        stage = render(Path(tmp), args.bootstrap, args.skills,
                       oh_my_zsh=args.oh_my_zsh, profile=profile)
        if args.runtimes:
            config = stage / ".config/mise/config.toml"
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_bytes((tools.PACKAGES / "mise.toml").read_bytes())
        if choice:
            marker = stage / PROFILE_PATH
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_bytes((profile + "\n").encode("ascii"))
        changes = compare(stage, home)
        for key, (old, new) in changes.items():
            action = "BACKUP" if new is None else ("DIFF" if old else "NEW")
            print(f"{action:6}  {key}")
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
