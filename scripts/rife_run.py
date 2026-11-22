"""Retime a clip to a new frame rate with RIFE 4.25 (Practical-RIFE, MIT): each output frame at
time t is the source frame there, or RIFE's intermediate between the two source frames around t.

Runs in MuseTalk's venv (it has torch and CUDA; nothing is installed for this). The model code
and weights stay where the download put them, under the gitignored `data/models/rife/`
(`train_log/IFNet_HDv3.py`, `train_log/flownet.pkl`, `model/warplayer.py`); they are imported
from there, never copied into this repository. The weights load with `weights_only=True`.

Usage:
    python scripts/rife_run.py --rife data/models/rife --video in.mp4 --fps 30 --out out.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def probe(video: Path) -> tuple[int, int, float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return s["width"], s["height"], int(num) / int(den)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rife", required=True, type=Path)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--fps", required=True, type=float)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    import numpy as np
    import torch
    import torch.nn.functional as F
    sys.path.insert(0, str(a.rife.resolve()))
    from train_log.IFNet_HDv3 import IFNet          # the 4.25 architecture, as downloaded

    w, h, src_fps = probe(a.video)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(a.video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    n_out = round(len(frames) / src_fps * a.fps)

    t0 = time.time()
    net = IFNet()
    state = torch.load(a.rife / "train_log" / "flownet.pkl", map_location="cpu", weights_only=True)
    # The file also carries the training-only teacher and caltime blocks; every inference weight
    # must be there.
    missing = net.load_state_dict({k.removeprefix("module."): v for k, v in state.items()}, strict=False).missing_keys
    if missing:
        raise SystemExit(f"flownet.pkl lacks {len(missing)} weights the 4.25 IFNet needs, e.g. {missing[:3]}")
    net = net.cuda().eval()                  # fp32: the downloaded warp builds its grid in fp32
    pad_h, pad_w = -(-h // 128) * 128, -(-w // 128) * 128      # as upstream: the flow pyramid needs it

    def tensor(i: int):
        x = torch.from_numpy(frames[i].copy()).cuda().permute(2, 0, 1)[None].float() / 255
        return F.pad(x, (0, pad_w - w, 0, pad_h - h))

    out = a.out.with_suffix(".tmp.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                            str(out)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    made = 0
    with torch.no_grad():
        for j in range(n_out):
            p = j * src_fps / a.fps
            i, frac = int(p), p - int(p)
            if frac < 1e-3 or i + 1 >= len(frames):
                img = frames[min(i, len(frames) - 1)]
            else:
                x = torch.cat((tensor(i), tensor(i + 1)), 1)
                merged = net(x, frac, [16, 8, 4, 2, 1])[2][-1]
                img = (merged[0, :, :h, :w].clamp(0, 1) * 255).round().byte().permute(1, 2, 0).cpu().numpy()
                made += 1
            enc.stdin.write(np.ascontiguousarray(img).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit(f"ffmpeg failed writing {out}: {enc.stderr.read().decode()[-500:]}")
    out.replace(a.out)
    print(json.dumps({"frames_in": len(frames), "frames_out": n_out, "interpolated": made, "src_fps": src_fps,
                      "fps": a.fps, "seconds": round(time.time() - t0, 1),
                      "peak_vram_mib_torch": round(torch.cuda.max_memory_allocated() / 2**20)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
