"""Asset catalogue with format, quality and licence alerts, and non-destructive fixes (spec 010)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image

from . import ff
from .errors import VisierError
from .jsonio import read_json, write_json
from .workspace import Workspace, file_hash

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
FONT_EXT = {".otf", ".ttf", ".woff2", ".woff"}

RECOMMENDED = {
    "marca/logos": "SVG, or PNG with transparency at 2000 px or more on the long side",
    "fontes": "OTF or TTF with an open licence (OFL); WOFF2 accepted",
    "imagens": "PNG or JPG at 1.5 to 2x the output resolution",
    "broll": "MP4 H.264 or ProRes/DNxHR, 1080p or more, same fps as the project",
    "overlays": "MOV ProRes 4444 or WebM VP9 with alpha; PNG sequence accepted",
    "lottie": "Lottie JSON (Bodymovin export); animated SVG accepted",
    "musica": "WAV 48 kHz 24-bit; MP3 320 kbps accepted",
    "sfx": "WAV 48 kHz 24-bit; MP3 320 kbps accepted",
    "luts": ".cube with 33 or 65 points",
}


def _kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in FONT_EXT:
        return "font"
    if ext == ".json":
        return "lottie" if path.parent.name == "lottie" or "lottie" in path.parts else "data"
    if ext == ".cube":
        return "lut"
    return "other"


def _licenses(folder: Path) -> dict[str, str]:
    f = folder / "licenses.json"
    if f.exists():
        try:
            return {k: str(v) for k, v in read_json(f).items()}
        except (json.JSONDecodeError, AttributeError):
            return {}
    return {}


def _alert(code: str, severity: str, message: str, fix: str = "") -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message, "fix": fix}


def inspect(path: Path, out_w: int, out_h: int) -> dict[str, Any]:
    kind = _kind(path)
    info: dict[str, Any] = {"kind": kind}
    alerts: list[dict[str, str]] = []
    long_side_out = max(out_w, out_h)
    try:
        if kind == "image" and path.suffix.lower() != ".svg":
            with Image.open(path) as im:
                w, h = im.size
                info.update(width=w, height=h, alpha=im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info)
                if info["alpha"] and im.mode in ("RGBA", "LA"):
                    alpha = im.getchannel("A")
                    lo, hi = alpha.getextrema()
                    if lo == 255:
                        alerts.append(
                            _alert(
                                "fake-transparency",
                                "warning",
                                "PNG has an alpha channel but no transparent pixels.",
                                "Export it again with a transparent background.",
                            )
                        )
            if max(w, h) < long_side_out:
                alerts.append(
                    _alert(
                        "low-resolution",
                        "warning",
                        f"{w}x{h} is below the output size; it will look soft.",
                        "Use an image at 1.5 to 2x the output resolution.",
                    )
                )
            if "logos" in path.parts and not info["alpha"]:
                alerts.append(
                    _alert("logo-no-alpha", "warning", "Logo without transparency.", "Use SVG or PNG with alpha.")
                )
        elif kind in ("video", "audio"):
            m = ff.probe(path)
            d = m.to_dict()
            info.update(duration=d["duration"], video=d["video"], audio=d["audio"])
            if d["video"]:
                w, h = d["video"]["width"], d["video"]["height"]
                if max(w, h) < long_side_out * 0.99:
                    alerts.append(
                        _alert(
                            "low-resolution", "warning", f"{w}x{h} is below the output size.", "Prefer 1080p or more."
                        )
                    )
                if d["video"]["vfr"]:
                    alerts.append(
                        _alert(
                            "vfr",
                            "info",
                            "Variable frame rate (phone or screen recording).",
                            "`visier assets fix` makes a constant-rate copy.",
                        )
                    )
                if "overlays" in path.parts and not d["video"]["alpha"]:
                    alerts.append(
                        _alert(
                            "overlay-no-alpha",
                            "error",
                            "Overlay without an alpha channel.",
                            "Export as ProRes 4444 (MOV) or VP9 with alpha (WebM).",
                        )
                    )
            if d["audio"] and d["audio"]["sampleRate"] not in (48000, 0) and kind == "audio":
                alerts.append(
                    _alert(
                        "sample-rate",
                        "info",
                        f"Audio at {d['audio']['sampleRate']} Hz.",
                        "`visier assets fix` resamples a copy to 48 kHz.",
                    )
                )
            if path.stat().st_size > 4 * 1024**3:
                alerts.append(
                    _alert("heavy", "warning", "File over 4 GB; slow on light machines.", "Trim or transcode it.")
                )
        elif kind == "lottie":
            data = read_json(path)
            if not isinstance(data, dict) or "layers" not in data:
                alerts.append(
                    _alert("not-lottie", "error", "JSON is not a Lottie animation.", "Export with Bodymovin.")
                )
            else:
                info.update(
                    width=data.get("w"),
                    height=data.get("h"),
                    fps=data.get("fr"),
                    duration=(data.get("op", 0) - data.get("ip", 0)) / max(1, data.get("fr", 30)),
                )
        elif kind == "other":
            alerts.append(_alert("unknown-type", "info", "File type not used by Visier.", ""))
    except VisierError as exc:
        alerts.append(_alert("corrupt", "error", f"Could not read the file: {exc.message}", "Re-export or remove it."))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        alerts.append(_alert("corrupt", "error", f"Could not read the file: {exc}", "Re-export or remove it."))
    info["alerts"] = alerts
    return info


def thumbnail(path: Path, kind: str, dst: Path) -> Path | None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        if kind == "image" and path.suffix.lower() != ".svg":
            with Image.open(path) as im:
                im.thumbnail((320, 320))
                bg = Image.new("RGBA", im.size, (0, 0, 0, 0))
                bg.alpha_composite(im.convert("RGBA"))
                bg.save(dst)
            return dst
        if kind == "video":
            ff.run_ffmpeg(["-ss", "0.5", "-i", str(path), "-frames:v", "1", "-vf", "scale=320:-2", "-y", str(dst)])
            return dst
        if kind == "audio":
            ff.run_ffmpeg(
                [
                    "-i",
                    str(path),
                    "-filter_complex",
                    "showwavespic=s=320x80:colors=#7aa2f7",
                    "-frames:v",
                    "1",
                    "-y",
                    str(dst),
                ]
            )
            return dst
    except (VisierError, OSError):
        return None
    return None


def scan(ws: Workspace, *, out_w: int = 1080, out_h: int = 1920, thumbs: bool = True) -> dict[str, Any]:
    ws.ensure()
    catalog_path = ws.state / "assets.json"
    previous = read_json(catalog_path)["assets"] if catalog_path.exists() else []
    by_hash = {a["hash"]: a for a in previous}
    assets = []
    for path in sorted(ws.assets.rglob("*")):
        if not path.is_file() or path.name.startswith(".") or path.name == "licenses.json" or path.suffix == ".license":
            continue
        rel = ws.rel(path)
        digest = file_hash(path)
        cached = by_hash.get(digest)
        entry: dict[str, Any] = dict(cached) if cached and cached.get("path") == rel else {"path": rel, "hash": digest}
        if "info" not in entry:
            entry["info"] = inspect(path, out_w, out_h)
        lic = _licenses(path.parent).get(path.name)
        sidecar = path.with_name(path.name + ".license")
        if sidecar.exists():
            lic = sidecar.read_text(encoding="utf-8").strip()
        entry["license"] = lic
        alerts = [a for a in entry["info"]["alerts"] if a["code"] != "no-license"]
        if not lic and entry["info"]["kind"] in ("image", "video", "audio", "font", "lottie"):
            alerts.append(
                _alert(
                    "no-license",
                    "warning",
                    "No licence recorded.",
                    f"Add it to {path.parent.name}/licenses.json or {path.name}.license.",
                )
            )
        entry["alerts"] = alerts
        entry["id"] = "a" + digest.split(":")[1][:10]
        entry["kind"] = entry["info"]["kind"]
        entry["folder"] = path.parent.relative_to(ws.assets).as_posix()
        entry["tags"] = sorted({*path.stem.lower().replace("_", "-").split("-"), entry["folder"].split("/")[0]} - {""})
        if thumbs:
            t = ws.state / "thumbs" / f"{entry['id']}.png"
            if not t.exists():
                thumbnail(path, entry["kind"], t)
            entry["thumb"] = ws.rel(t) if t.exists() else None
        assets.append(entry)
    catalog = {
        "version": 1,
        "count": len(assets),
        "alerts": sum(len(a["alerts"]) for a in assets),
        "recommended": RECOMMENDED,
        "assets": assets,
    }
    write_json(catalog_path, catalog)
    return catalog


def fix(ws: Workspace, asset_id: str | None = None) -> list[dict[str, str]]:
    """Corrected copies in workspace/.visier/fixed; originals stay untouched (ADR 0012)."""
    catalog = read_json(ws.state / "assets.json")
    done = []
    for a in catalog["assets"]:
        if asset_id and a["id"] != asset_id:
            continue
        src = ws.resolve(a["path"])
        codes = {x["code"] for x in a["alerts"]}
        dst_dir = ws.state / "fixed"
        dst_dir.mkdir(parents=True, exist_ok=True)
        if "vfr" in codes:
            dst = dst_dir / f"{src.stem}.cfr.mp4"
            fps = (a["info"].get("video") or {}).get("fps") or "30/1"
            ff.run_ffmpeg(
                [
                    "-i",
                    str(src),
                    "-vf",
                    f"fps={fps}",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "16",
                    "-c:a",
                    "aac",
                    "-y",
                    str(dst),
                ]
            )
            done.append({"asset": a["id"], "fix": "constant frame rate", "copy": ws.rel(dst)})
        if "sample-rate" in codes:
            dst = dst_dir / f"{src.stem}.48k.wav"
            ff.run_ffmpeg(["-i", str(src), "-ar", "48000", "-c:a", "pcm_s24le", "-y", str(dst)])
            done.append({"asset": a["id"], "fix": "resampled to 48 kHz", "copy": ws.rel(dst)})
    return done
