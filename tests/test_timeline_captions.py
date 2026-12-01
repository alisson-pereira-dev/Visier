"""Timeline validation, caption building and ASS output, templates, estimates and gates."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from visier import captions, estimate, timeline
from visier.cli import validate_template
from visier.config import DEFAULTS
from visier.paths import templates_dir
from visier.transcript import Transcript

from .conftest import fake_transcript

EXAMPLES = Path(__file__).parent / "timeline"


def base_tl() -> dict:
    return {
        "schemaVersion": "1.0.0",
        "project": {
            "format": "9:16",
            "width": 1080,
            "height": 1920,
            "fps": "30/1",
            "platform": "reels",
            "animationEngine": "animejs",
        },
        "sources": {"s1": {"path": "input/aula.mp4", "kind": "video"}},
        "tracks": [
            {
                "id": "main",
                "kind": "video",
                "z": 0,
                "clips": [
                    {"id": "c001", "source": "s1", "in": 9, "out": 60, "at": 0, "reframe": {"mode": "face"}},
                    {
                        "id": "c002",
                        "source": "s1",
                        "in": 90,
                        "out": 150,
                        "at": 51,
                        "camera": [{"at": 0, "zoom": 1.0}, {"at": 10, "zoom": 1.25, "ease": "ease-out"}],
                    },
                    {"id": "c003", "source": "s1", "in": 195, "out": 270, "at": 111},
                ],
            }
        ],
    }


def test_example_timelines_in_docs_are_valid():
    for f in sorted(EXAMPLES.glob("valid-*.json")):
        rep = timeline.validate(json.loads(f.read_text(encoding="utf-8")))
        assert rep.ok, (f.name, rep.to_dict())
    for f in sorted(EXAMPLES.glob("invalid-*.json")):
        assert not timeline.validate(json.loads(f.read_text(encoding="utf-8"))).ok, f.name


def test_valid_timeline_and_duration():
    tl = base_tl()
    assert timeline.validate(tl, source_durations={"s1": 10.0}).ok
    assert timeline.duration_frames(tl) == 186


@pytest.mark.parametrize(
    "mutate,fragment",
    [
        (lambda t: t["tracks"][0]["clips"][1].update(at=40), "overlap"),
        (lambda t: t["tracks"][0]["clips"][1].update(at=70), "Gap"),
        (lambda t: t["tracks"][0]["clips"][0].update(out=5), "greater than 'in'"),
        (lambda t: t["tracks"][0]["clips"][2].update(out=400), "source has"),
        (lambda t: t["tracks"][0]["clips"][0].update(source="s9"), "Unknown source"),
        (lambda t: t["project"].update(fps="29.97"), "does not match"),
        (
            lambda t: t["tracks"].append(
                {
                    "id": "m",
                    "kind": "motion",
                    "clips": [{"id": "x1", "template": "nope", "at": 0, "duration": 30, "slot": "title-center"}],
                }
            ),
            "Unknown template",
        ),
        (
            lambda t: t["tracks"].append(
                {
                    "id": "m",
                    "kind": "motion",
                    "clips": [
                        {
                            "id": "x1",
                            "template": "lower-third-slide",
                            "at": 0,
                            "duration": 30,
                            "slot": "title-center",
                            "params": {"title": "Ana"},
                        }
                    ],
                }
            ),
            "does not support slot",
        ),
        (
            lambda t: t["tracks"].append(
                {
                    "id": "m",
                    "kind": "motion",
                    "clips": [
                        {
                            "id": "x1",
                            "template": "lower-third-slide",
                            "at": 0,
                            "duration": 30,
                            "slot": "lower-third-left",
                            "params": {"title": "x" * 80},
                        }
                    ],
                }
            ),
            "characters",
        ),
    ],
)
def test_invalid_timelines_explain_the_fix(mutate, fragment):
    tl = base_tl()
    mutate(tl)
    rep = timeline.validate(tl, source_durations={"s1": 8.0})
    assert not rep.ok
    assert any(fragment in e.message for e in rep.errors), rep.to_dict()
    assert all(e.fix or e.path for e in rep.errors)


def test_versions_diff_and_pack(tmp_path: Path):
    tl = base_tl()
    v1, _ = timeline.save_version(tmp_path, tl)
    tl2 = copy.deepcopy(tl)
    tl2["tracks"][0]["clips"].pop(1)
    v2, _ = timeline.save_version(tmp_path, tl2)
    assert (v1, v2) == (1, 2)
    assert timeline.latest(tmp_path)[1]["meta"]["parentVersion"] == 1
    assert "- removed main/c002" in timeline.diff(tl, tl2)
    packed = timeline.pack(tl2)
    assert timeline.validate(packed, source_durations={"s1": 10.0}).ok


def test_captions_follow_the_cuts_and_respect_limits():
    tl = base_tl()
    tx = Transcript.from_dict(fake_transcript())
    track = captions.build_track(tl, {"s1": tx}, preset_id="bold-highlight")
    tl["tracks"].append(track)
    rep = timeline.validate(tl, source_durations={"s1": 10.0})
    assert rep.ok, rep.to_dict()
    text = " ".join(" ".join(b["lines"]) for b in track["blocks"])
    assert "OLÁ" in text  # uppercase preset
    # Words whose middle falls in removed ranges are gone: 'bem?' (1.75-1.98s) is outside clip 1 (0.3-2.0)? No,
    # it's inside; but nothing from 2.0-3.0 (cut) or after 9.0 exists in the fake transcript anyway.
    last = track["blocks"][-1]
    assert last["at"] + last["duration"] <= timeline.duration_frames(tl)
    for a, b in zip(track["blocks"], track["blocks"][1:], strict=False):
        assert b["at"] >= a["at"] + a["duration"] + 2, "two-frame gap between caption events"


def test_ass_output_has_style_position_and_karaoke():
    tl = base_tl()
    tx = Transcript.from_dict(fake_transcript())
    for preset in ("karaoke", "bold-highlight", "minimal", "one-word", "clean"):
        track = captions.build_track(tl, {"s1": tx}, preset_id=preset)
        ass = captions.to_ass(tl, track)
        assert "PlayResY: 1920" in ass and "Style: Visier," in ass
        assert "\\pos(" in ass
        if preset == "karaoke":
            assert "\\kf" in ass
        if preset == "bold-highlight":
            assert "\\c&H" in ass
    srt = captions.to_srt(tl, track)
    assert srt.startswith("1\n00:00:00,")


@pytest.mark.parametrize("tid", sorted(p.name for p in templates_dir().iterdir() if (p / "template.json").exists()))
def test_every_template_passes_static_validation(tid: str):
    assert validate_template(templates_dir() / tid) == []


def test_gates():
    cfg = DEFAULTS
    assert estimate.classify_gate(5, 60_000, 100, 10_000, {}, cfg)[0] == "green"
    assert estimate.classify_gate(40, 150_000, 100, 10_000, {}, cfg)[0] == "yellow"
    gate, reasons = estimate.classify_gate(8 * 60, 700_000, 100, 10_000, {}, cfg)
    assert gate == "red" and len(reasons) == 2
    assert estimate.classify_gate(5, 60_000, 9_500, 10_000, {}, cfg)[0] == "red"  # disk
    assert estimate.alternatives("red")[1]["id"] == "local-only"


def test_caption_and_lower_third_collision_is_an_error():
    tl = base_tl()
    tx = Transcript.from_dict(fake_transcript())
    tl["tracks"].append(captions.build_track(tl, {"s1": tx}, preset_id="bold-highlight", slot="caption-bottom"))
    tl["tracks"].append(
        {
            "id": "gfx",
            "kind": "motion",
            "z": 20,
            "clips": [
                {
                    "id": "lt1",
                    "template": "lower-third-slide",
                    "at": 10,
                    "duration": 60,
                    "slot": "lower-third-left",
                    "params": {"title": "Maria Souza", "subtitle": "Editora"},
                }
            ],
        }
    )
    rep = timeline.validate(tl, source_durations={"s1": 10.0})
    assert any("overlaps" in e.message for e in rep.errors), rep.to_dict()
    tl["tracks"][1]["slot"] = "caption-center"
    rep = timeline.validate(tl, source_durations={"s1": 10.0})
    assert rep.ok, rep.to_dict()
