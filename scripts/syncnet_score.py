"""Measure how well a talking head's mouth matches its audio, with LatentSync's SyncNet.

Runs in MuseTalk's venv, like `musetalk_run.py`, which calls `SyncScorer` on every clip it
makes. The weights are `models/syncnet/latentsync_syncnet.pt` (CreativeML OpenRAIL++-M,
`licenses.yaml` musetalk-syncnet); the network is MuseTalk's own `musetalk.models.syncnet`,
which is how MuseTalk itself scores sync while it trains.

SyncNet embeds 16 frames of the lower face and 0.64 s of mel spectrogram, and the two
embeddings point the same way when the mouth matches the sound. Every window of 16 frames
is compared with the audio shifted up to MAX_SHIFT frames either way:

- `confidence`: the share of windows whose best-matching audio is the audio actually under
  them, within one frame (40 ms at 25 fps). 1.0 is in sync everywhere; a still mouth or
  late audio scores near chance, which is 3 / (2 * MAX_SHIFT + 1).
- `offset_ms`: where the similarity averaged over all windows peaks; positive means the
  audio is late.

Usage, to score a video that MuseTalk did not make:
    python scripts/syncnet_score.py --src <clone> --video in.mp4 [--audio in.wav]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

WINDOW = 16                 # frames SyncNet sees at once
MEL_STEP = 52               # mel columns for 16 frames at 25 fps (80 per second, rounded up)
MAX_SHIFT = 8               # frames, so offsets of ±320 ms are tried
STRIDE = 4                  # frames between windows
NO_FACE = (0.0, 0.0, 0.0, 0.0)  # MuseTalk's box for a frame with no face found


class SyncScorer:
    def __init__(self, src: Path, device: str = "cuda") -> None:
        import torch
        from omegaconf import OmegaConf
        from musetalk.models.syncnet import SyncNet
        cfg = OmegaConf.load(src / "configs" / "training" / "syncnet.yaml")
        self.net = SyncNet(OmegaConf.to_container(cfg.model))
        ckpt = torch.load(src / "models" / "syncnet" / "latentsync_syncnet.pt", map_location="cpu")
        self.net.load_state_dict(ckpt["state_dict"])
        self.net = self.net.to(device, torch.float16).eval()
        self.device = device

    def score(self, frames: list[np.ndarray], boxes: list[tuple], wav: np.ndarray, *,
              extra_margin: int = 10, fps: float = 25.0) -> dict:
        """`frames` are BGR, `boxes` MuseTalk's (x1, y1, x2, y2) per frame, `wav` 16 kHz mono."""
        import torch
        from musetalk.data import audio
        mel = audio.melspectrogram(wav).T                       # (columns, 80)
        n = len(frames)
        # the last frame index whose 0.64 s of audio is still inside the track
        last_audio = min(n - WINDOW, int((len(mel) - MEL_STEP) * fps / 80))
        usable = [tuple(map(float, b)) != NO_FACE for b in boxes]
        starts = [s for s in range(MAX_SHIFT, min(n - WINDOW, last_audio - MAX_SHIFT) + 1, STRIDE)
                  if all(usable[s:s + WINDOW])]
        if not starts:
            return {"confidence": None, "offset_ms": None, "windows": 0,
                    "reason": f"no {WINDOW}-frame window with a face and audio in {n} frames"}

        faces = {}
        for i in sorted({i for s in starts for i in range(s, s + WINDOW)}):
            x1, y1, x2, y2 = (int(v) for v in boxes[i])
            y2 = min(y2 + extra_margin, frames[i].shape[0])
            crop = cv2.resize(frames[i][y1:y2, x1:x2], (256, 256), interpolation=cv2.INTER_LANCZOS4)
            faces[i] = (crop[128:, :, ::-1].astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)
        shifts = range(-MAX_SHIFT, MAX_SHIFT + 1)
        audio_at = sorted({s + d for s in starts for d in shifts})

        def mel_at(f: int) -> np.ndarray:
            c = int(80 * f / fps)
            return mel[c:c + MEL_STEP].T[None]                  # (1, 80, 52)

        with torch.no_grad():
            def embed(fn, batch: list[np.ndarray]) -> np.ndarray:
                out = [fn(torch.from_numpy(np.stack(batch[k:k + 8])).to(self.device, torch.float16))
                       for k in range(0, len(batch), 8)]
                return torch.cat(out).float().cpu().numpy()
            vis = embed(self.net.get_image_embed,
                        [np.concatenate([faces[i] for i in range(s, s + WINDOW)]) for s in starts])
            aud = dict(zip(audio_at, embed(self.net.get_audio_embed, [mel_at(f) for f in audio_at])))
        sims = np.array([[vis[w] @ aud[s + d] for d in shifts] for w, s in enumerate(starts)])

        best = sims.argmax(1) - MAX_SHIFT
        peak = int(sims.mean(0).argmax()) - MAX_SHIFT
        return {"confidence": round(float(np.mean(np.abs(best) <= 1)), 3),
                "offset_ms": round(peak * 1000 / fps),
                "windows": len(starts),
                "similarity_in_sync": round(float(sims[:, MAX_SHIFT].mean()), 3)}


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return frames, fps


def read_wav16k(path: Path) -> np.ndarray:
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--audio", type=Path, help="defaults to the video's own audio track")
    a = ap.parse_args()
    video = a.video.resolve()
    wav = read_wav16k((a.audio or a.video).resolve())

    sys.path.insert(0, str(Path(__file__).parent))
    from musetalk_run import prepare
    src = prepare(a.src.resolve())
    from musetalk.utils.preprocessing import get_landmark_and_bbox

    frames, fps = read_video(video)
    with tempfile.TemporaryDirectory(prefix="syncnet-") as tmp:
        paths = []
        for i, f in enumerate(frames):
            paths.append(f"{tmp}/{i:08d}.png")
            cv2.imwrite(paths[-1], f)
        boxes, _ = get_landmark_and_bbox(paths, 0)
    print(json.dumps(SyncScorer(src).score(frames, boxes, wav, fps=fps)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
