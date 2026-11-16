"""2.5D parallax over a still: the default story picture (REQ-024).

A camera move over a flat image reads as a slideshow; the same move where near
things travel further than far things reads as a shot. Depth comes from
Depth-Anything-V2-Small (Apache-2.0 — the Large checkpoint is CC-BY-NC and is in
`licenses.yaml`'s forbidden list), run once per still on the CPU so it never
competes with FLUX or Wan for the card, and cached beside the still.

Each output frame is a backward warp: for every output pixel, the source pixel
is found by undoing a zoom and a shift that both grow with that pixel's nearness.
The frame is over-scanned so no edge is ever revealed. Frames are streamed to
FFmpeg, never held together in memory.
"""

from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path

from studio.core.config import ROOT
from studio.providers.kenburns import FPS, camera_of

DEPTH_REPO = "depth-anything/Depth-Anything-V2-Small-hf"
OVERSCAN = 1.10        # 4.5% margin a side: the largest near-plane shift stays inside it
_LOCK = threading.Lock()
_MODEL: dict[str, object] = {}

# (pan x, pan y, dolly) at full progress, as fractions of the frame. Pan and dolly
# are scaled by each pixel's nearness, which is the whole effect.
MOVES = {
    "push_in":   (0.0, 0.0, 0.09),
    "pull_out":  (0.0, 0.0, -0.09),
    "pan_left":  (0.035, 0.0, 0.02),
    "pan_right": (-0.035, 0.0, 0.02),
    "tilt_up":   (0.0, 0.03, 0.02),
    "tilt_down": (0.0, -0.03, 0.02),
    "drift":     (-0.018, 0.008, 0.035),
}


def depth_map(still: Path):
    """Nearness in [0, 1] (1 = nearest), smoothed so object edges do not tear.
    Cached as `<still>.depth.png`; a still is content-addressed, so is its depth."""
    import numpy as np
    from PIL import Image, ImageFilter
    cached = still.with_suffix(".depth.png")
    if not cached.exists():
        with _LOCK:
            # Checked again under the lock: split shots share a still and arrive
            # together from B6's pool; the first computes, the rest read its file.
            if not cached.exists():
                if "depth" not in _MODEL:
                    os.environ.setdefault("HF_HOME", str(ROOT / "data" / "models" / "hf"))
                    from transformers import pipeline
                    _MODEL["depth"] = pipeline("depth-estimation", model=DEPTH_REPO, device="cpu")
                raw = _MODEL["depth"](Image.open(still).convert("RGB"))["predicted_depth"]
                d = raw.squeeze().float().numpy()
                lo, hi = np.percentile(d, 2), np.percentile(d, 98)
                d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
                img = Image.fromarray((d * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(6))
                tmp = cached.with_suffix(".tmp.png")
                img.save(tmp)
                tmp.replace(cached)
    return np.asarray(Image.open(cached), dtype=np.float32) / 255.0


class Parallax:
    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.width, self.height = width, height

    def animate(self, still: Path, out: Path, *, duration_ms: int, motion: str) -> Path:
        import numpy as np
        from PIL import Image
        out.parent.mkdir(parents=True, exist_ok=True)
        w, h = self.width, self.height
        src = np.asarray(Image.open(still).convert("RGB").resize((w, h), Image.LANCZOS), dtype=np.float32)
        near = np.asarray(Image.fromarray((depth_map(still) * 255).astype("uint8")).resize((w, h), Image.BILINEAR),
                          dtype=np.float32) / 255.0
        px, py, dz = MOVES[camera_of(motion)]
        frames = max(2, round(duration_ms / 1000 * FPS))
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = (w - 1) / 2, (h - 1) / 2
        tmp = out.with_suffix(".tmp.mp4")
        enc = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "18", "-pix_fmt", "yuv420p", str(tmp)],
            stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for f in range(frames):
                p = (1 - np.cos(np.pi * f / (frames - 1))) / 2        # eased progress, 0 → 1
                scale = OVERSCAN * (1 + dz * p * (0.35 + 0.65 * near))
                sx = cx + (xs - cx) / scale - px * p * near * w
                sy = cy + (ys - cy) / scale - py * p * near * h
                enc.stdin.write(_bilinear(src, sx, sy).tobytes())
            enc.stdin.close()
            err = enc.stderr.read()
            if enc.wait() != 0:
                raise RuntimeError(f"parallax encode failed for {still.name}: {err.decode(errors='replace')[:400]}")
        except BrokenPipeError as exc:
            # FFmpeg died first: its own message is the useful one.
            enc.wait()
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"parallax encode failed for {still.name}: "
                               f"{enc.stderr.read().decode(errors='replace')[:400]}") from exc
        except BaseException:
            enc.kill()
            enc.wait()
            tmp.unlink(missing_ok=True)
            raise
        tmp.replace(out)
        return out


def _bilinear(img, x, y):
    """Sample `img` (h, w, 3) at float coordinates, clamped to the frame."""
    import numpy as np
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    top = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    bot = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return (top * (1 - fy) + bot * fy).astype(np.uint8)
