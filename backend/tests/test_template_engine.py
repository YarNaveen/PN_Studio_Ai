"""Template engine tests. Rendering tests need FFmpeg (installed in CI) but never a GPU."""

from pathlib import Path

import pytest
from PIL import Image

from pn_studio.core.tools import find_tool, probe_duration, probe_video
from pn_studio.devtools.samples import make_sample_photos
from pn_studio.engines.base import ReelSpec, Segment, TextCard, frame_size
from pn_studio.engines.fonts import has_devanagari
from pn_studio.engines.photo_prep import compose_canvas
from pn_studio.engines.styles import STYLES, get_style
from pn_studio.engines.template_ffmpeg import TemplateFFmpegEngine

needs_ffmpeg = pytest.mark.skipif(find_tool("ffmpeg") is None, reason="ffmpeg not installed")


def test_frame_sizes_are_even_and_correct() -> None:
    assert frame_size("9:16", 480) == (480, 854)
    assert frame_size("16:9", 720) == (1280, 720)
    assert frame_size("1:1", 480) == (480, 480)
    with pytest.raises(ValueError):
        frame_size("4:3", 480)


def test_devanagari_detection() -> None:
    assert has_devanagari("सालगिरह मुबारक")
    assert not has_devanagari("Happy Anniversary")


def test_unknown_style_raises() -> None:
    assert "romantic" in STYLES
    with pytest.raises(ValueError):
        get_style("disco")


def test_canvas_keeps_whole_portrait_photo() -> None:
    portrait = Image.new("RGB", (300, 600), (200, 50, 50))
    canvas = compose_canvas(portrait, (854, 480))
    assert canvas.size == (854, 480)
    # centre pixel is the photo colour (photo is visible, not cropped away)
    assert canvas.getpixel((427, 240)) == (200, 50, 50)


def test_motion_expressions_rotate() -> None:
    exprs = {TemplateFFmpegEngine._motion(i, 48, 0.1) for i in range(4)}
    assert len(exprs) == 4


@needs_ffmpeg
def test_build_short_reel(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 3)
    out = tmp_path / "reel.mp4"
    spec = ReelSpec(
        segments=[Segment(p) for p in photos],
        out_path=out,
        style="festive",
        aspect="9:16",
        duration_s=8,
        height=240,
        title=TextCard(["Happy Birthday", "जन्मदिन मुबारक"], 2.0),
        outro=TextCard(["Made with PN Studio AI"], 1.5),
        watermark="PN Studio AI – Preview",
    )
    engine = TemplateFFmpegEngine(tmp_path / "temp", tmp_path / "cache")
    engine.build_reel(spec)
    assert out.exists()
    info = probe_video(out)
    assert (info["width"], info["height"]) == ("240", "426")
    assert abs(probe_duration(out) - 8) < 0.6
    assert not any((tmp_path / "temp").iterdir())  # temp files cleaned up


@needs_ffmpeg
def test_silent_reel_without_extras(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 2)
    out = tmp_path / "plain.mp4"
    spec = ReelSpec(
        segments=[Segment(p) for p in photos],
        out_path=out,
        style="tribute",
        aspect="1:1",
        duration_s=5,
        height=240,
        music=None,
        overlay=None,
    )
    TemplateFFmpegEngine(tmp_path / "temp", tmp_path / "cache").build_reel(spec)
    assert probe_video(out)["width"] == "240"
