"""Wan2.2-I2V-A14B hero clips (studio/providers/wan_a14b.py), opt-in per channel, and the
stricter text gate for generated clips. ComfyUI and the GPU are replaced by a fake guarded run
that writes what each step would; FFmpeg is real."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from studio.checks import text_gate
from studio.core.config import ROOT, ChannelPolicy, Format
from studio.providers.wan_a14b import WanA14B


class FakeComfy:
    """Stands in for `guarded`: records each step and writes the files ComfyUI would."""

    def __init__(self):
        self.calls = []

    def __call__(self, argv, *, cwd, log_dir, name, guard, cooldown_s):
        graph = json.loads(Path(argv[4]).read_text())
        self.calls.append({"name": name, "argv": argv, "cooldown": cooldown_s, "graph": graph})
        out = Path(argv[5]) / "output"
        for node in graph.values():
            kind, inputs = node["class_type"], node["inputs"]
            if kind == "SaveConditioningFile":
                Path(inputs["path"]).parent.mkdir(parents=True, exist_ok=True)
                Path(inputs["path"]).write_bytes(b"cond")
            elif kind == "SaveLatent":
                (out / f"{inputs['filename_prefix']}_00001_.latent").write_bytes(b"latent")
            elif kind == "SaveImage":
                folder = out / inputs["filename_prefix"].split("/")[0]
                folder.mkdir(parents=True, exist_ok=True)
                frames = graph["10"]["inputs"]["length"]
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                                "testsrc2=s=832x480:r=16", "-frames:v", str(frames),
                                str(folder / "frame_%05d_.png")], check=True, capture_output=True)
        return {"peak_vram_mib": 5518}


def _still(tmp_path: Path) -> Path:
    still = tmp_path / "abc.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720",
                    "-frames:v", "1", str(still)], check=True, capture_output=True)
    still.with_suffix(".motion.txt").write_text("a container ship under way")
    return still


class FakeRife:
    """Stands in for RIFE: blends neighbouring frames (FFmpeg's `framerate`), so no frame repeats."""

    def __init__(self):
        self.calls = []

    def __call__(self, src, dst, fps):
        self.calls.append((Path(src), Path(dst), fps))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf", f"framerate=fps={fps}",
                        "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(dst)],
                       check=True, capture_output=True)
        return {"frames_in": 0, "frames_out": 0}


def _provider(tmp_path, run, **kw):
    camera = kw.pop("fallback", None)
    kw.setdefault("retime", FakeRife())
    p = WanA14B(cache=tmp_path / "cache", run=run, fallback=camera, **kw)
    p.missing = lambda: []
    return p


def _probe(path: Path) -> list[str]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                          "stream=width,height,nb_read_frames", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip()
    return out.split(",")


def test_a_clip_runs_encode_then_high_then_low_and_is_conformed_to_the_shot(tmp_path):
    run = FakeComfy()
    out = _provider(tmp_path, run).animate(_still(tmp_path), tmp_path / "clips" / "c.mp4", duration_ms=2000,
                                           motion="aivideo:push_in")
    assert [c["name"] for c in run.calls] == ["a14b-encode", "a14b-high", "a14b-low"]
    assert [c["cooldown"] for c in run.calls] == [300, 10, 120]
    assert all(c["argv"][-1] == "0.93" and c["argv"][3].endswith("scripts/comfy_run.py") for c in run.calls)
    enc, high, low = (c["graph"] for c in run.calls)
    assert enc["2"]["inputs"]["text"] == "a container ship under way. Camera: push in."
    assert high["1"]["inputs"]["unet_name"] == "Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf"
    assert low["1"]["inputs"]["unet_name"] == "Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf"
    assert high["2"]["inputs"]["lora_name"].endswith("-high.safetensors")
    assert low["2"]["inputs"]["lora_name"].endswith("-low.safetensors")
    hs, ls = high["12"]["inputs"], low["12"]["inputs"]
    assert (hs["start_at_step"], hs["end_at_step"], hs["add_noise"]) == (0, 2, "enable")
    assert (ls["start_at_step"], ls["end_at_step"], ls["add_noise"]) == (2, 4, "disable")
    assert hs["noise_seed"] == ls["noise_seed"] and hs["steps"] == ls["steps"] == 4
    assert high["10"]["inputs"]["length"] == 33 and (high["10"]["inputs"]["width"], high["10"]["inputs"]["height"]) == (832, 480)
    assert low["14"]["inputs"]["latent"].endswith(".latent") and high["3"]["inputs"]["vae_name"] == "wan_2.1_vae.safetensors"
    assert _probe(out) == ["1920", "1080", "60"]
    rec = json.loads(out.with_suffix(".render.json").read_text())
    assert rec["renderer"] == "wan-2.2-i2v-a14b" and rec["fallback"] is None and rec["render"]["frames"] == 33


def test_the_encode_is_cached_by_prompt(tmp_path):
    run = FakeComfy()
    p, still = _provider(tmp_path, run), _still(tmp_path)
    p.animate(still, tmp_path / "a.mp4", duration_ms=1500, motion="aivideo:push_in")
    p.animate(still, tmp_path / "b.mp4", duration_ms=1500, motion="aivideo:push_in", take=1)
    assert [c["name"] for c in run.calls] == ["a14b-encode", "a14b-high", "a14b-low", "a14b-high", "a14b-low"]
    assert run.calls[3]["cooldown"] == 300     # the first step of the second clip waits the full cooldown


def _repeats(path: Path) -> int:
    """Frames identical to the one before, as a 16 fps clip shown at 30 fps has every other one."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=96:54", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], check=True, capture_output=True).stdout
    frames = [raw[i:i + 96 * 54] for i in range(0, len(raw), 96 * 54)]
    return sum(sum(abs(a - b) for a, b in zip(x, y)) / len(x) < 0.3 for x, y in zip(frames, frames[1:]))


def test_a_16_fps_clip_is_retimed_to_30_not_shown_with_repeated_frames(tmp_path):
    # A14B renders 16 fps; FFmpeg's fps=30 showed nearly every frame twice and the cut juddered
    # (operator 2026-12-05). RIFE draws the frames in between, before the clip is conformed.
    rife = FakeRife()
    out = _provider(tmp_path, FakeComfy(), retime=rife).animate(
        _still(tmp_path), tmp_path / "clips" / "c.mp4", duration_ms=2000, motion="aivideo:push_in")
    assert [(src.name, fps) for src, _, fps in rife.calls] == [("frames.mp4", 30)]
    assert _repeats(out) <= 2       # the tail hold after the last frame, at most
    assert "retime" in json.loads(out.with_suffix(".render.json").read_text())


def test_the_raw_render_is_reused_when_only_the_clip_key_changes(tmp_path):
    # Four hours of 16 fps renders must survive a change to the post step, which changes the clip key.
    run = FakeComfy()
    p, still = _provider(tmp_path, run), _still(tmp_path)
    p.animate(still, tmp_path / "old-key.mp4", duration_ms=1500, motion="aivideo:push_in")
    p.animate(still, tmp_path / "new-key.mp4", duration_ms=1500, motion="aivideo:push_in")
    assert [c["name"] for c in run.calls] == ["a14b-encode", "a14b-high", "a14b-low"]
    assert (tmp_path / "new-key.mp4").exists()


def test_a_retake_draws_another_seed_and_take_0_keeps_the_original(tmp_path):
    from studio.providers.gpu import _seed
    run = FakeComfy()
    p, still = _provider(tmp_path, run), _still(tmp_path)
    for take, name in ((0, "a"), (1, "b"), (2, "c")):
        p.animate(still, tmp_path / f"{name}.mp4", duration_ms=1500, motion="aivideo:drift", take=take)
    seeds = [c["graph"]["12"]["inputs"]["noise_seed"] for c in run.calls if c["name"] == "a14b-high"]
    prompt = "a container ship under way. Camera: drift."
    assert seeds[0] == _seed(still.name, prompt) and len(set(seeds)) == 3


def test_a_shot_past_the_frame_cap_gets_a_ken_burns_move_and_says_why(tmp_path):
    moves = []

    class Camera:
        def animate(self, still, out, *, duration_ms, motion):
            moves.append(motion)
            out.write_bytes(b"kb")
            return out

    run = FakeComfy()
    p = _provider(tmp_path, run, fallback=Camera())
    assert p.frames_for(4481) == 69 and p.frames_for(8625) == 69 and p.frames_for(8700) is None
    out = p.animate(_still(tmp_path), tmp_path / "long.mp4", duration_ms=9000, motion="aivideo:pan_left")
    assert run.calls == [] and moves == ["kenburns:pan_left"] and out.read_bytes() == b"kb"
    rec = json.loads(out.with_suffix(".render.json").read_text())
    assert rec["renderer"] == "kenburns" and rec["fallback"]["from"] == "wan-2.2-i2v-a14b"
    assert "9.00 s" in rec["fallback"]["reason"] and "8.62 s" in rec["fallback"]["reason"]


def test_a_missing_install_is_an_error_not_a_fallback(tmp_path):
    from studio.providers.presenter import RendererUnavailable
    p = WanA14B(cache=tmp_path, run=FakeComfy())
    p.missing = lambda: ["data/models/comfyui/dl/unet/x.gguf"]
    with pytest.raises(RendererUnavailable, match="x.gguf"):
        p.animate(_still(tmp_path), tmp_path / "c.mp4", duration_ms=1500, motion="aivideo:drift")


def test_the_provider_is_registered_as_a_hero_and_keys_its_clips_apart():
    from studio.providers import _video
    from studio.providers.gpu import HybridVideo, WanI2V
    a14b = _video("kenburns", "wan-2.2-i2v-a14b")
    assert isinstance(a14b.hero, WanA14B) and a14b.VERSION == f"{HybridVideo.VERSION}+{WanA14B.VERSION}"
    assert set(a14b.licences().values()) == {"wan22-i2v-a14b-lightning-seko-v1", "wan-umt5-xxl-fp8", "wan-2.1-vae",
                                             "rife-4.25"}
    five = _video("kenburns", "wan-2.2-5b-ti2v")
    assert isinstance(five.hero, WanI2V) and five.VERSION == HybridVideo.VERSION and five.licences() == {}
    assert _video("kenburns", None).hero is None
    with pytest.raises(SystemExit, match="not wired"):
        _video("kenburns", "wan-3")


def test_a_channel_opts_in_and_the_format_default_stays(tmp_path):
    fmt = Format.load("presenter")
    assert ChannelPolicy.load(tmp_path).apply(fmt) is fmt
    assert "hero_video" not in ChannelPolicy.load(ROOT / "channels" / "autotest").apply(fmt).providers
    (tmp_path / "channel.yaml").write_text("hero_video: wan-2.2-i2v-a14b\nhero_shot_budget: 3\n")
    opted = ChannelPolicy.load(tmp_path).apply(fmt)
    assert opted.providers["hero_video"] == "wan-2.2-i2v-a14b" and opted.hero_shot_budget == 3
    assert opted.providers["video"] == fmt.providers["video"] == "kenburns"
    assert "hero_video" not in fmt.providers and fmt.hero_shot_budget == 0


def test_brief_and_ingest_judge_an_episode_by_its_channel_opt_ins(tmp_path, monkeypatch):
    """`run` renders with the channel's format; ingest used the bare one, so a storyboard the
    channel had budgeted for (21 animated shots) was refused against the format's budget of 1."""
    from studio import __main__ as cli
    from studio.core.state import Store
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / "channels" / "fe").mkdir(parents=True)
    (tmp_path / "channels" / "fe" / "channel.yaml").write_text("hero_shot_budget: 21\n")
    store = Store(tmp_path / "studio.db")
    store.upsert_channel(id="fe", name="fe", pack="product", format="faceless", status="live")
    store.upsert_series(id="fe-s1", channel_id="fe", topic="t")
    store.create_episode("fe-EP01", "fe-s1", 1, "t")
    store.close()
    store, _, fmt, _, _ = cli._resolve("fe-EP01")
    store.close()
    assert fmt.name == "faceless" and fmt.hero_shot_budget == 21


def test_the_a14b_weights_are_listed_and_verified():
    """Listed unverified when first wired; the operator read both cards and set verified_on
    (f56ceae, 2026-11-30), so a master rendered with them now passes the licence check."""
    from studio.checks import check_licences
    assert check_licences({"hero_video": "wan-2.2-i2v-a14b", **WanA14B().licences()}) == []


def test_a_generated_clip_is_scored_on_its_own_samples_and_cached_under_its_own_version(tmp_path, monkeypatch):
    from PIL import Image
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"x")
    frames = {g: [Image.new("RGB", (64, 36), (n, n, n)) for n in range(9 if g else 4)] for g in (False, True)}
    monkeypatch.setattr(text_gate, "_frames", lambda p, generated=False: frames[generated])
    # Text in two of the dense samples, both between the camera clip's four: only the generated rule sees it.
    lettered = {id(frames[True][7]), id(frames[True][8])}
    monkeypatch.setattr(text_gate, "text_regions", lambda img: [[1, 2, 30, 10]] if id(img) in lettered else [])
    assert text_gate.measure(clip)["boxes"] == []
    hit = text_gate.measure(clip, generated=True)
    assert hit["boxes"] == [[1, 2, 30, 10]] and hit["version"] == text_gate.GEN_VERSION
    assert text_gate.measure(clip, generated=True) == hit      # cached
    lettered = {id(frames[True][3])}                              # one frame is not text (a roof stain on shot 63)
    clip.with_suffix(".text.json").unlink()
    assert text_gate.measure(clip, generated=True)["boxes"] == []


def test_b6_gates_hero_clips_with_the_generated_rule(tmp_path):
    from types import SimpleNamespace
    from studio.stages.media import _text_gate
    ctx = SimpleNamespace(policy=SimpleNamespace(text_gate=True), providers={"_real": True})
    gen = _text_gate(ctx, generated=True)
    assert gen.func is text_gate.measure and gen.keywords == {"generated": True}
    assert _text_gate(ctx) is text_gate.measure


class FakeUpscale:
    """Stands in for Real-ESRGAN (presenter.Upscaler): a clip at the given size, made by FFmpeg."""

    licence = "realesr-general-x4v3"

    def __init__(self):
        self.calls = []

    def __call__(self, src, dst, width, height):
        self.calls.append((Path(src).name, width, height))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf", f"scale={width}:{height}",
                        "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(dst)],
                       check=True, capture_output=True)
        return {"with": self.licence}


def test_an_opted_in_upscale_runs_after_rife_and_keys_its_clips_apart(tmp_path):
    # E56: the cartoon channel's A14B clips finished by Real-ESRGAN, not lanczos alone.
    up, run = FakeUpscale(), FakeComfy()
    size = {"width": 480, "height": 832, "out_width": 1080, "out_height": 1920}
    p = _provider(tmp_path, run, upscale=up, **size)
    out = p.animate(_still(tmp_path), tmp_path / "c.mp4", duration_ms=1500, motion="aivideo:push_in")
    assert up.calls == [("30fps.mp4", 1080, 1920)]
    assert json.loads(out.with_suffix(".render.json").read_text())["upscale"] == {"with": "realesr-general-x4v3"}
    assert _probe(out)[:2] == ["1080", "1920"]
    assert p.VERSION != WanA14B.VERSION and "realesr-general-x4v3" in p.VERSION
    assert p.licences()["hero_video.upscale"] == "realesr-general-x4v3"
    plain = _provider(tmp_path, run, **size)
    assert plain.VERSION == WanA14B.VERSION and "hero_video.upscale" not in plain.licences()
    # The 16 fps render is shared: turning the upscale on re-renders nothing.
    plain.animate(_still(tmp_path), tmp_path / "d.mp4", duration_ms=1500, motion="aivideo:push_in")
    assert [c["name"] for c in run.calls] == ["a14b-encode", "a14b-high", "a14b-low"]


def test_a_channel_opts_in_to_the_hero_upscale(tmp_path):
    from studio.providers import _video
    from studio.providers.presenter import Upscaler
    fmt = Format.load("presenter")
    (tmp_path / "channel.yaml").write_text("hero_video: wan-2.2-i2v-a14b\nhero_upscale: realesr-general-x4v3\n")
    assert ChannelPolicy.load(tmp_path).apply(fmt).providers["hero_upscale"] == "realesr-general-x4v3"
    assert "hero_upscale" not in fmt.providers
    hero = _video("kenburns", "wan-2.2-i2v-a14b", (1080, 1920), "realesr-general-x4v3").hero
    assert isinstance(hero.upscale, Upscaler) and hero.upscale.licence == "realesr-general-x4v3"
    assert _video("kenburns", "wan-2.2-i2v-a14b", (1080, 1920)).hero.upscale is None
    with pytest.raises(SystemExit, match="not wired"):
        _video("kenburns", "wan-2.2-i2v-a14b", (1080, 1920), "esrgan-9")
