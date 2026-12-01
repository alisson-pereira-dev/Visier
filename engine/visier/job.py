"""job.json: state, stages, token ledger and checkpoints of a job (specs 001 and 002)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import VisierError
from .jsonio import read_json, write_json
from .workspace import Package, Workspace, find_existing_job, job_id_for

STAGES = [
    "estimate",
    "ingest",
    "analysis",
    "direction",
    "art",
    "script",
    "strategy",
    "assembly",
    "preview",
    "review",
    "final",
]

JOB_SUBDIRS = ("transcript", "timeline", "motion", "review", "cache", "logs")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Job:
    ws: Workspace
    dir: Path

    @property
    def id(self) -> str:
        return self.dir.name

    @property
    def file(self) -> Path:
        return self.dir / "job.json"

    def path(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    def load(self) -> dict[str, Any]:
        return read_json(self.file)

    def save(self, data: dict[str, Any]) -> None:
        data["updatedAt"] = _now()
        write_json(self.file, data)

    # Stages and checkpoints -------------------------------------------------------------------

    def set_stage(self, stage: str, status: str, **extra: Any) -> None:
        if stage not in STAGES:
            raise VisierError("bad_stage", f"Unknown stage '{stage}'.", f"Use one of: {', '.join(STAGES)}.")
        data = self.load()
        entry = data["stages"].setdefault(stage, {"status": "pending"})
        entry["status"] = status
        entry[f"{status}At"] = _now()
        entry.update(extra)
        data["current"] = stage
        self.save(data)

    def stage_done(self, stage: str) -> bool:
        return self.load()["stages"].get(stage, {}).get("status") == "done"

    def checkpoint(self, key: str, value: Any) -> None:
        data = self.load()
        data.setdefault("checkpoints", {})[key] = value
        self.save(data)

    def get_checkpoint(self, key: str) -> Any:
        return self.load().get("checkpoints", {}).get(key)

    # Token ledger -----------------------------------------------------------------------------

    def record_tokens(self, stage: str, agent: str, tokens: int, note: str = "") -> dict[str, Any]:
        """Add consumption and report whether the job must pause (consumption > estimate x (1 + margin))."""
        data = self.load()
        ledger = data.setdefault("ledger", [])
        ledger.append({"at": _now(), "stage": stage, "agent": agent, "tokens": int(tokens), "note": note})
        spent = sum(e["tokens"] for e in ledger)
        data["tokensSpent"] = spent
        estimate = data.get("estimate") or {}
        high = estimate.get("tokens", {}).get("high")
        margin = data.get("pauseWhenOverEstimate", 0.30)
        must_pause = bool(high) and spent > high * (1 + margin)
        data["paused"] = must_pause or data.get("paused", False)
        self.save(data)
        return {"tokensSpent": spent, "estimateHigh": high, "mustPause": must_pause}


def create_or_open(ws: Workspace, pkg: Package, *, margin: float = 0.30) -> Job:
    existing = find_existing_job(ws, pkg)
    if existing:
        return Job(ws, existing)
    job_dir = ws.jobs / job_id_for(pkg)
    for sub in JOB_SUBDIRS:
        (job_dir / sub).mkdir(parents=True, exist_ok=True)
    job = Job(ws, job_dir)
    job.save(
        {
            "id": job_dir.name,
            "createdAt": _now(),
            "package": pkg.to_dict(ws),
            "mode": pkg.mode,
            "stages": {s: {"status": "pending"} for s in STAGES},
            "current": None,
            "estimate": None,
            "gate": None,
            "approved": False,
            "ledger": [],
            "tokensSpent": 0,
            "pauseWhenOverEstimate": margin,
            "paused": False,
            "reviewRounds": 0,
            "versions": [],
            "checkpoints": {},
        }
    )
    return job


def open_job(ws: Workspace, job_id: str) -> Job:
    job_dir = ws.jobs / job_id
    if not (job_dir / "job.json").exists():
        candidates = [d.name for d in ws.jobs.iterdir()] if ws.jobs.exists() else []
        matches = [c for c in candidates if job_id in c]
        if len(matches) == 1:
            job_dir = ws.jobs / matches[0]
        else:
            raise VisierError(
                "job_not_found",
                f"Job '{job_id}' not found.",
                "Run `visier status` to list jobs.",
                {"jobs": candidates[-20:]},
            )
    return Job(ws, job_dir)


def list_jobs(ws: Workspace) -> list[dict[str, Any]]:
    if not ws.jobs.exists():
        return []
    out = []
    for d in sorted(ws.jobs.iterdir()):
        f = d / "job.json"
        if f.exists():
            data = read_json(f)
            out.append(
                {
                    "id": data["id"],
                    "mode": data.get("mode"),
                    "current": data.get("current"),
                    "gate": data.get("gate"),
                    "tokensSpent": data.get("tokensSpent", 0),
                    "paused": data.get("paused", False),
                    "versions": len(data.get("versions", [])),
                }
            )
    return out
