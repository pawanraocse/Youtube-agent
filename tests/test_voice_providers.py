"""KokoroTTS and WhisperAlign (LLD §2.2, §2.3). Skipped when the weights are absent
(NFR-010: the default suite must run on a machine with no models)."""

import subprocess
import sys
from pathlib import Path

import pytest

from studio.providers.whisper import retime_to_script

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "data" / "models"
needs_kokoro = pytest.mark.skipif(not (MODELS / "kokoro-v1.0.onnx").exists(), reason="Kokoro weights absent")


def test_importing_kokoro_provider_does_not_import_torch():
    code = "import sys, studio.providers.kokoro; print('torch' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_missing_weight_names_the_path(tmp_path: Path):
    from studio.providers.kokoro import KokoroTTS
    with pytest.raises(RuntimeError, match="kokoro-v1.0.onnx"):
        KokoroTTS(tmp_path).speak("hello", tmp_path / "x.wav", voice="am_michael")


@needs_kokoro
def test_kokoro_writes_48k_mono_of_plausible_length(tmp_path: Path):
    pytest.importorskip("kokoro_onnx")
    from studio.providers.kokoro import KokoroTTS
    out = KokoroTTS(MODELS).speak("Rama left Ayodhya at dawn, and the whole city wept.",
                                  tmp_path / "c.wav", voice="am_michael")
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels:format=duration",
                           "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout.split()
    assert info[0].startswith("48000") and info[0].endswith(",1")
    assert 2.0 < float(info[-1]) < 6.0


@needs_kokoro
def test_kokoro_is_deterministic(tmp_path: Path):
    pytest.importorskip("kokoro_onnx")
    from studio.providers.kokoro import KokoroTTS
    tts = KokoroTTS(MODELS)
    a = tts.speak("The same words twice.", tmp_path / "a.wav", voice="af_heart").read_bytes()
    b = tts.speak("The same words twice.", tmp_path / "b.wav", voice="af_heart").read_bytes()
    assert a == b


def test_retime_keeps_script_words_and_monotonic_times():
    heard = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, w in enumerate("in nineteen ninety one".split())]
    out = retime_to_script(heard, "in 1991")
    assert [w["word"] for w in out] == ["in", "1991"]
    assert all(b["start"] >= a["end"] for a, b in zip(out, out[1:]))


def test_retime_empty_is_empty():
    assert retime_to_script([], "words") == [] and retime_to_script([{"word": "a", "start": 0, "end": 1}], "") == []


needs_whisper = pytest.mark.skipif(not (MODELS / "hf" / "hub" / "models--Systran--faster-whisper-small").exists(),
                                   reason="faster-whisper weights absent")


@needs_kokoro
@needs_whisper
def test_whisper_aligns_real_speech_to_the_script_words(tmp_path: Path, monkeypatch):
    """Through the real decoder path: a path in, the script's own words out, in order
    and inside the audio. Caught a PyAV 19 incompatibility the unit tests could not."""
    pytest.importorskip("faster_whisper")
    monkeypatch.setenv("HF_HOME", str(MODELS / "hf"))
    from studio.providers.kokoro import KokoroTTS
    from studio.providers.whisper import WhisperAlign
    text = "The lion woke, and the little mouse ran for its life."
    wav = KokoroTTS(MODELS).speak(text, tmp_path / "c.wav", voice="am_michael")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(wav)], capture_output=True, text=True, check=True).stdout)
    words = WhisperAlign("small").align(wav, text)
    assert [w["word"] for w in words] == text.split()
    assert all(a["end"] <= b["start"] + 1e-6 for a, b in zip(words, words[1:]))
    assert words[0]["start"] < 1.0 and words[-1]["end"] <= dur + 0.1


def test_the_cli_and_every_provider_import_no_media_library():
    """NFR-010: without the `media` extra the CLI, the mock walk and this suite still
    run, because every heavy library is imported inside the call that needs it."""
    code = ("import sys, studio.__main__, studio.pipeline, studio.providers, studio.providers.gpu,"
            " studio.providers.whisper, studio.providers.kokoro, studio.providers.youtube;"
            " print(sorted(m for m in ('torch','diffusers','transformers','faster_whisper','kokoro_onnx')"
            " if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
