# Visier installer for Windows (PowerShell). Installs FFmpeg (if missing), the visier CLI and the project files.
# Safe to run again: every step is checked first and nothing that is already fine is reinstalled.
# Usage: .\install.ps1 [-Project C:\path] ; env VISIER_PACKAGE (default "visier[full]"), VISIER_PROFILE.
param([string]$Project = ".")
$ErrorActionPreference = "Stop"
$Package = if ($env:VISIER_PACKAGE) { $env:VISIER_PACKAGE } else { "visier[full]" }
function Say($m) { Write-Host "==> $m" -ForegroundColor Cyan }
function Have($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function RefreshPath { $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") }

# Captions need the `ass` filter (libass), which only "full" FFmpeg builds have. Gyan.FFmpeg is a full build.
function HasAss { try { [bool]((& ffmpeg -hide_banner -filters 2>$null) -match " ass ") } catch { $false } }
function FfmpegVersion { try { ((& ffmpeg -version 2>$null | Select-Object -First 1) -split " ")[2] } catch { "unknown" } }

if (-not (Have "ffmpeg")) {
  Say "-> installing FFmpeg with winget"
  winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
  RefreshPath
}
if (HasAss) {
  Say "OK FFmpeg already installed (version $(FfmpegVersion), libass ok)"
} else {
  Write-Warning "This FFmpeg has no libass (the ass filter), so captions will fail. Install a full build: winget install Gyan.FFmpeg (gyan.dev) or BtbN."
}

if (-not (Have "python")) { throw "Python 3.11+ is required: winget install Python.Python.3.12" }
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ is required." }
Say "OK Python already installed (version $(python -c 'import platform; print(platform.python_version())'))"

# The visier CLI: install it when absent, upgrade it when it is there (a no-op if it is already the latest).
function VisierVersion { try { ((& visier --version 2>$null) -split " ")[1] } catch { $null } }
function ManagedBy {
  if ((Have "uv") -and ((& uv tool list 2>$null) -match "^visier ")) { return "uv" }
  if ((Have "pipx") -and ((& pipx list --short 2>$null) -match "^visier ")) { return "pipx" }
  return $null
}

$Before = VisierVersion
if (-not $Before) {
  Say "-> installing $Package"
  if (Have "uv") { uv tool install $Package }
  else {
    if (-not (Have "pipx")) { Say "-> installing pipx"; python -m pip install --user pipx; python -m pipx ensurepath }
    python -m pipx install $Package
  }
} else {
  $Tool = ManagedBy
  if (-not $Tool) {
    Say "OK visier already installed (version $Before, not managed by uv or pipx: left as it is)"
  } else {
    Say "-> checking for a newer visier (installed: $Before)"
    if ($Tool -eq "uv") { uv tool upgrade visier } else { python -m pipx upgrade visier }
    $After = VisierVersion
    if ($After -eq $Before) { Say "OK visier already installed (version $Before)" }
    else { Say "OK visier updated ($Before -> $After)" }
  }
}

if (Have "node") { Say "OK Node.js already installed (version $(node --version))" }
else { Say "Node.js 22+ not found: editing works, motion graphics need it (winget install OpenJS.NodeJS.LTS)." }

New-Item -ItemType Directory -Force -Path $Project | Out-Null
Set-Location $Project
Say "Setting up the project in $(Get-Location)"
# `visier install` is idempotent too: it checks each step and only does what is missing.
if ($env:VISIER_PROFILE) { visier install --perfil $env:VISIER_PROFILE } else { visier install }
visier doctor
Say "Done. Put a video in workspace\input\ and open Claude Code here: /reels <name>"
