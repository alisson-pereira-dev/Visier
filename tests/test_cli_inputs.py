"""The command line entry points and how `visier` talks about the files in workspace/input/ (spec 001, 014)."""

from __future__ import annotations

import sys

from visier import exe


def test_python_dash_m_visier_runs_the_cli():
    proc = exe.run_exe([sys.executable, "-m", "visier", "--version"], timeout=60)
    assert proc.returncode == 0 and proc.stdout.startswith("visier ")
