"""Templates and HyperFrames rendering of motion layers (spec 008, ADR 0002, ADR 0005).

A template is a folder with template.json, index.html and one animation file per engine. The engine
fills it with parameters, brand colours and a layout box, then HyperFrames renders a transparent clip.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from . import exe, layout
from .errors import MissingTool, VisierError
from .jsonio import read_json
from .paths import motion_dir, templates_dir
from .timeutil import frames_to_seconds, parse_rate

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
ENGINE_LIBS = {
    "gsap": ("gsap/dist/gsap.min.js", "gsap.min.js"),
    "animejs": ("animejs/dist/bundles/anime.umd.min.js", "anime.umd.min.js"),
}
DEFAULT_BRAND = {
    "colors": {
        "primary": "#2563EB",
        "secondary": "#F59E0B",
        "text": "#FFFFFF",
        "textOnPrimary": "#FFFFFF",
        "surface": "#0F172A",
    },
    "fonts": {"title": "Inter", "body": "Inter"},
    "radius": 0.012,
}


def list_templates() -> list[dict[str, Any]]:
    out = []
    for d in sorted(templates_dir().iterdir()) if templates_dir().exists() else []:
        f = d / "template.json"
        if f.exists():
            m = read_json(f)
            out.append({k: m.get(k) for k in ("id", "name", "category", "engines", "formats", "slots", "duration")})
    return out


def load_template(tid: str) -> tuple[Path, dict[str, Any]]:
    d = templates_dir() / tid
    if not (d / "template.json").exists():
        raise VisierError("unknown_template", f"Unknown template '{tid}'.", "Run `visier template list`.")
    return d, read_json(d / "template.json")


def validate_params(manifest: dict[str, Any], params: dict[str, Any]) -> list[dict[str, str]]:
    problems = []
    spec = manifest.get("params", {})
    for name in params:
        if name not in spec:
            problems.append({"message": f"Unknown parameter '{name}'.", "fix": f"Use: {', '.join(spec)}."})
    for name, p in spec.items():
        value = params.get(name)
        if value is None:
            if p.get("required"):
                problems.append({"message": f"Missing required parameter '{name}'.", "fix": p.get("help", "")})
            continue
        kind = p.get("type", "text")
        if kind == "text":
            if not isinstance(value, str):
                problems.append({"message": f"'{name}' must be text.", "fix": ""})
            elif len(value) > p.get("maxChars", 10_000):
                problems.append(
                    {
                        "message": f"'{name}' has {len(value)} characters; the template allows {p['maxChars']}.",
                        "fix": "Shorten the text; the layout would overflow.",
                    }
                )
        elif kind == "color" and not (isinstance(value, str) and (HEX.match(value) or value.startswith("brand."))):
            problems.append({"message": f"'{name}' must be #RRGGBB or brand.<name>.", "fix": ""})
        elif kind == "number" and not isinstance(value, int | float):
            problems.append({"message": f"'{name}' must be a number.", "fix": ""})
        elif kind == "number" and not (p.get("min", float("-inf")) <= value <= p.get("max", float("inf"))):
            problems.append({"message": f"'{name}' must be between {p.get('min')} and {p.get('max')}.", "fix": ""})
        elif kind == "choice" and value not in p.get("options", []):
            problems.append({"message": f"'{name}' must be one of {p.get('options')}.", "fix": ""})
    return problems


def resolve_brand(brand: dict[str, Any] | None) -> dict[str, Any]:
    out = json.loads(json.dumps(DEFAULT_BRAND))
    if brand:
        out["colors"].update(brand.get("colors", {}))
        out["fonts"].update(brand.get("fonts", {}))
        if "radius" in brand:
            out["radius"] = brand["radius"]
    return out


def _resolve_value(value: Any, brand: dict[str, Any]) -> Any:
    if isinstance(value, str) and value.startswith("brand."):
        key = value.split(".", 1)[1]
        return brand["colors"].get(key, brand["colors"]["primary"])
    return value


def build_params(
    manifest: dict[str, Any],
    clip: dict[str, Any],
    project: dict[str, Any],
    brand: dict[str, Any],
    engine: str,
    faces: list[list[float]] | None = None,
) -> dict[str, Any]:
    width, height = project["width"], project["height"]
    rate = parse_rate(project["fps"])
    values = {}
    for name, p in manifest.get("params", {}).items():
        value = clip.get("params", {}).get(name, p.get("default"))
        values[name] = _resolve_value(value, brand)
    text = " ".join(str(values.get(k, "")) for k in manifest.get("layoutText", []) if values.get(k))
    place = layout.resolve(
        clip["slot"],
        width,
        height,
        platform_id=project.get("platform"),
        text=text,
        max_lines=manifest.get("maxLines", 2),
        size_role=manifest.get("sizeRole"),
        faces=faces,
    )
    return {
        "width": width,
        "height": height,
        "duration": round(frames_to_seconds(clip["duration"], rate), 4),
        "fps": project["fps"],
        "engine": engine,
        "box": place.box,
        "fontPx": place.font_px,
        "align": place.align,
        "lines": place.lines,
        "slot": place.slot,
        "brand": brand,
        "params": values,
    }


def composition_html(template_dir: Path, manifest: dict[str, Any], params: dict[str, Any]) -> str:
    engine = params["engine"]
    html = (template_dir / "index.html").read_text(encoding="utf-8")
    anim_file = template_dir / f"anim.{engine}.js"
    if not anim_file.exists():
        raise VisierError(
            "engine_unsupported",
            f"Template '{manifest['id']}' has no {engine} version.",
            f"Use animationEngine one of {manifest.get('engines')}.",
        )
    lib = ENGINE_LIBS[engine][1]
    runtime = (motion_dir() / "visier-runtime.js").read_text(encoding="utf-8")
    head = (
        f'<script src="assets/{lib}"></script>\n'
        f"<script>window.VISIER = {json.dumps(params, ensure_ascii=False)};</script>\n"
        f"<script>{runtime}</script>"
    )
    body_script = f"<script>{anim_file.read_text(encoding='utf-8')}</script>"
    html = html.replace("<!--VISIER:HEAD-->", head).replace("<!--VISIER:SCRIPT-->", body_script)
    html = html.replace("__W__", str(params["width"])).replace("__H__", str(params["height"]))
    html = html.replace("__DURATION__", f"{params['duration']:.4f}")
    return html


def hyperframes_cmd() -> list[str]:
    local = motion_dir() / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    if local.exists():
        return [str(local)]
    npx = exe.resolve_exe("npx")
    if npx:
        return [npx, "--no-install", "hyperframes"]
    raise MissingTool(
        "missing_hyperframes",
        "HyperFrames is not installed, so motion graphics cannot be rendered.",
        "Install Node.js 22+ and run `visier install` (it runs `npm ci` in the motion folder).",
    )


def lib_path(engine: str) -> Path:
    path = motion_dir() / "node_modules" / ENGINE_LIBS[engine][0]
    if not path.exists():
        raise MissingTool(
            "missing_animation_lib",
            f"The {engine} library is not installed.",
            "Run `visier install` (it installs gsap and animejs in the motion folder).",
        )
    return path


def _cache_entry(
    clip: dict[str, Any],
    project: dict[str, Any],
    out_dir: Path,
    brand: dict[str, Any] | None,
    engine: str | None,
    quality: str,
    faces: list[list[float]] | None,
) -> tuple[str, str, Path]:
    """(engine, composition html, cached webm path) of a clip: the cache key is the hash of html + quality."""
    template_dir, manifest = load_template(clip["template"])
    engine = engine or project.get("animationEngine") or manifest["engines"][0]
    if engine not in manifest["engines"]:
        engine = manifest["engines"][0]
    params = build_params(manifest, clip, project, resolve_brand(brand), engine, faces)
    html = composition_html(template_dir, manifest, params)
    key = hashlib.sha256((html + quality).encode()).hexdigest()[:16]
    return engine, html, out_dir / f"{clip['id']}.{key}.webm"


def cached_clip_path(
    clip: dict[str, Any],
    project: dict[str, Any],
    out_dir: Path,
    *,
    brand: dict[str, Any] | None = None,
    quality: str = "standard",
) -> Path:
    """Where `render_clip` caches this clip for this quality. The file may not exist yet."""
    return _cache_entry(clip, project, out_dir, brand, None, quality, None)[2]


def render_clip(
    clip: dict[str, Any],
    project: dict[str, Any],
    out_dir: Path,
    *,
    brand: dict[str, Any] | None = None,
    engine: str | None = None,
    gpu: bool = False,
    quality: str = "standard",
    faces: list[list[float]] | None = None,
    timeout: float = 900,
) -> Path:
    """Render one motion clip to a transparent WebM, cached by the hash of its inputs."""
    template_dir, manifest = load_template(clip["template"])
    engine, html, out = _cache_entry(clip, project, out_dir, brand, engine, quality, faces)
    if out.exists():
        return out
    comp = out.with_suffix("")  # <clip id>.<key>, next to the webm
    (comp / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy(lib_path(engine), comp / "assets" / ENGINE_LIBS[engine][1])
    for asset in manifest.get("assets", []):
        shutil.copy(template_dir / asset, comp / "assets" / Path(asset).name)
    (comp / "index.html").write_text(html, encoding="utf-8")
    env = dict(os.environ, HYPERFRAMES_NO_TELEMETRY="1", DO_NOT_TRACK="1")
    cmd = [
        *hyperframes_cmd(),
        "render",
        "--format",
        "webm",
        "-q",
        "draft" if quality == "draft" else "standard",
        "--protocol-timeout",
        "30000",
        "-o",
        str(out.resolve()),
    ]
    if not gpu:
        # Without a GPU, Chrome's GPU probe can stall the first capture session (seen on llvmpipe).
        cmd.append("--no-browser-gpu")
    proc = exe.run_exe(cmd, cwd=comp, env=env, timeout=timeout)
    if proc.returncode != 0 or not out.exists():
        raise VisierError(
            "motion_render_failed",
            f"HyperFrames could not render motion clip '{clip['id']}'.",
            "Run `npx hyperframes lint` in the composition folder shown in details.",
            {"composition": str(comp), "stderr": (proc.stderr or proc.stdout)[-3000:]},
        )
    return out
