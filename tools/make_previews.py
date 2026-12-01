"""Renders templates/<id>/preview.mp4: each template in 9:16 over a neutral background. Needs `visier install`."""

import subprocess
import sys
import tempfile
from pathlib import Path

from visier import motion
from visier.jsonio import read_json

ROOT = Path(__file__).resolve().parent.parent / "templates"
SAMPLE = {
    "title": "Maria Souza",
    "subtitle": "Editora de vídeo",
    "kicker": "Capítulo 1",
    "text": "Corte no pensamento, não na respiração",
    "to": 1250,
    "suffix": "%",
    "label": "mais retenção",
    "values": "Jan:10, Fev:25, Mar:40, Abr:32",
    "unit": "k",
    "handle": "@visier",
    "quote": "Toda edição começa pelo que você decide deixar de fora.",
    "author": "Visier",
}
project = {"width": 1080, "height": 1920, "fps": "30/1", "platform": "reels"}
only = set(sys.argv[1:])
for d in sorted(ROOT.iterdir()):
    man_path = d / "template.json"
    if not man_path.exists() or (only and d.name not in only):
        continue
    man = read_json(man_path)
    params = {k: SAMPLE[k] for k in man["params"] if k in SAMPLE}
    seconds = max(man["duration"]["min"], min(3.5, man["duration"]["max"]))
    clip = {
        "id": "preview",
        "template": d.name,
        "at": 0,
        "duration": int(seconds * 30),
        "slot": man["slots"][0],
        "params": params,
    }
    with tempfile.TemporaryDirectory() as tmp:
        webm = motion.render_clip(clip, project, Path(tmp), engine="animejs", quality="draft")
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"gradients=s=1080x1920:c0=0x2b3a4a:c1=0x11161d:d={seconds}:speed=0.01,format=yuv420p",
                "-c:v",
                "libvpx-vp9",
                "-i",
                str(webm),
                "-filter_complex",
                "[0][1]overlay=format=auto,scale=360:-2,format=yuv420p",
                "-t",
                str(seconds),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "26",
                "-movflags",
                "+faststart",
                str(d / "preview.mp4"),
            ],
            check=True,
        )
    print("preview", d.name)
