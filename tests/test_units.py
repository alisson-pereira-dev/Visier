"""Fast unit tests: time, workspace grouping, config, layout, edit operations, job ledger."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from visier import edit, layout
from visier.config import load_config
from visier.errors import ReadOnlyViolation, ValidationFailed
from visier.job import create_or_open
from visier.timeutil import frames_to_seconds, parse_rate, rate_str, seconds_to_frames
from visier.transcript import Segment, Transcript, Word, script_sentences
from visier.workspace import Workspace, base_name, scan_inputs


def test_rates_are_exact():
    assert parse_rate("29.97") == Fraction(30000, 1001)
    assert parse_rate(29.97) == Fraction(30000, 1001)
    assert rate_str(parse_rate("30/1")) == "30/1"
    r = parse_rate("30000/1001")
    assert seconds_to_frames(frames_to_seconds(1798, r), r) == 1798


def test_base_name_strips_script_and_language_suffixes():
    assert base_name(Path("aula3.roteiro.md")) == "aula3"
    assert base_name(Path("aula3.pt-BR.srt")) == "aula3"
    assert base_name(Path("aula3.mp4")) == "aula3"


def _touch(p: Path, size: int = 10) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)


def test_inputs_grouped_by_base_name_and_folder(tmp_path: Path):
    ws = Workspace(tmp_path)
    ws.ensure()
    _touch(ws.input / "aula.mp4")
    _touch(ws.input / "aula.srt")
    _touch(ws.input / "aula.roteiro.md")
    _touch(ws.input / "solo.mov")
    _touch(ws.input / "plano.script.txt")
    _touch(ws.input / "live" / "cam1.mp4")
    _touch(ws.input / "live" / "cam2.mp4")
    _touch(ws.input / "live" / "live.srt")
    modes = {p.name: p.mode for p in scan_inputs(ws)}
    assert modes == {"aula": "edit+subtitle+script", "solo": "edit", "plano": "preproduction", "live": "edit+subtitle"}
    live = next(p for p in scan_inputs(ws) if p.name == "live")
    assert live.problems, "two videos and one subtitle must be flagged as ambiguous"


def test_writes_outside_allowed_folders_are_refused(tmp_path: Path):
    ws = Workspace(tmp_path)
    ws.ensure()
    ws.assert_writable(ws.jobs / "x" / "file.json")
    with pytest.raises(ReadOnlyViolation):
        ws.assert_writable(ws.input / "aula.mp4")
    with pytest.raises(ReadOnlyViolation):
        ws.assert_writable(ws.assets / "imagens" / "a.png")


def test_config_rejects_unknown_keys_and_bad_gates(tmp_path: Path):
    (tmp_path / "visier.config.json").write_text(json.dumps({"gatez": {}}), encoding="utf-8")
    with pytest.raises(ValidationFailed):
        load_config(tmp_path)
    (tmp_path / "visier.config.json").write_text(
        json.dumps({"gates": {"green": {"maxInputMinutes": 500}}}), encoding="utf-8"
    )
    with pytest.raises(ValidationFailed):
        load_config(tmp_path)
    (tmp_path / "visier.config.json").write_text(json.dumps({"platform": "tiktok"}), encoding="utf-8")
    assert load_config(tmp_path)["gates"]["yellow"]["maxTokens"] == 400_000


# Layout ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("platform", ["reels", "tiktok", "shorts", "youtube", "square"])
@pytest.mark.parametrize("slot", sorted(layout.slots()))
def test_every_slot_lands_inside_the_safe_area(platform: str, slot: str):
    p = layout.platform(platform)
    place = layout.resolve(slot, p["width"], p["height"], platform_id=platform, text="Texto curto")
    x, y, w, h = place.box
    cx, cy, cw, ch = place.content
    assert x >= cx - 1 and y >= cy - 1 and x + w <= cx + cw + 1 and y + h <= cy + ch + 1
    assert place.font_px >= layout.system()["typeScale"]["minimum"] * p["height"] - 1


def test_tiktok_ui_bands_are_avoided():
    place = layout.resolve("caption-bottom", 1080, 1920, platform_id="tiktok", text="legenda")
    _x, y, _w, h = place.box
    assert y + h <= 1260, "captions must stay above TikTok's bottom 660 px"
    assert layout.check_box(place.box, 1080, 1920, "tiktok") == []


def test_long_text_is_refused_with_a_character_budget():
    with pytest.raises(ValidationFailed) as err:
        layout.resolve("lower-third-left", 1080, 1920, platform_id="reels", text="palavra " * 40, max_lines=2)
    assert err.value.details["maxChars"] > 0


def test_face_in_the_way_moves_to_fallback_slot():
    face_left = [[0.05, 0.6, 0.5, 0.3]]
    place = layout.resolve("lower-third-left", 1920, 1080, platform_id="youtube", text="Nome", faces=face_left)
    assert place.slot == "lower-third-right"


def test_unknown_slot_lists_valid_ones():
    with pytest.raises(ValidationFailed) as err:
        layout.resolve("middle-ish", 1080, 1920)
    assert "title-center" in err.value.fix


def test_contrast_ratio_matches_wcag_examples():
    assert layout.contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21, rel=1e-3)
    assert layout.contrast_ratio((119, 119, 119), (255, 255, 255)) == pytest.approx(4.48, rel=1e-2)


# Edit -----------------------------------------------------------------------------------------------


def _tx(words: list[tuple[str, float, float]]) -> Transcript:
    ws = [Word(f"s0001w{i:03d}", t, s, e) for i, (t, s, e) in enumerate(words, 1)]
    return Transcript("pt", "test", [Segment("s0001", ws[0].start, ws[-1].end, " ".join(w.text for w in ws), ws)])


def test_keep_from_speech_pads_and_merges_short_pauses():
    rhythm = edit.Rhythm.named("padrao")
    keep = edit.keep_from_speech([(1.0, 2.0), (2.3, 3.0), (6.0, 7.0)], 10.0, rhythm)
    assert keep[0][0] == pytest.approx(0.88)
    assert len(keep) == 2, "a 0.3 s pause is below min_silence and must be kept"


def test_subtract_and_snap_never_cut_inside_a_word():
    tx = _tx([("olá", 0.0, 0.5), ("mundo", 0.6, 1.2)])
    ranges = edit.snap_to_words([(0.2, 0.9)], tx.words)
    assert ranges == [(0.0, 1.2)]
    assert edit.subtract([(0, 10)], [(2, 3), (5, 6)]) == [(0, 2), (3, 5), (6, 10)]


def test_fillers_and_repetitions_are_detected():
    tx = _tx(
        [
            ("eu", 0.0, 0.2),
            ("eu", 0.3, 0.5),
            ("hum", 0.9, 1.2),
            ("gosto", 1.3, 1.6),
            ("tipo", 2.0, 2.2),
            ("disso", 2.5, 2.9),
        ]
    )
    removed = edit.filler_ranges(tx, "pt")
    assert (0.9, 1.2) in removed  # 'hum'
    assert (0.0, 0.3) in removed  # first 'eu' of a repetition
    assert (2.0, 2.2) in removed  # isolated 'tipo'


def test_best_take_keeps_the_last_complete_take():
    words = []
    t = 0.0
    for take in ["o visier edita videos", "o visier edita", "o visier edita videos sozinho"]:
        for w in take.split():
            words.append((w, t, t + 0.3))
            t += 0.35
        t += 1.0
    segs = []
    i = 0
    for n, take in enumerate(["o visier edita videos", "o visier edita", "o visier edita videos sozinho"], 1):
        ws = [Word(f"s{n:04d}w{j:03d}", *words[i + j - 1]) for j in range(1, len(take.split()) + 1)]
        i += len(ws)
        segs.append(Segment(f"s{n:04d}", ws[0].start, ws[-1].end, take, ws))
    tx = Transcript("pt", "test", segs)
    res = edit.best_takes(tx, script_sentences("O Visier edita vídeos sozinho."))
    assert res["groups"][0]["kept"] == "s0003"
    assert len(res["remove"]) == 2


def test_script_sentences_skip_headings_and_directions():
    text = "# Abertura\n[mostrar logo]\nOlá a todos. Hoje vamos editar!\n- Ponto um aqui."
    assert script_sentences(text) == ["Olá a todos.", "Hoje vamos editar!", "Ponto um aqui."]


# Job ledger -----------------------------------------------------------------------------------------


def test_ledger_pauses_when_consumption_passes_the_estimate(workspace: Workspace):
    pkg = scan_inputs(workspace)[0]
    job = create_or_open(workspace, pkg)
    data = job.load()
    data["estimate"] = {"tokens": {"low": 50_000, "high": 100_000}}
    job.save(data)
    assert not job.record_tokens("analysis", "analista", 90_000)["mustPause"]
    res = job.record_tokens("script", "roteirista", 45_000)
    assert res["mustPause"] and job.load()["paused"]
    assert create_or_open(workspace, pkg).dir == job.dir, "the same material reopens the same job"


def test_portuguese_articles_are_not_fillers():
    tx = _tx([("é", 0.0, 0.2), ("um", 0.3, 0.5), ("editor", 0.6, 1.0), ("e", 1.1, 1.2), ("aberto", 1.3, 1.8)])
    assert edit.filler_ranges(tx, "pt") == []


def _caption_graph(tmp_path: Path, fonts_dir: Path | None) -> str:
    from visier import render

    tl = {
        "project": {"width": 1080, "height": 1920, "fps": "30"},
        "tracks": [{"kind": "video", "clips": [{"id": "c1", "source": "s1", "in": 0, "out": 30, "at": 0}]}],
    }
    ctx = render.Context(
        ws_root=tmp_path,
        work_dir=tmp_path,
        source_paths={"s1": tmp_path / "a.mp4"},
        source_sizes={"s1": (1920, 1080)},
        source_has_audio={"s1": False},
        ass_file=tmp_path / "captions.ass",
        fonts_dir=fonts_dir,
    )
    args = render.plan(tl, ctx, tmp_path / "out.mp4")
    return args[args.index("-filter_complex") + 1]


def test_fontsdir_is_left_out_when_the_fonts_folder_has_no_font(tmp_path: Path):
    from visier import render

    fontes = tmp_path / "assets" / "fontes"
    assert render.find_fonts_dir(tmp_path) is None, "no folder at all"
    fontes.mkdir(parents=True)
    assert render.find_fonts_dir(tmp_path) is None, "empty folder"
    (fontes / ".gitkeep").write_text("", encoding="utf-8")
    (fontes / "LICENSE.txt").write_text("x", encoding="utf-8")
    fonts = render.find_fonts_dir(tmp_path)
    assert fonts is None, "only .gitkeep and a text file"
    graph = _caption_graph(tmp_path, fonts)
    assert "ass=filename='" in graph and ":fontsdir=" not in graph


def test_fontsdir_is_used_when_a_font_is_present(tmp_path: Path):
    from visier import render

    fontes = tmp_path / "assets" / "fontes"
    fontes.mkdir(parents=True)
    (fontes / "Brand.TTF").write_bytes(b"\x00")  # extension match is case-insensitive
    fonts = render.find_fonts_dir(tmp_path)
    assert fonts == fontes
    assert ":fontsdir=" in _caption_graph(tmp_path, fonts)


def _caption_timeline(*, captions: bool) -> dict:
    tracks: list[dict] = [{"kind": "video", "clips": []}]
    if captions:
        tracks.append({"kind": "caption", "clips": []})
    return {"project": {"width": 1080, "height": 1920, "fps": "30"}, "tracks": tracks}


def test_render_reports_missing_libass_instead_of_a_raw_ffmpeg_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from visier import ff, render
    from visier.errors import VisierError

    monkeypatch.setattr(ff, "has_filter", lambda name: False)
    with pytest.raises(VisierError) as err:
        render.render_job(tmp_path, tmp_path, _caption_timeline(captions=True), 1, preview=True, output_dir=tmp_path)
    assert err.value.code == "ffmpeg_missing_libass"
    assert "ffmpeg-full" in err.value.fix and "apt install ffmpeg" in err.value.fix and "Gyan" in err.value.fix


def test_missing_libass_only_matters_when_the_timeline_has_captions(monkeypatch: pytest.MonkeyPatch):
    from visier import ff, render

    monkeypatch.setattr(ff, "has_filter", lambda name: False)
    render.require_ass_filter(_caption_timeline(captions=False))  # no error: nothing to burn in


def test_doctor_flags_ffmpeg_without_the_ass_filter(monkeypatch: pytest.MonkeyPatch):
    from visier import ff, machine

    monkeypatch.setattr(ff, "has_tool", lambda name: True)
    monkeypatch.setattr(ff, "ffmpeg_version", lambda: "9.0.2")
    monkeypatch.setattr(ff, "encoders", lambda: frozenset({"libx264", "libvpx-vp9"}))
    monkeypatch.setattr(ff, "has_filter", lambda name: False)
    libass = next(c for c in machine.checks() if c["name"] == "libass")
    assert libass["ok"] is False and libass["optional"] is False
    assert "ffmpeg-full" in libass["fix"]
