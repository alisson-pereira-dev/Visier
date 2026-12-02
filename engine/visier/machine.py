"""`visier doctor`: environment checks and a short benchmark of this machine (spec 002)."""

from __future__ import annotations

import os
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from . import exe, ff
from .errors import VisierError
from .jsonio import read_json, write_json

HW_ENCODERS = {
    "h264_nvenc": "NVIDIA NVENC",
    "h264_qsv": "Intel Quick Sync",
    "h264_amf": "AMD AMF",
    "h264_videotoolbox": "Apple VideoToolbox",
    "h264_vaapi": "VA-API",
}

PROFILE_MODELS = {"leve": "small", "padrao": "medium", "completo": "large-v3"}


def machine_file() -> Path:
    return Path(os.environ.get("VISIER_HOME", Path.home() / ".visier")) / "machine.json"


def total_ram_gb() -> float:
    if sys.platform != "win32":
        try:
            if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
                return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024**3
        except (ValueError, OSError):
            pass
    if sys.platform == "win32":  # pragma: no cover - exercised on Windows CI
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MemStatus()
        stat.dwLength = ctypes.sizeof(MemStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        return stat.ullTotalPhys / 1024**3
    return 0.0


def _check(name: str, ok: bool, detail: str, fix: str = "", optional: bool = False) -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail, "fix": "" if ok else fix, "optional": optional}


def _python_module(name: str) -> bool:
    import importlib.util

    return importlib.util.find_spec(name) is not None


def _node_major() -> int:
    if not exe.resolve_exe("node"):
        return 0
    try:
        out = exe.run_exe(["node", "--version"], timeout=15).stdout.strip()
        return int(out.lstrip("v").split(".")[0])
    except (VisierError, ValueError):
        return 0


def detect_gpu_encoders() -> list[str]:
    """Encoders compiled into FFmpeg AND able to open a device here (a listed encoder may not work)."""
    available = [e for e in HW_ENCODERS if e in ff.encoders()]
    working = []
    for enc in available:
        try:
            ff.run_ffmpeg(
                ["-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2", "-c:v", enc, "-f", "null", "-"],
                timeout=20,
            )
            working.append(enc)
        except Exception:
            continue
    return working


def choose_profile(ram_gb: float, cores: int, gpu: bool) -> str:
    if ram_gb >= 16 and (cores >= 8 or gpu):
        return "completo"
    if ram_gb >= 8 and cores >= 4:
        return "padrao"
    return "leve"


PROFILES = tuple(PROFILE_MODELS)  # leve, padrao, completo


def detected_profile() -> str:
    """The profile this machine earns: what `visier doctor` measured, or RAM and cores when it has not run."""
    saved = load_machine() or {}
    return str(saved.get("profile") or choose_profile(total_ram_gb(), os.cpu_count() or 1, False))


def resolve_profile(flag: str | None, config_value: str | None, detected: str) -> tuple[str, str]:
    """(profile, source). Precedence: the --perfil flag, then `hardwareProfile` in the config, then detection."""
    if flag:
        return flag, "flag"
    if config_value and config_value != "auto":
        return config_value, "config"
    return detected, "auto"


def checks() -> list[dict[str, Any]]:
    out = []
    has_ffmpeg = ff.has_tool("ffmpeg") and ff.has_tool("ffprobe")
    out.append(
        _check(
            "ffmpeg",
            has_ffmpeg,
            ff.ffmpeg_version() if has_ffmpeg else "not found",
            ff.FFMPEG_INSTALL_HINT,
        )
    )
    if has_ffmpeg:
        needed = {"libx264": "H.264 encoder", "libass": "caption burn-in (ass filter)", "libvpx-vp9": "alpha overlays"}
        encs = ff.encoders()
        out.append(_check("libx264", "libx264" in encs, needed["libx264"], "Install an FFmpeg build with libx264."))
        out.append(_check("libass", ff.has_filter("ass"), needed["libass"], ff.LIBASS_FIX))
        out.append(
            _check(
                "libvpx-vp9",
                "libvpx-vp9" in encs,
                needed["libvpx-vp9"],
                "Motion overlays need libvpx (VP9) to keep transparency.",
                optional=True,
            )
        )
    py_ok = tuple(int(x) for x in platform.python_version_tuple()[:2]) >= (3, 11)
    out.append(_check("python", py_ok, platform.python_version(), "Install Python 3.11 or newer."))
    node = _node_major()
    out.append(
        _check(
            "node",
            node >= 22,
            f"v{node}" if node else "not found",
            "Motion graphics need Node.js 22+ (https://nodejs.org). Editing works without it.",
            optional=True,
        )
    )
    out.append(
        _check(
            "faster-whisper",
            _python_module("faster_whisper"),
            "transcription",
            "pip install 'visier[transcribe]' (or provide subtitles next to the video).",
            optional=True,
        )
    )
    out.append(
        _check(
            "opencv",
            _python_module("cv2"),
            "face detection for reframing and layout",
            "pip install 'visier[vision]'; without it reframing falls back to centre crop.",
            optional=True,
        )
    )
    return out


def benchmark(seconds: float = 4.0) -> dict[str, Any]:
    """Measure decode and encode speed on a synthetic 1080p clip. Takes a few seconds."""
    result: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "bench.mp4"
        ff.run_ffmpeg(
            [
                "-f",
                "lavfi",
                "-i",
                f"testsrc2=s=1920x1080:r=30:d={seconds}",
                "-f",
                "lavfi",
                "-i",
                f"sine=f=440:d={seconds}",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-c:a",
                "aac",
                "-shortest",
                "-y",
                str(src),
            ]
        )
        t0 = time.perf_counter()
        ff.run_ffmpeg(["-i", str(src), "-f", "null", "-"])
        decode = time.perf_counter() - t0
        result["decodeRealtime"] = round(seconds / max(decode, 1e-6), 2)

        t0 = time.perf_counter()
        ff.run_ffmpeg(
            [
                "-i",
                str(src),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-an",
                "-y",
                str(Path(tmp) / "o.mp4"),
            ]
        )
        enc = time.perf_counter() - t0
        result["x264VeryfastRealtime1080p"] = round(seconds / max(enc, 1e-6), 2)

        t0 = time.perf_counter()
        ff.run_ffmpeg(
            [
                "-i",
                str(src),
                "-vf",
                "scale=-2:540",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-an",
                "-y",
                str(Path(tmp) / "p.mp4"),
            ]
        )
        prox = time.perf_counter() - t0
        result["proxyRealtime"] = round(seconds / max(prox, 1e-6), 2)
    return result


def doctor(run_benchmark: bool = True, *, flag: str | None = None, config_profile: str = "auto") -> dict[str, Any]:
    cores = os.cpu_count() or 1
    ram = round(total_ram_gb(), 1)
    gpu_encoders = detect_gpu_encoders() if ff.has_tool("ffmpeg") else []
    report: dict[str, Any] = {
        "system": {
            "os": f"{platform.system()} {platform.release()}",
            "cores": cores,
            "ramGb": ram,
            "diskFreeGb": round(shutil.disk_usage(Path.cwd()).free / 1024**3, 1),
        },
        "checks": checks(),
        "gpuEncoders": gpu_encoders,
        "browserGpu": bool(gpu_encoders),
    }
    detected = choose_profile(ram, cores, bool(gpu_encoders))
    report["profile"], report["profileSource"] = resolve_profile(flag, config_profile, detected)
    report["transcriptionModel"] = PROFILE_MODELS[report["profile"]]
    if run_benchmark and ff.has_tool("ffmpeg"):
        report["benchmark"] = benchmark()
        # Transcription speed is measured on the first real job; start from a conservative guess
        # per profile (minutes of audio per minute of wall time, faster-whisper int8 on CPU).
        report["benchmark"]["transcribeRealtimeGuess"] = {"leve": 3.0, "padrao": 1.5, "completo": 1.0}[
            report["profile"]
        ]
        # machine.json records what the hardware earns; the flag and the config are applied when it is read.
        saved = {**report, "profile": detected, "profileSource": "auto", "transcriptionModel": PROFILE_MODELS[detected]}
        write_json(machine_file(), saved)
    report["ok"] = all(c["ok"] or c["optional"] for c in report["checks"])
    return report


def load_machine() -> dict[str, Any] | None:
    f = machine_file()
    return read_json(f) if f.exists() else None
