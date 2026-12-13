# PowerShell 7. Keep machine-specific configuration in work.local.ps1.
if ((Get-Command nvim -ErrorAction SilentlyContinue) -and !$env:EDITOR) {
    $env:EDITOR = "nvim"
}
if (Get-Module -Name PSReadLine -ListAvailable) {
    Set-PSReadLineOption -EditMode Windows
    Set-PSReadLineKeyHandler -Key Tab -Function MenuComplete
}
function Enter-Project {
    param([string] $Name = "")
    $root = if ($env:CODE_ROOT) { $env:CODE_ROOT } else { Join-Path $HOME "code" }
    Set-Location -LiteralPath (Join-Path $root $Name)
}
function Show-Worktrees { git worktree list }
function Show-RepoStatus { git status --short --branch }
function Show-PullRequest { gh pr view --web }
$localProfile = Join-Path $PSScriptRoot "work.local.ps1"
if (Test-Path -LiteralPath $localProfile -PathType Leaf) { . $localProfile }
