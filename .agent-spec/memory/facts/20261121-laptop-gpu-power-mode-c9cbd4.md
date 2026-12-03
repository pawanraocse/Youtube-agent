---
id: 20261121-laptop-gpu-power-mode-c9cbd4
type: gotcha
subject: laptop GPU power mode
created: 2026-11-21
source: nvidia-smi -q and S2V re-time 2026-11-21
---
The RTX 5070 Laptop power limit follows OMEN Gaming Hub: 48.5-52 W in the default mode, 80 W in Performance (max 90 W). Set Performance before long renders, but it barely helps Wan2.2-S2V-14B Q4_K_M, which is compute-bound: 20 steps at 832x480x77 took 41 min at 80 W (about 112 s/step) versus 35+ min before.
