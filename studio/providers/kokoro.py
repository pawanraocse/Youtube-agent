"""KokoroTTS (REQ-012, LLD §2.2). Kokoro-82M through ONNX Runtime, on the CPU.

Imports no torch, so narration never competes with the image model for the 8 GB
card and the voice stage runs while the GPU renders. The model is loaded once per
process and reused; synthesis is serialised because one ONNX session per process is
the memory-safe shape on an 18 GB WSL budget.
"""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path

#: Kokoro's voice prefix names its language: a/b English, h Hindi, and so on.
LANG_BY_PREFIX = {"a": "en-us", "b": "en-gb", "h": "hi", "e": "es", "f": "fr-fr",
                  "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}
DEFAULT_VOICE = "am_michael"


class KokoroTTS:
    def __init__(self, model_dir: Path, *, sample_rate: int = 48000, speed: float = 1.0,
                 default_voice: str = DEFAULT_VOICE) -> None:
        self.model = Path(model_dir) / "kokoro-v1.0.onnx"
        self.voices = Path(model_dir) / "voices-v1.0.bin"
        self.sample_rate, self.speed, self.default_voice = sample_rate, speed, default_voice
        self._engine = None
        self._lock = threading.Lock()

    def _load(self):
        if self._engine is None:
            for f in (self.model, self.voices):
                if not f.exists():
                    raise RuntimeError(f"Kokoro-82M weight missing: expected {f} "
                                       "(see README: download model-files-v1.0)")
            from kokoro_onnx import Kokoro
            self._engine = Kokoro(str(self.model), str(self.voices))
        return self._engine

    def voice_ids(self) -> list[str]:
        return list(self._load().get_voices())

    def speak(self, text: str, out: Path, *, voice: str, lang: str = "en") -> Path:
        engine = self._load()          # a missing weight fails here, before any import
        import soundfile as sf
        known = engine.get_voices()
        vid = voice if voice in known else self.default_voice
        kokoro_lang = LANG_BY_PREFIX.get(vid[0], "en-us")
        with self._lock:
            samples, sr = engine.create(text, voice=vid, speed=self.speed, lang=kokoro_lang)
        out.parent.mkdir(parents=True, exist_ok=True)
        raw = out.with_suffix(".raw.wav")
        tmp = out.with_suffix(".tmp.wav")
        sf.write(str(raw), samples, sr)
        try:
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
                            "-ar", str(self.sample_rate), "-ac", "1", str(tmp)],
                           check=True, capture_output=True)
            tmp.replace(out)          # atomic: no partial WAV is ever left at `out`
        finally:
            raw.unlink(missing_ok=True)
            tmp.unlink(missing_ok=True)
        return out
