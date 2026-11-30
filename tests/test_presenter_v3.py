"""Task 9.6: renderers/presenter-v3.yaml, presenter-v2.1 started from one approved still per framing
(docs/video-quality/12-STILLS-RENDER.md). Each test checks v3 against v2.1 directly."""

import hashlib
from pathlib import Path

import pytest

from studio.core.config import PresenterRender
from studio.providers import presenter as P
from tests.test_presenter_start_stills import _key, _present


def test_v3_is_v2_1_with_a_start_still_per_framing_and_the_camera_near_zoom_1():
    v3, v21 = PresenterRender.load("presenter-v3"), PresenterRender.load("presenter-v2.1")
    assert set(v3.stills) == {"wide", "medium", "close"} and len(set(v3.stills.values())) == 3
    for framing, name in v3.stills.items():         # content-addressed: still-<framing>-<sha256[:12]>.png
        assert name.startswith(f"still-{framing}-") and name.endswith(".png") and not name.startswith("ref-")
    assert (v3.route, v3.default, v3.fallback, v3.seed_salt) == (v21.route, v21.default, v21.fallback, v21.seed_salt)
    assert (v3.renderers, v3.guard, v3.score) == (v21.renderers, v21.guard, v21.score)
    assert {k: v for k, v in v3.post.items() if k != "camera"} == {k: v for k, v in v21.post.items() if k != "camera"}
    cam = v3.post["camera"]
    for f in (*cam["framings"].values(), cam["default"]):
        assert 1 < f["zoom"] <= 1.05 and f.get("push", 0) > 0 and "face_x" not in f
    assert cam["drift_px_s"] > 0 and cam["locate"] == v21.post["camera"]["locate"]
    assert P.Presenter(v3).VERSION != P.Presenter(v21).VERSION
    assert P.Presenter(v3).licences() == P.Presenter(v21).licences()


def test_v3s_still_names_match_the_approved_files_when_they_are_installed():
    """The names carry the first 12 hex of each file's sha256; checked when the (gitignored) stills are present."""
    v3 = PresenterRender.load("presenter-v3")
    chars = Path(__file__).parents[1] / "channels" / "autotest" / "characters" / "host-01"
    for name in v3.stills.values():
        if not (chars / name).exists():
            pytest.skip("the approved stills are not installed here")
        assert hashlib.sha256((chars / name).read_bytes()).hexdigest()[:12] == name.rsplit("-", 1)[1][:-4]


def test_v3_clip_keys_differ_from_v2_1s(tmp_path):
    """The same shot keys a v2.1 clip and a v3 clip apart: v3 starts from the close still and has its own version."""
    v21, v3 = PresenterRender.load("presenter-v2.1"), PresenterRender.load("presenter-v3")
    (_, name21), _, _, audio_sha = _present(tmp_path / "a", v21)
    (still3, name3), _, chars, _ = _present(tmp_path / "b", v3)
    assert still3 == chars / v3.stills["close"]
    assert name3 == f"{_key(b'close', audio_sha, v3)}.mp4" and name21 == f"{_key(b'board', audio_sha, v21)}.mp4"
    assert name3 != name21
