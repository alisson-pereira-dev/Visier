"""The command line entry points and how `visier` talks about the files in workspace/input/ (spec 001, 014)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from visier import exe
from visier.cli import main
from visier.errors import VisierError
from visier.workspace import Workspace, find_package


def test_python_dash_m_visier_runs_the_cli():
    proc = exe.run_exe([sys.executable, "-m", "visier", "--version"], timeout=60)
    assert proc.returncode == 0 and proc.stdout.startswith("visier ")


# find_package ----------------------------------------------------------------------------------------------------


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


@pytest.fixture()
def ws(tmp_path: Path) -> Workspace:
    w = Workspace(tmp_path)
    w.ensure()
    return w


def test_the_input_folder_stands_for_the_only_package(ws: Workspace, monkeypatch: pytest.MonkeyPatch):
    touch(ws.input / "aula.mp4")
    touch(ws.input / "aula.srt")
    assert find_package(ws, "workspace/input").name == "aula", "relative to the project folder"
    assert find_package(ws, str(ws.input)).name == "aula", "absolute"
    monkeypatch.chdir(ws.root)
    assert find_package(ws, "workspace/input").name == "aula", "relative to where the command runs"


def test_the_input_folder_with_several_packages_asks_which_one(ws: Workspace):
    touch(ws.input / "aula1.mp4")
    touch(ws.input / "aula2.mp4")
    with pytest.raises(VisierError) as err:
        find_package(ws, "workspace/input")
    assert err.value.code == "input_ambiguous"
    assert "aula1, aula2" in err.value.message and "`aula1`" in err.value.fix and "visier status" in err.value.fix
    assert err.value.details["packages"] == ["aula1", "aula2"]


def test_a_package_folder_and_its_files_find_the_package(ws: Workspace):
    touch(ws.input / "curso" / "parte1.mp4")
    touch(ws.input / "curso" / "parte2.mp4")
    touch(ws.input / "solto.mp4")
    assert find_package(ws, "workspace/input/curso").name == "curso"
    assert find_package(ws, "curso").name == "curso"
    assert find_package(ws, str(ws.input / "curso" / "parte2.mp4")).name == "curso"
    assert find_package(ws, "solto.mp4").name == "solto"


def test_input_not_found_points_to_visier_status_and_lists_the_packages(ws: Workspace, capsys):
    touch(ws.input / "aula.mp4")
    touch(ws.input / "curso" / "parte1.mp4")
    assert main(["--json", "--root", str(ws.root), "estimate", "naoexiste"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "input_not_found"
    assert "`visier status`" in error["fix"] and "--inputs" not in error["fix"]
    assert "aula" in error["fix"] and "curso" in error["fix"]
    assert error["details"]["packages"] == ["aula", "curso"]


def test_input_not_found_with_an_empty_input_folder_says_where_to_put_the_files(ws: Workspace):
    with pytest.raises(VisierError) as err:
        find_package(ws, "workspace/input")
    assert err.value.code == "input_not_found"
    assert "workspace/input/" in err.value.fix and "visier status" in err.value.fix


# visier status: loose videos ----------------------------------------------------------------------------------------


def test_status_suggests_a_subfolder_when_several_videos_are_loose(ws: Workspace, capsys):
    touch(ws.input / "a.mp4")
    touch(ws.input / "b.mp4")
    touch(ws.input / "b.srt")
    capsys.readouterr()
    assert main(["--root", str(ws.root), "status"]) == 0
    out = capsys.readouterr().out
    assert "Tip: 2 videos are loose in workspace/input/ (a.mp4, b.mp4)" in out
    assert "each one is its own package" in out and "workspace/input/my-project/" in out

    assert main(["--json", "--root", str(ws.root), "status"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["hints"]) == 1 and "subfolder" in data["hints"][0]
    assert [p["name"] for p in data["inputs"]] == ["a", "b"]


def test_status_has_no_tip_for_one_loose_video_or_for_a_subfolder(ws: Workspace, capsys):
    touch(ws.input / "a.mp4")
    touch(ws.input / "curso" / "parte1.mp4")
    touch(ws.input / "curso" / "parte2.mp4")
    capsys.readouterr()
    assert main(["--json", "--root", str(ws.root), "status"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["hints"] == []
    assert sorted(p["name"] for p in data["inputs"]) == ["a", "curso"]


def test_the_tip_names_at_most_five_videos(ws: Workspace):
    from visier.workspace import input_hints

    for n in range(8):
        touch(ws.input / f"v{n}.mp4")
    (hint,) = input_hints(ws)
    assert hint.startswith("8 videos are loose") and "v4.mp4, ..." in hint and "v5.mp4" not in hint


def test_the_quick_guide_explains_loose_videos_and_subfolders():
    guide = (Path(__file__).resolve().parents[1] / "docs" / "pt-BR" / "guia-rapido.md").read_text(encoding="utf-8")
    assert "workspace/input/meu-curso/" in guide and "Tip:" in guide and "visier status" in guide
