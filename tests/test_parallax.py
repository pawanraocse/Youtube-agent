"""2.5D parallax (REQ-024). Runs without weights: the depth map is supplied as the
cached sidecar, so only the warp and the encode are under test."""

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from studio.providers.gpu import HybridVideo
from studio.providers.parallax import Parallax


def _frames(video: Path, w: int, h: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w)


def test_near_things_travel_further_than_far_things(tmp_path):
    w, h = 320, 180
    img = np.full((h, w, 3), 40, np.uint8)
    img[:, 78:82] = 255             # a line in the near half
    img[:, 238:242] = 255           # a line in the far half
    still = tmp_path / "s.png"
    Image.fromarray(img).save(still)
    depth = np.zeros((h, w), np.uint8)
    depth[:, : w // 2] = 255        # left half nearest
    Image.fromarray(depth).save(still.with_suffix(".depth.png"))
    out = Parallax(w, h).animate(still, tmp_path / "p.mp4", duration_ms=1000, motion="kenburns:pan_left")
    f = _frames(out, w, h)
    assert len(f) == 30
    row = lambda fr, lo, hi: lo + int(np.argmax(fr[h // 2, lo:hi]))
    near = abs(row(f[-1], 0, w // 2) - row(f[0], 0, w // 2))
    far = abs(row(f[-1], w // 2, w) - row(f[0], w // 2, w))
    assert near >= 6 and near > 2 * far


def test_screens_are_never_depth_warped():
    calls = []

    class Rec:
        def __init__(self, name):
            self.name = name

        def animate(self, still, out, *, duration_ms, motion):
            calls.append(self.name)
            return out

    v = HybridVideo(Rec("parallax"), Rec("wan"), flat=Rec("flat"))
    for m in ("flat:push_in", "kenburns:pan_left", "aivideo:drift"):
        v.animate(Path("s.png"), Path("o.mp4"), duration_ms=1000, motion=m)
    assert calls == ["flat", "parallax", "wan"]
