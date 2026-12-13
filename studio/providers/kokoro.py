"""KokoroTTS (REQ-012, LLD §2.2). Kokoro-82M through ONNX Runtime, on the CPU.

Imports no torch, so narration never competes with the image model for the 8 GB
card and the voice stage runs while the GPU renders. The model is loaded once per
process and reused; synthesis is serialised because one ONNX session per process is
the memory-safe shape on an 18 GB WSL budget.
"""

from __future__ import annotations

import re
import subprocess
import threading
from pathlib import Path

from studio.core.config import FFMPEG

#: Kokoro's voice prefix names its language: a/b English, h Hindi, and so on.
LANG_BY_PREFIX = {"a": "en-us", "b": "en-gb", "h": "hi", "e": "es", "f": "fr-fr",
                  "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}
DEFAULT_VOICE = "am_michael"
GENDER_BY_CODE = {"f": "female", "m": "male"}
#: espeak brackets a word in another language with its codes, "(en)dˈɛməʊ(hi)", and Kokoro's
#: vocabulary holds the brackets and the letters, so it speaks them: "en Demo hi".
SWITCH_FLAG = re.compile(r"\([a-z]{2,3}(?:-[a-z]{2,4})*\)")
#: A bracket joined to the word before it, "sixteen(two)" from "16(2)", garbles both words.
JOINED = re.compile(r"(?<=[^\s(])\(([^()]*)\)")


def speech_only(phonemes: str) -> str:
    """The phonemes without espeak's language codes, which are markup and not speech, and with
    a clause number's brackets opened out. An aside, with its space before the bracket, is kept."""
    return JOINED.sub(r" \1", SWITCH_FLAG.sub("", phonemes))


def voice_label(voice: str) -> dict:
    """What a Kokoro voice id says about itself: 'af_bella' is an English (US) female voice."""
    lang = LANG_BY_PREFIX.get(voice[:1], "unknown")
    return {"id": voice, "name": voice.split("_", 1)[-1], "lang": lang,
            "gender": GENDER_BY_CODE.get(voice[1:2], "unknown")}


def write_voice_index(files: dict[str, str], out: Path) -> Path:
    """A.1: one page with a player per voice, so the operator chooses by ear. `files` maps a
    voice id to its wav path. Plain HTML; the wavs sit beside it and are linked by name."""
    import html
    rows = []
    for voice in sorted(files):
        v = voice_label(voice)
        src = html.escape(Path(files[voice]).name)
        rows.append(f"<tr><td>{html.escape(v['id'])}</td><td>{html.escape(v['name'])}</td>"
                    f"<td>{html.escape(v['lang'])}</td><td>{html.escape(v['gender'])}</td>"
                    f"<td><audio controls preload=\"none\" src=\"{src}\"></audio></td></tr>")
    page = ("<!doctype html><meta charset=\"utf-8\"><title>Kokoro voices</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px}"
            "table{border-collapse:collapse}td,th{padding:6px 12px;border-bottom:1px solid #ccc;text-align:left}"
            "</style><h1>Kokoro voices</h1><table><tr><th>id</th><th>name</th><th>language</th>"
            "<th>gender</th><th>sample</th></tr>" + "".join(rows) + "</table>")
    path = out / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return path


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

    def take_tag(self, text: str, voice: str) -> tuple[str, ...]:
        """What the voice cache key gains for a line whose sound changed when the language codes
        stopped being spoken (`speech_only`): English words in another language's voice. Every other line keeps
        its key, so its existing take is reused."""
        english = LANG_BY_PREFIX.get(voice[:1], "en-us").startswith("en")
        return () if english or not re.search("[A-Za-z]", text) else ("speech-only",)

    def speak(self, text: str, out: Path, *, voice: str, lang: str = "en",
              speed: float | None = None) -> Path:
        engine = self._load()          # a missing weight fails here, before any import
        import soundfile as sf
        known = engine.get_voices()
        vid = voice if voice in known else self.default_voice
        kokoro_lang = LANG_BY_PREFIX.get(vid[0], "en-us")
        mixed = bool(self.take_tag(text, vid))
        if mixed:
            text = speech_only(engine.tokenizer.phonemize(text, kokoro_lang))
        with self._lock:
            samples, sr = engine.create(text, voice=vid, speed=speed or self.speed, lang=kokoro_lang,
                                        is_phonemes=mixed)
        out.parent.mkdir(parents=True, exist_ok=True)
        raw = out.with_suffix(".raw.wav")
        tmp = out.with_suffix(".tmp.wav")
        sf.write(str(raw), samples, sr)
        try:
            subprocess.run([*FFMPEG, "-i", str(raw),
                            "-ar", str(self.sample_rate), "-ac", "1", str(tmp)],
                           check=True, capture_output=True)
            tmp.replace(out)          # atomic: no partial WAV is ever left at `out`
        finally:
            raw.unlink(missing_ok=True)
            tmp.unlink(missing_ok=True)
        return out
