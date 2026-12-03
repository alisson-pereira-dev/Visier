"""Contact sheet for the agents (spec 017): frames of the render with the measurements drawn on top.

Each frame gets the 9:16 grid, the safe area, the shared text axis, the faces that were found and the boxes of the
elements, with the time and the ids of the rules that failed there in a bar above it. The sheet is for the
specialists to look at (`visier look`); it is never part of a video.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import layout, measure, qa_visual
from .qa_visual import _densest
from .timeutil import player_time

COLUMNS = 4  # frames per row of the sheet
FRAME_W = 360  # width of each frame on the sheet, in pixels
BAR_H = 30
GAP = 10
MOMENT_GAP_S = 1.0  # two failures closer than this share one frame
MAX_MOMENTS = 12
LABEL_IDS = 2  # rule ids named in a frame's bar; the rest are counted (the full list is in the report)

BG = (24, 26, 31)
GRID = (255, 255, 255, 40)
SAFE = (70, 200, 120, 255)
AXIS = (60, 190, 255, 255)
FACE = (255, 60, 120, 255)
BOX = (255, 214, 0, 255)
BAD = (255, 60, 60, 255)


def pick_moments(report: dict[str, Any], emap: measure.ElementMap, limit: int = MAX_MOMENTS) -> list[float]:
    """Failures first (one frame per cluster), then the middle of each element, spread over the video."""
    picked: list[float] = []
    for f in sorted(report["findings"], key=lambda f: f["at_s"]):
        if f["at_s"] is not None and all(abs(f["at_s"] - t) >= MOMENT_GAP_S for t in picked):
            picked.append(f["at_s"])
    extra = []
    for el in sorted(emap.elements, key=lambda e: e.start):
        ok = el.settled()
        if ok:
            extra.append(ok[len(ok) // 2].t)
    for t in extra:
        if len(picked) >= limit:
            break
        if all(abs(t - p) >= MOMENT_GAP_S for p in picked):
            picked.append(t)
    return sorted(picked[:limit])


def failing_at(report: dict[str, Any], emap: measure.ElementMap, t: float) -> list[str]:
    """Ids of the rules that failed on this frame: on an element that is on screen, or at about this time."""
    active = {e.id for e in emap.elements if e.start <= t <= e.end}
    ids = []
    for f in report["findings"]:
        if (abs(f["at_s"] - t) <= MOMENT_GAP_S / 2 or f["element"] in active) and f["rule"] not in ids:
            ids.append(f["rule"])
    return ids


def _scaled(box: tuple[int, int, int, int], k: float) -> tuple[float, float, float, float]:
    return box[0] * k, box[1] * k, box[2] * k, box[3] * k


def draw_frame(
    frame: np.ndarray, t: float, emap: measure.ElementMap, report: dict[str, Any], params: dict[str, Any]
) -> Image.Image:
    """One frame with the grid, safe area, axis, faces and element boxes drawn over it."""
    img = Image.fromarray(frame[..., :3]).convert("RGBA")
    k = img.width / emap.width
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fmt = layout.format_of(emap.width, emap.height)
    grid = layout.system()["grid"].get(fmt, layout.system()["grid"]["16:9"])
    for c in range(1, grid["columns"]):
        x = emap.width * c / grid["columns"] * k
        d.line([(x, 0), (x, img.height)], fill=GRID, width=1)
    area = qa_visual.safe_rect(params["LAY-SAFE-01"], emap.width, emap.height)
    d.rectangle(
        _scaled((round(area.x), round(area.y), round(area.right), round(area.bottom)), k), outline=SAFE, width=2
    )

    texts = [e for e in emap.elements if e.has_text]
    boxes = [(e, e.resting_bbox()) for e in texts]
    centres = [(e, (b[0] + b[2]) / 2) for e, b in boxes if b is not None]
    if len(centres) >= 2:
        x = _densest(centres, params["LAY-AXIS-01"]["tolerance_px"]) * k
        d.line([(x, 0), (x, img.height)], fill=AXIS, width=2)

    failing = {f["element"] for f in report["findings"]}
    for el in emap.elements:
        s = el.near(t) if el.start <= t <= el.end else None
        if s is None:
            continue
        colour = BAD if el.id in failing else BOX
        d.rectangle(_scaled(s.bbox, k), outline=colour, width=3 if el.id in failing else 2)
    if emap.faces:
        near = min(emap.faces, key=lambda f: abs(f.t - t))
        if abs(near.t - t) <= 0.5 / measure.SAMPLE_FPS + 1e-6:
            for box in near.boxes:
                d.rectangle(_scaled(box, k), outline=FACE, width=3)
    return Image.alpha_composite(img, layer).convert("RGB")


def build_sheet(
    frames: list[tuple[float, Image.Image]], ids_by_time: dict[float, list[str]], columns: int = COLUMNS
) -> Image.Image:
    """Lay the frames out in a grid. Each one has a bar with its time and the rules that failed in it."""
    font = ImageFont.load_default(size=15)
    cols = max(1, min(columns, len(frames)))
    rows = -(-len(frames) // cols)
    cell_h = max(round(f.height * FRAME_W / f.width) for _t, f in frames) + BAR_H
    sheet = Image.new("RGB", (cols * (FRAME_W + GAP) + GAP, rows * (cell_h + GAP) + GAP), BG)
    d = ImageDraw.Draw(sheet)
    for i, (t, img) in enumerate(frames):
        x, y = GAP + (i % cols) * (FRAME_W + GAP), GAP + (i // cols) * (cell_h + GAP)
        shown = img.resize((FRAME_W, round(img.height * FRAME_W / img.width)))
        ids = ids_by_time.get(t, [])
        shown_ids = ids[:LABEL_IDS]
        label = " ".join(shown_ids) + (f" +{len(ids) - LABEL_IDS}" if len(ids) > LABEL_IDS else "")
        d.text(
            (x + 4, y + 6),
            f"{player_time(t)}  " + (label if ids else "ok"),
            fill=BAD[:3] if ids else SAFE[:3],
            font=font,
        )
        sheet.paste(shown, (x, y + BAR_H))
    return sheet


def make_sheet(
    video: Path,
    times: list[float],
    emap: measure.ElementMap,
    report: dict[str, Any],
    params: dict[str, Any],
    out: Path,
) -> list[dict[str, Any]]:
    """Render the contact sheet of `video` at these times. Returns each frame's time and failing rule ids."""
    if not times:
        raise ValueError("no moments to show")
    rate_num, rate_den = (int(v) for v in emap.fps.split("/"))
    fps = rate_num / rate_den
    with tempfile.TemporaryDirectory() as tmp:
        index = {round(t * fps): t for t in times}
        grabbed = measure.extract_frames(["-i", str(video)], list(index), Path(tmp))
    frames, ids_by_time, listed = [], {}, []
    for n, t in sorted(index.items(), key=lambda kv: kv[1]):
        arr = grabbed.get(n)
        if arr is None:
            continue
        frames.append((t, draw_frame(arr, t, emap, report, params)))
        ids_by_time[t] = failing_at(report, emap, t)
        listed.append({"at": player_time(t), "at_s": round(t, 2), "failed": ids_by_time[t]})
    out.parent.mkdir(parents=True, exist_ok=True)
    build_sheet(frames, ids_by_time).save(out)
    return listed
