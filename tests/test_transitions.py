"""V-1: dissolves and dips join shots without moving the cut or the length. Solid-colour
clips make the picture readable: a red clip then a blue clip, so the frame at each time
says which shot is on screen."""

import subprocess
from pathlib import Path

import pytest

from studio.core.schemas import StoryboardShot
from studio.render.assemble import concat_with_transitions


def _solid(path: Path, colour: str, seconds: float) -> Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c={colour}:s=320x180:r=30:d={seconds}", "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", str(path)], check=True)
    return path


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], check=True, capture_output=True, text=True)
    return float(out.stdout)


def _mean_rgb(path: Path, at_s: float) -> tuple[float, float, float]:
    raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{at_s:.3f}", "-i", str(path),
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    px = len(raw) // 3
    return tuple(sum(raw[c::3]) / px for c in range(3))  # type: ignore[return-value]


@pytest.fixture
def red_blue(tmp_path):
    return _solid(tmp_path / "red.mp4", "red", 1.0), _solid(tmp_path / "blue.mp4", "blue", 1.0)


def test_all_cuts_is_a_plain_join(tmp_path, red_blue):
    out = concat_with_transitions(list(red_blue), ["cut", "cut"], tmp_path / "pic.mp4")
    assert abs(_duration(out) - 2.0) < 0.05
    assert _mean_rgb(out, 0.5)[0] > 200 and _mean_rgb(out, 1.5)[2] > 200
    assert _mean_rgb(out, 0.95)[0] > 200 and _mean_rgb(out, 1.0)[2] > 200  # the cut is at 1.0 s


def test_dissolve_keeps_length_and_is_centred_on_the_cut(tmp_path, red_blue):
    out = concat_with_transitions(list(red_blue), ["cut", "dissolve"], tmp_path / "pic.mp4")
    assert abs(_duration(out) - 2.0) < 0.05
    assert _mean_rgb(out, 0.5)[0] > 200                   # well before the dissolve: all red
    assert _mean_rgb(out, 1.5)[2] > 200                   # well after: all blue
    mid = _mean_rgb(out, 1.0)                             # the cut itself: half and half
    assert 60 < mid[0] < 200 and 60 < mid[2] < 200


def test_dip_to_black_is_black_on_the_cut_and_symmetric(tmp_path, red_blue):
    out = concat_with_transitions(list(red_blue), ["cut", "dip_black"], tmp_path / "pic.mp4")
    assert abs(_duration(out) - 2.0) < 0.05
    assert max(_mean_rgb(out, 1.0)) < 60                  # black on the cut
    fading_out = _mean_rgb(out, 0.9)                      # half way down the outgoing fade
    fading_in = _mean_rgb(out, 1.1)                       # half way up the incoming fade
    assert 60 < fading_out[0] < 200 and fading_out[2] < 20
    assert 60 < fading_in[2] < 200 and fading_in[0] < 20
    assert _mean_rgb(out, 0.5)[0] > 200 and _mean_rgb(out, 1.5)[2] > 200


def test_three_shots_with_two_different_transitions(tmp_path, red_blue):
    green = _solid(tmp_path / "green.mp4", "green", 1.0)
    out = concat_with_transitions([*red_blue, green], ["cut", "dissolve", "dip_black"], tmp_path / "pic.mp4")
    assert abs(_duration(out) - 3.0) < 0.06


def test_a_shot_shorter_than_its_transition_is_refused(tmp_path):
    short = _solid(tmp_path / "short.mp4", "red", 0.3)
    long = _solid(tmp_path / "long.mp4", "blue", 1.0)
    with pytest.raises(ValueError, match="shorter than its dissolve"):
        concat_with_transitions([short, long], ["cut", "dissolve"], tmp_path / "pic.mp4")


def test_an_unknown_transition_is_refused(tmp_path, red_blue):
    with pytest.raises(ValueError, match="unknown transition 'wipe'"):
        concat_with_transitions(list(red_blue), ["cut", "wipe"], tmp_path / "pic.mp4")


def test_storyboard_accepts_only_the_three_joins():
    base = {"chunk": 0, "prompt": "a red room at dusk", "motion": "kenburns"}
    assert StoryboardShot(**base).transition == "cut"
    assert StoryboardShot(**base, transition="dissolve").transition == "dissolve"
    with pytest.raises(ValueError):
        StoryboardShot(**base, transition="whip_pan")


def _red_lut(path: Path) -> Path:
    """A 2-point .cube that maps every colour to pure red: the grade is unmistakable."""
    path.write_text("LUT_3D_SIZE 2\n" + "1.0 0.0 0.0\n" * 8)
    return path


def test_a_grade_applies_to_graded_clips_only_and_forces_a_re_encode(tmp_path):
    """V-4: a channel LUT grades every shot but the charts, even on an all-cut picture."""
    a = _solid(tmp_path / "a.mp4", "blue", 1.0)
    b = _solid(tmp_path / "b.mp4", "blue", 1.0)
    out = concat_with_transitions([a, b], ["cut", "cut"], tmp_path / "out.mp4",
                                  lut=_red_lut(tmp_path / "red.cube"), graded=[True, False])
    r, g, bl = _mean_rgb(out, 0.5)
    assert r > 200 and bl < 50           # graded: blue became red
    r, g, bl = _mean_rgb(out, 1.5)
    assert bl > 200 and r < 50           # ungraded chart stays blue
    assert abs(_duration(out) - 2.0) < 0.05


def test_a_missing_lut_is_refused(tmp_path):
    a = _solid(tmp_path / "a.mp4", "blue", 1.0)
    with pytest.raises(FileNotFoundError, match="grade LUT"):
        concat_with_transitions([a], ["cut"], tmp_path / "o.mp4", lut=tmp_path / "none.cube")
