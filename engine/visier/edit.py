"""Editing operations that produce timelines: silence, fillers, transcript edits, best take (spec 006).

Agents decide WHAT to keep; these functions turn the decision into frame-exact, word-safe clips.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Any

from . import layout
from .errors import VisierError
from .jsonio import read_json
from .paths import presets_dir
from .timeutil import parse_rate, rate_str, seconds_to_frames
from .transcript import Transcript, Word, normalize

Range = tuple[float, float]


@dataclass
class Rhythm:
    pad_before: float
    pad_after: float
    min_silence: float
    min_clip: float
    remove_fillers: bool

    @classmethod
    def named(cls, name: str) -> Rhythm:
        profiles = read_json(presets_dir() / "profiles" / "rhythm.json")["profiles"]
        if name not in profiles:
            raise VisierError("unknown_rhythm", f"Unknown rhythm '{name}'.", f"Use one of: {', '.join(profiles)}.")
        p = profiles[name]
        return cls(p["padBefore"], p["padAfter"], p["minSilence"], p["minClip"], p["removeFillers"])


def merge(ranges: list[Range], gap: float = 0.0) -> list[Range]:
    out: list[list[float]] = []
    for s, e in sorted(ranges):
        if out and s - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(round(s, 3), round(e, 3)) for s, e in out]


def subtract(keep: list[Range], remove: list[Range]) -> list[Range]:
    result = []
    for s, e in keep:
        pieces = [(s, e)]
        for rs, re_ in remove:
            nxt = []
            for ps, pe in pieces:
                if re_ <= ps or rs >= pe:
                    nxt.append((ps, pe))
                    continue
                if rs > ps:
                    nxt.append((ps, rs))
                if re_ < pe:
                    nxt.append((re_, pe))
            pieces = nxt
        result.extend(pieces)
    return [(round(s, 3), round(e, 3)) for s, e in result if e - s > 1e-3]


def keep_from_speech(speech: list[Range], duration: float, rhythm: Rhythm) -> list[Range]:
    """Speech intervals padded by the rhythm profile; pauses shorter than min_silence are kept."""
    padded = [(max(0.0, s - rhythm.pad_before), min(duration, e + rhythm.pad_after)) for s, e in speech]
    merged = merge(padded, gap=rhythm.min_silence)
    return [r for r in merged if r[1] - r[0] >= rhythm.min_clip * 0.5]


def filler_ranges(tx: Transcript, language: str) -> list[Range]:
    table = read_json(presets_dir() / "profiles" / "fillers.json")
    lang = (language or "pt").split("-")[0]
    lists = table.get(lang, table["pt"])
    always = set(lists["always"])
    isolated = set(lists["isolated"])
    words = tx.words
    out = []
    for i, w in enumerate(words):
        token = " ".join(normalize(w.text))
        if not token:
            continue
        if token in always:
            out.append((w.start, w.end))
        elif token in isolated:
            before = w.start - words[i - 1].end if i > 0 else 1.0
            after = words[i + 1].start - w.end if i + 1 < len(words) else 1.0
            if before >= 0.15 and after >= 0.15:
                out.append((w.start, w.end))
    # Immediate repetitions ("eu eu", "the the"): drop the first.
    for a, b in zip(words, words[1:], strict=False):
        if normalize(a.text) and normalize(a.text) == normalize(b.text) and b.start - a.end < 0.4:
            out.append((a.start, b.start))
    return merge(out)


def snap_to_words(ranges: list[Range], words: list[Word], *, guard: float = 0.03) -> list[Range]:
    """Never cut inside a word: move cut points to the nearest word boundary outward."""
    out = []
    for s, e in ranges:
        for w in words:
            if w.start + guard < s < w.end - guard:
                s = w.start
            if w.start + guard < e < w.end - guard:
                e = w.end
        out.append((round(s, 3), round(e, 3)))
    return merge(out)


def ranges_for_ids(tx: Transcript, ids: list[str]) -> list[Range]:
    """Segment ids (s0012) or word ids (s0012w003), or 'a..b' spans of segments."""
    out = []
    for item in ids:
        if ".." in item:
            a, b = item.split("..", 1)
            out.append((tx.segment(a).start, tx.segment(b).end))
        elif "w" in item:
            w = tx.word(item)
            out.append((w.start, w.end))
        else:
            seg = tx.segment(item)
            out.append((seg.start, seg.end))
    return merge(out)


def best_takes(tx: Transcript, sentences: list[str], *, threshold: float = 0.6) -> dict[str, Any]:
    """Group repeated takes of each script sentence; keep the last complete one (usual practice)."""
    report = []
    remove: list[Range] = []
    for sentence in sentences:
        target = normalize(sentence)
        if len(target) < 3:
            continue
        matches = []
        for seg in tx.segments:
            ratio = difflib.SequenceMatcher(None, target, normalize(seg.text)).ratio()
            if ratio >= threshold:
                matches.append((seg, ratio))
        if len(matches) > 1:
            best_ratio = max(r for _, r in matches)
            complete = [m for m in matches if m[1] >= best_ratio - 0.1]
            keep = complete[-1][0]
            for seg, _ in matches:
                if seg.id != keep.id:
                    remove.append((seg.start, seg.end))
            report.append({"sentence": sentence, "takes": [m[0].id for m in matches], "kept": keep.id})
    return {"groups": report, "remove": merge(remove)}


def ranges_to_clips(
    ranges: list[Range],
    source_id: str,
    fps: str,
    *,
    reframe: dict[str, Any] | None = None,
    tx: Transcript | None = None,
    created_by: str = "editor",
    reason: str = "",
) -> list[dict[str, Any]]:
    rate = parse_rate(fps)
    clips, at = [], 0
    for i, (s, e) in enumerate(ranges, 1):
        fin = seconds_to_frames(s, rate, mode="floor")
        fout = seconds_to_frames(e, rate, mode="ceil")
        if fout <= fin:
            continue
        clip: dict[str, Any] = {"id": f"c{i:03d}", "source": source_id, "in": fin, "out": fout, "at": at}
        if reframe:
            clip["reframe"] = dict(reframe)
        if tx:
            inside = [w for w in tx.words if w.start >= s - 0.01 and w.end <= e + 0.01]
            if inside:
                clip["transcript"] = {"firstWord": inside[0].id, "lastWord": inside[-1].id}
        clip["provenance"] = {"createdBy": created_by, "reason": reason} if reason else {"createdBy": created_by}
        clips.append(clip)
        at += fout - fin
    return clips


def draft_timeline(
    *,
    platform_id: str,
    sources: dict[str, dict[str, Any]],
    source_id: str,
    source_size: tuple[int, int],
    ranges: list[Range],
    tx: Transcript | None,
    animation_engine: str = "animejs",
    title: str = "",
    reason: str = "",
) -> dict[str, Any]:
    plat = layout.platform(platform_id)
    fps = plat["fps"]
    sw, sh = source_size
    needs_reframe = abs(sw / max(sh, 1) - plat["width"] / plat["height"]) > 0.02
    reframe = {"mode": "face", "smoothing": 0.85} if needs_reframe else None
    clips = ranges_to_clips(ranges, source_id, fps, reframe=reframe, tx=tx, reason=reason)
    if not clips:
        raise VisierError(
            "empty_edit", "Nothing left to keep after the cut.", "Use a calmer rhythm or check the audio."
        )
    return {
        "schemaVersion": "1.0.0",
        "project": {
            "title": title,
            "format": plat["format"],
            "width": plat["width"],
            "height": plat["height"],
            "fps": rate_str(parse_rate(fps)),
            "platform": platform_id,
            "animationEngine": animation_engine,
        },
        "sources": sources,
        "tracks": [{"id": "main", "kind": "video", "z": 0, "clips": clips}],
        "audio": {"denoise": "off", "cutCrossfadeMs": 12},
        "markers": [],
    }
