"""Task 9.6: a presenter config may start each framing from its own still beside the host's portrait (`stills:`,
`presenter.start_still`, used by `stages.media._present`; docs/video-quality/12-STILLS-RENDER.md). Tested on
presenter-v2.1 with `stills` added, so these tests need no other config; v2.1 itself must be unchanged."""

import hashlib
import json
from dataclasses import replace

import pytest

from studio.core.cas import hash_inputs
from studio.core.config import PresenterRender
from studio.providers import presenter as P
from tests.test_presenter import _episode, _mocks, _numbered

V21_SHA = "3f28f5869dfd45d2801e9e7ff04869a622670f2c1ab0c90e9ef5582324faf6d5"     # the file E40 measured
STILLS = {"wide": "still-wide-aaaaaaaaaaaa.png", "medium": "still-medium-bbbbbbbbbbbb.png",
          "close": "still-close-cccccccccccc.png"}


def _with_stills():
    return replace(PresenterRender.load("presenter-v2.1"), name="presenter-test", sha="0" * 64, stills=STILLS)


def test_v2_1_is_unchanged_and_names_no_start_still(tmp_path):
    v21 = PresenterRender.load("presenter-v2.1")
    assert v21.sha == V21_SHA and v21.stills == {}
    assert P.Presenter(v21).VERSION == "presenter-v2.1-3f28f5869dfd"
    assert all(P.start_still(v21, f, tmp_path / "ref.png") is None for f in ("wide", "medium", "close"))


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


def test_v2_1_keys_are_unchanged_and_a_start_still_keys_its_own_clip(tmp_path):
    """v2.1: the storyboard's still and the key formula before Task 9.6. With stills: the close still beside the portrait,
    keyed by that still's own sha256 and its config's version, so no such clip can share a key with a v2.1 one."""
    v21, cfg = PresenterRender.load("presenter-v2.1"), _with_stills()
    (still21, name21), board, _, audio_sha = _present(tmp_path / "a", v21)
    assert still21 == board and name21 == f"{_key(b'board', audio_sha, v21)}.mp4"
    (still3, name3), _, chars, audio_sha3 = _present(tmp_path / "b", cfg)
    assert still3 == chars / cfg.stills["close"] and audio_sha3 == audio_sha
    assert name3 == f"{_key(b'close', audio_sha, cfg)}.mp4" != name21
    assert json.loads((tmp_path / "b" / "ch" / "episodes" / "EP01" / "presenter.json").read_text())[0]["clip"] == name3


def test_v2_2_starts_each_framing_from_an_operator_approved_still():
    """2026-11-28: EP02's host shots, drawn per episode, scored I3 with the operator. v2.2 is v2.1 with
    the operator's approved per-framing stills; every one must exist and be attested in likeness.json."""
    from pathlib import Path
    host = Path("channels/autotest/characters/host-01")
    v21, v22 = PresenterRender.load("presenter-v2.1"), PresenterRender.load("presenter-v2.2")
    assert set(v22.stills) == {"wide", "medium", "close"}
    attested = {v["ref"] for v in json.loads((host / "likeness.json").read_text()).values()}
    for framing, name in v22.stills.items():
        still = P.start_still(v22, framing, host / "ref-v1-3bd216cdee2a.png")
        assert name in attested
        assert hashlib.sha256(still.read_bytes()).hexdigest()[:12] in name
    assert replace(v22, name=v21.name, sha=v21.sha, stills={}) == v21          # nothing else changed


def test_v2_3_starts_from_the_approved_stills_with_their_backgrounds_blurred():
    """2026-11-28: B7E read the wall map's invented lettering behind the host in every host shot. v2.3
    is v2.2 with each still's background blurred; each must be attested, and its face must match."""
    from pathlib import Path
    host = Path("channels/autotest/characters/host-01")
    v22, v23 = PresenterRender.load("presenter-v2.2"), PresenterRender.load("presenter-v2.3")
    assert set(v23.stills) == {"wide", "medium", "close"} and v23.stills != v22.stills
    attested = {v["ref"] for v in json.loads((host / "likeness.json").read_text()).values()}
    for framing, name in v23.stills.items():
        still = P.start_still(v23, framing, host / "ref-v1-3bd216cdee2a.png")
        assert name in attested
        assert hashlib.sha256(still.read_bytes()).hexdigest()[:12] in name
    assert replace(v23, name=v22.name, sha=v22.sha, stills=v22.stills) == v22  # nothing else changed
