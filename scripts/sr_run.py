"""Upscale a clip with a Real-ESRGAN SRVGGNetCompact model (BSD-3), then fit it to the master size (E56).

Each frame goes through the model at 4x on the GPU in fp16, then FFmpeg brings the 4x picture down to the
master size with the lanczos fill-and-crop the post chain used before, and encodes it with x264. Runs in
MuseTalk's venv (torch + CUDA), as scripts/rife_run.py does; the last line it prints is its report.

    python sr_run.py --weights realesr-general-x4v3.pth --num-conv 32 --video in.mp4 --out out.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def probe(video: Path) -> tuple[int, int, str]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"], s["r_frame_rate"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True, type=Path)
    ap.add_argument("--num-conv", required=True, type=int)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--batch", type=int, default=4)
    a = ap.parse_args()

    import numpy as np
    import torch

    # srvgg_arch.py registers itself with basicsr, which is not installed; only the decorator is needed.
    import types
    reg = types.SimpleNamespace(register=lambda *_a, **_k: (lambda cls: cls))
    for mod in ("basicsr", "basicsr.utils", "basicsr.utils.registry"):
        sys.modules.setdefault(mod, types.ModuleType(mod))
    sys.modules["basicsr.utils.registry"].ARCH_REGISTRY = reg
    sys.path.insert(0, str(a.weights.parent))
    from srvgg_arch import SRVGGNetCompact

    w, h, rate = probe(a.video)
    net = SRVGGNetCompact(num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=a.num_conv, upscale=4, act_type="prelu")
    state = torch.load(a.weights, map_location="cpu", weights_only=True)
    net.load_state_dict(state.get("params", state), strict=True)
    net = net.eval().half().cuda()

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(a.video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    vf = (f"scale={a.width}:{a.height}:flags=lanczos:force_original_aspect_ratio=increase,"
          f"crop={a.width}:{a.height},format=yuv420p")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w * 4}x{h * 4}",
                            "-r", rate, "-i", "-", "-vf", vf, "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf),
                            "-movflags", "+faststart", str(a.out)], stdin=subprocess.PIPE)
    n, t0, size = 0, time.time(), w * h * 3
    torch.backends.cudnn.benchmark = True
    with torch.inference_mode():
        while True:
            frames = []
            for _ in range(a.batch):
                buf = dec.stdout.read(size)
                if len(buf) < size:
                    break
                frames.append(np.frombuffer(buf, np.uint8).reshape(h, w, 3))
            if not frames:
                break
            x = torch.from_numpy(np.stack(frames)).cuda().permute(0, 3, 1, 2).half().div_(255)
            y = net(x).clamp_(0, 1).mul_(255).round_().byte().permute(0, 2, 3, 1).cpu().numpy()
            enc.stdin.write(y.tobytes())
            n += len(frames)
    enc.stdin.close()
    if enc.wait() or dec.wait():
        raise SystemExit("ffmpeg failed")
    print(json.dumps({"frames": n, "seconds": round(time.time() - t0, 1),
                      "vram_peak_mib": round(torch.cuda.max_memory_allocated() / 2**20)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
