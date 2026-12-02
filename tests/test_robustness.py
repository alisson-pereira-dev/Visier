"""Tools run by resolved path, a failing step shows no traceback, and one hardware profile rules (spec 016)."""

from __future__ import annotations

import contextlib
import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from visier import cli, exe, ff, installer, machine
from visier.cli import main
from visier.errors import MissingTool, VisierError

from .test_install import Env, by_name

WINDOWS = sys.platform == "win32"


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    return Env(tmp_path, monkeypatch)


def config_file(env: Env) -> Path:
    return env.root / "visier.config.json"


def set_config(env: Env, **values: Any) -> None:
    config_file(env).write_text(json.dumps(values), encoding="utf-8")


def read_config(env: Env) -> dict[str, Any]:
    return json.loads(config_file(env).read_text(encoding="utf-8"))


# External tools: resolved path --------------------------------------------------------------------------------


@pytest.mark.skipif(not WINDOWS, reason="npm is npm.cmd only on Windows")
def test_resolve_exe_returns_the_npm_cmd_path_on_windows():
    npm = exe.resolve_exe("npm")
    if npm is None:
        pytest.skip("npm is not installed here")
    assert Path(npm).suffix.lower() in (".cmd", ".bat", ".exe") and Path(npm).is_absolute()
    assert Path(npm).stem.lower() == "npm"


def _script_tool(directory: Path, name: str) -> None:
    """A tool that is a script: faketool.cmd on Windows (like npm), an executable shell script elsewhere."""
    if WINDOWS:
        (directory / f"{name}.cmd").write_text("@echo off\r\necho hello from %1\r\n", encoding="utf-8")
    else:
        f = directory / name
        f.write_text('#!/bin/sh\necho "hello from $1"\n', encoding="utf-8")
        f.chmod(0o755)


def test_run_exe_runs_a_script_tool_by_its_resolved_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _script_tool(tmp_path, "faketool")
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp_path), os.environ.get("PATH", "")]))
    assert exe.resolve_exe("faketool") is not None
    assert exe.run_exe(["faketool", "world"]).stdout.strip() == "hello from world"
    if WINDOWS:  # the bug: a bare name is not found, because CreateProcess does not try .cmd
        with pytest.raises(FileNotFoundError):
            subprocess.run(["faketool", "world"], capture_output=True)


def test_a_missing_tool_is_a_readable_error_not_a_file_not_found():
    with pytest.raises(MissingTool) as err:
        exe.run_exe(["definitely-not-a-tool-xyz"], fix="Install it.")
    assert err.value.code == "missing_tool" and err.value.fix == "Install it."


def test_run_exe_turns_os_errors_and_timeouts_into_visier_errors(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(shutil, "which", lambda name, *a, **k: f"/x/{name}")

    def broken(cmd: list[str], **kwargs: Any) -> None:
        raise PermissionError(13, "Permission denied", cmd[0])

    monkeypatch.setattr(subprocess, "run", broken)
    with pytest.raises(VisierError) as err:
        exe.run_exe(["npm", "ci"])
    assert err.value.code == "tool_failed_to_start" and err.value.details["command"] == "npm ci"

    def slow(cmd: list[str], **kwargs: Any) -> None:
        raise subprocess.TimeoutExpired(cmd, 120)

    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(VisierError) as err:
        exe.run_exe(["git", "clone"], timeout=120)
    assert err.value.code == "tool_timeout" and "120" in err.value.message


def test_ffmpeg_helpers_go_through_the_same_resolution(monkeypatch: pytest.MonkeyPatch):
    seen: list[list[str]] = []

    def fake(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "ffmpeg version 9.9\n", "")

    monkeypatch.setattr(shutil, "which", lambda name, *a, **k: rf"C:\bin\{name}.exe")
    monkeypatch.setattr(subprocess, "run", fake)
    ff.ffmpeg_version.cache_clear()
    try:
        assert ff.ffmpeg_version() == "9.9"
    finally:
        ff.ffmpeg_version.cache_clear()
    assert seen[0][0] == r"C:\bin\ffmpeg.exe"


# Steps that fail ---------------------------------------------------------------------------------------------


def break_tool(env: Env, monkeypatch: pytest.MonkeyPatch, tool: str, error: BaseException) -> None:
    fake = subprocess.run  # the Env's recorder

    def run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if Path(cmd[0]).name == tool:
            raise error
        return fake(cmd, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)


def test_a_file_not_found_becomes_a_failed_step_and_the_others_still_run(
    env: Env, capsys, monkeypatch: pytest.MonkeyPatch
):
    break_tool(env, monkeypatch, "npm", FileNotFoundError(2, "The system cannot find the file specified", "npm"))
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        main(["--json", "--root", str(env.root), "install", "--perfil", "leve"])
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    steps = by_name(report)

    assert stop.value.code == 1, "a failure is not hidden behind exit code 0"
    assert report["failed"] == ["motion"]
    assert steps["motion"]["status"] == "failed"
    assert "Could not run" in steps["motion"]["detail"] and "ci" in steps["motion"]["detail"], "message and command"
    assert steps["project"]["status"] == steps["claude-files"]["status"] == "installed"
    assert steps["gsap-skills"]["status"] == "installed" and steps["whisper-model"]["status"] == "installed"
    assert "Traceback" not in captured.out + captured.err


def test_a_timeout_is_a_failed_step_with_the_command(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    break_tool(env, monkeypatch, "git", subprocess.TimeoutExpired(["git", "clone"], 120))
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["--root", str(env.root), "install", "--perfil", "leve"])
    captured = capsys.readouterr()
    assert "✗ gsap-skills: `git clone -q --depth 1" in captured.out and "did not finish within 120 s" in captured.out
    assert "✓ motion: installed" in captured.out, "the next step still ran"
    assert "Traceback" not in captured.out + captured.err


def test_the_traceback_only_shows_with_debug(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    break_tool(env, monkeypatch, "npm", FileNotFoundError(2, "nope", "npm"))
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["--debug", "--root", str(env.root), "install", "--perfil", "leve"])
    assert "Traceback" in capsys.readouterr().err


def test_a_tool_that_is_not_installed_is_skipped_not_failed(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    fake_which = shutil.which

    def which(name: str, *a: Any, **k: Any) -> str | None:
        return None if name in ("npm", "git") else fake_which(name, *a, **k)

    monkeypatch.setattr(shutil, "which", which)
    report = env.install(capsys)  # exit code 0: nothing failed
    steps = by_name(report)
    assert steps["motion"]["status"] == "skipped" and "npm not found" in steps["motion"]["detail"]
    assert steps["gsap-skills"]["status"] == "skipped" and "git not found" in steps["gsap-skills"]["detail"]
    assert report["failed"] == []


def test_an_unexpected_error_in_main_is_a_readable_error(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("something odd")

    monkeypatch.setattr(installer, "run", boom)
    capsys.readouterr()
    assert main(["--root", str(env.root), "install"]) == 2
    err = capsys.readouterr().err
    assert "[unexpected_error] RuntimeError: something odd" in err and "--debug" in err and "Traceback" not in err

    assert main(["--json", "--root", str(env.root), "install"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unexpected_error"

    with pytest.raises(RuntimeError):  # --debug: the real traceback
        main(["--debug", "--root", str(env.root), "install"])


# Hardware profile ----------------------------------------------------------------------------------------------


def test_precedence_is_flag_then_config_then_detection():
    assert machine.resolve_profile("leve", "completo", "padrao") == ("leve", "flag")
    assert machine.resolve_profile(None, "completo", "padrao") == ("completo", "config")
    assert machine.resolve_profile(None, "auto", "padrao") == ("padrao", "auto")
    assert machine.resolve_profile(None, None, "leve") == ("leve", "auto")


def test_a_bad_hardware_profile_in_the_config_is_rejected(tmp_path: Path):
    from visier.config import load_config

    (tmp_path / "visier.config.json").write_text(json.dumps({"hardwareProfile": "ultra"}), encoding="utf-8")
    with pytest.raises(VisierError) as err:
        load_config(tmp_path)
    assert err.value.code == "config_invalid" and "hardwareProfile" in err.value.message


def test_the_transcription_model_follows_the_profile_in_force(tmp_path: Path):
    from visier.config import DEFAULTS

    def cfg(profile: str, model: str = "auto") -> dict[str, Any]:
        c = copy.deepcopy(DEFAULTS)
        c["hardwareProfile"], c["transcription"]["model"] = profile, model
        return c

    machine.machine_file().parent.mkdir(parents=True, exist_ok=True)
    machine.machine_file().write_text(json.dumps({"profile": "padrao"}), encoding="utf-8")  # what doctor measured

    assert cli._transcription_model(cfg("auto"), None) == "medium", "no config choice: the machine's profile"
    assert cli._transcription_model(cfg("completo"), None) == "large-v3", "the config wins over detection"
    assert cli._transcription_model(cfg("leve"), None) == "small"
    assert cli._transcription_model(cfg("leve", model="tiny"), None) == "tiny", "transcription.model is explicit"
    assert cli._transcription_model(cfg("leve", model="tiny"), "base") == "base", "--model overrides everything"


def doctor(env: Env, capsys, monkeypatch: pytest.MonkeyPatch, *flags: str) -> tuple[str, dict[str, Any]]:
    monkeypatch.setattr(machine, "detect_gpu_encoders", lambda: [])
    monkeypatch.setattr(ff, "encoders", lambda: frozenset({"libx264", "libvpx-vp9"}))
    capsys.readouterr()
    with contextlib.suppress(SystemExit):  # doctor exits 1 when a required check fails
        main(["--root", str(env.root), "doctor", "--no-bench", *flags])
    text = capsys.readouterr().out
    with contextlib.suppress(SystemExit):
        main(["--json", "--root", str(env.root), "doctor", "--no-bench", *flags])
    return text, json.loads(capsys.readouterr().out)


def test_doctor_uses_the_profile_of_the_config_and_says_where_it_came_from(
    env: Env, capsys, monkeypatch: pytest.MonkeyPatch
):
    set_config(env, hardwareProfile="completo")
    text, data = doctor(env, capsys, monkeypatch)
    assert "Profile: completo (config) · transcription model: large-v3" in text
    assert data["profile"] == "completo" and data["profileSource"] == "config"

    set_config(env, hardwareProfile="auto")
    text, data = doctor(env, capsys, monkeypatch)
    assert data["profileSource"] == "auto" and "(auto)" in text

    set_config(env, hardwareProfile="completo")
    text, data = doctor(env, capsys, monkeypatch, "--perfil", "leve")
    assert "Profile: leve (flag) · transcription model: small" in text


def test_doctor_still_runs_with_a_broken_config(env: Env, capsys, monkeypatch: pytest.MonkeyPatch):
    set_config(env, hardwareProfile="ultra")
    _text, data = doctor(env, capsys, monkeypatch)
    config = next(c for c in data["checks"] if c["name"] == "config")
    assert config["ok"] is False and "hardwareProfile" in config["detail"]
    assert data["profileSource"] == "auto"


def test_the_estimate_gate_uses_the_profile_of_the_config(monkeypatch: pytest.MonkeyPatch):
    from visier import estimate
    from visier.config import DEFAULTS

    long_minutes = DEFAULTS["gates"]["green"]["maxInputMinutes"] + 1
    gate, reasons = estimate.classify_gate(long_minutes, 1000, 10, 10_000, {"profile": "leve"}, DEFAULTS)
    assert gate == "red" and any("leve" in r for r in reasons)
    gate, _ = estimate.classify_gate(long_minutes, 1000, 10, 10_000, {"profile": "padrao"}, DEFAULTS)
    assert gate == "yellow"


def test_install_writes_the_profile_only_while_the_config_says_auto(env: Env, capsys):
    env.install(capsys)  # creates the config with --perfil leve
    assert read_config(env)["hardwareProfile"] == "leve"

    set_config(env, platform="reels")  # an existing config that never chose a profile
    capsys.readouterr()
    assert main(["--json", "--root", str(env.root), "install", "--perfil", "padrao"]) == 0
    capsys.readouterr()
    assert read_config(env) == {"platform": "reels", "hardwareProfile": "padrao"}, "only the profile changed"

    set_config(env, hardwareProfile="completo", platform="tiktok")  # a choice you made
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    captured = capsys.readouterr()
    assert read_config(env) == {"hardwareProfile": "completo", "platform": "tiktok"}, "not overwritten"
    assert "keeps hardwareProfile 'completo'" in captured.err, "and it says so"
    assert "hardwareProfile stays 'completo' (--perfil leve not applied)" in captured.out
    assert main(["--json", "--root", str(env.root), "install", "--perfil", "leve"]) == 0
    project = by_name(json.loads(capsys.readouterr().out))["project"]
    assert project["data"]["profileKept"] == ["completo", "leve"]


def test_install_downloads_the_model_of_the_profile_that_will_be_used(env: Env, capsys):
    set_config(env, hardwareProfile="completo")
    env.install(capsys)  # --perfil leve is not applied: the config keeps completo
    assert env.downloads == ["large-v3"], "ingest will read the config, so that is the model to have"

    env.model_cached = False
    env.downloads.clear()
    set_config(env, hardwareProfile="auto")
    env.install(capsys)  # now --perfil leve is applied to the config
    assert read_config(env)["hardwareProfile"] == "leve" and env.downloads == ["small"]


def test_check_does_not_write_the_profile(env: Env, capsys):
    set_config(env, platform="reels")
    before = config_file(env).read_bytes()
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["--json", "--root", str(env.root), "install", "--check", "--perfil", "leve"])
    assert config_file(env).read_bytes() == before


def test_progress_lines_stay_readable_on_a_console_that_cannot_print_the_arrow(
    env: Env, monkeypatch: pytest.MonkeyPatch
):
    """Python's stderr uses backslashreplace, so a cp1252 console used to show "\u2192 installing project"."""
    import io

    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(raw, encoding="cp1252", errors="backslashreplace"))
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict"))
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    sys.stderr.flush()
    err = raw.getvalue().decode("cp1252")
    assert "-> installing project" in err and "\u2192" not in err


# A working folder is not the repository ------------------------------------------------------------------------


def make_it_look_like_the_repository(root: Path) -> None:
    (root / "engine" / "visier").mkdir(parents=True)
    (root / "engine" / "visier" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nname = "visier"\n', encoding="utf-8")


def test_install_inside_the_visier_repository_warns_and_still_works(env: Env, capsys):
    make_it_look_like_the_repository(env.root)
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    captured = capsys.readouterr()
    assert "! This folder is the Visier repository, which is only for developing Visier" in captured.err
    assert captured.err.count("Visier repository") == 1, "said once, before the work starts"
    assert "mkdir my-videos && cd my-videos && visier install" in captured.err

    report = env.install(capsys)  # --json carries it too, and the install itself went ahead
    assert report["warnings"] == [installer.CHECKOUT_WARNING] and report["failed"] == []


def test_install_in_a_working_folder_does_not_warn(env: Env, capsys):
    capsys.readouterr()
    assert main(["--root", str(env.root), "install", "--perfil", "leve"]) == 0
    captured = capsys.readouterr()
    assert "Visier repository" not in captured.err + captured.out
    assert env.install(capsys)["warnings"] == []


def test_the_real_checkout_is_recognised_and_a_plain_folder_is_not(tmp_path: Path):
    root = Path(installer.__file__).resolve().parents[2]
    if (root / "pyproject.toml").exists():  # running from the repository, not from an installed wheel
        assert installer.is_visier_checkout(root)
    assert not installer.is_visier_checkout(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "other"\n', encoding="utf-8")
    assert not installer.is_visier_checkout(tmp_path)
