#!/usr/bin/env python3
"""Set up a laptop or just the team skills from public GitHub snapshots."""

import argparse
import io
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from urllib.request import urlopen
import zipfile

# Use protected main by default. A release copy can pin full commit IDs here.
REFS = {"dotfiles": "refs/heads/main", "skills": "refs/heads/main"}
MAX_DOWNLOAD = 5 * 1024 * 1024
MAX_EXPANDED = 32 * 1024 * 1024


def download(repo, destination):
    ref = REFS[repo]
    url = f"https://codeload.github.com/rbutov/{repo}/zip/{ref}"
    print(f"Downloading rbutov/{repo} at {ref}", flush=True)
    with urlopen(url, timeout=60) as response:
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError(f"Oversized archive for {repo}")

    # Only create regular files below a fresh directory. Never extract links.
    root = repo + "-" + ref.split("/")[-1]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_EXPANDED:
            raise ValueError(f"Oversized contents for {repo}")
        for entry in archive.infolist():
            name = entry.filename
            parts = name.rstrip("/").split("/")
            if (parts[0] != root or any(p in ("", ".", "..") for p in parts)
                    or "\\" in name or ":" in name or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError(f"Unsafe path in {repo} archive")
            if entry.is_dir():
                continue
            path = destination.joinpath(*parts[1:])
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(archive.read(entry))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("personal", "work", "skills"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="preview changes only")
    mode.add_argument("--check", action="store_true", help="verify installed files only")
    parser.add_argument("--home", type=Path, help="alternative destination for configuration files")
    parser.add_argument("--oh-my-zsh", action="store_true", help="install the optional shell hook")
    parser.add_argument("--runtimes", action="store_true", help="include personal mise version defaults")
    parser.add_argument("--packages", action="store_true", help="install platform packages, preview with --plan")
    args = parser.parse_args(argv)
    if args.profile != "personal" and args.runtimes:
        parser.error("--runtimes requires the personal profile")
    if args.profile == "skills" and (args.oh_my_zsh or args.packages):
        parser.error("skills only supports --plan, --check and --home")
    if args.packages and (args.check or (args.home and not args.plan)):
        parser.error("package installation cannot be combined with --check or an alternate home")

    home = ["--home", str(args.home.expanduser().absolute())] if args.home else []
    python = [sys.executable, "-E", "-s", "-B"]
    with tempfile.TemporaryDirectory(prefix="laptop-") as tmp:
        base = Path(tmp)
        if args.profile in ("personal", "skills"):
            download("skills", base / "skills")
        if args.profile == "skills":
            flags = ["--dry-run"] if args.plan else (["--check"] if args.check else [])
            subprocess.run([*python, "skills/install.py", *flags, *home], cwd=base, check=True)
            return

        download("dotfiles", base / "dotfiles")
        action = "plan" if args.plan else ("check" if args.check else "apply")
        common = ["--profile", args.profile, *home]
        flags = ["--bootstrap"]
        if args.profile == "personal":
            flags.append("--skills")
        if args.oh_my_zsh:
            flags.append("--oh-my-zsh")
        if args.runtimes:
            flags.append("--runtimes")
        if action == "apply":
            flags.append("--keep-existing")
        setup = [*python, "dotfiles/setup.py"]
        subprocess.run([*setup, action, *common, *flags], cwd=base, check=True)
        if args.packages:
            install = [] if args.plan else ["--install"]
            subprocess.run([*setup, "packages", *common, *install], cwd=base, check=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(f"Bootstrap failed: {error}")
