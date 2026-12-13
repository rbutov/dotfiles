"""Optional downloads and platform package commands. No account configuration."""

import hashlib
import os
import shlex
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

PACKAGES = Path(__file__).resolve().parents[1] / "packages"
VERSION = "2.75.0"


def chezmoi(tmp, bootstrap):
    local = shutil.which("chezmoi")
    if local:
        return local
    if not bootstrap:
        raise ValueError("Install chezmoi or add --bootstrap for a temporary verified copy.")
    arch = {"arm64": "arm64", "aarch64": "arm64", "amd64": "amd64", "x86_64": "amd64"}
    machine = arch.get(platform.machine().lower())
    system = platform.system().lower()
    windows = system == "windows"
    suffix = "zip" if windows else "tar.gz"
    name = f"chezmoi_{VERSION}_{system}_{machine}.{suffix}"
    checksums = dict(line.split()[::-1] for line in (PACKAGES / "chezmoi.sha256").read_text().splitlines())
    if name not in checksums:
        raise ValueError("Unsupported download platform. Install chezmoi separately.")
    print(f"Fetching chezmoi {VERSION} for {system} {machine} into temporary storage")
    url = f"https://github.com/twpayne/chezmoi/releases/download/v{VERSION}/{name}"
    archive = tmp / name
    with urllib.request.urlopen(url, timeout=60) as response, archive.open("wb") as output:
        shutil.copyfileobj(response, output)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != checksums[name]:
        raise ValueError("chezmoi checksum mismatch. Download discarded.")
    exe = tmp / ("chezmoi.exe" if windows else "chezmoi")
    if windows:
        with zipfile.ZipFile(archive) as package:
            exe.write_bytes(package.read(exe.name))
    else:
        with tarfile.open(archive) as package:
            exe.write_bytes(package.extractfile(exe.name).read())
        exe.chmod(0o700)
    return str(exe)


def package_commands(system, group, profile="personal"):
    if group is None:
        commands = package_commands(system, "core", profile)
        if profile == "personal" and system == "darwin":
            commands += package_commands(system, "agents", profile)
        return commands
    if profile == "work" and group != "core":
        raise ValueError("The work profile includes only the core CLI tools.")
    folder = PACKAGES / "work" if profile == "work" else PACKAGES
    if system == "darwin":
        suffix = "" if group == "core" else "." + group
        return [["brew", "bundle", "install", "--no-upgrade", "--file", str(folder / ("Brewfile" + suffix))]]
    if group != "core":
        raise ValueError("The mobile and agents package groups currently use macOS Homebrew.")
    if system == "windows":
        ids = (folder / "winget.txt").read_text().split()
        return [["winget", "install", "--exact", "--id", app, "--no-upgrade"] for app in ids]
    if system == "linux" and shutil.which("apt-get"):
        tools = (folder / "apt.txt").read_text().split()
        prefix = [] if os.geteuid() == 0 else ["sudo"]
        return [prefix + ["apt-get", "update"], prefix + ["apt-get", "install", *tools]]
    raise ValueError("Use the package list as a guide on this distribution. Configs work independently.")


def packages(group, install, profile="personal"):
    commands = package_commands(platform.system().lower(), group, profile)
    for command in commands:
        if command[0] == "brew":
            manifest = Path(command[-1]).read_text(encoding="utf-8")
            entries = re.findall(r'^(?:brew|cask) "([^"]+)"', manifest, re.MULTILINE)
            print("Brewfile entries: " + ", ".join(entries))
        print(subprocess.list2cmdline(command) if sys.platform == "win32" else shlex.join(command))
    if install:
        for command in commands:
            subprocess.run(command, check=True)
    else:
        print("Preview only. Add --install to run these commands.")


def doctor(profile="personal"):
    tools = ["git", "gh", "chezmoi", "nvim", "rg", "fd", "fzf", "jq"]
    tools += ["pwsh", "winget"] if sys.platform == "win32" else ["fish", "tmux"]
    if sys.platform in ("win32", "darwin"):
        tools.append("lazygit")
    if profile == "personal":
        tools += ["t3", "codex", "claude"]
        if sys.platform == "darwin":
            tools += ["mise", "ghostty"]
    for name in tools:
        path = shutil.which(name)
        if name == "t3" and not path and sys.platform == "darwin":
            path = next((str(folder / app) for folder in (Path("/Applications"), Path.home() / "Applications")
                         for app in ("T3 Code (Nightly).app", "T3 Code.app") if (folder / app).is_dir()), None)
        if name == "ghostty" and not path and sys.platform == "darwin":
            path = shutil.which("/Applications/Ghostty.app/Contents/MacOS/ghostty")
        if name == "fd" and not path:
            path = shutil.which("fdfind")
        print(f"{name:10} {path or 'missing from PATH'}")
