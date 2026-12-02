"""`visier install` is idempotent (spec 016). npm, git and the Whisper download are faked: no network, no Node."""

from __future__ import annotations

import hashlib
import json
import os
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
            if name.startswith("/fake/"):  # already resolved, as shutil.which does for an existing path
                return name
            return f"/fake/{name}" if name in ("npm", "git") else real_which(name, *a, **k)

        def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            tool = Path(cmd[0]).name  # the code runs tools by their resolved path, here /fake/npm
            self.calls.append([tool, *cmd[1:]])
            if tool == "npm":  # what `npm ci` leaves behind
                for name, version in LOCKED.items():
                    manifest = motion / "node_modules" / name / "package.json"
                    manifest.parent.mkdir(parents=True, exist_ok=True)
                    manifest.write_text(json.dumps({"version": version}), encoding="utf-8")
            elif tool == "git":  # a clone of greensock/gsap-skills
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

    def ship(self, rel: str, text: str) -> None:
        """A new release of the package changes (or adds) one of its files."""
        f = self.pkg / "claude" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    def mine(self, rel: str) -> Path:
        return self.root / ".claude" / rel

    def manifest(self) -> dict[str, Any]:
        return json.loads(self.mine(".visier-manifest.json").read_text(encoding="utf-8"))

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
    assert claude["status"] == "installed" and claude["data"]["kept"] == ["agents/director.md"]
    assert env.calls == [], "only the missing file needed work"

    third = env.install(capsys)  # now nothing is missing, and the edit is still listed as kept
    assert by_name(third)["claude-files"]["status"] == "ok"
    assert by_name(third)["claude-files"]["data"]["kept"] == ["agents/director.md"]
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
    assert steps["claude-files"]["data"]["kept"] == ["agents/director.md"]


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


# Updates from a newer package: the manifest tells what you edited from what you did not (spec 016) ------------


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_manifest_records_the_hash_and_the_version_of_what_was_installed(env: Env, capsys):
    from visier import __version__

    env.install(capsys)
    manifest = env.manifest()
    assert manifest["visierVersion"] == __version__
    assert set(manifest["files"]) == set(PACKAGED)
    assert all(manifest["files"][rel] == digest(env.mine(rel)) for rel in PACKAGED)
    assert not list((env.root / ".claude").glob(".visier-manifest.json.*")), "no temp file left behind"


def test_an_upgrade_updates_files_you_did_not_edit(env: Env, capsys):
    env.install(capsys)
    env.ship("agents/director.md", "director v2\n")
    env.ship("commands/editar.md", "editar v2\n")
    env.mine("commands/editar.md").write_text("editar, my way\n", encoding="utf-8")  # this one is edited
    env.calls.clear()

    report = env.install(capsys)

    assert env.mine("agents/director.md").read_text(encoding="utf-8") == "director v2\n"
    assert env.manifest()["files"]["agents/director.md"] == digest(env.mine("agents/director.md"))
    claude = by_name(report)["claude-files"]
    assert claude["status"] == "installed" and claude["data"]["updated"] == ["agents/director.md"]
    assert env.calls == [], "an upgrade of agents does not rerun npm or git"

    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    assert "updated:" not in capsys.readouterr().out, "nothing left to update the next time"


def test_the_human_output_says_which_files_were_updated(env: Env, capsys):
    env.install(capsys)
    env.ship("agents/director.md", "director v2\n")
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    out = capsys.readouterr().out
    assert "✓ claude-files: installed (1 updated)" in out
    assert "    updated: agents/director.md" in out


def test_an_edited_file_stays_and_the_new_version_is_saved_next_to_it(env: Env, capsys):
    env.install(capsys)
    installed = digest(env.mine("agents/director.md"))  # as installed (the bytes depend on the platform's newlines)
    env.mine("agents/director.md").write_text("director, my way\n", encoding="utf-8")
    env.ship("agents/director.md", "director v2\n")

    report = env.install(capsys)

    assert env.mine("agents/director.md").read_text(encoding="utf-8") == "director, my way\n", "original intact"
    assert env.mine("agents/director.md.new").read_text(encoding="utf-8") == "director v2\n"
    claude = by_name(report)["claude-files"]
    assert claude["data"]["kept"] == ["agents/director.md"] and claude["data"]["newSaved"] == ["agents/director.md"]
    assert env.manifest()["files"]["agents/director.md"] == installed, "still says what was installed: still edited"

    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    out = capsys.readouterr().out
    assert "kept (edited by you): agents/director.md — new version saved as agents/director.md.new" in out


def test_an_edited_file_without_a_newer_package_version_gets_no_new_file(env: Env, capsys):
    env.install(capsys)
    env.mine("agents/director.md").write_text("director, my way\n", encoding="utf-8")
    report = env.install(capsys)
    assert not env.mine("agents/director.md.new").exists(), "the package has nothing new to offer for it"
    assert by_name(report)["claude-files"]["data"]["kept"] == ["agents/director.md"]


def test_without_a_manifest_nothing_is_overwritten(env: Env, capsys):
    """An install from before the manifest existed: a file that differs counts as edited."""
    env.install(capsys)
    env.mine(".visier-manifest.json").unlink()
    env.mine("agents/director.md").write_text("old install, edited\n", encoding="utf-8")
    env.ship("commands/editar.md", "editar v2\n")  # differs from the project's copy; we cannot tell it is unedited

    report = env.install(capsys)

    assert env.mine("agents/director.md").read_text(encoding="utf-8") == "old install, edited\n"
    assert env.mine("commands/editar.md").read_text(encoding="utf-8") == "editar v1\n", "not overwritten"
    assert env.mine("agents/director.md.new").read_text(encoding="utf-8") == "director v1\n"
    assert env.mine("commands/editar.md.new").read_text(encoding="utf-8") == "editar v2\n"
    assert set(by_name(report)["claude-files"]["data"]["kept"]) == {"agents/director.md", "commands/editar.md"}
    # the new manifest only vouches for the files that are identical to the package
    assert set(env.manifest()["files"]) == {"skills/tool-x/SKILL.md", "skills/tool-x/ref/notes.md"}


def test_after_an_upgrade_a_second_run_writes_nothing(env: Env, capsys):
    env.install(capsys)
    env.mine("agents/director.md").write_text("mine\n", encoding="utf-8")
    env.ship("agents/director.md", "director v2\n")  # edited and newer: gets a .new
    env.ship("commands/editar.md", "editar v2\n")  # not edited: updated
    env.ship("skills/tool-x/extra.md", "added in v2\n")  # a new file
    env.install(capsys)
    env.calls.clear()
    before = env.snapshot()

    report = env.install(capsys)

    assert env.snapshot() == before, "no file written, no manifest rewritten, no .new rewritten"
    assert by_name(report)["claude-files"]["status"] == "ok"
    assert env.calls == []


def test_a_file_no_longer_shipped_is_listed_and_never_deleted(env: Env, capsys):
    env.install(capsys)
    (env.pkg / "claude" / "commands" / "editar.md").unlink()

    report = env.install(capsys)

    assert env.mine("commands/editar.md").read_text(encoding="utf-8") == "editar v1\n"
    assert by_name(report)["claude-files"]["data"]["noLongerShipped"] == ["commands/editar.md"]
    assert env.manifest()["files"]["commands/editar.md"], "still tracked while it is on disk"
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    assert "no longer shipped: commands/editar.md" in capsys.readouterr().out

    env.mine("commands/editar.md").unlink()  # once you delete it, it is forgotten
    env.install(capsys)
    assert "commands/editar.md" not in env.manifest()["files"]


def test_force_keeps_edited_files_and_their_new_version(env: Env, capsys):
    env.install(capsys)
    env.mine("agents/director.md").write_text("mine\n", encoding="utf-8")
    env.ship("agents/director.md", "director v2\n")
    env.install(capsys)

    env.install(capsys, "--force")

    assert env.mine("agents/director.md").read_text(encoding="utf-8") == "mine\n"
    assert env.mine("agents/director.md.new").read_text(encoding="utf-8") == "director v2\n"


def test_overwrite_edited_replaces_the_file_and_tidies_the_new_copy(env: Env, capsys):
    env.install(capsys)
    env.mine("agents/director.md").write_text("mine\n", encoding="utf-8")
    env.ship("agents/director.md", "director v2\n")
    env.install(capsys)
    assert env.mine("agents/director.md.new").exists()

    report = env.install(capsys, "--overwrite-edited")

    assert env.mine("agents/director.md").read_text(encoding="utf-8") == "director v2\n"
    assert not env.mine("agents/director.md.new").exists(), "the copy is redundant now"
    assert by_name(report)["claude-files"]["data"]["overwritten"] == ["agents/director.md"]
    assert env.manifest()["files"]["agents/director.md"] == digest(env.mine("agents/director.md"))


def test_check_with_a_pending_update_changes_nothing_and_asks_for_an_install(env: Env, capsys):
    env.install(capsys)
    env.ship("agents/director.md", "director v2\n")
    before = env.snapshot()
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        main(["--root", str(env.root), "install", "--check", "--perfil", "leve"])
    assert stop.value.code == 1
    out = capsys.readouterr().out
    assert "→ claude-files: missing (1 to update)" in out and "update available: agents/director.md" in out
    assert env.snapshot() == before


def test_an_interrupted_manifest_write_leaves_the_old_manifest_and_no_temp_file(
    env: Env, capsys, monkeypatch: pytest.MonkeyPatch
):
    env.install(capsys)
    old = env.mine(".visier-manifest.json").read_bytes()
    env.ship("agents/director.md", "director v2\n")

    def boom(*args: Any, **kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        main(["--json", "--root", str(env.root), "install", "--perfil", "leve"])
    report = json.loads(capsys.readouterr().out)
    monkeypatch.undo()

    assert stop.value.code == 1
    claude = by_name(report)["claude-files"]
    assert claude["status"] == "failed" and "disk full" in claude["detail"], "a step failure, not a traceback"
    assert env.mine(".visier-manifest.json").read_bytes() == old
    assert not list((env.root / ".claude").glob(".visier-manifest.json.*"))


def test_the_manifest_is_local_state_and_the_guide_says_you_need_not_commit_it():
    guide = (Path(__file__).resolve().parents[1] / "docs" / "pt-BR" / "guia-rapido.md").read_text(encoding="utf-8")
    assert ".claude/.visier-manifest.json" in guide and ".gitignore" in guide and ".new" in guide
    # it is bookkeeping, never part of what the package ships
    shipped = {p.name for p in (Path(installer.__file__).resolve().parents[2] / ".claude").rglob("*")}
    assert ".visier-manifest.json" not in shipped
