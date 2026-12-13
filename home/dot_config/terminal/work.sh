# Source from ~/.zshrc or ~/.bashrc to use the shortcuts without switching shells.
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac
if command -v nvim >/dev/null 2>&1; then
    export EDITOR="${EDITOR:-nvim}"
fi
alias gs='git st'
alias gd='git diff'
alias gw='git worktree list'
alias pr='gh pr view --web'
if command -v lazygit >/dev/null 2>&1; then alias lg='lazygit'; fi
project() {
    cd -- "${CODE_ROOT:-$HOME/code}/${1:-}" || return 1
}
