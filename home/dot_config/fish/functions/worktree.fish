function worktree --description "Jump to an existing worktree of this repository"
    if not type -q fzf
        git worktree list
        return
    end
    set -l path (git -c core.quotePath=false worktree list --porcelain | string match -r '^worktree .*' | string replace -r '^worktree ' '' | fzf --prompt='worktree > ')
    test -n "$path"; and cd -- "$path"
end
