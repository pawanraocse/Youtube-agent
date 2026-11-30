"""Task 9.7: renderers/presenter-v3.2.yaml, a draft awaiting the operator (docs/video-quality/13-V32.md): v3.1 with the
canonical portrait as the medium start still and new wide and close stills. Checked against v2.1 (committed) directly;
against v3.1 only where that uncommitted file is present. The framing order (medium / close / medium / wide / medium /
close: every cut through the portrait) is the storyboard's; these tests check the stills it relies on."""

import hashlib

import pytest

from studio.core.config import ROOT, PresenterRender
from studio.providers import presenter as P
from tests.test_presenter_start_stills import V21_SHA, _key, _present

PORTRAIT = "ref-v1-3bd216cdee2a.png"
CHARS = ROOT / "channels" / "autotest" / "characters" / "host-01"


def test_v3_2_is_v2_1_with_the_portrait_for_medium_new_wide_and_close_stills_and_v3_1s_camera():
    v32, v21 = PresenterRender.load("presenter-v3.2"), PresenterRender.load("presenter-v2.1")
    assert v32.stills["medium"] == PORTRAIT
    for framing in ("wide", "close"):                # content-addressed: still-<framing>-<sha256[:12]>.png
        name = v32.stills[framing]
        assert name.startswith(f"still-{framing}-") and name.endswith(".png") and not name.startswith("ref-")
    assert set(v32.stills) == {"wide", "medium", "close"} and len(set(v32.stills.values())) == 3
    assert PORTRAIT not in (v32.stills["wide"], v32.stills["close"])   # every cut passes through the portrait
    assert (v32.route, v32.default, v32.fallback, v32.seed_salt) == (v21.route, v21.default, v21.fallback,
                                                                      v21.seed_salt)
    assert (v32.renderers, v32.guard, v32.score) == (v21.renderers, v21.guard, v21.score)
    assert {k: v for k, v in v32.post.items() if k != "camera"} == {k: v for k, v in v21.post.items() if k != "camera"}
    cam = v32.post["camera"]
    assert cam["drift_px_s"] == 20 and cam["locate"] == v21.post["camera"]["locate"]
    assert all(f == {"zoom": 1.06, "push": 0.01} for f in (*cam["framings"].values(), cam["default"]))
    assert P.Presenter(v32).VERSION != P.Presenter(v21).VERSION
    assert P.Presenter(v32).licences() == P.Presenter(v21).licences()


def test_v3_2_differs_from_v3_1_only_in_its_stills():
    if not (ROOT / "renderers" / "presenter-v3.1.yaml").exists():
        pytest.skip("presenter-v3.1 is not in this tree")
    v32, v31 = PresenterRender.load("presenter-v3.2"), PresenterRender.load("presenter-v3.1")
    assert (v32.route, v32.renderers, v32.guard, v32.score, v32.post) == (v31.route, v31.renderers, v31.guard,
                                                                          v31.score, v31.post)
    assert all(v32.stills[f] != v31.stills[f] for f in ("wide", "medium", "close"))
    assert P.Presenter(v32).VERSION != P.Presenter(v31).VERSION


def test_v3_2_clip_keys_differ_from_v2_1s_and_v3_1s_and_v2_1_is_unchanged(tmp_path):
    v21, v32 = PresenterRender.load("presenter-v2.1"), PresenterRender.load("presenter-v3.2")
    assert v21.sha == V21_SHA and v21.stills == {}
    (_, name21), _, _, audio_sha = _present(tmp_path / "a", v21)
    (still32, name32), _, chars, _ = _present(tmp_path / "b", v32)
    assert still32 == chars / v32.stills["close"]
    assert name21 == f"{_key(b'board', audio_sha, v21)}.mp4" and name32 == f"{_key(b'close', audio_sha, v32)}.mp4"
    assert name32 != name21
    if (ROOT / "renderers" / "presenter-v3.1.yaml").exists():
        (_, name31), _, _, _ = _present(tmp_path / "c", PresenterRender.load("presenter-v3.1"))
        assert name32 != name31


def test_v3_2s_still_names_match_the_installed_files():
    """The wide and close names carry the first 12 hex of each file's sha256, and medium is the canonical portrait
    (sha256 a8ec266a...); checked when the (gitignored) stills are present."""
    v32 = PresenterRender.load("presenter-v3.2")
    for framing, name in v32.stills.items():
        if not (CHARS / name).exists():
            pytest.skip("the proposed stills are not installed here")
        sha = hashlib.sha256((CHARS / name).read_bytes()).hexdigest()
        if framing == "medium":
            assert sha.startswith("a8ec266a44302892")
        else:
            assert sha[:12] == name.rsplit("-", 1)[1][:-4]
