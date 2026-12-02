"""visier.config.json: user settings with safe defaults (spec 014)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from .errors import ValidationFailed
from .jsonio import read_json

CONFIG_NAME = "visier.config.json"

DEFAULTS: dict[str, Any] = {
    "gates": {
        "green": {"maxInputMinutes": 15, "maxTokens": 100_000},
        "yellow": {"maxInputMinutes": 120, "maxTokens": 400_000},
        "pauseWhenOverEstimate": 0.30,
    },
    "hardwareProfile": "auto",
    "platform": "reels",
    "animationEngine": "auto",
    "humanGates": {"afterDirection": False, "afterScript": False, "afterPreview": True},
    "maxReviewRounds": 2,
    "transcription": {"model": "auto", "language": "auto"},
    "pricing": None,
    "integrations": {"pexels": False, "pixabay": False},
}


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG_NAME
    if not path.exists():
        return copy.deepcopy(DEFAULTS)
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValidationFailed("config_invalid", f"{CONFIG_NAME} must be a JSON object.", "Fix the file.")
    unknown = set(data) - set(DEFAULTS)
    if unknown:
        raise ValidationFailed(
            "config_invalid",
            f"Unknown keys in {CONFIG_NAME}: {', '.join(sorted(unknown))}.",
            "Remove or rename them; see docs/specs/014-cli-instalacao-e-comandos.md.",
        )
    merged = _merge(DEFAULTS, data)
    if merged["hardwareProfile"] not in ("auto", "leve", "padrao", "completo"):
        raise ValidationFailed(
            "config_invalid",
            f"hardwareProfile must be auto, leve, padrao or completo, not {merged['hardwareProfile']!r}.",
            f"Fix hardwareProfile in {CONFIG_NAME}.",
        )
    green, yellow = merged["gates"]["green"], merged["gates"]["yellow"]
    if green["maxInputMinutes"] > yellow["maxInputMinutes"] or green["maxTokens"] > yellow["maxTokens"]:
        raise ValidationFailed(
            "config_invalid", "Green gate limits must not exceed yellow gate limits.", "Lower the green limits."
        )
    return merged
