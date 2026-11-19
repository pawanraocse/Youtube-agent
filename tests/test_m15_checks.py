"""Known-bad and known-good fixtures for the two M1.5 checks (LLD §2.8)."""

from studio.checks import check_disclosure, check_durations

GOOD = {"ai_generated": True, "models": ["flux2-klein-4b"], "voices": ["kokoro-82m:af_heart"],
        "platform_flags": {"youtube-long": True}}


def test_disclosure_good_passes():
    assert check_disclosure(GOOD, ["youtube-long"]) == []


def test_disclosure_missing_file_blocks():
    assert [f.check for f in check_disclosure(None, ["youtube-long"])] == ["disclosure"]


def test_disclosure_missing_platform_flag_blocks():
    bad = dict(GOOD, platform_flags={})
    assert any("youtube-long" in f.detail for f in check_disclosure(bad, ["youtube-long"]))


def test_disclosure_missing_voice_blocks():
    bad = dict(GOOD, voices=[])
    assert check_disclosure(bad, ["youtube-long"])


def test_durations_good_passes():
    script = [{"text": "one two three four five six seven eight nine ten", "start_ms": 0, "end_ms": 4000}]
    align = [{"word": w, "start": 0, "end": 0} for w in script[0]["text"].split()]
    assert check_durations(align, script) == []


def test_durations_catches_400_wpm_chunk():
    script = [{"text": "one two three four five six seven eight nine ten", "start_ms": 0, "end_ms": 1500}]
    assert [f.check for f in check_durations([], script)] == ["duration"]


def test_durations_catches_missing_speech():
    script = [{"text": "one two three four five six seven eight nine ten", "start_ms": 0, "end_ms": 4000}]
    assert check_durations([{"word": "one", "start": 0, "end": 0.3}], script)


def test_disclosure_must_flag_every_platform_the_channel_posts_to():
    from studio.checks import check_disclosure
    one = dict(GOOD, platform_flags={"youtube-long": True})
    found = check_disclosure(one, ["youtube-long", "tiktok"])
    assert [f.detail for f in found] == ["tiktok requires the synthetic-media flag and it is not set"]
    assert check_disclosure(dict(GOOD, platform_flags={"youtube-long": True, "tiktok": True}),
                            ["youtube-long", "tiktok"]) == []
