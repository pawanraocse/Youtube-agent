---
id: 20261116-gpu-and-torch-build-1ce0fb
type: reference
subject: GPU and torch build
created: 2026-11-16
source: SESSION-SNAPSHOT 2026-11-16
---
The machine is an RTX 5070 Laptop (Blackwell, compute capability 12.0, 8151 MiB) and .venv runs torch 2.11.0+cu128; any new GPU dependency with compiled CUDA ops (mmcv and similar) must be checked for sm_120 wheels before planning around it.
