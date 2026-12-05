"""Hindi captions: a Devanagari vowel sign is drawn before the consonant it follows in the
text, which only a complex shaper does. libass's default shaper put the sign of "क्रेडिट"
after the "ट", so the word read "क्रेडटि" on screen."""

import subprocess

import pytest

from studio.core.config import FFMPEG, PlatformSpec
from studio.render.captions import burn_captions

HINDI = subprocess.run(["fc-list", ":lang=hi", "family"], capture_output=True, text=True).stdout.strip()


def _frame(video, at=0.5):
    return subprocess.run(FFMPEG + ["-ss", str(at), "-i", str(video), "-frames:v", "1", "-f", "rawvideo",
                                    "-pix_fmt", "gray", "-"], check=True, capture_output=True).stdout


@pytest.mark.skipif(not HINDI, reason="no Devanagari font installed (Noto Sans Devanagari)")
def test_a_hindi_caption_is_shaped_not_drawn_glyph_by_glyph(tmp_path):
    pic = tmp_path / "pic.mp4"
    subprocess.run(FFMPEG + ["-f", "lavfi", "-i", "color=c=0x335577:size=540x960:rate=30", "-t", "1",
                             "-pix_fmt", "yuv420p", str(pic)], check=True, capture_output=True)
    words = [{"word": "क्रेडिट", "start": 0.0, "end": 1.0}]
    out, _ = burn_captions(pic, words, tmp_path / "cap.mp4", spec=PlatformSpec.load("vertical"),
                           style="bold-stroke")
    ass = out.with_suffix(".ass")
    renders = {}
    for mode in ("simple", "complex"):
        renders[mode] = tmp_path / f"{mode}.mp4"
        subprocess.run(FFMPEG + ["-i", str(pic), "-vf", f"ass='{ass}':shaping={mode}", "-c:v", "libx264",
                                 "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                                 str(renders[mode])], check=True, capture_output=True)
    assert _frame(renders["simple"]) != _frame(renders["complex"])   # the shaper matters for this word
    assert _frame(out) == _frame(renders["complex"])


def _ink_height(tmp_path, word):
    """Rows of the frame the burned word covers, outline included."""
    spec = PlatformSpec.load("vertical")
    pic = tmp_path / "pic.mp4"
    if not pic.exists():
        subprocess.run(FFMPEG + ["-f", "lavfi", "-i", f"color=c=0x335577:size={spec.width}x{spec.height}:rate=30",
                                 "-t", "1", "-pix_fmt", "yuv420p", str(pic)], check=True, capture_output=True)
    out, _ = burn_captions(pic, [{"word": word, "start": 0.0, "end": 1.0}], tmp_path / f"{len(word)}.mp4",
                           spec=spec, style="bold-stroke")
    raw, w, bg = _frame(out), spec.width, _frame(pic)[0]
    rows = [y for y in range(spec.height) if any(abs(b - bg) > 40 for b in raw[y * w:(y + 1) * w])]
    return rows[-1] - rows[0] + 1


@pytest.mark.skipif(not HINDI, reason="no Devanagari font installed (Noto Sans Devanagari)")
def test_a_hindi_caption_reads_as_large_as_an_english_one(tmp_path):
    # "कर" has no vowel sign above or below, so its height is the letter body alone. At the
    # English size that body was two thirds of a Latin capital and read as a smaller caption.
    assert _ink_height(tmp_path, "कर") >= 0.8 * _ink_height(tmp_path, "tax")
