# Source from ~/.zshrc or ~/.bashrc to use the shortcuts without switching shells.
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac
if command -v nvim >/dev/null 2>&1; then
    export EDITOR="${EDITOR:-nvim}"
fi
# Keep aliases and functions already provided by the user's shell.
command -v gs >/dev/null 2>&1 || alias gs='git st'
command -v gd >/dev/null 2>&1 || alias gd='git diff'
command -v gw >/dev/null 2>&1 || alias gw='git worktree list'
command -v pr >/dev/null 2>&1 || alias pr='gh pr view --web'
if command -v lazygit >/dev/null 2>&1 && ! command -v lg >/dev/null 2>&1; then
    alias lg='lazygit'
fi
if ! command -v project >/dev/null 2>&1; then
    project() {
        cd -- "${CODE_ROOT:-$HOME/code}/${1:-}" || return 1
    }
fi
if [ -x /Applications/Ghostty.app/Contents/MacOS/ghostty ] && ! command -v ghostty >/dev/null 2>&1; then
    export PATH="$PATH:/Applications/Ghostty.app/Contents/MacOS"
fi
