"""The largest face in a picture or in a clip's first frame, as fractions of the frame, for the presenter
post chain's framing (studio/render/presenter_post.camera_plan; docs/archive/video-quality/10-LIVELY.md).

YuNet (OpenCV's face detector, data/models/face-id/, the same model the scorer uses), on the CPU. Runs
in the scorer's venv, which has OpenCV; the studio's own venv does not.

    python scripts/face_box.py --model data/models/face-id/face_detection_yunet_2023mar.onnx --image clip.mp4

Prints one JSON line: {"size": [w, h], "box": [x, y, w, h] or null, "score": s or null}.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def largest(faces) -> tuple[list[float], float] | None:
    """(x, y, w, h) and score of the largest detection in YuNet's rows (x, y, w, h, 10 landmarks, score)."""
    if faces is None or len(faces) == 0:
        return None
    row = max(faces, key=lambda f: float(f[2]) * float(f[3]))
    return [float(v) for v in row[:4]], float(row[-1])


def main() -> int:
    import cv2
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--image", required=True, type=Path, help="a picture, or a clip (its first frame is used)")
    a = ap.parse_args()
    img = cv2.imread(str(a.image))
    if img is None:
        cap = cv2.VideoCapture(str(a.image))
        ok, img = cap.read()
        cap.release()
        if not ok:
            sys.exit(f"cannot read a frame from {a.image}")
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(str(a.model), "", (w, h), 0.6)
    found = largest(det.detect(img)[1])
    box = [round(v, 4) for v in (found[0][0] / w, found[0][1] / h, found[0][2] / w, found[0][3] / h)] if found else None
    print(json.dumps({"size": [w, h], "box": box, "score": round(found[1], 3) if found else None}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
