# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-24. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-21 — Presenter-model bake-off: EchoMimicV3-Flash rejected, Wan2.2-S2V leads

### Done
- EchoMimicV3-Flash spike in `data/models/echomimicv3/` (gitignored): code at antgroup/echomimic_v3 7e89489, weights (23 GB: echomimicv3-flash-pro, Wan2.1-Fun-V1.1-1.3B-InP, chinese-wav2vec2-base), own venv (torch 2.11.0+cu128, diffusers 0.35.2, transformers 4.57.6), and a low-VRAM runner `run_spike.py` (umt5 on CPU with on-disk prompt-embedding cache, then diffusers model CPU offload).
- EchoMimicV3-Flash result on host-01 + line.wav: SyncNet 0.682, offset 0 ms, 50.1 min wall (37:53 denoise) at 1024x576x117 frames, 8 steps, peak 7,875 MiB VRAM with 10.15 GB reserved (spilled to shared memory), 13.8 GB system RAM. Sharp face and good identity, weak sync, no hand gestures. Rejected.
- Wan2.2-S2V-14B Q4_K_M re-timed with the 2026-11-21 workflow (saved as `data/models/comfyui/spike/s2v-workflow.json`, run by `spike/retime.sh`): 41.0 min at an 80 W GPU limit, about 112 s/step, 7,006 MiB VRAM, 16.8 GB RAM; same seed gave the same frames as before. Head turns and a hand gesture.
- Licences read: EchoMimicV3 apache-2.0, Wan2.1-Fun-1.3B-InP apache-2.0 (incl. umt5, open-clip, VAE), chinese-wav2vec2-base MIT but pretrained on WenetSpeech, which is released for non-commercial use only.
- Operator set the target quality with a sample reel (`/mnt/c/Users/pawan/Videos/Screen Recordings/SampleVideo.mp4`): photoreal actors, lip-synced dialogue, body acting, a new angle every 2-4 s.
- Memory: recorded the sample reel, photoreal-over-stylised (retired 20260912-stylised-over-photoreal), quality-over-render-time, and the laptop GPU power-mode fact.

### Corrections
- First two EchoMimicV3 runs failed. Run 1: diffusers 0.35 moved `load_model_dict_into_meta`, so upstream loaders silently built umt5 in fp32 (21.5 GB RSS, system RAM at 23.3 of 23 GB), plus a duplicate `mmap=` kwarg in my torch.load wrapper. Run 2: the 220 Flash audio-layer keys stayed meta tensors until loaded with `assign=True`. Both fixed in `run_spike.py`.
- The S2V SyncNet of 0.913 recorded on 2026-11-21 is not like-for-like: re-scored through the same mux/25 fps/SyncNet path as EchoMimicV3, the old S2V clip scores 0.87 (offset 40 ms).
- I first blamed the 48.5 W GPU power cap for S2V's speed; at 80 W it still took 41 min, so S2V is compute-bound.

### Open
- Operator decision: approve the LongCat-Video-Avatar 1.6 test (ComfyUI repack, ~25 GB of weights, about 23 GB RAM, so run on the Windows host) or wire S2V into the studio for presenter shots now.
- S2V quality levers not yet tried: tighter face framing, 1280x720, interpolation from 16 to 25 fps, MuseTalk lip-sync on top of S2V motion.
- None of the spike work is committed or wired into studio code; the 30-min kill rule is dropped by the operator, memory/crash limits still apply.

### Load next session
`data/models/comfyui/spike/s2v-workflow.json`, `data/models/comfyui/spike/retime.sh`, `data/models/echomimicv3/run_spike.py`, `scripts/syncnet_score.py`

## 2026-11-23 — Video quality: operator review of the Task 7 master, the strategy, Task 8 and the research

### Done
- The operator watched the Task 7 master on branch `feat/presenter-video-quality` (commits 085c466, c221abc, 12736ab). They called it a good improvement but saw two problems: an "empty" mouth interior, and a presenter who stands still with no expression or movement.
- Confirmed the mouth problem from frames sampled every 0.5 s: open mouths render as a flat white or grey blob in the S2V medium shots. No existing metric measured it.
- Started Task 8 (mouth-interior fix: metric first, then a post-chain ablation, then candidates tested one at a time) in a sub-agent. It commits on the feature branch only after validation.
- Started a research sub-agent on the landscape, writing `docs/video-quality/09-LANDSCAPE.md`. It covers Claude Code video repos and skills, the video plugins in the plugin directory, open, free-cloud and paid models, and techniques we can borrow.
- Wrote `docs/video-quality/ROADMAP.md`: the strategy and Tasks 8–11 with their pass criteria.

### Corrections
- I told the operator "all six shots are rendered" before the Task 7 agent had said so; I corrected it in the next message. Report only what a notification or a file actually shows.

### Open
- Task 8 is running. Review it against the ROADMAP criteria, then start Task 9 (livelier presenter) straight away, as the operator asked.
- Bring the operator the borrowable learnings from `09-LANDSCAPE.md` before changing the project. Nothing from the repos or plugins has been adopted yet.
- The operator must set a publish bar from the rubric before Task 10. Hardware diagnostics are still not done, and 9 licence rows still have `verified_on: null`.

### Decisions
- Strategy (operator, 2026-11-23): publish less but at higher quality, and close the gap with paid models by free and local means first. Paid cloud video models are a last resort, case by case, each with explicit approval, a cost estimate and a terms check, behind a config switch that is off by default.
- A livelier presenter is the target for presenter episodes. Videos made in the sample's acted-scene style must reach the sample's quality (Task 11), using an original story and characters.
- Anthropic offers no video-generation skill or plugin. The free, no-account plugins in the directory are Remotion, Motion Reel and the Kling prompt guide; ManyMotions, Creative Claw and CellCog need paid accounts.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/07-VALIDATION.md`, `docs/video-quality/08-MOUTH.md`, `docs/video-quality/09-LANDSCAPE.md`, `PENDING.md`

## 2026-11-23 — Video quality: Tasks 8 and 9 done, v2.1 adopted as the baseline, Task 9.5 running

### Done
- Task 8 (`82a16ae`) added a `mouth_detail` metric, which separates mouths with teeth from "empty" ones at AUC 0.93; the reference's speaking shots score 7.0–14.0 and the floor is 6.5. Its fix, routing medium shots to LongCat, raised mouth detail but cost gestures, so it was not adopted alone.
- Task 9 (`ddc08ba`, `5b4524f`) produced presenter-v2/v2.1: timed acting direction in the prompts, a post camera with wide/medium/close framings, and LongCat for medium shots. Yaw passes on 5 of 6 shots, gestures and sharpness on 6 of 6, and the camera moves at 7–10 px/s. The remaining misses are shot 1 mouth p10 4.54 and pitch 9.3°, shot 5 yaw 15.9°, and cut variety, with 2 of 5 cuts at or above 0.33. The operator watched the result and called it "much better". Fast suite: 384 passed, 2 skipped.
- The operator approved a plan with no cloud spend: adopt v2.1, make smile stills per framing (sign-off before any render), add best-of-N seeds, and test SeedVR2 3B (a 3.9 GB download, approved). Task 9.5 was launched to carry it out.
- Six host crashes in total (0x154 + WHEA), two of them on 2026-11-23 during renders at 92–118 W. After the operator switched Windows to Balanced mode, renders peaked at 44–65 W with no crash, about 1.5x slower.

### Corrections
- The Task 9 agent first said the 19:51 crash came during the shot 5 render. It came during the shot 1 nod render.
- My WSL memory note said 24 GB; WSL actually has 20 GB. The note is fixed.

### Open
- Task 9.5 may still be running. Read its report and show the operator `data/reference/stills-v3/contact.png` for sign-off. Render nothing from the new stills until they approve. After approval, run the six-shot re-render, about 3 h in Balanced mode.
- The operator decides whether to opt the autotest channel into presenter-v2.1 (`presenter_render` in `channels/autotest/channel.yaml`, which holds the operator's own uncommitted edit).
- Hardware diagnostics (Windows Memory Diagnostic, CrystalDiskInfo, SSD firmware) are still not run. Keep Balanced mode for every render.
- ROADMAP.md and 09-LANDSCAPE.md are still uncommitted, and the memory store is over its cap of 40 facts and needs consolidating.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/10-LIVELY.md`, `docs/video-quality/11-STILLS-SEEDS-RESTORE.md`, `PENDING.md`

