"""The H-2 spike, kept as a test: MuseTalk through `scripts/musetalk_run.py` on a real face.
Skipped unless the spike's `command.json`, CUDA and the autotest host portrait are present,
so the default suite stays model-free on any machine (NFR-010)."""

import json
import subprocess
from pathlib import Path

import pytest

from studio.checks.quality import LIPSYNC_FLOOR
from studio.providers.lipsync import MuseTalkLipSync

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / "data" / "models" / "musetalk" / "command.json"
PORTRAIT = ROOT / "channels" / "autotest" / "characters" / "host-01" / "ref-v1-3bd216cdee2a.png"
VOICE = ROOT / "channels" / "autotest" / "episodes" / "EP01" / "vo_en.wav"

pytestmark = [pytest.mark.slow, pytest.mark.skipif(
    not (COMMAND.exists() and PORTRAIT.exists() and VOICE.exists()), reason="MuseTalk spike not installed")]


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def _frame(video: Path, n: int, out: Path):
    import numpy as np
    from PIL import Image
    _ff("-i", str(video), "-vf", f"select=eq(n\\,{n})", "-frames:v", "1", str(out))
    return np.asarray(Image.open(out).convert("L"), dtype=float)


@pytest.fixture(scope="module")
def still(tmp_path_factory):
    """3 s of the host portrait, which never moves its mouth, and 3 s of the episode's voice."""
    tmp = tmp_path_factory.mktemp("musetalk")
    clip, audio = tmp / "in.mp4", tmp / "in.wav"
    _ff("-loop", "1", "-i", str(PORTRAIT), "-t", "3", "-r", "25",
        "-vf", "crop=640:360:148:0,scale=1280:720", "-pix_fmt", "yuv420p", str(clip))
    _ff("-ss", "3", "-t", "3", "-i", str(VOICE), "-ac", "1", "-ar", "16000", str(audio))
    return clip, audio


def test_musetalk_moves_only_the_lower_face_in_sync(still, tmp_path):
    clip, audio = still
    measure = MuseTalkLipSync(COMMAND).sync(clip, audio, tmp_path / "out.mp4")

    assert measure["provider"] == "musetalk"
    assert measure["confidence"] >= LIPSYNC_FLOOR, measure
    assert abs(measure["offset_ms"]) <= 40, measure
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "json",
         str(tmp_path / "out.mp4")], capture_output=True, text=True, check=True).stdout)["streams"]
    assert {(s["codec_type"], s.get("width")) for s in probe} == {("video", 1280), ("audio", None)}
    before, after = _frame(clip, 25, tmp_path / "a.png"), _frame(tmp_path / "out.mp4", 25, tmp_path / "b.png")
    eyes_up, mouth = slice(0, 330), slice(420, 560)        # rows of the 2x crop: brow line, then the lips
    assert abs(before[eyes_up] - after[eyes_up]).mean() < 3.0, "MuseTalk changed the upper face"
    assert abs(before[mouth, 500:780] - after[mouth, 500:780]).mean() > 2.0, "the mouth did not change"


def test_a_still_mouth_scores_below_the_floor(still):
    """The known-bad case: the portrait as it is, against speech it never mouths."""
    clip, audio = still
    python = json.loads(COMMAND.read_text())["argv"][0]
    out = subprocess.run([python, str(ROOT / "scripts" / "syncnet_score.py"),
                          "--src", str(COMMAND.parent / "src"), "--video", str(clip), "--audio", str(audio)],
                         capture_output=True, text=True, check=True).stdout
    score = json.loads(out.strip().splitlines()[-1])
    assert score["windows"] > 0 and score["confidence"] < LIPSYNC_FLOOR, score
