"""The local phase: probe, normalise, proxy, transcribe, silence, loudness, scenes, faces (spec 004).

No tokens and no network. Every step is cached in the job folder and skipped when already done.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import ff
from .errors import VisierError
from .job import Job
from .jsonio import read_json, write_json
from .transcript import (
    Transcriber,
    Transcript,
    from_subtitle,
    read_script,
    script_sentences,
    subtitle_speech_overlap,
    whisper_transcriber,
)
from .workspace import Package, file_hash

SILENCE_DB = -35
SILENCE_MIN_S = 0.30
SCENE_THRESHOLD = 0.30
FACE_SAMPLE_S = 0.5
SUBTITLE_MIN_OVERLAP = 0.60

Progress = Callable[[str, float], None]


def _noop(_stage: str, _pct: float) -> None:
    return None


# Individual analyses ---------------------------------------------------------------------------------


def make_proxy(src: Path, dst: Path, *, short_side: int = 540) -> None:
    """Small H.264 with a keyframe every 0.5 s so the Studio and previews seek instantly."""
    info = ff.probe(src)
    w, h = info.display_size
    scale = f"scale=-2:{short_side}" if w >= h else f"scale={short_side}:-2"
    ff.run_ffmpeg(
        [
            "-i",
            str(src),
            "-vf",
            f"{scale},format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "26",
            "-g",
            "15",
            "-keyint_min",
            "15",
            "-sc_threshold",
            "0",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            "-y",
            str(dst),
        ]
    )


def normalize_cfr(src: Path, dst: Path, fps: str) -> None:
    """Variable frame rate (phones, screen recordings) to constant, keeping audio in sync."""
    ff.run_ffmpeg(
        [
            "-i",
            str(src),
            "-vf",
            f"fps={fps}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-y",
            str(dst),
        ]
    )


def extract_audio(src: Path, dst: Path) -> None:
    ff.run_ffmpeg(["-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-y", str(dst)])


_SIL_START = re.compile(r"silence_start: (-?[\d.]+)")
_SIL_END = re.compile(r"silence_end: ([\d.]+)")


def detect_silence(audio: Path, duration: float, db: int = SILENCE_DB, min_s: float = SILENCE_MIN_S) -> dict[str, Any]:
    proc = ff.run_ffmpeg(["-i", str(audio), "-af", f"silencedetect=noise={db}dB:d={min_s}", "-f", "null", "-"])
    silences: list[tuple[float, float]] = []
    start: float | None = None
    for line in proc.stderr.splitlines():
        if m := _SIL_START.search(line):
            start = max(0.0, float(m.group(1)))
        elif (m := _SIL_END.search(line)) and start is not None:
            silences.append((round(start, 3), round(float(m.group(1)), 3)))
            start = None
    if start is not None:
        silences.append((round(start, 3), round(duration, 3)))
    speech, t = [], 0.0
    for s, e in silences:
        if s > t:
            speech.append((round(t, 3), s))
        t = e
    if t < duration:
        speech.append((round(t, 3), round(duration, 3)))
    return {"thresholdDb": db, "minSilence": min_s, "silences": silences, "speech": speech}


_EBU = {
    "integrated": re.compile(r"^\s*I:\s+(-?[\d.]+) LUFS", re.M),
    "range": re.compile(r"^\s*LRA:\s+(-?[\d.]+) LU", re.M),
    "truePeak": re.compile(r"^\s*Peak:\s+(-?[\d.]+|-inf) dBFS", re.M),
}


def measure_loudness(src: Path) -> dict[str, float | None]:
    proc = ff.run_ffmpeg(["-i", str(src), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    summary = proc.stderr[proc.stderr.rfind("Summary:") :]
    out: dict[str, float | None] = {}
    for key, rx in _EBU.items():
        m = rx.search(summary)
        out[key] = None if not m or m.group(1) == "-inf" else float(m.group(1))
    return out


def detect_scenes(src: Path, threshold: float = SCENE_THRESHOLD) -> list[float]:
    proc = ff.run_ffmpeg(["-i", str(src), "-an", "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [round(float(m.group(1)), 3) for m in re.finditer(r"pts_time:([\d.]+)", proc.stderr)]


def detect_faces(proxy: Path, every: float = FACE_SAMPLE_S) -> dict[str, Any]:
    """Largest face per sample, normalised 0..1. Uses OpenCV's bundled Haar cascade when available."""
    try:
        import cv2
    except ImportError:
        return {"available": False, "reason": "opencv not installed", "samples": []}
    if not hasattr(cv2, "CascadeClassifier"):
        return {
            "available": False,
            "reason": "this OpenCV build has no Haar cascades (OpenCV 5); install opencv-python-headless<5",
            "samples": [],
        }
    haar_dir = str(getattr(getattr(cv2, "data"), "haarcascades"))  # noqa: B009
    cascade_path = Path(haar_dir) / "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(str(cascade_path))
    cap = cv2.VideoCapture(str(proxy))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(fps * every))
    samples, idx = [], 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if ok:
                h, w = frame.shape[:2]
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = detector.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(w // 20, w // 20))
                t = round(idx / fps, 3)
                if len(faces):
                    x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
                    samples.append(
                        {"t": t, "box": [round(x / w, 4), round(y / h, 4), round(fw / w, 4), round(fh / h, 4)]}
                    )
                else:
                    samples.append({"t": t, "box": None})
        idx += 1
    cap.release()
    found = sum(1 for s in samples if s["box"])
    return {"available": True, "every": every, "samples": samples, "coverage": round(found / max(1, len(samples)), 3)}


def contact_sheet(
    src: Path, dst: Path, start: float, end: float, *, cols: int = 4, rows: int = 3, width: int = 1568
) -> Path:
    """A grid of evenly spaced frames, sized to cost ~1.8k tokens as one image (ADR 0007)."""
    n = cols * rows
    span = max(end - start, 0.1)
    fps = n / span
    tile_w = width // cols
    ff.run_ffmpeg(
        [
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{span:.3f}",
            "-i",
            str(src),
            "-vf",
            f"fps={fps:.5f},scale={tile_w}:-2,tile={cols}x{rows}:padding=4:color=black",
            "-frames:v",
            "1",
            "-update",
            "1",
            "-y",
            str(dst),
        ]
    )
    return dst


# The whole phase -------------------------------------------------------------------------------------


def ingest(
    job: Job,
    pkg: Package,
    *,
    transcriber: Transcriber | None = None,
    language: str = "auto",
    model: str = "small",
    faces: bool = True,
    progress: Progress = _noop,
) -> dict[str, Any]:
    if not pkg.videos:
        return _ingest_script_only(job, pkg)
    transcriber = transcriber or whisper_transcriber
    index_path = job.path("media_index.json")
    index: dict[str, Any] = read_json(index_path) if index_path.exists() else {"sources": {}}
    cache = job.path("cache")
    cache.mkdir(exist_ok=True)

    for n, video in enumerate(pkg.videos, 1):
        sid = f"s{n}"
        entry = index["sources"].get(sid, {})
        digest = file_hash(video)
        if entry.get("hash") != digest:
            entry = {"hash": digest}
        entry["path"] = job.ws.rel(video)
        base = f"{sid}"

        if "probe" not in entry:
            progress(f"{sid}:probe", 0.02)
            info = ff.probe(video)
            if not info.video:
                raise VisierError("no_video_stream", f"{video.name} has no video stream.", "Check the file.")
            entry["probe"] = info.to_dict()
        probe = entry["probe"]
        working = video
        if probe["video"]["vfr"]:
            cfr = cache / f"{base}.cfr.mp4"
            if not cfr.exists():
                progress(f"{sid}:normalize", 0.05)
                normalize_cfr(video, cfr, probe["video"]["fps"] or "30/1")
            entry["working"] = job.ws.rel(cfr)
            working = cfr
        else:
            entry["working"] = entry["path"]

        proxy = cache / f"{base}.proxy.mp4"
        if not proxy.exists():
            progress(f"{sid}:proxy", 0.10)
            make_proxy(working, proxy)
        entry["proxy"] = job.ws.rel(proxy)

        audio = cache / f"{base}.16k.wav"
        if probe["audio"] and not audio.exists():
            progress(f"{sid}:audio", 0.20)
            extract_audio(working, audio)

        if probe["audio"] and "silence" not in entry:
            progress(f"{sid}:silence", 0.30)
            entry["silence"] = detect_silence(audio, probe["duration"])
        if probe["audio"] and "loudness" not in entry:
            progress(f"{sid}:loudness", 0.35)
            entry["loudness"] = measure_loudness(working)
        if "scenes" not in entry:
            progress(f"{sid}:scenes", 0.40)
            entry["scenes"] = detect_scenes(proxy)
        if faces and "faces" not in entry:
            progress(f"{sid}:faces", 0.50)
            entry["faces"] = detect_faces(proxy)
        index["sources"][sid] = entry
        write_json(index_path, index)  # checkpoint after each analysis block

        tx_dir = job.path("transcript", sid)
        if probe["audio"] and not (tx_dir / "words.json").exists():
            tx = _transcript_for(job, pkg, n, audio, entry, transcriber, language, model, progress)
            tx.save(tx_dir)
            entry["transcript"] = {"source": tx.source, "segments": len(tx.segments), "language": tx.language}
            write_json(index_path, index)

    if pkg.scripts:
        _save_script(job, pkg.scripts[0])
    progress("done", 1.0)
    job.set_stage("ingest", "done")
    return index


def _transcript_for(
    job: Job,
    pkg: Package,
    n: int,
    audio: Path,
    entry: dict[str, Any],
    transcriber: Transcriber,
    language: str,
    model: str,
    progress: Progress,
) -> Transcript:
    if pkg.subtitles and n == 1:
        progress("s1:subtitle", 0.60)
        tx = from_subtitle(pkg.subtitles[0], language)
        overlap = subtitle_speech_overlap(tx, [tuple(s) for s in entry.get("silence", {}).get("speech", [])])
        entry["subtitleOverlap"] = round(overlap, 3)
        if overlap >= SUBTITLE_MIN_OVERLAP:
            return tx
        entry["subtitleRejected"] = "subtitle does not match the speech in the audio; transcribing instead"
    progress(f"s{n}:transcribe", 0.60)
    return transcriber(audio, language, model)


def _save_script(job: Job, path: Path) -> None:
    text = read_script(path)
    write_json(
        job.path("script_source.json"),
        {"path": job.ws.rel(path), "sentences": script_sentences(text)},
    )


def _ingest_script_only(job: Job, pkg: Package) -> dict[str, Any]:
    _save_script(job, pkg.scripts[0])
    job.set_stage("ingest", "done", mode="preproduction")
    return {"sources": {}, "mode": "preproduction"}
