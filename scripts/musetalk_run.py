"""Run MuseTalk 1.5 on one presenter shot, without the weights `licenses.yaml` forbids.

`data/models/musetalk/command.json` points `MuseTalkLipSync` here. This script runs in
MuseTalk's own venv (`data/models/musetalk/.venv`, torch cu128), never in the studio's, and
imports MuseTalk from its clone (`--src`). Two parts of MuseTalk are replaced before it loads:

- **mmpose → DWPose ONNX.** MuseTalk asks mmpose for the 68 face landmarks of DWPose, and
  mmcv has no wheels for torch 2.11 on a Blackwell card. The same DWPose model ships as an
  ONNX export (`dw-ll_ucoco_384.onnx`, Apache-2.0), run here with onnxruntime.
- **face-parse-bisenet → a jaw ellipse.** The parser's weights are trained on CelebAMask-HQ,
  whose terms forbid commercial use (`licenses.yaml` forbidden list). MuseTalk only uses it to
  decide which pixels of the lower face to paste back, so a soft ellipse over the jaw does the
  same job with no model at all. Its resnet18 backbone is not loaded either.

Usage: python scripts/musetalk_run.py --src <clone> --video in.mp4 --audio in.wav --out out.mp4
Writes `<out>.json` beside the video with the peak VRAM, the wall time and the SyncNet
score of the finished clip (`syncnet_score.py`): `confidence` and `offset_ms`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

import cv2
import numpy as np


# MuseTalk 1.5's mouth runs ahead of its audio. SyncNet put the lead at 3 frames (120 ms) on
# a 5 s host-01 clip on 2026-11-21: delayed 0/1/2/3/4 frames it scored 0.0/0.5/0.96/1.0/0.54.
# The video is delayed by this much, and the score is taken after, so a clip whose lead
# differs still fails the floor at LOCK 3.
LEAD_FRAMES = 3


class DWPoseOnnx:
    """DWPose-l (RTMPose, 133 whole-body keypoints) on the whole frame, as mmpose's
    `inference_topdown` does when it is given no person box."""

    W, H = 288, 384
    PADDING = 1.25
    MEAN = np.array([123.675, 116.28, 103.53], np.float32)
    STD = np.array([58.395, 57.12, 57.375], np.float32)
    SIMCC_SPLIT = 2.0

    def __init__(self, onnx: Path) -> None:
        import onnxruntime as ort
        # CPU on purpose: onnxruntime-gpu 1.32 needs CUDA 13, the venv's torch ships CUDA 12.8,
        # and one landmark pass per frame is cheap next to the UNet.
        self.sess = ort.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
        self.input = self.sess.get_inputs()[0].name

    def __call__(self, bgr: np.ndarray) -> np.ndarray:
        h, w = bgr.shape[:2]
        bw, bh = w * self.PADDING, h * self.PADDING
        if bw / bh > self.W / self.H:
            bh = bw * self.H / self.W
        else:
            bw = bh * self.W / self.H
        scale = self.W / bw
        tx, ty = self.W / 2 - w / 2 * scale, self.H / 2 - h / 2 * scale
        warp = np.array([[scale, 0, tx], [0, scale, ty]], np.float32)
        crop = cv2.warpAffine(bgr, warp, (self.W, self.H), flags=cv2.INTER_LINEAR)
        x = ((crop[:, :, ::-1].astype(np.float32) - self.MEAN) / self.STD).transpose(2, 0, 1)[None]
        simcc_x, simcc_y = self.sess.run(None, {self.input: np.ascontiguousarray(x)})
        kx = simcc_x[0].argmax(-1) / self.SIMCC_SPLIT
        ky = simcc_y[0].argmax(-1) / self.SIMCC_SPLIT
        return np.stack([(kx - tx) / scale, (ky - ty) / scale], -1)      # (133, 2) in frame pixels


class JawMask:
    """Stands in for MuseTalk's `FaceParsing`. MuseTalk hands it the face box enlarged by
    1.5 and keeps only the box's lower half of what it returns, then feathers the edge, so a
    filled circle of the box's size, centred, is the jaw and mouth region."""

    def __init__(self, *_, **__) -> None:
        pass

    def __call__(self, image, size=(512, 512), mode="jaw"):
        from PIL import Image
        side = image.size[0]
        mask = np.zeros((image.size[1], side), np.uint8)
        cv2.circle(mask, (side // 2, image.size[1] // 2), int(side / 3 * 0.95), 255, -1)
        return Image.fromarray(mask)


def _stub_mmpose(pose: DWPoseOnnx) -> None:
    apis = types.ModuleType("mmpose.apis")
    apis.init_model = lambda *a, **k: pose
    apis.inference_topdown = lambda model, img: [types.SimpleNamespace(
        pred_instances=types.SimpleNamespace(keypoints=model(img)[None]))]
    structures = types.ModuleType("mmpose.structures")
    structures.merge_data_samples = lambda results: results[0]
    root = types.ModuleType("mmpose")
    root.apis, root.structures = apis, structures
    sys.modules.update({"mmpose": root, "mmpose.apis": apis, "mmpose.structures": structures})


def prepare(src: Path, vram_fraction: float = 0.9) -> Path:
    """Cap VRAM and make MuseTalk's clone importable with the two replacements in place."""
    import torch
    # WDDM spills silently to system RAM instead of failing; a cap makes it fail loudly.
    torch.cuda.set_per_process_memory_fraction(vram_fraction)
    torch.cuda.reset_peak_memory_stats()
    os.chdir(src)                                   # MuseTalk resolves ./models/... from here
    sys.path[:0] = [str(src), str(src / "musetalk" / "utils")]
    _stub_mmpose(DWPoseOnnx(src / "models" / "dwpose" / "dw-ll_ucoco_384.onnx"))
    sfd = src / "musetalk/utils/face_detection/detection/sfd/s3fd.pth"
    if not sfd.exists():                            # MuseTalk downloads it otherwise
        sfd.symlink_to(src / "models" / "s3fd" / "s3fd-619a316812.pth")
    import musetalk.utils.face_parsing as parsing
    parsing.FaceParsing = JawMask
    return src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--audio", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--vram-fraction", type=float, default=0.9)
    a = ap.parse_args()
    src, video, audio, out = a.src.resolve(), a.video.resolve(), a.audio.resolve(), a.out.resolve()

    import torch
    prepare(src, a.vram_fraction)
    import scripts.inference as mt
    mt.FaceParsing = JawMask
    boxes: list = []                                # MuseTalk's face boxes, kept for scoring

    def record(*args, **kwargs):
        coords, frames = detect(*args, **kwargs)
        boxes[:] = coords
        return coords, frames
    detect, mt.get_landmark_and_bbox = mt.get_landmark_and_bbox, record

    work = Path(tempfile.mkdtemp(prefix="musetalk-"))
    try:
        cfg = work / "task.yaml"
        cfg.write_text(json.dumps({"task_0": {"video_path": str(video), "audio_path": str(audio),
                                              "result_name": "out.mp4"}}))
        args = argparse.Namespace(
            ffmpeg_path="", gpu_id=0, vae_type="sd-vae", unet_config="./models/musetalkV15/musetalk.json",
            unet_model_path="./models/musetalkV15/unet.pth", whisper_dir="./models/whisper",
            inference_config=str(cfg), bbox_shift=0, result_dir=str(work / "results"), extra_margin=10,
            fps=25, audio_padding_length_left=2, audio_padding_length_right=2, batch_size=8,
            output_vid_name=None, use_saved_coord=False, saved_coord=False, use_float16=True,
            parsing_mode="jaw", left_cheek_width=90, right_cheek_width=90, version="v15")
        start = time.time()
        mt.main(args)
        produced = work / "results" / "v15" / "out.mp4"
        if not produced.exists():                   # MuseTalk prints its errors and exits 0
            raise SystemExit(f"MuseTalk wrote no video for {video.name}; see its output above")
        report = {"wall_seconds": round(time.time() - start, 1),
                  "peak_vram_mib_torch": round(torch.cuda.max_memory_allocated() / 2**20),
                  "lead_frames_corrected": LEAD_FRAMES}

        import gc
        import subprocess
        from syncnet_score import SyncScorer, read_video, read_wav16k
        n = len(read_video(produced)[0])
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(produced), "-vf",
                        f"tpad=start={LEAD_FRAMES}:start_mode=clone,trim=end_frame={n}",
                        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)],
                       check=True)
        gc.collect()                                # MuseTalk's models go out of scope with main()
        torch.cuda.empty_cache()
        frames, fps = read_video(out)
        cycle = boxes + boxes[::-1]                 # MuseTalk plays the input forwards then back
        shifted = [cycle[max(i - LEAD_FRAMES, 0) % len(cycle)] for i in range(len(frames))]
        report |= SyncScorer(src).score(frames, shifted, read_wav16k(audio),
                                        extra_margin=args.extra_margin, fps=fps)
        report["wall_seconds_with_score"] = round(time.time() - start, 1)
        out.with_suffix(".json").write_text(json.dumps(report, indent=2))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
