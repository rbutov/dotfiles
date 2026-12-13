# Laptop dotfiles

My development environment for macOS, Linux and Windows. [chezmoi](https://www.chezmoi.io/) renders the platform-specific files in [home](home). The installer previews changes and checks for conflicts before writing. My [AI team skills](https://github.com/rbutov/skills) live in their own repository.

## New laptop

Start with Python 3.9+, Git and GitHub CLI. Sign in with `gh auth login` for private repo access. From a directory where both checkouts can live side by side, run

```sh
gh repo clone rbutov/dotfiles
gh repo clone rbutov/skills
cd dotfiles
python3 setup.py plan --bootstrap --skills ../skills
python3 setup.py apply --bootstrap --skills ../skills
```

On Windows, use `py -3` in place of `python3`. With a ZIP, extract both folders side by side and start from `cd dotfiles`.

- **Dotfiles only** — omit `--skills ../skills`. The flag runs the trusted checkout's installer in a temporary home.
- **Skills only** — run `python3 install.py` from the skills repository.
- **Offline** — use an existing chezmoi on PATH. If it is missing, `--bootstrap` downloads a temporary copy of [v2.75.0](https://github.com/twpayne/chezmoi/releases/tag/v2.75.0) and checks its [SHA-256](packages/chezmoi.sha256). Downloads cover Intel/AMD 64-bit and ARM64 on all three systems.
- **Existing laptop** — default application stops before any writes if a managed file differs. Use `--keep-existing` to add missing files only, or `--replace` after reviewing the list to back up and replace differences. Unrelated files are left alone. The installer refuses links and junctions along managed paths.

## Install programs separately

```sh
python3 setup.py doctor
python3 setup.py packages
python3 setup.py packages --install
```

`doctor` lists commands on PATH. `packages` previews the package manager commands. Only `--install` runs them. Review the lists before installing, especially on an existing laptop.

| System | Packages | Shell and editor |
| --- | --- | --- |
| macOS | [Homebrew bundle](packages/Brewfile) with Ghostty, mise and development tools | Fish or your current shell, tmux, Neovim, Lazygit |
| Debian / Ubuntu / WSL | [apt](packages/apt.txt) with CLI tools | Fish, tmux and Neovim. Add Lazygit or a newer Neovim separately if needed. |
| Other Linux | Use the apt list as a reference for your distribution | The Linux templates work without apt. |
| Windows | [WinGet](packages/winget.txt) with PowerShell 7 and Windows Terminal | PowerShell, Neovim and Lazygit. Use WSL for the Unix terminal workflow. |

On macOS, preview `python3 setup.py packages --group mobile` for [mobile development](packages/Brewfile.mobile) or `--group agents` for [Codex and Claude Code](packages/Brewfile.agents). Append `--install` only for the groups you want. Set up Xcode, SDK licenses, signing, T3 and account logins locally. [mise.toml](packages/mise.toml) lists optional fallback runtimes. Project-specific tool versions take priority.

## Daily workflow

Your login shell and existing `~/.gitconfig` stay in place. Set Git identity locally if needed. The setup assumes the default home and config locations. Check `$PROFILE` when Windows redirects Documents to OneDrive.

**Fish** loads shortcuts automatically in a new interactive shell. For **Zsh or Bash**, source the following from your shell startup file if you want the shortcuts.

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
| Open a Codex or Claude CLI window in the current folder | `Ctrl+T` then `a` or `y` |

**Neovim** starts offline. On version 0.12 or newer, run `:WorkPlugins`, review the prompt and restart. The [plugin list](home/dot_config/nvim/init.lua) pins four Git revisions. Use Space then `ff` to find files, `fg` to search, `gp` to inspect a Git hunk and `f=` to format explicitly. Language servers and formatters load when available locally. No project code is reformatted on save.

**T3 Code** uses a fresh Codex thread with GPT-6.3 Astra at Extra High. Sign in to both Codex and Claude Code. Invoke `$research-team` for read-only investigation or `$feature-team` for implementation with report-only QA and independent review. The skills request Sol at Extra High and Opus at High. The tmux shortcuts open ordinary CLI sessions. T3 handles cross-provider delegation.

## Update, check or restore

```sh
git pull --ff-only
git -C ../skills pull --ff-only
python3 setup.py plan --bootstrap --skills ../skills
python3 setup.py apply --bootstrap --skills ../skills --replace
python3 setup.py check --bootstrap --skills ../skills
```

Check the preview before replacement. Each replacement stores the previous files under a printed `~/.dotfiles-backup-<date>-<id>/` path with their relative layout intact. To restore a file, move the current copy aside and copy the matching file back from that backup. New files have no previous copy. `check` exits 1 for missing or differing files, including paths deliberately skipped. No automatic pruning runs.

Keep overrides in `~/.config/git/local.inc`, `~/.config/fish/work.local.fish`, `~/.config/nvim/local.lua`, `~/.config/tmux/local.conf`, `~/.config/ghostty/local.ghostty` or `work.local.ps1` beside the PowerShell profile. Keep credentials and machine-specific settings out of Git.

## Test changes

With chezmoi on PATH, run `python3 -B -m unittest discover -s tests -v`. The combined test uses a sibling skills checkout. On Unix, `tests/smoke.sh` exercises Git, Fish, Bash, Zsh, Neovim and tmux with a disposable home and socket. For a manual trial, add `--home "/path/to/test home"` to plan, apply and check.
