"""Idempotent project setup behind `visier install` and `visier install --check` (spec 016).

Every step has a check that never touches the disk. `install` runs only the steps whose check finds something
missing, `--force` runs them all again and `--check` runs the checks only. `visier doctor` reuses the same checks.
Strings the user reads are collected at the top so they are easy to translate.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import __version__, exe, ff, machine
from .config import CONFIG_NAME, DEFAULTS
from .errors import VisierError
from .jsonio import write_json
from .paths import claude_dir, data_dir, motion_dir
from .workspace import ASSET_DIRS, Workspace

# Step results.
OK = "ok"  # already in place, nothing done
INSTALLED = "installed"  # this run did the work
MISSING = "missing"  # --check: something is absent
SKIPPED = "skipped"  # not possible or not wanted here, never an error
FAILED = "failed"

# Messages.
MSG_ALREADY = "already installed"
MSG_INSTALLING = "installing"
MSG_KEPT = "kept (edited by you)"
MSG_IN_CACHE = "already in cache"
MSG_UPDATED = "updated"
MSG_UPDATE_AVAILABLE = "update available"
MSG_OVERWRITTEN = "overwritten (edited by you)"
MSG_NOT_SHIPPED = "no longer shipped"

MOTION_PACKAGES = ("hyperframes", "animejs", "gsap")
GSAP_SKILLS_REPO = "https://github.com/greensock/gsap-skills.git"
GSAP_SKILLS = ("gsap-core", "gsap-timeline", "gsap-performance")
CLAUDE_SUBDIRS = ("agents", "commands", "skills")
MANIFEST_NAME = ".visier-manifest.json"  # in .claude/: {visierVersion, files: {path: sha256 as installed}}
NEW_SUFFIX = ".new"  # the packaged version of a file you edited is saved next to it with this suffix

Progress = Callable[[str], None]


@dataclass
class Step:
    name: str
    required: bool = False
    status: str = OK
    detail: str = ""
    fix: str = ""
    items: list[str] = field(default_factory=list)
    data: dict[str, list[str]] = field(default_factory=dict)  # per-file lists, e.g. what was updated or kept

    @property
    def satisfied(self) -> bool:
        return self.status in (OK, INSTALLED, SKIPPED)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "required": self.required,
            "status": self.status,
            "detail": self.detail,
            "fix": self.fix,
            "items": self.items,
            "data": self.data,
        }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# Checks: read-only ------------------------------------------------------------------------------------


CHECKOUT_WARNING = (
    "This folder is the Visier repository, which is only for developing Visier. To use Visier, make a separate "
    "working folder: `mkdir my-videos && cd my-videos && visier install`."
)


def is_visier_checkout(root: Path) -> bool:
    """The Visier repository itself (for developing Visier), as opposed to a working folder of someone using it."""
    pyproject = root / "pyproject.toml"
    if not ((root / "engine" / "visier" / "__init__.py").is_file() and pyproject.is_file()):
        return False
    try:
        return 'name = "visier"' in pyproject.read_text(encoding="utf-8")
    except OSError:
        return False


def check_ffmpeg() -> Step:
    step = Step("ffmpeg", required=True)
    if not (ff.has_tool("ffmpeg") and ff.has_tool("ffprobe")):
        step.status, step.detail, step.fix = MISSING, "not found", ff.FFMPEG_INSTALL_HINT
        return step
    version = ff.ffmpeg_version()
    if not ff.has_filter("ass"):
        step.status, step.detail, step.fix = MISSING, f"version {version}, but no libass (ass filter)", ff.LIBASS_FIX
        return step
    step.detail = f"version {version}, libass ok"
    return step


def project_claude_md() -> Path:
    return data_dir() / "project" / "CLAUDE.md"


def config_profile(ws: Workspace) -> str:
    """`hardwareProfile` as written in visier.config.json; "auto" when it is absent, invalid or the file unreadable.

    (An invalid value is reported by `visier doctor`; here it must not break the install.)"""
    try:
        value = json.loads((ws.root / CONFIG_NAME).read_text(encoding="utf-8")).get("hardwareProfile", "auto")
    except (OSError, ValueError, AttributeError):
        return "auto"
    return value if value in ("auto", *machine.PROFILES) else "auto"


def check_project(ws: Workspace, perfil: str | None = None) -> Step:
    """Config file, workspace folders and CLAUDE.md. `perfil` is the --perfil flag of `visier install`."""
    step = Step("project", required=True)
    missing = []
    if not (ws.root / CONFIG_NAME).exists():
        missing.append(CONFIG_NAME)
    elif perfil:
        current = config_profile(ws)
        if current == "auto" and perfil != "auto":
            missing.append(f"{CONFIG_NAME}: hardwareProfile auto -> {perfil}")
        elif current not in ("auto", perfil):  # an earlier choice: never overwritten without being asked
            step.data["profileKept"] = [current, perfil]
    folders = [ws.input, ws.jobs, ws.output, ws.profiles, ws.state, *(ws.assets / sub for sub in ASSET_DIRS)]
    missing += [str(d.relative_to(ws.root).as_posix()) for d in folders if not d.is_dir()]
    if project_claude_md().exists() and not (ws.root / "CLAUDE.md").exists():
        missing.append("CLAUDE.md")
    if missing:
        step.status, step.detail, step.items = MISSING, f"{len(missing)} missing", missing
        step.fix = "Run `visier install`."
    else:
        step.detail = "config, workspace folders and CLAUDE.md"
    return step


def packaged_claude_files() -> Iterator[Path]:
    """Relative paths of every file under agents/, commands/ and skills/ in the packaged .claude."""
    src = claude_dir()
    for sub in CLAUDE_SUBDIRS:
        base = src / sub
        if base.is_dir():
            for f in sorted(base.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store":
                    yield f.relative_to(src)


@dataclass
class ClaudePlan:
    """What an install would do with the packaged agents, commands and skills (spec 016).

    Per file, with P = sha256 of the packaged file, C = of the project's copy and M = of what the manifest says
    was installed:  no copy -> add;  C == P -> identical;  C == M -> update (you did not touch it, the package
    moved on);  otherwise -> edited by you: kept, and the new version goes next to it as <file>.new."""

    add: list[str] = field(default_factory=list)
    update: list[str] = field(default_factory=list)
    edited: list[str] = field(default_factory=list)
    overwritten: list[str] = field(default_factory=list)  # edited, replaced because of --overwrite-edited
    identical: list[str] = field(default_factory=list)
    new_wanted: list[str] = field(default_factory=list)  # edited files that have a newer packaged version
    new_missing: list[str] = field(default_factory=list)  # ... whose <file>.new is absent or outdated
    stale_new: list[str] = field(default_factory=list)  # <file>.new copies that are now redundant
    gone: list[str] = field(default_factory=list)  # installed once, no longer shipped, still on disk
    manifest: dict[str, str] = field(default_factory=dict)  # what the manifest says after this run
    manifest_dirty: bool = False

    @property
    def pending(self) -> bool:
        writes = self.add + self.update + self.overwritten + self.new_missing + self.stale_new
        return bool(writes) or self.manifest_dirty

    @property
    def total(self) -> int:
        return len(self.add + self.update + self.edited + self.overwritten + self.identical)


def read_manifest(dst: Path) -> tuple[str | None, dict[str, str]]:
    """(visier version, {file: sha256 of the file as installed}); empty when there is no usable manifest."""
    f = dst / MANIFEST_NAME
    if not f.is_file():
        return None, {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        files = {str(k): str(v) for k, v in data.get("files", {}).items()}
        return str(data.get("visierVersion")), files
    except (ValueError, AttributeError):
        return None, {}  # unreadable: same as no manifest, so nothing is overwritten


def claude_plan(ws: Workspace, *, overwrite_edited: bool = False) -> ClaudePlan:
    src, dst = claude_dir(), ws.root / ".claude"
    version, installed = read_manifest(dst)
    plan = ClaudePlan()
    shipped = set()
    for rel in packaged_claude_files():
        key = rel.as_posix()
        shipped.add(key)
        wanted = sha256(src / rel)
        copy = dst / rel
        sidecar = dst / f"{rel.as_posix()}{NEW_SUFFIX}"
        has_new = sidecar.is_file()
        if not copy.is_file():
            plan.add.append(key)
            plan.manifest[key] = wanted
            continue
        have = sha256(copy)
        if have == wanted:
            plan.identical.append(key)
            plan.manifest[key] = wanted
        elif installed.get(key) == have:
            plan.update.append(key)
            plan.manifest[key] = wanted
        elif overwrite_edited:
            plan.overwritten.append(key)
            plan.manifest[key] = wanted
        else:
            plan.edited.append(key)
            if key in installed:
                plan.manifest[key] = installed[key]  # keep recording what we installed
            if installed.get(key) != wanted:  # the package changed since (or we cannot know): offer the new one
                plan.new_wanted.append(key)
                if not has_new or sha256(sidecar) != wanted:
                    plan.new_missing.append(key)
            continue
        if has_new and sha256(sidecar) == wanted:
            plan.stale_new.append(key)
    for key, digest in installed.items():
        if key not in shipped and (dst / key).is_file():
            plan.gone.append(key)
            plan.manifest[key] = digest
    plan.manifest_dirty = not (dst / MANIFEST_NAME).is_file() or plan.manifest != installed or version != __version__
    return plan


def claude_step(plan: ClaudePlan, *, done: bool = False) -> Step:
    """The `claude-files` step for a plan. `done` is the state after the plan was carried out."""
    step = Step("claude-files", required=True)
    saved = plan.new_wanted if done else [f for f in plan.new_wanted if f not in plan.new_missing]
    step.data = {
        "added": plan.add,
        "updated": plan.update,
        "overwritten": plan.overwritten,
        "kept": plan.edited,
        "newSaved": saved,
        "noLongerShipped": plan.gone,
    }
    if done:
        parts = [(len(plan.add), "added"), (len(plan.update), "updated"), (len(plan.overwritten), "overwritten")]
        did = [f"{n} {word}" for n, word in parts if n]
        step.status = INSTALLED
        step.detail = ", ".join(did) if did else "manifest updated"
        return step
    if plan.add or plan.update:
        todo = [f"{len(plan.add)} missing" if plan.add else "", f"{len(plan.update)} to update" if plan.update else ""]
        step.status, step.fix = MISSING, "Run `visier install`."
        step.detail = ", ".join(t for t in todo if t)
    else:
        kept = f", {len(plan.edited)} edited by you" if plan.edited else ""
        step.detail = f"{plan.total} files{kept}"
    return step


def check_claude(ws: Workspace) -> Step:
    """Agents, commands and skills. Files you edited are kept, so they are not a problem."""
    if claude_dir().resolve() == (ws.root / ".claude").resolve():
        return Step("claude-files", required=True, detail="this is the Visier checkout itself")
    return claude_step(claude_plan(ws))


def check_gsap_skills(ws: Workspace) -> Step:
    step = Step("gsap-skills")
    absent = [n for n in GSAP_SKILLS if not (ws.root / ".claude" / "skills" / n).is_dir()]
    if absent:
        step.status, step.detail, step.items = MISSING, f"missing {', '.join(absent)}", absent
        step.fix = "Run `visier install` (needs git and network; optional)."
    else:
        step.detail = ", ".join(GSAP_SKILLS)
    return step


def _locked_versions() -> dict[str, str]:
    """Versions the motion runtime must have: package-lock.json, or package.json when there is no lockfile."""
    lock = motion_dir() / "package-lock.json"
    if lock.exists():
        packages = json.loads(lock.read_text(encoding="utf-8")).get("packages", {})
        found = {p: packages.get(f"node_modules/{p}", {}).get("version") for p in MOTION_PACKAGES}
        return {p: v for p, v in found.items() if v}
    deps = json.loads((motion_dir() / "package.json").read_text(encoding="utf-8")).get("dependencies", {})
    return {p: str(deps[p]) for p in MOTION_PACKAGES if p in deps}


def check_motion() -> Step:
    step = Step("motion")
    if not exe.resolve_exe("npm"):
        step.status, step.detail = SKIPPED, "npm not found (editing still works)"
        step.fix = "Motion graphics need Node.js 22+ with npm (https://nodejs.org)."
        return step
    if machine._node_major() < 22:
        step.status, step.detail = SKIPPED, "Node.js 22+ not found (editing still works)"
        step.fix = "Motion graphics need Node.js 22+ (https://nodejs.org)."
        return step
    wanted = _locked_versions()
    problems = []
    for pkg, version in wanted.items():
        manifest = motion_dir() / "node_modules" / pkg / "package.json"
        if not manifest.is_file():
            problems.append(f"{pkg} not installed")
            continue
        have = json.loads(manifest.read_text(encoding="utf-8")).get("version")
        if have != version:
            problems.append(f"{pkg} {have} (lockfile wants {version})")
    if problems:
        step.status, step.detail, step.items = MISSING, "; ".join(problems), problems
        step.fix = "Run `visier install`."
    else:
        step.detail = ", ".join(f"{p} {v}" for p, v in wanted.items())
    return step


def whisper_cached(model: str) -> bool:
    """Whether faster-whisper's model is already in the Hugging Face cache. Never downloads."""
    from faster_whisper.utils import download_model

    try:
        download_model(model, local_files_only=True)
    except Exception:  # not cached (or unreadable cache): treat as absent
        return False
    return True


def whisper_download(model: str) -> None:
    from faster_whisper.utils import download_model

    download_model(model)


def transcription_model(ws: Workspace, perfil: str | None) -> str:
    """The model of the profile in force: --perfil, then hardwareProfile in the config, then the detected one."""
    profile, _source = machine.resolve_profile(perfil, config_profile(ws), machine.detected_profile())
    return machine.PROFILE_MODELS[profile]


def check_whisper_model(ws: Workspace, perfil: str | None) -> Step:
    step = Step("whisper-model")
    if not machine._python_module("faster_whisper"):
        step.status, step.detail = SKIPPED, "faster-whisper not installed"
        step.fix = "pip install 'visier[transcribe]' (or provide subtitles next to the video)."
        return step
    model = transcription_model(ws, perfil)
    if whisper_cached(model):
        step.detail = f"'{model}' {MSG_IN_CACHE}"
    else:
        step.status, step.detail, step.fix = MISSING, f"'{model}' not in cache", "Run `visier install`."
    return step


def doctor_checks(ws: Workspace, perfil: str | None = None) -> list[dict[str, Any]]:
    """The same checks as `visier install --check`, in the shape `visier doctor` prints. All optional there."""
    out = []
    steps = (
        check_project(ws, perfil),
        check_claude(ws),
        check_motion(),
        check_gsap_skills(ws),
        check_whisper_model(ws, perfil),
    )
    for step in steps:
        out.append(
            {
                "name": step.name,
                "ok": step.status in (OK, INSTALLED),  # a skipped step shows as "--" with its fix
                "detail": step.detail,
                "fix": step.fix if step.status != OK else "",
                "optional": True,
            }
        )
    return out


# Actions ----------------------------------------------------------------------------------------------


def _ensure_project(ws: Workspace, perfil: str | None) -> tuple[str, str]:
    ws.ensure()
    cfg = ws.root / CONFIG_NAME
    if not cfg.exists():
        write_json(cfg, {"platform": DEFAULTS["platform"], "hardwareProfile": perfil or "auto"})
    elif perfil and perfil != "auto" and config_profile(ws) == "auto":
        raw = json.loads(cfg.read_text(encoding="utf-8"))
        raw["hardwareProfile"] = perfil  # only while it is still "auto": an earlier choice is not overwritten
        write_json(cfg, raw)
    claude_md = project_claude_md()
    if claude_md.exists() and not (ws.root / "CLAUDE.md").exists():
        shutil.copy(claude_md, ws.root / "CLAUDE.md")
    return INSTALLED, "config, workspace folders and CLAUDE.md"


def sync_claude(ws: Workspace, plan: ClaudePlan) -> None:
    """Carry out a plan. Files you edited are never touched: their new version is saved as <file>.new."""
    src, dst = claude_dir(), ws.root / ".claude"
    for key in plan.add + plan.update + plan.overwritten:
        (dst / key).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / key, dst / key)
    for key in plan.new_missing:
        shutil.copy2(src / key, dst / f"{key}{NEW_SUFFIX}")
    for key in plan.stale_new:
        (dst / f"{key}{NEW_SUFFIX}").unlink(missing_ok=True)
    if plan.manifest_dirty:  # last, and atomically: an interrupted run leaves a manifest that only under-claims
        write_json(dst / MANIFEST_NAME, {"visierVersion": __version__, "files": dict(sorted(plan.manifest.items()))})


def install_gsap_skills(dst: Path) -> tuple[str, str]:
    """Official GreenSock skills (MIT) used by tool-gsap. Returns (status, detail)."""
    if not exe.resolve_exe("git"):
        return SKIPPED, "git not found"
    with tempfile.TemporaryDirectory() as tmp:
        proc = exe.run_exe(["git", "clone", "-q", "--depth", "1", GSAP_SKILLS_REPO, tmp], timeout=120)
        if proc.returncode != 0:
            return SKIPPED, "could not reach GitHub"
        for name in GSAP_SKILLS:
            src = Path(tmp) / "skills" / name
            if src.is_dir():
                shutil.copytree(src, dst / name, dirs_exist_ok=True)
        lic = Path(tmp) / "LICENSE"
        if lic.exists():
            for name in GSAP_SKILLS:
                if (dst / name).is_dir():
                    shutil.copy(lic, dst / name / "LICENSE")
    return INSTALLED, f"{', '.join(GSAP_SKILLS)} (MIT, greensock/gsap-skills)"


def install_motion() -> tuple[str, str]:
    npm = exe.resolve_exe("npm")  # npm.cmd on Windows: a bare "npm" is not found there
    if not npm:
        return SKIPPED, "npm not found"
    lock = motion_dir() / "package-lock.json"
    cmd = [npm, "ci" if lock.exists() else "install", "--no-audit", "--no-fund"]
    env = dict(os.environ, HYPERFRAMES_NO_TELEMETRY="1", DO_NOT_TRACK="1")
    proc = exe.run_exe(cmd, cwd=motion_dir(), env=env, timeout=900)
    if proc.returncode != 0:
        shown = " ".join(cmd[1:])
        return FAILED, f"`npm {shown}` exited with code {proc.returncode}: {proc.stderr[-300:].strip()}"
    return INSTALLED, "HyperFrames, Anime.js, GSAP"


def describe_error(exc: BaseException) -> str:
    """One readable line for a failed step: what happened and, for tools, the command."""
    if isinstance(exc, VisierError):
        command = exc.details.get("command")
        return exc.message if not command or command in exc.message else f"{exc.message} (command: {command})"
    return f"{type(exc).__name__}: {exc}"


def run(
    ws: Workspace,
    *,
    check_only: bool = False,
    force: bool = False,
    perfil: str | None = None,
    skip_models: bool = False,
    skip_gsap_skills: bool = False,
    overwrite_edited: bool = False,
    progress: Progress | None = None,
    on_error: Callable[[BaseException], None] | None = None,
) -> dict[str, Any]:
    """Check every step and, unless `check_only`, do what is missing (or everything with `force`).

    A step that raises (a tool that cannot start, a timeout, a permission error) is reported as `failed` with the
    message and the command, and the other steps still run. `on_error` receives the exception, for --debug."""
    say = progress or (lambda _msg: None)
    steps: list[Step] = []
    warnings = [CHECKOUT_WARNING] if is_visier_checkout(ws.root) else []
    for warning in warnings:
        say(f"! {warning}")

    def todo(step: Step) -> bool:
        return step.status == MISSING or (force and step.status != SKIPPED)

    def announce(step: Step) -> None:
        say(f"→ {MSG_INSTALLING} {step.name}")

    def fail(step: Step, exc: Exception) -> Step:
        step.status, step.detail, step.items = FAILED, describe_error(exc), []
        step.fix = exc.fix if isinstance(exc, VisierError) else ""
        if on_error:
            on_error(exc)
        return step

    def checked(name: str, required: bool, check: Callable[[], Step]) -> Step:
        try:
            return check()
        except Exception as exc:
            return fail(Step(name, required=required), exc)

    def attempt(step: Step, action: Callable[[], tuple[str, str]]) -> None:
        announce(step)
        try:
            step.status, step.detail = action()
            step.items, step.fix = [], ""
        except Exception as exc:
            fail(step, exc)

    steps.append(checked("ffmpeg", True, check_ffmpeg))  # a system package: install.sh / install.ps1 install it

    project = checked("project", True, lambda: check_project(ws, perfil))
    if "profileKept" in project.data:
        current, wanted = project.data["profileKept"]
        say(f"! {CONFIG_NAME} keeps hardwareProfile '{current}'; --perfil {wanted} was not applied (edit the file).")
    if not check_only and todo(project):
        attempt(project, lambda: _ensure_project(ws, perfil))
    steps.append(project)
    # A --perfil that was not applied (the config keeps an earlier choice) does not pick the model either:
    # `visier ingest` will read the config, so that is the model worth downloading.
    model_profile = None if "profileKept" in project.data else perfil

    try:
        if claude_dir().resolve() == (ws.root / ".claude").resolve():
            claude = check_claude(ws)  # the Visier checkout itself: nothing to copy
        else:
            plan = claude_plan(ws, overwrite_edited=overwrite_edited and not check_only)
            claude = claude_step(plan)
            if not check_only and plan.pending:
                announce(claude)
                sync_claude(ws, plan)
                claude = claude_step(plan, done=True)
    except Exception as exc:
        claude = fail(Step("claude-files", required=True), exc)
    steps.append(claude)

    gsap = Step("gsap-skills", status=SKIPPED, detail="--skip-gsap-skills")
    if not skip_gsap_skills:
        gsap = checked("gsap-skills", False, lambda: check_gsap_skills(ws))
        if not check_only and todo(gsap):
            attempt(gsap, lambda: install_gsap_skills(ws.root / ".claude" / "skills"))
    steps.append(gsap)

    motion = checked("motion", False, check_motion)
    if not check_only and todo(motion):
        attempt(motion, install_motion)
    steps.append(motion)

    model = Step("whisper-model", status=SKIPPED, detail="--skip-models")
    if not skip_models:
        model = checked("whisper-model", False, lambda: check_whisper_model(ws, model_profile))
        if not check_only and todo(model):

            def download() -> tuple[str, str]:
                name = transcription_model(ws, model_profile)
                whisper_download(name)
                return INSTALLED, f"downloaded '{name}'"

            attempt(model, download)
    steps.append(model)

    return {
        "check": check_only,
        "force": force,
        "ok": all(s.satisfied or not s.required for s in steps),
        "failed": [s.name for s in steps if s.status == FAILED],
        "warnings": warnings,
        "steps": [s.to_dict() for s in steps],
    }


def _file_notes(data: dict[str, list[str]], *, check: bool) -> list[str]:
    """Per-file lines for the claude-files step. What a plan would do (--check) or what the run did."""
    saved = set(data.get("newSaved", []))
    notes = [f"{MSG_UPDATE_AVAILABLE if check else MSG_UPDATED}: {f}" for f in data.get("updated", [])]
    notes += [f"{MSG_OVERWRITTEN}: {f}" for f in data.get("overwritten", [])]
    for f in data.get("kept", []):
        tail = f" — new version saved as {f}{NEW_SUFFIX}" if f in saved else ""
        notes.append(f"{MSG_KEPT}: {f}{tail}")
    notes += [f"{MSG_NOT_SHIPPED}: {f}" for f in data.get("noLongerShipped", [])]
    return notes


ASCII_MARKS = {"✓": "OK", "→": "->", "✗": "x"}


def can_encode(text: str, encoding: str | None) -> bool:
    """Whether a stream with this encoding can print `text` (Windows consoles often use cp1252)."""
    try:
        text.encode(encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def format_steps(report: dict[str, Any], *, ascii_only: bool = False) -> str:
    """One line per step: ✓ fine (already there or done now), → missing, - skipped, ✗ failed.

    `ascii_only` swaps the symbols for OK, -> and x, for terminals that cannot print them."""
    lines = []
    for s in report["steps"]:
        status, name, detail = s["status"], s["name"], s["detail"]
        if status == OK:
            mark, text = "✓", f"{MSG_ALREADY} ({detail})" if detail else MSG_ALREADY
        elif status == INSTALLED:
            mark, text = "✓", f"installed ({detail})"
        elif status == MISSING:
            mark, text = "→", f"missing ({detail})"
        elif status == SKIPPED:
            mark, text = "-", f"skipped ({detail})"
        else:
            mark, text = "✗", detail
        lines.append(f"{ASCII_MARKS.get(mark, mark) if ascii_only else mark} {name}: {text}")
        notes = _file_notes(s["data"], check=report["check"]) if name == "claude-files" else []
        if "profileKept" in s["data"]:
            kept_profile, flag = s["data"]["profileKept"]
            notes.append(f"hardwareProfile stays '{kept_profile}' (--perfil {flag} not applied)")
        notes += [f"- {item}" for item in s["items"]] if status == MISSING else []
        lines += [f"    {n}" for n in notes[:12]]
        if len(notes) > 12:
            lines.append(f"    ... and {len(notes) - 12} more")
        if s["fix"] and status in (MISSING, SKIPPED, FAILED):
            lines.append(f"    Fix: {s['fix']}")
    return "\n".join(lines)
