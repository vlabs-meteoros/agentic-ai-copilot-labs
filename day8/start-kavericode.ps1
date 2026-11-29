<#
.SYNOPSIS
  Day 8 (Lab 23): make your own working copies of the KaveriCode assistant and of KaveriLeave, the small project
  it works on, and open KaveriCode in VS Code.

.DESCRIPTION
  Copies day8\kavericode to Desktop\kavericode and day8\kaveri-leave to Desktop\kaveri-leave (outside this repository,
  so your changes never block a later "git pull"). Each copy becomes a Git repository with one starting commit,
  tagged 'start', so you can see (and undo) every change the assistant or Copilot makes.

  Terminals in the KaveriCode window get the labs' .venv\Scripts on the PATH (no activation needed), LABS_ENV (this
  repository's .env, for the Azure and MongoDB values) and KAVERICODE_WORKSPACE (Desktop\kaveri-leave: the project
  the assistant works on).

  Your conversations (in MongoDB) and long-term memories (in %USERPROFILE%\.kavericode) are not touched by -Reset.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1
  powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1 -Reset               # fresh copies of both
  powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1 -Reset -ProjectOnly  # a fresh KaveriLeave only
#>
param(
    [string]$Destination = (Join-Path ([Environment]::GetFolderPath("Desktop")) "kavericode"),
    [string]$Project = (Join-Path ([Environment]::GetFolderPath("Desktop")) "kaveri-leave"),
    [switch]$Reset,
    [switch]$ProjectOnly,
    [switch]$NoOpen
)
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvScripts = Join-Path $RepoRoot ".venv\Scripts"
$VenvPy = Join-Path $VenvScripts "python.exe"

function Open-InCode($path) {
    if ($NoOpen) { return }
    if (Get-Command code -ErrorAction SilentlyContinue) {
        code -n $path
        Write-Host "Opened in a NEW VS Code window. Keep this window open too." -ForegroundColor Green
    } else {
        Write-Host "Open it yourself: File > Open Folder... > $path" -ForegroundColor Yellow
    }
}

function New-Copy($source, $target, $message, $settings) {
    # Copy $source to $target (with .vscode\settings.json if $settings is given) as a fresh Git repository tagged 'start'.
    # Returns $false if $target exists and -Reset wasn't given.
    if (Test-Path $target) {
        if (-not $Reset) { return $false }
        $old = "$target-old-$(Get-Date -Format yyyyMMdd-HHmmss)"
        try {
            Rename-Item $target $old -ErrorAction Stop
        } catch {
            Write-Host "Can't move $target because it's open in another window (or KaveriCode is still running in it)." -ForegroundColor Yellow
            Write-Host "Quit KaveriCode (/quit), close that VS Code window (File > Close Window), then run this command again." -ForegroundColor Yellow
            exit 1
        }
        Write-Host "Your previous copy was moved to $old"
    }
    Copy-Item $source $target -Recurse
    Get-ChildItem $target -Recurse -Directory -Include "__pycache__", ".pytest_cache" | Remove-Item -Recurse -Force
    [IO.File]::WriteAllText((Join-Path $target ".gitignore"), "__pycache__/`n*.pyc`n.venv/`n.pytest_cache/`n.env`n")
    if ($settings) {
        $vscode = Join-Path $target ".vscode"
        New-Item -ItemType Directory -Force $vscode | Out-Null
        # WriteAllText writes UTF-8 without a BOM
        [IO.File]::WriteAllText((Join-Path $vscode "settings.json"), ($settings | ConvertTo-Json))
    }
    if (Get-Command git -ErrorAction SilentlyContinue) {
        git -C $target init -q
        git -C $target config core.safecrlf false
        git -C $target config user.name "Lab participant"
        git -C $target config user.email "lab@example.com"
        git -C $target add -A
        git -C $target commit -q -m $message
        git -C $target tag start
    }
    Write-Host "Copied to $target (Git repository, tagged 'start')" -ForegroundColor Green
    return $true
}

$null = New-Copy (Join-Path $PSScriptRoot "kaveri-leave") $Project "KaveriLeave starting point" $null
if ($ProjectOnly) {
    Write-Host "KaveriLeave is fresh. Your KaveriCode window can go on as before."
    return
}

# VS Code for KaveriCode: the labs' Python, pytest in the Testing view, and terminals that need no activation
$settings = [ordered]@{
    "python.defaultInterpreterPath"       = $VenvPy
    "python.terminal.activateEnvironment" = $false
    "python.testing.pytestEnabled"        = $true
    "python.testing.unittestEnabled"      = $false
    "python.testing.pytestArgs"           = @("tests")
    "terminal.integrated.env.windows"     = [ordered]@{
        "PATH"                 = "$VenvScripts;`${env:PATH}"
        "LABS_ENV"             = (Join-Path $RepoRoot ".env")
        "KAVERICODE_WORKSPACE" = $Project
    }
}
if (-not (New-Copy (Join-Path $PSScriptRoot "kavericode") $Destination "KaveriCode starting point" $settings)) {
    Write-Host "$Destination already exists: opening it (use -Reset for fresh copies)."
}

if (-not (Test-Path $VenvPy)) {
    Write-Host "Warning: $VenvPy not found. Run setup\setup-windows.ps1 first." -ForegroundColor Yellow
}
Write-Host "`nIn the KaveriCode window's terminal:"
Write-Host "  python -m pytest              (the assistant's own tests)" -ForegroundColor Cyan
Write-Host "  python -m kavericode          (start the assistant; it works on $Project)" -ForegroundColor Cyan
Open-InCode $Destination
