---
id: 20261121-musetalk-without-mmcv-or-2d92ae
type: decision
subject: MuseTalk without mmcv or face parser
created: 2026-11-21
source: SESSION-SNAPSHOT 2026-11-21
---
MuseTalk runs in its own venv (data/models/musetalk/.venv) through scripts/musetalk_run.py, which stubs mmpose with the Apache-2.0 DWPose ONNX on the CPU (mmcv has no torch 2.11 cu128 wheels, and onnxruntime-gpu 1.32 needs CUDA 13) and replaces the forbidden CelebAMask-HQ face-parse-bisenet with a jaw ellipse.
