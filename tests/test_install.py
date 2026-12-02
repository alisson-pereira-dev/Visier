"""`visier install` is idempotent (spec 016). npm, git and the Whisper download are faked: no network, no Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from visier import ff, installer, machine
from visier.cli import main
from visier.workspace import Workspace

LOCKED = {"hyperframes": "0.10.4", "animejs": "4.5.0", "gsap": "3.14.2"}
PACKAGED = {
    "agents/director.md": "director v1\n",
    "commands/editar.md": "editar v1\n",
    "skills/tool-x/SKILL.md": "skill v1\n",
    "skills/tool-x/ref/notes.md": "notes v1\n",
}


class Env:
    """The installed package (claude/, motion/, project/CLAUDE.md) and a project folder, all in tmp_path."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.pkg = tmp_path / "pkg"
        self.root = tmp_path / "project"
        self.root.mkdir()
        for rel, text in PACKAGED.items():
            f = self.pkg / "claude" / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        (self.pkg / "project").mkdir()
        (self.pkg / "project" / "CLAUDE.md").write_text("producer rules\n", encoding="utf-8")
        motion = self.pkg / "motion"
        motion.mkdir()
        (motion / "package.json").write_text(json.dumps({"dependencies": LOCKED}), encoding="utf-8")
        packages = {f"node_modules/{n}": {"version": v} for n, v in LOCKED.items()}
        (motion / "package-lock.json").write_text(json.dumps({"packages": packages}), encoding="utf-8")

        self.calls: list[list[str]] = []
        self.downloads: list[str] = []
        self.model_cached = False
        real_which = shutil.which

        def which(name: str, *a: Any, **k: Any) -> str | None:
            return f"/fake/{name}" if name in ("npm", "git") else real_which(name, *a, **k)

        def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            self.calls.append(list(cmd))
            if cmd[0] == "npm":  # what `npm ci` leaves behind
                for name, version in LOCKED.items():
                    manifest = motion / "node_modules" / name / "package.json"
                    manifest.parent.mkdir(parents=True, exist_ok=True)
                    manifest.write_text(json.dumps({"version": version}), encoding="utf-8")
            elif cmd[0] == "git":  # a clone of greensock/gsap-skills
                for name in installer.GSAP_SKILLS:
                    skill = Path(cmd[-1]) / "skills" / name
                    skill.mkdir(parents=True, exist_ok=True)
                    (skill / "SKILL.md").write_text(f"{name}\n", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        def download(model: str) -> None:
            self.downloads.append(model)
            self.model_cached = True

        monkeypatch.setattr(installer, "claude_dir", lambda: self.pkg / "claude")
        monkeypatch.setattr(installer, "motion_dir", lambda: motion)
        monkeypatch.setattr(installer, "data_dir", lambda: self.pkg)
        monkeypatch.setattr(machine, "_node_major", lambda: 22)
        monkeypatch.setattr(machine, "_python_module", lambda name: True)
        monkeypatch.setattr(shutil, "which", which)
        monkeypatch.setattr(subprocess, "run", fake_run)
        monkeypatch.setattr(installer, "whisper_cached", lambda model: self.model_cached)
        monkeypatch.setattr(installer, "whisper_download", download)
        monkeypatch.setattr(ff, "has_tool", lambda name: True)
        monkeypatch.setattr(ff, "ffmpeg_version", lambda: "9.0.2")
        monkeypatch.setattr(ff, "has_filter", lambda name: True)

    def install(self, capsys: pytest.CaptureFixture[str], *flags: str) -> dict[str, Any]:
        capsys.readouterr()
        code = main(["--json", "--root", str(self.root), "install", "--perfil", "leve", *flags])
        assert code == 0
        return json.loads(capsys.readouterr().out)

    def snapshot(self) -> dict[str, tuple[bytes, int]]:
        """Every file in the project and the package folder with its bytes and mtime, plus the folders."""
        out: dict[str, tuple[bytes, int]] = {}
        for base in (self.root, self.pkg):
            for p in sorted(base.rglob("*")):
                out[str(p)] = (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else (b"<dir>", 0)
        return out

    def ran(self, tool: str) -> int:
        return sum(1 for c in self.calls if c[0] == tool)


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    return Env(tmp_path, monkeypatch)


def by_name(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {s["name"]: s for s in report["steps"]}


def test_first_install_does_every_step(env: Env, capsys):
    steps = by_name(env.install(capsys))
    assert steps["project"]["status"] == "installed"
    assert steps["claude-files"]["status"] == "installed"
    assert steps["gsap-skills"]["status"] == "installed"
    assert steps["motion"]["status"] == "installed"
    assert steps["whisper-model"]["status"] == "installed"
    assert steps["ffmpeg"]["status"] == "ok"
    assert env.ran("npm") == 1 and env.ran("git") == 1 and env.downloads == ["small"]
    assert (env.root / ".claude" / "skills" / "tool-x" / "ref" / "notes.md").read_text(encoding="utf-8") == "notes v1\n"
    assert (env.root / "CLAUDE.md").read_text(encoding="utf-8") == "producer rules\n"


def test_second_install_runs_nothing_and_overwrites_nothing(env: Env, capsys):
    env.install(capsys)
    env.calls.clear()
    env.downloads.clear()
    before = env.snapshot()

    report = env.install(capsys)

    assert env.calls == [], "no npm, no git clone"
    assert env.downloads == []
    assert env.snapshot() == before, "no file was written, not even with the same content"
    assert {s["status"] for s in report["steps"]} == {"ok"}
    assert report["ok"] is True


def test_a_file_you_edited_survives_a_second_install(env: Env, capsys):
    env.install(capsys)
    mine = env.root / ".claude" / "agents" / "director.md"
    mine.write_text("director, my way\n", encoding="utf-8")
    gone = env.root / ".claude" / "commands" / "editar.md"
    gone.unlink()
    env.calls.clear()

    report = env.install(capsys)

    assert mine.read_text(encoding="utf-8") == "director, my way\n"
    assert gone.read_text(encoding="utf-8") == "editar v1\n", "a missing file is copied back"
    claude = by_name(report)["claude-files"]
    assert claude["status"] == "installed" and claude["items"] == ["agents/director.md"]
    assert env.calls == [], "only the missing file needed work"

    third = env.install(capsys)  # now nothing is missing, and the edit is still listed as kept
    assert by_name(third)["claude-files"]["status"] == "ok"
    assert by_name(third)["claude-files"]["items"] == ["agents/director.md"]
    assert mine.read_text(encoding="utf-8") == "director, my way\n"


def test_kept_files_are_listed_in_the_human_output(env: Env, capsys):
    env.install(capsys)
    (env.root / ".claude" / "agents" / "director.md").write_text("mine\n", encoding="utf-8")
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    out = capsys.readouterr().out
    assert "kept (edited by you): agents/director.md" in out
    assert "✓ ffmpeg: already installed (version 9.0.2, libass ok)" in out


def test_check_changes_nothing_and_exits_1_when_a_required_step_is_missing(env: Env, capsys):
    before = env.snapshot()
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        main(["--json", "--root", str(env.root), "install", "--check"])
    assert stop.value.code == 1
    report = json.loads(capsys.readouterr().out)
    steps = by_name(report)
    assert steps["project"]["status"] == "missing" and steps["claude-files"]["status"] == "missing"
    assert report["check"] is True and report["ok"] is False
    assert env.snapshot() == before, "--check must not touch the disk"
    assert env.calls == [] and env.downloads == []
    assert not (env.root / "workspace").exists() and not (env.root / ".claude").exists()


def test_check_passes_after_an_install(env: Env, capsys):
    env.install(capsys)
    before = env.snapshot()
    assert main(["--json", "--root", str(env.root), "install", "--check"]) == 0
    assert env.snapshot() == before
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_check_does_not_fail_for_optional_steps(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    env.install(capsys, "--skip-models", "--skip-gsap-skills")
    shutil.rmtree(env.pkg / "motion" / "node_modules")  # motion is optional: reported, not fatal
    capsys.readouterr()
    assert main(["--json", "--root", str(env.root), "install", "--check"]) == 0
    steps = by_name(json.loads(capsys.readouterr().out))
    assert steps["motion"]["status"] == "missing"


def test_force_redoes_every_step_but_still_keeps_your_edits(env: Env, capsys):
    env.install(capsys)
    mine = env.root / ".claude" / "agents" / "director.md"
    mine.write_text("mine\n", encoding="utf-8")
    env.calls.clear()
    env.downloads.clear()

    steps = by_name(env.install(capsys, "--force"))

    assert env.ran("npm") == 1 and env.ran("git") == 1 and env.downloads == ["small"]
    assert steps["motion"]["status"] == "installed" and steps["gsap-skills"]["status"] == "installed"
    assert mine.read_text(encoding="utf-8") == "mine\n"
    assert steps["claude-files"]["items"] == ["agents/director.md"]


def test_motion_is_reinstalled_only_when_a_version_differs_from_the_lockfile(env: Env, capsys):
    env.install(capsys)
    env.calls.clear()
    gsap = env.pkg / "motion" / "node_modules" / "gsap" / "package.json"
    gsap.write_text(json.dumps({"version": "3.12.0"}), encoding="utf-8")

    steps = by_name(env.install(capsys))

    assert env.ran("npm") == 1
    assert steps["motion"]["status"] == "installed"
    assert json.loads(gsap.read_text(encoding="utf-8"))["version"] == LOCKED["gsap"]


def test_gsap_skills_already_there_skip_the_clone(env: Env, capsys):
    for name in installer.GSAP_SKILLS:
        (env.root / ".claude" / "skills" / name).mkdir(parents=True)
    steps = by_name(env.install(capsys))
    assert env.ran("git") == 0
    assert steps["gsap-skills"]["status"] == "ok"


def test_a_cached_whisper_model_is_not_downloaded_again(env: Env, capsys):
    env.model_cached = True
    steps = by_name(env.install(capsys))
    assert env.downloads == []
    assert steps["whisper-model"]["status"] == "ok" and "already in cache" in steps["whisper-model"]["detail"]


def test_install_reports_but_does_not_install_ffmpeg_without_libass(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(ff, "has_filter", lambda name: False)
    report = env.install(capsys)
    ffmpeg = by_name(report)["ffmpeg"]
    assert ffmpeg["status"] == "missing" and "ffmpeg-full" in ffmpeg["fix"]
    assert report["ok"] is False


def test_without_node_the_motion_step_is_skipped_not_failed(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(machine, "_node_major", lambda: 0)
    steps = by_name(env.install(capsys))
    assert steps["motion"]["status"] == "skipped" and env.ran("npm") == 0


def test_doctor_reuses_the_install_checks(env: Env, capsys):
    env.install(capsys)
    names = [c["name"] for c in installer.doctor_checks(Workspace(env.root))]
    assert names == ["project", "claude-files", "motion", "gsap-skills", "whisper-model"]
    assert all(c["ok"] and c["optional"] for c in installer.doctor_checks(Workspace(env.root)))


def test_output_falls_back_to_ascii_when_the_terminal_cannot_print_the_symbols(
    env: Env, monkeypatch: pytest.MonkeyPatch
):
    """Windows consoles often use cp1252, where ✓ raises UnicodeEncodeError."""
    import io
    import sys

    assert not installer.can_encode("✓", "cp1252") and installer.can_encode("✓", "utf-8")
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252", errors="strict", write_through=True))
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    out = raw.getvalue().decode("cp1252")
    assert "OK ffmpeg: already installed" in out and "✓" not in out
