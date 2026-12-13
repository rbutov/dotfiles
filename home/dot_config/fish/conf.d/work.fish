# Load interactive conveniences only. Leave non-interactive commands alone.
status is-interactive; or return
for folder in /opt/homebrew/bin /usr/local/bin $HOME/.local/bin
    test -d "$folder"; and fish_add_path --global --path "$folder"
end
if test -x /Applications/Ghostty.app/Contents/MacOS/ghostty; and not type -q ghostty
    fish_add_path --global --path --append /Applications/Ghostty.app/Contents/MacOS
end
if type -q nvim
    set -q EDITOR; or set -gx EDITOR nvim
end
if not set -q ANDROID_HOME
    for sdk in "$HOME/Library/Android/sdk" "$HOME/Android/Sdk"
        if test -d "$sdk"
            set -gx ANDROID_HOME "$sdk"
            break
        end
    end
end
if set -q ANDROID_HOME
    for folder in "$ANDROID_HOME/platform-tools" "$ANDROID_HOME/emulator"
        test -d "$folder"; and fish_add_path --global --path "$folder"
    end
end
type -q mise; and mise activate fish | source
abbr -a gs 'git st'
abbr -a gd 'git diff'
abbr -a gw 'git worktree list'
abbr -a pr 'gh pr view --web'
type -q lazygit; and abbr -a lg lazygit
if type -q eza
    abbr -a ll 'eza -lah --git --group-directories-first'
else
    abbr -a ll 'ls -lah'
end
if type -q fzf
    bind \cg 'worktree; commandline -f repaint'
end
set -l local_settings "$HOME/.config/fish/work.local.fish"
test -r "$local_settings"; and source "$local_settings"
