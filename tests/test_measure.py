"""measure.py: bounding boxes, lines and font sizes read from rendered pixels, and the element map (spec 017)."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from visier import exe, layout, measure
from visier.captions import to_ass

W, H = 1080, 1920


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def layer(items: list[tuple[str, int, int, int]], size: tuple[int, int] = (W, H)) -> np.ndarray:
    """A transparent RGBA frame with white text: (text, x, y, font size) for each item."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for text, x, y, px in items:
        d.text((x, y), text, font=font(px), fill=(255, 255, 255, 255))
    return np.asarray(img)


# Pixels ----------------------------------------------------------------------------------------------------------


def test_bbox_of_a_mask_is_exclusive_at_the_far_edge():
    mask = np.zeros((20, 30), dtype=bool)
    mask[4:9, 10:25] = True
    assert measure.bbox_of(mask) == (10, 4, 25, 9)
    assert measure.bbox_of(np.zeros((5, 5), dtype=bool)) is None


def test_an_empty_layer_has_nothing_to_measure():
    assert measure.analyze_layer(np.zeros((H, W, 4), dtype=np.uint8)) is None


def test_the_box_is_where_the_text_was_drawn():
    box, area, lines = measure.analyze_layer(layer([("Corte no pensamento", 200, 800, 60)]))  # type: ignore[misc]
    assert abs(box[0] - 200) <= 6 and 790 <= box[1] <= 830 and box[2] - box[0] > 400 and area > 0
    assert len(lines) == 1 and lines[0].bbox[0] == box[0]


def test_two_lines_are_two_lines_and_a_dotted_i_is_not_a_third():
    frame = layer([("Primeira linha ii", 100, 600, 64), ("segunda linha", 100, 720, 64)])
    _box, _area, lines = measure.analyze_layer(frame)  # type: ignore[misc]
    assert len(lines) == 2 and lines[0].bbox[3] < lines[1].bbox[1]


@pytest.mark.parametrize("size", [30, 42, 54, 72, 100])
@pytest.mark.parametrize(
    "text",
    ["Hello world gym play", "HELLO WORLD OK", "Corte no pensamento", "VISIER 2026", "Eu acho que sim", "1250% mais"],
)
def test_font_size_is_read_from_the_shape_of_a_line_within_ten_percent(text: str, size: int):
    est = measure.analyze_layer(layer([(text, 40, 100, size)]))[2][0].font_px  # type: ignore[index]
    assert abs(est / size - 1) <= 0.10, f"{text!r} at {size}px read as {est:.0f}px"


def test_text_on_a_card_is_measured_by_what_differs_from_the_card():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((100, 700, 980, 900), fill=(20, 40, 90, 255))  # the card
    d.text((140, 740), "Dica importante agora", font=font(60), fill=(255, 255, 255, 255))
    box, _area, lines = measure.analyze_layer(np.asarray(img))  # type: ignore[misc]
    assert box == (100, 700, 981, 901), "the element is the whole card (PIL draws the far edge inclusive)"
    assert len(lines) == 1 and abs(lines[0].font_px / 60 - 1) <= 0.12, "the text size, not the card height"


def test_a_solid_bar_is_not_a_line_of_text():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((140, 700), "Saiba mais agora", font=font(70), fill=(255, 255, 255, 255))
    d.rectangle((380, 800, 523, 811), fill=(201, 162, 75, 255))  # an accent underline, 144 x 12
    _box, _area, lines = measure.analyze_layer(np.asarray(img))  # type: ignore[misc]
    assert len(lines) == 1 and abs(lines[0].font_px / 70 - 1) <= 0.1, "only the text; the bar would read as 17 px type"


def test_a_full_bleed_wash_is_not_the_element_only_its_text_is():
    img = Image.new("RGBA", (W, H), (10, 10, 20, 200))  # a dim wash over the whole frame
    ImageDraw.Draw(img).text((200, 800), "Saiba mais", font=font(90), fill=(255, 255, 255, 255))
    box, area, lines = measure.analyze_layer(np.asarray(img))  # type: ignore[misc]
    assert area == W * H, "the wash is still counted as drawn area"
    assert box != (0, 0, W, H) and 190 <= box[0] <= 215 and 780 <= box[1] <= 830, "the box is the text"
    assert len(lines) == 1


def test_the_cache_key_changes_with_what_the_engine_draws():
    tl = {"project": {"fps": "30"}, "tracks": []}
    same = measure.cache_key(tl, {}, True, "Dialogue: a")
    assert measure.cache_key(tl, {}, True, "Dialogue: a") == same
    assert measure.cache_key(tl, {}, True, "Dialogue: b") != same, "a layout change moves the captions"
    assert measure.cache_key(tl, {}, False, "Dialogue: a") != same, "with and without a face detector"


def test_a_caption_on_grey_is_read_without_its_outline():
    grey = Image.new("RGB", (W, H), (measure.GREY,) * 3)
    d = ImageDraw.Draw(grey)
    d.text((140, 1500), "EU ACHO QUE SIM", font=font(64), fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0))
    box, _area, lines = measure.analyze_caption(np.asarray(grey), fills=[(255, 255, 255)])  # type: ignore[misc]
    plain = measure.analyze_caption(np.asarray(grey))[2][0].font_px  # type: ignore[index]
    assert abs(lines[0].font_px / 64 - 1) <= 0.10, "fill only"
    assert plain > lines[0].font_px * 1.1, "with the outline counted the line would read bigger"
    assert box[1] < lines[0].bbox[1], "the box still includes the outline"


def test_sample_indexes_has_first_middle_last_and_two_per_second():
    idx = measure.sample_indexes(90, 30.0)
    assert idx[0] == 0 and 45 in idx and idx[-1] == 89
    assert [i for i in idx if i % 15 == 0] == [0, 15, 30, 45, 60, 75]
    assert measure.sample_indexes(1, 30.0) == [0] and measure.sample_indexes(0, 30.0) == []


# The element map -------------------------------------------------------------------------------------------


def element(sizes: list[int], *, start: float = 0.0, end: float = 3.0) -> measure.Element:
    """An element sampled while it grows (1/3 of the final size, 2/3, then settled), then drawn full."""
    el = measure.Element("e1", "motion", start, end, "body", True, "x", "callout-box")
    for i, s in enumerate(sizes):
        el.samples.append(measure.Sample(start + i * 0.5, (100, 100, 100 + s, 150), s * 50, []))
    return el


def test_settled_samples_skip_the_entrance_and_near_stays_inside_them():
    el = element([200, 400, 900, 1000, 1000, 600])
    assert [s.area for s in el.settled()] == [45000, 50000, 50000]
    assert el.near(0.0) is None, "still entering"
    assert el.near(1.5) is not None and el.near(1.5).area == 50000  # type: ignore[union-attr]
    assert el.near(2.5) is None, "already leaving"
    assert el.resting_bbox() == (100, 100, 1100, 150)


def test_the_element_map_survives_the_cache():
    el = element([1000, 1000])
    el.samples[0].lines = [measure.Line((100, 100, 500, 150), 61.5)]
    emap = measure.ElementMap(3, W, H, "30/1", [el], [measure.FaceSample(1.0, [(400, 700, 680, 1000)])], key="k")
    back = measure.ElementMap.from_dict(emap.to_dict())
    assert back.to_dict() == emap.to_dict()
    assert back.faces is not None and back.faces[0].boxes == [(400, 700, 680, 1000)]
    none_faces = measure.ElementMap(1, W, H, "30/1", faces=None, faces_note="no OpenCV")
    assert measure.ElementMap.from_dict(none_faces.to_dict()).faces is None


def test_the_face_detector_is_optional():
    detector = measure.opencv_face_detector()
    assert detector is None or callable(detector)  # None when the `vision` extra is not installed


# FFmpeg: the real thing --------------------------------------------------------------------------------------------


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def ffmpeg(*args: str) -> None:
    exe.run_exe(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def has_vp9() -> bool:
    try:
        out = exe.run_exe(["ffmpeg", "-hide_banner", "-codecs"]).stdout
    except Exception:
        return False
    return "libvpx-vp9" in out


@pytest.mark.slow
@needs_ffmpeg
def test_frames_come_back_by_number(tmp_path: Path):
    png = tmp_path / "a.png"
    Image.new("RGB", (64, 48), (200, 30, 30)).save(png)
    video = tmp_path / "v.mp4"
    ffmpeg("-loop", "1", "-framerate", "10", "-t", "2", "-i", str(png), "-pix_fmt", "yuv420p", str(video))
    work = tmp_path / "w"
    work.mkdir()
    frames = measure.extract_frames(["-i", str(video)], [0, 5, 19], work)
    assert sorted(frames) == [0, 5, 19] and frames[5].shape == (48, 64, 4)
    assert frames[5][..., 0].mean() > 150


@pytest.mark.slow
@needs_ffmpeg
def test_a_motion_webm_is_measured_from_its_alpha(tmp_path: Path):
    if not has_vp9():
        pytest.skip("needs libvpx-vp9")
    png = tmp_path / "layer.png"
    Image.fromarray(layer([("Dica importante", 300, 700, 70)])).save(png)
    webm = tmp_path / "clip.webm"
    ffmpeg(
        "-loop",
        "1",
        "-framerate",
        "10",
        "-t",
        "1.5",
        "-i",
        str(png),
        "-c:v",
        "libvpx-vp9",
        "-pix_fmt",
        "yuva420p",
        str(webm),
    )
    tl = {"project": {"fps": "10", "width": W, "height": H}, "tracks": []}
    clip = {
        "id": "callout1",
        "template": "callout-box",
        "at": 20,
        "duration": 15,
        "slot": "callout-left",
        "params": {"text": "Dica importante"},
    }
    work = tmp_path / "w"
    work.mkdir()
    el = measure.measure_motion(clip, webm, tl, work, (W, H))
    assert el.id == "callout1" and el.kind == "motion" and el.has_text and el.text == "Dica importante"
    assert (el.start, el.end) == (2.0, 3.5) and len(el.samples) >= 3
    box = el.resting_bbox()
    assert box is not None and abs(box[0] - 300) <= 8 and 690 <= box[1] <= 720
    px = el.samples[0].lines[0].font_px
    assert abs(px / 70 - 1) <= 0.12


@pytest.mark.slow
@needs_ffmpeg
def test_captions_are_drawn_by_libass_and_measured_where_the_engine_put_them(tmp_path: Path):
    tl = {
        "project": {"title": "t", "format": "9:16", "width": W, "height": H, "fps": "30", "platform": "reels"},
        "tracks": [],
    }
    track = {
        "id": "captions",
        "kind": "caption",
        "preset": "bold-highlight",
        "slot": "caption-bottom",
        "highlight": "word",
        "blocks": [
            {"id": "cap0001", "at": 0, "duration": 60, "lines": ["EU ACHO QUE", "SIM"], "words": []},
            {"id": "cap0002", "at": 62, "duration": 60, "lines": ["CORTE NO PENSAMENTO"], "words": []},
        ],
    }
    work = tmp_path / "w"
    work.mkdir()
    out = measure.measure_captions(tl, track, work, (W, H), None)
    assert [e.id for e in out] == ["cap0001", "cap0002"] and all(e.samples for e in out)
    place = layout.resolve(
        "caption-bottom", W, H, platform_id="reels", text="CORTE NO PENSAMENTO", max_lines=2, size_role="caption"
    )
    box = out[1].resting_bbox()
    assert box is not None
    assert abs((box[0] + box[2]) / 2 - (place.box[0] + place.box[2] / 2)) <= 12, "centred on the slot of the platform"
    assert box[3] <= place.box[1] + place.box[3] + 20, "inside the slot the engine chose"
    sample = out[1].settled()[0]
    assert abs(sample.lines[0].font_px / place.font_px - 1) <= 0.25, "close to the font size in the .ass"
    assert len(out[0].settled()[0].lines) == 2, "the two lines of the first block"
    assert "Dialogue" in to_ass(tl, track)


@pytest.mark.slow
@needs_ffmpeg
def test_a_drawn_face_is_found_on_the_picture_without_overlays(tmp_path: Path):
    img = Image.new("RGB", (540, 960), (30, 60, 90))
    ImageDraw.Draw(img).ellipse((190, 300, 350, 520), fill=(240, 190, 160))  # the "face"
    png = tmp_path / "f.png"
    img.save(png)
    video = tmp_path / "base.mp4"
    ffmpeg("-loop", "1", "-framerate", "10", "-t", "2", "-i", str(png), "-pix_fmt", "yuv420p", str(video))

    def skin(frame: np.ndarray) -> list[tuple[int, int, int, int]]:
        mask = (frame[..., 0] > 200) & (frame[..., 1] > 150) & (frame[..., 2] < 200) & (frame[..., 2] > 120)
        box = measure.bbox_of(mask)
        return [] if box is None else [(box[0], box[1], box[2] - box[0], box[3] - box[1])]

    tl = {"project": {"fps": "10", "width": W, "height": H}, "tracks": []}
    work = tmp_path / "w"
    work.mkdir()
    faces = measure.measure_faces(video, [0.0, 1.0], tl, work, (W, H), skin)
    assert [f.t for f in faces] == [0.0, 1.0]
    x0, y0, x1, y1 = faces[1].boxes[0]
    assert abs(x0 - 380) <= 16 and abs(y0 - 600) <= 16 and abs(x1 - 700) <= 16 and abs(y1 - 1040) <= 16, (
        "back in 1080x1920"
    )


def test_the_ass_filter_path_is_escaped_for_a_filter_graph():
    assert measure._ff(Path("C:/a b/it's.ass")).endswith("it\\'s.ass") and "\\:" in measure._ff(Path("C:/x.ass"))
