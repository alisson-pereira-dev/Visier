"""Time, token and disk estimates and the green/yellow/red gates (spec 002, ADR 0008).

Every coefficient here is a starting point. `calibrate()` adjusts them from ~/.visier/history.jsonl.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import ff
from .machine import load_machine, resolve_profile
from .workspace import Package, Workspace

# Tokens -----------------------------------------------------------------------------------------
FIXED_TOKENS = (20_000, 40_000)  # instructions + skills loaded across the team
SPEECH_TOKENS_PER_MIN = (200, 300)  # compact transcript, Portuguese, continuous speech
IMAGE_TOKENS = 1_850  # one 1568x882 contact sheet on Claude: width*height/750
PER_OUTPUT_TOKENS = (8_000, 18_000)  # direction/script/timeline/review work per delivered video
REVIEW_ROUNDS = 2
LONG_VIDEO_MIN = 30  # above this, map-reduce: cheap model reads everything, others read candidates

# Disk -------------------------------------------------------------------------------------------
PROXY_MB_PER_MIN = 12.0  # 540p H.264 ultrafast, short GOP
WAV16K_MB_PER_MIN = 1.92
OUTPUT_MB_PER_MIN = 60.0  # 1080p final at CRF 20


@dataclass
class Rates:
    decode: float = 20.0
    proxy: float = 6.0
    encode: float = 1.5
    transcribe: float = 1.5
    motion_frames_per_s: float = 7.0

    @classmethod
    def from_machine(cls) -> Rates:
        m = load_machine() or {}
        b = m.get("benchmark", {})
        r = cls()
        r.decode = b.get("decodeRealtime", r.decode)
        r.proxy = b.get("proxyRealtime", r.proxy)
        r.encode = b.get("x264VeryfastRealtime1080p", r.encode)
        r.transcribe = b.get("transcribeRealtimeGuess", r.transcribe)
        calib = _calibration()
        r.transcribe *= calib.get("transcribe", 1.0)
        return r


def _history_file() -> Path:
    return Path(os.environ.get("VISIER_HOME", Path.home() / ".visier")) / "history.jsonl"


def _calibration() -> dict[str, float]:
    """Median ratio actual/estimated per quantity over the last 20 jobs; 1.0 without history."""
    f = _history_file()
    if not f.exists():
        return {}
    rows = [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()][-20:]
    out: dict[str, float] = {}
    for key in ("tokens", "transcribe"):
        ratios = sorted(r[key]["actual"] / r[key]["estimated"] for r in rows if r.get(key, {}).get("estimated"))
        if ratios:
            out[key] = ratios[len(ratios) // 2]
    return out


def record_history(entry: dict[str, Any]) -> None:
    f = _history_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def _fmt_minutes(lo: float, hi: float) -> str:
    def one(m: float) -> str:
        return f"{m:.0f} min" if m < 90 else f"{m / 60:.1f} h"

    return f"{one(lo)} a {one(hi)}"


def estimate_package(
    ws: Workspace,
    pkg: Package,
    *,
    outputs: int = 1,
    output_seconds: float = 60.0,
    motion_seconds: float = 8.0,
    config: dict[str, Any],
    has_transcript: bool = False,
) -> dict[str, Any]:
    durations = []
    sizes = 0
    for v in pkg.videos:
        info = ff.probe(v)
        durations.append(info.duration)
        sizes += info.size_bytes
    minutes = sum(durations) / 60
    rates = Rates.from_machine()

    # Tokens
    tx_lo, tx_hi = minutes * SPEECH_TOKENS_PER_MIN[0], minutes * SPEECH_TOKENS_PER_MIN[1]
    read_lo, read_hi = (1.0, 1.3) if minutes > LONG_VIDEO_MIN else (1.2, 2.0)
    images = outputs * (2 + REVIEW_ROUNDS)
    calib = _calibration().get("tokens", 1.0)
    tok_lo = (FIXED_TOKENS[0] + tx_lo * read_lo + images * IMAGE_TOKENS + outputs * PER_OUTPUT_TOKENS[0]) * calib
    tok_hi = (FIXED_TOKENS[1] + tx_hi * read_hi + images * IMAGE_TOKENS * 1.5 + outputs * PER_OUTPUT_TOKENS[1]) * calib
    if not pkg.videos:  # pre-production: only the script is read
        tok_lo, tok_hi = FIXED_TOKENS[0] + 5_000, FIXED_TOKENS[1] + 20_000

    # Time (minutes of wall clock), low/high
    skip_tx = bool(pkg.subtitles) or has_transcript
    stages = {
        "proxy": minutes / rates.proxy,
        "transcription": 0.0 if skip_tx else minutes / rates.transcribe,
        "analysis": minutes / rates.decode * 3,  # silence, loudness, scenes: a few decode passes
        "motion": outputs * motion_seconds * 30 / rates.motion_frames_per_s / 60,
        "render": outputs * (output_seconds / 60) / rates.encode * 2.5,  # preview + final with filters
        "agents": outputs * 6 + 4,  # LLM turns; dominated by the agent, not the machine
    }
    t_lo = sum(stages.values()) * 0.8
    t_hi = sum(stages.values()) * 1.6

    # Disk
    disk_mb = minutes * (PROXY_MB_PER_MIN + WAV16K_MB_PER_MIN) + outputs * (output_seconds / 60) * OUTPUT_MB_PER_MIN * 2
    disk_mb += sizes / 1024**2 * 0.5 if any(ff.probe(v).is_vfr for v in pkg.videos) else 0
    free_mb = shutil.disk_usage(ws.root).free / 1024**2

    machine = load_machine() or {}
    profile = resolve_profile(None, config["hardwareProfile"], machine.get("profile") or "auto")[0]
    # The config can set the profile even before `visier doctor` ran (then there is no benchmark either).
    gate_machine = {**machine, "profile": profile} if profile != "auto" else machine
    gate, reasons = classify_gate(minutes, tok_hi, disk_mb, free_mb, gate_machine, config)
    result: dict[str, Any] = {
        "package": pkg.name,
        "mode": pkg.mode,
        "inputMinutes": round(minutes, 1),
        "inputGb": round(sizes / 1024**3, 2),
        "outputs": outputs,
        "tokens": {"low": int(tok_lo), "high": int(tok_hi)},
        "minutes": {"low": round(t_lo, 1), "high": round(t_hi, 1), "text": _fmt_minutes(t_lo, t_hi)},
        "stagesMinutes": {k: round(v, 1) for k, v in stages.items()},
        "transcriptionSkipped": skip_tx,
        "disk": {"neededGb": round(disk_mb / 1024, 1), "freeGb": round(free_mb / 1024, 1)},
        "gate": gate,
        "reasons": reasons,
        "benchmarked": bool(machine),
        "alternatives": alternatives(gate),
    }
    pricing = config.get("pricing")
    if pricing and pricing.get("perMillionTokens"):
        p = float(pricing["perMillionTokens"])
        result["cost"] = {
            "low": round(tok_lo / 1e6 * p, 2),
            "high": round(tok_hi / 1e6 * p, 2),
            "currency": pricing.get("currency", "USD"),
        }
    return result


def classify_gate(
    minutes: float,
    tokens_high: float,
    disk_mb: float,
    free_mb: float,
    machine: dict[str, Any],
    config: dict[str, Any],
) -> tuple[str, list[str]]:
    g = config["gates"]
    reasons: list[str] = []
    red = False
    if minutes > g["yellow"]["maxInputMinutes"]:
        reasons.append(f"entrada de {minutes:.0f} min acima de {g['yellow']['maxInputMinutes']} min")
        red = True
    if tokens_high > g["yellow"]["maxTokens"]:
        reasons.append(f"até {tokens_high / 1000:.0f}k tokens, acima de {g['yellow']['maxTokens'] // 1000}k")
        red = True
    if disk_mb > free_mb * 0.9:
        reasons.append("espaço em disco insuficiente")
        red = True
    if machine and machine.get("profile") == "leve" and minutes > g["green"]["maxInputMinutes"]:
        reasons.append("máquina no perfil leve para um vídeo longo")
        red = True
    if red:
        return "red", reasons
    if minutes > g["green"]["maxInputMinutes"] or tokens_high > g["green"]["maxTokens"]:
        reasons.append("acima dos limites do nível verde")
        return "yellow", reasons
    return "green", reasons


def alternatives(gate: str) -> list[dict[str, str]]:
    if gate != "red":
        return []
    return [
        {"id": "all", "label": "Rodar tudo"},
        {"id": "local-only", "label": "Só a fase local agora (0 tokens) e decidir depois", "recommended": "true"},
        {"id": "range", "label": "Escolher um trecho do vídeo"},
        {"id": "light", "label": "Usar o perfil leve (modelo de transcrição menor)"},
        {"id": "cancel", "label": "Cancelar"},
    ]


def render_text(est: dict[str, Any]) -> str:
    icon = {"green": "VERDE", "yellow": "AMARELO", "red": "VERMELHO"}[est["gate"]]
    lines = [
        f"NÍVEL {icon} — {est['package']} ({est['mode']})",
        f"Entrada: {est['inputMinutes']} min · {est['inputGb']} GB · {est['outputs']} saída(s)",
        f"Tempo estimado nesta máquina: {est['minutes']['text']}"
        + ("" if est["benchmarked"] else " (sem benchmark: rode `visier doctor` para estimar melhor)"),
        "  " + " · ".join(f"{k} {v} min" for k, v in est["stagesMinutes"].items() if v),
        f"Tokens estimados: {est['tokens']['low'] // 1000}k a {est['tokens']['high'] // 1000}k",
        f"Disco necessário: ~{est['disk']['neededGb']} GB (livre: {est['disk']['freeGb']} GB)",
    ]
    if "cost" in est:
        c = est["cost"]
        lines.append(f"Custo estimado: {c['low']} a {c['high']} {c['currency']}")
    if est["transcriptionSkipped"]:
        lines.append("Legenda fornecida: a transcrição completa será pulada se o alinhamento for bom.")
    if est["reasons"]:
        lines.append("Motivos: " + "; ".join(est["reasons"]))
    for i, alt in enumerate(est["alternatives"], 1):
        mark = " (recomendado)" if alt.get("recommended") else ""
        lines.append(f"[{i}] {alt['label']}{mark}")
    return "\n".join(lines)
