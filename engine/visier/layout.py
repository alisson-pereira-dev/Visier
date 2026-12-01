"""Layout by named slots (spec 009, ADR 0009). Agents pick a slot; this module computes pixels.

All rules and numbers live in presets/layout and presets/platforms, each with its source.
"""

from __future__ import annotations

import math
import textwrap
from dataclasses import asdict, dataclass
from functools import cache
from typing import Any

from .errors import ValidationFailed, VisierError
from .jsonio import read_json
from .paths import presets_dir

# Average advance width of a bold sans-serif glyph, in em. Conservative so estimates err on wrapping early.
AVG_CHAR_EM = 0.62
LINE_HEIGHT = 1.22


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def intersects(self, o: Rect) -> bool:
        return self.x < o.right and o.x < self.right and self.y < o.bottom and o.y < self.bottom

    def contains(self, o: Rect, tol: float = 0.5) -> bool:
        return (
            o.x >= self.x - tol
            and o.y >= self.y - tol
            and o.right <= self.right + tol
            and o.bottom <= self.bottom + tol
        )

    def expand(self, m: float) -> Rect:
        return Rect(self.x - m, self.y - m, self.w + 2 * m, self.h + 2 * m)

    def to_list(self) -> list[int]:
        return [round(self.x), round(self.y), round(self.w), round(self.h)]


@cache
def system() -> dict[str, Any]:
    return read_json(presets_dir() / "layout" / "system.json")


@cache
def slots() -> dict[str, Any]:
    return read_json(presets_dir() / "layout" / "slots.json")["slots"]


@cache
def platform(pid: str) -> dict[str, Any]:
    path = presets_dir() / "platforms" / f"{pid}.json"
    if not path.exists():
        available = sorted(p.stem for p in (presets_dir() / "platforms").glob("*.json"))
        raise VisierError("unknown_platform", f"Unknown platform '{pid}'.", f"Use one of: {', '.join(available)}.")
    return read_json(path)


def format_of(width: int, height: int) -> str:
    ratio = width / height
    for name, r in (("9:16", 9 / 16), ("4:5", 4 / 5), ("1:1", 1.0), ("16:9", 16 / 9)):
        if abs(ratio - r) < 0.02:
            return name
    return "16:9" if ratio > 1 else "9:16"


def blocked_zones(pid: str | None, width: int, height: int) -> list[tuple[str, Rect]]:
    if not pid:
        return []
    zones = platform(pid).get("safeZones", {})
    ref_w, ref_h = zones.get("reference", [width, height])
    sx, sy = width / ref_w, height / ref_h
    return [(z["name"], Rect(z["x"] * sx, z["y"] * sy, z["w"] * sx, z["h"] * sy)) for z in zones.get("blocked", [])]


def content_rect(pid: str | None, width: int, height: int) -> Rect:
    """Graphics-safe area minus full-width/full-height platform bands."""
    m = system()["safeAreas"]["graphicsMargin"]
    x0, y0, x1, y1 = width * m, height * m, width * (1 - m), height * (1 - m)
    for _name, z in blocked_zones(pid, width, height):
        full_w = z.w >= width * 0.98
        full_h = z.h >= height * 0.98
        if full_w and z.y <= 1:
            y0 = max(y0, z.bottom)
        elif full_w and z.bottom >= height - 1:
            y1 = min(y1, z.y)
        elif full_h and z.x <= 1:
            x0 = max(x0, z.right)
        elif full_h and z.right >= width - 1:
            x1 = min(x1, z.x)
    return Rect(x0, y0, x1 - x0, y1 - y0)


def partial_obstacles(pid: str | None, width: int, height: int) -> list[tuple[str, Rect]]:
    return [(n, z) for n, z in blocked_zones(pid, width, height) if not (z.w >= width * 0.98 or z.h >= height * 0.98)]


def column_span(spec: str, area: Rect, fmt: str) -> Rect:
    grid = system()["grid"].get(fmt, system()["grid"]["16:9"])
    cols = grid["columns"]
    gutter = grid["gutterOfWidth"] * area.w
    col_w = (area.w - gutter * (cols - 1)) / cols

    def span(first: int, count: int) -> Rect:
        x = area.x + first * (col_w + gutter)
        return Rect(x, area.y, count * col_w + (count - 1) * gutter, area.h)

    if spec == "full":
        return area
    side, frac = spec.split("-", 1)
    num, den = (int(v) for v in frac.split("/"))
    count = max(1, round(cols * num / den))
    first = 0 if side == "left" else cols - count
    return span(first, count)


def text_width_px(text: str, font_px: float) -> float:
    return len(text) * AVG_CHAR_EM * font_px


def wrap(text: str, max_chars: int) -> list[str]:
    """Break at word boundaries; prefer a bottom-heavy pyramid (shorter first line)."""
    lines = textwrap.wrap(text, width=max_chars, break_long_words=False, break_on_hyphens=False)
    if len(lines) == 2 and len(lines[0]) > len(lines[1]) + 6:
        words = text.split()
        best = lines
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            if len(a) <= max_chars and len(b) <= max_chars and len(a) <= len(b):
                best = [a, b]
        lines = best
    return lines


@dataclass
class Placement:
    slot: str
    box: list[int]
    font_px: int
    size_role: str
    align: str
    lines: list[str]
    content: list[int]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve(
    slot: str,
    width: int,
    height: int,
    *,
    platform_id: str | None = None,
    text: str = "",
    max_lines: int = 2,
    size_role: str | None = None,
    faces: list[list[float]] | None = None,
    _visited: tuple[str, ...] = (),
) -> Placement:
    """Resolve a slot into a pixel box that respects safe areas, the grid, platform UI and faces."""
    table = slots()
    if slot not in table:
        raise ValidationFailed(
            "unknown_slot", f"Unknown layout slot '{slot}'.", f"Use one of: {', '.join(sorted(table))}."
        )
    spec = table[slot]
    fmt = format_of(width, height)
    area = content_rect(platform_id, width, height)
    col = column_span(spec["cols"], area, fmt)
    scale = system()["typeScale"]
    if size_role:
        roles = [size_role]
    else:
        # Preferred sizes first, then every smaller size down to the readable minimum.
        preferred = list(spec["sizes"])
        floor = min(scale[r] for r in preferred)
        smaller = sorted(
            (r for r, v in scale.items() if isinstance(v, int | float) and v < floor), key=lambda r: -scale[r]
        )
        roles = preferred + smaller
    warnings: list[str] = []
    pad = system()["spacingUnitOfHeight"] * height

    chosen: tuple[str, float, list[str]] | None = None
    for role in roles:
        if role not in scale:
            raise ValidationFailed("unknown_size", f"Unknown size role '{role}'.", f"Use one of: {', '.join(scale)}.")
        font = scale[role] * height
        max_chars = max(4, math.floor((col.w - 2 * pad) / (AVG_CHAR_EM * font)))
        lines = wrap(text, max_chars) if text else []
        if len(lines) <= max_lines:
            chosen = (role, font, lines)
            break
    if chosen is None:
        role = roles[-1]
        font = scale[role] * height
        max_chars = max(4, math.floor((col.w - 2 * pad) / (AVG_CHAR_EM * font)))
        raise ValidationFailed(
            "text_too_long",
            f"Text does not fit slot '{slot}' in {max_lines} line(s) at the smallest allowed size.",
            f"Shorten it to about {max_chars * max_lines} characters or choose a bigger slot.",
            {"maxChars": max_chars * max_lines, "chars": len(text)},
        )
    role, font, lines = chosen
    if font < scale["minimum"] * height:
        warnings.append("font below the readable minimum")

    n_lines = max(1, len(lines))
    h = n_lines * font * LINE_HEIGHT + 2 * pad
    if spec.get("box") and not text:
        h = col.w * 9 / 16  # picture-in-picture of landscape B-roll
    widest = max((text_width_px(line, font) for line in lines), default=col.w - 2 * pad)
    w = min(col.w, widest + 2 * pad) if spec["align"] != "center" or text else col.w
    if spec["align"] == "left":
        x = col.x
    elif spec["align"] == "right":
        x = col.right - w
    else:
        x = col.x + (col.w - w) / 2
    if spec["anchor"] == "top":
        y = area.y
    elif spec["anchor"] == "bottom":
        y = area.bottom - h
    else:
        y = area.y + spec["y"] * area.h - h / 2
    y = min(max(y, area.y), area.bottom - h)
    box = Rect(x, y, w, h)

    for name, obstacle in partial_obstacles(platform_id, width, height):
        if box.intersects(obstacle):
            if obstacle.x > box.x and obstacle.x - box.x > w * 0.5:
                box = Rect(box.x, box.y, obstacle.x - box.x - pad, box.h)
                warnings.append(f"narrowed to avoid {name}")
            else:
                warnings.append(f"overlaps platform UI: {name}")

    conflict = _face_conflict(box, faces or [], width, height)
    if conflict:
        fallback = spec.get("fallback")
        if fallback and fallback not in _visited:
            return resolve(
                fallback,
                width,
                height,
                platform_id=platform_id,
                text=text,
                max_lines=max_lines,
                size_role=size_role,
                faces=faces,
                _visited=(*_visited, slot),
            )
        warnings.append("covers a face; no free fallback slot")

    return Placement(slot, box.to_list(), round(font), role, spec["align"], lines, area.to_list(), warnings)


def _face_conflict(box: Rect, faces: list[list[float]], width: int, height: int) -> bool:
    margin = system()["faceMargin"]
    for f in faces:
        fx, fy, fw, fh = f
        face = Rect(fx * width, fy * height, fw * width, fh * height)
        if box.intersects(face.expand(max(face.w, face.h) * margin)):
            return True
    return False


def check_box(box: list[float] | list[int], width: int, height: int, platform_id: str | None) -> list[str]:
    """Rules a placed element must satisfy; used by QA on the final timeline."""
    r = Rect(*box)
    problems = []
    m = system()["safeAreas"]["graphicsMargin"]
    safe = Rect(width * m, height * m, width * (1 - 2 * m), height * (1 - 2 * m))
    if not safe.contains(r):
        problems.append("outside the graphics-safe area")
    for name, z in blocked_zones(platform_id, width, height):
        if r.intersects(z):
            problems.append(f"under platform UI ({name})")
    return problems


def contrast_ratio(fg: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
    """WCAG 2.x contrast ratio between two sRGB colours (0-255)."""

    def lum(c: tuple[float, float, float]) -> float:
        def ch(v: float) -> float:
            v = v / 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

        r, g, b = (ch(x) for x in c)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)
