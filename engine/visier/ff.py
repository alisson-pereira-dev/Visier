"""Thin, testable wrappers around ffmpeg and ffprobe. Nothing outside this module spawns them."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from functools import cache
from pathlib import Path
from typing import Any

from .errors import MissingTool, VisierError

FFMPEG_INSTALL_HINT = (
    "Install FFmpeg with your package manager: `winget install Gyan.FFmpeg` (Windows), "
    "`brew install ffmpeg-full` (macOS) or `sudo apt install ffmpeg` (Debian/Ubuntu)."
)

# Captions are burned in with the `ass` filter, which needs libass. The plain Homebrew `ffmpeg` formula is built
# without it, so macOS needs `ffmpeg-full` (keg-only: its bin directory must come first on PATH).
LIBASS_FIX = (
    "Captions need an FFmpeg build with libass (the `ass` filter). "
    "macOS: `brew install ffmpeg-full` and put `$(brew --prefix ffmpeg-full)/bin` first on PATH "
    "(the plain `ffmpeg` formula has no libass). "
    "Linux: `sudo apt install ffmpeg`, or any build with libass. "
    "Windows: a full build, `winget install Gyan.FFmpeg` (gyan.dev) or BtbN."
)


def _tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise MissingTool("missing_tool", f"{name} was not found on PATH.", FFMPEG_INSTALL_HINT)
    return path


def run_ffmpeg(args: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [_tool("ffmpeg"), "-hide_banner", "-nostdin", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-12:])
        raise VisierError(
            "ffmpeg_failed",
            f"FFmpeg exited with code {proc.returncode}.",
            "Check the input file and the timeline; the last FFmpeg lines are in details.stderr.",
            {"stderr": tail, "args": args},
        )
    return proc


def run_ffprobe(args: list[str]) -> str:
    cmd = [_tool("ffprobe"), "-v", "error", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise VisierError(
            "ffprobe_failed",
            "ffprobe could not read the file.",
            "The file may be corrupt or in an unsupported container.",
            {"stderr": proc.stderr.strip()[-2000:]},
        )
    return proc.stdout


@dataclass
class StreamInfo:
    index: int
    codec_type: str
    codec_name: str
    width: int = 0
    height: int = 0
    fps: Fraction | None = None
    avg_fps: Fraction | None = None
    pix_fmt: str = ""
    sample_rate: int = 0
    channels: int = 0
    rotation: int = 0
    has_alpha: bool = False


@dataclass
class MediaInfo:
    path: Path
    duration: float
    size_bytes: int
    format_name: str
    streams: list[StreamInfo] = field(default_factory=list)

    @property
    def video(self) -> StreamInfo | None:
        return next((s for s in self.streams if s.codec_type == "video"), None)

    @property
    def audio(self) -> StreamInfo | None:
        return next((s for s in self.streams if s.codec_type == "audio"), None)

    @property
    def display_size(self) -> tuple[int, int]:
        v = self.video
        if not v:
            return (0, 0)
        if abs(v.rotation) in (90, 270):
            return (v.height, v.width)
        return (v.width, v.height)

    @property
    def is_vfr(self) -> bool:
        """Variable frame rate: nominal and average rates disagree by more than 1%."""
        v = self.video
        if not v or not v.fps or not v.avg_fps or v.avg_fps == 0:
            return False
        return abs(float(v.fps) - float(v.avg_fps)) / float(v.fps) > 0.01

    def to_dict(self) -> dict[str, Any]:
        v, a = self.video, self.audio
        w, h = self.display_size
        return {
            "path": str(self.path),
            "duration": round(self.duration, 3),
            "sizeBytes": self.size_bytes,
            "container": self.format_name,
            "video": None
            if not v
            else {
                "codec": v.codec_name,
                "width": w,
                "height": h,
                "fps": f"{v.fps.numerator}/{v.fps.denominator}" if v.fps else None,
                "vfr": self.is_vfr,
                "pixFmt": v.pix_fmt,
                "alpha": v.has_alpha,
                "rotation": v.rotation,
            },
            "audio": None if not a else {"codec": a.codec_name, "sampleRate": a.sample_rate, "channels": a.channels},
        }


def _frac(text: str | None) -> Fraction | None:
    if not text or text in ("0/0", "0"):
        return None
    try:
        value = Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None
    return value if value > 0 else None


_ALPHA_PIX = re.compile(r"(yuva|rgba|argb|bgra|abgr|gbrap|ya8|ya16)")


def probe(path: Path) -> MediaInfo:
    if not path.exists():
        raise VisierError("not_found", f"File not found: {path}", "Check the path inside the workspace.")
    out = run_ffprobe(["-show_format", "-show_streams", "-of", "json", str(path)])
    data = json.loads(out)
    fmt = data.get("format", {})
    streams: list[StreamInfo] = []
    for s in data.get("streams", []):
        rotation = 0
        for side in s.get("side_data_list", []) or []:
            if "rotation" in side:
                rotation = int(side["rotation"])
        tags = s.get("tags", {}) or {}
        if "rotate" in tags:
            rotation = int(tags["rotate"])
        pix = s.get("pix_fmt", "") or ""
        alpha = bool(_ALPHA_PIX.search(pix)) or tags.get("alpha_mode") == "1" or tags.get("ALPHA_MODE") == "1"
        streams.append(
            StreamInfo(
                index=int(s.get("index", 0)),
                codec_type=s.get("codec_type", ""),
                codec_name=s.get("codec_name", ""),
                width=int(s.get("width", 0) or 0),
                height=int(s.get("height", 0) or 0),
                fps=_frac(s.get("r_frame_rate")),
                avg_fps=_frac(s.get("avg_frame_rate")),
                pix_fmt=pix,
                sample_rate=int(s.get("sample_rate", 0) or 0),
                channels=int(s.get("channels", 0) or 0),
                rotation=rotation,
                has_alpha=alpha,
            )
        )
    duration = float(fmt.get("duration") or 0)
    if duration == 0:
        duration = max((float(s.get("duration") or 0) for s in data.get("streams", [])), default=0.0)
    return MediaInfo(
        path=path,
        duration=duration,
        size_bytes=int(fmt.get("size") or path.stat().st_size),
        format_name=fmt.get("format_name", ""),
        streams=streams,
    )


@cache
def ffmpeg_version() -> str:
    proc = subprocess.run([_tool("ffmpeg"), "-version"], capture_output=True, text=True)
    first = proc.stdout.splitlines()[0] if proc.stdout else ""
    match = re.search(r"ffmpeg version (\S+)", first)
    return match.group(1) if match else "unknown"


@cache
def encoders() -> frozenset[str]:
    proc = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True)
    names = set()
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6 and parts[0][0] in "VAS":
            names.add(parts[1])
    return frozenset(names)


@cache
def filters() -> frozenset[str]:
    proc = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-filters"], capture_output=True, text=True)
    names = set()
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and re.fullmatch(r"[TSC.|]{2,3}", parts[0]):
            names.add(parts[1])
    return frozenset(names)


def has_filter(name: str) -> bool:
    """Whether this FFmpeg build has the filter. Uses the cached `ffmpeg -filters` listing."""
    return name in filters()


def has_tool(name: str) -> bool:
    return shutil.which(name) is not None
