"""Workspace layout, input grouping into packages and job folders (spec 001, ADR 0012, ADR 0013)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .errors import ReadOnlyViolation, VisierError

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
SUBTITLE_EXT = {".srt", ".vtt", ".ass", ".ssa"}
SCRIPT_EXT = {".txt", ".md", ".docx", ".pdf"}
SCRIPT_SUFFIXES = (".roteiro", ".script")

ASSET_DIRS = ("marca", "marca/logos", "fontes", "imagens", "broll", "overlays", "lottie", "musica", "sfx", "luts")


@dataclass
class Workspace:
    root: Path

    @property
    def ws(self) -> Path:
        return self.root / "workspace"

    @property
    def input(self) -> Path:
        return self.ws / "input"

    @property
    def assets(self) -> Path:
        return self.ws / "assets"

    @property
    def jobs(self) -> Path:
        return self.ws / "jobs"

    @property
    def output(self) -> Path:
        return self.ws / "output"

    @property
    def profiles(self) -> Path:
        return self.ws / "profiles"

    @property
    def state(self) -> Path:
        """Catalogues, thumbnails and search indexes; keeps assets/ untouched."""
        return self.ws / ".visier"

    def ensure(self) -> None:
        for d in (self.input, self.jobs, self.output, self.profiles, self.state):
            d.mkdir(parents=True, exist_ok=True)
        for sub in ASSET_DIRS:
            (self.assets / sub).mkdir(parents=True, exist_ok=True)

    def rel(self, path: Path) -> str:
        """Path relative to workspace/, as stored in timelines and catalogues."""
        return path.resolve().relative_to(self.ws.resolve()).as_posix()

    def resolve(self, rel: str) -> Path:
        path = (self.ws / rel).resolve()
        if self.ws.resolve() not in path.parents:
            raise VisierError("bad_path", f"Path escapes the workspace: {rel}", "Use paths inside workspace/.")
        return path

    def assert_writable(self, path: Path) -> None:
        """Agents and the engine may only write in jobs/, output/, profiles/ and .visier/ (ADR 0012)."""
        resolved = path.resolve()
        allowed = [self.jobs, self.output, self.profiles, self.state]
        if not any(resolved == a.resolve() or a.resolve() in resolved.parents for a in allowed):
            raise ReadOnlyViolation(
                "read_only",
                f"Refusing to write outside jobs/, output/, profiles/ or .visier/: {path}",
                "Originals in input/ and assets/ are read-only; write a copy under the job's cache.",
            )


def find_root(start: Path) -> Path:
    """Walk up from `start` to the folder holding visier.config.json or workspace/."""
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / "visier.config.json").exists() or (candidate / "workspace").is_dir():
            return candidate
    return current


def file_hash(path: Path, *, quick: bool = True) -> str:
    """sha256 of the file. `quick` hashes size + first/last 4 MiB, enough to key caches of large videos."""
    h = hashlib.sha256()
    size = path.stat().st_size
    with path.open("rb") as fh:
        if not quick or size <= 8 * 1024 * 1024:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        else:
            h.update(str(size).encode())
            h.update(fh.read(4 * 1024 * 1024))
            fh.seek(-4 * 1024 * 1024, 2)
            h.update(fh.read())
    return "sha256:" + h.hexdigest()


def classify(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in SUBTITLE_EXT:
        return "subtitle"
    if ext in SCRIPT_EXT:
        return "script"
    return None


def base_name(path: Path) -> str:
    """aula3.roteiro.md -> aula3; aula3.pt.srt -> aula3; aula3.mp4 -> aula3."""
    name = path.name
    stem = name[: -len(path.suffix)] if path.suffix else name
    for suffix in SCRIPT_SUFFIXES:
        if stem.lower().endswith(suffix):
            stem = stem[: -len(suffix)]
    stem = re.sub(r"\.[a-z]{2}(-[A-Za-z]{2})?$", "", stem)  # language tag on subtitles
    return stem


@dataclass
class Package:
    """A group of inputs that becomes one job."""

    name: str
    videos: list[Path] = field(default_factory=list)
    subtitles: list[Path] = field(default_factory=list)
    scripts: list[Path] = field(default_factory=list)

    @property
    def mode(self) -> str:
        if self.videos:
            if self.subtitles and self.scripts:
                return "edit+subtitle+script"
            if self.subtitles:
                return "edit+subtitle"
            if self.scripts:
                return "edit+script"
            return "edit"
        if self.scripts:
            return "preproduction"
        return "subtitle-only"

    @property
    def problems(self) -> list[str]:
        issues = []
        if len(self.videos) > 1 and self.subtitles:
            issues.append("Several videos and a subtitle in the same package: say which video the subtitle belongs to.")
        if len(self.subtitles) > 1:
            issues.append("More than one subtitle in the package: say which one to use.")
        if len(self.scripts) > 1:
            issues.append("More than one script in the package: say which one to use.")
        if self.mode == "subtitle-only":
            issues.append("Only a subtitle was found; add the video it belongs to.")
        return issues

    def to_dict(self, ws: Workspace) -> dict[str, Any]:
        return {
            "name": self.name,
            "mode": self.mode,
            "videos": [ws.rel(p) for p in self.videos],
            "subtitles": [ws.rel(p) for p in self.subtitles],
            "scripts": [ws.rel(p) for p in self.scripts],
            "problems": self.problems,
        }


def _add(pkg: Package, path: Path) -> None:
    kind = classify(path)
    if kind == "video":
        pkg.videos.append(path)
    elif kind == "subtitle":
        pkg.subtitles.append(path)
    elif kind == "script":
        pkg.scripts.append(path)


def loose_videos(ws: Workspace) -> list[Path]:
    """Videos lying directly in input/ (not in a subfolder). Each base name becomes its own package."""
    if not ws.input.exists():
        return []
    return sorted(
        e for e in ws.input.iterdir() if e.is_file() and not e.name.startswith(".") and classify(e) == "video"
    )


def input_hints(ws: Workspace) -> list[str]:
    """Short tips about how the files in input/ are laid out."""
    loose = loose_videos(ws)
    if len(loose) < 2:
        return []
    shown = ", ".join(p.name for p in loose[:5]) + (", ..." if len(loose) > 5 else "")
    return [
        f"{len(loose)} videos are loose in workspace/input/ ({shown}), so each one is its own package. "
        "To edit them together as one project, put them in a subfolder, for example workspace/input/my-project/."
    ]


def scan_inputs(ws: Workspace) -> list[Package]:
    """Subfolders of input/ are packages; loose files are grouped by base name (spec 001)."""
    packages: dict[str, Package] = {}
    if not ws.input.exists():
        return []
    for entry in sorted(ws.input.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            pkg = Package(name=entry.name)
            for f in sorted(entry.rglob("*")):
                if f.is_file() and not f.name.startswith("."):
                    _add(pkg, f)
            if pkg.videos or pkg.scripts or pkg.subtitles:
                packages[f"dir:{entry.name}"] = pkg
        elif entry.is_file() and classify(entry):
            key = base_name(entry)
            pkg = packages.setdefault(f"file:{key}", Package(name=key))
            _add(pkg, entry)
    for pkg in packages.values():
        pkg.videos.sort()
    return list(packages.values())


def _existing_path(ws: Workspace, target: str) -> Path | None:
    """`target` as a path: relative to the project folder first (the paths in the docs), then to where it runs."""
    for candidate in (ws.root / target, Path(target)):
        if candidate.exists():
            return candidate.resolve()
    return None


def find_package(ws: Workspace, target: str) -> Package:
    """Accept a package name, a path to any file of the package, a package's folder or, when there is only one
    package, the input folder itself."""
    packages = scan_inputs(ws)
    path = _existing_path(ws, target)
    for pkg in packages:
        if pkg.name == target:
            return pkg
        for m in [*pkg.videos, *pkg.subtitles, *pkg.scripts]:
            if (path is not None and m.resolve() == path) or m.name == target:
                return pkg
    names = [p.name for p in packages]
    if path is not None and path.is_dir():
        if path == ws.input.resolve() and len(packages) == 1:
            return packages[0]
        if path == ws.input.resolve() and packages:
            raise VisierError(
                "input_ambiguous",
                f"workspace/{ws.rel(path)} holds {len(packages)} packages ({', '.join(names)}): which one do you mean?",
                f"Name one of them, for example `{names[0]}`. `visier status` lists them.",
                {"packages": names},
            )
        for pkg in packages:
            if (ws.input / pkg.name).resolve() == path:
                return pkg
    raise VisierError(
        "input_not_found",
        f"No input package matches '{target}'.",
        f"Use one of the package names shown by `visier status`: {', '.join(names)}."
        if names
        else "Put the files in workspace/input/, then run `visier status` to see the package names.",
        {"packages": names},
    )


def job_id_for(pkg: Package) -> str:
    members = sorted(str(p.name) + str(p.stat().st_size) for p in [*pkg.videos, *pkg.subtitles, *pkg.scripts])
    digest = hashlib.sha1("|".join(members).encode()).hexdigest()[:6]
    slug = re.sub(r"[^a-z0-9]+", "-", pkg.name.lower()).strip("-") or "job"
    return f"{date.today().isoformat()}-{slug}-{digest}"


def find_existing_job(ws: Workspace, pkg: Package) -> Path | None:
    """Reopening the same material reuses its job (and cache)."""
    suffix = job_id_for(pkg).split("-", 3)[-1]
    if not ws.jobs.exists():
        return None
    for d in sorted(ws.jobs.iterdir(), reverse=True):
        if d.is_dir() and d.name.endswith(suffix) and (d / "job.json").exists():
            return d
    return None
