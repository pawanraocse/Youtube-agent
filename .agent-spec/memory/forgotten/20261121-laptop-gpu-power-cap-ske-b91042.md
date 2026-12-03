---
id: 20261121-laptop-gpu-power-cap-ske-b91042
type: gotcha
subject: laptop GPU power cap skews render timings
created: 2026-11-21
source: nvidia-smi -q, EchoMimicV3 spike 2026-11-21
---
During the 2026-11-21 EchoMimicV3 spike the RTX 5070 Laptop ran at a 48.5 W power limit (max 90 W), P4 state, ~277 MHz, so every bake-off timing that day (S2V >35 min, EchoMimicV3 50 min) was taken at about half power. Check 'nvidia-smi -q -d POWER' and put the laptop on AC in performance mode before timing a render.
