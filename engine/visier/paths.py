"""Locate bundled data (schemas, presets, templates, studio) in a checkout or an installed wheel."""

from __future__ import annotations

from functools import cache
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent


@cache
def data_dir() -> Path:
    """Repository root in a checkout, or the `_data` folder of an installed wheel."""
    installed = _PACKAGE_DIR / "_data"
    if installed.is_dir():
        return installed
    return _PACKAGE_DIR.parent.parent


def schema_path(name: str) -> Path:
    return data_dir() / "schemas" / name


def presets_dir() -> Path:
    return data_dir() / "presets"


def templates_dir() -> Path:
    return data_dir() / "templates"


def motion_dir() -> Path:
    return data_dir() / "motion"


def knowledge_dir() -> Path:
    return data_dir() / "knowledge"


def studio_dir() -> Path:
    return data_dir() / "studio"


def claude_dir() -> Path:
    installed = data_dir() / "claude"
    return installed if installed.is_dir() else data_dir() / ".claude"
