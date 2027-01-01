"""disclosure.json names what actually ran: the hero model only when a hero shot rendered,
and every post step (interpolation, upscaling) a presenter clip went through."""
import json
from pathlib import Path
from types import SimpleNamespace

from studio.core.config import ChannelPolicy
from studio.stages.media import _write_disclosure


class _Ctx:
    def __init__(self, root: Path, presenter: list | None):
        self.root = root
        self.providers = {"_real": True, **({"presenter": object()} if presenter is not None else {})}
        self.fmt = SimpleNamespace(providers={"image": "flux2-klein-4b", "video": "parallax",
                                              "hero_video": "wan-2.2-i2v-a14b",
                                              "hero_upscale": "realesr-general-x4v3", "tts": "kokoro-82m"})
        self.policy = ChannelPolicy(slug="t")
        if presenter is not None:
            self.write_json("presenter.json", presenter)

    def read_json(self, name, default=None):
        p = self.root / name
        return json.loads(p.read_text()) if p.exists() else default

    def write_json(self, name, data):
        p = self.root / name
        p.write_text(json.dumps(data))
        return p


def _models(ctx) -> list[str]:
    return json.loads(_write_disclosure(ctx).read_text())["models"]


def test_post_steps_of_presenter_clips_are_disclosed(tmp_path):
    rec = {"model": "longcat-video-avatar-1.6", "fallback": None,
           "post": [{"step": "lipsync_delay"}, {"step": "interpolate", "with": "rife"},
                    {"step": "upscale", "with": "realesr-general-x4v3"}, {"step": "conform"}]}
    ctx = _Ctx(tmp_path, [rec, {"model": "x-fallback", "fallback": "kenburns",
                                "post": [{"step": "upscale", "with": "never-ran"}]}])
    ctx.write_json("shots.json", [{"motion": "presenter"}, {"motion": "drawn"}])
    models = _models(ctx)
    assert {"longcat-video-avatar-1.6", "rife", "realesr-general-x4v3"} <= set(models)
    assert "never-ran" not in models and "x-fallback" not in models


def test_hero_model_only_when_a_hero_shot_rendered(tmp_path):
    ctx = _Ctx(tmp_path, None)
    ctx.write_json("shots.json", [{"motion": "kenburns"}, {"motion": "drawn"}])
    assert "wan-2.2-i2v-a14b" not in _models(ctx)
    ctx.write_json("shots.json", [{"motion": "aivideo"}])
    assert {"wan-2.2-i2v-a14b", "realesr-general-x4v3"} <= set(_models(ctx))
