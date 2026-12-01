"""Motion layers through HyperFrames, composited over the edit. Needs Node 22+, Chrome and `visier install`."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from visier import ff
from visier.cli import main
from visier.jsonio import read_json
from visier.paths import motion_dir
from visier.workspace import Workspace

pytestmark = [
    pytest.mark.slow,
    pytest.mark.hyperframes,
    pytest.mark.skipif(
        not (motion_dir() / "node_modules" / ".bin" / "hyperframes").exists(),
        reason="motion runtime not installed (run `visier install`)",
    ),
]


def _frame(video: Path, t: float, out: Path):
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1", str(out)], check=True
    )
    from PIL import Image

    with Image.open(out) as im:
        return im.convert("L").copy()


@pytest.mark.parametrize("engine", ["animejs", "gsap"])
def test_lower_third_is_composited_in_the_render(workspace: Workspace, monkeypatch, capsys, engine: str):
    ws = workspace
    monkeypatch.setenv("VISIER_FAKE_TRANSCRIPT", str(ws.root / "fake_transcript.json"))

    def run(*args: str) -> dict:
        assert main(["--json", "--root", str(ws.root), *args]) == 0
        return json.loads(capsys.readouterr().out)

    job = run("estimate", "aula")["job"]
    run("ingest", "aula", "--no-faces")
    draft = run("timeline", "draft", job)
    tl = read_json(ws.jobs / job / "timeline" / f"timeline.v{draft['version']}.json")
    tl["project"]["animationEngine"] = engine
    tl["tracks"].append(
        {
            "id": "gfx",
            "kind": "motion",
            "z": 20,
            "clips": [
                {
                    "id": "lt1",
                    "template": "lower-third-slide",
                    "at": 15,
                    "duration": 75,
                    "slot": "lower-third-left",
                    "params": {"title": "Maria Souza", "subtitle": "Editora de vídeo"},
                }
            ],
        }
    )
    f = ws.root / "tl.json"
    f.write_text(json.dumps(tl), encoding="utf-8")
    without = ws.ws / run("render", job)["file"]  # v1: no motion
    run("timeline", "save", job, "--file", str(f))
    video = ws.ws / run("render", job)["file"]  # v2: with the lower third
    webm = list((ws.jobs / job / "motion").glob("lt1.*.webm"))
    assert webm and ff.probe(webm[0]).video.has_alpha
    from PIL import ImageChops, ImageStat

    a = _frame(without, 1.6, ws.root / "a.png")
    b = _frame(video, 1.6, ws.root / "b.png")
    diff = ImageStat.Stat(ImageChops.difference(a, b)).mean[0]
    assert diff > 0.3, "the lower third must change the picture where it is composited"
    early = ImageStat.Stat(
        ImageChops.difference(_frame(without, 0.2, ws.root / "c.png"), _frame(video, 0.2, ws.root / "d.png"))
    ).mean[0]
    assert early < diff / 5, (early, diff)
