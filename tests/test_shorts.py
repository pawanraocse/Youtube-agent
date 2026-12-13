"""A 9:16 short cut from a finished long cut, with no new render (studio/render/shorts.py)."""

import json
import subprocess

import pytest

from studio.core.config import FFMPEG
from studio.render.assemble import probe
from studio.render.shorts import TAIL_MS, make_short, rebase_words, spans

TIMELINE = [{"start_ms": 0, "end_ms": 900, "text": "a"}, {"start_ms": 1200, "end_ms": 2000, "text": "b"},
            {"start_ms": 2300, "end_ms": 3100, "text": "c"}, {"start_ms": 3500, "end_ms": 3900, "text": "d"}]


def test_consecutive_sentences_are_one_run_that_keeps_their_pauses():
    assert spans(TIMELINE, [0, 1]) == [(0, 2300)]                  # the tail stops at the next line


def test_a_gap_makes_two_runs_and_the_last_line_gets_its_tail():
    assert spans(TIMELINE, [0, 3]) == [(0, 1200), (3500, 3900 + TAIL_MS)]


@pytest.mark.parametrize("bad", [[], [2, 1], [1, 1], [9]])
def test_a_cut_list_that_names_no_real_sentences_in_order_is_refused(bad):
    with pytest.raises(ValueError):
        spans(TIMELINE, bad)


def test_captions_follow_their_words_onto_the_shorts_clock():
    words = [{"word": "a", "start": 0.1, "end": 0.5}, {"word": "skip", "start": 1.3, "end": 1.6},
             {"word": "d", "start": 3.6, "end": 3.8}]
    got = rebase_words(words, [(0, 1200), (3500, 4300)])
    assert [w["word"] for w in got] == ["a", "d"]
    assert got[1]["start"] == pytest.approx(1.2 + 0.1)              # 1.2 s of the first run, then 0.1 s in


def _ffmpeg(*args):
    subprocess.run([*FFMPEG, *args], check=True, capture_output=True)


def test_a_short_is_portrait_and_as_long_as_its_runs(tmp_path):
    root = tmp_path / "EP01"
    root.mkdir()
    _ffmpeg("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30", "-t", "4", "-pix_fmt", "yuv420p",
            str(root / "picture.mp4"))
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "4", "-ac", "1",
            str(root / "vo_en.wav"))
    (root / "vo_timeline.json").write_text(json.dumps(TIMELINE))
    (root / "alignment.json").write_text(json.dumps([{"word": "a", "start": 0.1, "end": 0.5},
                                                     {"word": "d", "start": 3.6, "end": 3.8}]))
    (root / "shots.json").write_text(json.dumps([{"idx": 0, "start_ms": 0, "end_ms": 2000, "motion": "presenter"},
                                                 {"idx": 1, "start_ms": 2000, "end_ms": 4000, "motion": "kenburns"}]))
    made = make_short(root, [0, 3], root_dir=tmp_path)
    info = probe(root / "short" / "short.mp4")
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert float(info["format"]["duration"]) == pytest.approx(1.2 + 0.5, abs=0.1)
    assert made["runs_ms"] == [(0, 1200), (3500, 4000)]          # the last tail stops at the voice's end
    assert json.loads((root / "short" / "short.json").read_text())["lines"] == ["a", "d"]


def test_a_short_over_the_platform_cap_is_refused(tmp_path):
    long = [{"start_ms": i * 10000, "end_ms": i * 10000 + 9000, "text": str(i)} for i in range(12)]
    root = tmp_path / "EP01"
    root.mkdir()
    (root / "vo_timeline.json").write_text(json.dumps(long))
    with pytest.raises(ValueError, match="at most"):
        make_short(root, list(range(12)), root_dir=tmp_path)


def test_a_cropped_shot_can_be_moved_onto_its_subject(tmp_path):
    from studio.render.shorts import portrait_picture

    _ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180:d=1,format=yuv420p", "-f", "lavfi",
            "-i", "color=white:s=320x180:d=1,format=yuv420p", "-filter_complex", "hstack", "-r", "30",
            str(tmp_path / "pic.mp4"))                              # dark left half, light right half
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 1000, "motion": "presenter"}]

    def mean(centre, name):
        out = portrait_picture(shots, tmp_path / "pic.mp4", tmp_path / name / "p.mp4", root_dir=tmp_path,
                               width=90, height=160, crop_x={0: centre})
        raw = subprocess.run([*FFMPEG, "-i", str(out), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                             capture_output=True, check=True).stdout
        return sum(raw) / len(raw)

    assert mean(0.1, "left") < 40 and mean(0.9, "right") > 215
    with pytest.raises(ValueError, match="between 0 and 1"):
        mean(1.5, "bad")


def test_a_shorts_captions_are_sized_for_a_phone(tmp_path):
    # 56 px phrase captions were 3% of a 1920-tall frame and read as small; a short burns them at 1.5x.
    import math
    from studio.render.shorts import SHORT_CAPTION_SCALE
    root = tmp_path / "EP01"
    root.mkdir()
    _ffmpeg("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30", "-t", "4", "-pix_fmt", "yuv420p",
            str(root / "picture.mp4"))
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "4", "-ac", "1",
            str(root / "vo_en.wav"))
    (root / "vo_timeline.json").write_text(json.dumps(TIMELINE))
    (root / "alignment.json").write_text(json.dumps([{"word": "a", "start": 0.1, "end": 0.5}]))
    (root / "shots.json").write_text(json.dumps([{"idx": 0, "start_ms": 0, "end_ms": 4000, "motion": "presenter"}]))
    make_short(root, [0], root_dir=tmp_path)
    style = next(l for l in (root / "short" / "picture_captioned.ass").read_text().splitlines()
                 if l.startswith("Style: Cap,"))
    assert int(style.split(",")[2]) == math.ceil(56 * SHORT_CAPTION_SCALE) == 84
