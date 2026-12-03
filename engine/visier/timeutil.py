"""Exact frame-rate arithmetic. Every time in a timeline is an integer number of frames at project.fps."""

from __future__ import annotations

from fractions import Fraction

COMMON_RATES = {
    "23.976": "24000/1001",
    "29.97": "30000/1001",
    "59.94": "60000/1001",
}


def parse_rate(rate: str | int | float | Fraction) -> Fraction:
    """Parse '30/1', '30000/1001', '29.97' or 30 into an exact Fraction."""
    if isinstance(rate, Fraction):
        value = rate
    elif isinstance(rate, int):
        value = Fraction(rate)
    elif isinstance(rate, float):
        known = COMMON_RATES.get(f"{rate:g}")
        value = Fraction(known) if known else Fraction(rate).limit_denominator(1001)
    else:
        text = rate.strip()
        text = COMMON_RATES.get(text, text)
        value = Fraction(text)
    if value <= 0:
        raise ValueError(f"frame rate must be positive: {rate!r}")
    return value


def rate_str(rate: Fraction) -> str:
    return f"{rate.numerator}/{rate.denominator}"


def seconds_to_frames(seconds: float, rate: Fraction, *, mode: str = "round") -> int:
    exact = Fraction(seconds).limit_denominator(1_000_000) * rate
    if mode == "floor":
        return int(exact.__floor__())
    if mode == "ceil":
        return int(exact.__ceil__())
    return round(exact)


def frames_to_seconds(frames: int, rate: Fraction) -> float:
    return float(Fraction(frames) / rate)


def timecode(seconds: float) -> str:
    """HH:MM:SS for compact transcripts and reports."""
    total = int(seconds)
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def player_time(seconds: float) -> str:
    """Time as a player shows it: 0:07, 1:32, 1:02:03. For people and agents; never frames or decimals."""
    total = int(seconds + 1e-6)
    h, m, s = total // 3600, total % 3600 // 60, total % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_player_time(text: str) -> float:
    """0:07, 1:32, 1:02:03 or plain seconds (7, 7.5) -> seconds."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(p.strip() for p in parts):
        raise ValueError(f"not a time: {text!r}")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def timecode_ms(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3_600_000:02d}:{ms % 3_600_000 // 60_000:02d}:{ms % 60_000 // 1000:02d}.{ms % 1000:03d}"
