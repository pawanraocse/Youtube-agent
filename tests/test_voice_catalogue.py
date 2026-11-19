"""A-1: the voice catalogue. The index is plain HTML built from voice ids, so it is tested
without loading the Kokoro weights."""

from studio.providers.kokoro import voice_label, write_voice_index


def test_voice_ids_say_their_accent_and_gender():
    assert voice_label("af_bella") == {"id": "af_bella", "name": "bella", "lang": "en-us", "gender": "female"}
    assert voice_label("bm_george")["lang"] == "en-gb"
    assert voice_label("bm_george")["gender"] == "male"
    assert voice_label("xx_odd")["lang"] == "unknown"  # x is not a Kokoro prefix


def test_index_links_one_player_per_voice(tmp_path):
    files = {"am_michael": str(tmp_path / "audition-am_michael.wav"),
             "bf_emma": str(tmp_path / "audition-bf_emma.wav")}
    page = write_voice_index(files, tmp_path).read_text(encoding="utf-8")
    assert page.count("<audio controls") == 2
    assert 'src="audition-am_michael.wav"' in page and 'src="audition-bf_emma.wav"' in page
    assert "en-gb" in page and "female" in page and "male" in page


def test_index_escapes_what_it_writes(tmp_path):
    page = write_voice_index({"am_<x>": str(tmp_path / "a<b>.wav")}, tmp_path).read_text(encoding="utf-8")
    assert "<x>" not in page and "&lt;x&gt;" in page
    assert 'src="a&lt;b&gt;.wav"' in page
