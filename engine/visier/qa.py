"""Automatic QA of a rendered video against its timeline, with evidence by timecode (spec 012)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import ff, layout
from .ingest import contact_sheet, measure_loudness
from .timeline import caption_preset, duration_seconds, rate_of
from .timeutil import frames_to_seconds, timecode_ms

DURATION_TOL_S = 0.1
LOUDNESS_TOL_LU = 1.0
TRUE_PEAK_TOL = 0.5


def _item(
    check: str,
    ok: bool,
    message: str,
    *,
    at: float | None = None,
    rule: str = "",
    owner: str = "",
    severity: str = "error",
    evidence: str = "",
) -> dict[str, Any]:
    return {
        "check": check,
        "ok": ok,
        "severity": "info" if ok else severity,
        "message": message,
        "at": None if at is None else timecode_ms(at),
        "rule": rule,
        "owner": owner,
        "evidence": evidence,
    }


def _detect(video: Path, vf: str, rx: str) -> list[tuple[float, float]]:
    proc = ff.run_ffmpeg(["-i", str(video), "-an", "-vf", vf, "-f", "null", "-"])
    out = []
    for m in re.finditer(rx, proc.stderr):
        out.append((float(m.group(1)), float(m.group(2))))
    return out


def run_qa(video: Path, tl: dict[str, Any], *, evidence_dir: Path | None = None, final: bool = True) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    info = ff.probe(video)
    p = tl["project"]
    rate = rate_of(tl)
    expected = duration_seconds(tl)

    # Integrity
    v = info.video
    items.append(_item("has-video", v is not None, "video stream present", owner="renderer"))
    items.append(_item("has-audio", info.audio is not None, "audio stream present", owner="renderer"))
    if v and final:
        w, h = info.display_size
        items.append(
            _item(
                "resolution",
                (w, h) == (p["width"], p["height"]),
                f"{w}x{h} (expected {p['width']}x{p['height']})",
                owner="renderer",
            )
        )
        fps_ok = v.fps is not None and abs(float(v.fps) - float(rate)) < 0.01
        items.append(
            _item("fps", fps_ok, f"{float(v.fps or 0):.3f} fps (expected {float(rate):.3f})", owner="renderer")
        )
    items.append(
        _item(
            "duration",
            abs(info.duration - expected) <= DURATION_TOL_S + 1 / float(rate),
            f"{info.duration:.2f}s (timeline {expected:.2f}s)",
            owner="renderer",
        )
    )

    # Black and frozen frames (ignoring the very edges of the video)
    blacks = _detect(video, "blackdetect=d=0.5:pix_th=0.10", r"black_start:([\d.]+) black_end:([\d.]+)")
    blacks = [b for b in blacks if b[0] > 0.2 and b[1] < info.duration - 0.2]
    for s, e in blacks:
        items.append(_item("black-frames", False, f"{e - s:.2f}s of black", at=s, rule="no black gaps", owner="editor"))
    if not blacks:
        items.append(_item("black-frames", True, "no black gaps"))
    proc = ff.run_ffmpeg(["-i", str(video), "-an", "-vf", "freezedetect=n=0.003:d=2.0", "-f", "null", "-"])
    freezes = [float(m) for m in re.findall(r"freeze_start: ([\d.]+)", proc.stderr)]
    for s in freezes:
        items.append(
            _item(
                "frozen-frames",
                False,
                "picture frozen for 2s or more",
                at=s,
                rule="no frozen picture",
                owner="editor",
                severity="warning",
            )
        )
    if not freezes:
        items.append(_item("frozen-frames", True, "no frozen picture"))

    # Loudness
    if info.audio and final:
        plat = layout.platform(p.get("platform") or "youtube")
        target = (tl.get("audio") or {}).get("loudness", plat["audio"]["loudness"])
        tp_max = (tl.get("audio") or {}).get("truePeak", plat["audio"]["truePeak"])
        loud = measure_loudness(video)
        i = loud.get("integrated")
        ok = i is not None and abs(i - target) <= LOUDNESS_TOL_LU
        items.append(
            _item(
                "loudness",
                ok,
                f"{i} LUFS (target {target} ±{LOUDNESS_TOL_LU})",
                rule="EBU R128 / platform",
                owner="sound",
            )
        )
        tp = loud.get("truePeak")
        items.append(
            _item(
                "true-peak", tp is None or tp <= tp_max + TRUE_PEAK_TOL, f"peak {tp} dBFS (max {tp_max})", owner="sound"
            )
        )

    # Cuts: clips shorter than the rhythm minimum read as glitches
    main = next((t for t in tl["tracks"] if t["kind"] == "video"), None)
    for c in (main or {}).get("clips", []):
        secs = frames_to_seconds(c["out"] - c["in"], rate)
        if secs < 0.25:
            items.append(
                _item(
                    "short-clip",
                    False,
                    f"clip {c['id']} lasts {secs:.2f}s",
                    at=frames_to_seconds(c["at"], rate),
                    rule="clips >= 0.25 s",
                    owner="editor",
                    severity="warning",
                )
            )

    # Layout of motion and captions
    for t in tl["tracks"]:
        if t["kind"] == "motion":
            for c in t["clips"]:
                place = layout.resolve(
                    c["slot"],
                    p["width"],
                    p["height"],
                    platform_id=p.get("platform"),
                    text=" ".join(str(v) for v in (c.get("params") or {}).values() if isinstance(v, str)),
                )
                problems = layout.check_box(place.box, p["width"], p["height"], p.get("platform")) + place.warnings
                at = frames_to_seconds(c["at"], rate)
                items.append(
                    _item(
                        "layout",
                        not problems,
                        f"{c['id']} in {place.slot}: " + ("; ".join(problems) or "ok"),
                        at=at,
                        rule="Visier Layout System",
                        owner="motion",
                    )
                )
        if t["kind"] == "caption":
            preset = caption_preset(t["preset"]) or {}
            bad = [
                b
                for b in t["blocks"]
                if len(b["lines"]) > preset.get("maxLines", 2)
                or any(len(line) > preset.get("maxCharsPerLine", 42) for line in b["lines"])
            ]
            items.append(
                _item(
                    "captions",
                    not bad,
                    f"{len(bad)} caption block(s) over the preset limits",
                    owner="captions",
                    rule="preset limits",
                )
            )

    # Licences
    unlicensed = [s["path"] for s in tl["sources"].values() if s["path"].startswith("assets/") and not s.get("license")]
    items.append(
        _item(
            "licenses",
            not unlicensed,
            "assets without a recorded licence: " + (", ".join(unlicensed) or "none"),
            owner="broll",
            severity="warning",
        )
    )

    # Evidence: a contact sheet of the whole video for the reviewer
    sheet = None
    if evidence_dir:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        sheet = contact_sheet(video, evidence_dir / f"{video.stem}.sheet.png", 0, info.duration)
        for it in items:
            if not it["ok"] and not it["evidence"]:
                it["evidence"] = str(sheet.name)

    errors = [i for i in items if not i["ok"] and i["severity"] == "error"]
    warnings = [i for i in items if not i["ok"] and i["severity"] == "warning"]
    return {
        "video": str(video),
        "passed": not errors,
        "errors": len(errors),
        "warnings": len(warnings),
        "items": items,
        "contactSheet": str(sheet) if sheet else None,
    }
