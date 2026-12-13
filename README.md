# Laptop dotfiles

Choose **personal** or **work**. Both profiles use [chezmoi](https://www.chezmoi.io/) for the same Git, shell, editor and workspace setup. Work uses a smaller package list and leaves local agents, sign-ins and credentials alone.

| | Personal | Work |
| --- | --- | --- |
| Shared tools | Git, GitHub CLI, Neovim, search, shell and terminal shortcuts | Same |
| macOS packages | [Core](packages/Brewfile) plus [T3 Code Nightly, Codex and Claude Code](packages/Brewfile.agents) | [CLI only](packages/work/Brewfile), skipping all casks, mise, eza and git-delta |
| macOS mobile tools | [Optional](packages/Brewfile.mobile) | Skipped |
| Linux / WSL | [apt tools](packages/apt.txt) | [apt tools](packages/work/apt.txt) without build-essential |
| Windows | [WinGet tools](packages/winget.txt) | [WinGet tools](packages/work/winget.txt) without Windows Terminal |
| Personal agent integration | Optional [team skills](https://github.com/rbutov/skills) and tmux shortcuts | Skipped |

## Quick setup without a GitHub login

Use Python 3.9 or newer. Download [bootstrap.py](bootstrap.py) to a new folder and review it. The script fetches ZIP snapshots of the protected `main` branches over HTTPS and removes them when it exits. It needs neither Git nor the GitHub CLI. Use an installed chezmoi or let the script download a temporary [v2.75.0](https://github.com/twpayne/chezmoi/releases/tag/v2.75.0) binary and verify its [SHA-256](packages/chezmoi.sha256).

On macOS or Linux, choose `work` or `personal` on the first line. The personal profile includes both team skills. Work downloads only dotfiles and leaves existing agents alone.

```sh
laptop=work
curl -fsSL https://raw.githubusercontent.com/rbutov/dotfiles/main/bootstrap.py -o bootstrap.py &&
  python3 -I bootstrap.py "$laptop" --plan
```

Review the preview, then run

```sh
python3 -I bootstrap.py "$laptop"
python3 -I bootstrap.py "$laptop" --check
```

On Windows, choose a profile in PowerShell.

```powershell
$Laptop = "work"
Invoke-WebRequest https://raw.githubusercontent.com/rbutov/dotfiles/main/bootstrap.py -OutFile bootstrap.py -ErrorAction Stop
py -3 -I bootstrap.py $Laptop --plan
```

Run the last line without `--plan` to apply. Use `--check` to verify the files.

- **Existing files** stay in place. A check reports any local differences. For backups and replacement, use a checkout below.
- **Packages** are optional. Add `--packages --plan` to preview the platform commands. Add `--packages` on apply to run them. This requires an existing package manager. macOS personal installs include T3 Code Nightly, Codex and Claude Code.
- **Personal runtimes** are optional. Add `--runtimes` to include the [mise defaults](#personal-runtimes). Work rejects this flag.
- **Skills alone** use `python3 -I bootstrap.py skills`. This downloads only [skills](https://github.com/rbutov/skills). It stops on conflicting files.
- **Offline** setup uses extracted ZIPs and preinstalled chezmoi. Use the local commands below without `--bootstrap`. Skip package installation.

## Local setup from ~/code

Use this path to keep the repositories for updates. Clone once over public HTTPS. If you already have a trusted checkout, skip its clone line. From extracted ZIPs name the folders `dotfiles` and `skills` and skip cloning entirely.

```sh
mkdir -p "$HOME/code" && cd "$HOME/code" || exit
[ -d dotfiles/.git ] || git clone https://github.com/rbutov/dotfiles.git || exit
```

### Work laptop

Only the dotfiles checkout is needed. These commands leave existing settings in place and avoid all personal AI installers, provider-specific keybindings and Ghostty templates.

```sh
python3 dotfiles/setup.py plan --profile work --bootstrap
python3 dotfiles/setup.py apply --profile work --bootstrap --keep-existing
python3 dotfiles/setup.py packages --profile work
```

If the preview matches what you want, install the shared tools and verify the setup.

```sh
python3 dotfiles/setup.py packages --profile work --install
python3 dotfiles/setup.py check --profile work --bootstrap
```

### Personal laptop

Skip the clone line if you already have the skills checkout. On macOS the default personal package selection includes T3 Code Nightly, matching my current setup. It skips an existing T3 app or CLI and existing Codex and Claude executables. On Linux and Windows, use the [T3 installer](https://t3.codes/docs/install) and set up the providers separately.

```sh
[ -d skills/.git ] || git clone https://github.com/rbutov/skills.git || exit
python3 dotfiles/setup.py plan --profile personal --bootstrap --skills
python3 dotfiles/setup.py apply --profile personal --bootstrap --skills --keep-existing
python3 dotfiles/setup.py packages --profile personal
```

Review the preview first. Then run

```sh
python3 dotfiles/setup.py packages --profile personal --install
python3 dotfiles/setup.py check --profile personal --bootstrap --skills
```

For dotfiles alone omit `--skills`. That option runs the trusted sibling installer in a temporary home. Pass another path after `--skills` to choose a different trusted checkout. On macOS, add `--group core` to install just the main package list, `--group agents` for just the personal AI apps, or `--group mobile` for mobile tools. Xcode, SDK licenses, signing and account sign-ins remain local.

### Personal runtimes

Add `--runtimes` to personal plan, apply and check commands to manage `~/.config/mise/config.toml` from [packages/mise.toml](packages/mise.toml). This writes version preferences only. It selects [Node 26 LTS](https://nodejs.org/en/about/previous-releases), [pnpm 12](https://github.com/pnpm/pnpm/releases) and [Python 3.15](https://www.python.org/downloads/). Each series can receive patch updates. Project versions take precedence. If you have a custom mise config, keep it and merge the desired versions by hand.

With [mise](https://mise.jdx.dev/getting-started.html) installed, run these commands from your home directory after reviewing the config. The personal macOS core packages include mise. Install it separately elsewhere.

```sh
cd "$HOME" || exit
mise install node pnpm python
mise exec -- node --version
mise exec -- pnpm --version
mise exec -- python3 --version
```

Fish activates mise in a new personal session. For other shells use `mise exec` or follow the [activation instructions](https://mise.jdx.dev/getting-started.html).

### Windows PowerShell

Choose one profile on the first line. Use the same folders as on macOS and Linux.

```powershell
$Laptop = "work"  # or "personal"
New-Item -ItemType Directory -Force -Path "$HOME/code" | Out-Null
Set-Location "$HOME/code"
if (!(Test-Path dotfiles)) {
    git clone https://github.com/rbutov/dotfiles.git
    if ($LASTEXITCODE) { throw "Could not clone dotfiles" }
}
$Flags = @("--profile", $Laptop, "--bootstrap")
if ($Laptop -eq "personal") {
    if (!(Test-Path skills)) {
        git clone https://github.com/rbutov/skills.git
        if ($LASTEXITCODE) { throw "Could not clone skills" }
    }
    $Flags += "--skills"
}
py -3 dotfiles/setup.py plan @Flags
if ($LASTEXITCODE) { throw "Preview failed" }
py -3 dotfiles/setup.py apply @Flags --keep-existing
if ($LASTEXITCODE) { throw "Setup failed" }
py -3 dotfiles/setup.py packages --profile $Laptop
py -3 dotfiles/setup.py check @Flags
```

Add `--install` to the package command after reviewing the list. This assumes default home locations. Check `$PROFILE` when Windows redirects Documents. Use WSL for the Unix terminal workflow.

### Reruns and conflicts

- An explicit `apply --profile` saves the choice in `~/.config/dotfiles/profile`. Later commands read it automatically. Keep adding `--skills`, `--runtimes` and `--oh-my-zsh` when you want to include those optional files. A laptop with no saved choice keeps the original personal templates and core-only package default.
- `doctor` shows the tools for the selected profile. `packages` previews commands. Only `packages --install` runs a package manager. Work rejects personal package groups, `--skills` and `--runtimes`.
- To switch an existing installation, preview the other profile with `plan --profile`, then use `apply --profile` with `--replace` after reviewing the changes. Switching changes managed files and future package selection. It never uninstalls applications, removes skills or deletes unrelated files.
- Default apply stops before writing if a file differs. `--keep-existing` adds missing files. `check` still reports any differences. `--replace` backs up conflicting files before updating them. Managed paths reject symlinks and junctions.
- Existing Git ignore rules and exceptions stay intact. Replacement prepends missing defaults. If Neovim already has `init.vim`, `--keep-existing` skips Lua. A `BACKUP` entry means `--replace` moves the old file aside before activating `init.lua`. To revert, move Lua aside first and restore the old file.

## Daily workflow

Your login shell and existing `~/.gitconfig` stay in place. Set Git identity locally if needed. The setup assumes the default home and config locations. Check `$PROFILE` when Windows redirects Documents to OneDrive.

For **Oh My Zsh**, add `--oh-my-zsh` to the plan, apply and check commands to load shortcuts via the default custom folder. **Fish** loads shortcuts automatically in a new interactive shell. For **Zsh or Bash** without the Oh My Zsh hook, source the following from your shell startup file if you want the shortcuts.

```sh
. "$HOME/.config/terminal/work.sh"
```

| Action | Shortcut |
| --- | --- |
| Open a repository under `~/code` or `$CODE_ROOT` | `project name` or `Enter-Project name` in PowerShell |
| Pick a project or Git worktree in Fish with fzf | `project` or `Ctrl+G` |
| Open or resume a tmux session for this worktree | `dev` or `dev "/path/to/repo"` |
| Inspect changes and worktrees | `git st`, `git staged`, `git graph`, `git wt` |
| Split or move between tmux panes | `Ctrl+T` then `\|` or `-`, then use the prefix with `h j k l` |
| Resize or balance panes | `Ctrl+T` then `H J K L` or `=` |
| Switch sessions or open Lazygit | `Ctrl+T` then `u` or `g` |
| Personal only · Start Codex or Claude in the current folder | `Ctrl+T` then `a` or `y` |

**Neovim** starts offline. On version 0.12 or newer, run `:WorkPlugins`, review the prompt and restart. The [plugin list](home/dot_config/nvim/init.lua) pins four Git revisions. Use Space then `ff` to find files, `fg` to search, `gp` to inspect a Git hunk and `f=` to format explicitly. Language servers and formatters load when available locally. No project code is reformatted on save.

**Personal T3 Code** uses a fresh Codex thread with GPT-6.3 Astra at Extra High. Sign in to both Codex and Claude Code. Invoke `$research-team` for read-only investigation or `$feature-team` for implementation with report-only QA and independent review. The skills request Sol at Extra High and Opus at High. The tmux shortcuts open ordinary CLI sessions. T3 handles cross-provider delegation.

## Update, check or restore

From `~/code`, reuse the saved profile. Update any sibling skills checkout with `git -C skills pull --ff-only`. Keep the same optional flags on the Python commands as on first install.

```sh
git -C dotfiles pull --ff-only
python3 dotfiles/setup.py plan --bootstrap
python3 dotfiles/setup.py apply --bootstrap --replace
python3 dotfiles/setup.py check --bootstrap
```

Check the preview before replacement. Each replacement stores the previous files under a printed `~/.dotfiles-backup-<date>-<id>/` path with their relative layout intact. To restore a file, move the current copy aside and copy the matching file back from that backup. New files have no previous copy. `check` exits 1 for missing or differing files, including paths deliberately skipped. No automatic pruning runs.

Keep overrides in `~/.config/git/local.inc`, `~/.config/fish/work.local.fish`, `~/.config/nvim/local.lua`, `~/.config/tmux/local.conf`, `~/.config/ghostty/local.ghostty` or `work.local.ps1` beside the PowerShell profile. Keep credentials and machine-specific settings out of Git.

## Test changes

From the dotfiles checkout with chezmoi on PATH, run `python3 -B -m unittest discover -s tests -v`. The combined test uses a sibling skills checkout. On Unix, `tests/smoke.sh personal` and `tests/smoke.sh work` exercise Git, Fish, Bash, Zsh, Neovim and tmux with a disposable home and socket. For a manual trial, add `--home "/path/to/test home"` to plan, apply and check.
