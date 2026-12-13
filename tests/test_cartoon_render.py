"""renderers/cartoon-v1.yaml: the ExampleCo cartoon cast's speaking shots on LongCat 1.6 (P-007, E55).

E55 measured LongCat moving Ginni's mouth with the line (mouth-vs-voice r +0.62, A14B -0.50) at 480x832.
Everything in the presenter chain that needs a human face is off: E54 showed MuseTalk and its detector
fail on the cast, and SyncNet cannot score them."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from studio.core.config import PlatformSpec, PresenterRender
from studio.providers.presenter import Presenter, Upscaler
from studio.render.presenter_post import finish


def test_every_framing_renders_on_longcat_in_the_vertical_size_e55_measured():
    cfg = PresenterRender.load("cartoon-v1")
    assert {cfg.renderer_for(f) for f in ("establishing", "wide", "medium", "close", "insert")} == {"longcat"}
    r = cfg.renderers["longcat"]
    assert (r["width"], r["height"], r["fps"], r["steps"]) == (480, 832, 25, 8)
    assert "{shot}" in r["prompt"] and "cartoon" in r["prompt"].lower()
    assert "cartoon" not in r["negative"].lower() and "style" not in r["negative"].lower().split(", ")


def test_it_finishes_to_the_vertical_master_with_nothing_that_needs_a_human_face():
    cfg = PresenterRender.load("cartoon-v1")
    master = PlatformSpec.load("vertical")
    assert (cfg.post["width"], cfg.post["height"], cfg.post["fps"]) == (master.width, master.height, 30)
    assert cfg.post["interpolate"] == "rife"
    assert cfg.post.get("camera") is None           # FaceLocator is YuNet, a human-face detector
    assert cfg.score is None                        # SyncNet found no face on the cast (E54)
    assert cfg.fallback is None                     # kenburns-musetalk smears a cartoon mouth (E54)
    assert cfg.guard["cool_to_c"] == 50


def test_the_provider_builds_from_it_without_a_scorer_or_a_face_locator():
    pres = Presenter(PresenterRender.load("cartoon-v1"))
    assert pres.scorer is None and pres.locate is None and pres.retime is not None
    assert set(pres.renderers) == {"longcat"}
    assert pres.VERSION.startswith("cartoon-v1-")


# cartoon-v2 (E56, 2026-12-06): the same render, finished by Real-ESRGAN general-x4v3 instead of a lanczos
# resize. E56 measured it at 6.7x lanczos's sharpness on a LongCat clip with no visible flicker added.

def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def _size(path: Path) -> tuple[int, int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,nb_read_frames", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(out[0]), int(out[1]), int(out[2])


def _retime(src, dst, fps):
    _ff("-i", str(src), "-vf", f"fps={fps}", "-c:v", "libx264", "-preset", "ultrafast", str(dst))
    return {}


class FakeUpscale:
    """Stands in for Real-ESRGAN: the same contract (a clip at the master size), made by FFmpeg."""

    licence = "realesr-general-x4v3"

    def __init__(self):
        self.calls = []

    def __call__(self, src, dst, width, height):
        self.calls.append((Path(src).name, width, height))
        _ff("-i", str(src), "-vf", f"scale={width}:{height}", "-c:v", "libx264", "-preset", "ultrafast", str(dst))
        return {"with": self.licence, "frames": 0}


def test_v2_is_v1_with_the_learned_upscale_in_place_of_lanczos():
    v1, v2 = PresenterRender.load("cartoon-v1"), PresenterRender.load("cartoon-v2")
    assert (v2.renderers, v2.route, v2.default, v2.guard, v2.seed_salt) == \
        (v1.renderers, v1.route, v1.default, v1.guard, v1.seed_salt)      # the same LongCat clip, only sharper
    sr = v2.post["sr"]
    assert (sr["licence"], sr["weights"], sr["num_conv"]) == \
        ("realesr-general-x4v3", "data/models/realesrgan/realesr-general-x4v3.pth", 32)
    rest = lambda post: {k: v for k, v in post.items() if k not in ("sr", "upscale")}
    assert rest(v2.post) == rest(v1.post) and v2.post.get("upscale") is None


def test_v2_builds_an_upscaler_and_lists_its_licence():
    from studio.checks import licences
    pres = Presenter(PresenterRender.load("cartoon-v2"))
    assert isinstance(pres.sharpen, Upscaler)
    assert pres.licences()["presenter.post.sr"] == "realesr-general-x4v3"
    assert licences()["allowed"]["realesr-general-x4v3"]["licence"] == "BSD-3-Clause"
    assert Presenter(PresenterRender.load("cartoon-v1")).sharpen is None


def test_the_upscale_runs_after_rife_and_replaces_the_lanczos_step(tmp_path):
    raw = tmp_path / "raw.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=48x80:r=25", "-frames:v", "10", "-c:v", "libx264", str(raw))
    post = {**PresenterRender.load("cartoon-v2").post, "width": 108, "height": 192, "preset": "ultrafast"}
    up = FakeUpscale()
    steps = finish(raw, tmp_path / "out.mp4", fps=25, delay_ms=0, duration_ms=400, post=post, retime=_retime,
                   work=tmp_path, upscale=up)
    assert [s["step"] for s in steps] == ["interpolate", "upscale", "conform"]
    assert steps[1]["with"] == "realesr-general-x4v3" and up.calls == [("retimed.mp4", 108, 192)]
    assert _size(tmp_path / "out.mp4") == (108, 192, 12)


def test_an_upscale_step_without_its_upscaler_is_an_error():
    post = PresenterRender.load("cartoon-v2").post
    with pytest.raises(ValueError, match="upscaler"):
        finish(Path("x.mp4"), Path("y.mp4"), fps=25, delay_ms=0, duration_ms=1000, post=post, retime=_retime,
               work=Path("w"))


def test_the_upscaler_runs_the_model_under_the_guard_and_reports_what_it_measured(tmp_path):
    calls = []

    def run(argv, *, cwd, log_dir, name, guard, cooldown_s):
        calls.append((argv, name, cooldown_s))
        (log_dir / f"{name}.log").write_text('{"frames": 30, "seconds": 4.2, "vram_peak_mib": 1184}\n')
        return {"gpu_peak_w": 64.9}

    cfg = PresenterRender.load("cartoon-v2")
    report = Upscaler(cfg.post["sr"], cfg.guard, run)(tmp_path / "in.mp4", tmp_path / "out.mp4", 1080, 1920)
    argv, name, cooldown = calls[0]
    assert name == "sr" and cooldown == cfg.post["sr"]["cooldown_s"]
    assert argv[argv.index("--num-conv") + 1] == "32" and argv[argv.index("--width") + 1] == "1080"
    assert argv[argv.index("--weights") + 1].endswith("realesr-general-x4v3.pth")
    assert report == {"with": "realesr-general-x4v3", "frames": 30, "seconds": 4.2, "vram_peak_mib": 1184,
                      "peaks": {"gpu_peak_w": 64.9}}


def test_wide_is_v2_turned_to_landscape_for_16x9_cuts():
    # A 16:9 cut fill-crops a vertical clip to its middle third; cartoon-v2-wide draws in landscape instead.
    v2, wide = PresenterRender.load("cartoon-v2"), PresenterRender.load("cartoon-v2-wide")
    lc, wlc = v2.renderers["longcat"], wide.renderers["longcat"]
    assert (wlc["width"], wlc["height"]) == (lc["height"], lc["width"]) == (832, 480)
    assert (wide.post["width"], wide.post["height"]) == (1920, 1080)
    assert "horizontal frame" in wlc["prompt"] and "vertical" not in wlc["prompt"]
    assert (wide.route, wide.default, wide.guard, wide.seed_salt) == (v2.route, v2.default, v2.guard, v2.seed_salt)
    same = lambda r: {k: v for k, v in r.items() if k not in ("width", "height", "prompt")}
    assert same(wlc) == same(lc)
    assert {k: v for k, v in wide.post.items() if k not in ("width", "height")} == \
        {k: v for k, v in v2.post.items() if k not in ("width", "height")}
