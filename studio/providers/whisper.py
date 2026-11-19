"""WhisperAlign (REQ-025, LLD §2.3). faster-whisper on the CPU, int8.

Word timings drive the caption cues and the clause-boundary cuts. The model
transcribes rather than force-aligns, so a word it mishears still carries a correct
time — which is all the cuts and the captions need. Captions are therefore built
from the script's own words re-timed onto these spans (`retime_to_script`), never
from the transcript, so a mishearing can never reach the screen.
"""

from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path


class WhisperAlign:
    def __init__(self, model_size: str = "small", *, device: str = "cpu",
                 compute_type: str = "int8", download_root: Path | None = None) -> None:
        self.model_size, self.device, self.compute_type = model_size, device, compute_type
        self.download_root = download_root
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(self.model_size, device=self.device,
                                       compute_type=self.compute_type,
                                       cpu_threads=max(1, (os.cpu_count() or 4) - 1),
                                       download_root=str(self.download_root) if self.download_root else None)
        return self._model

    def align(self, audio: Path, text: str) -> list[dict]:
        self.last_wer = None
        if not text.strip():
            return []
        if not Path(audio).exists():
            raise RuntimeError(f"cannot align: audio missing at {audio}")
        with self._lock:
            segments, _ = self._load().transcribe(_pcm16k(Path(audio)), word_timestamps=True,
                                                  initial_prompt=text[:200], vad_filter=False)
            words = [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
                     for seg in segments for w in (seg.words or []) if w.word.strip()]
            # What was heard against what was written, for LOCK 3's mispronunciation check.
            # Read by b5_voice straight after this call, under the same single caller.
            from studio.checks.policy import word_error_rate
            self.last_wer = round(word_error_rate(text, " ".join(w["word"] for w in words)), 3)
        return retime_to_script(words, text)


def _pcm16k(audio: Path):
    """Decode to the 16 kHz mono float32 array Whisper expects, with ffmpeg.

    faster-whisper's own decoder calls PyAV with a keyword PyAV 19 removed
    (`metadata_errors`), so handing it a path fails on a current install. An array
    skips that decoder entirely."""
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(audio),
                          "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(pcm, dtype=np.float32)


def retime_to_script(heard: list[dict], text: str) -> list[dict]:
    """Put the script's words on the heard words' times.

    The two sequences rarely match one-to-one (numbers spoken as several words, a
    dropped article), so each script word takes the time span at its proportional
    position in the heard sequence. Order and monotonicity are preserved, and the
    words shown on screen are always the ones that were written.
    """
    script = text.split()
    if not heard or not script:
        return []
    out, n = [], len(heard)
    for i, word in enumerate(script):
        a = heard[min(n - 1, int(i * n / len(script)))]
        b = heard[min(n - 1, max(int((i + 1) * n / len(script)) - 1, int(i * n / len(script))))]
        start = a["start"] if not out else max(a["start"], out[-1]["end"])
        out.append({"word": word, "start": round(start, 3), "end": round(max(b["end"], start + 0.05), 3)})
    return out
