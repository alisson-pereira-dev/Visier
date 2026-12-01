"""timeline.json: schema + semantic validation, versions and helpers (spec 003, ADR 0003)."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from fractions import Fraction
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import layout
from .errors import ValidationFailed, VisierError
from .jsonio import read_json, write_json
from .paths import presets_dir, schema_path, templates_dir
from .timeutil import frames_to_seconds, parse_rate

SCHEMA_VERSION = "1.0.0"
VISUAL_KINDS = {"video", "broll", "motion", "caption"}


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(read_json(schema_path("timeline.schema.json")))


@dataclass
class Issue:
    path: str
    message: str
    fix: str = ""
    severity: str = "error"

    def to_dict(self) -> dict[str, str]:
        return {"path": self.path, "message": self.message, "fix": self.fix, "severity": self.severity}


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def add(self, path: str, message: str, fix: str = "", severity: str = "error") -> None:
        self.issues.append(Issue(path, message, fix, severity))

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": [i.to_dict() for i in self.errors],
            "warnings": [i.to_dict() for i in self.warnings],
        }


def rate_of(tl: dict[str, Any]) -> Fraction:
    return parse_rate(tl["project"]["fps"])


def main_track(tl: dict[str, Any]) -> dict[str, Any] | None:
    return next((t for t in tl["tracks"] if t["kind"] == "video"), None)


def duration_frames(tl: dict[str, Any]) -> int:
    end = 0
    for track in tl["tracks"]:
        if track["kind"] in ("video", "broll"):
            for c in track["clips"]:
                end = max(end, c["at"] + c["out"] - c["in"])
    main = main_track(tl)
    if main and main["clips"]:
        return max(c["at"] + c["out"] - c["in"] for c in main["clips"])
    return end


def duration_seconds(tl: dict[str, Any]) -> float:
    return frames_to_seconds(duration_frames(tl), rate_of(tl))


def template_manifest(template_id: str) -> dict[str, Any] | None:
    path = templates_dir() / template_id / "template.json"
    return read_json(path) if path.exists() else None


def caption_preset(preset_id: str) -> dict[str, Any] | None:
    path = presets_dir() / "captions" / f"{preset_id}.json"
    return read_json(path) if path.exists() else None


def validate(tl: dict[str, Any], *, source_durations: dict[str, float] | None = None) -> Report:
    """Schema first, then the rules a schema cannot express. Errors name the path and the fix."""
    report = Report()
    for err in sorted(_validator().iter_errors(tl), key=lambda e: list(e.absolute_path)):
        path = "/" + "/".join(str(p) for p in err.absolute_path)
        report.add(path, err.message, "Fix the field to match schemas/timeline.schema.json.")
    if not report.ok:
        return report

    rate = rate_of(tl)
    project = tl["project"]
    width, height = project["width"], project["height"]
    sources = tl["sources"]
    total = duration_frames(tl)

    ids: set[str] = set()
    for ti, track in enumerate(tl["tracks"]):
        tpath = f"/tracks/{ti}"
        if track["id"] in ids:
            report.add(f"{tpath}/id", f"Duplicate id '{track['id']}'.", "Ids must be unique in the timeline.")
        ids.add(track["id"])
        kind = track["kind"]
        clips = track.get("clips") or track.get("blocks") or []
        for ci, clip in enumerate(clips):
            cid = clip["id"]
            if cid in ids:
                report.add(f"{tpath}/clips/{ci}/id", f"Duplicate id '{cid}'.", "Ids must be unique in the timeline.")
            ids.add(cid)

        if kind in ("video", "broll", "music", "sfx", "voice"):
            _check_media_clips(
                report, tpath, track, sources, rate, source_durations or {}, width, height, project.get("platform")
            )
        if kind == "video":
            _check_continuity(report, tpath, track)
        if kind == "motion":
            _check_motion(report, tpath, track, total, width, height, project.get("platform"))
        if kind == "caption":
            _check_captions(report, tpath, track, total, rate)

    _check_collisions(report, tl, width, height, project.get("platform"))
    if total == 0:
        report.add("/tracks", "The timeline has no video on the main track.", "Add clips to a track of kind 'video'.")
    max_s = None
    if project.get("platform"):
        try:
            max_s = layout.platform(project["platform"]).get("maxSeconds")
        except VisierError as exc:
            report.add("/project/platform", exc.message, exc.fix)
    if max_s and frames_to_seconds(total, rate) > max_s:
        report.add(
            "/project/platform",
            f"Duration {frames_to_seconds(total, rate):.1f}s exceeds the platform limit of {max_s}s.",
            "Cut the timeline or choose another platform.",
            "warning",
        )
    return report


def _check_media_clips(
    report: Report,
    tpath: str,
    track: dict[str, Any],
    sources: dict[str, Any],
    rate: Fraction,
    durations: dict[str, float],
    width: int,
    height: int,
    platform_id: str | None,
) -> None:
    for ci, c in enumerate(track["clips"]):
        cpath = f"{tpath}/clips/{ci}"
        if c["source"] not in sources:
            report.add(f"{cpath}/source", f"Unknown source '{c['source']}'.", "Declare it under /sources.")
            continue
        if c["out"] <= c["in"]:
            report.add(f"{cpath}/out", "'out' must be greater than 'in'.", "Swap or fix the frame numbers.")
        dur = durations.get(c["source"])
        if dur is not None:
            last = int(Fraction(dur).limit_denominator(1_000_000) * rate)
            if c["out"] > last + 1:
                report.add(
                    f"{cpath}/out",
                    f"Clip ends at frame {c['out']} but the source has {last} frames.",
                    "Use an 'out' within the source duration.",
                )
        length = c["out"] - c["in"]
        keys = c.get("camera") or []
        for ki, k in enumerate(keys):
            if k["at"] > length:
                report.add(
                    f"{cpath}/camera/{ki}/at", "Keyframe is after the end of the clip.", "Keep 'at' within the clip."
                )
        if [k["at"] for k in keys] != sorted(k["at"] for k in keys):
            report.add(f"{cpath}/camera", "Camera keyframes must be in time order.", "Sort them by 'at'.")
        if c.get("slot"):
            try:
                layout.resolve(c["slot"], width, height, platform_id=platform_id)
            except VisierError as exc:
                report.add(f"{cpath}/slot", exc.message, exc.fix)
        tr = c.get("transitionIn")
        if tr and tr["duration"] > length:
            report.add(f"{cpath}/transitionIn", "Transition longer than the clip.", "Shorten the transition.")


def _check_continuity(report: Report, tpath: str, track: dict[str, Any]) -> None:
    clips = sorted(track["clips"], key=lambda c: c["at"])
    if clips and clips[0]["at"] != 0:
        report.add(f"{tpath}/clips", "The main track must start at frame 0.", "Move the first clip to at=0.")
    for a, b in zip(clips, clips[1:], strict=False):
        end = a["at"] + a["out"] - a["in"]
        if b["at"] < end:
            report.add(
                f"{tpath}/clips", f"Clips '{a['id']}' and '{b['id']}' overlap.", "Main-track clips cannot overlap."
            )
        elif b["at"] > end:
            report.add(
                f"{tpath}/clips",
                f"Gap of {b['at'] - end} frames between '{a['id']}' and '{b['id']}' (shows black).",
                "Close the gap or run `visier timeline pack`.",
            )


def _check_motion(
    report: Report, tpath: str, track: dict[str, Any], total: int, width: int, height: int, platform_id: str | None
) -> None:
    from .motion import validate_params

    for ci, c in enumerate(track["clips"]):
        cpath = f"{tpath}/clips/{ci}"
        manifest = template_manifest(c["template"])
        if manifest is None:
            report.add(f"{cpath}/template", f"Unknown template '{c['template']}'.", "Run `visier template list`.")
            continue
        if c["at"] + c["duration"] > total:
            report.add(f"{cpath}/duration", "Motion clip runs past the end of the video.", "Shorten it or move it.")
        if c["slot"] not in manifest.get("slots", []):
            report.add(
                f"{cpath}/slot",
                f"Template '{c['template']}' does not support slot '{c['slot']}'.",
                f"Use one of: {', '.join(manifest.get('slots', []))}.",
            )
        fmt = layout.format_of(width, height)
        if fmt not in manifest.get("formats", []):
            report.add(f"{cpath}/template", f"Template does not support format {fmt}.", "Pick another template.")
        for problem in validate_params(manifest, c.get("params", {})):
            report.add(f"{cpath}/params", problem["message"], problem["fix"])
        text = " ".join(str(c.get("params", {}).get(k, "")) for k in manifest.get("layoutText", []))
        try:
            layout.resolve(
                c["slot"],
                width,
                height,
                platform_id=platform_id,
                text=text.strip(),
                max_lines=manifest.get("maxLines", 2),
                size_role=manifest.get("sizeRole"),
            )
        except VisierError as exc:
            report.add(f"{cpath}/params", exc.message, exc.fix)


def _check_captions(report: Report, tpath: str, track: dict[str, Any], total: int, rate: Fraction) -> None:
    preset = caption_preset(track["preset"])
    if preset is None:
        report.add(f"{tpath}/preset", f"Unknown caption preset '{track['preset']}'.", "See presets/captions.")
        return
    if track["slot"] not in layout.slots():
        report.add(f"{tpath}/slot", f"Unknown slot '{track['slot']}'.", "Use caption-bottom or caption-center.")
    reading = layout.system()["reading"]
    prev_end = -1
    for bi, b in enumerate(track["blocks"]):
        bpath = f"{tpath}/blocks/{bi}"
        if len(b["lines"]) > preset["maxLines"]:
            report.add(bpath, f"{len(b['lines'])} lines; preset allows {preset['maxLines']}.", "Split the block.")
        for li, line in enumerate(b["lines"]):
            if len(line) > preset["maxCharsPerLine"]:
                report.add(
                    f"{bpath}/lines/{li}",
                    f"{len(line)} characters; preset allows {preset['maxCharsPerLine']}.",
                    "Rebuild captions with `visier captions build` or split the line.",
                )
        secs = frames_to_seconds(b["duration"], rate)
        chars = sum(len(line) for line in b["lines"])
        if secs < reading["minSeconds"] - 1e-6:
            report.add(
                f"{bpath}/duration",
                f"On screen for {secs:.2f}s, below {reading['minSeconds']:.2f}s.",
                "Merge with the next block.",
                "warning",
            )
        if secs > reading["maxSeconds"]:
            report.add(
                f"{bpath}/duration",
                f"On screen for {secs:.1f}s, above {reading['maxSeconds']}s.",
                "Split it.",
                "warning",
            )
        if secs > 0 and chars / secs > reading["charsPerSecond"] * 1.25 and preset.get("maxLines", 2) > 1:
            report.add(
                f"{bpath}", f"Reading speed {chars / secs:.0f} cps is above the limit.", "Shorten or extend.", "warning"
            )
        if b["at"] < prev_end:
            report.add(f"{bpath}/at", "Caption blocks overlap.", "Each block must start after the previous ends.")
        if b["at"] + b["duration"] > total:
            report.add(f"{bpath}", "Caption block runs past the end of the video.", "Trim it.")
        prev_end = b["at"] + b["duration"]


def _element_boxes(tl: dict[str, Any], width: int, height: int, platform_id: str | None) -> list[dict[str, Any]]:
    """Every timed text/graphic element with its resolved box, for collision checks."""
    out: list[dict[str, Any]] = []
    for track in tl["tracks"]:
        if track.get("enabled", True) is False:
            continue
        if track["kind"] == "motion":
            for c in track["clips"]:
                manifest = template_manifest(c["template"])
                if not manifest or "fullscreen" in c["slot"]:
                    continue  # full-frame cards and transitions cover everything on purpose
                text = " ".join(str(c.get("params", {}).get(k, "")) for k in manifest.get("layoutText", []))
                try:
                    place = layout.resolve(
                        c["slot"],
                        width,
                        height,
                        platform_id=platform_id,
                        text=text.strip(),
                        max_lines=manifest.get("maxLines", 2),
                        size_role=manifest.get("sizeRole"),
                    )
                except VisierError:
                    continue
                out.append(
                    {
                        "what": f"motion '{c['id']}'",
                        "at": c["at"],
                        "end": c["at"] + c["duration"],
                        "box": place.box,
                        "slot": c["slot"],
                    }
                )
        if track["kind"] == "caption" and track["blocks"]:
            preset = caption_preset(track["preset"]) or {"maxCharsPerLine": 32, "maxLines": 2}
            sample = max((" ".join(b["lines"]) for b in track["blocks"]), key=len)
            try:
                place = layout.resolve(
                    track["slot"],
                    width,
                    height,
                    platform_id=platform_id,
                    text=sample[: preset["maxCharsPerLine"] * preset["maxLines"]],
                    max_lines=preset["maxLines"],
                    size_role=preset.get("size", "caption"),
                )
            except VisierError:
                continue
            for b in track["blocks"]:
                out.append(
                    {
                        "what": f"caption '{b['id']}'",
                        "at": b["at"],
                        "end": b["at"] + b["duration"],
                        "box": place.box,
                        "slot": track["slot"],
                    }
                )
    return out


def _check_collisions(report: Report, tl: dict[str, Any], width: int, height: int, platform_id: str | None) -> None:
    """Text and graphics on screen at the same time must not overlap (spec 009)."""
    elems = _element_boxes(tl, width, height, platform_id)
    seen: set[tuple[str, str]] = set()
    for i, a in enumerate(elems):
        for b in elems[i + 1 :]:
            if a["at"] >= b["end"] or b["at"] >= a["end"]:
                continue
            if not layout.Rect(*a["box"]).intersects(layout.Rect(*b["box"])):
                continue
            key = (a["what"].split("'")[0] + a["slot"], b["what"].split("'")[0] + b["slot"])
            if key in seen:
                continue
            seen.add(key)
            fix = (
                "Move captions to caption-center while the graphic is on screen, or place the graphic in another slot."
                if "caption" in a["what"] + b["what"]
                else "Put the two graphics in different slots or at different times."
            )
            report.add("/tracks", f"{a['what']} ({a['slot']}) overlaps {b['what']} ({b['slot']}).", fix)


def assert_valid(tl: dict[str, Any], **kwargs: Any) -> Report:
    report = validate(tl, **kwargs)
    if not report.ok:
        first = report.errors[0]
        raise ValidationFailed(
            "timeline_invalid",
            f"Timeline has {len(report.errors)} error(s). First: {first.path}: {first.message}",
            first.fix,
            report.to_dict(),
        )
    return report


# Versions -------------------------------------------------------------------------------------------


def versions(job_dir: Path) -> list[int]:
    folder = job_dir / "timeline"
    if not folder.exists():
        return []
    out = []
    for f in folder.glob("timeline.v*.json"):
        try:
            out.append(int(f.stem.split(".v")[1]))
        except (IndexError, ValueError):
            continue
    return sorted(out)


def latest(job_dir: Path) -> tuple[int, dict[str, Any]]:
    vs = versions(job_dir)
    if not vs:
        raise VisierError("no_timeline", "This job has no timeline yet.", "Build one with `visier timeline draft`.")
    return vs[-1], read_json(job_dir / "timeline" / f"timeline.v{vs[-1]}.json")


def save_version(job_dir: Path, tl: dict[str, Any]) -> tuple[int, Path]:
    vs = versions(job_dir)
    n = (vs[-1] + 1) if vs else 1
    tl = copy.deepcopy(tl)
    meta = tl.setdefault("meta", {})
    meta["job"] = job_dir.name
    meta["version"] = n
    if vs:
        meta["parentVersion"] = vs[-1]
    path = job_dir / "timeline" / f"timeline.v{n}.json"
    write_json(path, tl)
    return n, path


def diff(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """Human-readable differences between two versions, by element id."""

    def index(tl: dict[str, Any]) -> dict[str, dict[str, Any]]:
        out = {}
        for t in tl["tracks"]:
            for c in t.get("clips", []) or t.get("blocks", []):
                out[f"{t['id']}/{c['id']}"] = c
        return out

    ia, ib = index(a), index(b)
    lines = []
    for k in sorted(set(ia) - set(ib)):
        lines.append(f"- removed {k}")
    for k in sorted(set(ib) - set(ia)):
        lines.append(f"+ added {k}")
    for k in sorted(set(ia) & set(ib)):
        if ia[k] != ib[k]:
            changed = sorted(f for f in set(ia[k]) | set(ib[k]) if ia[k].get(f) != ib[k].get(f))
            lines.append(f"~ changed {k}: {', '.join(changed)}")
    return lines


def pack(tl: dict[str, Any]) -> dict[str, Any]:
    """Close gaps on the main track by moving clips left, keeping their order."""
    tl = copy.deepcopy(tl)
    main = main_track(tl)
    if not main:
        return tl
    pos = 0
    for c in sorted(main["clips"], key=lambda c: c["at"]):
        c["at"] = pos
        pos += c["out"] - c["in"]
    return tl
