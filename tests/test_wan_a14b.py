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


def _provider(tmp_path, run, **kw):
    camera = kw.pop("fallback", None)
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
    assert set(a14b.licences().values()) == {"wan22-i2v-a14b-lightning-seko-v1", "wan-umt5-xxl-fp8", "wan-2.1-vae"}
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


def test_the_a14b_weights_are_listed_but_unverified():
    from studio.checks import check_licences
    found = check_licences({"hero_video": "wan-2.2-i2v-a14b", **WanA14B().licences()})
    assert sorted(f.detail for f in found) == [
        "hero_video.lora=wan22-i2v-a14b-lightning-seko-v1 licence is unverified — read the model card",
        "hero_video=wan-2.2-i2v-a14b licence is unverified — read the model card"]


# --- the stricter text gate for generated clips -----------------------------------------------

def test_a_generated_clip_is_sampled_every_half_second_and_at_its_end():
    assert text_gate.sample_shares(4.48, generated=False) == list(text_gate.CLIP_SAMPLES)
    shares = text_gate.sample_shares(4.48, generated=True)
    assert [round(s * 4.48, 2) for s in shares] == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.39]
    assert text_gate.sample_shares(1.0, generated=True) == [0.5, 0.98]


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
