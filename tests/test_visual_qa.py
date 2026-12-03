"""The visual QA (spec 017, part 3a): each machine rule fails on a bad frame and passes on a good one.

Frames are synthetic: text is drawn at known sizes and positions, measured with `measure`, and the rules read the
numbers from knowledge/rules.yaml. Nothing here depends on a font that is not bundled with Pillow.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from visier import exe, look, measure, motion, qa_visual, rules
from visier.cli import main
from visier.qa_visual import QAInput

W, H = 1080, 1920
RULES = rules.load_rules()
NINE = [
    "LAY-SAFE-01",
    "LAY-AXIS-01",
    "LAY-FACE-01",
    "TYP-MIN-01",
    "TYP-SIZES-01",
    "CAP-CPS-01",
    "CAP-DUR-01",
    "CAP-BREAK-01",
    "CAP-DUP-01",
]


# Synthetic frames -------------------------------------------------------------------------------------------


def frame(items: list[tuple[str, int, int, int]], size: tuple[int, int] = (W, H)) -> np.ndarray:
    """A transparent RGBA frame with white text centred on x: (text, centre x, top y, font size)."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for text, cx, y, px in items:
        d.text((cx, y), text, font=ImageFont.load_default(size=px), fill=(255, 255, 255, 255), anchor="ma")
    return np.asarray(img)


def element(
    id: str,
    text: str,
    cx: int,
    y: int,
    px: int,
    *,
    kind: str = "motion",
    role: str = "body",
    start: float = 0.0,
    end: float = 3.0,
    size: tuple[int, int] = (W, H),
) -> measure.Element:
    """An element drawn once and sampled three times while it is on screen."""
    res = measure.analyze_layer(frame([(text, cx, y, px)], size))
    assert res is not None
    box, area, lines = res
    el = measure.Element(id, kind, start, end, role, True, text, "", texts=[text])
    el.samples = [measure.Sample(t, box, area, lines) for t in (start + 0.5, start + 1.0, start + 1.5)]
    return el


def emap(
    elements: list[measure.Element], faces: list[measure.FaceSample] | None = None, size=(W, H)
) -> measure.ElementMap:
    return measure.ElementMap(1, size[0], size[1], "30/1", elements, faces, "" if faces is not None else "no OpenCV")


def timeline(blocks: list[dict[str, Any]], fmt: str = "9:16") -> dict[str, Any]:
    project = {"fps": "30", "format": fmt, "width": W, "height": H}
    return {"project": project, "tracks": [{"id": "captions", "kind": "caption", "blocks": blocks}]}


def block(id: str, lines: list[str], seconds: float, at_s: float = 0.0) -> dict[str, Any]:
    return {"id": id, "at": round(at_s * 30), "duration": round(seconds * 30), "lines": lines}


def check(
    rule_id: str, em: measure.ElementMap | None = None, tl: dict | None = None, lang: str | None = "pt", rule=None
):
    rule = rule or RULES.get(rule_id)
    qa = QAInput(tl or timeline([]), em or emap([]), lang)
    return qa_visual.IMPLEMENTED[rule_id](rule, qa)


def with_params(rule_id: str, **params: Any) -> rules.Rule:
    r = RULES.get(rule_id)
    return rules.Rule(**(r.to_dict() | {"params": {**r.params, **params}}))


def ids(out: qa_visual.Outcome) -> list[str]:
    return [f.element for f in out.findings]


# LAY-AXIS-01: text 40 px off the axis -----------------------------------------------------------------------


def test_axis_fails_on_text_40px_off_the_axis_of_the_captions():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    callout = element("callout1", "Dica importante", 580, 700, 60)  # 40 px to the right
    out = check("LAY-AXIS-01", emap([caption, callout]))
    assert ids(out) == ["callout1"] and out.checked == 2
    f = out.findings[0]
    assert f.severity == "error" and f.fix_owner == "art-director" and f.measured["axis"] == "centre"
    assert abs(f.measured["x"] - 580) <= 4 and f.expected["x"] in range(536, 545)


def test_axis_passes_when_the_text_shares_a_centre_line_or_a_left_margin():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    callout = element("callout1", "Dica importante", 543, 700, 60)  # 3 px: inside the tolerance
    assert check("LAY-AXIS-01", emap([caption, callout])).findings == []
    left_a = element("a", "Primeiro", 300, 600, 60)  # same left margin, different widths
    left_b = element("b", "Segundo item maior", 520, 800, 60)
    left_b.samples = [
        measure.Sample(s.t, (left_a.samples[0].bbox[0], *s.bbox[1:]), s.area, s.lines) for s in left_b.samples
    ]
    assert check("LAY-AXIS-01", emap([left_a, left_b])).findings == []


def test_axis_reads_its_tolerance_from_the_rules_not_from_the_code():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    callout = element("callout1", "Dica importante", 580, 700, 60)
    loose = with_params("LAY-AXIS-01", tolerance_px=100)
    assert check("LAY-AXIS-01", emap([caption, callout]), rule=loose).findings == []
    tight = with_params("LAY-AXIS-01", tolerance_px=1)
    assert ids(check("LAY-AXIS-01", emap([caption, callout]), rule=tight)) == ["callout1"]


def test_axis_ignores_elements_without_text():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    shape = element("wipe", "x", 700, 700, 60)
    shape.has_text = False
    assert check("LAY-AXIS-01", emap([caption, shape])).findings == []


# LAY-SAFE-01 ------------------------------------------------------------------------------------------------


def test_safe_area_fails_for_text_at_the_edge_and_passes_inside():
    inside = element("ok", "Dentro da area", 540, 800, 60)
    edge = element("edge", "Colado na borda esquerda", 280, 800, 60)  # starts near x = 20
    assert edge.resting_bbox()[0] < 90  # type: ignore[index]
    out = check("LAY-SAFE-01", emap([inside, edge]))
    assert ids(out) == ["edge"] and out.findings[0].expected["safe_area"] == [90, 260, 990, 1660]
    assert check("LAY-SAFE-01", emap([inside])).findings == []


def test_safe_area_is_scaled_to_the_frame_by_the_reference_in_the_rule():
    half = element("t", "Texto pequeno", 270, 400, 30, size=(540, 960))
    assert check("LAY-SAFE-01", emap([half], size=(540, 960))).findings == []  # same place, half the frame
    low = element("low", "Texto embaixo", 270, 940, 30, size=(540, 960))  # below 1660/2 = 830 + bottom edge
    assert ids(check("LAY-SAFE-01", emap([low], size=(540, 960)))) == ["low"]


# LAY-FACE-01: a caption on top of a face --------------------------------------------------------------------


FACE = (400, 700, 680, 1000)


def test_face_fails_when_a_caption_covers_it_and_passes_when_it_is_clear():
    on_face = element("cap1", "EU ACHO QUE SIM", 540, 800, 64, kind="caption", role="caption")
    clear = element("cap2", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    faces = [measure.FaceSample(1.0, [FACE])]
    bad = check("LAY-FACE-01", emap([on_face], faces))
    assert ids(bad) == ["cap1"] and bad.findings[0].measured["bbox"] and bad.findings[0].expected["padding"] == 0.1
    good = check("LAY-FACE-01", emap([clear], faces))
    assert good.findings == [] and good.checked == 1


def test_face_padding_comes_from_the_rule():
    near = element("cap1", "EU ACHO QUE SIM", 540, 1030, 64, kind="caption", role="caption")  # just below the face
    faces = [measure.FaceSample(1.0, [FACE])]
    assert check("LAY-FACE-01", emap([near], faces)).findings == []
    assert ids(check("LAY-FACE-01", emap([near], faces), rule=with_params("LAY-FACE-01", face_box_padding=0.5))) == [
        "cap1"
    ]


def test_face_is_skipped_with_a_reason_when_faces_were_not_measured():
    out = check("LAY-FACE-01", emap([element("c", "x", 540, 800, 64)], faces=None))
    assert out.skipped.startswith("no OpenCV") and out.findings == []


def test_an_element_not_on_screen_at_that_time_does_not_cover_the_face():
    late = element("late", "Dica", 540, 800, 60, start=5.0, end=8.0)
    assert check("LAY-FACE-01", emap([late], [measure.FaceSample(1.0, [FACE])])).findings == []


# TYP-MIN-01: text of 30 px ----------------------------------------------------------------------------------


def test_minimum_fails_for_30px_text_and_passes_for_larger():
    small = element("small", "Texto pequeno demais", 540, 800, 30)
    big = element("big", "Texto de bom tamanho", 540, 900, 60)
    out = check("TYP-MIN-01", emap([small, big]))
    assert ids(out) == ["small"]
    assert out.findings[0].expected == {"min_px_at_1080w": 42} and 27 <= out.findings[0].measured["px_at_1080w"] <= 33


def test_minimum_depends_on_the_role_and_is_measured_at_1080_wide():
    caption = element(
        "cap", "EU ACHO QUE SIM", 540, 1500, 45, kind="caption", role="caption"
    )  # body would pass, caption needs 54
    assert ids(check("TYP-MIN-01", emap([caption]))) == ["cap"]
    half_frame = element(
        "t", "Texto na metade", 270, 400, 30, size=(540, 960)
    )  # 30 px at 540 wide = 60 px at 1080 wide
    assert check("TYP-MIN-01", emap([half_frame], size=(540, 960))).findings == []
    tiny = element("tiny", "Texto na metade", 270, 400, 15, size=(540, 960))  # 15 px at 540 wide = 30 at 1080 wide
    assert ids(check("TYP-MIN-01", emap([tiny], size=(540, 960)))) == ["tiny"]


def test_minimum_reads_the_numbers_from_the_rules():
    text = element("t", "Texto de teste", 540, 800, 30)
    assert (
        check(
            "TYP-MIN-01",
            emap([text]),
            rule=with_params("TYP-MIN-01", min_px_at_1080w={"body": 20, "caption": 20, "title": 20}),
        ).findings
        == []
    )


# TYP-SIZES-01 -----------------------------------------------------------------------------------------------


def test_sizes_warns_for_four_sizes_at_once_and_passes_for_three():
    four = [element(f"e{i}", "Texto", 540, 300 + i * 200, px) for i, px in enumerate((40, 62, 90, 130))]
    out = check("TYP-SIZES-01", emap(four))
    assert len(out.findings) == 1 and out.findings[0].severity == "warn"
    assert out.findings[0].measured["count"] == 4 and out.findings[0].expected == {"max_sizes": 3}
    three = [
        element(f"e{i}", "Texto", 540, 300 + i * 200, px) for i, px in enumerate((60, 62, 90, 130))
    ]  # 60 and 62 are one size
    good = check("TYP-SIZES-01", emap(three))
    assert good.findings == [] and good.checked > 0


def test_sizes_only_counts_what_is_on_screen_together():
    first = element("a", "Texto", 540, 300, 40, start=0.0, end=2.0)
    second = element("b", "Texto", 540, 600, 62, start=3.0, end=5.0)
    third = element("c", "Texto", 540, 900, 90, start=6.0, end=8.0)
    fourth = element("d", "Texto", 540, 1200, 130, start=9.0, end=11.0)
    assert check("TYP-SIZES-01", emap([first, second, third, fourth])).findings == []


# CAP-CPS-01: 25 characters per second -----------------------------------------------------------------------


def test_reading_speed_fails_at_25_cps_and_passes_at_15():
    fast = block("cap1", ["EU ACHO QUE ISSO ESTA", "MUITO RAPIDO PARA LER AGORA"], 2.0)  # 49 chars in 2 s
    slow = block("cap2", ["EU ACHO QUE SIM"], 1.0, at_s=3.0)  # 15 chars in 1 s
    out = check("CAP-CPS-01", tl=timeline([fast, slow]))
    assert ids(out) == ["cap1"] and out.checked == 2
    f = out.findings[0]
    assert f.measured["chars_per_second"] > 24 and f.expected == {"max_chars_per_second": 17, "language": "pt"}
    assert check("CAP-CPS-01", tl=timeline([slow])).findings == []


def test_reading_speed_uses_the_language_limit_and_the_strictest_when_unknown():
    text = block("cap1", ["EU ACHO QUE SIM", "E AGORA TAMBEM"], 1.6)  # 30 chars in 1.6 s = 18.75 cps
    assert ids(check("CAP-CPS-01", tl=timeline([text]), lang="pt")) == ["cap1"]
    relaxed = with_params("CAP-CPS-01", pt=25)
    assert check("CAP-CPS-01", tl=timeline([text]), lang="pt", rule=relaxed).findings == []
    assert ids(check("CAP-CPS-01", tl=timeline([text]), lang=None)) == ["cap1"], "unknown language: the strictest limit"


# CAP-DUR-01 -------------------------------------------------------------------------------------------------


def test_duration_short_form_needs_a_third_of_a_second_per_word():
    quick = block("cap1", ["UM DOIS TRES QUATRO", "CINCO SEIS SETE OITO"], 1.0)  # 8 words need 2.4 s
    held = block("cap2", ["UM DOIS TRES QUATRO", "CINCO SEIS SETE OITO"], 3.0, at_s=4.0)
    out = check("CAP-DUR-01", tl=timeline([quick, held]))
    assert ids(out) == ["cap1"] and out.findings[0].expected == {"min_seconds": 2.4, "form": "short"}


def test_duration_long_form_is_between_the_minimum_and_the_maximum():
    short = block("cap1", ["OLA"], 0.5)
    long_ = block("cap2", ["UMA FRASE QUE FICA TEMPO DEMAIS NA TELA"], 8.0, at_s=1.0)
    fine = block("cap3", ["UMA FRASE NORMAL"], 3.0, at_s=10.0)
    out = check("CAP-DUR-01", tl=timeline([short, long_, fine], fmt="16:9"))
    assert ids(out) == ["cap1", "cap2"] and out.findings[0].expected["form"] == "long"


# CAP-BREAK-01: a word alone on a line -----------------------------------------------------------------------


def test_break_fails_for_a_word_alone_on_a_line_and_passes_for_balanced_lines():
    widow = block("cap1", ["EU ACHO QUE", "SIM"], 3.0)
    balanced = block("cap2", ["EU ACHO", "QUE SIM"], 3.0, at_s=4.0)
    out = check("CAP-BREAK-01", tl=timeline([widow, balanced]))
    assert ids(out) == ["cap1"] and "'SIM'" in out.findings[0].message
    assert out.findings[0].expected == {"min_words_per_line": 2, "max_lines": 2}


def test_break_fails_for_too_many_lines_and_not_for_a_single_line():
    three = block("cap1", ["UM DOIS", "TRES QUATRO", "CINCO SEIS"], 3.0)
    single = block("cap2", ["PALAVRA"], 3.0, at_s=4.0)
    assert ids(check("CAP-BREAK-01", tl=timeline([three, single]))) == ["cap1"]


# CAP-DUP-01: caption and on-screen text say the same --------------------------------------------------------


def test_duplicate_warns_when_caption_and_on_screen_text_say_the_same_at_once():
    caption = element("cap1", "Corte no pensamento, não na respiração", 540, 1500, 64, kind="caption", role="caption")
    title = element("title1", "Corte no pensamento", 540, 600, 72, start=1.0, end=4.0)
    out = check("CAP-DUP-01", emap([caption, title]))
    assert ids(out) == ["cap1"] and out.findings[0].severity == "warn"
    assert out.findings[0].measured["overlap"] == 1.0 and out.findings[0].measured["on_screen_element"] == "title1"


def test_duplicate_passes_for_different_text_and_for_text_at_other_times():
    caption = element("cap1", "Corte no pensamento, não na respiração", 540, 1500, 64, kind="caption", role="caption")
    other = element("title1", "Maria Souza", 540, 600, 72, start=1.0, end=4.0)
    assert check("CAP-DUP-01", emap([caption, other])).findings == []
    same_text_later = element("title2", "Corte no pensamento", 540, 600, 72, start=5.0, end=8.0)
    later = check("CAP-DUP-01", emap([caption, same_text_later]))
    assert later.findings == [] and later.checked == 0


def test_duplicate_ignores_accents_and_case_and_reads_the_ratio_from_the_rules():
    caption = element("cap1", "AÇÃO RÁPIDA AGORA MESMO", 540, 1500, 64, kind="caption", role="caption")
    title = element("t", "acao rapida hoje sempre", 540, 600, 72)  # 2 of 4 words repeat: 0.5
    assert check("CAP-DUP-01", emap([caption, title])).findings == []
    assert ids(check("CAP-DUP-01", emap([caption, title]), rule=with_params("CAP-DUP-01", overlap_ratio=0.4))) == [
        "cap1"
    ]


# The report -------------------------------------------------------------------------------------------------


def test_the_nine_rules_are_implemented_and_nothing_else_is():
    assert sorted(qa_visual.IMPLEMENTED) == sorted(NINE)


def test_the_report_lists_every_machine_rule_and_marks_the_ones_not_implemented():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    callout = element("callout1", "Dica importante", 580, 700, 30)
    report = qa_visual.evaluate(
        QAInput(timeline([block("cap1", ["EU ACHO QUE", "SIM"], 3.0)]), emap([caption, callout]), "pt"), RULES
    )
    machine = [r.id for r in RULES.select(check="machine")]
    assert [r["rule"] for r in report["rules"]] == machine, "none disappears"
    status = {r["rule"]: r["status"] for r in report["rules"]}
    assert {i for i in machine if i not in NINE} and all(
        status[i] == "not_implemented" for i in machine if i not in NINE
    )
    assert status["LAY-FACE-01"] == "skipped" and "OpenCV" in next(
        r["reason"] for r in report["rules"] if r["rule"] == "LAY-FACE-01"
    )
    assert status["LAY-AXIS-01"] == "fail" and status["CAP-BREAK-01"] == "fail" and status["TYP-MIN-01"] == "fail"
    assert report["counts"]["not_implemented"] == len(machine) - len(NINE) and report["passed"] is False


def test_each_finding_has_the_fields_of_the_spec():
    callout = element("callout1", "Dica importante", 580, 700, 60)
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    report = qa_visual.evaluate(QAInput(timeline([]), emap([caption, callout]), "pt"), RULES)
    (f,) = [x for x in report["findings"] if x["rule"] == "LAY-AXIS-01"]
    assert set(f) == {"rule", "severity", "at", "at_s", "element", "measured", "expected", "fix_owner", "message"}
    assert f["at"] == "0:00" and f["at_s"] == 0.5, "timed as in the player, with the seconds in at_s"
    assert f["fix_owner"] == "art-director" and f["element"] == "callout1"
    json.dumps(report)  # all of it is plain JSON


def test_a_clean_timeline_passes():
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    tl = timeline([block("cap1", ["EU ACHO", "QUE SIM"], 3.0)])
    report = qa_visual.evaluate(QAInput(tl, emap([caption], [measure.FaceSample(1.0, [FACE])]), "pt"), RULES)
    assert report["passed"] is True and report["counts"]["error"] == 0 and report["findings"] == []


# The contact sheet ------------------------------------------------------------------------------------------


PARAMS = {r.id: r.params for r in RULES.rules}


def sample_report() -> tuple[measure.ElementMap, dict[str, Any]]:
    caption = element("cap1", "EU ACHO QUE SIM", 540, 1500, 64, kind="caption", role="caption")
    callout = element("callout1", "Dica importante", 580, 700, 60)
    em = emap([caption, callout], [measure.FaceSample(1.0, [FACE])])
    return em, qa_visual.evaluate(QAInput(timeline([]), em, "pt"), RULES)


def test_the_frame_has_the_safe_area_the_face_and_the_failing_box_drawn_on_it():
    em, report = sample_report()
    img = look.draw_frame(np.full((960, 540, 4), 20, dtype=np.uint8), 1.0, em, report, PARAMS)
    px = img.load()
    assert px[45, 300] == look.SAFE[:3], "safe area, at half scale: x = 90 / 2"
    cx0, cy0, _cx1, _cy1 = em.elements[1].samples[0].bbox
    assert px[round(cx0 / 2), round(cy0 / 2) + 10] == look.BAD[:3], "the callout, which failed LAY-AXIS-01"
    assert px[round(FACE[0] / 2), round(FACE[1] / 2) + 20] == look.FACE[:3], "the face box"


def test_moments_start_with_the_failures_and_are_spread_out():
    em, report = sample_report()
    moments = look.pick_moments(report, em)
    assert moments == sorted(moments) and len(moments) >= 1
    assert all(b - a >= look.MOMENT_GAP_S for a, b in zip(moments, moments[1:], strict=False))
    # the callout is off the axis and also covers the face
    assert look.failing_at(report, em, 1.0) == ["LAY-AXIS-01", "LAY-FACE-01"], "the rules that failed on that frame"
    assert look.failing_at(report, em, 50.0) == []


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_the_contact_sheet_is_a_png_with_one_frame_per_moment(tmp_path: Path):
    em, report = sample_report()
    png = tmp_path / "f.png"
    Image.new("RGB", (540, 960), (30, 60, 90)).save(png)
    video = tmp_path / "v.mp4"
    exe.run_exe(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-t",
            "3",
            "-i",
            str(png),
            "-pix_fmt",
            "yuv420p",
            str(video),
        ],
        check=True,
    )
    out = tmp_path / "qa" / "look.png"
    listed = look.make_sheet(video, [0.5, 1.0, 2.0], em, report, PARAMS, out)
    assert [m["at"] for m in listed] == ["0:00", "0:01", "0:02"]
    assert listed[1]["failed"] == ["LAY-AXIS-01", "LAY-FACE-01"]
    sheet = Image.open(out)
    assert sheet.width == 3 * (look.FRAME_W + look.GAP) + look.GAP
    assert sheet.height == 2 * look.GAP + round(960 * look.FRAME_W / 540) + look.BAR_H, (
        "no empty rows of unscaled height"
    )


# The whole pipeline, on a synthetic job ---------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_a_bad_job_is_caught_end_to_end(tmp_path: Path):
    """The failures of the 2026-12-02 test, made small: a callout off the axis, text too small, a caption over a
    face, a word alone on a line and a caption that repeats the on-screen text."""
    if "libvpx-vp9" not in exe.run_exe(["ffmpeg", "-hide_banner", "-codecs"]).stdout:
        pytest.skip("needs libvpx-vp9")
    ws_root, job = tmp_path / "workspace", tmp_path / "workspace" / "jobs" / "job1"
    (job / "motion").mkdir(parents=True)
    project = {"title": "t", "format": "9:16", "width": W, "height": H, "fps": "30"}
    clip = {
        "id": "callout1",
        "template": "callout-box",
        "at": 0,
        "duration": 90,
        "slot": "callout-left",
        "params": {"text": "Eu acho que sim"},
    }
    tl = {
        "project": project,
        "sources": {},
        "tracks": [
            {"id": "v", "kind": "video", "clips": [{"id": "c1", "source": "s1", "in": 0, "out": 90, "at": 0}]},
            {"id": "m", "kind": "motion", "clips": [clip]},
            {
                "id": "captions",
                "kind": "caption",
                "preset": "bold-highlight",
                "slot": "caption-bottom",
                "highlight": "word",
                "blocks": [{"id": "cap0001", "at": 0, "duration": 90, "lines": ["EU ACHO QUE", "SIM"], "words": []}],
            },
        ],
    }
    layer = tmp_path / "layer.png"
    Image.fromarray(frame([("Eu acho que sim", 580, 700, 30)])).save(layer)  # 40 px off the caption's axis, 30 px tall
    cached = motion.cached_clip_path(clip, project, job / "motion", quality="draft")
    exe.run_exe(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-t",
            "3",
            "-i",
            str(layer),
            "-c:v",
            "libvpx-vp9",
            "-pix_fmt",
            "yuva420p",
            str(cached),
        ],
        check=True,
    )
    picture = Image.new("RGB", (540, 960), (30, 60, 90))
    ImageDraw.Draw(picture).ellipse((190, 740, 350, 860), fill=(240, 190, 160))  # a face where the caption will be
    pic = tmp_path / "base.png"
    picture.save(pic)
    base = tmp_path / "base.mp4"
    exe.run_exe(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-t",
            "3",
            "-i",
            str(pic),
            "-pix_fmt",
            "yuv420p",
            str(base),
        ],
        check=True,
    )

    def skin(rgba: np.ndarray) -> list[tuple[int, int, int, int]]:
        mask = (rgba[..., 0] > 200) & (rgba[..., 1] > 150) & (rgba[..., 2] < 200) & (rgba[..., 2] > 120)
        box = measure.bbox_of(mask)
        return [] if box is None else [(box[0], box[1], box[2] - box[0], box[3] - box[1])]

    report = qa_visual.run(job, ws_root, tl, 1, language="pt", detector=skin, base_video=base)

    caught = {f["rule"] for f in report["findings"]}
    assert {"LAY-AXIS-01", "LAY-FACE-01", "CAP-BREAK-01", "CAP-DUP-01", "TYP-MIN-01"} <= caught, caught
    assert report["passed"] is False and (job / "qa" / "visual.v1.json").is_file()
    assert json.loads((job / "qa" / "visual.v1.json").read_text(encoding="utf-8"))["findings"] == report["findings"]
    assert any(r["status"] == "not_implemented" for r in report["rules"])
    elements = measure.ElementMap.from_dict(json.loads((job / "qa" / "elements.v1.json").read_text(encoding="utf-8")))
    assert {e.id for e in elements.elements} == {"callout1", "cap0001"} and elements.faces

    # the element map is cached by version: a second run does not measure again
    notes: list[str] = []
    again = qa_visual.run(job, ws_root, tl, 1, language="pt", detector=skin, base_video=base, progress=notes.append)
    assert "using the cached element map" in notes and again["findings"] == report["findings"]


# The command line -------------------------------------------------------------------------------------------


def make_job(root: Path, report: dict[str, Any]) -> Path:
    job = root / "workspace" / "jobs" / "2026-12-02-x-abc123"
    (job / "timeline").mkdir(parents=True)
    (job / "timeline" / "timeline.v1.json").write_text(json.dumps(timeline([])), encoding="utf-8")
    (job / "job.json").write_text(
        json.dumps({"id": job.name, "stages": {"preview": {"status": "done"}}}), encoding="utf-8"
    )
    return job


def test_qa_visual_prints_findings_and_exits_1_on_an_error(tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch):
    em, report = sample_report()
    report = {**report, "job": "x"}
    job = make_job(tmp_path, report)
    monkeypatch.setattr(qa_visual, "run", lambda *a, **k: report)
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        main(["--root", str(tmp_path), "qa", job.name, "--visual"])
    assert stop.value.code == 1
    out = capsys.readouterr().out
    assert "Visual QA v1: FAILED" in out and "LAY-AXIS-01" in out and "-> art-director" in out
    assert "not implemented yet:" in out and "skipped LAY-FACE-01" not in out  # faces were measured in this sample


def test_qa_visual_exits_0_when_nothing_failed(tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch):
    clean = {
        "passed": True,
        "counts": {"error": 0, "warn": 0, "skipped": 1, "not_implemented": 2},
        "findings": [],
        "rules": [
            {"rule": "LAY-FACE-01", "status": "skipped", "reason": "no OpenCV"},
            {"rule": "HOOK-01", "status": "not_implemented"},
        ],
    }
    job = make_job(tmp_path, clean)
    monkeypatch.setattr(qa_visual, "run", lambda *a, **k: clean)
    capsys.readouterr()
    assert main(["--root", str(tmp_path), "qa", job.name, "--visual"]) == 0
    out = capsys.readouterr().out
    assert "PASSED" in out and "skipped LAY-FACE-01: no OpenCV" in out and "not implemented yet: HOOK-01" in out


def test_look_needs_a_render_and_a_readable_time(tmp_path: Path, capsys):
    job = make_job(tmp_path, {})
    capsys.readouterr()
    assert main(["--json", "--root", str(tmp_path), "look", job.name, "--moments"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "nothing_rendered"
    from visier.timeutil import parse_player_time, player_time

    assert [parse_player_time(t) for t in ("0:07", "1:32", "1:02:03", "7.5")] == [7.0, 92.0, 3723.0, 7.5]
    assert [player_time(s) for s in (7, 92, 3723, 0.4)] == ["0:07", "1:32", "1:02:03", "0:00"]
    with pytest.raises(ValueError):
        parse_player_time("sete")


def test_the_sheet_uses_the_render_of_the_version_asked_not_the_latest(tmp_path: Path):
    from visier import cli
    from visier.errors import VisierError
    from visier.workspace import Workspace

    job = make_job(tmp_path, {})
    review = job / "review"
    review.mkdir()
    (review / "evento.preview.v1.mp4").write_bytes(b"v1")
    (review / "evento.preview.v2.mp4").write_bytes(b"v2")
    state = json.loads((job / "job.json").read_text(encoding="utf-8"))
    state["stages"]["preview"]["file"] = "jobs/2026-12-02-x-abc123/review/evento.preview.v2.mp4"  # the latest render
    (job / "job.json").write_text(json.dumps(state), encoding="utf-8")
    ws = Workspace(tmp_path)
    opened = cli.open_job(ws, job.name)
    assert cli._render_of_version(ws, opened, 2, final=False).name == "evento.preview.v2.mp4"
    assert cli._render_of_version(ws, opened, 1, final=False).name == "evento.preview.v1.mp4", "not the latest one"
    with pytest.raises(VisierError) as err:
        cli._render_of_version(ws, opened, 3, final=False)
    assert err.value.code == "nothing_rendered" and "version 3" in err.value.message
    assert "visier render" in err.value.fix and "--version 3" in err.value.fix
