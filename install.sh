#!/usr/bin/env sh
# Visier installer for macOS and Linux. Installs FFmpeg (if missing), the visier CLI and the project files.
# Usage: sh install.sh [project-folder]     Env: VISIER_PACKAGE (default "visier[full]"), VISIER_PROFILE.
set -eu

PROJECT="${1:-.}"
PACKAGE="${VISIER_PACKAGE:-visier[full]}"

say() { printf '\033[1m==>\033[0m %s\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }

if ! have ffmpeg; then
  say "Installing FFmpeg"
  if have brew; then brew install ffmpeg
  elif have apt-get; then sudo apt-get update && sudo apt-get install -y ffmpeg
  elif have dnf; then sudo dnf install -y ffmpeg
  elif have pacman; then sudo pacman -S --noconfirm ffmpeg
  else echo "Install FFmpeg with your package manager and run this again." >&2; exit 1; fi
fi

if ! have python3; then echo "Python 3.11+ is required: https://www.python.org/downloads/" >&2; exit 1; fi
python3 - <<'PY' || { echo "Python 3.11+ is required." >&2; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)
PY

if have uv; then
  say "Installing $PACKAGE with uv"; uv tool install --force "$PACKAGE"
else
  if ! have pipx; then say "Installing pipx"; python3 -m pip install --user pipx && python3 -m pipx ensurepath; fi
  say "Installing $PACKAGE with pipx"; python3 -m pipx install --force "$PACKAGE"
fi

if ! have node; then
  say "Node.js 22+ not found: editing works, motion graphics need it (https://nodejs.org)."
fi

mkdir -p "$PROJECT" && cd "$PROJECT"
say "Setting up the project in $(pwd)"
if [ -n "${VISIER_PROFILE:-}" ]; then visier install --perfil "$VISIER_PROFILE"; else visier install; fi
visier doctor || true
say "Done. Put a video in workspace/input/ and open Claude Code here: /reels <name>"
