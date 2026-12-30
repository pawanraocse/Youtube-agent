"""Provider sets, chosen by name. Callers never branch on which one is active.

- `mock` / `agent`: generated stand-ins for every medium (no weights, no GPU). They
  differ only in where the text stages come from.
- `local`: real media from the format's `providers` map, agent text, and a folder
  drop instead of a platform upload. Safe for dev runs.
- `youtube`: as `local`, but B11 uploads through the YouTube Data API (the master, and
  the verticals to Shorts). Every other platform gets the folder drop. Never with
  `--auto-approve` (CONSTITUTION §4).
- `live`: as `youtube`, plus a real publisher for every other platform the channel's
  policy names (Instagram, Facebook, TikTok, LinkedIn), each with its own token file.
"""

from __future__ import annotations

from pathlib import Path

from studio.core.config import ROOT, Format

MODELS = ROOT / "data" / "models"
#: A-2: the human-curated music library (`validate_manifest` says what is wrong with it).
MUSIC_LIBRARY = ROOT / "music" / "manifest.json"
SETS = ("mock", "agent", "local", "youtube", "live")

#: Providers that are this repository's own code and ship no third-party weight.
#: `check_licences` exempts them; everything else must be in licenses.yaml.
OWN_CODE = {"kenburns", "parallax", "procedural", "library", "youtube", "folder-drop", "charts"}


def kokoro_voice_ids() -> set[str] | None:
    path = MODELS / "voices-v1.0.bin"
    if not path.exists():
        return None
    import numpy as np
    return set(np.load(path).keys())


def build(set_name: str, fmt: Format, drop_dir: Path, platforms: tuple[str, ...] = (),
          presenter: str | None = None) -> dict:
    """`presenter` names a channel's `renderers/<name>.yaml` (channel.yaml `presenter_render`).
    On a real set it adds the talking-head `presenter` provider; mock sets never have one."""
    if set_name not in SETS:
        raise SystemExit(f"provider set {set_name!r} is unknown — choose from {', '.join(SETS)}")
    from studio.providers import mock
    from studio.providers.lipsync import MockIdentity, MockLipSync
    from studio.providers.music import MockMusic
    if set_name in ("mock", "agent"):
        return {"text": mock.MockText(), "image": mock.MockImage(), "video": mock.MockVideo(),
                "stock": mock.MockStock(), "tts": mock.MockTTS(), "align": mock.MockAlign(),
                "depth": mock.MockDepth(), "music": MockMusic(),
                "lipsync": MockLipSync(), "identity": MockIdentity(),
                "publish": mock.MockPublish(drop_dir), "motion": _mock_motion(), "_real": False, "_publish_real": False}

    want = fmt.providers
    from studio.core.config import PlatformSpec
    frame = PlatformSpec.load(fmt.master)
    size = (frame.width, frame.height)
    chosen = {"text": mock.MockText(), "stock": mock.MockStock(), "depth": mock.MockDepth(),
              "image": _image(want.get("image", "flux2-klein-4b")),
              "video": _video(want.get("video", "kenburns"), want.get("hero_video"), size, want.get("hero_upscale")),
              "tts": _tts(want.get("tts", "kokoro-82m"), float(want.get("tts_speed", "1.0"))),
              "align": _align(want.get("align", "faster-whisper")),
              "music": _music(want.get("music", "procedural")),
              # No licensed face-embedding model is wired (DEBT-005): identity stays
              # unmeasured on a real render, which LOCK 3 reports as a finding.
              "lipsync": _lipsync(want.get("lipsync")), "identity": None,
              "motion": _motion(want.get("motion")),
              "_real": True, "_publish_real": set_name in ("youtube", "live")}
    if presenter is not None:
        chosen["presenter"] = _presenter(presenter, chosen["lipsync"])
    if set_name in ("youtube", "live"):
        from studio.providers.youtube import YouTubePublish
        yt = YouTubePublish(ROOT / "data" / "youtube" / "client_secret.json",
                            ROOT / "data" / "youtube" / "token.json")
        chosen["publish"] = yt
        chosen["publishers"] = {"youtube-long": yt, "youtube_shorts": yt}
        if set_name == "live":
            chosen["publishers"].update(social_publishers(platforms))
    else:
        chosen["publish"] = mock.MockPublish(drop_dir)
    return chosen


def social_publishers(platforms: tuple[str, ...], root: Path = ROOT / "data") -> dict:
    """A publisher per non-YouTube platform the channel posts to. Each reads its own
    token file at publish time, so a missing one fails that platform alone."""
    out = {}
    if "instagram_reels" in platforms or "facebook_reels" in platforms:
        from studio.providers.meta import FacebookReels, InstagramReels
        out["instagram_reels"] = InstagramReels(root / "meta" / "token.json")
        out["facebook_reels"] = FacebookReels(root / "meta" / "token.json")
    if "tiktok" in platforms:
        from studio.providers.tiktok import TikTokPublish
        out["tiktok"] = TikTokPublish(root / "tiktok" / "token.json")
    if "linkedin" in platforms:
        from studio.providers.linkedin import LinkedInPublish
        out["linkedin"] = LinkedInPublish(root / "linkedin" / "token.json")
    return {p: v for p, v in out.items() if p in platforms}


def _mock_motion():
    from studio.providers.hyperframes import MockMotion
    return MockMotion()


def _motion(name: str | None):
    """The motion format's renderer (F3); None for a format that names none."""
    if name is None:
        return None
    if name == "hyperframes":
        from studio.providers.hyperframes import HyperframesMotion
        return HyperframesMotion(ROOT / "data" / "cache" / "motion")
    raise SystemExit(f"motion provider {name!r} is not wired")


def _lipsync(name: str | None):
    """None when the format names no lip-sync model: a presenter shot then stops B6
    with a message, rather than shipping a mouth that does not move with the words."""
    if name is None:
        return None
    if name == "musetalk":
        from studio.providers.lipsync import MuseTalkLipSync
        return MuseTalkLipSync(MODELS / "musetalk" / "command.json")
    raise SystemExit(f"lipsync provider {name!r} is not wired")


def _presenter(name: str, lips):
    from studio.core.config import PresenterRender
    from studio.providers.kenburns import KenBurns
    from studio.providers.presenter import Presenter
    cfg = PresenterRender.load(name)
    if cfg.fallback == "kenburns-musetalk" and lips is None:
        raise SystemExit(f"renderers/{name}.yaml falls back to Ken Burns + MuseTalk, but the format names no "
                         "lip-sync model — set providers.lipsync or fallback: null")
    return Presenter(cfg, camera=KenBurns(), lips=lips)


def _image(name: str):
    if name == "flux2-klein-4b":
        from studio.providers.gpu import Flux2KleinImage
        return Flux2KleinImage()
    if name == "mock":
        from studio.providers.mock import MockImage
        return MockImage()
    raise SystemExit(f"image provider {name!r} is not wired")


#: Each hero model's native render size, landscape; a portrait master renders it turned.
HERO_NATIVE = {"wan-2.2-i2v-a14b": (832, 480)}


def _hero(name: str | None, size: tuple[int, int] = (1920, 1080), upscale: str | None = None):
    """The renderer for `aivideo` shots, by `hero_video` (a format's, or a channel's opt-in).
    `size` is the master's frame; a 9:16 master renders the model at its native size turned on
    its side, so the clip is never cropped from a landscape render. `upscale` (a channel's
    `hero_upscale`) names a Real-ESRGAN model that brings an A14B clip to the master's size."""
    if name is None:
        return None
    w, h = HERO_NATIVE.get(name, (0, 0))
    native = {} if size == (1920, 1080) else (
        {"width": w, "height": h} if size[0] >= size[1] else {"width": h, "height": w})
    native.update({} if size == (1920, 1080) else {"out_width": size[0], "out_height": size[1]})
    if upscale is not None and name != "wan-2.2-i2v-a14b":
        raise SystemExit(f"hero upscale {upscale!r} is not wired for {name}; only wan-2.2-i2v-a14b takes one")
    if name == "wan-2.2-i2v-a14b":
        from studio.providers.presenter import Upscaler
        from studio.providers.wan_a14b import GUARD, UPSCALERS, WanA14B
        if upscale is not None and upscale not in UPSCALERS:
            raise SystemExit(f"hero upscale {upscale!r} is not wired; choose from {', '.join(UPSCALERS)}")
        return WanA14B(**native, upscale=Upscaler(UPSCALERS[upscale], GUARD) if upscale else None)
    raise SystemExit(f"hero video provider {name!r} is not wired")


def _video(name: str, hero: str | None, size: tuple[int, int] = (1920, 1080), upscale: str | None = None):
    from studio.providers.gpu import HybridVideo
    from studio.providers.kenburns import KenBurns
    hero_p = _hero(hero, size, upscale)
    if name == "kenburns":
        return HybridVideo(KenBurns(*size), hero_p)
    if size != (1920, 1080):
        raise SystemExit(f"video provider {name!r} renders 1920x1080 only; a {size[0]}x{size[1]} master needs kenburns")
    if name == "parallax":
        from studio.providers.parallax import Parallax
        return HybridVideo(Parallax(), hero_p, flat=KenBurns())
    raise SystemExit(f"video provider {name!r} is not wired")


def _tts(name: str, speed: float = 1.0):
    if name == "kokoro-82m":
        from studio.providers.kokoro import KokoroTTS
        return KokoroTTS(MODELS, speed=speed)
    raise SystemExit(f"tts provider {name!r} is not wired")


def _align(name: str):
    if name == "faster-whisper":
        import os
        os.environ.setdefault("HF_HOME", str(MODELS / "hf"))
        from studio.providers.whisper import WhisperAlign
        return WhisperAlign("small")
    raise SystemExit(f"align provider {name!r} is not wired")


def _music(name: str):
    from studio.providers.music import AceStepMusic, LibraryMusic, MockMusic, ProceduralMusic
    return {"procedural": ProceduralMusic, "library": lambda: LibraryMusic(MUSIC_LIBRARY),
            "ace-step-1.5": AceStepMusic, "none": MockMusic}[name]()
