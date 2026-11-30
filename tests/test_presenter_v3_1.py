"""Task 9.6: renderers/presenter-v3.1.yaml, presenter-v2.1 started from one approved still per framing, with a camera
the scorer can see (docs/video-quality/12-STILLS-RENDER.md). Each test checks v3.1 against v2.1 directly."""

import hashlib
from pathlib import Path

import pytest

from studio.core.config import PresenterRender
from studio.providers import presenter as P
from studio.render.presenter_post import camera_plan
from tests.test_presenter_start_stills import V21_SHA, _key, _present


def test_v3_1_is_v2_1_with_a_start_still_per_framing_and_a_20_px_s_drift_at_zoom_1_06():
    v31, v21 = PresenterRender.load("presenter-v3.1"), PresenterRender.load("presenter-v2.1")
    assert set(v31.stills) == {"wide", "medium", "close"} and len(set(v31.stills.values())) == 3
    for framing, name in v31.stills.items():        # content-addressed: still-<framing>-<sha256[:12]>.png
        assert name.startswith(f"still-{framing}-") and name.endswith(".png") and not name.startswith("ref-")
    assert (v31.route, v31.default, v31.fallback, v31.seed_salt) == (v21.route, v21.default, v21.fallback,
                                                                      v21.seed_salt)
    assert (v31.renderers, v31.guard, v31.score) == (v21.renderers, v21.guard, v21.score)
    assert {k: v for k, v in v31.post.items() if k != "camera"} == {k: v for k, v in v21.post.items() if k != "camera"}
    cam = v31.post["camera"]
    assert cam["drift_px_s"] == 20 and cam["locate"] == v21.post["camera"]["locate"]
    for f in (*cam["framings"].values(), cam["default"]):
        assert f == {"zoom": 1.06, "push": 0.01}
    # The whole drift and sway of the longest master shot (4.84 s) fit inside the frame at the starting zoom.
    plan = camera_plan(cam, framing="close", face=[0.4, 0.2, 0.2, 0.4], native=(832, 480), seed=1, duration_ms=4840,
                       width=1920, height=1080)
    margin = 20 * 4.84 / 1920 / 2 + cam["sway_px"] / 1920
    assert plan["centre"][0] - 0.5 / 1.06 - margin >= 0 and 1 - plan["centre"][0] - 0.5 / 1.06 - margin >= 0
    assert P.Presenter(v31).VERSION != P.Presenter(v21).VERSION
    assert P.Presenter(v31).licences() == P.Presenter(v21).licences()


def test_v3_1_clip_keys_differ_from_v2_1s_and_v2_1_is_unchanged(tmp_path):
    v21, v31 = PresenterRender.load("presenter-v2.1"), PresenterRender.load("presenter-v3.1")
    assert v21.sha == V21_SHA and v21.stills == {}
    (_, name21), _, _, audio_sha = _present(tmp_path / "a", v21)
    (still31, name31), _, chars, _ = _present(tmp_path / "b", v31)
    assert still31 == chars / v31.stills["close"]
    assert name21 == f"{_key(b'board', audio_sha, v21)}.mp4" and name31 == f"{_key(b'close', audio_sha, v31)}.mp4"
    assert name31 != name21


def test_v3_1s_still_names_match_the_approved_files_when_they_are_installed():
    """The names carry the first 12 hex of each file's sha256; checked when the (gitignored) stills are present."""
    v31 = PresenterRender.load("presenter-v3.1")
    chars = Path(__file__).parents[1] / "channels" / "autotest" / "characters" / "host-01"
    for name in v31.stills.values():
        if not (chars / name).exists():
            pytest.skip("the approved stills are not installed here")
        assert hashlib.sha256((chars / name).read_bytes()).hexdigest()[:12] == name.rsplit("-", 1)[1][:-4]
