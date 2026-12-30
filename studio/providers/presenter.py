"""Presenter shots rendered by a talking-head model (video-quality Task 6).

The storyboard's framing picks the model, by the channel's `renderers/<name>.yaml`: a close-up
goes to LongCat-Video-Avatar 1.6 (face acting, lip-sync and identity), anything wider to
Wan2.2-S2V-14B (hand gestures). Both were chosen by measurement (docs/archive/video-quality/
05-SELECTION.md); 06-PIPELINE.md describes this module.

Each model runs in its own venv and ComfyUI checkout under the gitignored `data/models/`, as a
subprocess under `scripts/run_capped.sh` (memory cap, MemAvailable watchdog, nvidia-smi log,
idle cooldown first), one at a time. The umT5 text encoder runs in its own process first and
its conditioning is cached by prompt, so it is never resident beside the video model. Raw
frames are finished by `render/presenter_post.py`, then scored for lip-sync.

A renderer that is not installed raises `RendererUnavailable` naming what is missing. The shot
falls back to the original Ken Burns + MuseTalk path only when the config says so, and its
record says that it did. A renderer that fails while running is an error, never a fallback.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from studio.core.cas import hash_inputs
from studio.core.config import FFMPEG, ROOT, PresenterRender
from studio.render.presenter_post import camera_plan, finish, native_frames

GUARD = ROOT / "scripts" / "run_capped.sh"
COMFY_RUN = ROOT / "scripts" / "comfy_run.py"
COMFY_NODES = ROOT / "scripts" / "comfy_nodes"
CACHE = ROOT / "data" / "cache" / "presenter"
#: Idle seconds before a step that follows a short one in the same shot (the text encode).
FOLLOW_ON_COOLDOWN_S = 10
#: MuseTalk's 3-frame lead correction was measured on 25 fps input (commit 5ed9469).
MUSETALK_FPS = 25


class RendererUnavailable(RuntimeError):
    """A renderer's venv, ComfyUI checkout, pinned commit or a weight file is missing."""


def shot_seed(salt: str, episode_id: str, start_ms: int, end_ms: int, take: int = 0) -> int:
    """The same shot gets the same seed on every run; another shot gets another. `take` k > 0 is the
    same shot rendered again with another seed (best-of-N, scripts/presenter_takes.py picks); take 0 is
    the original seed, so every existing clip keeps its seed and cache key."""
    if take < 0:
        raise ValueError(f"take must be >= 0, got {take}")
    digest = hashlib.sha256((f"{salt}:{episode_id}:{start_ms}:{end_ms}"
                             + (f":take{take}" if take else "")).encode()).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def start_still(cfg, framing: str, reference: Path | None) -> Path | None:
    """The config's own start still for this framing (`stills:` in renderers/<name>.yaml), a file
    beside the host's reference portrait; None when the config names none, so the storyboard's still is used."""
    name = (getattr(cfg, "stills", None) or {}).get(framing)
    if name is None:
        return None
    if reference is None:
        raise RuntimeError(f"{cfg.name} names a {framing} start still, but the shot has no host portrait to find it by")
    still = reference.parent / name
    if not still.exists():
        raise RuntimeError(f"{cfg.name}: the {framing} start still {still} is missing")
    return still


def longcat_segments(frames: int, segment: int, overlap: int) -> int:
    """Segments LongCat needs: one of `segment` frames, then continuations adding segment - overlap."""
    return 1 if frames <= segment else 1 + -(-(frames - segment) // (segment - overlap))


def s2v_length(frames: int) -> int:
    """The Wan VAE takes 4k+1 frames."""
    return ((max(frames, 2) - 2) // 4 + 1) * 4 + 1


def encode_graph(r: dict, prompt: str, cond: Path) -> dict:
    """umT5 alone: encode the prompt and the negative, save both."""
    return {"1": {"class_type": "CLIPLoader", "inputs": {"clip_name": r["text_encoder"], "type": "wan",
                                                         "device": "default"}},
            "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": prompt}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": r["negative"]}},
            "4": {"class_type": "SaveConditioningFile", "inputs": {"conditioning": ["2", 0],
                                                                   "path": str(cond / "positive.pt")}},
            "5": {"class_type": "SaveConditioningFile", "inputs": {"conditioning": ["3", 0],
                                                                   "path": str(cond / "negative.pt")}}}


def longcat_graph(r: dict, *, image: str, audio: str, frames: int, seed: int, cond: Path, prefix: str) -> dict:
    """The Task 5 L1b graph (05-SELECTION §7): DMD-LoRA steps then OPSD-LoRA steps per segment,
    each continuation conditioned on the previous segment's frames, seeds seed, seed+1, ..."""
    if float(r["shift"]) != 7.0:
        raise ValueError("LongCat's graph uses the model's own shift of 7.0; patching it is untested")
    wf: dict[str, dict] = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": r["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": r["lora_dmd"],
                                                              "strength_model": 1.0}},
        "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": r["lora_opsd"],
                                                              "strength_model": 1.0}},
        "5": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "positive.pt")}},
        "6": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "negative.pt")}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": r["vae"]}},
        "8": {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": r["audio_encoder"]}},
        "9": {"class_type": "LoadAudio", "inputs": {"audio": audio}},
        "10": {"class_type": "LoadImage", "inputs": {"image": image}},
        "11": {"class_type": "AudioEncoderEncode", "inputs": {"audio_encoder": ["8", 0], "audio": ["9", 0]}},
        # "off": the PR's lossless option, condition-frame inputs recomputed rather than held in RAM.
        "15": {"class_type": "LongCatCache", "inputs": {"model": ["2", 0], "device": "off", "dtype": "default"}},
        "16": {"class_type": "LongCatCache", "inputs": {"model": ["3", 0], "device": "off", "dtype": "default"}},
        "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": r["sampler"]}},
        "13": {"class_type": "BasicScheduler", "inputs": {"model": ["2", 0], "scheduler": r["scheduler"],
                                                          "steps": r["steps"], "denoise": 1.0}},
        "14": {"class_type": "SplitSigmas", "inputs": {"sigmas": ["13", 0], "step": r["split_step"]}},
    }
    seg, overlap = r["segment_frames"], r["overlap_frames"]
    segments = longcat_segments(frames, seg, overlap)
    if segments > 2:
        raise ValueError(f"{frames} frames need {segments} LongCat segments; only two (up to "
                         f"{(2 * seg - overlap) / r['fps']:.2f} s) were measured. Split the shot.")
    decodes: list[str] = []
    for i in range(segments):
        cond_id, s1, s2, dec = (str(20 + 10 * i + k) for k in range(4))
        inputs = {"positive": ["5", 0], "negative": ["6", 0], "vae": ["7", 0], "width": r["width"],
                  "height": r["height"], "length": seg, "audio_encoder_output_1": ["11", 0],
                  "mode": "single_speaker", "start_image": ["10", 0], "video_frame_offset": i * (seg - overlap),
                  "overlap_frames": overlap, "ref_frame_index": r["ref_frame_index"], "ref_mask_frame_range": 0,
                  "audio_strength": r["audio_cfg"]}
        if decodes:
            inputs["previous_frames"] = [decodes[-1], 0]
        wf[cond_id] = {"class_type": "LongCatAvatarToVideo", "inputs": inputs}
        common = {"noise_seed": seed + i, "cfg": r["cfg"], "positive": [cond_id, 0], "negative": [cond_id, 1],
                  "sampler": ["12", 0]}
        wf[s1] = {"class_type": "SamplerCustom", "inputs": {**common, "model": ["15", 0], "add_noise": True,
                                                            "sigmas": ["14", 0], "latent_image": [cond_id, 2]}}
        wf[s2] = {"class_type": "SamplerCustom", "inputs": {**common, "model": ["16", 0], "add_noise": False,
                                                            "sigmas": ["14", 1], "latent_image": [s1, 0]}}
        wf[dec] = {"class_type": "VAEDecode", "inputs": {"samples": [s2, 0], "vae": ["7", 0]}}
        decodes.append(dec)
    images = [decodes[0], 0]
    if segments == 2:
        # The continuation re-decodes the overlap; its 4th output is where its new frames start.
        wf["40"] = {"class_type": "ImageFromBatch", "inputs": {"image": [decodes[1], 0], "batch_index": ["30", 3],
                                                               "length": 4096}}
        wf["41"] = {"class_type": "ImageBatch", "inputs": {"image1": [decodes[0], 0], "image2": ["40", 0]}}
        images = ["41", 0]
    wf["42"] = {"class_type": "SaveImage", "inputs": {"images": images, "filename_prefix": f"{prefix}/frame"}}
    return wf


def s2v_graph(r: dict, *, image: str, audio: str, frames: int, seed: int, cond: Path, prefix: str) -> dict:
    """The E2 graph (data/models/comfyui/spike/s2v-workflow.json) with the text encode taken out."""
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": r["unet"]}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": r["vae"]}},
        "4": {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": r["audio_encoder"]}},
        "5": {"class_type": "LoadAudio", "inputs": {"audio": audio}},
        "6": {"class_type": "AudioEncoderEncode", "inputs": {"audio_encoder": ["4", 0], "audio": ["5", 0]}},
        "7": {"class_type": "LoadImage", "inputs": {"image": image}},
        "8": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "positive.pt")}},
        "9": {"class_type": "LoadConditioningFile", "inputs": {"path": str(cond / "negative.pt")}},
        "10": {"class_type": "WanSoundImageToVideo", "inputs": {
            "positive": ["8", 0], "negative": ["9", 0], "vae": ["3", 0], "width": r["width"], "height": r["height"],
            "length": s2v_length(frames), "batch_size": 1, "audio_encoder_output": ["6", 0], "ref_image": ["7", 0]}},
        "11": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": r["shift"]}},
        "12": {"class_type": "KSampler", "inputs": {
            "model": ["11", 0], "seed": seed, "steps": r["steps"], "cfg": r["cfg"], "sampler_name": r["sampler"],
            "scheduler": r["scheduler"], "positive": ["10", 0], "negative": ["10", 1], "latent_image": ["10", 2],
            "denoise": 1.0}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}},
        "14": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": f"{prefix}/frame"}},
    }


GRAPHS = {"longcat": longcat_graph, "s2v": s2v_graph}


def _peaks(path: Path) -> dict:
    """run_capped.sh's one-line `key=value` summary."""
    if not path.exists():
        return {}
    pairs = (kv.split("=", 1) for kv in path.read_text().split())
    return {k: (float(v) if v.replace(".", "", 1).lstrip("-").isdigit() else v) for k, v in pairs}


def guarded(argv: list[str], *, cwd: Path, log_dir: Path, name: str, guard: dict, cooldown_s: int) -> dict:
    """Run one heavy subprocess under the guard; return its measured peaks. A non-zero exit,
    or a kill by the watchdog, raises with the log's tail."""
    env = {**os.environ, "COOLDOWN": str(cooldown_s), "KILL_MIB": str(guard["kill_below_mib"]),
           "MEM_MAX": str(guard["memory_max"]), "SWAP_MAX": str(guard["swap_max"]), "UNIT_PREFIX": "studio",
           # Optional: end the cooldown once the card is this cool, the cooldown still the cap
           # (scripts/gpu_cooldown.sh). A guard without it sleeps the whole cooldown, as before.
           **({"COOL_TO_C": str(guard["cool_to_c"]), "COOLDOWN_MIN": str(guard.get("cooldown_min_s", 30))}
              if guard.get("cool_to_c") is not None else {})}
    log_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["bash", str(GUARD), str(log_dir), name, *argv], cwd=cwd, env=env,
                       check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        log = log_dir / f"{name}.log"
        tail = log.read_text(errors="replace")[-1500:] if log.exists() else exc.stderr[-1500:]
        raise RuntimeError(f"{name} failed under the guard ({_peaks(log_dir / f'{name}.peaks.txt')}); "
                           f"log {log}:\n{tail}") from exc
    return _peaks(log_dir / f"{name}.peaks.txt")


class ComfyRenderer:
    """One talking-head model in its own ComfyUI checkout and venv."""

    def __init__(self, name: str, r: dict, guard: dict, run=guarded) -> None:
        self.name, self.r, self.guard, self.run = name, r, guard, run

    def missing(self) -> list[str]:
        gone = [p for p in (self.r["python"], self.r["comfyui"], *self.r["weights"]) if not (ROOT / p).exists()]
        checkout = ROOT / self.r["comfyui"]
        if not gone and self.r.get("commit"):
            head = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True)
            if head.stdout.strip() != self.r["commit"]:
                gone.append(f"{self.r['comfyui']} at commit {self.r['commit']} (found {head.stdout.strip() or 'none'})")
        return gone

    def render(self, still: Path, audio: Path, work: Path, *, frames: int, seed: int, prompt: str
               ) -> tuple[Path, dict]:
        """(the raw clip at the model's own rate, what was measured). Resumes from a raw clip
        a previous attempt left in `work`."""
        raw, info = work / "frames.mp4", work / "render.json"
        if raw.exists() and info.exists():
            return raw, json.loads(info.read_text())
        gone = self.missing()
        if gone:
            raise RendererUnavailable(f"presenter renderer {self.name!r} is not installed: missing "
                                      + "; ".join(gone) + " (docs/archive/video-quality/06-PIPELINE.md, Reproduce)")
        r, comfy = self.r, work / "comfy"
        for d in ("input", "output", "temp", "user"):        # ComfyUI refuses a missing one
            (comfy / d).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(still, comfy / "input" / "still.png")
        shutil.copyfile(audio, comfy / "input" / "line.wav")
        extra = work / "nodes.yaml"
        extra.write_text(json.dumps({"studio": {"custom_nodes": str(COMFY_NODES)}}))  # JSON is YAML
        py, cwd = [str(ROOT / r["python"]), "-I", "-B", str(COMFY_RUN)], ROOT / r["comfyui"]
        cond = CACHE / "cond" / hash_inputs(self.name, r["text_encoder"], prompt, r["negative"])[:16]
        peaks, cooldown = {}, self.guard["cooldown_s"]
        t0 = time.monotonic()
        if not (cond / "negative.pt").exists():
            (work / "encode.json").write_text(json.dumps(encode_graph(r, prompt, cond), indent=1))
            peaks["encode"] = self.run([*py, str(work / "encode.json"), str(comfy), str(extra)], cwd=cwd,
                                       log_dir=work, name=f"{self.name}-encode", guard=self.guard,
                                       cooldown_s=cooldown)
            cooldown = FOLLOW_ON_COOLDOWN_S
        prefix = f"{self.name}-{int(time.time())}"          # a fresh folder per attempt
        graph = GRAPHS[r["kind"]](r, image="still.png", audio="line.wav", frames=frames, seed=seed,
                                  cond=cond, prefix=prefix)
        (work / "render.workflow.json").write_text(json.dumps(graph, indent=1))
        peaks["render"] = self.run([*py, str(work / "render.workflow.json"), str(comfy), str(extra)], cwd=cwd,
                                   log_dir=work, name=f"{self.name}-render", guard=self.guard, cooldown_s=cooldown)
        pngs = sorted((comfy / "output" / prefix).glob("frame_*.png"))
        if len(pngs) < frames:
            raise RuntimeError(f"{self.name} wrote {len(pngs)} frames, the shot needs {frames} "
                               f"({comfy / 'output' / prefix})")
        tmp = raw.with_suffix(".tmp.mp4")
        subprocess.run(FFMPEG + ["-framerate", str(r["fps"]), "-i", str(comfy / "output" / prefix / "frame_%05d_.png"),
                                 "-frames:v", str(len(pngs)), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                                 str(tmp)], check=True, capture_output=True)
        tmp.replace(raw)
        measured = {"frames_generated": len(pngs), "native_fps": r["fps"], "native_size": [r["width"], r["height"]],
                    "wall_s": round(time.monotonic() - t0, 1), "peaks": peaks,
                    "conditioning": os.path.relpath(cond, ROOT)}
        info.write_text(json.dumps(measured, indent=1))
        return raw, measured


class Scorer:
    """SyncNet lip-sync and the picture metrics of one finished clip (scripts/video_quality_score.py).

    With `short_side`, the clip is scored from a lanczos copy at that short side. The scorer's
    face crops are in pixels (a fixed 10 px margin, a nearest-like resize to 256), so the same
    picture upscaled to 1080 measured SyncNet 0.652 against 0.870 at 480 and face sharpness 26
    against 115 (06-PIPELINE.md §4.4); its floors were calibrated on clips at about 480."""

    def __init__(self, cfg: dict, guard: dict, run=guarded) -> None:
        self.cfg, self.guard, self.run = cfg, guard, run

    def __call__(self, clip: Path, audio: Path, reference: Path | None, work: Path) -> dict:
        out = work / "score.json"
        if out.exists():
            return json.loads(out.read_text())
        for p in (self.cfg["python"], self.cfg["src"], self.cfg["script"]):
            if not (ROOT / p).exists():
                raise RuntimeError(f"the presenter scorer needs {p}, which is missing")
        video = clip
        if self.cfg.get("short_side"):
            video = work / "scored.mp4"
            subprocess.run(FFMPEG + ["-i", str(clip), "-vf", f"scale=-2:{self.cfg['short_side']}:flags=lanczos",
                                     "-c:v", "libx264", "-crf", "10", "-an", str(video)], check=True, capture_output=True)
        argv = [str(ROOT / self.cfg["python"]), str(ROOT / self.cfg["script"]), "--src", str(ROOT / self.cfg["src"]),
                "--video", str(video), "--audio", str(audio), "--out", str(out)]
        if reference is not None:
            argv += ["--ref-image", str(reference)]
        self.run(argv, cwd=ROOT, log_dir=work, name="score", guard=self.guard, cooldown_s=self.cfg["cooldown_s"])
        return json.loads(out.read_text())


class Retimer:
    """RIFE 4.25 frame-rate conversion (scripts/rife_run.py) under the guard, for the post chain."""

    def __init__(self, cfg: dict, guard: dict, run=guarded) -> None:
        self.cfg, self.guard, self.run = cfg, guard, run

    def __call__(self, src: Path, dst: Path, fps: float) -> dict:
        for p in (self.cfg["python"], self.cfg["root"], f"{self.cfg['root']}/train_log/flownet.pkl"):
            if not (ROOT / p).exists():
                raise RuntimeError(f"post.interpolate is rife, but {p} is missing (06-PIPELINE.md, Reproduce)")
        peaks = self.run([str(ROOT / self.cfg["python"]), "-I", "-B", str(ROOT / self.cfg["script"]), "--rife",
                          str(ROOT / self.cfg["root"]), "--video", str(src), "--fps", str(fps), "--out", str(dst)],
                         cwd=ROOT, log_dir=dst.parent, name="rife", guard=self.guard,
                         cooldown_s=self.cfg["cooldown_s"])
        report = (dst.parent / "rife.log").read_text().strip().splitlines()[-1]
        return {**json.loads(report), "peaks": peaks}


class Upscaler:
    """A Real-ESRGAN SRVGGNetCompact model at 4x, then the lanczos fit to the master size
    (scripts/sr_run.py), under the guard. E56: on the cartoon cast it measured 6.7x lanczos's
    sharpness on a LongCat clip, 8.7x on an A14B clip, with no visible flicker added."""

    def __init__(self, cfg: dict, guard: dict, run=guarded) -> None:
        self.cfg, self.guard, self.run = cfg, guard, run
        self.licence = cfg["licence"]

    def __call__(self, src: Path, dst: Path, width: int, height: int) -> dict:
        weights = Path(self.cfg["weights"])
        for p in (self.cfg["python"], self.cfg["script"], weights, weights.parent / "srvgg_arch.py"):
            if not (ROOT / p).exists():
                raise RuntimeError(f"the {self.licence} upscale needs {p}, which is missing")
        peaks = self.run([str(ROOT / self.cfg["python"]), "-I", "-B", str(ROOT / self.cfg["script"]),
                          "--weights", str(ROOT / weights), "--num-conv", str(self.cfg["num_conv"]),
                          "--video", str(src), "--out", str(dst), "--width", str(width), "--height", str(height),
                          "--crf", "10"],   # an intermediate: the conform encodes the clip
                         cwd=ROOT, log_dir=dst.parent, name="sr", guard=self.guard,
                         cooldown_s=self.cfg["cooldown_s"])
        report = (dst.parent / "sr.log").read_text().strip().splitlines()[-1]
        return {"with": self.licence, **json.loads(report), "peaks": peaks}


class FaceLocator:
    """The face box in a raw clip's first frame (scripts/face_box.py, YuNet on the CPU, in the scorer's
    venv, which has OpenCV), under the guard, for the post camera's framing (`post.camera`)."""

    def __init__(self, cfg: dict, guard: dict, run=guarded) -> None:
        self.cfg, self.guard, self.run = cfg, guard, run

    def __call__(self, clip: Path, work: Path) -> dict:
        for p in (self.cfg["python"], self.cfg["script"], self.cfg["model"]):
            if not (ROOT / p).exists():
                raise RuntimeError(f"post.camera needs {p} to find the face, which is missing")
        self.run([str(ROOT / self.cfg["python"]), "-I", "-B", str(ROOT / self.cfg["script"]), "--model",
                  str(ROOT / self.cfg["model"]), "--image", str(clip)], cwd=ROOT, log_dir=work, name="face",
                 guard=self.guard, cooldown_s=self.cfg.get("cooldown_s", 0))
        return json.loads((work / "face.log").read_text().strip().splitlines()[-1])


def _free_gpu() -> None:
    """Release any model this process holds on the card (pass 1's FLUX stills): the presenter
    model runs in another process and needs all of it."""
    gpu = sys.modules.get("studio.providers.gpu")
    if gpu is not None:
        with gpu._GPU:
            gpu._evict("")


class Presenter:
    """The `presenter` provider: one finished, measured master clip per presenter shot."""

    def __init__(self, cfg: PresenterRender, *, camera=None, lips=None, renderers: dict | None = None,
                 scorer=None, retime=None, locate=None, upscale=None) -> None:
        self.cfg, self.camera, self.lips = cfg, camera, lips
        self.renderers = renderers if renderers is not None else {
            n: ComfyRenderer(n, r, cfg.guard) for n, r in cfg.renderers.items()}
        self.scorer = scorer if scorer is not None else (Scorer(cfg.score, cfg.guard) if cfg.score else None)
        self.retime = retime if retime is not None else (
            Retimer(cfg.post["rife"], cfg.guard) if cfg.post.get("interpolate") == "rife" else None)
        self.locate = locate if locate is not None else (
            FaceLocator(cfg.post["camera"]["locate"], cfg.guard) if cfg.post.get("camera") else None)
        self.sharpen = upscale if upscale is not None else (
            Upscaler(cfg.post["sr"], cfg.guard) if cfg.post.get("sr") else None)
        self.VERSION = f"{cfg.name}-{cfg.sha[:12]}"

    def licences(self) -> dict[str, str]:
        """Every weight a presenter clip can be made with, for check_licences."""
        out = {f"presenter.{n}.{i}": lic for n, r in self.cfg.renderers.items()
               for i, lic in enumerate(r.get("licences", []))}
        if self.cfg.post.get("interpolate") == "rife":
            out["presenter.post.rife"] = self.cfg.post["rife"]["licence"]
        if self.cfg.post.get("sr"):
            out["presenter.post.sr"] = self.cfg.post["sr"]["licence"]
        return out

    def render(self, *, still: Path, audio: Path, out: Path, duration_ms: int, framing: str, camera: str,
               seed: int, prompt: str, reference: Path | None = None) -> dict:
        """Render, finish and measure one shot into `out`; return its record, which is also kept
        beside the shot's intermediates so a resumed B6 reuses the clip with its record."""
        work = CACHE / "work" / out.stem
        saved = work / "record.json"
        if out.exists() and saved.exists():
            return json.loads(saved.read_text())
        rec = self._render(still, audio, out, work, duration_ms=duration_ms, framing=framing, camera=camera,
                           seed=seed, prompt=prompt, reference=reference)
        tmp = saved.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, indent=1))
        tmp.replace(saved)
        return rec

    def _render(self, still: Path, audio: Path, out: Path, work: Path, *, duration_ms: int, framing: str,
                camera: str, seed: int, prompt: str, reference: Path | None) -> dict:
        name = self.cfg.renderer_for(framing)
        r = self.cfg.renderers[name]
        work.mkdir(parents=True, exist_ok=True)
        rec = {"renderer": name, "model": r["model"], "config": self.cfg.name, "config_sha256": self.cfg.sha,
               "framing": framing, "seed": seed, "duration_ms": duration_ms, "fallback": None,
               "work": os.path.relpath(work, ROOT)}
        t0 = time.monotonic()
        _free_gpu()
        try:
            raw, rec["render"] = self.renderers[name].render(still, audio, work, frames=native_frames(
                duration_ms, r["fps"]), seed=seed, prompt=r["prompt"].replace("{shot}", prompt.rstrip(". ")))
        except RendererUnavailable as exc:
            if self.cfg.fallback is None:
                raise
            rec.update(renderer="kenburns-musetalk", fallback={"from": name, "reason": str(exc)})
            rec["post"], rec["lipsync"] = self._fallback(still, audio, out, work, duration_ms, camera)
            rec["wall_s"] = round(time.monotonic() - t0, 1)
            return rec
        plan = None
        if self.cfg.post.get("camera"):
            face = self.locate(raw, work)
            plan = camera_plan(self.cfg.post["camera"], framing=framing, face=face["box"], native=tuple(face["size"]),
                               seed=seed, duration_ms=duration_ms, width=self.cfg.post["width"],
                               height=self.cfg.post["height"])
        rec["post"] = finish(raw, out, fps=r["fps"], delay_ms=r["lipsync_delay_ms"], duration_ms=duration_ms,
                             post=self.cfg.post, retime=self.retime, work=work, camera=plan, upscale=self.sharpen)
        if self.scorer:
            score = self.scorer(out, audio, reference, work)
            rec["lipsync"] = {"provider": "syncnet", **{k: score["lipsync"].get(k) for k in
                                                        ("confidence", "offset_ms")}}
            if score["lipsync"].get("reason"):      # why SyncNet gave no number, kept for LOCK 3
                rec["lipsync"]["reason"] = score["lipsync"]["reason"]
            rec["score"] = {k: score.get(k) for k in ("identity", "face_sharpness", "noise_sigma", "flicker",
                                                      "body_motion", "head_motion", "mouth_activity")}
        else:
            rec["lipsync"] = {"provider": None, "confidence": None, "offset_ms": None}
        rec["wall_s"] = round(time.monotonic() - t0, 1)
        return rec

    def _fallback(self, still: Path, audio: Path, out: Path, work: Path, duration_ms: int, camera: str
                  ) -> tuple[list[dict], dict]:
        """The original presenter shot: a Ken Burns move with a MuseTalk mouth. MuseTalk gets the
        move at 25 fps, the rate its lead correction was measured at (it keeps its input's rate),
        and its clip is conformed to the master's 30 fps and the shot's exact length."""
        if self.camera is None or self.lips is None:
            raise RuntimeError("the kenburns-musetalk fallback needs a camera and a lip-sync provider")
        base = self.camera.animate(still, work / "kenburns.mp4", duration_ms=duration_ms, motion=f"kenburns:{camera}")
        at25 = work / "kenburns25.mp4"
        subprocess.run(FFMPEG + ["-i", str(base), "-vf", f"fps={MUSETALK_FPS}", "-an", "-c:v", "libx264",
                                 "-crf", "16", "-pix_fmt", "yuv420p", str(at25)], check=True, capture_output=True)
        lips = self.lips.sync(at25, audio, work / "musetalk.mp4")
        post = {**self.cfg.post, "denoise": None, "interpolate": None, "upscale": None, "sr": None}
        return finish(work / "musetalk.mp4", out, fps=MUSETALK_FPS, delay_ms=0, duration_ms=duration_ms,
                      post=post), lips
