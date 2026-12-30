"""Wan2.2-I2V-A14B hero clips: photographic cutaways that need real motion (opt-in).

Adopted from the 2026-11-30 spike (SESSION-SNAPSHOT.md): on EP02 shots 0, 34 and 63 it gave a
real push-in and moving water or figures where the TI2V-5B gave a near-static picture, in less
time (198-319 s against 293-320 s) and less VRAM (5518 against 7420 MiB peak). A channel opts in
with `hero_video: wan-2.2-i2v-a14b` in its channel.yaml; no format names it.

It runs as the presenter renderers do (`providers/presenter.py`): the ComfyUI checkout in
`data/models/comfyui` with ComfyUI-GGUF, every step a separate process under
`scripts/run_capped.sh`. Three steps, because the umT5 encoder and the two 14B experts never fit
the card or the 17 GB cgroup together:

1. encode: umT5 alone writes the prompt's and the negative's conditioning, cached by prompt;
2. high: the high-noise expert runs steps 0-2 of 4 (Lightning LoRA) and saves its latent;
3. low: the low-noise expert runs steps 2-4 from that latent and decodes the frames.

832x480 at 16 fps, retimed to the master's 30 fps by RIFE 4.25 (as the presenter post chain does)
and then conformed like the 5B's clips (`gpu.conform`): FFmpeg's fps=30 alone showed nearly every
frame twice, and the cut juddered (operator 2026-12-05). 69 frames was the
measured ceiling on this machine (cgroup peak 16313 MiB of 17 GB on shot 0), so a shot that would
need more than 69 frames even slowed to MAX_STRETCH gets a Ken Burns move instead, and its record
says why.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from studio.core.cas import hash_inputs
from studio.core.config import FFMPEG, ROOT
from studio.providers.gpu import _GPU, _RESIDENT, MAX_STRETCH, _evict, _seed, conform
from studio.providers.kenburns import KenBurns, camera_of
from studio.providers.presenter import (COMFY_NODES, COMFY_RUN, FOLLOW_ON_COOLDOWN_S, RendererUnavailable, Retimer,
                                       guarded)

COMFY = "data/models/comfyui"
CACHE = ROOT / "data" / "cache" / "wan-a14b"
#: The spike's guard: 17 GB cgroup, 1 GB swap, kill below 2500 MiB available. An idle cooldown
#: before a clip's first step, a shorter one between the two experts.
#: Both waits end once the card is at cool_to_c (at least cooldown_min_s in), the old lengths kept as
#: the cap: fixed, they were 420 s of every 688 s clip, and the card was at 49 C within 30 s of a
#: step ending, with 45-50 C as the idle floor after the full 300 s (measured 2026-12-06).
GUARD = {"memory_max": "17G", "swap_max": "1G", "kill_below_mib": 2500, "cooldown_s": 300,
         "between_s": 120, "cool_to_c": 50, "cooldown_min_s": 30}
#: RIFE 4.25 as the presenter post chain runs it (renderers/presenter-v2.3.yaml, post.rife).
RIFE = {"python": "data/models/musetalk/.venv/bin/python", "root": "data/models/rife",
        "script": "scripts/rife_run.py", "cooldown_s": 10}
#: Real-ESRGAN upscales a channel may opt its A14B clips into (`hero_upscale`), as cartoon-v2's
#: post chain runs them (E56).
UPSCALERS = {"realesr-general-x4v3": {"licence": "realesr-general-x4v3", "python": "data/models/musetalk/.venv/bin/python",
                                      "script": "scripts/sr_run.py", "num_conv": 32, "cooldown_s": 10,
                                      "weights": "data/models/realesrgan/realesr-general-x4v3.pth"}}
MASTER_FPS = 30
NEGATIVE = ("static, frozen, blurry, distorted face, deformed hands, extra limbs, text, "
            "watermark, flicker, morphing")


def motion_prompt(still: Path, motion: str) -> str:
    """The shot's motion prompt. It travels as a sidecar that b6_shots writes next to the still,
    because the VideoProvider protocol carries only a path and a motion name."""
    side = still.with_suffix(".motion.txt")
    prompt = side.read_text().strip() if side.exists() else "subtle natural motion, cinematic"
    _, _, cam = motion.partition(":")
    return f"{prompt}. Camera: {cam.replace('_', ' ')}." if cam else prompt


class WanA14B:
    """Image-to-video: the gated still is the first frame and only motion is generated."""

    RAW_VERSION = "wan-a14b-q4km-lightning4-1"  # bump when the graphs or settings change the 16 fps render
    VERSION = f"{RAW_VERSION}+rife-30fps-1"      # and this when the retime or conform changes the clip
    NEGATIVE = NEGATIVE
    PYTHON = f"{COMFY}/.venv/bin/python"
    CHECKOUT = f"{COMFY}/ComfyUI"
    COMMIT = "f99de883d5e65317c7f4a4b617b5aa7936622029"
    UNET = "Wan2.2-I2V-A14B-{expert}-Q4_K_M.gguf"
    LORA = "wan22-i2v-a14b-lightning-seko-v1-{side}.safetensors"
    TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
    VAE = "wan_2.1_vae.safetensors"            # A14B decodes with the 16-channel Wan 2.1 VAE

    def __init__(self, *, width: int = 832, height: int = 480, fps: int = 16, steps: int = 4, split: int = 2,
                 shift: float = 5.0, max_frames: int = 69, vram_fraction: float = 0.93,
                 out_width: int = 1920, out_height: int = 1080, guard: dict | None = None,
                 cache: Path = CACHE, run=guarded, fallback=None, retime=None, upscale=None) -> None:
        self.width, self.height, self.fps, self.steps, self.split, self.shift = width, height, fps, steps, split, shift
        self.max_frames, self.vram_fraction = max_frames, vram_fraction
        self.out_width, self.out_height = out_width, out_height
        self.guard, self.cache, self.run = guard or GUARD, Path(cache), run
        self.fallback = fallback if fallback is not None else KenBurns(out_width, out_height)
        self.retime = retime if retime is not None else Retimer(RIFE, self.guard, run)
        #: Optional: a model upscale to the master size after the retime (presenter.Upscaler). Its
        #: clips are keyed apart; the 16 fps render is shared.
        self.upscale = upscale
        if upscale is not None:
            self.VERSION = f"{WanA14B.VERSION}+{upscale.licence}-1"

    def licences(self) -> dict[str, str]:
        """The provider name covers the two experts; the rest of what a clip loads is listed here."""
        return {"hero_video.lora": "wan22-i2v-a14b-lightning-seko-v1", "hero_video.text_encoder": "wan-umt5-xxl-fp8",
                "hero_video.vae": "wan-2.1-vae", "hero_video.retime": "rife-4.25",
                **({"hero_video.upscale": self.upscale.licence} if self.upscale is not None else {})}

    def weights(self) -> list[str]:
        dl = f"{COMFY}/dl"
        return [*(f"{dl}/unet/{self.UNET.format(expert=e)}" for e in ("HighNoise", "LowNoise")),
                *(f"{dl}/loras/{self.LORA.format(side=s)}" for s in ("high", "low")),
                f"{self.CHECKOUT}/models/text_encoders/{self.TEXT_ENCODER}", f"{self.CHECKOUT}/models/vae/{self.VAE}",
                f"{self.CHECKOUT}/custom_nodes/ComfyUI-GGUF"]

    def missing(self) -> list[str]:
        gone = [p for p in (self.PYTHON, self.CHECKOUT, *self.weights()) if not (ROOT / p).exists()]
        if not gone:
            head = subprocess.run(["git", "-C", str(ROOT / self.CHECKOUT), "rev-parse", "HEAD"],
                                  capture_output=True, text=True)
            if head.stdout.strip() != self.COMMIT:
                gone.append(f"{self.CHECKOUT} at commit {self.COMMIT} (found {head.stdout.strip() or 'none'})")
        return gone

    def frames_for(self, duration_ms: int) -> int | None:
        """Frames to generate for a shot (4k+1, what the Wan VAE takes, at most max_frames), or None
        when even max_frames slowed to MAX_STRETCH would not fill it."""
        if duration_ms / 1000 > self.max_frames / self.fps * MAX_STRETCH:
            return None
        return min(self.max_frames, max(17, (round(duration_ms / 1000 * self.fps) // 4) * 4 + 1))

    # --- graphs -------------------------------------------------------------------------------

    def encode_graph(self, prompt: str, cond: Path) -> dict:
        return {"1": {"class_type": "CLIPLoader", "inputs": {"clip_name": self.TEXT_ENCODER, "type": "wan"}},
                "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": prompt}},
                "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": self.NEGATIVE}},
                "4": {"class_type": "SaveConditioningFile", "inputs": {"conditioning": ["2", 0],
                                                                       "path": str(cond / "positive.pt")}},
                "5": {"class_type": "SaveConditioningFile", "inputs": {"conditioning": ["3", 0],
                                                                       "path": str(cond / "negative.pt")}}}

    def _expert(self, expert: str, cond: Path, frames: int) -> dict:
        side = "high" if expert == "HighNoise" else "low"
        return {"1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": self.UNET.format(expert=expert)}},
                "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "strength_model": 1.0,
                                                                      "lora_name": self.LORA.format(side=side)}},
                "11": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2", 0], "shift": self.shift}},
                "3": {"class_type": "VAELoader", "inputs": {"vae_name": self.VAE}},
                "7": {"class_type": "LoadImage", "inputs": {"image": "still.png"}},
                "8": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "positive.pt")}},
                "9": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "negative.pt")}},
                "10": {"class_type": "WanImageToVideo", "inputs": {
                    "positive": ["8", 0], "negative": ["9", 0], "vae": ["3", 0], "width": self.width,
                    "height": self.height, "length": frames, "batch_size": 1, "start_image": ["7", 0]}}}

    def _sampler(self, seed: int, latent: list, *, first: bool) -> dict:
        return {"class_type": "KSamplerAdvanced", "inputs": {
            "model": ["11", 0], "add_noise": "enable" if first else "disable", "noise_seed": seed,
            "steps": self.steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["10", 0], "negative": ["10", 1], "latent_image": latent,
            "start_at_step": 0 if first else self.split, "end_at_step": self.split if first else self.steps,
            "return_with_leftover_noise": "enable" if first else "disable"}}

    def high_graph(self, cond: Path, frames: int, seed: int, prefix: str) -> dict:
        return {**self._expert("HighNoise", cond, frames),
                "12": self._sampler(seed, ["10", 2], first=True),
                "13": {"class_type": "SaveLatent", "inputs": {"samples": ["12", 0], "filename_prefix": prefix}}}

    def low_graph(self, cond: Path, frames: int, seed: int, latent: str, prefix: str) -> dict:
        return {**self._expert("LowNoise", cond, frames),
                "14": {"class_type": "LoadLatent", "inputs": {"latent": latent}},
                "12": self._sampler(seed, ["14", 0], first=False),
                "15": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}},
                "16": {"class_type": "SaveImage", "inputs": {"images": ["15", 0], "filename_prefix": f"{prefix}/frame"}}}

    # --- rendering ----------------------------------------------------------------------------

    def animate(self, still: Path, out: Path, *, duration_ms: int, motion: str, take: int = 0) -> Path:
        prompt = motion_prompt(still, motion)
        seed = _seed(still.name, prompt, *([take] if take else []))
        rec = {"renderer": "wan-2.2-i2v-a14b", "version": self.VERSION, "seed": seed, "take": take,
               "duration_ms": duration_ms, "fallback": None}
        frames = self.frames_for(duration_ms)
        if frames is None:
            limit = self.max_frames / self.fps * MAX_STRETCH
            rec.update(renderer="kenburns", fallback={
                "from": "wan-2.2-i2v-a14b",
                "reason": f"the shot is {duration_ms / 1000:.2f} s; {self.max_frames} frames at {self.fps} fps "
                          f"slowed {MAX_STRETCH}x fill at most {limit:.2f} s"})
            self.fallback.animate(still, out, duration_ms=duration_ms, motion=f"kenburns:{camera_of(motion)}")
        else:
            gone = self.missing()
            if gone:
                raise RendererUnavailable("hero renderer wan-2.2-i2v-a14b is not installed: missing "
                                          + "; ".join(gone))
            # Keyed by what the 16 fps render depends on, not by the clip: a change to the retime
            # or conform makes a new clip key but reuses hours of renders. The seed carries the
            # still, the prompt and the take.
            work = self.cache / "work" / hash_inputs(self.RAW_VERSION, seed, frames, self.width, self.height)[:16]
            smooth = work / f"{MASTER_FPS}fps.mp4"
            with _GPU:          # one model on the card: none of this process's, and one clip at a time
                if _RESIDENT:
                    _evict("")
                raw, rec["render"] = self._render(still, prompt, work, frames=frames, seed=seed)
                rec["retime"] = self.retime(raw, smooth, MASTER_FPS)
                if self.upscale is not None:
                    sharp = work / f"{MASTER_FPS}fps.{self.out_width}x{self.out_height}.sr.mp4"
                    rec["upscale"] = self.upscale(smooth, sharp, self.out_width, self.out_height)
                    smooth = sharp
            out.parent.mkdir(parents=True, exist_ok=True)
            conform(smooth, out, frames=round(frames / self.fps * MASTER_FPS), fps=MASTER_FPS,
                    duration_ms=duration_ms, width=self.out_width, height=self.out_height)
        tmp = out.with_suffix(".render.tmp")
        tmp.write_text(json.dumps(rec, indent=1))
        tmp.replace(out.with_suffix(".render.json"))
        return out

    def _render(self, still: Path, prompt: str, work: Path, *, frames: int, seed: int) -> tuple[Path, dict]:
        """(the raw clip at 16 fps, what was measured). Resumes from a raw clip a previous attempt left."""
        raw, info = work / "frames.mp4", work / "render.json"
        if raw.exists() and info.exists():
            return raw, json.loads(info.read_text())
        comfy = work / "comfy"
        for d in ("input", "output", "temp", "user"):        # ComfyUI refuses a missing one
            (comfy / d).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(still, comfy / "input" / "still.png")
        extra = work / "paths.yaml"
        extra.write_text(json.dumps({"studio": {"custom_nodes": str(COMFY_NODES),          # JSON is YAML
                                                "unet": str(ROOT / COMFY / "dl" / "unet"),
                                                "loras": str(ROOT / COMFY / "dl" / "loras")}}))
        cond = self.cache / "cond" / hash_inputs("wan-a14b", self.TEXT_ENCODER, prompt, self.NEGATIVE)[:16]
        cwd = ROOT / self.CHECKOUT

        def step(name: str, graph: dict, cooldown: int) -> dict:
            (work / f"{name}.json").write_text(json.dumps(graph, indent=1))
            return self.run([str(ROOT / self.PYTHON), "-I", "-B", str(COMFY_RUN), str(work / f"{name}.json"),
                             str(comfy), str(extra), str(self.vram_fraction)],
                            cwd=cwd, log_dir=work, name=f"a14b-{name}", guard=self.guard, cooldown_s=cooldown)

        peaks, cooldown, t0 = {}, self.guard["cooldown_s"], time.monotonic()
        if not (cond / "negative.pt").exists():
            peaks["encode"] = step("encode", self.encode_graph(prompt, cond), cooldown)
            cooldown = FOLLOW_ON_COOLDOWN_S
        prefix = f"a14b-{int(time.time())}"         # a fresh name per attempt
        peaks["high"] = step("high", self.high_graph(cond, frames, seed, prefix), cooldown)
        latents = sorted((comfy / "output").glob(f"{prefix}_*.latent"))
        if not latents:
            raise RuntimeError(f"the A14B high-noise step wrote no latent ({comfy / 'output'})")
        shutil.copyfile(latents[-1], comfy / "input" / f"{prefix}.latent")
        peaks["low"] = step("low", self.low_graph(cond, frames, seed, f"{prefix}.latent", prefix),
                            self.guard["between_s"])
        pngs = sorted((comfy / "output" / prefix).glob("frame_*.png"))
        if len(pngs) < frames:
            raise RuntimeError(f"A14B wrote {len(pngs)} frames, the shot needs {frames} ({comfy / 'output' / prefix})")
        tmp = raw.with_suffix(".tmp.mp4")
        subprocess.run(FFMPEG + ["-framerate", str(self.fps), "-i", str(comfy / "output" / prefix / "frame_%05d_.png"),
                                 "-frames:v", str(frames), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                                 str(tmp)], check=True, capture_output=True)
        tmp.replace(raw)
        measured = {"frames": frames, "native_fps": self.fps, "native_size": [self.width, self.height],
                    "wall_s": round(time.monotonic() - t0, 1), "peaks": peaks,
                    "conditioning": os.path.relpath(cond, ROOT) if cond.is_relative_to(ROOT) else str(cond)}
        info.write_text(json.dumps(measured, indent=1))
        return raw, measured
