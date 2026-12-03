"""Timeline to video: one FFmpeg filtergraph, motion layers and captions composited, two-pass loudness (spec 012).

`plan()` is pure (timeline + context -> FFmpeg arguments) so it can be tested without rendering.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from . import ff, layout
from .captions import to_ass, to_srt, to_vtt
from .errors import VisierError
from .jsonio import read_json, write_json
from .timeline import assert_valid, duration_frames, rate_of
from .timeutil import frames_to_seconds

MAX_FACE_POINTS = 90
EASES = {
    "linear": "P",
    "ease-in": "P*P",
    "ease-out": "(1-(1-P)*(1-P))",
    "ease-in-out": "(P*P*(3-2*P))",
    "hold": "0",
}


@dataclass
class Context:
    """Everything the planner needs besides the timeline."""

    ws_root: Path  # workspace/ folder
    work_dir: Path  # where intermediates go
    source_paths: dict[str, Path]  # source id -> file to read (original, CFR copy or proxy)
    source_sizes: dict[str, tuple[int, int]]
    source_has_audio: dict[str, bool]
    faces: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    motion_files: dict[str, Path] = field(default_factory=dict)  # motion clip id -> webm with alpha
    ass_file: Path | None = None
    fonts_dir: Path | None = None
    scale: float = 1.0  # 0.5 for previews
    loudnorm: dict[str, Any] | None = None  # measured values for the second loudness pass
    audio_file: Path | None = None  # pre-mixed audio; when set the graph only maps it
    encoder: list[str] = field(default_factory=lambda: ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"])


def _sec(frames: int, rate: Fraction) -> str:
    return f"{frames_to_seconds(frames, rate):.6f}"


def _even(v: float) -> int:
    return max(2, int(round(v / 2)) * 2)


def ease_expr(ease: str | None) -> str:
    ease = ease or "linear"
    if ease.startswith("cubic-bezier"):
        return EASES["ease-in-out"]  # close approximation; exact curves are planned
    return EASES.get(ease, "P")


def keyframe_expr(keys: list[tuple[float, float, str | None]], default: float) -> str:
    """Piecewise expression of t for values at times, easing applied on each segment."""
    if not keys:
        return f"{default:.5f}"
    expr = f"{keys[-1][1]:.5f}"
    for (t0, v0, _), (t1, v1, ease) in reversed(list(zip(keys, keys[1:], strict=False))):
        span = max(t1 - t0, 1e-3)
        p = f"((t-{t0:.4f})/{span:.4f})"
        e = ease_expr(ease).replace("P", p)
        seg = f"({v0:.5f}+({v1 - v0:.5f})*{e})"
        expr = f"if(lt(t,{t1:.4f}),{seg},{expr})"
    return f"if(lt(t,{keys[0][0]:.4f}),{keys[0][1]:.5f},{expr})"


def face_track(samples: list[dict[str, Any]], t_in: float, t_out: float, smoothing: float) -> list[tuple[float, float]]:
    """Face centre x over the clip, exponentially smoothed; gaps keep the last position."""
    pts = []
    last = 0.5
    alpha = max(0.05, 1 - smoothing)
    first = True
    for s in samples:
        if s["t"] < t_in - 0.5 or s["t"] > t_out + 0.5:
            continue
        if s["box"]:
            x, _y, w, _h = s["box"]
            target = x + w / 2
            last = target if first else last + alpha * (target - last)
            first = False
        pts.append((max(0.0, s["t"] - t_in), last))
    if len(pts) > MAX_FACE_POINTS:
        step = len(pts) / MAX_FACE_POINTS
        pts = [pts[int(i * step)] for i in range(MAX_FACE_POINTS)]
    return pts


def _crop_for(src_w: int, src_h: int, out_w: int, out_h: int) -> tuple[int, int]:
    target = out_w / out_h
    if src_w / src_h > target:
        return _even(src_h * target), _even(src_h)
    return _even(src_w), _even(src_w / target)


def _video_chain(
    label_in: str,
    clip: dict[str, Any],
    rate: Fraction,
    size: tuple[int, int],
    out_w: int,
    out_h: int,
    faces: list[dict[str, Any]],
) -> str:
    fps = f"{rate.numerator}/{rate.denominator}"
    t_in, t_out = frames_to_seconds(clip["in"], rate), frames_to_seconds(clip["out"], rate)
    parts = [f"{label_in}fps={fps}", f"trim=start={t_in:.6f}:end={t_out:.6f}", "setpts=PTS-STARTPTS"]
    sw, sh = size
    cw, ch = _crop_for(sw, sh, out_w, out_h)
    reframe = clip.get("reframe") or {"mode": "center"}
    mode = reframe["mode"]
    if mode == "fit":
        parts.append(f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease")
        parts.append(f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=black")
    else:
        if (cw, ch) != (sw, sh):
            if mode == "face" and faces:
                pts = face_track(faces, t_in, t_out, reframe.get("smoothing", 0.85))
                face_keys: list[tuple[float, float, str | None]] = [(t, v, "linear") for t, v in pts]
                cx = keyframe_expr(face_keys, 0.5)
                x = f"max(0,min(iw-ow,({cx})*iw-ow/2))"
            elif mode == "fixed":
                x = f"max(0,min(iw-ow,{reframe.get('x', 0.5):.4f}*iw-ow/2))"
            else:
                x = "(iw-ow)/2"
            y = f"max(0,min(ih-oh,{reframe.get('y', 0.5):.4f}*ih-oh/2))" if mode == "fixed" else "(ih-oh)/2"
            parts.append(f"crop=w={cw}:h={ch}:x='{x}':y='{y}'")
        parts.append(f"scale={out_w}:{out_h}:flags=bicubic")
    cam: list[dict[str, Any]] = clip.get("camera") or []
    if cam:
        kt = [(frames_to_seconds(k["at"], rate), float(k["zoom"]), k.get("ease")) for k in cam]
        kx = [(frames_to_seconds(k["at"], rate), float(k.get("x", 0.5)), k.get("ease")) for k in cam]
        ky = [(frames_to_seconds(k["at"], rate), float(k.get("y", 0.5)), k.get("ease")) for k in cam]
        z = keyframe_expr(kt, 1.0)
        parts.append(f"scale=w='{out_w}*({z})':h=-2:eval=frame:flags=bicubic")
        parts.append(
            f"crop=w={out_w}:h={out_h}:x='max(0,min(iw-ow,({keyframe_expr(kx, 0.5)})*iw-ow/2))'"
            f":y='max(0,min(ih-oh,({keyframe_expr(ky, 0.5)})*ih-oh/2))'"
        )
    tr = clip.get("transitionIn")
    if tr and tr["type"] != "cut" and tr["duration"] > 0:
        parts.append(f"fade=t=in:st=0:d={frames_to_seconds(tr['duration'], rate):.4f}")
    parts.append("setsar=1,format=yuv420p")
    return ",".join(parts)


def plan(tl: dict[str, Any], ctx: Context, output: Path) -> list[str]:
    rate = rate_of(tl)
    p = tl["project"]
    out_w, out_h = _even(p["width"] * ctx.scale), _even(p["height"] * ctx.scale)
    total_s = frames_to_seconds(duration_frames(tl), rate)
    args: list[str] = []
    inputs: dict[str, int] = {}

    def input_for(key: str, path: Path, pre: list[str] | None = None) -> int:
        if key not in inputs:
            inputs[key] = len(inputs)
            args.extend([*(pre or []), "-i", str(path)])
        return inputs[key]

    graph: list[str] = []
    main = next(t for t in tl["tracks"] if t["kind"] == "video")
    clips = sorted(main["clips"], key=lambda c: c["at"])
    concat_in = []
    for i, c in enumerate(clips):
        idx = input_for(f"src:{c['source']}", ctx.source_paths[c["source"]])
        graph.append(
            _video_chain(
                f"[{idx}:v]", c, rate, ctx.source_sizes[c["source"]], out_w, out_h, ctx.faces.get(c["source"], [])
            )
            + f"[v{i}]"
        )
        concat_in.append(f"[v{i}]")
    graph.append(f"{''.join(concat_in)}concat=n={len(clips)}:v=1:a=0[base0]")
    base = "base0"

    # Visual layers above the main track, in z order.
    layers: list[tuple[int, str, dict[str, Any], dict[str, Any]]] = []
    for t in tl["tracks"]:
        if t.get("enabled", True) is False:
            continue
        if t["kind"] in ("broll", "motion"):
            for c in t["clips"]:
                layers.append((t.get("z", 10), t["kind"], t, c))
    layers.sort(key=lambda x: x[0])
    for n, (_z, kind, _t, c) in enumerate(layers, 1):
        at_s = frames_to_seconds(c["at"], rate)
        if kind == "broll":
            idx = input_for(f"src:{c['source']}", ctx.source_paths[c["source"]])
            dur = frames_to_seconds(c["out"] - c["in"], rate)
            t_in = frames_to_seconds(c["in"], rate)
            if c.get("slot"):
                place = layout.resolve(c["slot"], out_w, out_h, platform_id=p.get("platform"))
                bx, by, bw, bh = place.box
                fit = f"scale={_even(bw)}:{_even(bh)}:force_original_aspect_ratio=increase,crop={_even(bw)}:{_even(bh)}"
                pos = f"{bx}:{by}"
            else:
                fit = f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h}"
                pos = "0:0"
            kind_is_image = Path(ctx.source_paths[c["source"]]).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
            src = (
                f"[{idx}:v]loop=loop=-1:size=1:start=0,fps={rate.numerator}/{rate.denominator},"
                if kind_is_image
                else f"[{idx}:v]fps={rate.numerator}/{rate.denominator},"
            )
            graph.append(
                f"{src}trim=start={0 if kind_is_image else t_in:.6f}:duration={dur:.6f},"
                f"setpts=PTS-STARTPTS+{at_s:.6f}/TB,"
                f"{fit},format=yuva420p[l{n}]"
            )
            graph.append(
                f"[{base}][l{n}]overlay={pos}:eof_action=pass:enable='between(t,{at_s:.6f},{at_s + dur:.6f})'[base{n}]"
            )
        else:
            f = ctx.motion_files.get(c["id"])
            if not f:
                raise VisierError(
                    "motion_missing", f"Motion clip '{c['id']}' was not rendered.", "Render motion first."
                )
            idx = input_for(f"motion:{c['id']}", f, ["-c:v", "libvpx-vp9"])
            dur = frames_to_seconds(c["duration"], rate)
            scale = f"scale={out_w}:{out_h}," if ctx.scale != 1.0 else ""
            graph.append(f"[{idx}:v]{scale}setpts=PTS-STARTPTS+{at_s:.6f}/TB,format=yuva420p[l{n}]")
            graph.append(
                f"[{base}][l{n}]overlay=0:0:eof_action=pass:format=auto:"
                f"enable='between(t,{at_s:.6f},{at_s + dur:.6f})'[base{n}]"
            )
        base = f"base{n}"

    if ctx.ass_file:
        fonts = f":fontsdir='{_ff_path(ctx.fonts_dir)}'" if ctx.fonts_dir else ""
        graph.append(f"[{base}]ass=filename='{_ff_path(ctx.ass_file)}'{fonts}[vout]")
    else:
        graph.append(f"[{base}]null[vout]")

    # Audio: either a pre-mixed file (final pass) or the mix itself.
    if ctx.audio_file:
        aidx = input_for("mix", ctx.audio_file)
        ln = ctx.loudnorm
        if ln:
            graph.append(
                f"[{aidx}:a]loudnorm=I={ln['target_i']}:TP={ln['target_tp']}:LRA=11:measured_I={ln['input_i']}:"
                f"measured_TP={ln['input_tp']}:measured_LRA={ln['input_lra']}:measured_thresh={ln['input_thresh']}:"
                f"offset={ln['target_offset']}:linear=true,aresample=48000[aout]"
            )
        else:
            graph.append(f"[{aidx}:a]anull[aout]")
        amap = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        amap = []

    args += ["-filter_complex", ";".join(graph), "-map", "[vout]", *amap]
    args += [*ctx.encoder, "-pix_fmt", "yuv420p", "-r", f"{rate.numerator}/{rate.denominator}", "-t", f"{total_s:.6f}"]
    args += ["-movflags", "+faststart", "-y", str(output)]
    return args


def audio_plan(tl: dict[str, Any], ctx: Context, output: Path, *, measure: bool = False) -> list[str]:
    """Mix main-track speech, music (ducked under speech) and effects into one WAV."""
    rate = rate_of(tl)
    settings = tl.get("audio") or {}
    xf = settings.get("cutCrossfadeMs", 12) / 1000
    total = frames_to_seconds(duration_frames(tl), rate)
    args: list[str] = []
    inputs: dict[str, int] = {}

    def input_for(key: str, path: Path) -> int:
        if key not in inputs:
            inputs[key] = len(inputs)
            args.extend(["-i", str(path)])
        return inputs[key]

    graph = []
    main = next(t for t in tl["tracks"] if t["kind"] == "video")
    parts = []
    for i, c in enumerate(sorted(main["clips"], key=lambda c: c["at"])):
        dur = frames_to_seconds(c["out"] - c["in"], rate)
        t_in = frames_to_seconds(c["in"], rate)
        if ctx.source_has_audio.get(c["source"]):
            idx = input_for(f"src:{c['source']}", ctx.source_paths[c["source"]])
            fade = min(xf, dur / 4)
            graph.append(
                f"[{idx}:a]aresample=48000,atrim=start={t_in:.6f}:duration={dur:.6f},asetpts=PTS-STARTPTS,"
                f"volume={c.get('volume', 1)},afade=t=in:d={fade:.4f},"
                f"afade=t=out:st={max(0, dur - fade):.4f}:d={fade:.4f},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]"
            )
        else:
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur:.6f},aformat=sample_fmts=fltp[a{i}]")
        parts.append(f"[a{i}]")
    graph.append(f"{''.join(parts)}concat=n={len(parts)}:v=0:a=1[speech0]")
    chain = []
    hp = settings.get("highpass", 80)
    if hp:
        chain.append(f"highpass=f={hp}")
    dn = settings.get("denoise", "off")
    if dn != "off":
        chain.append(f"afftdn=nr={12 if dn == 'light' else 20}:nf=-40")
    graph.append(f"[speech0]{','.join(chain) or 'anull'}[speech]")

    beds: list[str] = []
    ducked: list[str] = []
    n = 0
    for t in tl["tracks"]:
        if t["kind"] not in ("music", "sfx", "voice") or t.get("enabled", True) is False:
            continue
        for c in t["clips"]:
            n += 1
            idx = input_for(f"src:{c['source']}", ctx.source_paths[c["source"]])
            dur = frames_to_seconds(c["out"] - c["in"], rate)
            t_in = frames_to_seconds(c["in"], rate)
            delay = round(frames_to_seconds(c["at"], rate) * 1000)
            fi = frames_to_seconds(c.get("fadeIn", 0), rate)
            fo = frames_to_seconds(c.get("fadeOut", 0), rate)
            fades = (f",afade=t=in:d={fi:.3f}" if fi else "") + (
                f",afade=t=out:st={max(0, dur - fo):.3f}:d={fo:.3f}" if fo else ""
            )
            graph.append(
                f"[{idx}:a]aresample=48000,atrim=start={t_in:.6f}:duration={dur:.6f},asetpts=PTS-STARTPTS,"
                f"volume={c.get('volume', 1)}{fades},adelay={delay}|{delay},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo[b{n}]"
            )
            (ducked if t.get("duckUnderSpeech") else beds).append(f"[b{n}]")
    mix_inputs = ["[sp_mix]"]
    if ducked:
        graph.append("[speech]asplit=2[sp_mix][sp_side]")
        graph.append(
            f"{''.join(ducked)}amix=inputs={len(ducked)}:normalize=0[duckin]"
            if len(ducked) > 1
            else f"{ducked[0]}anull[duckin]"
        )
        ratio = 10 ** (abs(settings.get("duckDb", -14)) / 20)
        graph.append(
            f"[duckin][sp_side]sidechaincompress=threshold=0.02:ratio={min(20, ratio):.1f}"
            ":attack=20:release=400[ducked]"
        )
        mix_inputs.append("[ducked]")
    else:
        graph.append("[speech]anull[sp_mix]")
    mix_inputs += beds
    if len(mix_inputs) > 1:
        graph.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0:duration=first[mix]")
    else:
        graph.append("[sp_mix]anull[mix]")
    if measure:
        target = settings.get("loudness", -14)
        tp = settings.get("truePeak", -1.0)
        graph.append(f"[mix]loudnorm=I={target}:TP={tp}:LRA=11:print_format=json[out]")
        return [*args, "-filter_complex", ";".join(graph), "-map", "[out]", "-t", f"{total:.6f}", "-f", "null", "-"]
    return [
        *args,
        "-filter_complex",
        ";".join(graph),
        "-map",
        "[mix]",
        "-t",
        f"{total:.6f}",
        "-c:a",
        "pcm_s24le",
        "-ar",
        "48000",
        "-y",
        str(output),
    ]


FONT_SUFFIXES = {".ttf", ".otf", ".woff2"}


def find_fonts_dir(ws_root: Path) -> Path | None:
    """assets/fontes only when it holds a font file. libass on macOS fails on an empty `fontsdir`."""
    d = ws_root / "assets" / "fontes"
    if d.is_dir() and any(f.is_file() and f.suffix.lower() in FONT_SUFFIXES for f in d.rglob("*")):
        return d
    return None


def _ff_path(path: Path | None) -> str:
    """Escape a path for use inside an FFmpeg filter argument (Windows drive colons included)."""
    s = str(path).replace("\\", "/")
    return s.replace(":", "\\:").replace("'", "\\'")


def measure_loudnorm(args: list[str], target: float, tp: float) -> dict[str, Any]:
    proc = ff.run_ffmpeg(args)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not m:
        raise VisierError("loudness_measure_failed", "Could not measure loudness.", "Check the audio tracks.")
    data = json.loads(m.group(0))
    data["target_i"] = target
    data["target_tp"] = tp
    if data["input_i"] in ("-inf", "inf"):
        return {}
    return data


def choose_encoder(preview: bool, platform_preset: dict[str, Any], gpu_encoders: list[str]) -> list[str]:
    if preview:
        return ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28"]
    v = platform_preset.get("video", {})
    if gpu_encoders and os.environ.get("VISIER_HW_ENCODE", "1") == "1":
        enc = gpu_encoders[0]
        quality = {
            "h264_nvenc": ["-cq", "21", "-preset", "p5"],
            "h264_qsv": ["-global_quality", "22"],
            "h264_amf": ["-qp_i", "21", "-qp_p", "23"],
            "h264_videotoolbox": ["-q:v", "60"],
            "h264_vaapi": ["-qp", "22"],
        }.get(enc, [])
        return ["-c:v", enc, *quality, "-maxrate", v.get("maxBitrate", "12M"), "-bufsize", "24M"]
    return [
        "-c:v",
        "libx264",
        "-preset",
        v.get("preset", "veryfast"),
        "-crf",
        str(v.get("crf", 20)),
        "-maxrate",
        v.get("maxBitrate", "12M"),
        "-bufsize",
        "24M",
    ]


# Orchestration over a job ---------------------------------------------------------------------------


def collect_sources(
    index: dict[str, Any], ws_root: Path, tl: dict[str, Any], *, preview: bool
) -> tuple[dict[str, Path], dict[str, tuple[int, int]], dict[str, bool], dict[str, list[dict[str, Any]]]]:
    """Files, sizes, audio flags and face samples of every source of a timeline (proxies for a preview)."""
    paths: dict[str, Path] = {}
    sizes: dict[str, tuple[int, int]] = {}
    has_audio: dict[str, bool] = {}
    faces: dict[str, list[dict[str, Any]]] = {}
    for sid, src in tl["sources"].items():
        entry = index["sources"].get(sid)
        if entry:
            key = "proxy" if preview else "working"
            paths[sid] = ws_root / entry[key]
            v = entry["probe"]["video"]
            sizes[sid] = (v["width"], v["height"]) if not preview else ff.probe(paths[sid]).display_size
            has_audio[sid] = bool(entry["probe"]["audio"])
            faces[sid] = (entry.get("faces") or {}).get("samples", [])
        else:
            paths[sid] = ws_root / src["path"]
            if src["kind"] == "image":
                from PIL import Image

                with Image.open(paths[sid]) as im:
                    sizes[sid] = im.size
                has_audio[sid] = False
            else:
                info = ff.probe(paths[sid])
                sizes[sid] = info.display_size
                has_audio[sid] = info.audio is not None
    return paths, sizes, has_audio, faces


def render_base(job_dir: Path, ws_root: Path, tl: dict[str, Any], version: int, *, scale: float = 0.5) -> Path:
    """The picture without any overlay: only the main video track, cut and reframed as in the render, no audio.

    The visual QA looks for faces here, so graphics and captions never hide them. Cached by version."""
    work = job_dir / "cache" / "preview"
    work.mkdir(parents=True, exist_ok=True)
    out = work / f"base.v{version}.mp4"
    if out.exists():
        return out
    index = read_json(job_dir / "media_index.json")
    paths, sizes, has_audio, faces = collect_sources(index, ws_root, tl, preview=True)
    base_tl = json.loads(json.dumps(tl))
    base_tl["tracks"] = [next(t for t in base_tl["tracks"] if t["kind"] == "video")]
    ctx = Context(
        ws_root=ws_root,
        work_dir=work,
        source_paths=paths,
        source_sizes=sizes,
        source_has_audio=has_audio,
        faces=faces,
        scale=scale,
        encoder=["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28"],
    )
    ff.run_ffmpeg(plan(base_tl, ctx, out))
    return out


def require_ass_filter(tl: dict[str, Any]) -> None:
    """Fail with an actionable error before building the graph, not with FFmpeg's raw "No such filter"."""
    has_captions = any(t["kind"] == "caption" and t.get("enabled", True) for t in tl["tracks"])
    if has_captions and not ff.has_filter("ass"):
        raise VisierError(
            "ffmpeg_missing_libass",
            "This FFmpeg build has no `ass` filter (libass), which burning in captions needs.",
            ff.LIBASS_FIX,
        )


def render_job(
    job_dir: Path,
    ws_root: Path,
    tl: dict[str, Any],
    version: int,
    *,
    preview: bool,
    output_dir: Path,
    brand: dict[str, Any] | None = None,
    gpu_encoders: list[str] | None = None,
    browser_gpu: bool = False,
    motion_renderer: Any = None,
) -> dict[str, Any]:
    from .motion import render_clip

    require_ass_filter(tl)
    index = read_json(job_dir / "media_index.json")
    durations = {sid: e["probe"]["duration"] for sid, e in index["sources"].items()}
    for sid, src in tl["sources"].items():
        if sid not in durations and src["kind"] != "image":
            durations[sid] = ff.probe(ws_root / src["path"]).duration
    assert_valid(tl, source_durations=durations)

    rate = rate_of(tl)
    work = job_dir / "cache" / ("preview" if preview else "final")
    work.mkdir(parents=True, exist_ok=True)
    paths, sizes, has_audio, faces = collect_sources(index, ws_root, tl, preview=preview)

    # Motion layers
    motion_files: dict[str, Path] = {}
    renderer = motion_renderer or render_clip
    for t in tl["tracks"]:
        if t["kind"] == "motion" and t.get("enabled", True):
            for c in t["clips"]:
                motion_files[c["id"]] = renderer(
                    c,
                    tl["project"],
                    job_dir / "motion",
                    brand=brand,
                    gpu=browser_gpu,
                    quality="draft" if preview else "standard",
                )

    # Captions
    ass_file = None
    cap_track = next((t for t in tl["tracks"] if t["kind"] == "caption" and t.get("enabled", True)), None)
    if cap_track:
        scaled = tl if not preview else _scaled_project(tl, 0.5)
        ass_file = work / f"captions.v{version}.ass"
        ass_file.write_text(to_ass(scaled, cap_track), encoding="utf-8")

    ctx = Context(
        ws_root=ws_root,
        work_dir=work,
        source_paths=paths,
        source_sizes=sizes,
        source_has_audio=has_audio,
        faces=faces,
        motion_files=motion_files,
        ass_file=ass_file,
        fonts_dir=find_fonts_dir(ws_root),
        scale=0.5 if preview else 1.0,
    )
    plat = layout.platform(tl["project"].get("platform") or "youtube")
    settings = tl.get("audio") or {}
    target = settings.get("loudness", plat["audio"]["loudness"])
    tp = settings.get("truePeak", plat["audio"]["truePeak"])
    tl = json.loads(json.dumps(tl))
    tl.setdefault("audio", {})
    tl["audio"]["loudness"], tl["audio"]["truePeak"] = target, tp

    mix = work / f"mix.v{version}.wav"
    ff.run_ffmpeg(audio_plan(tl, ctx, mix))
    ctx.audio_file = mix
    if not preview:
        ctx.loudnorm = measure_loudnorm(audio_plan(tl, ctx, mix, measure=True), target, tp) or None
    ctx.encoder = choose_encoder(preview, plat, gpu_encoders or [])

    output_dir.mkdir(parents=True, exist_ok=True)
    base = tl["project"].get("title") or job_dir.name
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", base).strip("-") or "video"
    suffix = "preview" if preview else (tl["project"].get("platform") or "video")
    out = output_dir / f"{slug}.{suffix}.v{version}.mp4"
    try:
        ff.run_ffmpeg(plan(tl, ctx, out))
    except VisierError:
        if ctx.encoder[1] != "libx264":  # a hardware encoder failed: fall back to software
            ctx.encoder = choose_encoder(preview, plat, [])
            ff.run_ffmpeg(plan(tl, ctx, out))
        else:
            raise

    extras: dict[str, Any] = {}
    if cap_track and not preview:
        srt = out.with_suffix(".srt")
        srt.write_text(to_srt(tl, cap_track), encoding="utf-8")
        out.with_suffix(".vtt").write_text(to_vtt(tl, cap_track), encoding="utf-8")
        extras["subtitles"] = [srt.name, out.with_suffix(".vtt").name]
    chapters = [m for m in tl.get("markers", []) if m["kind"] == "chapter"]
    if chapters and not preview:
        lines = [f"{_yt_time(frames_to_seconds(m['at'], rate))} {m['text']}" for m in chapters]
        out.with_suffix(".chapters.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        extras["chapters"] = out.with_suffix(".chapters.txt").name

    manifest = {
        "file": out.name,
        "job": job_dir.name,
        "timelineVersion": version,
        "preview": preview,
        "platform": tl["project"].get("platform"),
        "encoder": ctx.encoder[1],
        "duration": round(frames_to_seconds(duration_frames(tl), rate), 3),
        "loudnessTarget": target,
        "sources": {sid: {"path": s["path"], "license": s.get("license")} for sid, s in tl["sources"].items()},
        "unlicensed": [
            s["path"] for s in tl["sources"].values() if s["path"].startswith("assets/") and not s.get("license")
        ],
        "extras": extras,
    }
    if not preview:
        write_json(out.with_suffix(".manifest.json"), manifest)
    return {"output": out, "manifest": manifest}


def _scaled_project(tl: dict[str, Any], s: float) -> dict[str, Any]:
    t = json.loads(json.dumps(tl))
    t["project"]["width"] = _even(t["project"]["width"] * s)
    t["project"]["height"] = _even(t["project"]["height"] * s)
    return t


def _yt_time(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def copy_to(src: Path, dst_dir: Path) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    return Path(shutil.copy2(src, dst_dir / src.name))
