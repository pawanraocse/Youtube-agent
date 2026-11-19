"""A-4: effects are placed from the shot plan, only from a clean CC0 library, and land
where the plan puts them."""

import json
import shutil
import subprocess

import pytest

from studio.render import sfx

SHOTS = [
    {"start_ms": 0, "end_ms": 2000, "motion": "kenburns", "still_key": "0.0"},
    {"start_ms": 2000, "end_ms": 4000, "motion": "asset", "transition": "dissolve", "still_key": "0.1"},
    {"start_ms": 4000, "end_ms": 6000, "motion": "asset", "still_key": "0.1"},     # same entry, split
    {"start_ms": 6000, "end_ms": 8000, "motion": "aivideo", "transition": "cut", "still_key": "1.0"},
]


def test_cues_follow_the_shot_plan():
    assert sfx.cues(SHOTS) == [("whoosh", 1750), ("click", 2000), ("impact", 6000)]


def _lib(tmp, entries):
    for e in entries:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=1000:d=0.2",
                        str(tmp / e["file"])], check=True)
    m = tmp / "manifest.json"
    m.write_text(json.dumps({"sfx": entries}))
    return m


def _e(eid, kind, **over):
    e = {"id": eid, "file": f"{eid}.wav", "licence": "CC0-1.0", "source": "https://example.org",
         "tag": kind, "gain_db": -14}
    e.update(over)
    return e


pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is a hard dependency")


@pytest.mark.parametrize("over, says", [
    ({"licence": "CC-BY-4.0"}, "licence 'CC-BY-4.0'"),
    ({"tag": "boom"}, "tag 'boom'"),
    ({"gain_db": 3}, "gain_db"),
    ({"source": ""}, "no `source`"),
])
def test_an_unusable_effect_is_named_and_refused(tmp_path, over, says):
    m = _lib(tmp_path, [_e("w", "whoosh", **over)])
    assert any(says in p for p in sfx.validate(m))
    with pytest.raises(ValueError, match="not usable"):
        sfx.sfx_track(SHOTS, 8000, tmp_path / "out.wav", manifest=m)


def test_track_is_episode_length_with_effects_where_the_plan_puts_them(tmp_path):
    m = _lib(tmp_path, [_e("w", "whoosh"), _e("c", "click")])     # no impact in the library
    out = sfx.sfx_track(SHOTS, 8000, tmp_path / "sfx.wav", key="ep1", manifest=m)
    from studio.render.assemble import probe
    assert abs(float(probe(out)["format"]["duration"]) - 8.0) < 0.05

    def peak(start, dur):
        r = subprocess.run(["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(dur), "-i", str(out),
                            "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        line = next(x for x in r.stderr.splitlines() if "max_volume" in x)
        return float(line.split("max_volume:")[1].split("dB")[0])

    assert peak(1.75, 0.4) > -40          # whoosh before the cut and the click on it
    assert peak(0.0, 1.5) < -80           # silence before
    assert peak(6.0, 1.0) < -80           # the impact cue has no effect in this library


def test_no_matching_effect_means_no_track_and_layer_passes_through(tmp_path):
    m = _lib(tmp_path, [_e("i", "impact")])
    assert sfx.sfx_track(SHOTS[:3], 6000, tmp_path / "sfx.wav", manifest=m) is None
    assert sfx.layer(None, tmp_path / "a.wav", tmp_path / "x.wav") == tmp_path / "a.wav"
    assert sfx.layer(None, None, tmp_path / "x.wav") is None
