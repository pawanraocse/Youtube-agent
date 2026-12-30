"""Real-weight tests for the GPU providers. Skipped unless CUDA and the weights are
present (NFR-010), so the default suite stays model-free on any machine."""

import subprocess
from pathlib import Path

import pytest

from studio.providers.kenburns import MOVES, KenBurns

ROOT = Path(__file__).resolve().parents[1]
HUB = ROOT / "data" / "models" / "hf" / "hub"


def _cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


needs_flux = pytest.mark.skipif(
    not (_cuda() and (HUB / "models--black-forest-labs--FLUX.2-klein-4B").exists()),
    reason="CUDA or FLUX.2 klein weights absent")


def _probe(path: Path) -> list[str]:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height,nb_frames", "-of", "csv=p=0", str(path)],
                          capture_output=True, text=True, check=True).stdout.strip().split(",")


@pytest.mark.parametrize("move", sorted(MOVES))
def test_every_camera_move_renders_1080p30_at_the_shot_length(tmp_path, move):
    still = tmp_path / "s.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720",
                    "-frames:v", "1", str(still)], check=True, capture_output=True)
    out = KenBurns().animate(still, tmp_path / "c.mp4", duration_ms=2000, motion=f"kenburns:{move}")
    assert _probe(out) == ["1920", "1080", "60"]


def test_hybrid_routes_only_aivideo_to_the_hero_renderer(tmp_path):
    from studio.providers.gpu import HybridVideo
    calls = []

    class Rec:
        def __init__(self, name): self.name = name
        def animate(self, still, out, *, duration_ms, motion):
            calls.append((self.name, motion)); return out

    h = HybridVideo(Rec("camera"), Rec("hero"))
    h.animate(tmp_path / "a", tmp_path / "b", duration_ms=1000, motion="aivideo:push_in")
    h.animate(tmp_path / "a", tmp_path / "b", duration_ms=1000, motion="kenburns:drift")
    assert calls == [("hero", "aivideo:push_in"), ("camera", "kenburns:drift")]
    HybridVideo(Rec("camera"), None).animate(tmp_path / "a", tmp_path / "b", duration_ms=1, motion="aivideo:x")
    assert calls[-1][0] == "camera"


@needs_flux
def test_flux_still_and_reference_conditioned_still(tmp_path):
    from PIL import Image
    from studio.providers.gpu import Flux2KleinImage
    img = Flux2KleinImage()
    ref = img.generate("portrait of a sage with a white beard, plain background", tmp_path / "r.png",
                       width=1024, height=1024)
    shot = img.generate("the sage sits by a river at dusk", tmp_path / "s.png", width=1920, height=1080,
                        reference=[ref])
    w, h = Image.open(shot).size
    assert w > h and abs(w / h - 16 / 9) < 0.02


def test_flux_quantises_to_nf4_once_and_loads_the_saved_copy_after(monkeypatch):
    """Quantising FLUX.2 on every load read the bf16 checkpoint through host RAM each time; one
    load in English B6 took 1 h 26 min (2026-12-05). The transformer and text encoder now go
    through `_nf4_once`, as Wan's do, and the pipeline is handed them already quantised."""
    import diffusers
    from studio.providers import gpu

    made, piped = [], {}

    def once(name, from_repo, from_saved):
        made.append(name)
        return f"<{name}>"

    class Pipe:
        vae = type("V", (), {"enable_tiling": lambda self: None})()
        def to(self, device): return self
        def set_progress_bar_config(self, **kw): pass

    def from_pretrained(repo, **kw):
        piped.update(kw, repo=repo)
        return Pipe()

    monkeypatch.setattr(gpu, "_nf4_once", once)
    monkeypatch.setattr(gpu, "_evict", lambda keep: None)
    monkeypatch.setattr(gpu, "_RESIDENT", {})
    monkeypatch.setattr(diffusers.Flux2KleinPipeline, "from_pretrained", from_pretrained)
    gpu.Flux2KleinImage()._pipe()
    assert made == ["flux2-klein-transformer", "flux2-klein-text-encoder"]
    assert piped["transformer"] == "<flux2-klein-transformer>"
    assert piped["text_encoder"] == "<flux2-klein-text-encoder>"
    assert "quantization_config" not in piped and piped["repo"] == gpu.Flux2KleinImage.REPO
