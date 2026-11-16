---
id: 20261116-wsl-gpu-memory-traps-f91820
type: constraint
subject: WSL GPU memory traps
created: 2026-11-16
source: SESSION-SNAPSHOT 2026-11-16
---
On this WSL box, never set PYTORCH_CUDA_ALLOC_CONF expandable_segments (Wan fails to load after FLUX with 'CUDA driver error: out of memory'), always cap VRAM with set_per_process_memory_fraction (WDDM silently spills to system RAM, 5 min to 84 min per Wan clip), and load pre-saved NF4 weights (quantise-on-load peaks at 11.8 GB host RAM).
