"""REQ-013 (pause ±10 ms) and REQ-014 (timeline ±20 ms) measured on the real ffmpeg concat
in `concat_with_silence` (E-2). Voice is a constant non-zero sample and silence is zero,
so each run's length can be read back from the output WAV without a tolerance of its own."""

import wave
from pathlib import Path

from studio.render.assemble import concat_with_silence

RATE = 48000
VOICE = 1000  # any non-zero sample marks speech


def _voice(path: Path, seconds: float) -> Path:
    n = round(seconds * RATE)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(VOICE.to_bytes(2, "little", signed=True) * n)
    return path


def _runs(path: Path) -> tuple[list[tuple[str, float]], float]:
    """Each run of silence or voice as (kind, ms), and the total length in ms."""
    with wave.open(str(path), "rb") as w:
        data = w.readframes(w.getnframes())
    samples = [int.from_bytes(data[i:i + 2], "little", signed=True) for i in range(0, len(data), 2)]
    runs, start = [], 0
    for i in range(1, len(samples) + 1):
        if i == len(samples) or (samples[i] == 0) != (samples[start] == 0):
            kind = "silence" if samples[start] == 0 else "voice"
            runs.append((kind, (i - start) * 1000 / RATE))
            start = i
    return runs, len(samples) * 1000 / RATE


def test_pauses_and_timeline_hold_their_tolerances(tmp_path):
    a = _voice(tmp_path / "a.wav", 0.5)
    b = _voice(tmp_path / "b.wav", 1.2)
    c = _voice(tmp_path / "c.wav", 0.8)
    out = concat_with_silence([(a, 300), (b, 500), (c, 0)], tmp_path / "vo.wav")

    runs, total_ms = _runs(out)
    assert [kind for kind, _ in runs] == ["voice", "silence", "voice", "silence", "voice"]
    silences = [ms for kind, ms in runs if kind == "silence"]
    assert abs(silences[0] - 300) <= 10  # REQ-013
    assert abs(silences[1] - 500) <= 10  # REQ-013
    assert abs(total_ms - (500 + 300 + 1200 + 500 + 800)) <= 20  # REQ-014


def test_a_zero_pause_adds_no_silence_at_the_end(tmp_path):
    a = _voice(tmp_path / "a.wav", 0.25)
    out = concat_with_silence([(a, 0)], tmp_path / "vo.wav")
    runs, total_ms = _runs(out)
    assert runs == [("voice", 250.0)]
    assert abs(total_ms - 250) <= 20  # REQ-014
