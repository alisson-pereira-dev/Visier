"""What is actually on screen (spec 017): a map of elements measured on rendered pixels.

For one version of a timeline it renders each element alone and measures it, so the visual QA never judges a plan,
only what the viewer would see:

- every motion clip: its transparent WebM (the layer is rendered alone already), bounding box from the alpha channel;
- every caption block: the .ass drawn by libass on a neutral grey picture of the same size, box from the pixels that
  differ from the grey (libass does not write an alpha channel on a transparent picture);
- faces: OpenCV on the picture without any overlay (`render.render_base`). Without OpenCV there is no face map and
  the face rule is reported as skipped.

Sampled frames: the first, the middle and the last of every clip and caption block, plus two per second. The map is
cached per version. Numbers that decide a rule are never here: they come from knowledge/rules.yaml.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from statistics import median
from typing import Any

import numpy as np
from PIL import Image

from . import ff, motion
from .captions import to_ass
from .jsonio import read_json, write_json
from .timeline import caption_preset, rate_of

MEASURE_VERSION = 3  # 2: elements carry `texts`, the blocks of text each shows
SAMPLE_FPS = 2  # samples per second on top of the first, middle and last frame of each element

# How pixels are read. These calibrate the measurement; they are not craft rules.
ALPHA_INK = 128  # alpha at or above this is part of a layer
BAR_FILL = 0.85  # a line this full of ink is a solid bar, not text
SCRIM_COVERAGE = 0.6  # a layer this much of the frame is a wash; only its text counts as the element
SOLID_COVERAGE = 0.55  # a layer filled more than this is a card or a plate: the text is what differs from it
PLATE_DISTANCE = 60  # per-channel difference from the plate colour that counts as text on a plate
FILL_DISTANCE = 70  # per-channel difference from a fill colour that still counts as that fill
INK_DISTANCE = 24  # per-channel difference from the grey background that counts as caption ink
GREY = 128
LINE_GAP = 0.12  # rows without ink shorter than this fraction of the line height do not split a line
CORE_ROWS = 0.45  # rows with at least this share of the densest row's ink are the x-height / capital band
EXTENDER_RATIO = 1.3  # a line this much taller than its core band has ascenders or descenders
CAP_HEIGHT_EM = 0.72  # capital height as a share of the font size, typical of sans-serif faces
X_HEIGHT_EM = 0.53  # x-height as a share of the font size
SELECT_BATCH = 400  # frame numbers per FFmpeg run
SETTLED = 0.9  # a sample is "settled" when the element covers at least this share of its largest area

BBox = tuple[int, int, int, int]  # x0, y0, x1, y1 (x1 and y1 are exclusive), in pixels of the full frame
FaceDetector = Callable[[np.ndarray], list[tuple[int, int, int, int]]]  # RGB frame -> [(x, y, w, h)]
Progress = Callable[[str], None]


def _box(v: list[int]) -> BBox:
    return int(v[0]), int(v[1]), int(v[2]), int(v[3])


@dataclass
class Line:
    bbox: BBox
    font_px: float  # estimated from the x-height or the capital height of the line, in frame pixels

    def to_dict(self) -> dict[str, Any]:
        return {"bbox": list(self.bbox), "fontPx": round(self.font_px, 1)}


@dataclass
class Sample:
    t: float  # seconds on the timeline
    bbox: BBox
    area: int  # pixels that belong to the element
    lines: list[Line] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "t": round(self.t, 3),
            "bbox": list(self.bbox),
            "area": self.area,
            "lines": [x.to_dict() for x in self.lines],
        }


@dataclass
class Element:
    id: str
    kind: str  # "motion" or "caption"
    start: float
    end: float
    role: str  # type size role: caption, body, title...
    has_text: bool
    text: str = ""
    template: str = ""
    samples: list[Sample] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)  # each block of text the element shows, separately

    def settled(self) -> list[Sample]:
        """Samples where the element is fully on screen, not still entering or leaving."""
        if not self.samples:
            return []
        biggest = max(s.area for s in self.samples)
        return [s for s in self.samples if s.area >= SETTLED * biggest]

    def near(self, t: float) -> Sample | None:
        """The settled sample closest in time to `t`, or None when `t` is outside the settled interval."""
        ok = self.settled()
        if not ok or t < ok[0].t - 1e-6 or t > ok[-1].t + 1e-6:
            return None
        return min(ok, key=lambda s: abs(s.t - t))

    def resting_bbox(self) -> BBox | None:
        ok = self.settled()
        if not ok:
            return None
        return (
            int(median(s.bbox[0] for s in ok)),
            int(median(s.bbox[1] for s in ok)),
            int(median(s.bbox[2] for s in ok)),
            int(median(s.bbox[3] for s in ok)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "role": self.role,
            "hasText": self.has_text,
            "text": self.text,
            "texts": self.texts,
            "template": self.template,
            "samples": [s.to_dict() for s in self.samples],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Element:
        samples = [
            Sample(s["t"], _box(s["bbox"]), s["area"], [Line(_box(x["bbox"]), x["fontPx"]) for x in s["lines"]])
            for s in d["samples"]
        ]
        return cls(
            d["id"],
            d["kind"],
            d["start"],
            d["end"],
            d["role"],
            d["hasText"],
            d["text"],
            d["template"],
            samples,
            d["texts"] if "texts" in d else ([d["text"]] if d["text"] else []),
        )


@dataclass
class FaceSample:
    t: float
    boxes: list[BBox]


@dataclass
class ElementMap:
    version: int
    width: int
    height: int
    fps: str
    elements: list[Element] = field(default_factory=list)
    faces: list[FaceSample] | None = None  # None: faces were not measured
    faces_note: str = ""  # why not
    key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "measureVersion": MEASURE_VERSION,
            "key": self.key,
            "version": self.version,
            "frame": {"width": self.width, "height": self.height},
            "fps": self.fps,
            "elements": [e.to_dict() for e in self.elements],
            "faces": None
            if self.faces is None
            else [{"t": round(f.t, 3), "boxes": [list(b) for b in f.boxes]} for f in self.faces],
            "facesNote": self.faces_note,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ElementMap:
        faces = None if d["faces"] is None else [FaceSample(f["t"], [_box(b) for b in f["boxes"]]) for f in d["faces"]]
        return cls(
            d["version"],
            d["frame"]["width"],
            d["frame"]["height"],
            d["fps"],
            [Element.from_dict(e) for e in d["elements"]],
            faces,
            d.get("facesNote", ""),
            d.get("key", ""),
        )


# Reading pixels ---------------------------------------------------------------------------------------------------


def bbox_of(mask: np.ndarray) -> BBox | None:
    rows, cols = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if not len(rows):
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


def find_lines(mask: np.ndarray) -> list[BBox]:
    """Text lines of a mask: runs of rows with ink, bridging the small gaps (the dot of an i, an accent)."""
    rows: list[bool] = np.asarray(mask.any(axis=1)).tolist()
    runs: list[list[int]] = []
    start = None
    for y, on in enumerate([*rows, False]):
        if on and start is None:
            start = y
        elif not on and start is not None:
            runs.append([start, y])
            start = None
    if not runs:
        return []
    tallest = max(b - a for a, b in runs)
    merged = [runs[0]]
    for a, b in runs[1:]:
        if a - merged[-1][1] <= LINE_GAP * tallest:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    out = []
    for a, b in merged:
        box = bbox_of(mask[a:b])
        if box:
            out.append((box[0], a, box[2], b))
    return out


def font_px_of_line(mask: np.ndarray, line: BBox) -> float:
    """Font size from the shape of a line: the x-height band when it has ascenders or descenders, else its height.

    Lowercase text with no ascender or descender at all (a line of only "um" or "ao") reads smaller than it is."""
    x0, y0, x1, y1 = line
    profile = mask[y0:y1, x0:x1].sum(axis=1)
    height = y1 - y0
    if not profile.any():
        return 0.0
    dense = np.flatnonzero(profile >= CORE_ROWS * profile.max())
    core = int(dense[-1] - dense[0]) + 1  # from the first to the last row that carries most of the ink
    if height / core >= EXTENDER_RATIO:
        return core / X_HEIGHT_EM
    return height / CAP_HEIGHT_EM


def _lines_of(mask: np.ndarray, within: BBox) -> list[Line]:
    """Text lines inside a box. A solid bar (an accent underline, a divider) is not a line of text: letters leave gaps,
    a bar fills its whole box."""
    x0, y0, x1, y1 = within
    sub = mask[y0:y1, x0:x1]
    lines = []
    for b in find_lines(sub):
        filled = sub[b[1] : b[3], b[0] : b[2]].mean()
        if filled < BAR_FILL:
            lines.append(Line((b[0] + x0, b[1] + y0, b[2] + x0, b[3] + y0), font_px_of_line(sub, b)))
    return lines


def _union(boxes: list[BBox]) -> BBox:
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


def _differs_from_plate(rgb: np.ndarray, shape: np.ndarray) -> np.ndarray:
    """On a card or a plate, text is what differs from the plate's most common colour."""
    quant = (rgb >> 4).astype(np.int32)
    key = quant[..., 0] * 256 + quant[..., 1] * 16 + quant[..., 2]
    values, counts = np.unique(key[shape], return_counts=True)
    plate_key = values[int(counts.argmax())]
    plate = rgb[shape & (key == plate_key)].mean(axis=0)
    text = shape & (np.abs(rgb.astype(np.int32) - plate).max(axis=2) > PLATE_DISTANCE)
    return text if text.any() else shape


def analyze_layer(rgba: np.ndarray) -> tuple[BBox, int, list[Line]] | None:
    """A motion layer (RGBA with alpha): its box, its area and its text lines. None when nothing is drawn."""
    shape = rgba[..., 3] >= ALPHA_INK
    box = bbox_of(shape)
    if box is None:
        return None
    area = int(shape.sum())
    text = shape
    if area / ((box[2] - box[0]) * (box[3] - box[1])) >= SOLID_COVERAGE:
        text = _differs_from_plate(rgba[..., :3], shape)
    lines = _lines_of(text, box)
    if lines and (box[2] - box[0]) * (box[3] - box[1]) >= SCRIM_COVERAGE * rgba.shape[0] * rgba.shape[1]:
        box = _union([ln.bbox for ln in lines])  # a full-bleed wash (an end screen's scrim): the element is its text
    return box, area, lines


def analyze_caption(
    rgb: np.ndarray, fills: list[tuple[int, int, int]] | None = None
) -> tuple[BBox, int, list[Line]] | None:
    """A caption drawn on grey. The box includes the outline; the font size is read from the fill colours only.

    `fills` are the colours the letters are filled with (the preset's colour and its highlight). The soft edge of an
    outline is neither grey nor a fill colour, so reading "what is not the outline" would count it as text."""
    pixels = rgb.astype(np.int32)
    ink = np.abs(pixels - GREY).max(axis=2) > INK_DISTANCE
    box = bbox_of(ink)
    if box is None:
        return None
    fill = ink
    if fills:
        near = np.zeros(ink.shape, dtype=bool)
        for colour in fills:
            near |= np.abs(pixels - np.array(colour)).max(axis=2) <= FILL_DISTANCE
        fill = ink & near if (ink & near).any() else ink
    return box, int(ink.sum()), _lines_of(fill, box)


# Decoding the sampled frames ---------------------------------------------------------------------------------------


def sample_indexes(n_frames: int, fps: float) -> list[int]:
    """First, middle and last frame of an element, plus SAMPLE_FPS per second."""
    if n_frames <= 0:
        return []
    step = max(1, round(fps / SAMPLE_FPS))
    picked = {0, n_frames // 2, n_frames - 1, *range(0, n_frames, step)}
    return sorted(picked)


def _balanced_sum(terms: list[str]) -> str:
    """`a+b+c+d...` as a balanced tree of parentheses. FFmpeg parses a long flat sum as a chain as deep as the sum
    is long, and runs out of memory around a few hundred terms; a balanced one is only log2(n) deep."""
    if len(terms) == 1:
        return terms[0]
    mid = len(terms) // 2
    return f"({_balanced_sum(terms[:mid])}+{_balanced_sum(terms[mid:])})"


def extract_frames(
    input_args: list[str], frames: list[int], work: Path, *, pre_filter: str = ""
) -> dict[int, np.ndarray]:
    """Decode these frame numbers (0-based, as RGBA arrays) of an input.

    The frames are picked with a `select` filter given on the command line (no filter script file: FFmpeg 9 removed
    `-filter_script`), in batches so the command stays short, since Windows limits it to about 32,000 characters."""
    wanted = sorted(set(frames))
    out: dict[int, np.ndarray] = {}
    for start in range(0, len(wanted), SELECT_BATCH):
        batch = wanted[start : start + SELECT_BATCH]
        for old in work.glob("f_*.png"):
            old.unlink()
        expr = _balanced_sum([f"eq(n,{n})" for n in batch])
        graph = (f"{pre_filter}," if pre_filter else "") + f"select='{expr}'"
        ff.run_ffmpeg(
            [*input_args, "-vf", graph, "-fps_mode", "passthrough", "-pix_fmt", "rgba", str(work / "f_%05d.png")]
        )
        for i, n in enumerate(batch, 1):
            png = work / f"f_{i:05d}.png"
            if png.exists():
                with Image.open(png) as im:
                    out[n] = np.asarray(im.convert("RGBA")).copy()
    return out


def _hex_rgb(color: str) -> tuple[int, int, int]:
    h = color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# Measuring a timeline -----------------------------------------------------------------------------------------------


def _motion_texts(clip: dict[str, Any], manifest: dict[str, Any]) -> list[str]:
    """The blocks of text a clip shows: the params the template lays out as text (`layoutText`), else its text params.

    Text params that are not shown (a locale such as pt-BR) are left out."""
    params = manifest.get("params", {})
    names = manifest.get("layoutText") or [n for n, p in params.items() if p.get("type") == "text"]
    out = []
    for name in names:
        value = clip.get("params", {}).get(name, params.get(name, {}).get("default"))
        if value and str(value).strip():
            out.append(str(value))
    return out


def measure_motion(clip: dict[str, Any], webm: Path, tl: dict[str, Any], work: Path, size: tuple[int, int]) -> Element:
    _dir, manifest = motion.load_template(clip["template"])
    rate = rate_of(tl)
    texts = _motion_texts(clip, manifest)
    el = Element(
        clip["id"],
        "motion",
        float(clip["at"] / rate),
        float((clip["at"] + clip["duration"]) / rate),
        manifest.get("sizeRole") or "body",
        bool(texts),
        " ".join(texts),
        clip["template"],
        texts=texts,
    )
    idx = sample_indexes(clip["duration"], float(rate))
    frames = extract_frames(["-c:v", "libvpx-vp9", "-i", str(webm)], idx, work)
    for i in idx:
        arr = frames.get(i)
        if arr is None:
            continue
        res = analyze_layer(arr)
        if res is None:
            continue
        box, area, lines = res
        sx, sy = size[0] / arr.shape[1], size[1] / arr.shape[0]  # a layer rendered at another size
        el.samples.append(_scaled(float((clip["at"] + i) / rate), box, area, lines, sx, sy))
    return el


def _scaled(t: float, box: BBox, area: int, lines: list[Line], sx: float, sy: float) -> Sample:
    def b(x: BBox) -> BBox:
        return round(x[0] * sx), round(x[1] * sy), round(x[2] * sx), round(x[3] * sy)

    return Sample(t, b(box), round(area * sx * sy), [Line(b(x.bbox), x.font_px * sy) for x in lines])


def measure_captions(
    tl: dict[str, Any], track: dict[str, Any], work: Path, size: tuple[int, int], fonts_dir: Path | None = None
) -> list[Element]:
    rate = rate_of(tl)
    preset = caption_preset(track["preset"]) or {}
    fills = [_hex_rgb(c) for c in {preset.get("color"), preset.get("highlightColor")} if c]
    ass = work / "captions.measure.ass"
    ass.write_text(to_ass(tl, track), encoding="utf-8")
    wanted: dict[str, list[int]] = {}
    for b in track["blocks"]:
        wanted[b["id"]] = [b["at"] + i for i in sample_indexes(b["duration"], float(rate))]
    frames_all = sorted({n for ns in wanted.values() for n in ns})
    if not frames_all:
        return []
    fonts = f":fontsdir='{_ff(fonts_dir)}'" if fonts_dir else ""
    pre = f"ass=filename='{_ff(ass)}'{fonts}"
    fps = f"{rate.numerator}/{rate.denominator}"
    seconds = (frames_all[-1] + 2) / float(rate) + 0.1
    src = [
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x{GREY:02x}{GREY:02x}{GREY:02x}:s={size[0]}x{size[1]}:r={fps}:d={seconds:.3f}",
    ]
    frames = extract_frames(src, frames_all, work, pre_filter=pre)
    out = []
    for b in track["blocks"]:
        text = " ".join(b["lines"])
        el = Element(
            b["id"],
            "caption",
            float(b["at"] / rate),
            float((b["at"] + b["duration"]) / rate),
            "caption",
            True,
            text,
            texts=[text],
        )
        for n in wanted[b["id"]]:
            arr = frames.get(n)
            res = analyze_caption(arr[..., :3], fills) if arr is not None else None
            if res is not None:
                box, area, lines = res
                el.samples.append(Sample(float(n / rate), box, area, lines))
        out.append(el)
    return out


def _ff(path: Path) -> str:
    """A path inside a filter graph: forward slashes, escaped colon and quote."""
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def opencv_face_detector() -> FaceDetector | None:
    """OpenCV's frontal-face Haar cascade, or None when OpenCV (the `vision` extra) is not installed."""
    try:
        import cv2
    except ImportError:
        return None
    if not hasattr(cv2, "CascadeClassifier"):
        return None
    cascade = Path(str(getattr(getattr(cv2, "data"), "haarcascades"))) / "haarcascade_frontalface_default.xml"  # noqa: B009
    clf = cv2.CascadeClassifier(str(cascade))
    if clf.empty():
        return None

    def detect(frame: np.ndarray) -> list[tuple[int, int, int, int]]:
        gray = cv2.cvtColor(frame[..., :3], cv2.COLOR_RGB2GRAY)
        side = gray.shape[1] // 20
        found = clf.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(side, side))
        return [(int(x), int(y), int(w), int(h)) for x, y, w, h in found]

    return detect


def measure_faces(
    base_video: Path, times: list[float], tl: dict[str, Any], work: Path, size: tuple[int, int], detector: FaceDetector
) -> list[FaceSample]:
    rate = rate_of(tl)
    index = {round(t * float(rate)): t for t in times}
    frames = extract_frames(["-i", str(base_video)], list(index), work)
    out = []
    for n, t in sorted(index.items(), key=lambda kv: kv[1]):
        arr = frames.get(n)
        if arr is None:
            continue
        sx, sy = size[0] / arr.shape[1], size[1] / arr.shape[0]
        boxes = [
            (round(x * sx), round(y * sy), round((x + w) * sx), round((y + h) * sy)) for x, y, w, h in detector(arr)
        ]
        out.append(FaceSample(t, boxes))
    return out


def face_times(elements: list[Element], duration: float) -> list[float]:
    """When to look for faces: wherever an element was sampled, and twice a second everywhere."""
    times = {round(s.t, 3) for e in elements for s in e.samples}
    times |= {round(k / SAMPLE_FPS, 3) for k in range(int(duration * SAMPLE_FPS) + 1)}
    return sorted(times)


def timeline_duration(tl: dict[str, Any]) -> float:
    from .timeline import duration_frames

    return float(Fraction(duration_frames(tl)) / rate_of(tl))


def cache_key(tl: dict[str, Any], motion_files: dict[str, Path], detector: bool, drawn: str = "") -> str:
    """`drawn` is what the engine would draw for the captions (the .ass text): a change in the layout or in a preset
    changes it, and the cached measurements are then out of date even though the timeline is the same."""
    payload = json.dumps(
        {
            "v": MEASURE_VERSION,
            "drawn": hashlib.sha256(drawn.encode()).hexdigest(),
            "tl": tl,
            "motion": {k: v.name for k, v in sorted(motion_files.items())},
            "faces": detector,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def build_map(
    job_dir: Path,
    ws_root: Path,
    tl: dict[str, Any],
    version: int,
    *,
    brand: dict[str, Any] | None = None,
    detector: FaceDetector | None = None,
    use_opencv: bool = True,
    base_video: Path | None = None,
    progress: Progress | None = None,
) -> ElementMap:
    """Measure a version of a timeline. Reads the cache `qa/elements.vN.json` when nothing changed.

    `detector` replaces OpenCV (tests); `base_video` is the picture without overlays (made when absent)."""
    from . import render

    say = progress or (lambda _m: None)
    project = tl["project"]
    size = (project["width"], project["height"])
    rate = rate_of(tl)
    detect = detector or (opencv_face_detector() if use_opencv else None)

    clips = [c for t in tl["tracks"] if t["kind"] == "motion" and t.get("enabled", True) for c in t["clips"]]
    motion_files: dict[str, Path] = {}
    for c in clips:
        found = None
        for quality in ("standard", "draft"):  # whichever the last render used
            p = motion.cached_clip_path(c, project, job_dir / "motion", brand=brand, quality=quality)
            if p.exists():
                found = p
                break
        if found is None:
            say(f"rendering motion layer {c['id']}")
            found = motion.render_clip(c, project, job_dir / "motion", brand=brand, quality="draft")
        motion_files[c["id"]] = found

    cache = job_dir / "qa" / f"elements.v{version}.json"
    track = next((t for t in tl["tracks"] if t["kind"] == "caption" and t.get("enabled", True)), None)
    key = cache_key(tl, motion_files, detect is not None, to_ass(tl, track) if track else "")
    if cache.exists():
        cached = read_json(cache)
        if cached.get("key") == key and cached.get("measureVersion") == MEASURE_VERSION:
            say("using the cached element map")
            return ElementMap.from_dict(cached)

    emap = ElementMap(version, size[0], size[1], f"{rate.numerator}/{rate.denominator}", key=key)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for c in clips:
            say(f"measuring {c['id']}")
            emap.elements.append(measure_motion(c, motion_files[c["id"]], tl, work, size))
        if track:
            say("measuring captions")
            from .render import find_fonts_dir

            emap.elements += measure_captions(tl, track, work, size, find_fonts_dir(ws_root))
        if detect is None:
            emap.faces_note = "OpenCV is not installed (pip install 'visier[vision]'), so faces were not measured."
        else:
            say("looking for faces")
            base = base_video or render.render_base(job_dir, ws_root, tl, version)
            times = face_times(emap.elements, timeline_duration(tl))
            emap.faces = measure_faces(base, times, tl, work, size, detect)
    cache.parent.mkdir(parents=True, exist_ok=True)
    write_json(cache, emap.to_dict())
    return emap
