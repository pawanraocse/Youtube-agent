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


def test_language_switch_flags_are_never_spoken():
    """espeak marks an English word in a Hindi line as "(en)…(hi)", and Kokoro's vocabulary holds
    brackets and letters, so it spoke them: "en Demo Traders hi" (S2E1, 2026-12-11)."""
    from studio.providers.kokoro import speech_only
    assert speech_only("jeː hɛː (en)dˈɛməʊ tɹˈeɪdəz(hi), pˈʌɾ") == "jeː hɛː dˈɛməʊ tɹˈeɪdəz, pˈʌɾ"
    assert speech_only("(en-us)ɹˈuːl(fr-fr)") == "ɹˈuːl"
    unflagged = "ðə bˈʊk (ɪt fˈɛl) ˈoʊpən"          # a real aside keeps its brackets
    assert speech_only(unflagged) == unflagged


def test_a_clause_numbers_brackets_are_opened_out():
    """"Table 4(B)(2)" reached the voice as "four(B)(two)" and came out garbled."""
    from studio.providers.kokoro import speech_only
    assert speech_only("(en)tˈeɪbəl fˈɔː(bˈiː)(tˈuː(hi)), jˈaːni") == "tˈeɪbəl fˈɔː bˈiː tˈuː, jˈaːni"


def test_only_a_mixed_language_line_gets_a_new_take():
    """The fix changes the sound of these lines alone, so only their cache key may change."""
    from studio.providers.kokoro import KokoroTTS
    tts = KokoroTTS(MODELS)
    assert tts.take_tag("ये है Demo Traders", "hf_alpha")
    assert not tts.take_tag("ये क्रेडिट आपको ख़ुद रिवर्स करना है।", "hf_alpha")
    assert not tts.take_tag("The lion woke.", "am_michael")


@needs_kokoro
def test_a_hindi_line_with_english_words_is_spoken_without_flags(tmp_path: Path, monkeypatch):
    pytest.importorskip("kokoro_onnx")
    from studio.providers.kokoro import KokoroTTS
    tts = KokoroTTS(MODELS)
    engine, spoken = tts._load(), []
    real = engine.create
    monkeypatch.setattr(engine, "create", lambda text, **k: spoken.append((text, k)) or real(text, **k))
    tts.speak("ये है Demo Traders, सैंपल डेटा पर।", tmp_path / "a.wav", voice="hf_alpha")
    tts.speak("ये क्रेडिट आपका है।", tmp_path / "b.wav", voice="hf_alpha")
    (mixed, k1), (plain, k2) = spoken
    assert k1["is_phonemes"] and "(" not in mixed and "dˈɛm" in mixed
    assert not k2.get("is_phonemes") and plain == "ये क्रेडिट आपका है।"      # an unmixed line takes the old path


def test_an_unmixed_lines_take_keeps_its_file(tmp_path: Path):
    from types import SimpleNamespace
    from studio.core.cas import hash_inputs
    from studio.providers.kokoro import KokoroTTS
    from studio.stages.media import _voice_path
    ctx = SimpleNamespace(path=lambda *p: tmp_path.joinpath(*p), fmt=SimpleNamespace(providers={"tts": "kokoro"}))
    tts, before = KokoroTTS(MODELS), lambda line, v: hash_inputs(line, v, "hi", "kokoro", 1.0)[:16]
    plain, mixed = "ये क्रेडिट आपका है।", "ये है Demo Traders"
    assert _voice_path(ctx, tts, plain, "hf_alpha", "hi", 1.0).stem == before(plain, "hf_alpha")
    assert _voice_path(ctx, tts, mixed, "hf_alpha", "hi", 1.0).stem != before(mixed, "hf_alpha")
    assert _voice_path(ctx, object(), mixed, "hf_alpha", "hi", 1.0).stem == before(mixed, "hf_alpha")
