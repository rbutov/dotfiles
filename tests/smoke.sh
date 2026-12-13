#!/bin/sh
# Optional real-program checks. All terminals use a disposable socket and home.
set -eu
cd "$(dirname "$0")/.."
sandbox=$(mktemp -d)
export HOME="$sandbox/home" TMUX_TMPDIR="$sandbox"
unset TMUX TMUX_PANE XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME XDG_CACHE_HOME
unset GIT_CONFIG_GLOBAL GIT_DIR GIT_WORK_TREE NVIM_APPNAME
cleanup() {
    socket="$sandbox/tmux-$(id -u)/default"
    if [ -S "$socket" ]; then tmux -S "$socket" kill-server >/dev/null 2>&1 || true; fi
    rm -rf "$sandbox"
}
trap cleanup EXIT
python3 -B setup.py apply
python3 -B setup.py check
export PATH="$HOME/.local/bin:$PATH"
test "$(git config --get alias.st)" = "status --short --branch"
fish -ic 'type -q project; and type -q worktree; and abbr --query gs' </dev/null
for shell in bash zsh; do
    # Expand the positional argument inside the shell being tested.
    # shellcheck disable=SC2016
    "$shell" -ec '. "$1"; type project >/dev/null' smoke "$HOME/.config/terminal/work.sh"
done
nvim --headless '+lua if vim.fn.exists(":WorkPlugins") ~= 2 or vim.v.errmsg ~= "" then vim.cmd("cquit") end' +qa
mkdir -p "$HOME/code"
git init --quiet -b main "$HOME/code/one project"
cd "$HOME/code/one project"
git -c user.name=Test -c user.email=test@example.invalid commit --quiet --allow-empty -m init
git worktree add --quiet -b test '../two'
first=$(dev --detach)
test "$(dev --detach)" = "$first"
test "$(dev --detach ../two)" != "$first"
test "$(tmux list-panes -a | wc -l)" -eq 4
test "$(tmux show-options -gv prefix)" = C-t
echo 'Shell, Git, editor and workspace checks passed.'
