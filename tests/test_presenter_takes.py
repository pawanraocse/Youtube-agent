"""Task 9.5: best-of-N seeds for one presenter shot (docs/archive/video-quality/11-STILLS-SEEDS-RESTORE.md §3).

A shot's `take` picks another seed for the same shot; take 0 (or none) is the original seed, so every
existing clip keeps its seed and cache key. scripts/presenter_takes.py ranks the takes by each floor."""

import hashlib
import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest

from studio.core.cas import hash_inputs
from studio.providers import presenter as P
from tests.test_presenter import _episode, _mocks, _numbered

SCRIPTS = Path(__file__).parents[1] / "scripts"


def _script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_take_zero_is_the_original_seed_and_other_takes_are_new_ones():
    old = int.from_bytes(hashlib.sha256(b"presenter-v1:autotest-EP01:51100:53800").digest()[:4], "big") & 0x7FFFFFFF
    assert P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800) == old == 822623828   # v2.1 shot 1's seed
    assert P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800, 0) == old
    takes = {P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800, k) for k in range(4)}
    assert len(takes) == 4 and all(0 <= s < 2 ** 31 for s in takes)
    assert P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800, 2) == \
        P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800, 2)
    with pytest.raises(ValueError):
        P.shot_seed("presenter-v1", "autotest-EP01", 51100, 53800, -1)


def _present(tmp_path, shot_extra):
    from studio.stages.media import _present

    class FakePresenter:
        cfg = replace(P.PresenterRender.load("presenter-v2.3"), stills={})
        VERSION, calls = "presenter-v1-test", []

        def render(self, *, still, audio, out, duration_ms, framing, camera, seed, prompt, reference):
            self.calls.append((seed, out.name))
            _numbered(out, frames=round(duration_ms * 30 / 1000), fps=30, size="64x64")
            return {"renderer": "longcat", "seed": seed, "fallback": None,
                    "lipsync": {"provider": "syncnet", "confidence": 0.9, "offset_ms": 0}}

    ctx = _episode(tmp_path, {**_mocks(), "presenter": FakePresenter(), "identity": None})
    still = tmp_path / "still.png"
    still.write_bytes(b"still")
    shot = {"idx": 1, "start_ms": 1500, "end_ms": 3000, "framing": "close", "camera": "drift", "motion": "presenter",
            "prompt": "standing by the wall map", "character_ids": ["host-01"], "still_key": "k", **shot_extra}
    _present(ctx, [shot], {"k": still}, {}, lambda s: s["end_ms"] - s["start_ms"])
    rec = json.loads((ctx.root / "presenter.json").read_text())[0]
    ctx.store.close()
    return FakePresenter.calls[-1], rec


def test_a_shot_without_a_take_keeps_its_seed_and_cache_key(tmp_path):
    """The key formula before Task 9.5, computed here by hand: a shot with no take (or take 0) still gets it."""
    (seed, name), rec = _present(tmp_path / "a", {})
    want_seed = P.shot_seed("presenter-v1", "ch-EP01", 1500, 3000)
    audio = tmp_path / "a" / "ch" / "episodes" / "EP01" / "lips" / "001.wav"
    want_key = hash_inputs(hashlib.sha256(b"still").hexdigest(), hashlib.sha256(audio.read_bytes()).hexdigest(),
                           1500, "close", "drift", "standing by the wall map", "presenter-v1-test", want_seed)[:16]
    assert (seed, name) == (want_seed, f"{want_key}.mp4") and "take" not in rec
    (seed0, name0), rec0 = _present(tmp_path / "b", {"take": 0})
    assert (seed0, name0) == (seed, name) and "take" not in rec0


def test_another_take_renders_the_same_shot_with_a_new_seed_into_a_new_clip(tmp_path):
    (seed, name), _ = _present(tmp_path / "a", {})
    (seed1, name1), rec1 = _present(tmp_path / "b", {"take": 1})
    assert seed1 == P.shot_seed("presenter-v1", "ch-EP01", 1500, 3000, 1) != seed
    assert name1 != name and rec1["take"] == 1 and rec1["seed"] == seed1


def test_presenter_validate_reads_one_take_per_shot():
    pv = _script("presenter_validate")
    assert pv.shot_takes(None, 2) == [0, 0]
    assert pv.shot_takes("0,2", 2) == [0, 2]
    for bad in ("1", "1,-1"):
        with pytest.raises(SystemExit):
            pv.shot_takes(bad, 2)


def _score(**over):
    s = {"lipsync": {"confidence": 1.0, "offset_ms": 0}, "identity": {"cosine_mean": 0.80, "cosine_min": 0.70},
         "mouth_detail": {"mean": 7.0, "p10": 5.5}, "head_motion": {"yaw_range_deg": 25.0, "pitch_range_deg": 12.0},
         "mouth_activity": 0.02, "body_motion": {"p95_px_s": 40.0, "mean_px_s": 12.0},
         "camera_motion": {"speed_px_s": 8.0}, "face_sharpness": 95.0, "flicker": 0.4, "noise_sigma": 0.6,
         "face_height_ratio": 0.30}
    for path, v in over.items():
        d = s
        *head, last = path.split("__")
        for k in head:
            d = d[k]
        d[last] = v
    return s


def test_takes_passing_every_floor_rank_first_then_by_their_weakest_margin_never_a_sum():
    pt = _script("presenter_takes")
    takes = {
        "fails_one": pt.judge(_score(mouth_detail__p10=4.9, body_motion__p95_px_s=90.0)),
        "thin": pt.judge(_score(head_motion__pitch_range_deg=10.2, body_motion__p95_px_s=90.0)),  # big gestures
        "even": pt.judge(_score()),
        "fails_two": pt.judge(_score(mouth_detail__p10=4.0, head_motion__pitch_range_deg=9.0)),
    }
    ranked = pt.rank(takes)
    assert [r["take"] for r in ranked] == ["even", "thin", "fails_one", "fails_two"]
    assert ranked[0]["passes_all"] and ranked[1]["passes_all"] and ranked[1]["weakest"] == "pitch"
    assert ranked[2]["misses"] == ["mouth p10"] and ranked[3]["misses"] == ["mouth p10", "pitch"]


def test_takes_read_gestures_without_the_camera_and_face_size_only_on_close_shots():
    pt = _script("presenter_takes")
    nocam = _score(body_motion__p95_px_s=20.0)
    rows = {r["floor"]: r for r in pt.judge(_score(), nocam)}
    assert rows["gestures p95"]["value"] == 20.0 and not rows["gestures p95"]["pass"]
    assert rows["yaw"]["value"] == 25.0                                 # head angles stay the delivered clip's
    assert "face px @1080" not in rows
    close = {r["floor"]: r for r in pt.judge(_score(face_height_ratio=0.25), close=True)}
    assert close["face px @1080"]["value"] == 270.0 and not close["face px @1080"]["pass"]
    missing = {r["floor"]: r for r in pt.judge({**_score(), "mouth_detail": {"mean": None, "p10": None}})}
    assert not missing["mouth p10"]["pass"]



def _gated(tmp_path, dirty_box=None):
    """_present with a text gate that finds `dirty_box` ([x, y, w, h]) in every rendered clip and
    nothing in a reframed one."""
    from studio.stages.media import _present

    class FakePresenter:
        cfg = replace(P.PresenterRender.load("presenter-v2.3"), stills={})
        VERSION, calls = "presenter-v1-test", []

        def render(self, *, still, audio, out, duration_ms, framing, camera, seed, prompt, reference):
            self.calls.append(seed)
            rendered.add(out.name)
            _numbered(out, frames=round(duration_ms * 30 / 1000), fps=30, size="64x64")
            return {"renderer": "longcat", "seed": seed, "fallback": None,
                    "lipsync": {"provider": "syncnet", "confidence": 0.9, "offset_ms": 0}}

    rendered: set[str] = set()
    ctx = _episode(tmp_path, {**_mocks(), "presenter": FakePresenter(), "identity": None})
    still = tmp_path / "still.png"
    still.write_bytes(b"still")
    shot = {"idx": 1, "start_ms": 1500, "end_ms": 3000, "framing": "close", "camera": "drift", "motion": "presenter",
            "prompt": "standing by the wall map", "character_ids": ["host-01"], "still_key": "k"}
    gate = lambda clip: ({"boxes": [dirty_box], "area": 0.02} if dirty_box and clip.name in rendered
                         else {"boxes": [], "area": 0.0})
    gated: list[dict] = []
    done = _present(ctx, [shot], {"k": still}, {}, lambda s: s["end_ms"] - s["start_ms"], gate, gated)
    rec = json.loads((ctx.root / "presenter.json").read_text())[0]
    ctx.store.close()
    return FakePresenter.calls, rec, gated, done


def test_a_presenter_clip_with_subtitles_is_reframed_above_them_without_another_render(tmp_path):
    calls, rec, gated, done = _gated(tmp_path, dirty_box=[8, 50, 40, 8])     # a band near the bottom of 64 px
    assert calls == [P.shot_seed("presenter-v1", "ch-EP01", 1500, 3000)]   # no retake: one GPU render
    assert rec["reframed_from"] != rec["clip"] and done[0][1].name == rec["clip"] and done[0][1].exists()
    assert [t["take"] for t in gated[0]["tried"]] == [0, "reframe"] and gated[0]["clean"]
    assert gated[0]["kept"] == rec["clip"]
    from studio.render.assemble import probe
    v = next(s for s in probe(done[0][1])["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (64, 64)                            # cut, then back at full size


def test_text_high_in_the_frame_is_not_reframed_and_stays_flagged(tmp_path):
    calls, rec, gated, _ = _gated(tmp_path, dirty_box=[8, 10, 40, 8])
    assert "reframed_from" not in rec and not gated[0]["clean"]


def test_a_clean_presenter_clip_is_kept_with_its_seed_and_nothing_is_recorded(tmp_path):
    calls, rec, gated, _ = _gated(tmp_path)
    assert "take" not in rec and "reframed_from" not in rec and gated == []
    assert calls == [P.shot_seed("presenter-v1", "ch-EP01", 1500, 3000)]
