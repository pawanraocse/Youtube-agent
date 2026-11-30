"""B6's text gate: cutaway stills and Wan clips with lettering in them are drawn again.

The detector tests run RapidOCR's det model on the CPU and are skipped where it is not
installed (the `media` extra). The gate tests replace the detector with a fake scorer.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from studio.checks import text_gate
from studio.checks.quality import check_text_gate
from studio.core.cas import hash_inputs
from studio.core.config import ChannelPolicy
from studio.render.shotplan import compose
from studio.stages.media import _gate_record, _still_style, _stills

FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


def _detector_or_skip():
    pytest.importorskip("rapidocr")
    pytest.importorskip("PIL")


# --- the real detector ----------------------------------------------------------------------

def test_a_blank_frame_has_no_text():
    _detector_or_skip()
    from PIL import Image
    assert text_gate.text_regions(Image.new("RGB", (1280, 720), (128, 140, 150))) == []


def test_drawn_lettering_is_found():
    _detector_or_skip()
    from PIL import Image, ImageDraw, ImageFont
    font = next((f for f in FONTS if Path(f).exists()), None)
    if font is None:
        pytest.skip("no TrueType font to draw with")
    img = Image.new("RGB", (1280, 720), (90, 110, 120))
    draw = ImageDraw.Draw(img)
    draw.text((200, 300), "CONTAINER TERMINAL 7", font=ImageFont.truetype(font, 64), fill=(250, 250, 250))
    boxes = text_gate.text_regions(img)
    assert boxes, "a white sign on a plain field is text"
    x, y, w, h = boxes[0]
    assert 150 <= x <= 260 and 260 <= y <= 340 and w > h


def test_stripes_and_noise_are_not_text():
    _detector_or_skip()
    import numpy as np
    from PIL import Image
    stripes = np.zeros((720, 1280, 3), np.uint8)
    stripes[:, ::40] = 230                                 # thin vertical bars, like a fence
    stripes[::60, :] = 200                                 # and rails across them
    noise = np.random.default_rng(0).integers(0, 255, (720, 1280, 3), dtype=np.uint8)
    assert text_gate.text_regions(Image.fromarray(stripes)) == []
    assert text_gate.text_regions(Image.fromarray(noise)) == []


def test_a_verdict_is_cached_beside_the_still_and_not_scored_again(tmp_path, monkeypatch):
    from PIL import Image
    still = tmp_path / "abc.png"
    Image.new("RGB", (64, 36)).save(still)
    calls = []
    monkeypatch.setattr(text_gate, "text_regions", lambda img: calls.append(1) or [[1, 2, 30, 10]])
    first = text_gate.measure(still)
    assert first["boxes"] == [[1, 2, 30, 10]] and len(calls) == 1
    assert json.loads((tmp_path / "abc.text.json").read_text())["version"] == text_gate.VERSION
    assert text_gate.measure(still) == first and len(calls) == 1


# --- best_take ------------------------------------------------------------------------------

def test_a_clean_cached_take_is_kept_and_never_drawn(tmp_path):
    out = tmp_path / "t0.png"
    out.write_bytes(b"x")
    made = []
    kept, tried = text_gate.best_take(lambda t: tmp_path / f"t{t}.png", lambda t, o: made.append(t),
                                      lambda p: {"boxes": [], "area": 0.0})
    assert kept == out and made == [] and [t["take"] for t in tried] == [0]


def test_after_every_retake_the_take_with_least_text_is_kept(tmp_path):
    areas = {0: 0.02, 1: 0.004, 2: 0.03, 3: 0.01}
    kept, tried = text_gate.best_take(lambda t: tmp_path / f"t{t}.png",
                                      lambda t, o: o.write_bytes(b"x"),
                                      lambda p: {"boxes": [[0, 0, 1, 1]], "area": areas[int(p.stem[1:])]})
    assert kept.name == "t1.png" and [t["take"] for t in tried] == [0, 1, 2, 3]
    gated: list[dict] = []
    _gate_record(gated, "still", [63], tried)
    assert gated[0]["kept"] == "t1.png" and not gated[0]["clean"]
    [finding] = check_text_gate(gated)
    assert finding.check == "text" and "[63]" in finding.detail and not finding.warn


# --- the B6 hook ----------------------------------------------------------------------------

class FakeImage:
    def __init__(self):
        self.calls: list[tuple[str, int]] = []

    def generate(self, prompt, out, *, width, height, reference=None, lora=None, take=0):
        self.calls.append((out.name, take))
        out.write_bytes(f"{prompt}|{take}".encode())
        return out


def _ctx(tmp_path):
    def path(*parts):
        p = tmp_path.joinpath(*parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    return SimpleNamespace(policy=ChannelPolicy(slug="t"), path=path)


def _shot(idx, motion, prompt, **kw):
    return {"idx": idx, "still_key": f"{idx}.0", "motion": motion, "prompt": prompt, "character_ids": [],
            "framing": "medium", "camera": "push_in", **kw}


def _sha(ctx, shot, take=0):
    prompt = compose(_still_style(None, None, {"style": ""}, shot), shot, {})
    return hash_inputs(prompt, *([take] if take else []))[:16]


def test_a_retake_changes_the_seed_and_key_and_take_0_keeps_the_original(tmp_path):
    ctx, image = _ctx(tmp_path), FakeImage()
    shot = _shot(63, "kenburns", "containers on a quay")
    lettered = {_sha(ctx, shot, 0), _sha(ctx, shot, 1)}
    gate = lambda p: {"boxes": [[0, 0, 9, 3]] if p.stem in lettered else [], "area": 0.01 if p.stem in lettered else 0}
    gated: list[dict] = []
    stills = _stills(ctx, [shot], {"style": ""}, {}, {}, image, gate, gated)
    assert image.calls == [(f"{_sha(ctx, shot)}.png", 0), (f"{_sha(ctx, shot, 1)}.png", 1),
                           (f"{_sha(ctx, shot, 2)}.png", 2)]
    assert len({_sha(ctx, shot, t) for t in range(3)}) == 3
    assert stills["63.0"].stem == _sha(ctx, shot, 2)
    assert gated[0]["clean"] and check_text_gate(gated) == []


def test_without_a_gate_the_still_is_the_original_take(tmp_path):
    ctx, image = _ctx(tmp_path), FakeImage()
    shot = _shot(1, "kenburns", "a quiet quay")
    stills = _stills(ctx, [shot], {"style": ""}, {}, {}, image, None, [])
    assert image.calls == [(f"{_sha(ctx, shot)}.png", 0)] and stills["1.0"].stem == _sha(ctx, shot)


def test_presenter_drawn_and_supplied_shots_are_not_gated(tmp_path):
    ctx, image = _ctx(tmp_path), FakeImage()
    scored = []
    shots = [_shot(0, "presenter", "the host at her desk"),
             _shot(1, "drawn", "ledger", drawn={"page": "x.html"}),
             _shot(2, "chart", "a chart", chart={}),
             _shot(3, "asset", "a screen", asset="assets/x.png")]
    _stills(ctx, shots, {"style": ""}, {}, {}, image, lambda p: scored.append(p) or {"boxes": [[0, 0, 9, 3]],
                                                                                      "area": 0.5}, [])
    assert scored == [] and [t for _, t in image.calls] == [0]


def test_the_gate_is_on_unless_a_channel_turns_it_off(tmp_path):
    assert ChannelPolicy.load(tmp_path).text_gate is True
    (tmp_path / "channel.yaml").write_text("text_gate: false\n")
    assert ChannelPolicy.load(tmp_path).text_gate is False


def test_mock_renders_are_never_gated(tmp_path):
    from studio.stages.media import _text_gate
    ctx = SimpleNamespace(policy=ChannelPolicy(slug="t"), providers={"_real": False})
    assert _text_gate(ctx) is None
    ctx.providers["_real"] = True
    assert _text_gate(ctx) is text_gate.measure
    ctx.policy = ChannelPolicy(slug="t", text_gate=False)
    assert _text_gate(ctx) is None


def test_only_the_hero_renderer_is_asked_for_another_take(tmp_path):
    from studio.providers.gpu import HybridVideo
    seen = []

    class Camera:
        def animate(self, still, out, *, duration_ms, motion):
            seen.append(("camera", motion))

    class Hero:
        def animate(self, still, out, *, duration_ms, motion, take=0):
            seen.append(("hero", take))

    video = HybridVideo(Camera(), Hero())
    video.animate(tmp_path / "s.png", tmp_path / "c.mp4", duration_ms=1000, motion="kenburns:push_in")
    video.animate(tmp_path / "s.png", tmp_path / "c.mp4", duration_ms=1000, motion="aivideo:drift", take=2)
    assert seen == [("camera", "kenburns:push_in"), ("hero", 2)]


# --- camera cutaways: frames of the clip, remedied by the still's next take -------------------

def _blob_detector(min_height: int):
    """A fake detector: the bright mark is 'text' once it is `min_height` pixels tall."""
    def regions(img):
        import numpy as np
        ys, xs = np.nonzero(np.asarray(img.convert("L")) > 128)
        if not len(ys) or ys.max() - ys.min() + 1 < min_height:
            return []
        return [[int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]]
    return regions


def test_a_mark_too_small_on_the_still_is_caught_where_the_push_in_enlarges_it(tmp_path, monkeypatch):
    from PIL import Image, ImageDraw
    from studio.providers.kenburns import KenBurns
    still = tmp_path / "s.png"
    img = Image.new("RGB", (1280, 720), (20, 20, 20))
    ImageDraw.Draw(img).rectangle((634, 354, 645, 365), fill=(255, 255, 255))    # 12 px tall
    img.save(still)
    monkeypatch.setattr(text_gate, "text_regions", _blob_detector(13))
    assert text_gate.measure(still)["boxes"] == []
    clip = KenBurns().animate(still, tmp_path / "c.mp4", duration_ms=2000, motion="kenburns:push_in")
    assert text_gate.measure(clip)["boxes"], "the push-in's last frames show the mark enlarged"


def _camera_case(tmp_path, lettered_stills: set[int]):
    """One Ken Burns cutaway whose still takes are files t<n>.png; clip k<n>.mp4 shows still n."""
    from studio.stages.media import _gate_camera
    drawn, animated, scored = [], [], []
    path_for = lambda take: tmp_path / f"t{take}.png"

    def make(take, out):
        drawn.append(take)
        out.write_bytes(b"x")

    def gate(p):
        scored.append(p.name)
        dirty = int(p.stem[1:]) in lettered_stills
        return {"boxes": [[0, 0, 9, 30]] if dirty else [], "area": 0.01 if dirty else 0.0}

    shot = _shot(63, "kenburns", "containers on a quay")
    path_for(0).write_bytes(b"x")
    (tmp_path / "k0.mp4").write_bytes(b"x")          # rendered by the pool from the kept still
    gated: list[dict] = []
    out = _gate_camera([(63, tmp_path / "k0.mp4")], [shot], {63: "kenburns:push_in"},
                       {"63.0": (path_for, make, 0)}, lambda s, still: tmp_path / f"k{still.stem[1:]}.mp4",
                       gate, gated, lambda s, still, dest: animated.append(still.name) or dest.write_bytes(b"x"))
    return out, drawn, animated, scored, gated


def test_a_camera_clip_with_text_draws_the_still_again_and_renders_from_it(tmp_path):
    out, drawn, animated, scored, gated = _camera_case(tmp_path, {0})
    assert drawn == [1] and animated == ["t1.png"]
    assert out == [(63, tmp_path / "k1.mp4")] and scored == ["k0.mp4", "k1.mp4"]
    assert gated[0]["kind"] == "clip" and gated[0]["clean"] and gated[0]["kept"] == "k1.mp4"


def test_a_clean_cached_camera_clip_is_scored_once_and_kept(tmp_path):
    out, drawn, animated, scored, gated = _camera_case(tmp_path, set())
    assert out == [(63, tmp_path / "k0.mp4")] and drawn == [] and animated == [] and scored == ["k0.mp4"]
    assert gated == []


def test_presenter_and_hero_clips_are_left_to_their_own_gates(tmp_path):
    from studio.stages.media import _gate_camera
    shots = [_shot(0, "presenter", "host"), _shot(1, "aivideo", "a ship")]
    rendered = [(0, tmp_path / "a.mp4"), (1, tmp_path / "b.mp4")]
    redraw = {"0.0": (None, None, 0), "1.0": (None, None, 0)}
    assert _gate_camera(rendered, shots, {0: "kenburns:push_in", 1: "aivideo:drift"}, redraw, None,
                        lambda p: pytest.fail("scored"), [], None) == rendered


def test_text_in_one_sampled_frame_of_a_clip_is_not_text(tmp_path, monkeypatch):
    from PIL import Image
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"x")
    frames = [Image.new("RGB", (64, 36), (n, n, n)) for n in range(len(text_gate.CLIP_SAMPLES))]
    monkeypatch.setattr(text_gate, "_frames", lambda p: frames)
    monkeypatch.setattr(text_gate, "text_regions", lambda img: [[1, 2, 30, 10]] if img is frames[1] else [])
    assert text_gate.measure(clip)["boxes"] == []
    (tmp_path / "c.text.json").unlink()
    monkeypatch.setattr(text_gate, "text_regions", lambda img: [[1, 2, 30, 10]] if img is not frames[0] else [])
    assert text_gate.measure(clip)["boxes"] == [[1, 2, 30, 10]]


def test_a_box_found_only_turned_is_mapped_back_onto_the_upright_frame(monkeypatch):
    from PIL import Image
    seen = []

    def detector(img):
        seen.append(img.size)
        if img.size != (720, 1280):             # only the turned frame has the label
            return SimpleNamespace(boxes=None, scores=None)
        # in the turned frame, a label lying along x: 100 px long, 24 px tall, at (300, 1700-1280)
        quad = [[300, 400], [400, 400], [400, 424], [300, 424]]
        side = [[50, 50], [90, 50], [90, 80], [50, 80]]          # turned, not a line: dropped
        return SimpleNamespace(boxes=[quad, side], scores=[0.7, 0.9])
    monkeypatch.setattr(text_gate, "_detector", lambda: detector)
    assert text_gate.text_regions(Image.new("RGB", (1280, 720))) == [[400, 320, 24, 100]]
    assert seen == [(1280, 720), (720, 1280)]
