"""End-to-end through the CLI on generated media. Slow: renders real video with FFmpeg."""

from __future__ import annotations

import json
import shutil
import threading
import urllib.request
from pathlib import Path

import pytest

from visier import ff
from visier.cli import main
from visier.jsonio import read_json
from visier.studio import make_server
from visier.workspace import Workspace

from .conftest import SPEECH

pytestmark = pytest.mark.slow


def run(ws: Workspace, *args: str, capsys) -> dict:
    code = main(["--json", "--root", str(ws.root), *args])
    out = capsys.readouterr().out
    data = json.loads(out) if out.strip() else {}
    # Plain text with real line breaks, so FFmpeg's stderr stays readable in CI logs.
    assert code == 0, json.dumps(data, indent=2).replace("\\n", "\n")[-3000:]
    return data


@pytest.fixture()
def fake_tx(workspace: Workspace, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIER_FAKE_TRANSCRIPT", str(workspace.root / "fake_transcript.json"))


def test_full_flow_preview_final_qa_and_studio(workspace: Workspace, media_dir: Path, fake_tx, capsys):
    ws = workspace
    est = run(ws, "estimate", "aula", capsys=capsys)
    assert est["gate"] == "green" and est["inputMinutes"] == pytest.approx(10 / 60, abs=0.05)
    job = est["job"]

    ing = run(ws, "ingest", "aula", "--no-faces", capsys=capsys)
    src = ing["sources"]["s1"]
    assert src["speechRanges"] == len(SPEECH)
    index = read_json(ws.jobs / job / "media_index.json")
    speech = index["sources"]["s1"]["silence"]["speech"]
    for (s, e), (es_, ee) in zip(speech, SPEECH, strict=True):
        assert abs(s - es_) < 0.15 and abs(e - ee) < 0.15
    assert (
        (ws.jobs / job / "transcript" / "s1" / "compact.txt").read_text(encoding="utf-8").startswith("[s0001 00:00:00]")
    )

    draft = run(ws, "timeline", "draft", job, "--rhythm", "padrao", capsys=capsys)
    assert draft["clips"] == 3
    assert 6.0 < draft["kept"] < 8.5  # speech is 6.2 s, plus padding

    cap = run(ws, "captions", job, "--preset", "karaoke", capsys=capsys)
    assert cap["blocks"] >= 2

    # Add music from assets with a licence, ducked under speech, then save as a new version.
    shutil.copy(media_dir / "music.wav", ws.assets / "musica" / "trilha.wav")
    (ws.assets / "musica" / "licenses.json").write_text(json.dumps({"trilha.wav": "CC0"}), encoding="utf-8")
    tl = read_json(ws.jobs / job / "timeline" / f"timeline.v{cap['version']}.json")
    total = max(c["at"] + c["out"] - c["in"] for c in tl["tracks"][0]["clips"])
    tl["sources"]["m1"] = {"path": "assets/musica/trilha.wav", "kind": "audio", "license": "CC0"}
    tl["tracks"].append(
        {
            "id": "bed",
            "kind": "music",
            "duckUnderSpeech": True,
            "clips": [{"id": "mus1", "source": "m1", "in": 0, "out": total, "at": 0, "volume": 0.3, "fadeOut": 15}],
        }
    )
    tl["tracks"][0]["clips"][1]["camera"] = [{"at": 0, "zoom": 1.0}, {"at": 15, "zoom": 1.3, "ease": "ease-out"}]
    f = ws.root / "edit.json"
    f.write_text(json.dumps(tl), encoding="utf-8")
    saved = run(ws, "timeline", "save", job, "--file", str(f), capsys=capsys)

    prev = run(ws, "render", job, capsys=capsys)
    pinfo = ff.probe(ws.ws / prev["file"])
    assert pinfo.display_size == (540, 960)

    final = run(ws, "render", job, "--final", capsys=capsys)
    out = ws.ws / final["file"]
    info = ff.probe(out)
    assert info.display_size == (1080, 1920)
    assert abs(info.duration - total / 30) < 0.1
    assert out.with_suffix(".srt").exists() and out.with_suffix(".manifest.json").exists()
    assert final["manifest"]["timelineVersion"] == saved["version"]

    qa = run(ws, "qa", job, "--final", capsys=capsys)
    failing = [i for i in qa["items"] if not i["ok"] and i["severity"] == "error"]
    assert qa["passed"], failing
    loud = next(i for i in qa["items"] if i["check"] == "loudness")
    assert loud["ok"], loud

    # Studio: library, job view and a ranged video request, all read-only.
    server = make_server(ws, port=0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        lib = json.loads(urllib.request.urlopen(base + "/api/library").read())
        assert lib["jobs"][0]["id"] == job and lib["outputs"]
        view = json.loads(urllib.request.urlopen(base + f"/api/job/{job}").read())
        assert view["timeline"]["meta"]["version"] == saved["version"]
        req = urllib.request.Request(base + "/ws/" + final["file"], headers={"Range": "bytes=0-99"})
        resp = urllib.request.urlopen(req)
        assert resp.status == 206 and len(resp.read()) == 100
        hits = json.loads(urllib.request.urlopen(base + "/api/search?q=visier").read())
        assert hits and hits[0]["kind"] == "transcript"
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "/ws/../../etc/passwd")
    finally:
        server.shutdown()

    status = run(ws, "status", job, capsys=capsys)
    assert status["stages"]["final"]["status"] == "done"


def test_subtitle_in_sync_replaces_transcription(workspace: Workspace, capsys, monkeypatch):
    ws = workspace
    srt = "\n".join(
        f"{i}\n00:00:{s:06.3f} --> 00:00:{e:06.3f}\nfrase {i}\n".replace(".", ",") for i, (s, e) in enumerate(SPEECH, 1)
    )
    (ws.input / "aula.srt").write_text(srt, encoding="utf-8")
    monkeypatch.setenv("VISIER_FAKE_TRANSCRIPT", "/nonexistent")  # would fail if transcription ran
    est = run(ws, "estimate", "aula", capsys=capsys)
    assert est["transcriptionSkipped"]
    run(ws, "ingest", "aula", "--no-faces", capsys=capsys)
    idx = read_json(ws.jobs / est["job"] / "media_index.json")["sources"]["s1"]
    assert idx["transcript"]["source"] == "subtitle:aula.srt"
    assert idx["subtitleOverlap"] > 0.6


def test_out_of_sync_subtitle_falls_back_to_transcription(workspace: Workspace, fake_tx, capsys):
    ws = workspace
    (ws.input / "aula.srt").write_text(
        "1\n00:00:02,100 --> 00:00:02,900\nfora\n\n2\n00:00:05,200 --> 00:00:06,400\nde sync\n", encoding="utf-8"
    )
    est = run(ws, "estimate", "aula", capsys=capsys)
    run(ws, "ingest", "aula", "--no-faces", capsys=capsys)
    idx = read_json(ws.jobs / est["job"] / "media_index.json")["sources"]["s1"]
    assert idx["transcript"]["source"] == "fake"
    assert "subtitleRejected" in idx


def test_red_gate_blocks_ingest_until_approved(workspace: Workspace, fake_tx, capsys):
    ws = workspace
    (ws.root / "visier.config.json").write_text(
        json.dumps(
            {
                "gates": {
                    "green": {"maxInputMinutes": 0.01, "maxTokens": 100},
                    "yellow": {"maxInputMinutes": 0.05, "maxTokens": 200},
                }
            }
        ),
        encoding="utf-8",
    )
    est = run(ws, "estimate", "aula", capsys=capsys)
    assert est["gate"] == "red" and est["alternatives"]
    code = main(["--json", "--root", str(ws.root), "ingest", "aula"])
    err = json.loads(capsys.readouterr().out)
    assert code == 2 and err["error"]["code"] == "not_approved"
    run(ws, "approve", est["job"], "--option", "local-only", capsys=capsys)
    run(ws, "ingest", "aula", "--no-faces", capsys=capsys)


def test_assets_scan_alerts(workspace: Workspace, media_dir: Path, capsys):
    from PIL import Image

    ws = workspace
    Image.new("RGB", (400, 300), "red").save(ws.assets / "imagens" / "pequena.png")
    Image.new("RGBA", (2400, 2400), (0, 0, 255, 255)).save(ws.assets / "marca" / "logos" / "logo.png")
    shutil.copy(media_dir / "broll.mp4", ws.assets / "overlays" / "brilho.mp4")
    cat = run(ws, "assets", "scan", capsys=capsys)
    codes = {a["path"].split("/")[-1]: {x["code"] for x in a["alerts"]} for a in cat["assets"]}
    assert "low-resolution" in codes["pequena.png"]
    assert "fake-transparency" in codes["logo.png"]
    assert "overlay-no-alpha" in codes["brilho.mp4"]
    assert all("no-license" in c for c in codes.values())
    assert not any((ws.assets / "imagens").glob("*.json")), "scan must not write into assets/"


def test_face_tracking_reframe_renders(workspace: Workspace, fake_tx, capsys):
    """Synthetic face samples drive a moving crop; the render must succeed and keep the output size."""
    ws = workspace
    est = run(ws, "estimate", "aula", capsys=capsys)
    run(ws, "ingest", "aula", "--no-faces", capsys=capsys)
    idx_path = ws.jobs / est["job"] / "media_index.json"
    idx = read_json(idx_path)
    idx["sources"]["s1"]["faces"] = {
        "available": True,
        "every": 0.5,
        "samples": [{"t": t / 2, "box": [0.1 + 0.05 * (t % 8), 0.3, 0.15, 0.25]} for t in range(20)],
    }
    from visier.jsonio import write_json

    write_json(idx_path, idx)
    run(ws, "timeline", "draft", est["job"], capsys=capsys)
    out = run(ws, "render", est["job"], capsys=capsys)
    assert ff.probe(ws.ws / out["file"]).display_size == (540, 960)
