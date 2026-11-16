"""Provider sets, chosen by name. Callers never branch on which one is active.

- `mock` / `agent`: generated stand-ins for every medium (no weights, no GPU). They
  differ only in where the text stages come from.
- `local`: real media from the format's `providers` map, agent text, and a folder
  drop instead of a platform upload. Safe for dev runs.
- `youtube`: as `local`, but B11 uploads through the YouTube Data API. Never with
  `--auto-approve` (CONSTITUTION §4).
"""

from __future__ import annotations

from pathlib import Path

from studio.core.config import ROOT, Format

MODELS = ROOT / "data" / "models"
SETS = ("mock", "agent", "local", "youtube")

#: Providers that are this repository's own code and ship no third-party weight.
#: `check_licences` exempts them; everything else must be in licenses.yaml.
OWN_CODE = {"kenburns", "parallax", "procedural", "library", "youtube", "folder-drop", "charts"}


def kokoro_voice_ids() -> set[str] | None:
    path = MODELS / "voices-v1.0.bin"
    if not path.exists():
        return None
    import numpy as np
    return set(np.load(path).keys())


def build(set_name: str, fmt: Format, drop_dir: Path) -> dict:
    if set_name not in SETS:
        raise SystemExit(f"provider set {set_name!r} is unknown — choose from {', '.join(SETS)}")
    from studio.providers import mock
    from studio.providers.music import MockMusic
    if set_name in ("mock", "agent"):
        return {"text": mock.MockText(), "image": mock.MockImage(), "video": mock.MockVideo(),
                "stock": mock.MockStock(), "tts": mock.MockTTS(), "align": mock.MockAlign(),
                "depth": mock.MockDepth(), "music": MockMusic(),
                "publish": mock.MockPublish(drop_dir), "_real": False, "_publish_real": False}

    want = fmt.providers
    chosen = {"text": mock.MockText(), "stock": mock.MockStock(), "depth": mock.MockDepth(),
              "image": _image(want.get("image", "flux2-klein-4b")),
              "video": _video(want.get("video", "kenburns"), want.get("hero_video")),
              "tts": _tts(want.get("tts", "kokoro-82m")),
              "align": _align(want.get("align", "faster-whisper")),
              "music": _music(want.get("music", "procedural")),
              "_real": True, "_publish_real": set_name == "youtube"}
    if set_name == "youtube":
        from studio.providers.youtube import YouTubePublish
        chosen["publish"] = YouTubePublish(ROOT / "data" / "youtube" / "client_secret.json",
                                           ROOT / "data" / "youtube" / "token.json")
    else:
        chosen["publish"] = mock.MockPublish(drop_dir)
    return chosen


def _image(name: str):
    if name == "flux2-klein-4b":
        from studio.providers.gpu import Flux2KleinImage
        return Flux2KleinImage()
    if name == "mock":
        from studio.providers.mock import MockImage
        return MockImage()
    raise SystemExit(f"image provider {name!r} is not wired")


def _video(name: str, hero: str | None):
    from studio.providers.gpu import HybridVideo, WanI2V
    from studio.providers.kenburns import KenBurns
    hero_p = WanI2V() if hero == "wan-2.2-5b-ti2v" else None
    if name == "kenburns":
        return HybridVideo(KenBurns(), hero_p)
    if name == "parallax":
        from studio.providers.parallax import Parallax
        return HybridVideo(Parallax(), hero_p, flat=KenBurns())
    if name == "wan-2.2-5b-ti2v":
        from studio.providers.parallax import Parallax
        return HybridVideo(Parallax(), WanI2V(), flat=KenBurns())
    raise SystemExit(f"video provider {name!r} is not wired")


def _tts(name: str):
    if name == "kokoro-82m":
        from studio.providers.kokoro import KokoroTTS
        return KokoroTTS(MODELS)
    raise SystemExit(f"tts provider {name!r} is not wired")


def _align(name: str):
    if name == "faster-whisper":
        import os
        os.environ.setdefault("HF_HOME", str(MODELS / "hf"))
        from studio.providers.whisper import WhisperAlign
        return WhisperAlign("small")
    raise SystemExit(f"align provider {name!r} is not wired")


def _music(name: str):
    from studio.providers.music import LibraryMusic, MockMusic, ProceduralMusic
    return {"procedural": ProceduralMusic, "library": lambda: LibraryMusic(ROOT / "music" / "manifest.json"),
            "none": MockMusic}[name]()
