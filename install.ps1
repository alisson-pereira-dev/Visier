# Visier installer for Windows (PowerShell). Installs FFmpeg (if missing), the visier CLI and the project files.
# Usage: .\install.ps1 [-Project C:\path] ; env VISIER_PACKAGE (default "visier[full]"), VISIER_PROFILE.
param([string]$Project = ".")
$ErrorActionPreference = "Stop"
$Package = if ($env:VISIER_PACKAGE) { $env:VISIER_PACKAGE } else { "visier[full]" }
function Say($m) { Write-Host "==> $m" -ForegroundColor Cyan }
function Have($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }

if (-not (Have "ffmpeg")) {
  Say "Installing FFmpeg with winget"
  winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
if (-not (Have "python")) { throw "Python 3.11+ is required: winget install Python.Python.3.12" }
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ is required." }

if (Have "uv") { Say "Installing $Package with uv"; uv tool install --force $Package }
else {
  if (-not (Have "pipx")) { Say "Installing pipx"; python -m pip install --user pipx; python -m pipx ensurepath }
  Say "Installing $Package with pipx"; python -m pipx install --force $Package
}
if (-not (Have "node")) { Say "Node.js 22+ not found: editing works, motion graphics need it (winget install OpenJS.NodeJS.LTS)." }

New-Item -ItemType Directory -Force -Path $Project | Out-Null
Set-Location $Project
Say "Setting up the project in $(Get-Location)"
if ($env:VISIER_PROFILE) { visier install --perfil $env:VISIER_PROFILE } else { visier install }
visier doctor
Say "Done. Put a video in workspace\input\ and open Claude Code here: /reels <name>"
