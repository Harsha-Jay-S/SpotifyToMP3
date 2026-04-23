<#
.SYNOPSIS
Installs SpotifyToMP3 v3.0 on Windows.
#>

$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "SpotifyToMP3 Installer"

function Write-Info { param([string]$msg) Write-Host "  ●  $msg" -ForegroundColor Cyan }
function Write-Ok   { param([string]$msg) Write-Host "  ✔  $msg" -ForegroundColor Green }
function Write-Err  { param([string]$msg) Write-Host "  ✖  $msg" -ForegroundColor Red; exit 1 }

Write-Host "   ██████╗ ██████╗  ██████╗ ████████╗██╗███████╗██╗   ██╗" -ForegroundColor Green
Write-Host "  ██╔════╝ ██╔══██╗██╔═══██╗╚══██╔══╝██║██╔════╝╚██╗ ██╔╝" -ForegroundColor Green
Write-Host "  ╚█████╗  ██████╔╝██║   ██║   ██║   ██║█████╗   ╚████╔╝ " -ForegroundColor Green
Write-Host "   ╚═══██╗ ██╔═══╝ ██║   ██║   ██║   ██║██╔══╝    ╚██╔╝  " -ForegroundColor Green
Write-Host "  ██████╔╝ ██║     ╚██████╔╝   ██║   ██║██║        ██║   " -ForegroundColor Green
Write-Host "  ╚═════╝  ╚═╝      ╚═════╝    ╚═╝   ╚═╝╚═╝        ╚═╝   " -ForegroundColor Green
Write-Host "      Installer v3.0  -  ephemeral venv edition" -ForegroundColor White
Write-Host "──────────────────────────────────────────────────────────" -ForegroundColor Green

# 1. Check Python
Write-Info "Checking Python 3..."
if (-not (Get-Command "python" -ErrorAction SilentlyContinue)) {
    Write-Err "Python is not installed or not in PATH."
}

$pyVer = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$pyVer -lt [version]"3.8") {
    Write-Err "Python 3.8+ is required (found $pyVer)"
}
Write-Ok "Found Python $pyVer"

# 2. Check venv
Write-Info "Checking venv module..."
$venvHelp = python -m venv --help 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Err "venv module not working."
}
Write-Ok "venv module available"

# 3. Locate script
$scriptSrc = Join-Path $PSScriptRoot "spotifytomp3.py"
if (-not (Test-Path $scriptSrc)) {
    Write-Err "spotifytomp3.py not found next to install.ps1"
}

# 4. Install directory
$installDir = Join-Path $env:USERPROFILE ".local\bin"
if (-not (Test-Path $installDir)) {
    New-Item -ItemType Directory -Path $installDir -Force | Out-Null
}

$destScript = Join-Path $installDir "spotifytomp3.py"
$destBat = Join-Path $installDir "spotifytomp3.bat"

Write-Info "Installing -> $destScript"
Copy-Item -Path $scriptSrc -Destination $destScript -Force

# Create wrapper batch file
"@echo off`r`npython `"%USERPROFILE%\.local\bin\spotifytomp3.py`" %*" | Out-File -FilePath $destBat -Encoding ASCII
Write-Ok "Installed wrapper to $destBat"

# 5. Path
$userPath = [Environment]::GetEnvironmentVariable("PATH", "User")
if ($userPath -notmatch [regex]::Escape($installDir)) {
    [Environment]::SetEnvironmentVariable("PATH", "$installDir;$userPath", "User")
    Write-Ok "Added $installDir to PATH"
    Write-Host "  Restart your terminal for PATH changes to take effect." -ForegroundColor Yellow
} else {
    Write-Ok "PATH already configured"
}

# 6. Library
$libDir = Join-Path $env:USERPROFILE "spotify_songs"
if (-not (Test-Path $libDir)) {
    New-Item -ItemType Directory -Path $libDir -Force | Out-Null
}
Write-Ok "Library folder: $libDir"

Write-Host "──────────────────────────────────────────────────────────" -ForegroundColor Green
Write-Host "  ✔  SpotifyToMP3 v3.0 installed!" -ForegroundColor Green
Write-Host "  Run: spotifytomp3" -ForegroundColor White
