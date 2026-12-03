"""The `visier` command line (spec 014). Every command has a human mode and a `--json` mode for agents."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import __version__, edit, estimate, installer, layout, machine, rules, timeline
from .config import load_config
from .errors import VisierError
from .job import Job, create_or_open, list_jobs, open_job
from .jsonio import read_json, write_json
from .paths import templates_dir
from .timeutil import timecode
from .workspace import Workspace, find_package, find_root, input_hints, scan_inputs

Handler = Callable[[argparse.Namespace, Workspace], Any]


# Helpers --------------------------------------------------------------------------------------------


def _ws(args: argparse.Namespace) -> Workspace:
    root = Path(args.root).resolve() if args.root else find_root(Path.cwd())
    return Workspace(root)


def _say(text: str) -> None:
    """print() that survives a console which cannot encode some character (Windows cp1252, LANG=C)."""
    encoding = sys.stdout.encoding or "ascii"
    if not installer.can_encode(text, encoding):
        text = text.encode(encoding, errors="replace").decode(encoding)
    print(text)


def _emit(args: argparse.Namespace, data: Any, text: str | None = None) -> None:
    if args.json or text is None:
        out = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        if not installer.can_encode(out, sys.stdout.encoding):
            out = json.dumps(data, ensure_ascii=True, indent=2, default=str)  # same data, \uXXXX escapes
        print(out)
    else:
        _say(text)


def _progress(args: argparse.Namespace) -> Callable[[str, float], None]:
    def report(stage: str, pct: float) -> None:
        if not args.json:
            print(f"  [{pct * 100:5.1f}%] {stage}", file=sys.stderr, flush=True)

    return report


def _brand(ws: Workspace) -> dict[str, Any] | None:
    f = ws.assets / "marca" / "brand.json"
    return read_json(f) if f.exists() else None


def _transcripts(job: Job) -> dict[str, Any]:
    from .transcript import Transcript

    out = {}
    base = job.path("transcript")
    if base.exists():
        for d in sorted(base.iterdir()):
            if (d / "words.json").exists():
                out[d.name] = Transcript.load(d)
    return out


def _resolve_job(ws: Workspace, ref: str) -> Job:
    try:
        return open_job(ws, ref)
    except VisierError:
        pkg = find_package(ws, ref)
        return create_or_open(ws, pkg)


# Commands -------------------------------------------------------------------------------------------


def _transcription_model(cfg: dict[str, Any], model_flag: str | None) -> str:
    """--model, then transcription.model in the config, then the model of the profile in force:
    hardwareProfile in the config, or what this machine earns."""
    if model_flag:
        return model_flag
    if cfg["transcription"]["model"] != "auto":
        return str(cfg["transcription"]["model"])
    profile, _source = machine.resolve_profile(None, cfg["hardwareProfile"], machine.detected_profile())
    return machine.PROFILE_MODELS[profile]


def cmd_install(args: argparse.Namespace, ws: Workspace) -> Any:
    """Idempotent: checks every step first and does only what is missing (spec 016)."""

    def progress(msg: str) -> None:
        if args.json:
            return
        if not installer.can_encode(msg, sys.stderr.encoding):  # stderr would print "→" instead
            for mark, plain in installer.ASCII_MARKS.items():
                msg = msg.replace(mark, plain)
        print(msg, file=sys.stderr, flush=True)

    def on_error(exc: BaseException) -> None:
        if args.debug:
            traceback.print_exception(exc)

    report = installer.run(
        ws,
        check_only=args.check,
        force=args.force,
        perfil=args.perfil,
        skip_models=args.skip_models,
        skip_gsap_skills=args.skip_gsap_skills,
        overwrite_edited=args.overwrite_edited,
        progress=progress,
        on_error=on_error,
    )
    if args.check:
        report["next"] = "Nothing was changed. Run `visier install` to set up what is missing."
    else:
        report["next"] = "Run `visier doctor`, then put a video in workspace/input/ and ask Claude Code: /editar"
    ascii_only = not installer.can_encode("✓→✗", sys.stdout.encoding)
    _emit(args, report, installer.format_steps(report, ascii_only=ascii_only) + "\n\n" + report["next"])
    if (args.check and not report["ok"]) or report["failed"]:
        raise SystemExit(1)  # --check: a required step is missing; otherwise: a step failed (the others still ran)


def _rule_lines(rule: rules.Rule) -> list[str]:
    head = f"{rule.id:<15}{rule.area:<10}{rule.check:<9}{rule.severity:<7}{rule.owner}"
    return [head, f"    {rule.rule}"]


def cmd_rules(args: argparse.Namespace, ws: Workspace) -> Any:
    """List the craft rules, or show one (spec 017). Loading validates the file against its schema."""
    rs = rules.load_rules()
    if args.rules_cmd == "show":
        r = rs.get(args.id)
        lines = [f"{r.id} · {r.area} · check: {r.check} · severity: {r.severity} · owner: {r.owner}", "", r.rule, ""]
        lines += ["Params:"] + [f"  {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in r.params.items()]
        lines += ["", f"Source: {r.source}"]
        _emit(args, r.to_dict(), "\n".join(lines))
        return
    if args.validate:
        _emit(
            args,
            {"ok": True, "version": rs.version, "count": len(rs.rules)},
            f"OK: {len(rs.rules)} rules, version {rs.version}, valid against schemas/{rules.SCHEMA_FILE}.",
        )
        return
    chosen = rs.select(area=args.area, owner=args.owner, check=args.check, severity=args.severity)
    lines = [line for r in chosen for line in _rule_lines(r)]
    filters = [f"{k}={v}" for k, v in (("area", args.area), ("owner", args.owner), ("check", args.check)) if v]
    if args.severity:
        filters.append(f"severity={args.severity}")
    lines.append(f"{len(chosen)} of {len(rs.rules)} rules" + (f" ({', '.join(filters)})" if filters else ""))
    data = {"version": rs.version, "count": len(chosen), "rules": [r.to_dict() for r in chosen]}
    _emit(args, data, "\n".join(lines))


def cmd_doctor(args: argparse.Namespace, ws: Workspace) -> Any:
    config_error = None
    try:
        config_value = load_config(ws.root)["hardwareProfile"]
    except VisierError as exc:  # a broken config must not stop the very command that diagnoses things
        config_value, config_error = "auto", exc
    rep = machine.doctor(run_benchmark=not args.no_bench, flag=args.perfil, config_profile=config_value)
    if config_error:
        rep["checks"].append(
            {"name": "config", "ok": False, "detail": config_error.message, "fix": config_error.fix, "optional": False}
        )
    rep["checks"].extend(installer.doctor_checks(ws, args.perfil))  # same checks as `visier install --check`
    rep["ok"] = all(c["ok"] or c["optional"] for c in rep["checks"])
    lines = [
        f"Visier {__version__} · {rep['system']['os']} · {rep['system']['cores']} cores · "
        f"{rep['system']['ramGb']} GB RAM"
    ]
    for c in rep["checks"]:
        mark = "OK " if c["ok"] else ("-- " if c["optional"] else "XX ")
        lines.append(f"  {mark}{c['name']:<15} {c['detail']}" + (f"\n       Fix: {c['fix']}" if c["fix"] else ""))
    lines.append(f"  GPU encoders: {', '.join(rep['gpuEncoders']) or 'none (software x264)'}")
    lines.append(
        f"  Profile: {rep['profile']} ({rep['profileSource']}) · transcription model: {rep['transcriptionModel']}"
    )
    if "benchmark" in rep:
        b = rep["benchmark"]
        lines.append(
            f"  Benchmark: decode {b['decodeRealtime']}x · proxy {b['proxyRealtime']}x · "
            f"x264 1080p {b['x264VeryfastRealtime1080p']}x realtime"
        )
    _emit(args, rep, "\n".join(lines))
    if not rep["ok"]:
        raise SystemExit(1)


def cmd_status(args: argparse.Namespace, ws: Workspace) -> Any:
    if args.job:
        job = open_job(ws, args.job)
        data = job.load()
        lines = [f"{data['id']} · {data['mode']} · gate {data.get('gate')} · tokens {data.get('tokensSpent', 0)}"]
        for s, st in data["stages"].items():
            lines.append(f"  {s:<10} {st['status']}")
        if data.get("paused"):
            lines.append("  PAUSED: token consumption passed the estimate; ask the user before continuing.")
        _emit(args, data, "\n".join(lines))
        return
    pkgs = [p.to_dict(ws) for p in scan_inputs(ws)]
    jobs = list_jobs(ws)
    lines = ["Inputs:"] + [
        f"  {p['name']} ({p['mode']})" + (f"  ! {p['problems'][0]}" if p["problems"] else "") for p in pkgs
    ]
    lines += ["Jobs:"] + [f"  {j['id']} · {j['current']} · v{j['versions']}" for j in jobs]
    hints = input_hints(ws)
    lines += [f"Tip: {h}" for h in hints]
    _emit(args, {"inputs": pkgs, "jobs": jobs, "hints": hints}, "\n".join(lines))


def cmd_estimate(args: argparse.Namespace, ws: Workspace) -> Any:
    cfg = load_config(ws.root)
    pkg = find_package(ws, args.input)
    job = create_or_open(ws, pkg, margin=cfg["gates"]["pauseWhenOverEstimate"])
    has_tx = job.path("transcript", "s1", "words.json").exists()
    est = estimate.estimate_package(
        ws, pkg, outputs=args.outputs, output_seconds=args.seconds, config=cfg, has_transcript=has_tx
    )
    data = job.load()
    data["estimate"], data["gate"] = est, est["gate"]
    data["approved"] = est["gate"] == "green"
    job.save(data)
    job.set_stage("estimate", "done")
    est["job"] = job.id
    _emit(args, est, estimate.render_text(est) + f"\nJob: {job.id}")


def cmd_approve(args: argparse.Namespace, ws: Workspace) -> Any:
    job = open_job(ws, args.job)
    data = job.load()
    data["approved"] = True
    data["approvedOption"] = args.option
    data["paused"] = False
    job.save(data)
    _emit(args, {"job": job.id, "approved": True, "option": args.option}, f"Approved {job.id} ({args.option}).")


def cmd_ingest(args: argparse.Namespace, ws: Workspace) -> Any:
    from .ingest import ingest

    cfg = load_config(ws.root)
    pkg = find_package(ws, args.input)
    if pkg.problems and not args.force:
        raise VisierError("ambiguous_input", pkg.problems[0], "Fix the input folder or pass --force.")
    job = create_or_open(ws, pkg, margin=cfg["gates"]["pauseWhenOverEstimate"])
    data = job.load()
    if data.get("gate") in ("yellow", "red") and not data.get("approved"):
        raise VisierError(
            "not_approved",
            f"Job is at gate {data['gate']} and was not approved.",
            f"Show the estimate to the user, then run `visier approve {job.id}`.",
        )
    model = _transcription_model(cfg, args.model)
    transcriber = None
    fake = os.environ.get("VISIER_FAKE_TRANSCRIPT")
    if fake:
        from .transcript import Transcript

        def transcriber(_a: Path, _l: str, _m: str) -> Transcript:
            return Transcript.from_dict(read_json(Path(fake)))

    job.set_stage("ingest", "running")
    index = ingest(
        job,
        pkg,
        transcriber=transcriber,
        language=args.language or cfg["transcription"]["language"],
        model=model,
        faces=not args.no_faces,
        progress=_progress(args),
    )
    summary: dict[str, Any] = {"job": job.id, "sources": {}}
    for sid, e in index.get("sources", {}).items():
        summary["sources"][sid] = {
            "duration": e["probe"]["duration"],
            "size": f"{e['probe']['video']['width']}x{e['probe']['video']['height']}",
            "speechRanges": len(e.get("silence", {}).get("speech", [])),
            "loudness": e.get("loudness", {}).get("integrated"),
            "scenes": len(e.get("scenes", [])),
            "faces": (e.get("faces") or {}).get("coverage"),
            "transcript": e.get("transcript"),
            "compact": job.ws.rel(job.path("transcript", sid, "compact.txt"))
            if job.path("transcript", sid).exists()
            else None,
        }
    _emit(args, summary, json.dumps(summary, ensure_ascii=False, indent=2))


def _job_source(job: Job, sid: str = "s1") -> dict[str, Any]:
    index = read_json(job.path("media_index.json"))
    if sid not in index["sources"]:
        raise VisierError("no_source", f"Source {sid} not in this job.", "Run `visier ingest` first.")
    return index["sources"][sid]


def cmd_timeline(args: argparse.Namespace, ws: Workspace) -> Any:
    cfg = load_config(ws.root)
    if args.action == "validate":
        target = Path(args.target)
        if target.exists():
            tl = read_json(target)
        else:
            job = open_job(ws, args.target)
            _v, tl = timeline.latest(job.dir)
        rep = timeline.validate(tl)
        text = "valid" if rep.ok else "\n".join(f"ERROR {i.path}: {i.message}\n  Fix: {i.fix}" for i in rep.errors)
        if rep.warnings:
            text += "\n" + "\n".join(f"warning {i.path}: {i.message}" for i in rep.warnings)
        _emit(args, rep.to_dict(), text)
        if not rep.ok:
            raise SystemExit(2)
        return
    job = open_job(ws, args.target)
    if args.action == "show":
        v, tl = (
            timeline.latest(job.dir)
            if not args.version
            else (args.version, read_json(job.path("timeline", f"timeline.v{args.version}.json")))
        )
        main = timeline.main_track(tl)
        lines = [
            f"v{v} · {tl['project']['format']} · {timeline.duration_seconds(tl):.1f}s · "
            f"{len((main or {}).get('clips', []))} clips"
        ]
        _emit(args, tl, "\n".join(lines))
        return
    if args.action == "diff":
        a = read_json(job.path("timeline", f"timeline.v{args.a}.json"))
        b = read_json(job.path("timeline", f"timeline.v{args.b}.json"))
        d = timeline.diff(a, b)
        _emit(args, d, "\n".join(d) or "no differences")
        return
    if args.action == "save":
        tl = read_json(Path(args.file))
        timeline.assert_valid(tl)
        v, path = timeline.save_version(job.dir, tl)
        _emit(args, {"version": v, "path": ws.rel(path)}, f"saved v{v}: {ws.rel(path)}")
        return
    if args.action == "pack":
        _v, tl = timeline.latest(job.dir)
        v, path = timeline.save_version(job.dir, timeline.pack(tl))
        _emit(args, {"version": v, "path": ws.rel(path)}, f"packed into v{v}")
        return
    # draft
    from .transcript import Transcript, script_sentences

    sid = args.source
    src = _job_source(job, sid)
    duration = src["probe"]["duration"]
    rhythm = edit.Rhythm.named(args.rhythm)
    tx_dir = job.path("transcript", sid)
    tx = Transcript.load(tx_dir) if (tx_dir / "words.json").exists() else None
    if args.keep:
        assert tx, "keep requires a transcript"
        ranges = edit.ranges_for_ids(tx, args.keep.split(","))
    elif args.range:
        a, b = args.range.split("..")
        ranges = [(float(a), float(b))]
    else:
        ranges = edit.keep_from_speech(
            [tuple(r) for r in src.get("silence", {}).get("speech", [[0, duration]])], duration, rhythm
        )
    removed: list[tuple[float, float]] = []
    if args.remove and tx:
        removed += edit.ranges_for_ids(tx, args.remove.split(","))
    if tx and (rhythm.remove_fillers or args.fillers) and not args.no_fillers:
        removed += edit.filler_ranges(tx, tx.language)
    takes = None
    if args.best_take and tx and job.path("script_source.json").exists():
        sentences = read_json(job.path("script_source.json"))["sentences"]
        takes = edit.best_takes(tx, sentences)
        removed += takes["remove"]
    elif args.best_take and tx and args.script:
        takes = edit.best_takes(tx, script_sentences(Path(args.script).read_text(encoding="utf-8")))
        removed += takes["remove"]
    ranges = edit.subtract(ranges, edit.merge(removed))
    if tx:
        ranges = edit.snap_to_words(ranges, tx.words)
    ranges = [r for r in ranges if r[1] - r[0] >= rhythm.min_clip * 0.5]
    platform_id = args.platform or cfg["platform"]
    engine = cfg["animationEngine"] if cfg["animationEngine"] != "auto" else "animejs"
    v = src["probe"]["video"]
    tl = edit.draft_timeline(
        platform_id=platform_id,
        sources={sid: {"path": src["working"], "kind": "video", "hash": src["hash"]}},
        source_id=sid,
        source_size=(v["width"], v["height"]),
        ranges=ranges,
        tx=tx,
        animation_engine=engine,
        title=args.title or job.load()["package"]["name"],
        reason=f"draft: rhythm {args.rhythm}",
    )
    rep = timeline.validate(tl, source_durations={sid: duration})
    if not rep.ok:
        raise VisierError("timeline_invalid", rep.errors[0].message, rep.errors[0].fix, rep.to_dict())
    ver, path = timeline.save_version(job.dir, tl)
    kept = sum(b - a for a, b in ranges)
    result = {
        "version": ver,
        "path": ws.rel(path),
        "clips": len(tl["tracks"][0]["clips"]),
        "kept": round(kept, 2),
        "original": round(duration, 2),
        "bestTakes": takes and takes["groups"],
    }
    _emit(args, result, f"v{ver}: {result['clips']} clips, {kept:.1f}s of {duration:.1f}s kept → {ws.rel(path)}")


def cmd_captions(args: argparse.Namespace, ws: Workspace) -> Any:
    from .captions import build_track

    job = open_job(ws, args.job)
    _v, tl = timeline.latest(job.dir)
    track = build_track(tl, _transcripts(job), preset_id=args.preset, slot=args.slot)
    tl["tracks"] = [t for t in tl["tracks"] if t["kind"] != "caption"] + [track]
    timeline.assert_valid(tl)
    ver, path = timeline.save_version(job.dir, tl)
    _emit(
        args,
        {"version": ver, "blocks": len(track["blocks"]), "path": ws.rel(path)},
        f"v{ver}: {len(track['blocks'])} caption blocks ({args.preset}, {args.slot})",
    )


def cmd_layout(args: argparse.Namespace, ws: Workspace) -> Any:
    plat = layout.platform(args.platform)
    w, h = (args.width or plat["width"]), (args.height or plat["height"])
    place = layout.resolve(
        args.slot, w, h, platform_id=args.platform, text=args.text or "", size_role=args.size, max_lines=args.lines
    )
    _emit(args, place.to_dict(), json.dumps(place.to_dict(), ensure_ascii=False))


def cmd_sheet(args: argparse.Namespace, ws: Workspace) -> Any:
    from .ingest import contact_sheet

    job = open_job(ws, args.job)
    src = _job_source(job, args.source)
    out = job.path("review", f"sheet_{args.source}_{args.start:.0f}-{args.end:.0f}.png")
    contact_sheet(ws.ws / src["proxy"], out, args.start, args.end, cols=args.cols, rows=args.rows)
    _emit(args, {"sheet": ws.rel(out)}, ws.rel(out))


def cmd_render(args: argparse.Namespace, ws: Workspace) -> Any:
    from .render import render_job

    job = open_job(ws, args.job)
    v, tl = (
        timeline.latest(job.dir)
        if not args.version
        else (args.version, read_json(job.path("timeline", f"timeline.v{args.version}.json")))
    )
    m = machine.load_machine() or {}
    preview = not args.final
    stage = "preview" if preview else "final"
    job.set_stage(stage, "running")
    out_dir = job.path("review") if preview else ws.output / job.load()["package"]["name"]
    res = render_job(
        job.dir,
        ws.ws,
        tl,
        v,
        preview=preview,
        output_dir=out_dir,
        brand=_brand(ws),
        gpu_encoders=m.get("gpuEncoders", []),
        browser_gpu=bool(m.get("browserGpu")),
    )
    data = job.load()
    if not preview:
        data["versions"].append({"timeline": v, "file": ws.rel(res["output"])})
    job.save(data)
    job.set_stage(stage, "done", file=ws.rel(res["output"]))
    _emit(args, {"file": ws.rel(res["output"]), "manifest": res["manifest"]}, ws.rel(res["output"]))


def _notes(args: argparse.Namespace) -> Callable[[str], None]:
    """Short progress lines on stderr, for the commands that measure frames."""

    def note(msg: str) -> None:
        if not args.json:
            print(f"  {msg}", file=sys.stderr, flush=True)

    return note


def _language(job: Job, cfg: dict[str, Any]) -> str | None:
    """The language of the speech: the transcript's, else the one set in the config."""
    index = job.path("media_index.json")
    if index.exists():
        for entry in read_json(index).get("sources", {}).values():
            lang = (entry.get("transcript") or {}).get("language")
            if lang:
                return str(lang)
    configured = cfg["transcription"]["language"]
    return None if configured == "auto" else str(configured)


def _qa_visual(args: argparse.Namespace, ws: Workspace, job: Job, v: int, tl: dict[str, Any]) -> Any:
    from . import qa_visual

    cfg = load_config(ws.root)
    report = qa_visual.run(job.dir, ws.ws, tl, v, brand=_brand(ws), language=_language(job, cfg), progress=_notes(args))
    c = report["counts"]
    head = (
        f"Visual QA v{v}: {'PASSED' if report['passed'] else 'FAILED'} · {c['error']} error(s) · {c['warn']} warning(s)"
    )
    lines = [head + f" · {c['skipped']} skipped · {c['not_implemented']} not implemented"]
    for f in report["findings"]:
        lines.append(f"  {f['severity'].upper():5} {f['at']:>5} {f['rule']} {f['message']} -> {f['fix_owner']}")
    for r in report["rules"]:
        if r["status"] == "skipped":
            lines.append(f"  skipped {r['rule']}: {r['reason']}")
    todo = [r["rule"] for r in report["rules"] if r["status"] == "not_implemented"]
    if todo:
        lines.append(f"  not implemented yet: {', '.join(todo)}")
    lines.append(f"  written: {job.path('qa', f'visual.v{v}.json')}")
    _emit(args, report, "\n".join(lines))
    if not report["passed"]:
        raise SystemExit(1)


def _render_of_version(ws: Workspace, job: Job, version: int, *, final: bool) -> Path:
    """The rendered video of this version of the timeline. The `preview` stage points at the latest render, which
    may be another version: measurements of version N must be drawn on frames of version N."""
    stage = "final" if final else "preview"
    recorded = job.load()["stages"].get(stage, {}).get("file")
    if recorded and recorded.endswith(f".v{version}.mp4"):
        return ws.ws / recorded
    if not final:
        found = sorted(job.path("review").glob(f"*.preview.v{version}.mp4"))
        if found:
            return found[-1]
    raise VisierError(
        "nothing_rendered",
        f"No {stage} render of version {version} yet.",
        f"Run `visier render {job.id} --version {version}`" + (" --final." if final else "."),
    )


def cmd_look(args: argparse.Namespace, ws: Workspace) -> Any:
    """A contact sheet with the measurements drawn on top, for the agents (never part of a video)."""
    from . import look, qa_visual, rules
    from .timeutil import parse_player_time

    job = open_job(ws, args.job)
    v, tl = (
        timeline.latest(job.dir)
        if not args.version
        else (args.version, read_json(job.path("timeline", f"timeline.v{args.version}.json")))
    )
    video = _render_of_version(ws, job, v, final=args.final)
    cfg = load_config(ws.root)
    report = qa_visual.run(job.dir, ws.ws, tl, v, brand=_brand(ws), language=_language(job, cfg), progress=_notes(args))
    from .measure import ElementMap

    emap = ElementMap.from_dict(read_json(job.path("qa", f"elements.v{v}.json")))
    if args.at:
        try:
            times = [parse_player_time(t) for t in args.at.split(",")]
        except ValueError as exc:
            raise VisierError("bad_time", str(exc), "Use times as in the player: --at 0:07,0:21.") from exc
    else:
        times = look.pick_moments(report, emap, args.max)
    params = {r.id: r.params for r in rules.load_rules().rules}
    out = Path(args.out) if args.out else job.path("qa", f"look.v{v}.png")
    listed = look.make_sheet(video, times, emap, report, params, out)
    lines = [f"Contact sheet: {out}"] + [
        f"  {m['at']:>5}  " + (" ".join(m["failed"]) if m["failed"] else "ok") for m in listed
    ]
    _emit(args, {"file": str(out), "version": v, "moments": listed}, "\n".join(lines))


def cmd_qa(args: argparse.Namespace, ws: Workspace) -> Any:
    from .qa import run_qa

    job = open_job(ws, args.job)
    v, tl = (
        timeline.latest(job.dir)
        if not args.version
        else (args.version, read_json(job.path("timeline", f"timeline.v{args.version}.json")))
    )
    if args.visual:
        return _qa_visual(args, ws, job, v, tl)
    video = Path(args.video) if args.video else None
    if not video:
        data = job.load()
        stage = "final" if args.final else "preview"
        f = data["stages"].get(stage, {}).get("file")
        if not f:
            raise VisierError("nothing_rendered", f"No {stage} render yet.", "Run `visier render` first.")
        video = ws.ws / f
    rep = run_qa(video, tl, evidence_dir=job.path("review"), final=args.final)
    write_json(job.path("review", f"qa.v{v}.json"), rep)
    lines = [f"QA {'PASSED' if rep['passed'] else 'FAILED'} · {rep['errors']} error(s) · {rep['warnings']} warning(s)"]
    for it in rep["items"]:
        if not it["ok"]:
            lines.append(
                f"  {it['severity'].upper():7} {it['check']}: {it['message']}"
                + (f" @ {it['at']}" if it["at"] else "")
                + (f" → {it['owner']}" if it["owner"] else "")
            )
    _emit(args, rep, "\n".join(lines))


def cmd_template(args: argparse.Namespace, ws: Workspace) -> Any:
    from . import motion

    if args.action == "list":
        items = motion.list_templates()
        _emit(
            args, items, "\n".join(f"{t['id']:<20} {t['category']:<14} slots: {', '.join(t['slots'])}" for t in items)
        )
    elif args.action == "validate":
        problems = validate_template(templates_dir() / args.id if not Path(args.id).exists() else Path(args.id))
        _emit(args, {"ok": not problems, "problems": problems}, "valid" if not problems else "\n".join(problems))
        if problems:
            raise SystemExit(2)
    elif args.action == "new":
        dst = templates_dir() / args.id
        if dst.exists():
            raise VisierError("exists", f"Template {args.id} already exists.", "Pick another id.")
        shutil.copytree(templates_dir() / "callout-box", dst)
        man = read_json(dst / "template.json")
        man.update(id=args.id, name=args.id.replace("-", " ").title(), version="0.1.0")
        write_json(dst / "template.json", man)
        _emit(args, {"created": str(dst)}, f"created {dst} (copied from callout-box)")
    elif args.action == "preview":
        _, man = motion.load_template(args.id)
        plat = layout.platform(args.platform)
        params = {
            k: v.get("default") or (k.title() if v.get("type") == "text" else None) for k, v in man["params"].items()
        }
        params = {k: v for k, v in params.items() if v is not None}
        for k, p in man["params"].items():
            if p.get("type") == "number" and k not in params:
                params[k] = p.get("max", 100) if p.get("max", 0) < 1000 else 1250
            if p.get("type") == "text" and p.get("required") and k == "values":
                params[k] = "A:10, B:25, C:40"
        clip = {
            "id": f"preview-{args.id}",
            "template": args.id,
            "at": 0,
            "duration": int(args.seconds * 30),
            "slot": man["slots"][0],
            "params": params,
        }
        project = {"width": plat["width"], "height": plat["height"], "fps": "30/1", "platform": args.platform}
        out = motion.render_clip(
            clip, project, ws.state / "previews", brand=_brand(ws), engine=args.engine, quality="draft"
        )
        _emit(args, {"file": str(out)}, str(out))


def validate_template(d: Path) -> list[str]:
    import re as _re

    problems = []
    f = d / "template.json"
    if not f.exists():
        return [f"{d}: missing template.json"]
    man = read_json(f)
    for key in ("id", "name", "category", "license", "engines", "formats", "slots", "duration", "params"):
        if key not in man:
            problems.append(f"template.json: missing '{key}'")
    for eng in man.get("engines", []):
        js = d / f"anim.{eng}.js"
        if not js.exists():
            problems.append(f"missing anim.{eng}.js")
            continue
        code = js.read_text(encoding="utf-8")
        if _re.search(r"Math\.random\(|Date\.now\(|setTimeout|setInterval|repeat:\s*-1", code):
            problems.append(f"anim.{eng}.js: non-deterministic code (random, clock, timers or infinite repeat)")
        if eng == "gsap" and 'window.__timelines["main"]' not in code:
            problems.append('anim.gsap.js: timeline not registered in window.__timelines["main"]')
        if eng == "animejs" and "window.__hfAnime" not in code:
            problems.append("anim.animejs.js: timeline not pushed to window.__hfAnime")
    html = (d / "index.html").read_text(encoding="utf-8") if (d / "index.html").exists() else ""
    if not html:
        problems.append("missing index.html")
    css = html + "".join(
        (d / f"anim.{e}.js").read_text(encoding="utf-8")
        for e in man.get("engines", [])
        if (d / f"anim.{e}.js").exists()
    )
    for hexcol in set(_re.findall(r"#[0-9a-fA-F]{6}\b", css)):
        problems.append(f"hard-coded colour {hexcol}: use brand variables (var(--c-...)) or a color param")
    if _re.search(r"(left|top):\s*\d+px", html):
        problems.append("hard-coded position in px: position comes from the layout box (var(--x), var(--y))")
    for slot in man.get("slots", []):
        if slot not in layout.slots():
            problems.append(f"unknown slot {slot}")
    if "<!--VISIER:HEAD-->" not in html or "<!--VISIER:SCRIPT-->" not in html:
        problems.append("index.html must contain <!--VISIER:HEAD--> and <!--VISIER:SCRIPT-->")
    return problems


def cmd_assets(args: argparse.Namespace, ws: Workspace) -> Any:
    from . import assets

    if args.action == "scan":
        plat = layout.platform(load_config(ws.root)["platform"])
        cat = assets.scan(ws, out_w=plat["width"], out_h=plat["height"], thumbs=not args.no_thumbs)
        lines = [f"{cat['count']} assets · {cat['alerts']} alert(s)"]
        for a in cat["assets"]:
            for al in a["alerts"]:
                if al["severity"] != "info" or args.all:
                    lines.append(
                        f"  {al['severity']:<7} {a['path']}: {al['message']}"
                        + (f" Fix: {al['fix']}" if al["fix"] else "")
                    )
        _emit(args, cat, "\n".join(lines))
    else:
        done = assets.fix(ws, args.id)
        _emit(args, done, "\n".join(f"{d['asset']}: {d['fix']} → {d['copy']}" for d in done) or "nothing to fix")


def cmd_tokens(args: argparse.Namespace, ws: Workspace) -> Any:
    job = open_job(ws, args.job)
    res = job.record_tokens(args.stage, args.agent, args.tokens, args.note or "")
    msg = f"{res['tokensSpent']} tokens spent (estimate high {res['estimateHigh']})"
    if res["mustPause"]:
        msg += (
            "\nPAUSE: consumption passed the estimate by more than the allowed margin. Ask the user before continuing."
        )
    _emit(args, res, msg)


def cmd_stage(args: argparse.Namespace, ws: Workspace) -> Any:
    job = open_job(ws, args.job)
    job.set_stage(args.stage, args.status)
    if args.status == "done" and args.stage == "review":
        data = job.load()
        data["reviewRounds"] = data.get("reviewRounds", 0) + 1
        job.save(data)
    _emit(args, {"job": job.id, "stage": args.stage, "status": args.status}, f"{args.stage}: {args.status}")


def cmd_resume(args: argparse.Namespace, ws: Workspace) -> Any:
    job = open_job(ws, args.job)
    data = job.load()
    pending = [s for s, st in data["stages"].items() if st["status"] != "done"]
    nxt = pending[0] if pending else None
    _emit(
        args,
        {"job": job.id, "next": nxt, "pending": pending, "paused": data.get("paused")},
        f"{job.id}: next stage {nxt or '(all done)'}" + (" · PAUSED" if data.get("paused") else ""),
    )


def cmd_clean(args: argparse.Namespace, ws: Workspace) -> Any:
    freed = 0
    for jdir in ws.jobs.iterdir() if ws.jobs.exists() else []:
        targets = [jdir / "cache" / "preview", jdir / "cache" / "final"] if args.cache else [jdir]
        if args.cache or args.jobs:
            for t in targets:
                if t.exists():
                    freed += sum(f.stat().st_size for f in t.rglob("*") if f.is_file())
                    ws.assert_writable(t)
                    shutil.rmtree(t)
    _emit(args, {"freedMb": round(freed / 1024**2, 1)}, f"freed {freed / 1024**2:.1f} MB")


def cmd_studio(args: argparse.Namespace, ws: Workspace) -> Any:
    from .studio import serve

    serve(ws, port=args.port, open_browser=not args.no_browser)


def cmd_transcript(args: argparse.Namespace, ws: Workspace) -> Any:
    job = open_job(ws, args.job)
    tx = _transcripts(job).get(args.source)
    if not tx:
        raise VisierError("no_transcript", "No transcript for this source.", "Run `visier ingest` first.")
    segs = tx.segments
    if args.start is not None or args.end is not None:
        a = args.start or 0
        b = args.end if args.end is not None else 1e12
        segs = [s for s in segs if s.end > a and s.start < b]
    text = "\n".join(f"[{s.id} {timecode(s.start)}] {s.text}" for s in segs)
    _emit(args, {"segments": len(segs), "text": text}, text)


def cmd_update(args: argparse.Namespace, ws: Workspace) -> Any:
    _emit(
        args,
        {"how": "pipx upgrade visier && visier install"},
        "Update with: pipx upgrade visier (or uv tool upgrade visier), then run `visier install` again.",
    )


# Parser ---------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="visier", description="Visier: an open-source video editing team for your coding agent."
    )
    p.add_argument("--version", action="version", version=f"visier {__version__}")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--debug", action="store_true", help="show Python tracebacks instead of readable errors")
    p.add_argument("--root", help="project folder (default: search upward for workspace/)")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, fn: Handler, help_: str) -> argparse.ArgumentParser:
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(fn=fn)
        sp.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
        sp.add_argument("--debug", action="store_true", default=argparse.SUPPRESS)
        sp.add_argument("--root", default=argparse.SUPPRESS)
        return sp

    sp = add("install", cmd_install, "set up workspace, agents, motion runtime and models")
    sp.add_argument("--perfil", choices=["leve", "padrao", "completo"])
    sp.add_argument("--skip-models", action="store_true")
    sp.add_argument("--skip-gsap-skills", action="store_true", help="do not fetch the official GSAP skills")
    sp.add_argument(
        "--check",
        action="store_true",
        help="only report what is missing and change nothing; exit 1 if a required step is missing",
    )
    sp.add_argument("--force", action="store_true", help="redo every step (files you edited in .claude/ are kept)")
    sp.add_argument(
        "--overwrite-edited",
        action="store_true",
        help="replace files you edited in .claude/ with the packaged version (they are kept as <file>.new otherwise)",
    )
    sp = add("rules", cmd_rules, "list the craft rules (knowledge/rules.yaml), or `rules show <ID>`")
    sp.add_argument("--area", choices=rules.AREAS)
    sp.add_argument("--owner", help="the agent responsible, for example art-director")
    sp.add_argument("--check", choices=rules.CHECKS, help="how the rule is checked")
    sp.add_argument("--severity", choices=rules.SEVERITIES)
    sp.add_argument("--validate", action="store_true", help="only validate the file against its schema")
    rsub = sp.add_subparsers(dest="rules_cmd")
    show = rsub.add_parser("show", help="text, parameters and source of one rule")
    show.add_argument("id", help="for example LAY-AXIS-01")
    for flag in ("--json", "--debug"):
        show.add_argument(flag, action="store_true", default=argparse.SUPPRESS)
    show.add_argument("--root", default=argparse.SUPPRESS)
    sp = add("doctor", cmd_doctor, "check the environment and benchmark this machine")
    sp.add_argument(
        "--perfil", choices=["leve", "padrao", "completo"], help="hardware profile (else the config, else auto)"
    )
    sp.add_argument("--no-bench", action="store_true")
    sp = add("status", cmd_status, "list inputs and jobs, or show one job")
    sp.add_argument("job", nargs="?")
    sp = add("estimate", cmd_estimate, "time, tokens and disk for an input (no tokens spent)")
    sp.add_argument("input")
    sp.add_argument("--outputs", type=int, default=1)
    sp.add_argument("--seconds", type=float, default=60.0, help="expected length of each output")
    sp = add("approve", cmd_approve, "record the user's approval of a yellow/red estimate")
    sp.add_argument("job")
    sp.add_argument("--option", default="all", choices=["all", "local-only", "range", "light"])
    sp = add("ingest", cmd_ingest, "local phase: proxy, transcript, silence, loudness, scenes, faces")
    sp.add_argument("input")
    sp.add_argument("--language")
    sp.add_argument("--model")
    sp.add_argument("--no-faces", action="store_true")
    sp.add_argument("--force", action="store_true")
    sp = add("transcript", cmd_transcript, "print the compact transcript (optionally a time range)")
    sp.add_argument("job")
    sp.add_argument("--source", default="s1")
    sp.add_argument("--start", type=float)
    sp.add_argument("--end", type=float)
    sp = add("timeline", cmd_timeline, "draft, validate, show, diff, save or pack timelines")
    sp.add_argument("action", choices=["draft", "validate", "show", "diff", "save", "pack"])
    sp.add_argument("target", help="job id (or a timeline file for validate)")
    sp.add_argument("--source", default="s1")
    sp.add_argument("--rhythm", default="padrao", choices=["calmo", "padrao", "rapido"])
    sp.add_argument("--platform")
    sp.add_argument("--title")
    sp.add_argument("--keep", help="comma list of segment ids or a..b spans to keep")
    sp.add_argument("--remove", help="comma list of segment/word ids to remove")
    sp.add_argument("--range", help="seconds a..b to keep")
    sp.add_argument("--fillers", action="store_true")
    sp.add_argument("--no-fillers", action="store_true")
    sp.add_argument("--best-take", action="store_true")
    sp.add_argument("--script")
    sp.add_argument("--version", type=int)
    sp.add_argument("--file", help="timeline JSON to save as a new version")
    sp.add_argument("--a", type=int)
    sp.add_argument("--b", type=int)
    sp = add("captions", cmd_captions, "build the caption track from the transcript through the cuts")
    sp.add_argument("job")
    sp.add_argument("--preset", default="bold-highlight")
    sp.add_argument("--slot", default="caption-bottom")
    sp = add("layout", cmd_layout, "resolve a layout slot to pixels")
    sp.add_argument("slot")
    sp.add_argument("--platform", default="reels")
    sp.add_argument("--text")
    sp.add_argument("--size")
    sp.add_argument("--lines", type=int, default=2)
    sp.add_argument("--width", type=int)
    sp.add_argument("--height", type=int)
    sp = add("sheet", cmd_sheet, "contact sheet of a time range, for agents to look at")
    sp.add_argument("job")
    sp.add_argument("start", type=float)
    sp.add_argument("end", type=float)
    sp.add_argument("--source", default="s1")
    sp.add_argument("--cols", type=int, default=4)
    sp.add_argument("--rows", type=int, default=3)
    sp = add("render", cmd_render, "render a preview (default) or the final video")
    sp.add_argument("job")
    sp.add_argument("--final", action="store_true")
    sp.add_argument("--version", type=int)
    sp = add("qa", cmd_qa, "automatic QA with evidence")
    sp.add_argument("job")
    sp.add_argument("--final", action="store_true")
    sp.add_argument("--version", type=int)
    sp.add_argument("--video")
    sp.add_argument("--visual", action="store_true", help="measure the rendered frames against the machine rules")
    sp = add("look", cmd_look, "contact sheet with grid, safe area, axis and face boxes drawn on (for agents)")
    sp.add_argument("job")
    group = sp.add_mutually_exclusive_group()
    group.add_argument("--moments", action="store_true", help="pick the moments that matter (the default)")
    group.add_argument("--at", help="times as in the player, comma separated: 0:07,0:21")
    sp.add_argument("--max", type=int, default=12, help="most frames on the sheet with --moments")
    sp.add_argument("--final", action="store_true")
    sp.add_argument("--version", type=int)
    sp.add_argument("--out", help="where to write the PNG (default: jobs/<job>/qa/look.vN.png)")
    sp = add("template", cmd_template, "list, preview, create or validate motion templates")
    sp.add_argument("action", choices=["list", "preview", "new", "validate"])
    sp.add_argument("id", nargs="?", default="")
    sp.add_argument("--platform", default="reels")
    sp.add_argument("--engine", choices=["animejs", "gsap"])
    sp.add_argument("--seconds", type=float, default=3.0)
    sp = add("assets", cmd_assets, "catalogue assets with alerts, or fix them into copies")
    sp.add_argument("action", choices=["scan", "fix"])
    sp.add_argument("id", nargs="?")
    sp.add_argument("--all", action="store_true", help="show info-level alerts too")
    sp.add_argument("--no-thumbs", action="store_true")
    sp = add("tokens", cmd_tokens, "record token use of an agent in the job ledger")
    sp.add_argument("job")
    sp.add_argument("--stage", required=True)
    sp.add_argument("--agent", required=True)
    sp.add_argument("--tokens", type=int, required=True)
    sp.add_argument("--note")
    sp = add("stage", cmd_stage, "mark a job stage as running or done")
    sp.add_argument("job")
    sp.add_argument("stage")
    sp.add_argument("status", choices=["pending", "running", "done", "failed"])
    sp = add("resume", cmd_resume, "show where an interrupted job continues")
    sp.add_argument("job")
    sp = add("clean", cmd_clean, "delete render caches or whole jobs")
    sp.add_argument("--cache", action="store_true")
    sp.add_argument("--jobs", action="store_true")
    sp = add("studio", cmd_studio, "open the Visier Studio in the browser")
    sp.add_argument("--port", type=int, default=7788)
    sp.add_argument("--no-browser", action="store_true")
    add("update", cmd_update, "how to update Visier")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        ws = _ws(args)
        args.fn(args, ws)
        return 0
    except VisierError as exc:
        if args.json:
            print(json.dumps({"error": exc.to_dict()}, ensure_ascii=False, indent=2))
        else:
            print(str(exc), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # a bug or an OS error: say what happened, show the traceback only with --debug
        if args.debug:
            raise
        err = VisierError(
            "unexpected_error",
            f"{type(exc).__name__}: {exc}",
            "Run the same command again with --debug to see the traceback, and report it if it persists.",
        )
        if args.json:
            print(json.dumps({"error": err.to_dict()}, ensure_ascii=False, indent=2))
        else:
            print(str(err), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
