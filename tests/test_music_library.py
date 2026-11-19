"""A-2 and A-3: the music library refuses unusable tracks and picks by mood, platform
and episode; a storyboard can pin one track."""

import json
import shutil
from pathlib import Path

import pytest

from studio.providers.music import LibraryMusic, validate_manifest


def _track(tid, **over):
    t = {"id": tid, "file": f"{tid}.wav", "licence": "CC0-1.0", "credit": None,
         "source": "https://example.org/t", "moods": ["calm"], "cleared_for": ["youtube-long"]}
    t.update(over)
    return t


def _library(tmp: Path, tracks: list[dict]) -> Path:
    for t in tracks:
        (tmp / t["file"]).write_bytes(b"RIFF")
    m = tmp / "manifest.json"
    m.write_text(json.dumps({"tracks": tracks}))
    return m


def test_a_clean_library_validates(tmp_path):
    assert validate_manifest(_library(tmp_path, [_track("a"), _track("b", licence="CC-BY-4.0",
                                                                     credit="B by C, CC BY 4.0")])) == []


@pytest.mark.parametrize("over, says", [
    ({"licence": "CC-BY-NC-4.0"}, "licence 'CC-BY-NC-4.0'"),
    ({"licence": "CC-BY-SA-4.0"}, "licence 'CC-BY-SA-4.0'"),
    ({"licence": "CC-BY-4.0"}, "needs a `credit`"),
    ({"source": ""}, "no `source`"),
    ({"moods": ["sad"]}, "moods ['sad']"),
    ({"cleared_for": ["myspace"]}, "unknown platform"),
])
def test_an_unusable_track_is_named(tmp_path, over, says):
    problems = validate_manifest(_library(tmp_path, [_track("a", **over)]))
    assert any(says in p for p in problems), problems


def test_a_missing_file_and_duplicate_id_are_named(tmp_path):
    m = _library(tmp_path, [_track("a"), _track("a")])
    (tmp_path / "a.wav").unlink()
    problems = validate_manifest(m)
    assert any("duplicate id" in p for p in problems) and any("missing" in p for p in problems)


def test_pick_matches_mood_and_platform_and_rotates_by_episode(tmp_path):
    lib = LibraryMusic(_library(tmp_path, [_track("c1"), _track("c2"), _track("c3"),
                                           _track("e1", moods=["epic"]),
                                           _track("c4", cleared_for=["tiktok"])]))
    picks = {lib.pick("calm", key=f"ep{i}")["id"] for i in range(30)}
    assert picks == {"c1", "c2", "c3"}            # never the epic track, never the tiktok-only one
    assert lib.pick("calm", key="ep1") == lib.pick("calm", key="ep1")
    assert lib.pick("tense", key="ep1") is None   # no match is narration only, not a wrong mood


def test_a_pinned_track_wins_and_an_unknown_pin_is_refused(tmp_path):
    lib = LibraryMusic(_library(tmp_path, [_track("c1"), _track("e1", moods=["epic"])]))
    assert lib.pick("calm", track="e1")["id"] == "e1"
    with pytest.raises(ValueError, match="'nope' is pinned"):
        lib.pick("calm", track="nope")


def test_an_invalid_library_is_refused_not_skipped(tmp_path):
    lib = LibraryMusic(_library(tmp_path, [_track("c1"), _track("bad", licence="CC-BY-ND-4.0")]))
    with pytest.raises(ValueError, match="not usable"):
        lib.pick("calm", key="ep1")


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is a hard dependency")
def test_score_writes_the_bed_to_length(tmp_path):
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=2",
                    str(tmp_path / "src.wav")], check=True)
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({"tracks": [_track("c1", file="src.wav")]}))
    out = LibraryMusic(m).score("calm", 5000, tmp_path / "bed.wav", key="ep1")
    assert out["id"] == "c1" and Path(out["file"]) == tmp_path / "bed.wav"
    from studio.render.assemble import probe
    assert abs(float(probe(tmp_path / "bed.wav")["format"]["duration"]) - 5.0) < 0.05
