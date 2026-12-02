"""Shared fixtures. Media is generated with FFmpeg's lavfi sources, so tests need no binary files."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from visier import exe
from visier.workspace import Workspace

# Speech-like audio: tone bursts separated by silences (start, end) in seconds.
SPEECH = [(0.3, 2.0), (3.0, 5.0), (6.5, 9.0)]
DURATION = 10.0


def _ffmpeg(*args: str) -> None:
    exe.run_exe(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


@pytest.fixture(scope="session")
def media_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("media")
    vol = "+".join(f"between(t,{s},{e})" for s, e in SPEECH)
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=s=1920x1080:r=30:d={DURATION}",
        "-f",
        "lavfi",
        "-i",
        f"sine=f=220:sample_rate=48000:d={DURATION}",
        "-filter_complex",
        f"[1:a]volume='if({vol},0.5,0)':eval=frame[a]",
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-c:a",
        "aac",
        "-shortest",
        str(d / "talk.mp4"),
    )
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc=s=1280x720:r=30:d=4",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        str(d / "broll.mp4"),
    )
    _ffmpeg("-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=12", "-c:a", "pcm_s16le", str(d / "music.wav"))
    return d


def fake_transcript() -> dict:
    words_by_burst = [
        ["Olá", "pessoal", "tudo", "bem?"],
        ["Hoje", "eu", "vou", "mostrar", "o", "Visier."],
        ["É", "um", "editor", "de", "vídeo", "aberto."],
    ]
    segments = []
    for i, ((s, e), words) in enumerate(zip(SPEECH, words_by_burst, strict=True), 1):
        step = (e - s) / len(words)
        ws = [
            {
                "id": f"s{i:04d}w{j + 1:03d}",
                "text": w,
                "start": round(s + j * step, 3),
                "end": round(s + (j + 1) * step - 0.02, 3),
                "prob": 0.95,
            }
            for j, w in enumerate(words)
        ]
        segments.append({"id": f"s{i:04d}", "start": s, "end": e, "text": " ".join(words), "words": ws})
    return {"language": "pt", "source": "fake", "approximateWords": False, "segments": segments}


@pytest.fixture()
def workspace(tmp_path: Path, media_dir: Path) -> Workspace:
    ws = Workspace(tmp_path)
    ws.ensure()
    shutil.copy(media_dir / "talk.mp4", ws.input / "aula.mp4")
    (tmp_path / "fake_transcript.json").write_text(json.dumps(fake_transcript()), encoding="utf-8")
    return ws


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIER_HOME", str(tmp_path / ".visier-home"))
