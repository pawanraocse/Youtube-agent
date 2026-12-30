"""GPU providers: FLUX.2 [klein] 4B stills and the hero-clip router (HybridVideo).

FLUX is Apache-2.0 (`licenses.yaml`) and sized for this machine: 8151 MiB of VRAM and
about 18 GB of WSL RAM. Its transformer and text encoder load in 4-bit NF4, which keeps
the whole pipeline resident on the card with no offload. The hero clips themselves are
Wan 2.2 I2V-A14B, rendered through ComfyUI (`wan_a14b.py`).

Only one GPU model is resident at a time. `b6_shots` renders every still before any
hero clip, and asking the other provider for work first releases this one. The
`_GPU` lock serialises calls from B6's thread pool: the card does one job at a time,
and a second concurrent pipeline would only run it out of memory.
"""

from __future__ import annotations

import gc
import hashlib
import os
import subprocess
import threading
from pathlib import Path

from studio.core.config import FFMPEG, ROOT

HF_HOME = ROOT / "data" / "models" / "hf"
os.environ.setdefault("HF_HOME", str(HF_HOME))
# Not expandable_segments: on WSL its driver-level allocations fail with "CUDA
# driver error: out of memory" when Wan loads after FLUX in the same process, with
# the card at 208 MiB used (measured 2026-11-15). The plain caching allocator runs
# the same FLUX-then-Wan sequence at 6.7 / 6.0 GiB peaks. VAE tiling, not the
# allocator, is what keeps the FLUX decode inside 8 GB.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:False")

_GPU = threading.Lock()
_RESIDENT: dict[str, object] = {}
NF4_DIR = ROOT / "data" / "models" / "nf4"


def _nf4_once(name: str, from_repo, from_saved):
    """Quantise a model to NF4 once, save it, and load the saved copy ever after.

    Quantising on load reads the full bf16 checkpoint through host RAM first:
    measured 11.8 GB peak for the Wan UMT5 encoder and 8.8 GB for the transformer,
    which the kernel's OOM killer ends whenever the desktop is using the rest of
    WSL's ~17 GB. The saved 4-bit copies load at 6.9 GB and 3.7 GB."""
    path = NF4_DIR / name
    if (path / "config.json").exists():
        return from_saved(path)
    model = from_repo()
    tmp = path.with_name(f"{name}.partial")
    model.save_pretrained(tmp)
    tmp.replace(path)
    return model


def _seed(*parts: object) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:4], "big")


VRAM_FRACTION = 0.93     # of 8151 MiB: leaves the CUDA context and the desktop their share


def _evict(keep: str) -> None:
    """Free every resident pipeline except `keep`. Called with _GPU held.

    Also caps this process below the card. On WSL the Windows driver never reports
    out-of-memory: past the card it silently pages VRAM into shared system RAM, and
    the measured cost was a Wan clip going from 5 minutes to 84. With the cap the
    caching allocator hits its own limit first, frees its cache and retries, which
    keeps every tensor on the card."""
    import torch
    for name in [n for n in _RESIDENT if n != keep]:   # keep="" frees everything
        del _RESIDENT[name]
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.set_per_process_memory_fraction(VRAM_FRACTION)
        torch.cuda.empty_cache()


def _fit(img, longest: int):
    w, h = img.size
    scale = min(1.0, longest / max(w, h))
    return img.resize((max(16, int(w * scale) // 16 * 16), max(16, int(h * scale) // 16 * 16)))


#: A generated clip shorter than its shot is slowed to fill it, at most this much: past it,
#: motion visibly stutters.
MAX_STRETCH = 2.0


def conform(raw: Path, out: Path, *, frames: int, fps: int, duration_ms: int, width: int, height: int) -> Path:
    """Conform a generated clip to the master: width x height at 30 fps, exactly the shot's length.
    A clip shorter than its shot is slowed to fill it (at most MAX_STRETCH), then any remainder
    holds its last frame — under a second, so the freeze check never trips on it."""
    seconds = duration_ms / 1000
    natural = frames / fps
    stretch = min(MAX_STRETCH, max(1.0, seconds / natural))
    # Fill then crop: a model's native size (1280x704 is 1.818:1) is rarely the master's 1.778:1,
    # so a plain scale would squash the picture.
    vf = (f"setpts={stretch:.4f}*PTS,scale={width}:{height}:flags=lanczos"
          f":force_original_aspect_ratio=increase,crop={width}:{height},fps=30,"
          f"tpad=stop_mode=clone:stop_duration={max(0.0, seconds - natural * stretch) + 0.1:.3f},"
          f"trim=duration={seconds:.3f},format=yuv420p")
    subprocess.run([*FFMPEG, "-i", str(raw),
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an",
                    str(out.with_suffix(".tmp.mp4"))], check=True, capture_output=True)
    out.with_suffix(".tmp.mp4").replace(out)
    return out


class Flux2KleinImage:
    """Text-to-image, and reference-conditioned image when a character is on screen."""

    REPO = "black-forest-labs/FLUX.2-klein-4B"

    def __init__(self, *, steps: int = 4, gen_width: int = 1280, gen_height: int = 720,
                 negative: str = "") -> None:
        self.steps, self.gen_width, self.gen_height = steps, gen_width, gen_height

    def _pipe(self):
        if "flux" not in _RESIDENT:
            import torch
            from diffusers import BitsAndBytesConfig, Flux2KleinPipeline, Flux2Transformer2DModel
            from transformers import BitsAndBytesConfig as TextBitsAndBytesConfig, Qwen3ForCausalLM
            _evict("flux")
            nf4 = {"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": torch.bfloat16}
            # Quantised once and saved: quantising on every load read the bf16
            # checkpoint through host RAM each time, and one load took 1 h 26 min (2026-12-05).
            tr = _nf4_once(
                "flux2-klein-transformer",
                lambda: Flux2Transformer2DModel.from_pretrained(
                    self.REPO, subfolder="transformer", torch_dtype=torch.bfloat16,
                    quantization_config=BitsAndBytesConfig(**nf4)),
                lambda p: Flux2Transformer2DModel.from_pretrained(p, torch_dtype=torch.bfloat16))
            te = _nf4_once(
                "flux2-klein-text-encoder",
                lambda: Qwen3ForCausalLM.from_pretrained(
                    self.REPO, subfolder="text_encoder", dtype=torch.bfloat16,
                    quantization_config=TextBitsAndBytesConfig(**nf4)),
                lambda p: Qwen3ForCausalLM.from_pretrained(p, dtype=torch.bfloat16, device_map="cuda"))
            pipe = Flux2KleinPipeline.from_pretrained(
                self.REPO, transformer=tr, text_encoder=te, torch_dtype=torch.bfloat16)
            pipe.to("cuda")              # measured: 4.85 GiB resident in NF4
            pipe.vae.enable_tiling()     # untiled decode at 1024x1024 ran out of memory
            pipe.set_progress_bar_config(disable=True)
            _RESIDENT["flux"] = pipe
        return _RESIDENT["flux"]

    def generate(self, prompt: str, out: Path, *, width: int, height: int,
                 reference: Path | list[Path] | None = None, lora: str | None = None, take: int = 0) -> Path:
        import torch
        from PIL import Image
        refs = [reference] if isinstance(reference, (str, Path)) else list(reference or [])
        # Generate at 1280x720 with the target aspect and let the camera stage scale:
        # 1080p doubles the pixels and the activations, and on 8 GB the peak matters
        # more than the last bit of detail a slow camera move would show.
        gw, gh = (self.gen_width, self.gen_height) if width >= height else (self.gen_height, self.gen_width)
        with _GPU:
            pipe = self._pipe()
            kwargs = {}
            if refs:
                # References are VAE-encoded too; at 768 px they cost little memory and
                # still carry the face.
                kwargs["image"] = [_fit(Image.open(r).convert("RGB"), 768) for r in refs]
            image = pipe(prompt=prompt, width=gw, height=gh, num_inference_steps=self.steps,
                         guidance_scale=1.0,
                         generator=torch.Generator("cuda").manual_seed(_seed(prompt, *refs, *([take] if take else []))),
                         **kwargs).images[0]
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp.png")
        image.save(tmp)
        tmp.replace(out)
        return out


class HybridVideo:
    VERSION = "parallax-1+kenburns-1+wan-1"     # bump when any renderer's output changes

    """One VideoProvider over two renderers. The storyboard marks a shot `aivideo`
    and this sends it to Wan; everything else gets a camera move. The pipeline
    cannot tell which ran, which is the Protocol rule."""

    def __init__(self, camera, hero, flat=None) -> None:
        # `flat` is for supplied images — screenshots, charts — which must never be
        # depth-warped: a UI bent by parallax is a misrepresentation of the product.
        self.camera, self.hero, self.flat = camera, hero, flat
        # A hero with its own VERSION (Wan2.2-I2V-A14B) is in every clip's key, so a clip from one
        # hero model never stands in for another's.
        if getattr(hero, "VERSION", None):
            self.VERSION = f"{HybridVideo.VERSION}+{hero.VERSION}"

    def licences(self) -> dict[str, str]:
        """Weights the hero loads beyond the one its provider name stands for, for check_licences."""
        return self.hero.licences() if hasattr(self.hero, "licences") else {}

    def prepare(self, jobs: list[tuple[Path, str]]) -> None:
        """Batch any per-shot setup the hero renderer needs before the first clip."""
        hero_jobs = [(s, m) for s, m in jobs if m.partition(":")[0] == "aivideo"]
        if hero_jobs and self.hero is not None and hasattr(self.hero, "prepare"):
            self.hero.prepare(hero_jobs)

    def animate(self, still: Path, out: Path, *, duration_ms: int, motion: str, take: int = 0) -> Path:
        kind = motion.partition(":")[0]
        target = (self.hero if kind == "aivideo" and self.hero is not None
                  else self.flat if kind == "flat" and self.flat is not None else self.camera)
        # Only the hero takes another seed (B6's text gate); the camera moves are deterministic.
        return target.animate(still, out, duration_ms=duration_ms, motion=motion, **({"take": take} if take else {}))
