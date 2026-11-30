"""Task 6: presenter shots routed by framing to a talking-head model (renderers/presenter-v1.yaml).

Every renderer here is a fake; the real models are exercised by the end-to-end validation
recorded in docs/video-quality/06-PIPELINE.md. The post chain and the fallback's frame rates
are checked on real FFmpeg output.
"""

import json
import subprocess
from pathlib import Path

import pytest

from studio.core.config import ROOT, ChannelPolicy, Format, Pack, PresenterRender
from studio.providers import presenter as P
from studio.render.presenter_post import finish, hold_frames, native_frames, post_filter

CFG = PresenterRender.load("presenter-v1")
SMALL = {**CFG.post, "width": 64, "height": 64, "upscale": None, "preset": "ultrafast"}
MINTERPOLATE = "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def _probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,nb_read_frames",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return {s["codec_type"]: s for s in json.loads(out)["streams"]}


def _numbered(out: Path, *, frames: int, fps: int, size: str = "64x64") -> Path:
    """A clip whose frame n has luma 16 + 8n, so a held or dropped frame is visible."""
    _ff("-f", "lavfi", "-i", f"nullsrc=s={size}:r={fps},format=gray,geq=lum='16+8*N'",
        "-frames:v", str(frames), "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", str(out))
    return out


def _lumas(path: Path) -> list[int]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=1:1,format=gray", "-f", "rawvideo",
                          "-"], capture_output=True, check=True).stdout
    return list(raw)


# -- routing, config, seeds -------------------------------------------------------

def test_close_ups_go_to_longcat_and_every_other_framing_to_s2v():
    assert CFG.renderer_for("close") == "longcat"
    assert {CFG.renderer_for(f) for f in ("medium", "wide", "establishing", "insert", "new")} == {"s2v"}


def test_v1_1_sends_medium_shots_to_longcat_and_changes_nothing_else():
    """Task 8 (08-MOUTH.md): S2V's medium shots had empty mouths. v1.1 differs from v1 only in that
    route, so its LongCat renders are v1's, a shot keeps its seed, and its clips get new cache keys."""
    v11 = PresenterRender.load("presenter-v1.1")
    assert v11.renderer_for("medium") == v11.renderer_for("close") == "longcat"
    assert {v11.renderer_for(f) for f in ("wide", "establishing", "insert", "new")} == {"s2v"}
    assert CFG.renderer_for("medium") == "s2v"                           # v1 is kept as it was
    same = ("default", "fallback", "seed_salt", "renderers", "post", "guard", "score")
    assert all(getattr(v11, k) == getattr(CFG, k) for k in same)
    assert v11.sha != CFG.sha and P.Presenter(v11).VERSION != P.Presenter(CFG).VERSION


def test_the_config_is_versioned_by_its_bytes_and_refuses_a_route_it_cannot_render(tmp_path, monkeypatch):
    import hashlib
    import studio.core.config as config
    assert CFG.sha == hashlib.sha256((ROOT / "renderers" / "presenter-v1.yaml").read_bytes()).hexdigest()
    (tmp_path / "renderers").mkdir()
    monkeypatch.setattr(config, "ROOT", tmp_path)
    (tmp_path / "renderers" / "bad.yaml").write_text(
        "route: {close: ghost}\ndefault: s2v\nrenderers: {s2v: {}}\npost: {}\nguard: {}\n")
    with pytest.raises(ValueError, match="ghost"):
        PresenterRender.load("bad")
    (tmp_path / "renderers" / "bad.yaml").write_text(
        "default: s2v\nfallback: parallax\nrenderers: {s2v: {}}\npost: {}\nguard: {}\n")
    with pytest.raises(ValueError, match="fallback"):
        PresenterRender.load("bad")


def test_a_channel_opts_in_by_naming_the_config_and_is_off_without_it(tmp_path):
    assert ChannelPolicy.load(tmp_path).presenter_render is None
    (tmp_path / "channel.yaml").write_text("presenter_render: presenter-v1\n")
    assert ChannelPolicy.load(tmp_path).presenter_render == "presenter-v1"


def test_the_seed_is_fixed_per_shot_and_differs_between_shots():
    a = P.shot_seed("presenter-v1", "autotest-EP01", 67400, 72240)
    assert a == P.shot_seed("presenter-v1", "autotest-EP01", 67400, 72240)
    assert 0 <= a < 2 ** 31
    assert len({a, P.shot_seed("presenter-v1", "autotest-EP01", 175800, 180640),
                P.shot_seed("presenter-v1", "autotest-EP02", 67400, 72240),
                P.shot_seed("presenter-v2", "autotest-EP01", 67400, 72240)}) == 4


def test_longcat_graph_takes_its_settings_from_the_config_and_seeds_each_segment(tmp_path):
    r = CFG.renderers["longcat"]
    one = P.longcat_graph(r, image="s.png", audio="a.wav", frames=93, seed=7, cond=tmp_path, prefix="x")
    two = P.longcat_graph(r, image="s.png", audio="a.wav", frames=121, seed=7, cond=tmp_path, prefix="x")
    seeds = lambda g: sorted({n["inputs"]["noise_seed"] for n in g.values() if n["class_type"] == "SamplerCustom"})
    assert seeds(one) == [7] and seeds(two) == [7, 8]
    gen = [n["inputs"] for n in two.values() if n["class_type"] == "LongCatAvatarToVideo"]
    assert [g["video_frame_offset"] for g in gen] == [0, 80]
    assert {(g["width"], g["height"], g["audio_strength"]) for g in gen} == {(832, 480, 1.0)}
    assert two["13"]["inputs"]["steps"] == 8 and two["14"]["inputs"]["step"] == 4
    with pytest.raises(ValueError, match="Split the shot"):
        P.longcat_graph(r, image="s.png", audio="a.wav", frames=174, seed=7, cond=tmp_path, prefix="x")


def test_s2v_graph_takes_its_settings_from_the_config_and_makes_4k_plus_1_frames(tmp_path):
    g = P.s2v_graph(CFG.renderers["s2v"], image="s.png", audio="a.wav", frames=78, seed=11, cond=tmp_path, prefix="x")
    k = g["12"]["inputs"]
    assert (k["seed"], k["steps"], k["cfg"], k["sampler_name"]) == (11, 20, 6.0, "uni_pc")
    assert g["11"]["inputs"]["shift"] == 8.0 and g["10"]["inputs"]["length"] == 81
    assert [P.s2v_length(n) for n in (77, 78, 81, 82)] == [77, 81, 81, 85]


# -- post chain ----------------------------------------------------------------

def test_the_lipsync_delay_is_whole_frames_held_at_the_renderers_rate():
    assert hold_frames(80, 25) == 2 and hold_frames(40, 16) == 1 and hold_frames(0, 25) == 0
    vf, steps = post_filter(fps=25, delay_ms=80, duration_ms=1000, post={**CFG.post, "interpolate": MINTERPOLATE})
    assert vf.startswith("tpad=start=2:start_mode=clone,hqdn3d")
    assert [s["step"] for s in steps] == ["lipsync_delay", "denoise", "interpolate", "upscale", "conform"]


def test_the_delay_holds_the_first_frame_and_keeps_the_length(tmp_path):
    raw = _numbered(tmp_path / "raw.mp4", frames=12, fps=25)
    out = tmp_path / "out.mp4"
    finish(raw, out, fps=25, delay_ms=80, duration_ms=400,
           post={**SMALL, "fps": 25, "denoise": None, "interpolate": None})
    lumas = _lumas(out)
    assert len(lumas) == 10                                  # 400 ms at 25 fps: the length is kept
    assert lumas[:3] == [lumas[0]] * 3 and abs(lumas[0] - 16) <= 2   # frame 0 shown three times
    assert abs(lumas[3] - 24) <= 2 and abs(lumas[9] - 72) <= 2       # then 1..7: the tail is dropped


def _retime(src, dst, fps):
    """Stands in for RIFE: the same contract (a clip at `fps`), made by FFmpeg."""
    _ff("-i", str(src), "-vf", f"fps={fps}", "-c:v", "libx264", "-preset", "ultrafast", str(dst))
    return {"frames_out": int(_probe(dst)["video"]["nb_read_frames"])}


@pytest.mark.parametrize("interpolate", ["rife", MINTERPOLATE])
def test_a_finished_clip_meets_the_master_clip_spec(tmp_path, interpolate):
    raw = _numbered(tmp_path / "raw.mp4", frames=20, fps=16, size="832x480")
    out = tmp_path / "out.mp4"
    steps = finish(raw, out, fps=16, delay_ms=40, duration_ms=1167, retime=_retime, work=tmp_path,
                   post={**CFG.post, "preset": "ultrafast", "interpolate": interpolate})
    assert [s["step"] for s in steps] == ["lipsync_delay", "denoise", "interpolate", "upscale", "conform"]
    v = _probe(out)
    assert "audio" not in v
    v = v["video"]
    assert (v["codec_name"], v["pix_fmt"], v["width"], v["height"], v["r_frame_rate"]) == \
        ("h264", "yuv420p", 1920, 1080, "30/1")
    assert int(v["nb_read_frames"]) == 35 == steps[-1]["frames"]        # round(1.167 s x 30)
    assert native_frames(1167, 16) == 19


def test_rife_needs_its_retimer():
    with pytest.raises(ValueError, match="retimer"):
        finish(Path("x.mp4"), Path("y.mp4"), fps=25, delay_ms=0, duration_ms=1000, post=CFG.post)


# -- renderers and fallback ----------------------------------------------------

def test_a_missing_renderer_names_everything_it_lacks(tmp_path):
    r = {**CFG.renderers["longcat"], "python": str(tmp_path / "no-venv"), "comfyui": str(tmp_path / "no-comfy"),
         "weights": [str(tmp_path / "no.safetensors")]}
    with pytest.raises(P.RendererUnavailable) as e:
        P.ComfyRenderer("longcat", r, CFG.guard).render(tmp_path / "s.png", tmp_path / "a.wav", tmp_path / "w",
                                                       frames=10, seed=1, prompt="p")
    assert all(str(tmp_path / n) in str(e.value) for n in ("no-venv", "no-comfy", "no.safetensors"))


def test_the_renderer_encodes_once_per_prompt_then_renders_under_the_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")
    for d in ("venv", "comfy"):
        (tmp_path / d).mkdir()
    r = {**CFG.renderers["s2v"], "python": str(tmp_path / "venv"), "comfyui": str(tmp_path / "comfy"),
         "weights": [], "commit": None}
    calls = []

    def run(argv, *, cwd, log_dir, name, guard, cooldown_s):
        calls.append((name, cooldown_s))
        wf = json.loads(Path(argv[4]).read_text())
        for n in wf.values():
            if n["class_type"] == "SaveConditioningFile":
                Path(n["inputs"]["path"]).parent.mkdir(parents=True, exist_ok=True)
                Path(n["inputs"]["path"]).write_bytes(b"pt")
            if n["class_type"] == "SaveImage":
                prefix = Path(argv[5]) / "output" / n["inputs"]["filename_prefix"]
                prefix.parent.mkdir(parents=True)
                _ff("-f", "lavfi", "-i", "testsrc2=s=64x48:r=16", "-frames:v", "21",
                    str(prefix.parent / "frame_%05d_.png"))
        return {"peak_vram_mib": 7008.0}

    still, audio = tmp_path / "s.png", tmp_path / "a.wav"
    _ff("-f", "lavfi", "-i", "testsrc2=s=64x48", "-frames:v", "1", str(still))
    _ff("-f", "lavfi", "-i", "sine=d=1", str(audio))
    ren = P.ComfyRenderer("s2v", r, CFG.guard, run=run)
    raw, info = ren.render(still, audio, tmp_path / "w1", frames=17, seed=3, prompt="p")
    assert calls == [("s2v-encode", 300), ("s2v-render", P.FOLLOW_ON_COOLDOWN_S)]
    assert _probe(raw)["video"]["r_frame_rate"] == "16/1" and info["frames_generated"] == 21
    ren.render(still, audio, tmp_path / "w2", frames=17, seed=3, prompt="p")      # same prompt: cached
    assert calls[-1] == ("s2v-render", 300) and len(calls) == 3
    ren.render(still, audio, tmp_path / "w2", frames=17, seed=3, prompt="p")      # resumed: no run
    assert len(calls) == 3


def test_the_scorer_measures_a_480_copy_of_the_clip_under_the_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ROOT", tmp_path)
    (tmp_path / "x").write_text("")
    clip = _numbered(tmp_path / "c.mp4", frames=6, fps=30, size="1920x1080")
    seen = {}

    def run(argv, *, cwd, log_dir, name, guard, cooldown_s):
        v = _probe(Path(argv[argv.index("--video") + 1]))["video"]
        seen.update(size=(v["width"], v["height"]), name=name, cooldown=cooldown_s,
                    ref=argv[argv.index("--ref-image") + 1])
        Path(argv[argv.index("--out") + 1]).write_text('{"lipsync": {"confidence": 0.9}}')
        return {}

    score = P.Scorer({**CFG.score, "python": "x", "src": "x", "script": "x"}, CFG.guard, run=run)
    assert score(clip, tmp_path / "a.wav", tmp_path / "ref.png", tmp_path)["lipsync"]["confidence"] == 0.9
    assert seen == {"size": (854, 480), "name": "score", "cooldown": 60, "ref": str(tmp_path / "ref.png")}


class _Unavailable:
    def render(self, *a, **k):
        raise P.RendererUnavailable("presenter renderer 'longcat' is not installed: missing x")


class _Camera:
    def animate(self, still, out, *, duration_ms, motion):
        self.motion = motion
        return _numbered(out, frames=round(duration_ms * 30 / 1000), fps=30)


class _Lips:
    """Records the rate it was given and returns a clip at that rate, as MuseTalk does."""

    def sync(self, clip, audio, out):
        self.fps = _probe(clip)["video"]["r_frame_rate"]
        _ff("-i", str(clip), "-c:v", "libx264", "-preset", "ultrafast", str(out))
        return {"provider": "musetalk", "confidence": 0.95, "offset_ms": 0}


def _cfg(fallback):
    from dataclasses import replace
    return replace(CFG, fallback=fallback, post={**SMALL, "preset": "ultrafast"})


def test_an_uninstalled_renderer_falls_back_only_when_the_config_allows_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")
    kw = dict(still=tmp_path / "s.png", audio=tmp_path / "a.wav", duration_ms=1000, framing="close",
              camera="drift", seed=5, prompt="by the map")
    with pytest.raises(P.RendererUnavailable):
        P.Presenter(_cfg(None), renderers={"longcat": _Unavailable()}, scorer=False).render(
            out=tmp_path / "a.mp4", **kw)
    cam, lips = _Camera(), _Lips()
    rec = P.Presenter(_cfg("kenburns-musetalk"), camera=cam, lips=lips, renderers={"longcat": _Unavailable()},
                      scorer=False).render(out=tmp_path / "b.mp4", **kw)
    assert rec["renderer"] == "kenburns-musetalk" and rec["fallback"]["from"] == "longcat"
    assert "missing x" in rec["fallback"]["reason"] and rec["seed"] == 5
    assert rec["lipsync"]["confidence"] == 0.95 and cam.motion == "kenburns:drift"
    # MuseTalk is given the move at 25 fps, the rate its lead was measured at, and the clip it
    # returns is conformed back to the master's 30 fps at exactly the shot's length.
    assert lips.fps == "25/1"
    v = _probe(tmp_path / "b.mp4")["video"]
    assert v["r_frame_rate"] == "30/1" and int(v["nb_read_frames"]) == 30
    assert json.loads((tmp_path / "cache" / "work" / "b" / "record.json").read_text()) == rec


def test_a_rendered_shot_is_finished_scored_and_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")

    class Fake:
        def render(self, still, audio, work, *, frames, seed, prompt):
            self.args = (frames, seed, prompt)
            return _numbered(work / "frames.mp4", frames=frames, fps=25), {"wall_s": 1.0, "peaks": {}}

    def scorer(clip, audio, reference, work):
        return {"lipsync": {"confidence": 0.9, "offset_ms": 0}, "identity": {"cosine_mean": 0.8}}

    fake = Fake()
    pres = P.Presenter(_cfg(None), renderers={"longcat": fake, "s2v": fake}, scorer=scorer, retime=_retime)
    rec = pres.render(still=tmp_path / "s.png", audio=tmp_path / "a.wav", out=tmp_path / "c.mp4",
                      duration_ms=1000, framing="close", camera="push_in", seed=9, prompt="by the map.")
    assert fake.args[0] == 25 and fake.args[1] == 9 and fake.args[2].startswith("by the map. The presenter")
    assert (rec["renderer"], rec["model"], rec["config_sha256"]) == ("longcat", "longcat-video-avatar-1.6", CFG.sha)
    assert rec["post"][0] == {"step": "lipsync_delay", "delay_ms": 80, "hold_frames": 2, "effective_ms": 80.0}
    assert rec["lipsync"] == {"provider": "syncnet", "confidence": 0.9, "offset_ms": 0}
    assert int(_probe(tmp_path / "c.mp4")["video"]["nb_read_frames"]) == 30
    assert pres.render(still=tmp_path / "s.png", audio=tmp_path / "a.wav", out=tmp_path / "c.mp4",
                       duration_ms=1000, framing="close", camera="push_in", seed=9, prompt="x") == rec


def test_every_presenter_weight_reaches_the_licence_check():
    names = set(P.Presenter(CFG, renderers={}, scorer=False).licences().values())
    assert {"longcat-video-avatar-1.6", "wan2.2-s2v-14b-q4km", "wan-2.1-vae", "rife-4.25"} <= names
    from studio.core.config import licences
    assert names <= set(licences()["allowed"])


# -- the stage: legacy path unchanged, new path wired ---------------------------

class _Video:
    """MockVideo that records each motion it was asked for."""

    def __init__(self):
        from studio.providers.mock import MockVideo
        self.inner, self.motions = MockVideo(), []

    def animate(self, still, out, *, duration_ms, motion):
        self.motions.append(motion)
        return self.inner.animate(still, out, duration_ms=duration_ms, motion=motion)


def _episode(tmp_path, providers):
    from studio.core.context import Context
    from studio.core.state import Store
    root = tmp_path / "ch" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "cast.json").write_text(json.dumps([{"id": "host-01", "name": "Mara", "role": "host",
                                                 "canon": {"look": "x"}, "voice_id": "af_heart"}]))
    (root / "vo_timeline.json").write_text(json.dumps([
        {"beat_id": "b0", "start_ms": 0, "end_ms": 1500, "text": "One line.", "speaker": None},
        {"beat_id": "b1", "start_ms": 1500, "end_ms": 3000, "text": "Two line.", "speaker": None}]))
    (root / "storyboard.json").write_text(json.dumps({"style": "photographic, 35mm lens", "shots": [
        {"chunk": 0, "prompt": "the canal locks at dawn", "camera": "pan_left"},
        {"chunk": 1, "prompt": "standing by the wall map", "character_ids": ["host-01"], "framing": "close",
         "camera": "drift", "motion": "presenter"}]}))
    _ff("-f", "lavfi", "-i", "sine=d=3", "-ar", "48000", str(root / "vo_en.wav"))
    return Context(episode_id="ch-EP01", topic="t", root=root, store=Store(tmp_path / "s.db"), cas=None,
                   fmt=Format.load("presenter"), pack=Pack.load("geography-economics"), providers=providers)


def _mocks():
    from studio.providers import mock
    from studio.providers.lipsync import MockIdentity, MockLipSync
    return {"image": mock.MockImage(), "video": _Video(), "lipsync": MockLipSync(), "identity": MockIdentity(),
            "_real": False}


def test_without_a_presenter_config_a_presenter_shot_is_ken_burns_with_a_redrawn_mouth(tmp_path):
    """The legacy path, unchanged: the shot's motion is rewritten to a camera move, MuseTalk's
    stand-in re-draws the mouth, and nothing of the new path is written."""
    from studio.stages.media import b6_shots
    providers = _mocks()
    ctx = _episode(tmp_path, providers)
    b6_shots(ctx)
    assert sorted(providers["video"].motions) == ["kenburns:drift", "kenburns:pan_left"]
    sync = json.loads((ctx.root / "lipsync.json").read_text())
    assert sync == [{"idx": 1, "provider": "mock", "confidence": 1.0, "offset_ms": 0}]
    assert not (ctx.root / "presenter.json").exists()
    assert sorted(p.name for p in (ctx.root / "clips").iterdir() if p.name.endswith(".lips.mp4"))
    ctx.store.close()


def test_with_a_presenter_config_the_shot_goes_to_its_framings_model(tmp_path):
    from studio.stages.media import b6_shots

    class FakePresenter:
        cfg, VERSION, calls = CFG, "presenter-v1-test", []

        def render(self, *, still, audio, out, duration_ms, framing, camera, seed, prompt, reference):
            self.calls.append((framing, camera, duration_ms, seed, prompt))
            _numbered(out, frames=round(duration_ms * 30 / 1000), fps=30, size="320x180")
            return {"renderer": CFG.renderer_for(framing), "model": "m", "seed": seed, "fallback": None,
                    "lipsync": {"provider": "syncnet", "confidence": 0.91, "offset_ms": 0}}

    providers = {**_mocks(), "presenter": FakePresenter()}
    ctx = _episode(tmp_path, providers)
    b6_shots(ctx)
    assert providers["video"].motions == ["kenburns:pan_left"]          # the presenter shot never hit the camera
    seed = P.shot_seed("presenter-v1", "ch-EP01", 1500, 3000)
    assert FakePresenter.calls == [("close", "drift", 1500, seed, "standing by the wall map")]
    rec = json.loads((ctx.root / "presenter.json").read_text())
    assert [(r["idx"], r["renderer"], r["seed"]) for r in rec] == [(1, "longcat", seed)]
    assert json.loads((ctx.root / "lipsync.json").read_text()) == [
        {"idx": 1, "provider": "syncnet", "confidence": 0.91, "offset_ms": 0}]
    assert (ctx.root / "picture.mp4").exists()
    ctx.store.close()
