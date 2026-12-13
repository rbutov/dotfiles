function project --description "Pick a project from CODE_ROOT or ~/code"
    set -l root "$HOME/code"
    set -q CODE_ROOT; and set root "$CODE_ROOT"
    if test (count $argv) -gt 0
        cd -- "$root/$argv[1]"
    else if type -q fzf
        set -l selected (printf '%s\n' "$root"/*/ | fzf --prompt='project > ')
        test -n "$selected"; and cd -- "$selected"
    else
        cd -- "$root"
    end
end
