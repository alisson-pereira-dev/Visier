#!/usr/bin/env sh
# Visier installer for macOS and Linux. Installs FFmpeg (if missing), the visier CLI and the project files.
# Safe to run again: every step is checked first and nothing that is already fine is reinstalled.
# Usage: sh install.sh [project-folder]     Env: VISIER_PACKAGE (default "visier[full]"), VISIER_PROFILE.
set -eu

PROJECT="${1:-.}"
PACKAGE="${VISIER_PACKAGE:-visier[full]}"

say() { printf '\033[1m==>\033[0m %s\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }

# Captions are burned in with the `ass` filter, which needs libass. The plain Homebrew `ffmpeg` formula has none,
# so on macOS we install `ffmpeg-full`. It is keg-only: its bin directory has to come first on PATH.
has_ass() { ffmpeg -hide_banner -filters 2>/dev/null | grep -q " ass "; }
ffmpeg_version() { ffmpeg -version 2>/dev/null | awk 'NR==1 {print $3}'; }
install_ffmpeg_full() {
  brew install ffmpeg-full
  FFBIN="$(brew --prefix ffmpeg-full)/bin"
  PATH="$FFBIN:$PATH"; export PATH
  say "ffmpeg-full is keg-only. Add this line to your shell profile (~/.zshrc):  export PATH=\"$FFBIN:\$PATH\""
}

if ! have ffmpeg; then
  say "→ installing FFmpeg"
  if have brew; then install_ffmpeg_full
  elif have apt-get; then sudo apt-get update && sudo apt-get install -y ffmpeg
  elif have dnf; then sudo dnf install -y ffmpeg
  elif have pacman; then sudo pacman -S --noconfirm ffmpeg
  else echo "Install FFmpeg with your package manager and run this again." >&2; exit 1; fi
elif ! has_ass && have brew; then
  say "→ installing ffmpeg-full: your FFmpeg $(ffmpeg_version) has no libass (the \`ass\` filter, needed for captions)"
  install_ffmpeg_full
fi
if has_ass; then
  say "✓ FFmpeg already installed (version $(ffmpeg_version), libass ok)"
else
  echo "Warning: this FFmpeg has no libass (\`ass\` filter), so captions will fail." >&2
  echo "  macOS: brew install ffmpeg-full, then put \$(brew --prefix ffmpeg-full)/bin first on PATH." >&2
  echo "  Linux: sudo apt install ffmpeg (or any build with libass)." >&2
fi

if ! have python3; then echo "Python 3.11+ is required: https://www.python.org/downloads/" >&2; exit 1; fi
python3 - <<'PY' || { echo "Python 3.11+ is required." >&2; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)
PY
say "✓ Python already installed (version $(python3 -c 'import platform; print(platform.python_version())'))"

# The visier CLI: install it when absent, upgrade it when it is there (a no-op if it is already the latest).
visier_version() { visier --version 2>/dev/null | awk '{print $2}'; }
managed_by() {
  if have uv && uv tool list 2>/dev/null | grep -q '^visier '; then echo uv
  elif have pipx && pipx list --short 2>/dev/null | grep -q '^visier '; then echo pipx
  fi
}

BEFORE="$(visier_version || true)"
if [ -z "$BEFORE" ]; then
  say "→ installing $PACKAGE"
  if have uv; then
    uv tool install "$PACKAGE"
  else
    if ! have pipx; then say "→ installing pipx"; python3 -m pip install --user pipx && python3 -m pipx ensurepath; fi
    python3 -m pipx install "$PACKAGE"
  fi
else
  TOOL="$(managed_by || true)"
  if [ -z "$TOOL" ]; then
    say "✓ visier already installed (version $BEFORE, not managed by uv or pipx: left as it is)"
  else
    say "→ checking for a newer visier (installed: $BEFORE)"
    if [ "$TOOL" = uv ]; then uv tool upgrade visier; else python3 -m pipx upgrade visier; fi
    AFTER="$(visier_version || true)"
    if [ "$AFTER" = "$BEFORE" ]; then say "✓ visier already installed (version $BEFORE)"
    else say "✓ visier updated ($BEFORE → $AFTER)"; fi
  fi
fi

if have node; then
  say "✓ Node.js already installed (version $(node --version))"
else
  say "Node.js 22+ not found: editing works, motion graphics need it (https://nodejs.org)."
fi

mkdir -p "$PROJECT" && cd "$PROJECT"
say "Setting up the project in $(pwd)"
# `visier install` is idempotent too: it checks each step and only does what is missing.
if [ -n "${VISIER_PROFILE:-}" ]; then visier install --perfil "$VISIER_PROFILE"; else visier install; fi
visier doctor || true
say "Done. Put a video in workspace/input/ and open Claude Code here: /reels <name>"
