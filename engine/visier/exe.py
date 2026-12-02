"""Run external tools by their resolved path. The only place that spawns processes besides tests and tools/.

On Windows `subprocess.run(["npm", ...])` raises FileNotFoundError: CreateProcess only appends `.exe`, so it never
finds `npm.cmd` or `npx.cmd`. `shutil.which` honours PATHEXT, so every tool is resolved with it first and run by the
path it returns. Output is decoded as UTF-8 with replacement, never with the console's code page (cp1252 on Windows).
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from typing import Any

from .errors import MissingTool, VisierError


def resolve_exe(name: str) -> str | None:
    """Full path of an executable (`npm` -> `C:\\...\\npm.CMD` on Windows), or None when it is not on PATH."""
    return shutil.which(name)


def require_exe(name: str, fix: str = "") -> str:
    path = resolve_exe(name)
    if not path:
        fix = fix or f"Install {name} and put it on PATH."
        raise MissingTool("missing_tool", f"{name} was not found on PATH.", fix)
    return path


def run_exe(cmd: Sequence[str], *, fix: str = "", **kwargs: Any) -> subprocess.CompletedProcess[str]:
    """`subprocess.run` for an external tool: resolved path, captured text output, errors a person can read.

    Raises MissingTool when the tool is not on PATH, and VisierError (code tool_timeout or tool_failed_to_start,
    with the command in details) for a timeout or an OS error. A non-zero exit code is returned, not raised."""
    path = require_exe(cmd[0], fix)
    shown = " ".join(cmd)
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("encoding", "utf-8")
    kwargs.setdefault("errors", "replace")
    try:
        return subprocess.run([path, *cmd[1:]], **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise VisierError(
            "tool_timeout",
            f"`{shown}` did not finish within {exc.timeout:g} s.",
            "Run it by hand to see where it stops, then try again.",
            {"command": shown},
        ) from exc
    except OSError as exc:
        raise VisierError(
            "tool_failed_to_start",
            f"Could not run `{shown}`: {exc}",
            "Check that the tool is installed, runnable and on PATH.",
            {"command": shown},
        ) from exc
