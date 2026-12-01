"""Caption blocks from the transcript through the cut, and ASS rendering for libass (spec 007)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

from . import layout
from .errors import VisierError
from .timeline import caption_preset, main_track, rate_of
from .timeutil import frames_to_seconds
from .transcript import Transcript

SENTENCE_END = re.compile(r"[.!?…]$")


@dataclass
class TWord:
    text: str
    start: int  # timeline frames
    end: int


def map_words(tl: dict[str, Any], transcripts: dict[str, Transcript]) -> list[TWord]:
    """Place transcript words on the timeline through the main-track cuts. Words cut away disappear."""
    rate = rate_of(tl)
    main = main_track(tl)
    if not main:
        return []
    out: list[TWord] = []
    for clip in sorted(main["clips"], key=lambda c: c["at"]):
        tx = transcripts.get(clip["source"])
        if not tx:
            continue
        c_in = Fraction(clip["in"]) / rate
        c_out = Fraction(clip["out"]) / rate
        for w in tx.words:
            ws, we = Fraction(w.start).limit_denominator(10_000), Fraction(w.end).limit_denominator(10_000)
            mid = (ws + we) / 2
            if not (c_in <= mid < c_out):
                continue
            s = clip["at"] + round((max(ws, c_in) - c_in) * rate)
            e = clip["at"] + round((min(we, c_out) - c_in) * rate)
            out.append(TWord(w.text.strip(), s, max(e, s + 1)))
    return out


def build_blocks(words: list[TWord], preset: dict[str, Any], rate: Fraction) -> list[dict[str, Any]]:
    reading = layout.system()["reading"]
    max_chars = preset["maxCharsPerLine"]
    max_lines = preset["maxLines"]
    budget = max_chars * max_lines
    max_frames = int(reading["maxSeconds"] * rate)
    gap_frames = int(Fraction(1, 2) * rate)
    min_frames = int(Fraction(reading["minSeconds"]).limit_denominator(1000) * rate + 1)
    upper = preset.get("uppercase", False)

    groups: list[list[TWord]] = []
    cur: list[TWord] = []
    for w in words:
        text = " ".join(x.text for x in [*cur, w])
        new_block = bool(cur) and (
            len(text) > budget
            or w.start - cur[-1].end > gap_frames
            or w.end - cur[0].start > max_frames
            or (SENTENCE_END.search(cur[-1].text) and len(" ".join(x.text for x in cur)) >= max_chars * 0.6)
        )
        if new_block:
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)

    blocks = []
    for i, g in enumerate(groups, 1):
        text = " ".join(w.text for w in g)
        if upper:
            text = text.upper()
        lines = layout.wrap(text, max_chars) or [text]
        at = g[0].start
        end = g[-1].end
        nxt = groups[i][0].start if i < len(groups) else None
        if end - at < min_frames:
            end = at + min_frames if nxt is None else min(at + min_frames, nxt - 2)
        if nxt is not None:
            end = min(end, nxt - 2)  # two-frame gap between events (Netflix TTSG)
        end = max(end, at + 1)
        blocks.append(
            {
                "id": f"cap{i:04d}",
                "at": at,
                "duration": end - at,
                "lines": lines[:max_lines] if len(lines) <= max_lines else _fold(lines, max_lines),
                "words": [
                    {
                        "text": w.text.upper() if upper else w.text,
                        "at": w.start - at,
                        "duration": max(1, w.end - w.start),
                    }
                    for w in g
                ],
            }
        )
    return blocks


def _fold(lines: list[str], n: int) -> list[str]:
    return [*lines[: n - 1], " ".join(lines[n - 1 :])]


def build_track(
    tl: dict[str, Any],
    transcripts: dict[str, Transcript],
    *,
    preset_id: str = "bold-highlight",
    slot: str = "caption-bottom",
) -> dict[str, Any]:
    preset = caption_preset(preset_id)
    if preset is None:
        raise VisierError("unknown_preset", f"Unknown caption preset '{preset_id}'.", "See presets/captions.")
    words = map_words(tl, transcripts)
    if not words:
        raise VisierError(
            "no_words", "No transcript words fall inside the kept clips.", "Check the transcript and cuts."
        )
    blocks = build_blocks(words, preset, rate_of(tl))
    return {
        "id": "captions",
        "kind": "caption",
        "z": 50,
        "preset": preset_id,
        "slot": slot,
        "highlight": preset.get("highlight", "word"),
        "blocks": blocks,
    }


# ASS ------------------------------------------------------------------------------------------------


def _ass_color(hex_color: str, alpha: float = 0.0) -> str:
    h = hex_color.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    a = round(alpha * 255)
    return f"&H{a:02X}{b}{g}{r}".upper()


def _ass_time(frames: int, rate: Fraction) -> str:
    cs = round(frames_to_seconds(frames, rate) * 100)
    return f"{cs // 360000}:{cs % 360000 // 6000:02d}:{cs % 6000 // 100:02d}.{cs % 100:02d}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def to_ass(tl: dict[str, Any], track: dict[str, Any], *, fonts: list[str] | None = None) -> str:
    rate = rate_of(tl)
    p = tl["project"]
    width, height = p["width"], p["height"]
    preset = caption_preset(track["preset"]) or {}
    sample = max((" ".join(b["lines"]) for b in track["blocks"]), key=len, default="")
    place = layout.resolve(
        track["slot"],
        width,
        height,
        platform_id=p.get("platform"),
        text=sample[: preset["maxCharsPerLine"] * preset["maxLines"]],
        max_lines=preset["maxLines"],
        size_role=preset.get("size", "caption"),
    )
    x, y, w, h = place.box
    font_px = place.font_px
    family = (fonts or [preset.get("font", "Inter")])[0]
    outline = round(preset.get("outlineWidth", 0) * font_px, 1)
    shadow = round(preset.get("shadow", 0) * font_px, 1)
    box = preset.get("box")
    border_style = 3 if box else 1
    back = _ass_color(box["color"], 1 - box["opacity"]) if box else _ass_color("#000000", 0.4)
    bold = -1 if preset.get("weight", 400) >= 600 else 0
    primary = _ass_color(preset["color"])
    secondary = _ass_color(preset.get("highlightColor", preset["color"]))
    outline_c = _ass_color(preset.get("outline", "#000000"))
    cx = x + w / 2
    if track["slot"] == "caption-bottom":
        an, py = 2, float(y + h)
    else:
        an, py = 5, y + h / 2

    head = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Visier,{family},{font_px},{primary},{secondary},{outline_c},{back},{bold},0,0,0,100,100,0,0,"
        f"{border_style},{outline},{shadow},{an},0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    pos = f"\\an{an}\\pos({cx:.0f},{py:.0f})"
    events = []
    mode = track.get("highlight", "word")
    anim = preset.get("animation", "none")
    hl = _ass_color(preset.get("highlightColor", "#FFD400"))
    for b in track["blocks"]:
        start, end = b["at"], b["at"] + b["duration"]
        words = b.get("words") or []
        if anim == "karaoke" and words:
            parts, cursor = [], 0
            for wd in words:
                gap = wd["at"] - cursor
                if gap > 0:
                    parts.append(f"{{\\k{round(frames_to_seconds(gap, rate) * 100)}}}")
                parts.append(f"{{\\kf{round(frames_to_seconds(wd['duration'], rate) * 100)}}}{_escape(wd['text'])} ")
                cursor = wd["at"] + wd["duration"]
            text = "".join(parts).strip()
            # \k sweeps from SecondaryColour to PrimaryColour: swap so unspoken words are white.
            events.append(
                f"Dialogue: 0,{_ass_time(start, rate)},{_ass_time(end, rate)},Visier,,0,0,0,,"
                f"{{{pos}\\1c{secondary}\\2c{primary}}}{text}"
            )
        elif mode in ("word", "keyword") and words:
            for i, wd in enumerate(words):
                ws = start + wd["at"]
                we = start + words[i + 1]["at"] if i + 1 < len(words) else end
                if we <= ws:
                    continue
                pop = "\\fscx112\\fscy112" if anim == "pop" else ""
                rendered = _highlight_lines(b["lines"], words, i, hl, pop, keyword_only=mode == "keyword")
                events.append(
                    f"Dialogue: 0,{_ass_time(ws, rate)},{_ass_time(we, rate)},Visier,,0,0,0,,{{{pos}}}{rendered}"
                )
        else:
            text = "\\N".join(_escape(line) for line in b["lines"])
            events.append(f"Dialogue: 0,{_ass_time(start, rate)},{_ass_time(end, rate)},Visier,,0,0,0,,{{{pos}}}{text}")
    return "\n".join(head + events) + "\n"


def _highlight_lines(
    lines: list[str], words: list[dict[str, Any]], active: int, hl: str, pop: str, *, keyword_only: bool
) -> str:
    """Rebuild the block text with the active word coloured, keeping the original line breaks."""
    tokens = [w["text"] for w in words]
    out_lines, k = [], 0
    for line in lines:
        rendered = []
        for tok in line.split():
            is_active = k == active and (not keyword_only or words[k].get("keyword"))
            esc = _escape(tok)
            rendered.append(f"{{\\c{hl}{pop}}}{esc}{{\\r}}" if is_active else esc)
            if k < len(tokens):
                k += 1
        out_lines.append(" ".join(rendered))
    return "\\N".join(out_lines)


def write_ass(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def to_srt(tl: dict[str, Any], track: dict[str, Any]) -> str:
    rate = rate_of(tl)

    def t(frames: int) -> str:
        ms = round(frames_to_seconds(frames, rate) * 1000)
        return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"

    out = []
    for i, b in enumerate(track["blocks"], 1):
        out.append(f"{i}\n{t(b['at'])} --> {t(b['at'] + b['duration'])}\n" + "\n".join(b["lines"]) + "\n")
    return "\n".join(out)


def to_vtt(tl: dict[str, Any], track: dict[str, Any]) -> str:
    return "WEBVTT\n\n" + re.sub(r"(\d\d:\d\d:\d\d),(\d\d\d)", r"\1.\2", to_srt(tl, track))
