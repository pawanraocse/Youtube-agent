"""Task 9.6: a presenter config may start each framing from its own still beside the host's portrait (`stills:`,
`presenter.start_still`, used by `stages.media._present`; docs/archive/video-quality/12-STILLS-RENDER.md). Tested on
presenter-v2.3 with its `stills` swapped for test files, so these tests need no installed still."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from studio.core.cas import hash_inputs
from studio.core.config import PresenterRender
from studio.providers import presenter as P
from tests.test_presenter import _episode, _mocks, _numbered

FIXTURE = __import__("pathlib").Path(__file__).parent / "fixtures" / "presenter-photographic.yaml"

STILLS = {"wide": "still-wide-aaaaaaaaaaaa.png", "medium": "still-medium-bbbbbbbbbbbb.png",
          "close": "still-close-cccccccccccc.png"}


def _with_stills():
    return replace(PresenterRender.load(FIXTURE), name="presenter-test", sha="0" * 64, stills=STILLS)


def test_start_still_is_found_beside_the_portrait_or_stops_the_shot(tmp_path):
    cfg = _with_stills()
    ref = tmp_path / "ref-v1-x.png"
    with pytest.raises(RuntimeError, match="missing"):
        P.start_still(cfg, "close", ref)
    with pytest.raises(RuntimeError, match="no host portrait"):
        P.start_still(cfg, "close", None)
    (tmp_path / cfg.stills["close"]).write_bytes(b"close")
    assert P.start_still(cfg, "close", ref) == tmp_path / cfg.stills["close"]
    assert P.start_still(cfg, "establishing", ref) is None          # not named: the storyboard's still


def _present(tmp_path, cfg):
    from studio.stages.media import _present

    class FakePresenter:
        VERSION, calls = f"{cfg.name}-{cfg.sha[:12]}", []

        def render(self, *, still, audio, out, duration_ms, framing, camera, seed, prompt, reference):
            self.calls.append((still, out.name))
            _numbered(out, frames=round(duration_ms * 30 / 1000), fps=30, size="64x64")
            return {"renderer": "longcat", "seed": seed, "fallback": None,
                    "lipsync": {"provider": "syncnet", "confidence": 0.9, "offset_ms": 0}}

    FakePresenter.cfg = cfg
    ctx = _episode(tmp_path, {**_mocks(), "presenter": FakePresenter(), "identity": None})
    chars = tmp_path / "chars"
    chars.mkdir()
    portrait = chars / "ref-v1-x.png"
    portrait.write_bytes(b"portrait")
    for framing, name in cfg.stills.items():
        (chars / name).write_bytes(framing.encode())
    board = tmp_path / "board.png"
    board.write_bytes(b"board")
    shot = {"idx": 1, "start_ms": 1500, "end_ms": 3000, "framing": "close", "camera": "drift", "motion": "presenter",
            "prompt": "standing by the wall map", "character_ids": ["host-01"], "still_key": "k"}
    _present(ctx, [shot], {"k": board}, {"host-01": portrait}, lambda s: s["end_ms"] - s["start_ms"])
    audio = ctx.root / "lips" / "001.wav"
    ctx.store.close()
    return FakePresenter.calls[-1], board, chars, hashlib.sha256(audio.read_bytes()).hexdigest()


def _key(still_bytes, audio_sha, cfg):
    seed = P.shot_seed(cfg.seed_salt, "ch-EP01", 1500, 3000)
    return hash_inputs(hashlib.sha256(still_bytes).hexdigest(), audio_sha, 1500, "close", "drift",
                       "standing by the wall map", f"{cfg.name}-{cfg.sha[:12]}", seed)[:16]


def test_without_stills_the_storyboard_still_is_used_and_a_start_still_keys_its_own_clip(tmp_path):
    """No stills: the storyboard's still and the key formula before Task 9.6. With stills: the close still beside the
    portrait, keyed by that still's own sha256 and its config's version, so no such clip shares a key with the other."""
    plain, cfg = replace(PresenterRender.load(FIXTURE), stills={}), _with_stills()
    assert all(P.start_still(plain, f, tmp_path / "ref.png") is None for f in ("wide", "medium", "close"))
    (still0, name0), board, _, audio_sha = _present(tmp_path / "a", plain)
    assert still0 == board and name0 == f"{_key(b'board', audio_sha, plain)}.mp4"
    (still3, name3), _, chars, audio_sha3 = _present(tmp_path / "b", cfg)
    assert still3 == chars / cfg.stills["close"] and audio_sha3 == audio_sha
    assert name3 == f"{_key(b'close', audio_sha, cfg)}.mp4" != name0
    assert json.loads((tmp_path / "b" / "ch" / "episodes" / "EP01" / "presenter.json").read_text())[0]["clip"] == name3


HOST = Path("channels/autotest/characters/host-01")


@pytest.mark.skipif(not HOST.exists(), reason="the host's approved stills are channel content, not in git")
def test_v2_3_starts_from_the_approved_stills_with_their_backgrounds_blurred():
    """2026-11-28: B7E read the wall map's invented lettering behind the host in every host shot. v2.3
    starts each framing from an approved still with its background blurred; each must be attested."""
    host = HOST
    v23 = PresenterRender.load(FIXTURE)
    assert set(v23.stills) == {"wide", "medium", "close"}
    attested = {v["ref"] for v in json.loads((host / "likeness.json").read_text()).values()}
    for framing, name in v23.stills.items():
        still = P.start_still(v23, framing, host / "ref-v1-3bd216cdee2a.png")
        assert name in attested
        assert hashlib.sha256(still.read_bytes()).hexdigest()[:12] in name
