"""Visier Studio: a read-only local web viewer for jobs and the workspace (spec 013, ADR 0011).

Standard library only. Listens on 127.0.0.1, never writes to the workspace, pushes changes with SSE.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .job import list_jobs
from .jsonio import read_json
from .motion import list_templates
from .paths import studio_dir, templates_dir
from .timeline import versions
from .workspace import Workspace, scan_inputs

POLL_S = 1.0
TEXT_EXT = {".srt", ".vtt", ".ass", ".txt", ".md"}


def _safe_json(path: Path) -> Any:
    try:
        return read_json(path)
    except (OSError, json.JSONDecodeError):
        return None


def workspace_signature(ws: Workspace) -> str:
    """Cheap change detector: latest mtime and file count under workspace/ (excluding caches)."""
    latest, count = 0.0, 0
    for root, dirs, files in os.walk(ws.ws):
        dirs[:] = [d for d in dirs if d not in ("cache", "thumbs", "fixed", "previews", "node_modules")]
        for f in files:
            try:
                latest = max(latest, os.stat(os.path.join(root, f)).st_mtime)
                count += 1
            except OSError:
                continue
    return f"{latest:.3f}:{count}"


def job_view(ws: Workspace, job_id: str) -> dict[str, Any]:
    d = ws.jobs / job_id
    data = _safe_json(d / "job.json") or {}
    vs = versions(d)
    tl = _safe_json(d / "timeline" / f"timeline.v{vs[-1]}.json") if vs else None
    tx = {}
    tdir = d / "transcript"
    if tdir.exists():
        for s in sorted(tdir.iterdir()):
            w = _safe_json(s / "words.json")
            if w:
                tx[s.name] = w
    index = _safe_json(d / "media_index.json") or {}
    reviews = sorted((d / "review").glob("*.json")) if (d / "review").exists() else []
    caption_box = None
    if tl:
        try:
            from .timeline import _element_boxes

            p = tl["project"]
            boxes = [
                e for e in _element_boxes(tl, p["width"], p["height"], p.get("platform")) if "caption" in e["what"]
            ]
            if boxes:
                x, y, w, h = boxes[0]["box"]
                caption_box = [x / p["width"], y / p["height"], w / p["width"], h / p["height"]]
        except Exception:  # the viewer must never crash on a half-written timeline
            caption_box = None
    return {
        "captionBox": caption_box,
        "job": data,
        "timelineVersions": vs,
        "timeline": tl,
        "transcripts": tx,
        "sources": {
            k: {kk: v.get(kk) for kk in ("path", "proxy", "working", "probe", "silence", "loudness")}
            for k, v in index.get("sources", {}).items()
        },
        "reviews": {r.name: _safe_json(r) for r in reviews},
        "sheets": [ws.rel(p) for p in sorted((d / "review").glob("*.png"))] if (d / "review").exists() else [],
        "motion": [ws.rel(p) for p in sorted((d / "motion").glob("*.webm"))] if (d / "motion").exists() else [],
        "previews": [ws.rel(p) for p in sorted((d / "review").glob("*.mp4"))] if (d / "review").exists() else [],
    }


def library(ws: Workspace) -> dict[str, Any]:
    outputs = []
    if ws.output.exists():
        for f in sorted(ws.output.rglob("*.mp4")):
            man = _safe_json(f.with_suffix(".manifest.json"))
            outputs.append({"path": ws.rel(f), "manifest": man, "size": f.stat().st_size})
    catalog = _safe_json(ws.state / "assets.json") or {"assets": [], "count": 0, "alerts": 0}
    templates = list_templates()
    for t in templates:
        prev = templates_dir() / t["id"] / "preview.mp4"
        t["preview"] = f"/templates/{t['id']}/preview.mp4" if prev.exists() else None
    return {
        "inputs": [p.to_dict(ws) for p in scan_inputs(ws)],
        "jobs": list_jobs(ws),
        "assets": catalog,
        "templates": templates,
        "outputs": outputs,
    }


def search(ws: Workspace, query: str, limit: int = 200) -> list[dict[str, Any]]:
    """Search transcripts, subtitles and scripts in the whole workspace; results point to a time when known."""
    q = query.strip().lower()
    if len(q) < 2:
        return []
    hits: list[dict[str, Any]] = []
    for jdir in sorted(ws.jobs.iterdir()) if ws.jobs.exists() else []:
        tdir = jdir / "transcript"
        for s in sorted(tdir.iterdir()) if tdir.exists() else []:
            data = _safe_json(s / "words.json")
            for seg in (data or {}).get("segments", []):
                if q in seg["text"].lower():
                    hits.append(
                        {
                            "kind": "transcript",
                            "job": jdir.name,
                            "source": s.name,
                            "segment": seg["id"],
                            "start": seg["start"],
                            "text": seg["text"],
                        }
                    )
    for f in sorted(ws.input.rglob("*")) if ws.input.exists() else []:
        if f.suffix.lower() in TEXT_EXT and f.is_file():
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if q in line.lower():
                    hits.append({"kind": "file", "path": ws.rel(f), "line": n, "text": line.strip()[:300]})
        if len(hits) >= limit:
            break
    return hits[:limit]


class Handler(BaseHTTPRequestHandler):
    ws: Workspace
    server_version = "VisierStudio/1"

    def log_message(self, fmt: str, *args: Any) -> None:  # keep the terminal quiet
        return

    def _json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        size = path.stat().st_size
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix.lower() in TEXT_EXT:
            ctype = "text/plain; charset=utf-8"
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        status = 200
        if rng and (m := re.match(r"bytes=(\d*)-(\d*)", rng)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(1024 * 256, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(chunk)

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        url = urlparse(self.path)
        path = unquote(url.path)
        qs = parse_qs(url.query)
        ws = self.ws
        try:
            if path in ("/", "/index.html"):
                return self._file(studio_dir() / "index.html")
            if path.startswith("/static/"):
                return self._file(self._inside(studio_dir(), path[len("/static/") :]))
            if path == "/api/library":
                return self._json(library(ws))
            if path.startswith("/api/job/"):
                return self._json(job_view(ws, path.split("/", 3)[3]))
            if path == "/api/search":
                return self._json(search(ws, qs.get("q", [""])[0]))
            if path == "/api/events":
                return self._events()
            if path.startswith("/ws/"):
                return self._file(self._inside(ws.ws, path[len("/ws/") :]))
            if path.startswith("/templates/"):
                return self._file(self._inside(templates_dir(), path[len("/templates/") :]))
        except PermissionError:
            return self.send_error(HTTPStatus.FORBIDDEN)
        self.send_error(HTTPStatus.NOT_FOUND)

    def _inside(self, base: Path, rel: str) -> Path:
        target = (base / rel).resolve()
        if base.resolve() not in target.parents and target != base.resolve():
            raise PermissionError(rel)
        return target

    def _events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        last = ""
        try:
            while True:
                sig = workspace_signature(self.ws)
                if sig != last:
                    self.wfile.write(f"event: change\ndata: {json.dumps({'sig': sig})}\n\n".encode())
                    self.wfile.flush()
                    last = sig
                else:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                time.sleep(POLL_S)
        except (BrokenPipeError, ConnectionResetError):
            return


def make_server(ws: Workspace, port: int = 7788) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"ws": ws})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server


def serve(ws: Workspace, port: int = 7788, open_browser: bool = True) -> None:
    server = make_server(ws, port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Visier Studio: {url}  (read-only; Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
