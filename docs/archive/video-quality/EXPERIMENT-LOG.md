# Experiment log: presenter models

There is one entry per render. Facts come from `.agent-spec/SESSION-SNAPSHOT.md` (the
2026-11-21 sections), the spike folders under `data/models/`, and a re-score on 2026-11-22
with `scripts/video_quality_score.py`. That scorer produced every score in the "Scores"
rows, and its JSON is in `data/reference/scores/`. A field that was never written down is
marked "not recorded".

Every run used the same inputs:

- **Image:** `channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png`
- **Audio:** `line.wav`, a 4.8 s excerpt, sha256 `16f07d7f…07366f88`. Two copies exist and
  are byte-identical: `data/models/comfyui/ComfyUI/input/line.wav` and
  `data/models/echomimicv3/spike/line.wav`.

MuseTalk is the exception; see its entry below.

**How to read the scores.** Every metric is reported on its own. The reference values and
target thresholds are in `01-REFERENCE.md`. Each "Scores" row was produced by the command
named in its "Scored with" field.

---

## E1: Wan2.2-S2V-14B, first run (2026-11-21)

| Field | Value |
|---|---|
| Model and checkpoint | Wan2.2-S2V-14B, QuantStack Q4_K_M GGUF (13.86 GB, apache-2.0), run through ComfyUI with ComfyUI-GGUF. Also loaded: umt5_xxl_fp8_e4m3fn_scaled, wav2vec2_large_english_fp16 and wan_2.1_vae (Comfy-Org, apache-2.0). |
| Input image and audio | host-01 `ref-v1-3bd216cdee2a.png` (loaded as `host01_ref.png`) and `line.wav` |
| Config and seed | Not recorded separately. E2 re-ran "the same workflow as 2026-11-21" and gave the same frames, so the config is presumably E2's: seed 20261121, 20 steps, 832x480, 77 frames. |
| Output | `data/models/comfyui/spike/s2v-host01.mp4` |
| Duration | 4.813 s, 77 frames at 16 fps, 832x480, AAC 16 kHz mono |
| Wall time | More than 35 min, which failed the 30-min kill rule the operator later dropped |
| Peak VRAM and GPU utilisation | 7,006 MiB GPU and 16 GB system RAM, no crash. GPU utilisation not recorded. |
| Scores | SyncNet 0.913 at 40 ms (clip's own audio track) · face 126 px (medium framing, 0.263) · face sharpness 168.6 · frame sharpness 156.2 · noise 0.94 · flicker 0.222 · camera static · body motion 8.33 mean and 31.99 p95 px/s · head yaw 12.4° and pitch 17.6° · mouth activity 0.0284 · blinks 12.5/min · identity not measured |
| Scored with | `video_quality_score.py --video s2v-host01.mp4` |
| Comparison | The best lip-sync of the four runs, and the only one with real head turns, a smile and a hand gesture. Its 0.913 is not like-for-like with E3, though. The same frames muxed with `line.wav` score 0.87 (E2). That difference comes from the audio track ComfyUI wrote, not from the scorer. |

## E2: Wan2.2-S2V-14B, re-timed (2026-11-21)

| Field | Value |
|---|---|
| Model and checkpoint | As E1 |
| Input image and audio | As E1 |
| Config and seed | `data/models/comfyui/spike/s2v-workflow.json`, run by `spike/retime.sh`. KSampler seed 20261121, 20 steps, cfg 6.0, uni_pc sampler, simple scheduler, denoise 1.0. ModelSamplingSD3 shift 8.0. WanSoundImageToVideo 832x480, length 77. Prompt: "A woman with glasses and a teal sweater stands in a quiet room in front of a wall map…". The negative prompt is in the workflow file. |
| Output | `data/models/comfyui/spike/retime/frames.mp4`, muxed with `line.wav` into `clip.mp4`, then re-encoded at 25 fps into `clip25.mp4` |
| Duration | 4.813 s, 77 frames at 16 fps |
| Wall time | 2,461 s (41.0 min) at an 80 W GPU limit, about 112 s per step. S2V is compute-bound. |
| Peak VRAM and GPU utilisation | 7,006 MiB VRAM and 16,762 MiB system RAM. Peak power 94.7 W. The logged mean busy SM clock was 282 MHz, which is implausibly low (see Notes). GPU utilisation % not recorded. |
| Scores | SyncNet **0.87 at 40 ms** (23 windows), matching the 2026-11-21 bake-off number exactly · face 126 px (medium, 0.263) · face sharpness 162.2 · frame sharpness 148.3 · noise 0.90 · flicker 0.218 · camera static · body motion 8.29 mean and 32.0 p95 px/s · head yaw 12.7° and pitch 15.5° · mouth activity 0.0284 · blinks 25/min · identity 0.750 mean / 0.589 min (SFace, scored 2026-11-22) |
| Scored with | `video_quality_score.py --video retime/frames.mp4 --audio line.wav` |
| Comparison | Leads the bake-off on lip-sync and motion. Against the reference, its faces are too small (126 px against 212 px in a capture half the source size), its camera is locked, its light is flat and high-key, and its head and hands move far less (`01-REFERENCE.md` §7). |

## E3: EchoMimicV3-Flash (2026-11-21)

| Field | Value |
|---|---|
| Model and checkpoint | EchoMimicV3-Flash: the `echomimicv3-flash-pro` weights on Wan2.1-Fun-V1.1-1.3B-InP, with chinese-wav2vec2-base. Code is antgroup/echomimic_v3 at 7e89489. Run by the low-VRAM runner `data/models/echomimicv3/run_spike.py`, which keeps umt5 on the CPU and uses diffusers model CPU offload. |
| Input image and audio | host-01 `ref-v1-3bd216cdee2a.png` and `data/models/echomimicv3/spike/line.wav` |
| Config and seed | Seed 43, 8 steps, audio guidance scale 3.0, 1024x576, 117 frames at 25 fps. Prompt in `spike/render.sh`: "A woman with glasses and a teal sweater speaks to the camera in a quiet room with a wall map…" |
| Output | `data/models/echomimicv3/spike/host01/frames.mp4`, then `clip.mp4` and `clip25.mp4` beside it |
| Duration | 4.68 s, 117 frames at 25 fps |
| Wall time | 3,008 s (50.1 min), of which 37:53 was denoising |
| Peak VRAM and GPU utilisation | 7,875 MiB on nvidia-smi. torch reserved 10.15 GB and spilled to shared memory. 13.8 GB system RAM. GPU utilisation not recorded. |
| Scores | SyncNet **0.682 at 0 ms** (22 windows), matching the bake-off number exactly · face 146 px (medium, 0.253) · face sharpness 113.1 · frame sharpness 96.3 · noise 0.47 · flicker 0.229 · camera static · body motion 2.12 mean and 3.18 p95 px/s · head yaw 10.4° and pitch 5.4° · mouth activity 0.0177 · blinks 0/min · identity 0.845 mean / 0.803 min (SFace, scored 2026-11-22) |
| Scored with | `video_quality_score.py --video host01/frames.mp4 --audio line.wav` |
| Comparison | Its face is cleaner than S2V's (noise 0.47 against 0.90, still sharp), but the sync is weak and the body barely moves: p95 body motion is a tenth of S2V's, with no gestures and no blinks. Rejected 2026-11-21. Licence note: chinese-wav2vec2-base was pretrained on WenetSpeech, which is non-commercial. |

## E4: MuseTalk 1.5, the H-2 spike (2026-11-21)

| Field | Value |
|---|---|
| Model and checkpoint | MuseTalk 1.5 (clone at 2536eaf, `models/musetalkV15/unet.pth`, sd-vae, whisper). `scripts/musetalk_run.py` swaps mmpose for DWPose ONNX and face-parse-bisenet for a jaw ellipse. torch 2.11.0+cu128. |
| Input image and audio | The host-01 portrait at 2x as a still 5 s, 1280x720, 25 fps clip (`command.json`). Which 5 s of audio was used is not recorded. The clip's own track was scored. |
| Config and seed | `musetalk_run.py` defaults: fp16, batch 8, bbox_shift 0, extra_margin 10, parsing mode jaw. Rendered **before** the 3-frame lead fix (commit 5ed9469), so no `LEAD_FRAMES` delay. Seed not applicable (MuseTalk is deterministic). |
| Output | `data/models/musetalk/spike-out.mp4` |
| Duration | 5.0 s, 125 frames at 25 fps, 1280x720 |
| Wall time | 177.5 s |
| Peak VRAM and GPU utilisation | 7,731 MiB on nvidia-smi, 6,934 MiB torch, 4,936 MiB host RSS. GPU utilisation not recorded. |
| Scores | SyncNet **0.0 at +80 ms** (24 windows) · face 368 px (close-up, 0.511) · face sharpness 55.7 · frame sharpness 53.7 · noise 0.56 · flicker 0.357 · camera static · body motion 3.76 mean and 7.49 p95 px/s · head yaw 7.2° and pitch 2.6° · mouth activity 0.012 · blinks 0/min · identity 0.876 mean / 0.838 min (SFace, scored 2026-11-22) |
| Scored with | `video_quality_score.py --video spike-out.mp4` |
| Comparison | The 0.0 is the known 3-frame (120 ms) mouth lead. The 2026-11-21 SyncNet sweep found the same: "first run said 80 ms late, which zeroed confidence". After the fix, a fresh 5 s clip scored 1.0 at −40 ms (snapshot, H-2 lip-sync section), but that clip was not kept. The head is a still image, so its yaw and pitch ranges (7.2° and 2.6°) are this scorer's noise floor for head pose. The operator called it static and unreal, and the softened lower face shows in its face sharpness: 56 against S2V's 162. |

## E5: LongCat-Video-Avatar 1.6, run L1 (2026-11-22)

| Field | Value |
|---|---|
| Model and checkpoint | LongCat-Video-Avatar 1.6, Comfy-Org/LongCat-Video-Avatar @440839e1: `longcat-avatar-1.6_int8_convrot` DiT (15.97 GB), DMD and OPSD LoRAs (rank 128, bf16, 1.26 GB each), `whisper_large_v3_encoder_fp16` (all MIT, whisper Apache-2.0). It shares S2V's `umt5_xxl_fp8_e4m3fn_scaled` and `wan_2.1_vae`, which are byte-identical to the LongCat repack's. Code: an isolated ComfyUI at f99de88 + PR #17831 (head e245f09) in `data/models/longcat/`, with its own venv (same 106 packages as S2V's, torch 2.11.0+cu128). |
| Input image and audio | host-01 `ref-v1-3bd216cdee2a.png` (as `host01_ref.png`) and `line.wav` (sha256 `16f07d7f…`) |
| Config and seed | 832x480, 25 fps, two 93-frame segments with 13 overlap frames (offsets 0 and 80, seeds 42 and 43); 8 steps euler/simple, steps 0–4 DMD LoRA and 4–8 OPSD LoRA (upstream `--mix_steps 4 --mix_alpha 1.0`), cfg 1.0, audio_strength 1.0, shift 7.0 default, ref_frame_index 10. Upstream negative prompt. Prompt: "A woman with dark shoulder-length hair, glasses, a white collar and a dark teal sweater stands in a quiet room in front of a large wall map and speaks to the camera…" Every node value is in `out/L1/config.json`. |
| Output | `data/models/longcat/out/L1/frames.mp4` (first 121 of 173 frames), `clip.mp4` (with `line.wav`), `png/`, `frames-all173.mp4` |
| Duration | 4.84 s kept, 121 frames at 25 fps, 832x480 (6.92 s, 173 frames, generated) |
| Wall time | 1,321 s (22.0 min); sampling 1,141 s at 64–76 s per step. 273 s per kept second. |
| Peak VRAM and GPU utilisation | 6,868 MiB VRAM; peak 92.4 W, mean 79.2 W while busy; mean utilisation 88.8% (93% busy). **System RAM peaked at 22,118 MiB** (MemTotal − MemAvailable; min MemAvailable 1,916 MiB), and swap use grew from 702 to 2,181 MiB. The kill watchdog (1,500 MiB) did not fire. |
| Scores | SyncNet **0.087 at +80 ms** (23 windows, similarity in sync 0.338) · face 126 px (medium, 0.263) · face sharpness 140.8 · frame sharpness 158.5 · noise 1.05 · flicker 0.252 · luma/contrast/sat 153/71/0.29 · camera static · body motion 6.37 mean and 13.79 p95 px/s · head yaw **25.9°** and pitch 9.9° · mouth activity 0.0309 · blinks 0/min · identity 0.775 mean / 0.533 min (25 frames) |
| Scored with | `video_quality_score.py --video out/L1/frames.mp4 --audio line.wav --ref-image …` → `data/reference/scores/longcat-L1.json` |
| Comparison | The most expressive face and head of the four runs: yaw is double S2V's, and mouth activity, brow and forehead acting are the highest. Sharper than EchoMimicV3, and the fastest diffusion candidate. The raw lip-sync fails because the mouth leads the audio by a constant 2 frames. Delaying the frames by 2 gives 0.826 at 0 ms (diagnostic: `out/L1/diag-delay2f-score.json`). Gestures are real but cut off at the bottom edge (p95 13.8 < 25), and RAM is over the 20 GB limit. Verdict PROMISING with blockers; `03-LONGCAT.md` §9. No L2 was run. |

## E6: LTX-2.5, smoke test X0 (2026-11-22), killed by the RAM watchdog

| Field | Value |
|---|---|
| Model and checkpoint | LTX-2.5 22B distilled, unsloth Q8_0 GGUF (`unsloth/LTX-2.5-GGUF@ac3c540c`, 22.78 GB, sha256 `110f262a…`) through ComfyUI-GGUF 6ea2651; Gemma 4 12B with LTX projection, bf16 (sha256 `ef724361…` = Lightricks' LFS id); DiffVAE, audio VAE and ×2 upscaler (all byte-identical to `Lightricks/LTX-2.5`). Isolated ComfyUI f99de88 in `data/models/ltx/`, LongCat's venv run unchanged (`-I -B`). |
| Input image and audio | host-01 portrait (`host01_ref.png`) and `line_pad.wav` (`line.wav` + 27.5 ms of silence) |
| Config and seed | 640x384 final (320x192 stage 1), 25 frames at 25 fps, seed 42, the official LTX-2.5 A2V two-stage distilled graph (`out/X0-gguf-killed/config.json`) |
| Output | None (killed). The text conditioning in `out/X0-gguf-killed/cond/` was kept and reused by E7 |
| Duration | — |
| Wall time | Encode 26 s; render killed after 280 s |
| Peak VRAM and GPU utilisation | Encode 6,732 MiB VRAM and 3,310 MiB system RAM. Render 6,414 MiB VRAM; **system RAM 19,966 MiB when the watchdog (kill below 4,100 MiB available) fired**, swap 3.2 GB |
| Scores | None |
| Scored with | — |
| Comparison | ComfyUI-GGUF copies every offloaded weight out of its mmap into anonymous RAM (17,090 MB offloaded for Q8_0), which put a 22.8 GB GGUF over the limit. This led to the UD-Q4_K_XL choice in E7. **At 10:47, after this run and during a second download pass that was re-hashing the 26 GB Gemma file, the Windows host bugchecked (0x154 plus a WHEA fatal hardware error, the third time).** Safeguards adopted after it: every heavy process runs in `systemd-run --user --scope -p MemoryMax=17G -p MemorySwapMax=1G`; no per-step weight streaming from the SSD (disk reads logged; abort above 300 MB/s for 120 s); no re-hashing; the cached conditioning is reused; one render, then score. See `04-LTX.md` §0. |

## E7: LTX-2.5, audio-to-video run X1 (2026-11-22)

| Field | Value |
|---|---|
| Model and checkpoint | LTX-2.5 22B distilled, **unsloth UD-Q4_K_XL GGUF** (14.00 GB, sha256 `55442750…`, LTX-2.x Community License); DiffVAE `ltx-2.5-video-vae-bf16`, `ltx-2.5-audio-vae-bf16` and the spatial ×2 upscaler (byte-identical to Lightricks'); text conditioning from E6's Gemma 4 12B bf16 encode (same prompt). Code as E6. |
| Input image and audio | host-01 portrait and `line_pad.wav`; `line.wav` was used for scoring and the review mux |
| Config and seed | The official `LTX-2.5_A2V_Two_Stage_Distilled` graph, flattened. The audio is VAE-encoded and frozen (noise mask 0) in both stages. Image strength 0.7 / 1.0, img_compression 18. Stage 1 at 672x384, 8 steps euler_ancestral; ×2 latent upscale; stage 2 at 1344x768, 3 steps euler. cfg 1, seed 42, 121 frames at 25 fps; DiffVAE tiled decode 512/64/128/32. The prompt quotes the line's transcript. Every node value is in `data/models/ltx/out/X1/config.json`. |
| Output | `data/models/ltx/out/X1/frames.mp4` (scored), `clip.mp4` (with `line.wav`), `png/` |
| Duration | 4.84 s, 121 frames at 25 fps, 1344x768 |
| Wall time | **380 s** for the render process (stage 1 59 s, stage 2 69 s); **78.5 s per output second** |
| Peak VRAM and GPU utilisation | **7,860 MiB** VRAM; peak 125.3 W, mean 77.8 W above 60 W; mean busy utilisation 70%. **System RAM 16,840 MiB** (min MemAvailable 7,194), swap 1 MiB, inside the 17 GB cgroup. Disk: about 15 GB read once at load (peak 644 MB/s, above 300 MB/s for 15 s) |
| Scores | SyncNet **0.522 at +40 ms** (23 windows, similarity in sync 0.385) · face 204 px (medium, 0.266; 287 px at 1080) · face sharpness **52.2** · frame sharpness 94.3 · noise 0.511 · flicker 0.129 · luma/contrast/sat 151/70/0.29 · camera static (0.02) · body motion 8.55 mean and 30.0 p95 px/s · head yaw **60.5°** and pitch **39.8°** · mouth activity 0.0237 · blinks 37.2/min · identity 0.692 mean / 0.569 min (25 frames) |
| Scored with | `video_quality_score.py --video out/X1/frames.mp4 --audio line.wav --ref-image …` → `data/reference/scores/ltx-X1.json`. Diagnostic: frames delayed by 1 frame score 0.696 at 0 ms, similarity 0.489 (`out/X1/diag-delay1f-score.json`) |
| Comparison | The most animated candidate: the largest head motion (the pose estimate is probably inflated), brow movement, blinks, and waist-height gestures (body p95 passes the floor). It has the lowest flicker, is the fastest (78.5 against S2V's 511 s/s) and stays within every resource limit. It fails raw lip-sync (0.522) and face sharpness (52: soft and waxy at native size, with simplified teeth and green-tinted lenses), and misses the identity mean by 0.008 (the face is rounder late in the clip). Scene drift: she moves toward the camera, and a sheet of paper appears on the wall. Verdict PIPELINE COMPONENT; no X2. See `04-LTX.md` §6–9. |

---

## Notes

- **Same frames, different SyncNet.** E1 and E2 have the same frames. They score 0.913 with
  ComfyUI's audio track and 0.87 with `line.wav` muxed by FFmpeg, so the audio path moves
  the score by about 0.04. Compare models only on the `--audio line.wav` path.
- **Re-encoding moves the blink count.** Re-encoding the same frames moved the blink count
  from 25 to 12.5/min, because on a 5 s clip one blink is 12 per minute. Treat blinks as a
  presence check (any or none), not as a rate, until the clips are longer.
- **SM clock.** In `retime/samples.tsv`, nvidia-smi reports the SM clock at 180 to
  277 MHz while the card draws about 80 W. A card drawing 80 W is fully loaded, so under
  WSL that clock field cannot be trusted, and the "282 MHz" in `peaks.txt` is not a real
  clock. Power draw is the usable load signal. GPU utilisation was never sampled in any
  run; add `utilization.gpu` to the sampler for the next render.

---

## Config fields filled in by the Task 2 audit (2026-11-22)

These fields were "not recorded" or "presumably" above. They were read from the workflow,
the scripts, the render logs and the PNG metadata (`docs/video-quality/02-AUDIT.md` §2–3).
The E-entries above are left as written.

**E1 (S2V first run).** The config is now **proven, not presumed**, to be E2's. The graph
embedded in `ComfyUI/output/s2v/frame_00001_.png` differs from E2's only in node 14's
`filename_prefix` (`s2v/frame` against `s2v-retime/frame`). All 77 decoded frames are
bit-identical to E2's (framemd5 identical=77, PSNR inf). The E1 frames were written at
19:25:52 on 2026-11-21, at the 48.5 W cap.

**E1 and E2 (S2V), shared fields:**

| Field | Value |
|---|---|
| Negative prompt | "blurry, distorted face, extra fingers, deformed hands, static, frozen, text, watermark, cartoon, painting, low quality" |
| Conditioning | `WanSoundImageToVideo` batch 1, ref_image = host01_ref.png (1280x720, centre-cropped and scaled to 832x480), no `control_video`, no `ref_motion`; S2V's internal fps fixed at 16 (`nodes_wan.py:900`) |
| Decode / save | `VAEDecode` (not tiled), bf16 VAE; `SaveImage` PNG |
| Model load | UnetLoaderGGUF, QuantStack revision f3e3bb57; tensor types F32 793 / BF16 67 / Q4_K 280 / Q6_K 120; weight dtype fp16; "0.00 MB loaded, 13514.72 MB offloaded", so the weights stream from 13,794 MB of pinned RAM (DynamicVRAM, 2 async offload streams) |
| Runner flags | `run_workflow.py`: `--cache-none --reserve-vram 1.0 --disable-auto-launch`, `CacheType.NONE` |
| Attention | PyTorch SDPA; `comfy_kitchen` CUDA backend disabled (needs a cu130 torch) |
| Code | ComfyUI f99de88 (v0.46.0), ComfyUI-GGUF 6ea2651, torch 2.11.0+cu128, Python 3.12.2 |
| Sampling time (E2) | 20/20 steps in 39:18, 112.0 s/it; `success=True seconds=2448` |
| GPU (E2) | mean 78.9 W over 2,081 samples above 60 W; mean VRAM 6,988 MiB. Utilisation still not sampled |

**E3 (EchoMimicV3-Flash):**

| Field | Value |
|---|---|
| Text CFG | 6.0 (`guidance_scale`), with `use_dynamic_cfg=False`, `cfg_skip_ratio=0.0` |
| Audio CFG | 3.0, `use_dynamic_acfg=False`, `audio_scale=1.0` |
| Scheduler and shift | `FlowUniPCMultistepScheduler`, built with shift 1 and called with `shift=5.0` |
| Acceleration | TeaCache, threshold 0.1, first 5 steps never skipped |
| Precision and offload | bf16; diffusers model CPU offload in the order `clip_image_encoder → transformer → vae`; umt5 on the CPU with an on-disk embedding cache (`spike/prompt-embeds-c829786686414b6b.pt`) |
| Seed | 43 on a CUDA generator |
| Frames | `min(audio_s × 25, 121)`, rounded down to 4k+1, which gives 117. Audio windows of 5 embeddings per frame |
| Negative prompt | "Gesture is bad. Gesture is unclear. Strange and twisted hands. Bad hands. Bad fingers. Unclear and blurry hands. Unclear gestures, broken hands, fused fingers. 手指融合，" |
| Memory (metrics.json) | torch peak alloc 7.72 GB, reserved 10.15 GB, RSS peak 12.25 GB; denoise 2,985.1 s |

**E4 (MuseTalk 1.5):** `use_float16=True`, `vae_type sd-vae`, `whisper_dir ./models/whisper`,
`fps=25`, `audio_padding_length_left/right = 2/2`, `left/right_cheek_width = 90/90`,
`version v15`, `--vram-fraction 0.9`, output libx264 crf 18 yuv420p (`scripts/musetalk_run.py:149–172`).
Which 5 s of audio drove it is still not recorded.

---

## Task 5 entries (2026-11-22): the bake-off on three lines

Everything below ran from `data/models/bakeoff/` (copies of the Task 3/4 scripts; the S2V,
LongCat and LTX venvs, checkouts and custom nodes were only read, see `05-SELECTION.md` §9).
Every heavy step ran under `bakeoff/scripts/run_capped.sh`: `systemd-run --user --scope -p
MemoryMax=17G -p MemorySwapMax=1G`, a MemAvailable < 2,500 MiB kill, a > 300 MB/s-for-120 s
disk-read kill, nvidia-smi and `free` every 5 s. After the 12:30 crash, also a 300 s idle
cooldown before each run and `temperature.gpu` logging. "RAM" below is the host's
MemTotal − min MemAvailable; "cgroup" is the scope's `memory.peak`, which includes reclaimable
page cache, so its anon part is given too. Test lines (`bakeoff/lines/lines.json`): **A** =
`line.wav` (vo_en.wav 6.472–11.285 s, a question), **B** = vo_en.wav 67.400–72.240 s ("At
most, the canal can sustain 36 to 38 crossings a day.", emphatic), **C** = 175.800–180.640 s
("In mid-January 2024, the cap edged back up, to 24.", staccato). Every score used
`video_quality_score.py` with `--audio` = the line and `--ref-image` = the host-01 portrait;
JSONs are `data/reference/scores/bakeoff-*.json` (`diag-*` = diagnostic only).

## E8: MuseTalk 1.5 as a lip-sync pass over LTX X1 and S2V E2 (line A)

| Field | Value |
|---|---|
| Model and checkpoint | MuseTalk 1.5 exactly as the studio calls it: `data/models/musetalk/command.json` argv → `scripts/musetalk_run.py` (`LEAD_FRAMES = 3`, fp16, batch 8, jaw mask, DWPose ONNX) |
| Input | (a) `ltx/out/X1/frames.mp4` (1344x768@25, 121 frames) + line A; (b) `comfyui/spike/retime/frames.mp4` resampled 16→25 fps by frame repetition (`ffmpeg -vf fps=25`, = what the scorer does to S2V anyway) → `bakeoff/in/s2v-E2-25fps.mp4` + line A |
| Objective | SyncNet ≥ 0.80 at ≤ 40 ms with identity and face sharpness above their floors |
| Output | `bakeoff/out/mt-ltx-A/clip.mp4`, `bakeoff/out/mt-s2v-A/clip.mp4` (+ `diag-advance1f.mp4`) |
| Wall time | (a) 74.6 s MuseTalk, 118 s with its own scoring; (b) 60.6 s, 101 s |
| Peaks | (a) VRAM 4,576 MiB sampled (torch 6,934), RAM 7,007 MiB, cgroup anon 4,294 MiB; (b) VRAM 7,206 MiB, RAM 6,563 MiB, anon 4,642 MiB. No kill |
| Scores | (a) LTX+MT: SyncNet **0.739 at 0 ms** (from 0.522) · identity **0.662** / 0.549 · face sharpness **46.3** (from 52.2) · mouth 0.0147 · yaw/pitch 61.9/29.2 · body p95 24.9. (b) S2V+MT: SyncNet **0.522 at −40 ms** (from 0.87) · identity **0.670 / 0.493** (from 0.750/0.589) · face sharpness 135.6 (from 162.2) · mouth 0.016. Diagnostic (b) advanced 1 frame, i.e. a 2-frame lead correction instead of 3: **0.957 at 0 ms**, similarity 0.699, identity 0.672 / 0.498 |
| Comparison | **Objective failed on both.** On LTX it lifts sync but not to 0.80 and pushes identity and face sharpness further under their floors. On S2V the studio's 3-frame correction over-corrects by one frame (−40 ms); with 2 frames it gives the best sync measured (0.957) but costs 0.08 of identity mean and drops the identity min under the 0.50 floor, and softens the lower face (162 → 132–136). MuseTalk's lead is therefore input-dependent (3 frames on the still portrait and LTX, 2 on S2V). No MuseTalk pass was run on lines B and C. |

## E9: LongCat-Video-Avatar 1.6, L1b, line A (RAM fix)

| Field | Value |
|---|---|
| Model and checkpoint | As E5 (int8 convrot DiT, DMD/OPSD LoRAs, whisper-large-v3 encoder, umT5 fp8, Wan 2.1 VAE), LongCat checkout a0737b1 run read-only from `bakeoff/longcat/` |
| Config | E5's graph unchanged in sampling (832x480, 25 fps, two 93-frame segments, seeds 42/43, 8 steps DMD→OPSD, cfg 1, shift 7, ref_frame_index 10). Changes: `--disable-pinned-memory`; umT5 in its own process (conditioning saved to `out/longcat-cond/*.pt`, 11 s); `LongCatCache` device `off` (the PR's lossless recompute option); ComfyUI input/output/temp/user redirected to `bakeoff/comfy/longcat/` (`bakeoff/out/longcat-L1b-A/config.json`) |
| Objective | Peak RAM ≤ 17 GB, and the 2-frame lead constant so that a fixed delay gives SyncNet ≥ 0.80 |
| Output | `bakeoff/out/longcat-L1b-A/{frames,clip,delay1f,delay2f,delay3f}.mp4`, `png/` |
| Wall time | Render 1,295 s (sampling 73–85 s/step) + encode 11 s; 270 s per output second |
| Peaks | VRAM 6,864 MiB; power 96 W; util 97%. **Host RAM 3,826 MiB** (L1: 22,118). cgroup 17,408 MiB = 15.8 GB page cache of the DiT + **1,715 MiB anon**, 1,024 MiB swap. Disk: 16 GB read once during step 1 (about 210 MB/s, never above 300), then 0–20 MB/s |
| Scores | **Pixel-identical to E5** (all 173 PNGs: max pixel difference 0; `frames.mp4` PSNR inf), so raw scores equal E5's: SyncNet 0.087 at +80 ms. With the video delayed 2 frames (`bakeoff/scripts/delay.sh`, first frame held, length kept): **0.870 at 0 ms**, similarity 0.768, identity 0.771 / 0.568, yaw/pitch 26.1/10.7, body p95 13.8, face sharpness 139.7, noise 1.064, flicker 0.245. Diagnostics: delay 1 → 0.913 at +40 ms (sim 0.606); delay 3 → 0.870 at −40 ms (sim 0.626) |
| Comparison | The RAM blocker is gone with no change to the output. Objective met on line A. |

## E10: LongCat L1b, lines B and C (lead check) and the 12:30 crash

| Field | Value |
|---|---|
| Config | E9's, audio = line B / line C (same prompt and seeds) |
| Output | `bakeoff/out/longcat-L1b-B/`, `longcat-L1b-C/`; the crashed first attempt is kept in `longcat-L1b-C-crashed/` |
| Wall time | B 1,306 s (12:06:32–12:28:17, 270 s/out s). C first attempt started 12:28:20, **3 s after B ended**, and the **Windows host bugchecked (0x154 + WHEA fatal) at about 12:29:34** during the first sampling step ("0/4 Model Initializing"; GPU 100%, 84.6 W, cgroup 5.5 GB, low disk reads). After WSL restarted (MemTotal now 20,002 MiB), outputs written before 12:30 were checked (B's `frames.mp4`/`clip.mp4` decode with 0 errors, 121 frames; 173 PNGs load; conditioning loads; every score JSON parses) and C was re-run after a 300 s cooldown: 1,451 s (12:49:57–13:14:07, 300 s/out s; 81–94 s/step, peak power 74 W, GPU 69 °C) |
| Peaks | B: VRAM 6,864 MiB, RAM 4,666 MiB, cgroup 11,796 MiB (anon 2,542), swap 112 MiB. C: VRAM 6,868 MiB, RAM 3,932 MiB, cgroup 17,408 MiB (anon 1,718), swap 1,024 MiB, disk ≤ 329 MB/s for 5 s |
| Scores | Raw: B **0.435 at +40 ms**, C **0.304 at +80 ms**. Delayed 2 frames (the pipeline score): B **0.870 at −40 ms** (sim 0.663), C **0.957 at 0 ms** (sim 0.785). Delayed 1 frame (diag): B 0.913 at 0 ms (sim 0.677), C 0.913 at +40 ms (sim 0.651). Identity (delay 2) B 0.849 / 0.755, C 0.828 / 0.700; yaw/pitch B 22.7/10.4, C 23.0/12.8; body p95 B 17.9, C 11.1; face sharpness B 136.4, C 131.4; noise B 1.072, C 1.089; blinks B present, C present (two full blinks seen at frames 4 and 60) |
| Comparison | The lead is **2 frames on A and C and 1 frame on B**, i.e. between 40 and 80 ms (about 60 ms). A fixed 2-frame correction keeps all three lines inside ±40 ms with SyncNet ≥ 0.87. |

## E11: LTX-2.5 A2V, X1 config, lines B and C

| Field | Value |
|---|---|
| Config | E7's graph (UD-Q4_K_XL, 1344x768, 121 frames, 25 fps, seed 42, two-stage distilled) with the audio = line B / C (exactly 4.84 s, no pad) and the prompt's quoted line and cue changed: B "At most, the canal can sustain thirty-six to thirty-eight crossings a day.", C "In mid-January twenty twenty-four, the cap edged back up, to twenty-four.", cue "raises her eyebrows on the stressed words" (A: "on the question"). Both prompts encoded in one Gemma 4 12B process (`bakeoff/ltx/encode_lines.sh`) |
| Output | `bakeoff/out/ltx-X1-B/`, `ltx-X1-C/`, conditioning `ltx-cond-{B,C}/` |
| Wall time | Encode 31 s (both prompts). Render B 340 s, C 359 s (70–74 s per output second; stage 1 ~8 s/step, stage 2 ~26 s/step) |
| Peaks | Encode: VRAM 5,388 MiB, RAM 3,061 MiB, disk 26 GB read in about 21 s above 300 MB/s (peak 3.8 GB/s), the encoder load. Render B: VRAM 7,856 MiB, RAM 15,641 MiB (min MemAvailable 4,361), cgroup anon 14,005 MiB, 63 W, 71 °C. C: VRAM 7,856 MiB, RAM 15,720 MiB (min 4,282), anon 14,125 MiB, 81 W, 68 °C |
| Scores | Raw: B **0.043 at +160 ms** (sim 0.160), C **0.478 at +40 ms** (sim 0.452). Best shift (diag): B delayed 4 frames 0.348 at −40 ms; C delayed 1 frame 0.565 at −40 ms. Identity B 0.665 / 0.570, C 0.689 / 0.593. Face sharpness B 46.8, C 47.7. Yaw/pitch B 31.3/19.6, C 39.9/14.7; body p95 B 23.9, C 30.0; flicker 0.125/0.129 |
| Comparison | LTX's lead is not constant (1, 4, 1 frames) and even shifted it reaches the 0.60 floor on no line but A (0.696). Identity mean and face sharpness fail on every line. Excluded as a single-stage presenter. |

## E12: Wan2.2-S2V-14B Q4_K_M, E2 config, lines B and C (and its lip-sync lead)

| Field | Value |
|---|---|
| Config | E2's graph unchanged in sampling (seed 20261121, 20 steps, cfg 6.0, uni_pc / simple, shift 8, 832x480, 77 frames at 16 fps), run from `bakeoff/s2v/` against the S2V checkout read-only. Changes: audio = line B / C; prompt "…speaks to the camera, making a point." (A: "asking a question"); umT5 in its own process (conditioning saved to `out/s2v-E2-{B,C}/cond/`); `--disable-pinned-memory` (`bakeoff/out/s2v-E2-{B,C}/config.json`) |
| Objective | S2V was still a contender after E8–E11 (it passes the gesture floor that LongCat fails); score it on the same lines as the other finalists |
| Output | `bakeoff/out/s2v-E2-B/`, `s2v-E2-C/` (`png/` 77 frames, `frames.mp4` at 16 fps, `clip.mp4`); 25 fps resamples `bakeoff/in/s2v-E2-{,B-,C-}25fps.mp4`; delayed clips `bakeoff/out/s2v-diag/` |
| Wall time | B 2,671 s (14:02–14:47), C 2,660 s (14:52–15:37), each after a 300 s cooldown; 130 s per step (E2: 112 s); about 555 s per output second |
| Peaks | VRAM 7,008 MiB; power 67–69 W; GPU 69–70 °C. Host RAM B 16,030 MiB, C **16,553 MiB (min MemAvailable 3,449 MiB, 949 MiB above the kill line)**; cgroup anon 14,517 / 14,998 MiB (the GGUF's 13.5 GB of offloaded weights copied into RAM), swap 688 / 124 MiB |
| Scores | Raw: B **0.478 at +40 ms**, C **0.565 at +80 ms** (both under the 0.60 floor). Delayed 1 frame after resampling to 25 fps: A **0.957 at 0** (sim 0.782), B **0.913 at 0** (sim 0.695), C 0.783 at +40 (sim 0.689); C delayed 2: 0.783 at 0. Identity (1-frame delay) A 0.739 / 0.588, B 0.747 / 0.530, C 0.777 / 0.617. Yaw/pitch B 11.6/22.7, C 12.7/13.1 (raw). Body mean/p95 B 10.3/37.6, C 10.0/35.1. Face sharpness B 157.1, C 152.8. Noise B 0.975, C 0.965. Blinks B present, C none |
| Comparison | S2V also has a mouth lead (1 frame on A and B, 1–2 on C) that line A alone did not show. With a fixed 1-frame correction it passes lip-sync on all three lines (mean 0.884, worst 0.783), keeps its gesture and sharpness lead, and fails head yaw on every line. It is the fallback in `05-SELECTION.md`. |

## E13: Post chain, step by step, on the bake-off's line-B frames (Task 6, no new render)

| Field | Value |
|---|---|
| Config | Inputs `bakeoff/out/longcat-L1b-B/frames.mp4` (25 fps) and `s2v-E2-B/frames.mp4` (16 fps). Each step made by the studio's `render/presenter_post.py:finish()` with `renderers/presenter-v1.yaml`: (a) lip-sync delay (LongCat 2 frames, S2V 1 frame, first frame held), (b) + `hqdn3d=4:3:6:6`, (c) + 30 fps by `minterpolate` mci or RIFE 4.25, (d) + lanczos to 1920x1080 and conform. Variants: lanczos at crf 10; Real-ESRGAN general-x4v3; the 1080 clip downscaled back to 832 wide. Interpolation hold-out test: even frames kept, odd frames re-made, PSNR against the real ones |
| Objective | Noise ≤ 0.6 with face sharpness ≥ 100; pick RIFE or `minterpolate` on artefacts and flicker; upscale without losing identity |
| Output | `data/models/presenter-t6/post/{longcat-B,s2v-B}/`, `post/holdout/`, scores `data/reference/scores/t6-post-*.json` |
| Wall time | finish() 1–6 s per clip; RIFE 2.8–5 s per clip (0.4 GB VRAM); Real-ESRGAN 18 s per clip (0.24 GB); each score ~70–100 s after a 60 s cooldown |
| Peaks | Scorer ≤ 1,632 MiB VRAM, ≤ 5,460 MiB host RAM; RIFE ≤ 2,303 MiB RAM; no watchdog fired |
| Scores | LongCat: noise 1.045 → 0.694 (denoise), SyncNet 0.870 → 0.913; 30 fps mci 0.783, RIFE 0.826; final at 1080 0.652 / face 25.9, the same clip at 832 wide **0.870 at 0 ms / face 115.0 / noise 0.418**. S2V: delay 1 frame at 16 fps 0.870 at 0; denoise 0.913; RIFE **1.000 at 0**; final at 1080 0.870 / 28.3, at 832 **0.957 / 140.3**; identity min falls 0.520 → 0.469 with the denoise. Hold-out PSNR (frame): LongCat dup 33.33, blend 35.83, mci 37.47, **RIFE 38.48**; S2V 28.67 / 30.24 / 31.01 / **31.95**. Real-ESRGAN: face 129 / 162 but frame sharpness 447, noise 0.86, S2V identity 0.697 / 0.344 |
| Comparison | RIFE adopted (`minterpolate` tears moving hands into blocks: `post/holdout/s2v/hands-compare.png`). Lanczos kept; Real-ESRGAN rejected (oversharpened, plastic skin, S2V identity floor). The scorer is scale-dependent: the same picture scores SyncNet −0.2 and face sharpness −90 at 1080, so the studio scores presenter clips from a 480-short-side copy (06-PIPELINE §4.4) |

## E14: Wider, low-key presenter stills (FLUX.2 klein 4B, the studio's still path)

| Field | Value |
|---|---|
| Config | `compose()` with EP01's storyboard style and host-01's canon, the signed portrait's plate as reference, 4 steps, 1280x720; six shot prompts (two motivated low-key lights x three hands-in-frame poses), `presenter-t6/wider_stills.py` |
| Objective | A still wide enough for the hands that keeps identity (SFace ≥ 0.70) and lights the host low-key |
| Output | `data/models/presenter-t6/wider/cand-L{0,1}P{0,1,2}.png`, `prompts.json`, `identity.json`, `contact.png` |
| Wall time | 71 s for six (after a 120 s cooldown) |
| Peaks | VRAM 7,542 MiB; host RAM 2,910 MiB; disk reads up to 1,377 MB/s for under 30 s (the NF4 load), never 120 s |
| Scores | SFace vs the portrait: L0P0 0.648, L0P1 0.646, **L0P2 0.721**, L1P0 0.611, L1P1 0.652, L1P2 0.659 (the plate itself 0.769). Luma 94–111 (all inside 50–120), contrast 40–61 |
| Comparison | One candidate holds identity as a still. All read more illustrated than the portrait. Nothing promoted or attested |

## E15: LongCat close-up, line B, through the studio path (Task 6 end-to-end)

| Field | Value |
|---|---|
| Config | `renderers/presenter-v1.yaml` (sha256 `5aee1361…`), route `close` → longcat; still = canonical portrait (the bake-off's), shot 67,400–72,240 ms of autotest-EP01 (`frame_ms` 4,833), seed 1656694827 (from the shot), prompt "The host alone in a quiet room in front of a bare wall, speaking to the camera. The presenter speaks…"; `scripts/presenter_validate.py` → `stages.media._present` |
| Objective | Final 1080p30 clip: SyncNet ≥ 0.87 at ≤ 40 ms, identity ≥ 0.70 / 0.50, face sharpness ≥ 100, noise ≤ 0.6, flicker ≤ 0.45, exact length |
| Output | `presenter-t6/e2e/close-B/clips/4beafccc4b4086bb.mp4`, `presenter.json`; work `data/cache/presenter/work/4beafccc4b4086bb/`. First attempt failed in 1 s after its cooldown (ComfyUI refused a missing `--user-directory`); fixed in code, kept in `presenter-t6/failed/` |
| Wall time | 1,885 s total: 300 s cooldown, encode 14 s, render 1,435 s (84–90 s per step), RIFE 9 s, score 78 s |
| Peaks | Render VRAM 6,864 MiB, host RAM 3,251 MiB (min MemAvailable 16,751), cgroup anon 1,717 MiB, swap 1,024 MiB, 71.6 W, **69 °C** |
| Scores (480 copy) | SyncNet **0.957 at 0 ms**, identity **0.850 / 0.796**, face sharpness 116.3, noise **0.641**, flicker 0.167, yaw/pitch **12.0** / 11.0, mouth 0.026, body mean / p95 5.7 / 20.9, luma 152; 1920x1080, 30/1, 145 frames, 4.834 s |
| Comparison | Lip-sync and identity beat the bake-off's line B (0.870 at −40; 0.849 / 0.755). Yaw 12° is well under the bake-off's 22.7° on the same line (another seed and prompt) and under the 20° floor; noise misses the 0.6 objective by 0.04 |

## E16: LongCat with the wider still `cand-L0P2`, line C

| Field | Value |
|---|---|
| Config | As E15, still = `wider/cand-L0P2.png`, shot 175,800–180,640 ms, framing `close` (to route it to LongCat), seed 351188563 |
| Objective | Body p95 ≥ 25 with identity ≥ 0.70 / 0.50 and lip-sync kept (05-SELECTION §7, the test that could swap primary and fallback) |
| Output | `presenter-t6/e2e/longcat-wider-C/clips/6a82cb2e648231ec.mp4`, `contact.png` |
| Wall time | 1,965 s total (render 1,534 s) |
| Peaks | VRAM 6,864 MiB, host RAM 3,468 MiB, anon 1,960 MiB, 71.5 W, **GPU 78–85 °C for most of the render** (165 samples ≥ 80 °C) against 69 °C in E15 at the same power |
| Scores (480 copy) | **Body p95 30.65, mean 12.71**, yaw 23.2, SyncNet 0.826 at −40 ms, **identity 0.617** / 0.562, face sharpness 132.0, noise 0.575, flicker 0.132, luma 106.6 |
| Comparison | Gestures pass the floor (line C bake-off: 11.1), the grade lands in the window, but identity fails the 0.70 floor. The portrait stays LongCat's still |

## E17: S2V medium shot, line C, with the wider still, through the studio path

| Field | Value |
|---|---|
| Config | `presenter-v1` (sha256 `5aee1361…`), route `medium` → s2v; still `wider/cand-L0P2.png`; shot 175,800–180,640 ms; seed 351188563; 81 frames at 16 fps (4k+1 ≥ 78) |
| Objective | As E15, with S2V's lip-sync objective ≥ 0.85 |
| Output | `presenter-t6/e2e/s2v-medium-C/clips/b592434ecbea6179.mp4`; work `data/cache/presenter/work/b592434ecbea6179/` |
| Wall time | 3,362 s total: 300 s cooldown, encode 19 s, render 2,957 s (139–150 s per step; Task 5 E12: 130 s for 77 frames), RIFE 7 s, score 70 s |
| Peaks | Render VRAM 7,358 MiB, **host RAM 16,054 MiB (min MemAvailable 3,948 MiB)**, cgroup anon 14,151 MiB, swap 1,024 MiB, 76.7 W, 70 °C. Encode VRAM 6,050 MiB |
| Scores (480 copy) | SyncNet **0.913 at 0 ms**, identity **0.596 / 0.475**, face sharpness 152.8, noise 0.515, flicker 0.152, yaw / pitch 17.8 / 7.3, body mean / p95 8.95 / **24.96**, luma 105.4; 1920x1080, 30/1, 145 frames. Delivered 1080 clip scored directly: 0.826 at 0, identity 0.616 / 0.479 |
| Comparison | Lip-sync passes; identity fails both floors (bake-off S2V line C on the portrait: 0.777 / 0.617), so the wider still costs S2V its identity too. Body p95 sits 0.04 under the floor |

## E18: Identity across a cut (E15 → E17)

| Field | Value |
|---|---|
| Config | `render.assemble.concat_with_transitions([E15, E17], cut)` (stream copy); SFace cosine between the last detected face of E15 and the first of E17 (`presenter-t6/cut_identity.py`) |
| Output | `presenter-t6/e2e/cut/picture.mp4`: 1920x1080, 30/1, 290 frames, 9.668 s |
| Scores | Across the cut **0.408**; E15's last face vs the portrait 0.923, E17's first face vs the portrait 0.454 |
| Comparison | Fails the 0.70 floor: the wider still's face is not the portrait's. Repeated with S2V on the portrait in E19–E20 |

## E19: S2V medium shot, line C, on the portrait still (the S2V route's validation)

| Field | Value |
|---|---|
| Config | As E17 with the still = the canonical portrait (the bake-off's still); same seed 351188563 and prompt, so the conditioning was reused (no encode) and only the still differs from E17 |
| Objective | As E17 |
| Output | `presenter-t6/e2e/s2v-medium-C-portrait/clips/11ffb4971f65e5df.mp4`; work `data/cache/presenter/work/11ffb4971f65e5df/` |
| Wall time | 3,262 s total: 300 s cooldown, render 2,874 s (139–142 s per step), RIFE, score |
| Peaks | VRAM 7,358 MiB, **host RAM 16,170 MiB (min MemAvailable 3,832 MiB)**, cgroup anon 14,456 MiB, swap 846 MiB, 66.6 W, 70 °C |
| Scores (480 copy) | SyncNet **0.913 at 0 ms**, identity **0.787 / 0.672**, face sharpness 120.4, noise 0.648, flicker 0.148, yaw / pitch 13.2 / 11.3, body mean / p95 **10.38 / 34.15**, luma 154.6; 1920x1080, 30/1, 145 frames, 4.834 s, no audio |
| Comparison | Every lip-sync, identity, gesture, sharpness and flicker floor passes (bake-off S2V line C: 0.783 at +40, 0.777 / 0.617, p95 35.1); noise misses the 0.6 objective by 0.05; yaw (13°) and luma are S2V's and the portrait's known misses |

## E20: Identity across a cut (E15 → E19)

| Field | Value |
|---|---|
| Config | As E18 with E19 in place of E17 |
| Output | `presenter-t6/e2e/cut-portrait/picture.mp4`: 1920x1080, 30/1, 290 frames, 9.668 s (stream copy) |
| Scores | Across the cut **0.672**; E15's last face vs the portrait 0.923; E19's first face vs the portrait 0.682, frames 3 / 6 / 15 / 30 / 60: 0.735 / 0.716 / 0.773 / 0.837 / 0.898 |
| Comparison | Above the 0.50 minimum floor and SFace's 0.363 same-person threshold, 0.03 under the 0.70 mean floor. S2V's opening frames are its least like the portrait; the face settles within half a second |

## E21: The final video's shots (Task 7), through the studio path

| Field | Value |
|---|---|
| Config | `renderers/presenter-v1.yaml` (sha256 `5aee1361…`), unchanged; still = the canonical portrait for every shot; autotest-EP01 narration 51,100–72,240 ms in 6 shots alternating `medium` → S2V and `close` → LongCat (07-VALIDATION §1); seeds 822623828, 923321565, 1776051030, 1200030401, 1626570868, 1656694827 (from the shots); `scripts/presenter_validate.py` → `stages.media._present`, invocation *k* passing shots 0..*k* so exactly one new shot renders each time (`data/reference/final/render_all.sh`); shot 6 is E15's clip by its cache key (`4beafccc4b4086bb`), reused byte for byte |
| Objective | A 20–25 s, 5–7 shot presenter video of the reference's shape, every shot meeting its Critical floors |
| Output | `data/reference/final/clips/*.mp4`, `presenter.json`, `lipsync.json`, `identity.json`; work `data/cache/presenter/work/{63dd3bac4c69ec16,b5b87b42979ace2c,a863592c106ec68f,bfdad17478308cb0,d6efb23529deddfb}/` |
| Wall time | 10,603 s for the five new shots (22:27:58 → 01:24:41): 1,923 / 2,068 / 3,341 / 1,169 / 1,915 s per shot including the 300 s cooldown, RIFE and the 480 score; renders 1,513 (S2V 45 fr), 1,594 (LongCat 2 seg), 2,937 (S2V 77 fr), 746 (LongCat 1 seg), 1,497 s (S2V 45 fr). 639 s per output s (S2V 723, LongCat 508) |
| Peaks | VRAM ≤ 7,006 MiB; host RAM ≤ 15,638 MiB, min MemAvailable 4,364 MiB, cgroup anon ≤ 14,075 MiB (all S2V shot 3); GPU ≤ 72 °C, render means 64.1–65.7 °C; the 10 s temperature watchdog (`gpu_watch.sh`, alert ≥ 84, kill on two ≥ 90) logged 1,208 samples, max 71 °C, no alert; no guard kill; venvs and checkouts unchanged (`state-task7-before/after.txt`) |
| Scores (480 copy) | SyncNet 0.800 / 0.947 / 1.000 / 1.000 / 0.889 (+40 ms) / 0.957, otherwise 0 ms; identity mean 0.754–0.850, min 0.572–0.796; yaw 12.8 / **22.2** / 13.8 / **23.4** / 15.0 / 12.0°; body p95 38.6 / 32.2 / 26.1 / 29.0 / 26.1 / 20.9; face sharpness 114–142; noise 0.563–0.641; flicker 0.136–0.203; luma 152–154; face 122–132 px at 480 (276–296 at 1080). Every clip 1920x1080, 30/1, yuv420p, exactly its frame count |
| Comparison | The two new LongCat shots pass yaw (22–23°) and gestures (p95 32, 29), both of which E15 missed with another seed and span; S2V matches E19 (yaw 13–15°, p95 26–39). Every shot clears the lip-sync and identity floors |

## E22: The master, its validation and the comparison (Task 7)

| Field | Value |
|---|---|
| Config | `render.assemble.concat_with_transitions` (all cuts, ungraded: stream copy) of E21's six clips; narration span at 48 kHz; `mix_audio(…, room_tone_db=-60)`; `mux` (`data/reference/final/assemble.py`). Scored with `video_quality_score.py`: each delivered 1080 clip as is; each shot cut back out of the master at 480 with the master's AAC audio; the whole master at 480; identity across each cut with `presenter-t6/cut_identity.py` (`score_all.sh`, every run under the guard with a 60 s cooldown) |
| Objective | A 1920x1080/30 H.264 master with audio, validated per metric against 01-REFERENCE §7, and a side-by-side with the reference |
| Output | `data/reference/final/master.mp4` (634 frames, 21.134 s, AAC 48 kHz, −13.9 LUFS); `data/reference/compare-final.mp4`, `data/reference/compare-final-contact.png`; scores `data/reference/scores/t7-shot{0..5}-at1080.json`, `t7-master-shot{0..5}.json`, `t7-master.json`; cuts `data/reference/final/logs/cut-{0..4}.json` |
| Wall time | scoring ≈ 28 min (17 runs of 5–124 s plus cooldowns); comparison 5 s |
| Peaks | scorer ≤ 2,816 MiB VRAM, ≥ 13,317 MiB MemAvailable, ≤ 61 °C |
| Scores | Shots cut back out of the master score identically to the clips (picture stream-copied; SyncNet confidence and offset unchanged, `similarity_in_sync` within 0.004), so A/V sync holds after the cut. Whole master: SyncNet 0.903 at 0, identity 0.814 / 0.566, luma / contrast / saturation 153.1 / 71.0 / 0.299, flicker 0.164, noise 0.610, body 9.3 / 27.4, camera 0.011 px/s, blinks 8.5 /min. Cut identity 0.922 / **0.582** / 0.821 / **0.534** / 0.946 (both LongCat → S2V cuts under 0.70). Cut scene scores 0.016 / 0.213 / 0.039 / 0.230 / 0.016 (reference 0.33–0.48). 1080-as-is SyncNet 0.500 / 0.842 / 0.905 / 1.000 / 0.778 / 0.783 |
| Comparison | Lip-sync, identity, mouth, flicker, sharpness, noise floor, format and length pass; misses: luma and contrast (high-key), camera (locked off), angle change at cuts (identical framing), face px at 1080 (276–296 < 300), yaw on 4 of 6 shots, gestures and body mean on E15, cut identity on LongCat → S2V, S2V cost 723 s/s. 07-VALIDATION §3 |

## E23: A low-key grade through the studio's V-4 edit grade (the one luma experiment)

| Field | Value |
|---|---|
| Config | One 33³ `.cube` LUT fitted on the master's own frames to the scorer's luma 95 / contrast 48 / saturation 0.25: Y′ = 0.70·Y − 12.7, Cb/Cr × 0.58 (10% of channel values clip at 0); applied by `concat_with_transitions(lut=…, graded=all)` exactly as a channel `grade.cube` would be, muxed with the same mix (`data/reference/final/grade_fit.py`, `assemble_graded.py`, `score_graded.sh`) |
| Objective | Luma into 50–120 (target ±20% of 83) without any Critical metric dropping under its floor |
| Output | `data/reference/final/t7-lowkey.cube`, `master_graded.mp4`; scores `t7-graded-shot{0..5}.json`, `t7-graded-master.json` |
| Wall time | fit 81 s (CPU); cut 1 min; scoring ≈ 15 min (7 runs) |
| Peaks | scorer ≤ 1,476 MiB VRAM, ≥ 13,968 MiB MemAvailable, ≤ 59 °C |
| Scores | Whole: luma / contrast / saturation **93.6 / 47.9 / 0.258**, identity 0.752 / 0.543, SyncNet 0.871 at 0, face sharpness 54.9, noise 0.461, flicker 0.114. Per shot: identity mean **0.691** / 0.774 / 0.740 / 0.724 / 0.745 / 0.784; SyncNet 0.700 / 0.895 / 0.952 / 1.000 / 0.889 / 0.913; face sharpness 51–64 |
| Comparison | Grade metrics land inside target, but shot 1's identity falls under the 0.70 Critical floor and face sharpness under its 80 floor; by eye it is an under-exposed copy of the same flat light. **Not adopted**; the master stays ungraded |

## E24: A mouth-interior metric, calibrated on the reference and the Task 7 master (Task 8)

| Field | Value |
|---|---|
| Config | `scripts/video_quality_score.py` `mouth_detail` (08-MOUTH §2): on frames whose inner-lip gap is ≥ 0.05 face heights, the lower face resized so the face box is 256 px, then the mean absolute horizontal second difference (2 px step) inside the inner-lip polygon (DWPose points 60–67), x100 over the median luma of the lower-face skin. An interior more than half darker than 0.45 × skin is an open oral gap: counted, not scored. `rel_mean` divides by the skin's own second difference instead. Inputs exactly as the scorer sees them (`normalise`, DWPose, s3fd), dumped once per clip (`data/reference/mouth/dump.py`) and scored by the scorer's own functions (`calib.py`) |
| Objective | A number that separates the open mouths the operator called "empty" (a flat white, grey or cyan blob) from mouths with separate teeth, normalised for face size and exposure, with a reference band, a floor and a target |
| Output | `data/reference/mouth/calib-480.json`; `labels.py` (18 empty, 16 good and 5 dark-gap frames, labelled by eye on a tile of every 4th open-mouth frame before any score was computed); `calib-worst-best.png` |
| Wall time | dump 165 s for 10 clips after a 60 s cooldown; scoring seconds (CPU) |
| Peaks | 1,004 MiB VRAM, 4,420 MiB host RAM, 61 °C |
| Scores | Reference shots 1 / 2 / 5 / 6: mean **9.19 / 7.96 / 13.97 / 7.03**, p10 7.73 / 5.92 / 13.25 / 5.67. Master shots 1–6 (the studio's 480 copies): **5.95** / **6.54** / **5.67** / 8.79 / **5.58** / 8.15 (S2V 1, 3, 5; LongCat 2, 4, 6), p10 4.38 / 4.58 / 4.86 / 6.83 / 4.53 / 6.53. Labelled frames: empty 5.43 (4.40–6.91), good 8.12 (5.43–11.09), AUC 0.93; all 5 dark gaps classed as dark gaps. Three iterations: (1) interior luma std, p90–p10 range, dark fraction and Laplacian variance did not separate the labels (AUC 0.43–0.55: the lip edges dominate); (2) the horizontal second difference did (0.93); (3) dividing it by the skin's own second difference (`rel`) kept AUC 0.90 and was nearly blind to an unsharp mask (+6% against +27–45%), but scored the cyan blobs of shot 3 at 1.7–2.1, inside the reference's 1.8–2.9, so it is reported as a check and not used as the metric |
| Comparison | The five lowest frames are flat white or grey bands and a smooth tongue; the five highest show separate teeth (`calib-worst-best.png`), so the ranking matches the eye. The operator's 10–10.5 s window (shot 3, cyan blob) scores 4.6–7.0. His 1.5–2.0 s window is shot 1's dark "o" (5 dark-gap frames) and then a blob at an inner-lip gap of 0.044, under the open-mouth threshold; the shot is caught by its mean (5.95). Floor mean ≥ 6.5 and p10 ≥ 5.0, target ≥ 7.0 / 5.6 (01-REFERENCE §7). Master before: shots 1, 2, 3 and 5 under the floor (shot 2 on p10 only), 4 and 6 at target |

## E25: Where the detail goes: the post chain stage by stage (no new render)

| Field | Value |
|---|---|
| Config | Shots 1, 3, 5 (S2V) and 2 (LongCat, control) of the Task 7 master; every stage from the cached work folder, trimmed to the shot: the model's PNGs (lossless), `frames.mp4` (crf 12), + delay, + `hqdn3d` (`native.mp4`), + RIFE 4.25 (`retimed.mp4`), the delivered 1080 clip scored as is and as the studio's 480 copy (`scored.mp4`). The last stage split by re-running it: lanczos 1080 at crf 0, 12 and 18 (veryfast; crf 18 reproduces the delivered clips frame for frame, framemd5), each then the 480 copy (`final_variants.sh`) |
| Objective | Find where the mouth detail is lost before choosing a fix |
| Output | `data/reference/mouth/calib-ablation.json`, `calib-variants.json`, `ablation/`, `raw-vs-final.png` |
| Wall time | dumps 495 s and 373 s (60 s cooldowns); clips 23 s (CPU) |
| Peaks | ≤ 2,266 MiB VRAM, ≤ 6,650 MiB host RAM, ≤ 62 °C |
| Scores | `mouth_detail.mean`, raw (crf 12) → RIFE → 480 copy: shot 1 **7.04** → 6.35 → 5.95; shot 3 7.13 → 6.21 → 5.67; shot 5 7.03 → 6.14 → 5.58; LongCat shot 2 **9.32** → 8.25 → 6.54. Lossless PNGs, the delay and `hqdn3d` each move it by ≤ 0.3, in no consistent direction (noise). RIFE costs 7–12% (16 → 30 fps: 135 of 146 S2V frames are interpolated); lanczos to 1080 and back to 480 a further 6–9% on S2V and 21% on LongCat, of which the crf 18 encode is ≤ 0.6 (crf 0: 6.04 / 6.06 / 5.76 / 7.17). The 1080 clip scored as is: 6.28 / 6.18 / 6.19 / 7.69. `rel_mean` falls in the same places (S2V 1.37–1.89 → 1.21–1.60) |
| Comparison | The post chain costs 15–30%, in interpolation and resampling, not in the denoise. But S2V's own frames already sit at the reference's lowest shot (7.0) and contain the blobs and flat bands (`raw-vs-final.png`). A post-chain fix can at best give back the raw number: at the target, not in the reference band's middle |

## E26: Post-chain candidates (a): RIFE at flow scale 2, a lower crf, an unsharp mask

| Field | Value |
|---|---|
| Config | From the same cached clips: (a1) RIFE 4.25 with upstream's `scale` 2 (flow pyramid 8/4/2/1/0.5; `rife_exp.py`, `scripts/rife_run.py` plus that one argument), then the unchanged tail; (a2) the tail at crf 12 instead of 18; (a3) `unsharp=5:5:0.6:5:5:0` (luma) after RIFE |
| Objective | Recover the post chain's loss (E25) without a render: mouth_detail ≥ 6.5 on the S2V shots, with `rel_mean` rising too |
| Output | `data/reference/mouth/ablation/s*_{rife2,up_crf12vf,usm}*`, `calib-variants.json`, `usm-check.png` |
| Wall time | RIFE 8–13 s per shot (10 s cooldown each); encodes seconds; dumps with a 60 s cooldown |
| Peaks | RIFE 1,198 MiB VRAM, ≤ 3,500 MiB host RAM, ≤ 53 °C |
| Scores | mouth_detail mean (rel_mean), shots 1 / 3 / 5 / 2, against delivered 5.95 (1.21) / 5.67 (1.52) / 5.58 (1.60) / 6.54 (1.54): (a1) **5.28 / 5.25 / 5.09 / 6.01**, rel 1.13 / 1.47 / 1.49 / 1.49; (a2) 6.01 / 5.77 / 5.66 / 6.81, rel 1.19 / 1.53 / 1.59 / 1.62; (a3) **7.53 / 7.66 / 7.41 / 9.51**, rel 1.21 / 1.62 / 1.69 / 1.71 |
| Comparison | None adopted. (a1) loses detail everywhere. (a2) is within ±0.1 on the S2V shots that fail. (a3) passes the floor on the number, but its `rel_mean` barely moves (+0.00 to +0.17), and by eye the blobs stay blobs with crisper edges (`usm-check.png`): it sharpens the picture, it does not fill the mouth. No full scoring was run, as none met its own objective |

## E27: Candidate (b): S2V at 1280x720, a two-step probe on shot 3 (rejected, stopped)

| Field | Value |
|---|---|
| Config | Shot 3's own render graph (`work/a863592c106ec68f/render.workflow.json`: same seed 1776051030, line, portrait, cached conditioning, 77 frames, uni_pc, cfg 6, shift 8) with `WanSoundImageToVideo` at 1280x720 and 2 steps instead of 20 (`data/reference/mouth/s2v720/probe.workflow.json`); the S2V venv and ComfyUI checkout at f99de88, unchanged; `run_capped.sh` (17G, swap 1G, kill < 2,500 MiB, 300 s cooldown) and the 10 s temperature watchdog (`gpu-watch.csv`) |
| Objective | Measure peak VRAM, host RAM, disk reads and s/step for one 720p S2V chunk before any full render; go on to a full shot-3 render only if it fits |
| Output | `data/reference/mouth/s2v720/s2v720-probe.{log,gpu.csv,watch.log,peaks.txt}`; no frames |
| Wall time | 1,788 s, of which 1,690 s sampling step 1 of 2 without finishing it (the 480 render's step 1 took 243 s, later steps about 140 s); stopped by hand |
| Peaks | VRAM **7,830 MiB** from the first step on (the 8,151 MiB card less ComfyUI's 1 GB reserve is exceeded: the rest spills to shared system memory), GPU at 94–100% busy but **32 W** (480: 65–87 W), 67 °C; host RAM 16,697 MiB used, **min MemAvailable 3,305 MiB** (0.8 GB above the kill line), cgroup anon 14,234 MiB, swap 1,024 MiB (the cap's whole allowance); disk reads ≤ 446 MB/s for under 75 s while the weights loaded, then none |
| Scores | none (no frames) |
| Comparison | Rejected: no weight streaming from disk and no OOM, but the activations do not fit the card. The weights were already fully offloaded at 480 (13,515 MB offloaded, 0 loaded), so the larger latents push the working set into WDDM's shared memory and the GPU starves (32 W at 100% busy). At ≥ 28 min per step, 20 steps on a 4.6 s shot is ≥ 9.3 h (≥ 7,300 s per output second against the 600 budget, and 10x S2V's 723), with the host 0.8 GB from the guard's kill line and swap full. Not forced |

## E28: Candidate (c): a face or mouth restoration pass: licence review (not run)

| Field | Value |
|---|---|
| Config | Licences read 2026-11-23 for the per-frame face restorers named in the task and one video restorer: CodeFormer, GPEN, GFPGAN v1.4, RestoreFormer++, SeedVR2 |
| Objective | A restorer whose code and weights both allow commercial use, under 2 GB of weights, that could be tried without touching the existing venvs |
| Output | this entry; 08-MOUTH §4.3 |
| Scores | none |
| Comparison | **CodeFormer**: S-Lab License 1.0, non-commercial (the task forbids it). **GPEN** (yangxy/GPEN): the README says the author "had to take it down due to commercial issues" and the released models are "not our best model due to commercial issues"; no commercial grant. **GFPGAN v1.4**: Apache-2.0 for the repository, but its LICENSE lists third-party parts under the NVIDIA Source Code License-NC (StyleGAN2, "non-commercially … research or evaluation purposes only") and CC BY-NC-SA 4.0 (DFDNet); the weights are trained on FFHQ (CC BY-NC-SA 4.0), and its default paste-back uses facexlib's face-parsing net, trained on CelebAMask-HQ, the dataset whose weights `licenses.yaml` already forbids (`musetalk-face-parse-bisenet`). 05-SELECTION already ruled GFPGAN and CodeFormer out. **RestoreFormer++**: code Apache-2.0, but the weights are a Google Drive link with no licence of their own, trained on FFHQ (CC BY-NC-SA 4.0). **SeedVR2** (Apache-2.0 card and repo, a video model, so temporally consistent; 05-SELECTION §8 row 6) is the one licence-clean option, but its smallest checkpoint is 3.39 GB (`seedvr2_ema_3b_fp8_e4m3fn`, plus a 0.50 GB VAE; numz/SeedVR2_comfyUI), over the task's 2 GB limit, so it needs the operator. None was downloaded or run. Per-frame restorers also redraw teeth independently on each frame, the flicker the task warns about |

## E29: Candidate (d): shot 3 through LongCat instead of S2V (the route, nothing else)

Why this candidate, written before the render. After E25–E28 the mouth is lost mainly inside S2V
itself, and the two generation-side fixes the task named are out (720p does not fit the card;
no restorer has a clean licence under 2 GB). LongCat is already installed, licensed and in the
pipeline (Task 5's primary model), and its own frames carry more mouth: raw 9.32 against S2V's
7.0 (E25), with master shots 4 and 6 at the target. It is **cheaper**: 457–508 s per output second
in Task 7 against S2V's 723, and ≤ 4.7 GB of host RAM against 15.6 GB, which is also the safer
load on a host that has crashed under sustained pressure. It is a one-line route change in a new
config, no download, no venv. The risk is the reason S2V got medium shots: gestures (LongCat body
p95 11–21 in Task 5 and E15, but 32 and 29 on the two new LongCat shots in Task 7), plus LongCat's
own shot 2, which misses the mouth p10 floor (4.58). So it is measured, not assumed.

| Field | Value |
|---|---|
| Config | `presenter-v1` with only `route.medium` → longcat (`data/reference/mouth/route_exp.py`, the studio's own `Presenter`, `finish` and 480 scorer); shot 3 of the master (58,000–62,600 ms, "That water supplies the locks and the channels the ships sail through."), the canonical portrait, its own `lips/002.wav`, seed 1776051030 (the shot's), presenter_validate's prompt; LongCat 832x480, 25 fps, 8 steps, 2 segments; 2-frame delay, `hqdn3d`, RIFE, lanczos 1080, crf 18 |
| Objective | Shot 3's mouth_detail ≥ 6.5 mean / ≥ 5.0 p10, toward the target 7.0 / 5.6, with `rel_mean` rising, and every Critical floor held: SyncNet ≥ 0.60 at ≤ 80 ms, identity ≥ 0.70 / 0.50, face sharpness ≥ 80, flicker ≤ 0.6, noise ≤ 1.0, gestures p95 ≥ 25 |
| Output | `data/reference/mouth/exp/t8-longcat-shot2.mp4` (1920x1080, 30/1, 138 frames); work `data/cache/presenter/work/t8-longcat-shot2/` (score.json, record.json); `data/reference/mouth/e29-shot3-tile.png` (S2V on top, LongCat below, the same seven instants); log `exp/route-shot2.log` |
| Wall time | 1,976 s total: 300 s cooldown, render 1,604 s (2 segments, 94–104 s per step; S2V took 2,937 s for this shot), RIFE, score. A first start was stopped during its cooldown while the GPU sat in a stuck state after E27 (08-MOUTH §4.2) |
| Peaks | VRAM 6,864 MiB, host RAM 4,035 MiB used (min MemAvailable 15,967 MiB; S2V: 15,638 / 4,364), cgroup anon 1,716 MiB, swap 1,024 MiB, 66 W; **GPU 84 °C peak (one watchdog alert at 09:55:32), 72.8 °C mean**, no kill; disk reads > 300 MB/s in 5 samples while loading |
| Scores (480 copy) | **mouth_detail 8.44 / p10 6.51 / rel 2.12** (S2V shot 3: 5.67 / 4.86 / 1.52; 59 open frames, 15 dark gaps, 44 scored). SyncNet **1.000 at 0 ms** (S2V 1.000 / 0); identity **0.841 / 0.727** (0.799 / 0.687); face sharpness 115.4 (125.3); noise 0.616 (0.563); flicker 0.144 (0.180); body mean / p95 **13.9 / 49.7** (9.5 / 26.1); yaw / pitch **28.2** / 10.6° (13.8 / 11.2); mouth activity 0.0296 (0.0287); frame sharpness 109.8 (104.3); luma 152.8 |
| Comparison | Passes its objective and every Critical floor, and lands at the target (7.0 / 5.6) with `rel_mean` rising by the same 40%, so the gain is the mouth, not sharpness. By eye (`e29-shot3-tile.png`): separate teeth and a tongue where S2V had a flat white band, and at 3.35–3.6 s (the operator's 10–10.5 s) teeth where S2V had the cyan blob. It also passes yaw (28° against the 20° floor, which S2V missed on every shot) and doubles the gesture p95. Costs: face sharpness −10 (still above the 100 target), noise +0.05 (over the 0.6 objective, under the 1.0 floor). Taken forward as `presenter-v1.1` (route `medium` → longcat) to the whole-master check, E30, which it did not pass |

## E30: The six-shot master under presenter-v1.1 (the route change, re-validated)

| Field | Value |
|---|---|
| Config | `renderers/presenter-v1.1.yaml` (sha256 `3e008471…`; v1 plus `route.medium: longcat`, same `seed_salt`, so every shot keeps its seed); the Task 7 shot list, still, lines and prompt through `scripts/presenter_validate.py --config presenter-v1.1` → `stages.media._present` (`data/reference/final-v2/render_all.sh`). New cache keys for all six shots (`keys.py`, which reproduces v1's six keys exactly). Only shots 1 and 5 were rendered; the raw frames of shots 2, 4, 6 (v1's LongCat renders) and 3 (E29) were placed in the new work folders, after checking that v1.1 submits the identical LongCat graph for each (bar the output prefix); the post chain and the 480 score re-ran on all six. Cut and mixed by the studio's code as in Task 7 (`final-v2/assemble.py`). Before scores: the Task 7 shots' own 480 copies through the same scorer version (`score_all.sh`) |
| Objective | Every shot's mouth at the floor (6.5 / 5.0) or better, every Critical floor held per shot, identity across each cut kept |
| Output | `data/reference/final-v2/master.mp4` (1920x1080, 30/1, 634 frames, 21.135 s, AAC 48 kHz), `clips/`, `presenter.json`; scores `data/reference/scores/t8-{before,after}-shot{0..5}.json`, `t8-{before,after}-master.json`; cuts `final-v2/logs/cut-{0..4}.json`; `final-v2/mouth-before-after.png`; `data/reference/compare-mouth.mp4` |
| Wall time | shot 1 1,357 s (render 879 s), shot 5 1,288 s (render 824 s), reused shots 127–158 s each (RIFE + score); scoring ≈ 20 min |
| Peaks | VRAM 6,862 MiB; host RAM ≤ 3,673 MiB used (min MemAvailable 16,329 MiB); GPU 84 °C peak and 76.6 °C mean on shot 1 (one watchdog alert, 85 °C at 10:39:20), 70 / 66.0 °C on shot 5; no kill, no 10-minute cooldown due (means ≤ 82 °C); host up throughout |
| Scores (480 copy, before → after) | **mouth_detail** shot 1 5.90 → **6.92** (p10 4.51 → 5.73), shot 3 5.62 → **8.68** (4.83 → 6.69), shot 5 5.54 → **7.29** (4.61 → 6.29); unchanged LongCat shots 2 / 4 / 6: 6.58 → 6.40, 8.46 → 8.39, 7.66 → 7.88 (re-run noise); whole master 6.52 / 4.75 → **7.64 / 5.77**, rel 1.71 → 2.03. SyncNet unchanged or better on every shot (shot 1 0.800 → 1.000; shot 5 0.889 at +40 → 0.889 at 0). Identity mean/min shot 1 0.754/0.572 → 0.859/0.805, shot 3 0.799/0.687 → 0.838/0.722, shot 5 0.818/0.605 → 0.826/0.768; whole 0.814/0.566 → 0.837/0.720. **Cut identity 0.922 / 0.582 / 0.821 / 0.534 / 0.946 → 0.888 / 0.851 / 0.846 / 0.847 / 0.893** (all ≥ 0.70 for the first time). Flicker 0.132–0.170 (better on every changed shot); noise 0.607–0.643; face sharpness 102.4–118.3 (shot 5 127.3 → 102.4). **Gestures body p95: shot 1 38.6 → 13.1, shot 5 26.1 → 14.1 (floor 25)**, shot 3 26.1 → 50.6; body mean shots 1 and 5 5.5 and 5.9 (High floor 8). Yaw shot 3 13.8 → 26.1°, shots 1 / 5 unchanged (13.4 / 15.3°). Whole master: body p95 27.4 → 28.7, yaw 20.3 → 21.6°, blinks 8.5 → 22.7 /min, luma 153 unchanged |
| Comparison | The mouth is fixed: by eye at every flagged instant (`mouth-before-after.png`: separate teeth at 1.75 s, 10.25 s and 10.5 s where the blobs were) and by the metric (whole master at the target; every medium shot over the floor, two at the target, shot 1 0.08 under the target mean). It also clears the LongCat → S2V cut-identity miss of Task 7. But LongCat's hands stay down on the two short medium shots (2.7 s and 2.6 s, one segment each): **the gesture floor fails on shots 1 and 5**, which S2V passed. Shot 2 (a close-up, not changed) sits at the mouth floor before and after (6.58 / 5.01 and 6.40 / 4.58 from the same raw frames: the measure's run-to-run noise). Under the task's rule, a candidate that takes a Critical metric under its floor is **not adopted**: presenter-v1 stays the pipeline, presenter-v1.1 is left for the operator |

## Task 9 entries (2026-11-23): a livelier presenter (10-LIVELY.md)

## E31: Timed acting direction in the prompt (B), three single-segment shots

Objective, written before the render. Only the positive prompt changes: same still (the canonical
portrait), line, seed, config and post chain as the baseline clip of that shot. "Static camera" and
the "natural head movement, blinking …" boilerplate are replaced by a sequence of visible actions
with end points tied to the line's emphasis words (from EP01's `alignment.json`), a CHARACTER
ACTING line (gaze, breath, irregular blinks) and "Steady framing" (the camera stays locked in
generation; camera life is added in post, step A). Pass, per shot: **head yaw ≥ 20°** and
**body p95 ≥ 25 px/s**, with every other floor held (SyncNet ≥ 0.60 at ≤ 80 ms, identity ≥ 0.70 /
0.50, mouth_detail ≥ 6.5 / p10 ≥ 5.0, face sharpness ≥ 80, flicker ≤ 0.6, noise ≤ 1.0, mouth
activity ≥ 0.015). Shots: (1) shot 1 on LongCat (the v1.1 medium route; baseline E30: yaw 13.4°,
body p95 13.1), the test of whether acting direction removes the v1.1 trade-off; (2) shot 4 on
LongCat (close; baseline Task 7: 23.4°, 29.0); (3) shot 1 on S2V (v1 medium; baseline 12.8°, 38.6).
One render per variant (n = 1, same seed), so a difference is a prompt effect plus seed-path noise.

| Field | Value |
|---|---|
| Config | `data/reference/lively/prompt_exp.py <shot> <renderer> p1`: the studio's own `Presenter` with presenter-v1's config, only `route.<framing>` and that renderer's `prompt` replaced (`prompts.json`, variant `p1`: presenter_validate's PROMPT, then "Sequence of events: from 0 to 1 second, as she says "Gatun", she turns her head a little to her left … on the word "larger" she raises her right hand … settling back with a slight smile.", then a CHARACTER ACTING line and "Exactly one woman throughout. Steady framing, photographic, 35mm lens, soft window light."). Same still, line (`final/lips/00i.wav`), seed (the shot's), post chain, guard and 480 scoring as the baselines. Baselines: E30's v1.1 shot 1 (LongCat medium), Task 7's shot 4 (LongCat close; E30 re-score), Task 7's shot 1 (S2V), all `data/reference/scores/t8-{after,before}-shot*.json` |
| Output | `data/reference/lively/exp/t9-p1-{longcat-shot0,longcat-shot3,s2v-shot0}.mp4`; work `data/cache/presenter/work/t9-p1-*/`; strips `lively/e31-*-strip.png`; mouth tile `lively/e31-shot0-mouth.png` |
| Wall time | LongCat shot 1 1,329 s (render 825 s), shot 4 1,307 s (render 819 s), S2V shot 1 2,296 s (render 1,799 s), each with the 300 s cooldown, RIFE and the score |
| Peaks | LongCat VRAM 6,862 MiB, host RAM ≤ 3,238 MiB, GPU 69–70 °C; S2V VRAM 5,616 MiB, host RAM 14,380 MiB (min MemAvailable 5,622), GPU 74 °C; no watchdog alert, no kill; the power cap read 50 W |
| Scores (480 copy, baseline → p1) | **LongCat shot 1 (medium): body p95 13.1 → 38.8, body mean 5.5 → 13.8, yaw 13.3 → 28.1°**, pitch 10.5 → 9.5°, mouth_detail 6.92 / 5.73 → **5.54 / 3.97** (rel 2.08 → 1.48; 30 → 17 open frames), SyncNet 1.000 / 0 → 1.000 / 0, identity 0.859 / 0.805 → 0.821 / 0.750, face sharpness 118.3 → 111.3, flicker 0.170 → 0.160, noise 0.635 → 0.634, mouth activity 0.0232 → 0.0236, blinks 22 → 66 /min. **LongCat shot 4 (close)**: body p95 28.8 → 28.6, yaw 25.8 → 24.7°, **pitch 12.5 → 24.9°**, mouth 8.39 / 6.22 → 6.67 / 5.64, SyncNet 1.000 → 0.833 / 0, identity 0.796 / 0.728 → 0.796 / 0.688, face sharpness 115.2 → 106.6, flicker 0.132 → 0.151, noise 0.608 → 0.667, mouth activity 0.0190 → 0.0165. **S2V shot 1**: yaw 12.8 → 28.7°, body p95 38.6 → 40.1, mouth 5.90 / 4.51 → 4.59 / 3.69, SyncNet 0.800 → 0.900, identity 0.754 / 0.572 → 0.797 / 0.561, blinks 44 → 0 |
| Comparison | Acting direction works on LongCat's body and head: on the v1.1 medium shot it triples gesture p95 and doubles yaw, past both floors, with open-palm gestures and a head turn visible in the strip. S2V's yaw passes for the first time. **But it costs the mouth**: LongCat shot 1 falls under the mouth floor (5.54 / 3.97) and shot 4 loses 1.7 (still over the floor); S2V's mouth was already under it and falls further. **And a defect: shot 4 grew a caption box with garbled lettering at the bottom of the frame from 0.5 s on** (`e31-shot3-strip.png`). The prompt quoted the spoken words ("rain falls", "short"); at cfg 1.0 the negative's "subtitles" has no effect. S2V's gesture reads as a raised waving hand, not a point being made. Not adoptable as is (mouth floor, caption). Next (E33): the same timed actions with no quoted words and no mouth-closing actions (smile, pressed lips), and a line asking for clear articulation |

## E32: A post camera: reframe by framing, slow push, drift and sway (A), on the v1.1 master's frames

Objective, written before the scoring. The v1.1 master's six shots re-finished from their own retimed 30 fps clips
(no new render) with `presenter_post.camera_plan`/`camera_filter` in place of the plain upscale: close shots
framed at zoom 1.40 → 1.44 on the face (YuNet box of the clip's first frame), medium at 1.08 → 1.10, a sideways
drift of 12 px/s at 1080 (direction from the seed) and a 3 px sway at 0.23 / 0.31 Hz. Pass: **camera ≥ 2 px/s**
on every shot; **every cut a visible framing change** (ffmpeg scene score at each cut inside or above the
reference's 0.33–0.48, against v1.1's 0.03–0.06), **face ≥ 300 px at 1080 on close shots**; and the cost
measured against the same frames without the camera: face sharpness ≥ 80, mouth_detail ≥ 6.5 / 5.0 where it
was, SyncNet, identity, flicker and noise at their floors, and how much the zoom adds to body motion (it is
not a gesture).

## E33: Timed acting direction without quoted words (B, second variant)

Objective, written before the render. Variant `p2` of `prompts.json`: E31's timed actions, with the spoken
words no longer quoted ("on the stressed word" in place of "on the word "larger""), the mouth-closing actions
dropped (slight smile, pressed lips), and the acting line opening with "she articulates every word clearly, and
whenever her mouth opens her upper and lower teeth and her tongue are clearly visible". Shots 1 (medium) and 4
(close) on LongCat, same seeds. Pass: no on-screen lettering; body p95 ≥ 25 and yaw ≥ 20° held; **mouth_detail
≥ 6.5 / p10 ≥ 5.0** on both; every other floor held.

| Field (E32) | Value |
|---|---|
| Config | `data/reference/lively/camera_exp.py a1` on the six v1.1 work folders' `retimed.mp4` (`cameras.json` a1: close zoom 1.40 → 1.44, medium 1.08 → 1.10, drift 12 px/s, sway 3 px); then CPU-only sweeps (`sweep.py`, `proxy.py`: the scorer's own sharpness, flow, body and flicker formulas with YuNet boxes; within ±3 of the scorer's face sharpness on five known clips) for zoom 1.05–1.40, drift 12/16/24, zoompan vs crop on a 4x lanczos copy; variants a2 (close 1.15 → 1.165, medium 1.06 → 1.07, drift 20) and a3 (close 1.22) |
| Output | `data/reference/lively/a/{a1,a2,a3}/clip{0..5}.mp4`, `picture.mp4`, `plans.json`; a1 scores `lively/scores/a1-shot{0..5}.json`; a1 cuts `a/a1/cut-{0..4}.json`; sweeps `a/sweep/` |
| Wall time | encoding 7 s for six clips (CPU); scoring 6 × ≈ 2 min under the guard |
| Scores, a1 (480 copy; v1.1 same frames → a1) | **cut scene score 0.043 / 0.055 / 0.027 / 0.048 / 0.030 → 0.492 / 0.464 / 0.434 / 0.477 / 0.511** (reference 0.33–0.48); face px at 1080 (close) 281 → 400–413; **face sharpness close 115.2 / 114.1 / 116.9 → 56.1 / 55.0 / 56.9 (floor 80)**, medium 118.3 / 115.3 / 102.4 → 102.7 / 97.0 / 93.2; camera 0.01 → 1.99 / 4.63 / 1.62 / 3.22 / 6.09 / 4.85 (three of six under 2 for the same 12 px/s move); body p95 close 32.2 / 28.8 / 21.0 → 13.7 / 17.4 / 12.3 (hands leave the window); mouth_detail rises on every shot (e.g. 8.39 → 11.18, rel 2.47 → 3.07: a larger face in the 480 copy); flicker 0.13–0.17 → 0.31–0.44; SyncNet 0.889–1.000; identity 0.814–0.861 mean, ≥ 0.746 min; cut identity 0.912 / 0.836 / 0.802 / 0.851 / 0.866 |
| Sweep (proxy) | Face sharpness falls with zoom: 1.15 → 88–93, 1.22 → 80–82, 1.25 → 75, 1.40 → 57–63; zoompan and crop+lanczos within 3 of each other. **The scorer's camera metric is a median over the frame, and the wall is textureless**: the same measured 13–19 px/s move (phase correlation on the map) read 7.86 at zoom 1.05 and 1.07 at 1.08. At 20 px/s it read 9.0–11.7 on all six (a2). Cut scene scores: a2 0.242 / 0.251 / 0.124 / 0.220 / 0.341; a3 0.336 / 0.327 / 0.225 / 0.321 / 0.407 with face sharpness on the floor (80–82) |
| Comparison | The move works: every shot moves, no judder in the strips, cut identity ≥ 0.80. But reframing 832x480 frames runs into the face-sharpness floor: a close-up tight enough to read as a new shot (a1, cut scores at the reference) puts face sharpness at 55–57, and anything past ≈ 1.2 fails it. **Taken forward: a2** (close 1.15, medium 1.06, 20 px/s), the tightest close with margin on sharpness; its cuts are partial framing changes (0.12–0.34), not the reference's new angles. Two measurement effects to report with every camera result: the camera adds to `body_motion` (residual against a median that is either the move or zero), so gestures are judged on the same frames without the camera; and head yaw/pitch shift with the crop (the PnP focal length assumes the full frame) |

| Field (E33) | Value |
|---|---|
| Config | as E31, variant `p2` (`data/reference/lively/prompts.json`), LongCat, shots 1 and 4 |
| Output | `data/reference/lively/exp/t9-p2-longcat-shot{0,3}.mp4`; work `data/cache/presenter/work/t9-p2-longcat-shot{0,3}/`; `lively/e33-shot{0,3}-strip.png`, `e33-shot0-mouth.png` |
| Wall time | 1,323 s (render 822 s) and 1,303 s (render 812 s) |
| Peaks | VRAM 6,862 MiB; host RAM ≤ 3,202 MiB used; GPU 69 °C peak, means 65.0 and 64.7 °C; no alert |
| Scores (480 copy; baseline → p1 → **p2**) | Shot 1 (medium): body p95 13.1 → 38.8 → **35.7**, body mean 5.5 → 13.8 → **13.6**, yaw 13.3 → 28.1 → **25.3°**, pitch 10.5 → 9.5 → **8.5°**, mouth_detail 6.92 / 5.73 → 5.54 / 3.97 → **6.82 / 4.83** (rel 2.08 → 1.48 → 1.77; 20 frames scored), SyncNet 1.000 / 0 throughout, identity 0.859 / 0.805 → 0.821 / 0.750 → **0.808 / 0.713**, face sharpness 118.3 → 111.3 → 108.7, flicker 0.158, noise 0.632, mouth activity 0.0264, blinks 22 /min. Shot 4 (close): body p95 28.8 → 28.6 → **26.3**, yaw 25.8 → 24.7 → **28.2°**, pitch 12.5 → 24.9 → **22.2°**, mouth 8.39 / 6.22 → 6.67 / 5.64 → **7.25 / 6.45**, SyncNet 1.000 → 0.833 → **1.000** / 0, identity 0.796 / 0.728 → 0.796 / 0.688 → **0.754 / 0.646**, face sharpness 115.2 → 106.6 → 103.6, noise 0.608 → 0.667 → 0.607, **mouth activity 0.0190 → 0.0165 → 0.0149 (floor 0.015)** |
| Comparison | No caption box on either shot: quoting the spoken words was the cause (one cause → effect lesson: **never quote dialogue in a LongCat prompt**). Gestures and yaw hold on the medium shot (35.7, 25.3°), so timed direction does lift the v1.1 medium shot past the gesture floor. The mouth comes back most of the way (medium 6.82 mean, over the floor; **p10 4.83, 0.17 under its floor**; close 7.25 / 6.45). Remaining misses on raw-camera scoring: medium shot's pitch 8.5° (floor 10), close shot's mouth activity 0.0149 (floor 0.015, by 0.0001). n = 1 per variant. Taken to the master as presenter-v2's prompt (the best measured), with these two near-misses named, not hidden |

## E34: The six-shot master under presenter-v2 (B + A together)

Objective, written as the render started. `renderers/presenter-v2.yaml`: v1.1's route (medium → LongCat), the p2
acting template with a per-shot timed direction (`data/reference/final-v3/prompts.json`), and the a2 post camera.
Same shots, lines, still and seeds as Tasks 7 and 8. Shots 1 and 4 reuse E33's raw frames (the identical graph,
checked by `final-v3/reuse.py`); 2, 3, 5, 6 are new renders. Pass, per shot and on the whole master: head yaw ≥ 20°,
**body p95 ≥ 25 on every shot** (read on the same frames without the camera, `nocam.py`, as the camera inflates
it), camera ≥ 2 px/s, every cut a framing change, identity across cuts ≥ 0.70, lip-sync, identity,
mouth_detail 6.5 / 5.0, face sharpness 80, flicker 0.6, noise 1.0 and mouth activity 0.015 at their floors.
Against the v1 master (Task 7) and v1.1 (E30).

## E35: A "slight smile, mouth slightly open" still (E), a proposal only

Objective, written before the run. FLUX.2 klein 4B (Apache-2.0, installed, the studio's `Flux2KleinImage`)
conditioned on the canonical portrait itself, asked to change only the expression, three prompts. Pass for a
proposal: SFace identity against the portrait ≥ 0.70 (E14's wider stills: 0.61–0.72) and visible teeth by eye.
Nothing replaces or re-attests the portrait; no download.

| Field (E34) | Value |
|---|---|
| Config | `renderers/presenter-v2.yaml` (sha256 `919415fbaec78ded…`, uncommitted) through `scripts/presenter_validate.py --config presenter-v2 --prompts` → `stages.media._present` (`data/reference/final-v3/render_all.sh`); keys `final-v3/keys.txt`; shots 1 and 4 from E33's raw frames (`reuse.py`: identical graph); cut and mixed by the studio's code (`final-v3/assemble.py`). Also scored: the same frames without the camera (`nocam.py`), and the close shots re-finished at zoom 1.08 (`camera_exp.py a4`, no render) |
| Output | `data/reference/final-v3/master.mp4` (1920x1080, 30/1, 634 frames, 21.135 s, AAC; sha256 `d5ab1e0f09d8d668…`), `clips/`, `nocam/`, `presenter.json`; `data/reference/compare-lively.mp4` (v1 left, v2 right, 1920x540, 21.13 s); `data/reference/compare-lively-contact.png`; scores `data/reference/scores/t9-v2-{shot0..5,master}.json`, `lively/scores/t9-v2nocam-shot*.json`, `t9-a4-shot{1,3,5}.json`; cuts `final-v3/logs/cut-{0..4}.json`, `cut-scenes.json` |
| Wall time | new shots 2,110 / 2,109 / 1,348 / 1,980 s (renders 1,600 / 1,596 / 842 / 1,453 s); reused shots 142 and 136 s (face box, RIFE, score); scoring ≈ 25 min |
| Peaks | VRAM 6,864 MiB; host RAM ≤ 3,950 MiB used (min MemAvailable 16,052); GPU ≤ 76 °C (watchdog max 75 °C, no alert, no kill); **power up to 91.6 W on shot 6** (watchdog max 94.2 W), where every earlier render this task peaked at 50–52 W; nothing was changed |
| Scores, v1 → v1.1 → **v2** (gestures and head angles also without the camera) | **Body p95 (no camera): 38.6 / 32.2 / 26.1 / 29.0 / 26.1 / 20.9 (v1) → 35.6 / 49.9 / 66.0 / 26.2 / 16.2 / 37.0**: shots 1 and 6 pass where v1.1 (13.1) and v1 (20.9) failed; **shot 5 fails at 16.2** (v1.1 14.1). **Yaw (no camera) 25.4 / 21.2 / 29.7 / 22.9 / 20.1 / 26.7°: all six ≥ 20 for the first time** (v1: 2 of 6); delivered, with the crop: 23.2 / 18.8 / 28.4 / 50.7 / 19.0 / 25.6. Pitch (no camera) 9.7° on shot 1 (floor 10). mouth_detail delivered 5.57 / 4.91 on **shot 1 (fail)**, 7.52–9.34 / ≥ 5.58 on the rest (no camera: shot 1 6.56 / 4.57). **Face sharpness shot 4 74.3 (fail)**, others 89.0–101.4; at close zoom 1.08 shot 4 reads 86.8 and shots 2 / 6 100.5 / 99.7. Camera 7.41–11.37 px/s on every shot (v1 0.01–0.03). Cut scene scores 0.247 / 0.253 / 0.118 / 0.226 / 0.341 (v1 0.016–0.230; reference 0.33–0.48). Cut identity 0.823 / 0.844 / 0.832 / 0.792 / 0.856. SyncNet 0.887–1.000 at ≤ 40 ms; identity mean 0.763–0.848, min ≥ 0.598; flicker 0.365–0.459; noise 0.534–0.588; mouth activity 0.0180–0.0317. Whole master: body p95 27.4 → 56.9 (camera included), yaw 20.3 → 31.2°, pitch 12.0 → 20.3°, blinks 8.5 → 34.1 /min, mouth 6.52 / 4.75 → 8.20 / 5.79, face px 286 → 324 |
| Comparison | Visibly livelier (`compare-lively.mp4`, contact sheet): open-hand gestures, head turns and nods, a camera that never stops, closer framing on close shots. It does not clear every floor: shot 5's gestures (16.2, the short medium shot whose direction puts the hand low and out of frame), shot 1's mouth p10 and pitch, shot 4's face sharpness at zoom 1.15 (fixable at 1.08, at the cost of cut variety), and cut variety (four of five cuts under the reference's 0.33). **Not adopted**: presenter-v1 stays; presenter-v2 stays uncommitted for the operator |

| Field (E35) | Value |
|---|---|
| Config | `data/reference/lively/smile_stills.py` under the guard (300 s cooldown): FLUX.2 klein 4B, 4 steps, 1280x720, the canonical portrait as reference, three expression prompts |
| Output | `data/reference/lively/smile/cand-{0,1,2}.png`, `prompts.json`, `identity.json`, `faces.png` (portrait, then the three) |
| Wall time / peaks | 120 s; VRAM 7,542 MiB, host RAM 3,394 MiB used, 69 °C, 71 W |
| Scores | SFace vs the portrait: cand-0 **0.763** (slight smile, upper teeth edges), cand-1 **0.769** (open smile, both rows of teeth), cand-2 0.694 (a broad smile; under 0.70) |
| Comparison | Two candidates hold identity at 0.76–0.77 (E14's wider stills: 0.61–0.72) and show teeth. A proposal only: nothing replaced, attested or rendered with them. Using one as LongCat's start image would be a change of look (memory: re-attest) and needs the operator |

## Task 9 follow-up (2026-11-23): fixing v2's four misses (the operator: "much better"; fix the misses)

## E36: Re-framing in post only: wide / medium / close alternation, an off-centre face, zoom capped by sharpness

Objective, written before the run. No render: the v2 master's own retimed frames re-finished with a new camera
(`camera_plan` now takes a per-framing `face_x` and `drift_px_s`) and a storyboard framing per shot that
alternates three sizes (wide = the full native frame with a push, medium, close), with every zoom at or under
the level where that shot's face sharpness stays ≥ 80 (E34: shot 4 fails at 1.15, passes at 1.08). Pass: face
sharpness ≥ 80 on every shot; cut scene score ≥ 0.33 (the reference's lowest) on every cut; camera ≥ 2 px/s;
shot 1's mouth_detail back to ≥ 6.5 / p10 ≥ 5.0; every other floor held. Anything still failing goes to a
render (E37).

## E37: Shot 5 re-directed so the gesture stays at chest height (one render)

Objective, written before the render. E34's shot 5 (2.63 s, "the lake levels fall too.") was directed to lower
an open hand "in a slow downward motion", so its gesture happened at waist height, mostly below the frame (body
p95 16.2 without the camera, floor 25). Variant `p3` changes only shot 5's sequence: both hands lifted to chest
height and kept in frame, the stressed word marked by the right hand turning palm-down and sinking a little in
front of the chest, a nod at the end; the CHARACTER ACTING tail is p2's. Same seed (1626570868), still, line and
settings; LongCat, one segment. Pass: body p95 ≥ 25 without the camera, yaw ≥ 20°, pitch ≥ 10°, mouth_detail
≥ 6.5 / 5.0, and every other floor held. Peak power and temperature logged (stop and lengthen the cooldown if
> 90 W together with ≥ 84 °C).

## E38: Shot 1's mouth p10 and pitch: the camera first (no render), then a nod (one render)

Objective, written before the run. Shot 1 misses mouth p10 (E36's medium framing: 5.98 / 4.73; without any
camera 6.56 / 4.57) and pitch (9.2°; 9.7° without the camera). First, without a render: the medium framing at
a lower zoom with less drift (b8: zoom 1.03, 12 px/s) and with no drift (b9: zoom 1.08, sway only), to see
whether the move costs the mouth. Then, because pitch fails with and without the camera, one render of shot 1
with p3: p2's direction with the closing nod made explicit ("a clear nod, her chin dipping down and coming
back up"). Same seed, still, line and settings. Pass: mouth_detail ≥ 6.5 / p10 ≥ 5.0 and pitch ≥ 10° on the
delivered clip, with gestures, yaw and every other floor held.

| Field (E36) | Value |
|---|---|
| Config | `data/reference/lively/reframe_exp.py <variant> <framings>` on the v2 master's work folders (`final-v3/keys.txt`): `camera_plan` with per-framing `face_x`, `drift_px_s`, `sway_px` (new, tested). Variants b1–b7 (`cameras.json`) over two framing orders; scene scores and the CPU proxy for all, the scorer for the chosen one. **b7**: wide 1.05 → 1.07, 18 px/s, sway 5; medium 1.08, face 25% across the window (clamped by the frame edge); close 1.15, face 45% across; framings medium / close / wide / medium / wide / close |
| Output | `data/reference/lively/a/e36/<variant>/clip{0..5}.mp4`, `picture.mp4`, `plans.json`; scores `lively/scores/e36-b7-shot{0..5}.json` |
| Wall time | CPU encodes ≈ 7 s per variant; scorer 6 × ≈ 2.2 min under the guard |
| Scores | Cut scene scores (v2 0.247 / 0.253 / 0.118 / 0.226 / 0.341): b1 0.160 / 0.313 / 0.327 / 0.235 / 0.195; b2 0.332 / 0.344 / 0.144 / 0.158 / 0.205; b3 0.351 / 0.379 / 0.132 / 0.243 / 0.220; b4 0.376 / 0.196 / 0.313 / 0.208 / 0.347; **b7 0.376 / 0.248 / 0.327 / 0.267 / 0.353**. b7 by the scorer: face sharpness **100.1 / 92.2 / 101.8 / 89.5 / 94.6 / 90.4** (shot 4 at medium 1.08: 74.3 → 89.5), camera 8.40 / 9.85 / 8.64 / 10.28 / 6.75 / 10.29, SyncNet 0.889–1.000, identity mean 0.763–0.843 (min ≥ 0.614), flicker 0.352–0.467, noise 0.550–0.596; shot 1 mouth 5.98 / 4.73 and pitch 9.2° (still failing); shot 5 body p95 20.4, yaw 18.9° (wide framing, still failing; its frames are E34's) |
| Comparison | Shot 4's sharpness is fixed by framing it medium at 1.08. Three framing sizes lift the cuts (min 0.118 → 0.248; at or near the reference's 0.33 on three of five cuts: 0.376, 0.327, 0.353), but **no variant reaches 0.33 on all five within the sharpness floor**: the face sits near the frame's left edge, so a 1.03–1.15 window can move it only ≈ 10% across, and a larger zoom fails sharpness (E32). b9 (medium with no drift) reached 0.438 / 0.248 / 0.327 / 0.344 / 0.353, at the cost of a still medium camera (sway only). Taken forward: b7. Shots 1 and 5 go to E37 / E38 |

| Field (E37) | Value |
|---|---|
| Config | `prompt_exp.py 4 longcat p3` (shot 5's sequence only changed) |
| Output | `data/reference/lively/exp/t9-p3-longcat-shot4.mp4`; work `data/cache/presenter/work/t9-p3-longcat-shot4/`; `lively/e37-shot5-strip.png` |
| Wall time | 1,189 s (render 681 s) |
| Peaks | VRAM ≤ 6,864 MiB; GPU 76 °C; **power 118.2 W peak** (the highest this task; under the stop rule's 84 °C, so no stop) |
| Scores (no camera; E34 → p3) | body p95 16.2 → **17.7** (mean 7.5 → 7.8), yaw 20.1 → **19.1°**, pitch 13.5 → 14.6°, mouth 6.92 / 6.10 → 7.54 / 6.00, SyncNet 0.889 / 0 both, identity 0.817 / 0.749 → 0.824 / 0.754, face sharpness 99.9 → 100.5, mouth activity 0.0306 → 0.0286 |
| Comparison | **Fails its objective.** The hands open at hip height for under a second, then clasp at the waist (strip); "chest height" was not followed on this seed. Next (E39): one more direction for shot 5 with a single dominant action that starts high (an open hand raised beside the shoulder, brought down in a chop that stops in front of the chest) |

## E39: Shot 5 with one dominant high gesture (second attempt)

Objective, written before the render. Variant `p4`, shot 5 only: "she raises her right hand up beside her shoulder,
palm open … brings that open hand down in a firm chop in front of her chest and stops it there … hand still raised
in front of her chest … a small nod". Same seed and everything else. Pass as E37 (body p95 ≥ 25 without the camera,
yaw ≥ 20°, every other floor held). If it fails, shot 5's gesture floor is reported as not reached.

| Field (E38, part 1: the camera, no render) | Value |
|---|---|
| Output | `data/reference/lively/a/e36/{b8,b9}/clip0.mp4`; scores `lively/scores/e38-{b8,b9}-shot0.json` |
| Scores (shot 1; b7 → b8 → b9; no camera 6.56 / 4.57, pitch 9.7°) | mouth_detail 5.98 / 4.73 → 6.14 / **4.49** → 6.43 / **4.83**; pitch 9.2 → 8.3 → 8.4°; camera 8.40 → **0.22** → **0.02**; face sharpness 100.1 → 109.0 → 98.2; yaw 27.6 → 18.5 → 27.9° |
| Comparison | The camera is not what costs shot 1's mouth: with no drift at all (b9) p10 is still 4.83, and without any camera 4.57. A lower zoom and slower drift (b8) also takes the scorer's camera reading under its floor. So shot 1 needs new frames: the nod render (part 2) |

**Host crash during E38 part 2** (the shot 1 render, `t9-p3-longcat-shot0`, started 19:51:51 by the driver's
clock). Windows stopped with bugcheck 0x154 (dump `112326-14687-01.dmp`, the operator's report) during
the second of four sampling steps. The guard's last samples: 83.3 W / 74 °C, 90.8 W / 75 °C, then 15 W
(the hang), so the render peaked at **92.1 W and 77 °C** (38 samples); no watchdog alert. Earlier the same day:
an unclean shutdown with no dump at 18:47, and renders peaking at 91.6 W (E34 shot 6) and 118.2 W (E37). The
operator then switched the laptop from Performance to Balanced power mode. The partial work folder was moved
aside to `data/cache/presenter/work/t9-p3-longcat-shot0-crashed/` (no frames written), and E38 part 2 and E39
were re-run, one at a time, stopping after any render that peaks over 100 W.

| Field (E38, part 2: the nod render, re-run after the crash) | Value |
|---|---|
| Config | `prompt_exp.py 0 longcat p3` (shot 1: p2's direction with "a clear nod, her chin dipping down and coming back up") |
| Output | `data/reference/lively/exp/t9-p3-longcat-shot0.mp4`; work `data/cache/presenter/work/t9-p3-longcat-shot0/` |
| Wall time | 2,133 s (render 1,300 s: 145 s per step in Balanced mode against 86–100 s before) |
| Peaks | VRAM 6,862 MiB, host RAM 3,681 MiB used; **power 43.6 W peak, GPU 63 °C peak (56.9 °C mean)**, the first render in Balanced mode |
| Scores (no camera; E33 p2 → p3) | **pitch 9.7 → 11.0°** (pass), but body p95 35.6 → **21.1** (fail), yaw 25.4 → **17.8°** (fail), mouth 6.56 / 4.57 → 6.95 / **4.59** (p10 still under 5.0), SyncNet 1.000 / 0, identity 0.814 / 0.709 → 0.817 / 0.758, face sharpness 109.5 → 119.4 |
| Comparison | The nod fixes pitch and costs the gesture and the head turn; the mouth p10 does not move. Fails its objective. Per the operator's instruction, shot 1 is not retried: its mouth p10 (and, on the p2 frames kept for the master, its pitch) are reported as not reached |

| Field (E39, re-run after the crash) | Value |
|---|---|
| Output | `data/reference/lively/exp/t9-p4-longcat-shot4.mp4`; work `data/cache/presenter/work/t9-p4-longcat-shot4/`; `lively/e39-shot5-strip.png` |
| Wall time | 1,477 s (render 966 s) |
| Peaks | VRAM ≤ 6,864 MiB; **power 64.9 W peak, GPU 69 °C peak (61.1 °C mean)**, Balanced mode; no alert |
| Scores (no camera; E34 p2 → E37 p3 → **E39 p4**) | **body p95 16.2 → 17.7 → 35.1** (mean 7.5 → 7.8 → 11.4), mouth 6.92 / 6.10 → 7.54 / 6.00 → **7.41 / 5.45**, pitch 13.5 → 14.6 → 11.6°, **yaw 20.1 → 19.1 → 19.8°** (floor 20), SyncNet 0.889 → 0.889 → **1.000** / 0, identity 0.817 / 0.749 → 0.824 / 0.754 → 0.824 / 0.756, face sharpness 99.9 → 100.5 → 100.6, mouth activity 0.0283 |
| Comparison | **Shot 5's gestures pass**: a hand held on the chest and an open palm raised in front of it, both in frame for most of the shot (strip). Its yaw reads 19.8°, 0.2° under the floor, on the frames without the camera; shot 5 is not retried further (the operator's instruction). Taken into the v2.1 master |

## E40: The six-shot master under presenter-v2.1 (no new render)

Objective, written before the run. `renderers/presenter-v2.1.yaml` (v2 + wide routed to LongCat + the b7 camera),
the storyboard framings medium / close / wide / medium / wide / close (`final-v4/shots.txt`), p2's directions with
E39's p4 for shot 5 (`final-v4/prompts.json`). Every raw render is reused (`final-v4/reuse.py`: identical LongCat
graph for all six: E33's shots 1 and 4, E34's shots 2, 3 and 6, E39's shot 5); the post chain, camera and scoring
run through the studio path. Pass, judged per metric: every floor on every shot and on the whole master
(gestures and head angles also read without the camera), cut scene score ≥ 0.33 on every cut. Adopt v2.1 only if
all pass.

| Field (E40) | Value |
|---|---|
| Output | `data/reference/final-v4/master.mp4` (1920x1080, 30/1, 634 frames, 21.135 s, AAC), `clips/`, `nocam/`, `presenter.json`; `data/reference/compare-lively-v2.mp4` (v1 left, v2.1 right); `data/reference/compare-lively-v2-contact.png`; scores `data/reference/scores/t9-v21-{shot0..5,master}.json`, `lively/scores/t9-v21nocam-shot*.json`; cuts `final-v4/logs/cut-{0..4}.json`, `cut-scenes.json` |
| Wall time | no render: 135–150 s per shot (face box, RIFE, score), scoring ≈ 20 min |
| Peaks | RIFE and scorer only; no watchdog alert |
| Scores (delivered; no camera in brackets where the camera affects the reading) | **Gestures body p95 (no camera) 36.0 / 49.5 / 66.0 / 26.2 / 35.0 / 37.0: 6 of 6 pass** (v2: 5 of 6). **Face sharpness 99.8 / 90.7 / 103.1 / 87.6 / 94.6 / 90.2: 6 of 6** (v2: shot 4 74.3). Yaw 27.7 / 22.6 / 34.2 / 44.5 / **15.9** / 26.1 (no camera 26.3 / 20.6 / 33.7 / 26.7 / **19.6** / 26.2). Pitch **9.3** / 10.6 / 23.7 / 20.1 / 10.5 / 22.2. mouth_detail **6.10 / 4.54** / 6.97 / 5.74 / 8.30 / 5.54 / 7.32 / 6.60 / 7.76 / 6.77 / 9.13 / 7.46. SyncNet 1.000 / 0.842 / 0.952 / 1.000 / 1.000 / 0.957 at ≤ 40 ms; identity mean 0.762–0.841, min ≥ 0.619; camera 7.17–10.22 px/s; flicker 0.364–0.472; noise 0.569–0.599; mouth activity 0.0204–0.0322; face px on the close shots 333 / 328. Cuts: scene **0.376 / 0.247 / 0.327 / 0.267 / 0.375** (v2 0.247 / 0.253 / 0.118 / 0.226 / 0.341), identity across 0.838 / 0.873 / 0.845 / 0.846 / 0.890. Whole master: SyncNet 0.903 / 0, identity 0.818 / 0.590, mouth 8.04 / 5.35, face sharpness 95.0, body p95 60.5, yaw / pitch 31.9 / 18.8°, blinks 48.3 /min, flicker 0.376, noise 0.588 |
| Comparison | Two of the four misses are fixed (shot 5's gestures, shot 4's sharpness) and the cuts improve, but **not every floor passes**: shot 1's mouth p10 (4.54) and pitch (9.3°), shot 5's yaw (15.9° delivered, 19.6° without the camera), and cut variety (two of five cuts ≥ 0.33). **Not adopted**: `renderers/presenter-v2.1.yaml` stays uncommitted, presenter-v1 stays the pipeline |

## Task 9.5 (2026-11-23): per-framing stills, best-of-N seeds, SeedVR2 (11-STILLS-SEEDS-RESTORE.md)

The operator adopted presenter-v2.1 as the baseline (commit d6d9112) and approved E41–E43. All three are local and
free. Every GPU job ran one at a time under `scripts/run_capped.sh` (17G cap, kill at MemAvailable < 2,500 MiB,
300 s cooldown) through `data/reference/t95/gpu_job.sh`, which checks that the GPU is idle first, logs the peaks
to `data/reference/t95/peaks.log`, and stops all GPU work after any job over 100 W. The 10 s temperature watchdog
logged to `data/reference/t95/gpu-watch.csv`. The laptop was in Balanced mode throughout.

## E41: Per-framing smile start stills (wide / medium / close), a proposal only

Objective, written before the run. FLUX.2 klein 4B conditioned on the canonical portrait (only read) makes start
stills in three framings, each its own composition (head size and face position), with a slight smile, the
mouth slightly open and the teeth just visible, and the same person, wardrobe, room, light and "35mm lens" look.
Pass for a proposal: per framing, at least one candidate with SFace ≥ 0.70 against the portrait and teeth
visible by eye. The predicted cut scene score between the chosen framings should be ≥ 0.33 (the reference's
lowest). Nothing is rendered from them; the operator signs off first.

| Field | Value |
|---|---|
| Config | `data/reference/stills-v3/make_stills.py` (studio venv, `Flux2KleinImage`, 4 steps, 1280x720, the portrait as reference). Round 1: 3 compositions per framing. Round 2, after scoring round 1: 3 more wides and 2 closes with a gentler expression. Scored by `score_stills.py` (CPU): SFace (`identity_cosines`), YuNet face box, mouth crops, and ffmpeg's scene score at the cut of a still A → still B clip at 1920x1080 30 fps. Calibrated on the v2.1 master's five cuts: predicted 0.387 / 0.260 / 0.341 / 0.277 / 0.385 against measured 0.376 / 0.247 / 0.327 / 0.267 / 0.375 (it reads 0.010–0.014 high) |
| Output | `data/reference/stills-v3/cand-{wide-0..5,medium-0..2,close-0..4}.png`, `prompts.json`, `scores.json`, `teeth.json`, `mouths.png`, `selection.json`, **`contact.png`** (the portrait, then the best per framing, labelled), `contact-all.png` |
| Wall time / peaks | round 1: 105 s, VRAM 7,839 MiB, **61.5 W**, 69 °C, host RAM 5,344 MiB used; round 2: 62 s, 7,542 MiB, **62.7 W**, 63 °C |
| Scores | SFace / face px at 1080 / face centre x: wide-0 0.695 / 190 / 0.62; wide-1 0.657 / 200 / 0.51; wide-2 **0.728** / 250 / 0.43; wide-3 0.617 / 212 / 0.64; **wide-4 0.767 / 207 / 0.50**; wide-5 0.680 / 223 / 0.65; **medium-0 0.775 / 278 / 0.34**; medium-1 0.699 / 286 / 0.33; medium-2 0.651 / 318 / 0.39; close-0 0.663 / 532 / 0.39; close-1 0.656 / 475 / 0.42; **close-2 0.712 / 560 / 0.44**; close-3 0.716 / 503 / 0.32; close-4 0.677 / 504 / 0.47 (portrait 262 px, 0.36). Teeth visible on all fourteen (`teeth.json`). Predicted cuts for wide-4 / medium-0 / close-2: medium → close **0.515**, close → wide **0.446**, wide → medium **0.436** |
| Comparison | **Proposal met.** One candidate per framing holds identity and shows teeth, and all three predicted cuts clear 0.33; the v2.1 master's cuts are 0.247–0.376. Caveats: close-2 is 0.012 over the identity floor and shows both rows of teeth (broader than asked; close-3, 0.716 with a gentler smile, would cut from medium-0 at only 0.319); wide-2, the only round-1 wide over 0.70, had the portrait's own face size (250 px), which is why round 2 was run. **Stopped here: nothing rendered from these stills; the operator signs off on the new face first** |

## E42: Best-of-N seeds on v2.1 shot 1 (two more takes)

Objective, written before the run. Shot 1 of the v2.1 master (51.1–53.8 s, medium, the p2 direction) is rendered
again with takes 1 and 2: the same still, line, prompt and config, and only the seed changed
(`shot_seed(..., take)`, new in this task). The takes are ranked by `scripts/presenter_takes.py`, each floor judged
on its own, with gestures read from a no-camera copy. Pass: a take with mouth_detail p10 ≥ 5.0 and pitch ≥ 10°
while gestures, yaw and every other floor hold.

| Field | Value |
|---|---|
| Config | `renderers/presenter-v2.1.yaml` (committed, d6d9112) through `scripts/presenter_validate.py --config presenter-v2.1 --prompts final-v4/prompts-0.json --takes <k>` → `stages.media._present` (`data/reference/t95/seeds/run_takes.sh`). Take 0 is E40's clip, key `64cd3b3505d29ec6`, seed 822623828, which take 0 still produces. Take 1: seed 661252068, key `88ffc0a5b44b184e`; take 2: seed 663574476, key `9720bd2d9b14d50f`. No-camera copies by `t95/seeds/nocam.py`, scored by `t95/score.sh`; ranking by `t95/seeds/after.sh` |
| Output | `data/reference/t95/seeds/take{1,2}/clips/*.mp4`, `presenter.json`; strips `t95/seeds/take{1,2}-strip.png`; scores `t95/scores/e42-take{1,2}{,-nocam}.json`; `t95/seeds/ranking.md`, `ranking.json` |
| Wall time | 1,217 s and 1,200 s a take (renders 737 s and 728 s, about 1.6 min per step in Balanced mode), plus face box, RIFE and scoring |
| Peaks | renders: VRAM 6,862 MiB both; **power 69.4 W and 67.5 W**; GPU 69 °C and 70 °C; host RAM ≤ 3,301 MiB used; cgroup swap up to 996 MiB on take 1 (of the 1G allowance; no kill); scorer ≤ 33.2 W |
| Scores (take 0 → take 1 → take 2; delivered, gestures without the camera) | mouth_detail mean / p10 **6.10 / 4.54 → 10.92 / 8.77 → 8.25 / 6.94** (rel_mean 1.47 → 2.21 → 2.56; scored frames 9 → 30 → 16); pitch **9.3 → 15.8 → 23.9°**; yaw 27.7 → 25.6 → **16.4°**; gestures p95 (no camera) 36.0 → 35.6 → 44.1, mean 13.6 → 14.0 → 16.2; SyncNet 1.000 / 0 → 0.800 / 0 → 0.700 / 40 ms; identity 0.803 / 0.718 → 0.843 / 0.809 → 0.799 / 0.728; mouth activity 0.0223 → 0.0323 → 0.0229; face sharpness 99.8 → 105.4 → 97.2; camera 8.27 → 9.56 → 9.75; flicker 0.364 → 0.383 → 0.379; noise 0.599 → 0.548 → 0.576; face px at 1080 301 → 315 → 310; blinks 44.1 → 66.2 → 22.1 /min |
| Comparison | **Objective met by take 1**, which passes every floor (its weakest margin is identity mean, at 0.843 against 0.70). Take 2 fixes the mouth and pitch but misses yaw (16.4°, 25.4° without the camera). Take 0 misses mouth mean, mouth p10 and pitch. Costs of take 1: SyncNet 1.000 → 0.800 (floor 0.60, target 0.90), and 66 blinks a minute on a 2.7 s clip (presence only on short clips; 10–40 is the target on clips ≥ 10 s). By eye (strip): open-palm gestures at chest height, teeth visible, no lettering. The seed, not the prompt or the camera (E38), was what decided shot 1's mouth |

## E43: SeedVR2 3B detail restoration on v2.1 shot 1 (licence checked, downloaded, one test)

Objective, written before the run. First, verify from the primary sources that SeedVR2's weights and the runner both
allow commercial use, and stop if they do not. Download the 3B fp8 weights alone. Restore v2.1 shot 1's frames at
the settings most likely to fit 8 GB, then finish them through the shot's own v2.1 camera and score. Pass:
mouth_detail and its `rel_mean` up (not just sharpening), face sharpness up, identity ≥ its floor with no drift
from the unrestored clip, flicker ≤ 0.6. Adopt it only into a new config, and only if every floor passes. If it
does not fit or fails the guard, stop and report.

| Field | Value |
|---|---|
| Licence | ByteDance-Seed/SeedVR2-3B card: front matter `license: apache-2.0`, body "SeedVR and SeedVR2 are licensed under the Apache 2.0"; github.com/ByteDance-Seed/SeedVR LICENSE: Apache-2.0. The weights come from numz/SeedVR2_comfyUI (card `license: apache-2.0`, base_model SeedVR2-3B), whose Hub LFS sha256 equals the runner's registry hash. Runner numz/ComfyUI-SeedVR2_VideoUpscaler v2.5.23 (commit 5a4bf42, 2025-12-23): LICENSE file Apache-2.0. All read 2026-11-23 and recorded in `licenses.yaml` as `seedvr2-3b`, `verified_on: null` |
| Download | `data/models/seedvr2/download.sh`, alone (no GPU job running): `seedvr2_ema_3b_fp8_e4m3fn.safetensors` 3,391,544,696 B + `ema_vae_fp16.safetensors` 501,324,814 B = **3,892,869,510 B in 116 s**, pinned to repo revision 09ced710. Sizes checked against the Hub's LFS records; nothing re-hashed (the Hub's sha256 was written to the runner's validation cache, so it does not hash on first load). Runner venv `data/models/seedvr2/.venv` reads torch 2.11.0+cu128, diffusers and the rest from the studio venv through a `.pth`; installed into it (`uv pip --no-deps`): einops, omegaconf, antlr4-python3-runtime 4.9.3, peft, rotary_embedding_torch, opencv-python-headless, gguf, psutil |
| Config | `data/reference/t95/seedvr2/restore.sh <variant> 960 21 4`: the runner's standalone `inference_cli.py` on `work/64cd3b3505d29ec6/retimed.mp4` (E40's shot 1 after the hold, hqdn3d and RIFE: 114 frames, 832x480, 30 fps) → 1664x960 PNGs. 3B fp8, batch 21 with a 4-frame temporal overlap (7 batches), uniform batches, seed 42, lab colour correction; DiT, VAE and tensors offloaded to the CPU, BlockSwap of all 32 blocks with I/O components, VAE encode and decode tiled at 512 px with a 64 px overlap, sdpa. `finish.py` then applies v2.1's camera plan for that shot (asserted equal to the delivered clip's: medium, zoom 1.08, centre 0.5214 / 0.4657) and a no-camera copy; `t95/score.sh` scores both at 480 |
| Runs | **v1 failed**: it set `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, overriding the runner's own `backend:cudaMallocAsync`, and hit `CUDACachingAllocator.cpp:427 INTERNAL ASSERT` on the first decode tile after encode and DiT had finished (232 s, VRAM 6,228 MiB, 75.2 W, 67 °C, no OOM). **v2**, the same settings with the runner's own allocator: completed, 632 s for 114 frames (encode 127 s, DiT ≈ 100 s, decode ≈ 6.5 min; about 166 s per output second) |
| Peaks (v2) | VRAM **7,536 MiB** (of 8,151); host RAM 11,434 MiB used (min MemAvailable 8,568 MiB), cgroup anon 9,504 MiB, swap 0; **73.8 W**, 69 °C; disk reads ≤ 112 MB/s |
| Output | `data/reference/t95/seedvr2/v2/frames/` (114 PNGs), `restored.mp4`, `clip.mp4`, `nocam.mp4`, `face-compare-f30.png` and `-f60.png` (left: the input at 2x lanczos; right: SeedVR2); scores `t95/scores/e43-seedvr2-v2{,-nocam}.json`; logs `t95/logs/seedvr2-v{1,2}.*` |
| Scores (E40 delivered → SeedVR2 delivered; no camera in brackets) | mouth_detail **6.10 / 4.54 → 9.61 / 5.76** (6.92 / 4.81 → 11.05 / 7.64), **rel_mean 1.47 → 1.77** (1.81 → 2.19); **face sharpness 99.8 → 205.3** (108.0 → 210.9); frame sharpness 111.9 → 305.7; **identity 0.803 / 0.718 → 0.777 / 0.678** (0.817 / 0.739 → 0.793 / 0.715); flicker 0.364 → 0.416 (0.157 → 0.217); **noise 0.599 → 0.950** (ceiling 1.0, target 0.6); SyncNet 1.000 / 0 both; yaw 27.7 → 28.8°; pitch 9.3 → 9.0°; gestures (no camera) 36.0 → 37.4; mouth activity 0.0223 → 0.0221; grade 148.2 / 71.1 / 0.321 → 146.7 / 71.4 / 0.320; face px 301 → 303 |
| Comparison | **Fails its guard; not adopted, no presenter-v2.2.** It is a real restoration, not only sharpening: rel_mean rises with the mouth (+0.30; E26's unsharp mask moved it +0.00 to +0.17), and by eye the teeth resolve into separate teeth (`face-compare-f30.png`). But identity drifts down (mean −0.026, min −0.040; still over the 0.70 / 0.50 floors): the freckles come out darker and more numerous, a change of skin. Noise rises to 0.950, 0.05 under its ceiling, and face sharpness doubles to 205, far past anything the reference shows. Pitch on these frames still misses (9.0°); that is the take, not the restorer. One run only: no lighter setting (native 480, a lower noise or colour option) was tried, by the "stop and report" rule |

## Task 9.6 (2026-11-24): the six-shot master from the approved per-framing stills (12-STILLS-RENDER.md)

The operator approved E41's wide-4 / medium-0 / close-2 on 2026-11-24. Every GPU job ran one at a time under
`scripts/run_capped.sh` (17G cap, kill at MemAvailable < 2,500 MiB, 300 s idle cooldown before each render), each
render after an idle-GPU check, its peak power logged, and all GPU work stopped after any job over 100 W. The 10 s
temperature watchdog logged to `data/reference/final-v5/gpu-watch.csv`. The laptop was in Balanced mode throughout.

## E44: The six-shot master under presenter-v3 (a start still per framing)

Objective, written before the run. `renderers/presenter-v3.yaml` = presenter-v2.1 with `stills` (each framing starts
from its approved still, beside the portrait, named by its sha256) and the post camera re-set to zoom 1.04 with a
0.01 push and a 12 px/s drift for every framing (no `face_x`: the stills are already composed). The same six shots,
lines, seeds, prompts (`final-v4/prompts.json`) and b7 framing order (medium / close / wide / medium / wide / close;
the predicted cuts are 0.436–0.515 for every pair, so no other order can do clearly better) as E40, rendered through
the studio path (`final-v5/render_all.sh` → `presenter_validate.py --config presenter-v3` → `stages.media._present`).
Pass, judged per metric on every shot and on the whole master: yaw ≥ 20°, pitch ≥ 10°, gestures (body p95 without
the camera) ≥ 25, camera ≥ 2 px/s, scene score ≥ 0.33 on every cut, identity across every cut ≥ 0.70, and lip-sync,
identity (against the canonical portrait), mouth_detail 6.5 / p10 5.0, face sharpness 80, flicker 0.6, noise 1.0 and
mouth activity at their floors. A shot that misses gets at most two more takes (`--takes`), ranked by
`scripts/presenter_takes.py`. Adopt presenter-v3 only if all pass.

| Field (E44) | Value |
|---|---|
| Config | `renderers/presenter-v3.yaml` (uncommitted, sha256 `2f8698b58d414fc9…`): v2.1 + `stills: {wide: still-wide-3a05f94e2ffc.png, medium: still-medium-4aa9e1f8f1da.png, close: still-close-9596b853efe2.png}` (E41's wide-4 / medium-0 / close-2 copied beside the portrait under their sha256) + camera zoom 1.04, push 0.01, drift 12 px/s, sway 3 px for every framing. Code: `PresenterRender.stills`, `presenter.start_still`, `_present` (committed). Driver `data/reference/final-v5/render_all.sh` (idle-GPU check, per-shot peak power, stop over 100 W), watchdog `final-v5/gpu-watch.csv` |
| Ran | **Shot 1 only** (medium, seed 822623828, key `c1930d121092c9c9`; its render input is medium-0, sha256 checked). The render log's peak was **4,190.95 W**, one sample taken while the GPU was idle (0 MiB, 0 %, 49 °C) before the model loaded; every other sample ≤ 45.06 W, watchdog ≤ 43.53 W and 64 °C. By the brief's rule no further GPU job ran: shots 2–6, no-camera scoring, takes, master, cuts and comparisons were not made |
| Wall time / peaks | 2,316 s for the shot; LongCat step 1,509 s (E42: 728–737 s for the same length). VRAM 6,862 MiB; host RAM 4,286 MiB used, min MemAvailable 15,716 MiB; swap 1,023 MiB (the whole allowance); disk ≤ 308 MB/s. Signs of a stalled VM in the same window: a 21–24 s soft lockup on six CPUs in the kernel log, `dxgkio_make_resident` -12 errors, sampling gaps of 56–321 s in both power logs, and the 300 s cooldown taking ≈ 10.5 min of wall time. The fast suite (CPU) overlapped the cooldown and the render's first minute |
| Scores (shot 1, delivered; v2.1 E40 → v3) | SyncNet 1.000 / 0 → **1.000 / 0**; identity 0.803 / 0.718 → **0.723 / 0.643**; mouth_detail 6.10 / 4.54 (rel 1.47) → **10.03 / 7.14 (rel 2.46)**; face sharpness 99.8 → **102.6**; yaw 27.7 → **20.5°**; pitch 9.3 → **8.4°**; camera 8.27 → **0.90 px/s**; mouth activity 0.0223 → 0.0279; flicker 0.364 → 0.313; noise 0.599 → 0.558; face px 301 → 315; body p95 delivered 47.3 → 26.6 (no-camera copy not scored); blinks 44.1 → 44.1; luma / contrast / sat. 148.2 / 71.1 / 0.321 → 157.8 / 70.7 / 0.277 |
| CPU follow-up (proxy, not a result) | Shot 1's frames re-finished (`final-v5/sweep.py`) and read by `lively/proxy.py` (camera 1.23 on the delivered clip and on its re-finish, so the re-finish is exact): drift 18 at 1.05 → 4.19 px/s; **drift 20 at 1.06 → 9.00 px/s, face sharpness 98.1** (102.0 as rendered); no camera → body p95 21.7 |
| Comparison | **Not adopted; incomplete.** On the one shot made, two floors miss: camera (0.90 < 2: a 12 px/s drift is below what the median-flow metric sees on the wall) and pitch (8.4° < 10, as v2.1's 9.3°). Gestures without the camera are unmeasured. Mouth improves the most of any shot-1 render without a second seed (p10 4.54 → 7.14, rel 1.47 → 2.46); identity falls to 0.723, 0.023 over its floor, on the medium still (0.775 as a still). Next, for the operator: decide on the stop; then a v3.1 camera (drift 20 at zoom 1.06, post-only on these frames) before rendering shots 2–6 |

## E45: presenter-v3.1 (the camera fix), the six shots, best-of-N and the master (the operator's "Yes, resume")

Objective, written before the run. `renderers/presenter-v3.1.yaml` = v3 with a 20 px/s drift at zoom 1.06 (+0.01
push). Shot 1 re-finished from E44's raw frames only if every render input is identical; shots 2–6 rendered under
v3.1 one at a time; up to two more takes for each shot that misses a floor, ranked by `scripts/presenter_takes.py`;
the master assembled from each shot's top take and scored. The operator's revised rules for this run: a single
sample over 300 W at 0 % use or 0 MiB is a glitch, two consecutive real samples over 100 W stop all GPU work, a VM
stall (kernel lockup or RCU stall, an `nvidia-smi` gap over 60 s) stops the next job, and nothing runs beside a GPU
job. Pass: the same floors as E44 on every shot and the whole master. Adopt v3.1 only if all pass.

| Field (E45) | Value |
|---|---|
| Config | `renderers/presenter-v3.1.yaml` (uncommitted, sha256 `fc8378b79fbd4830…`), tests `tests/test_presenter_v3_1.py` (uncommitted). Drivers `data/reference/final-v5/{reuse.py,shot.sh,run_shots.sh,power_check.py,stall_watch.sh,gpu_job.sh,score.sh,takes_after.sh,choose.py,assemble.py,score_all.sh,compare.py,tables.py,floors.py}` |
| Shot 1 reuse | five checks passed (v3 key reproduced from the inputs, still = medium-0, line = `lips/000.wav`, renderer settings equal, graph equal bar the prefix); frames placed in v3.1 key `b64cd2645299ea79`; no render (147 s for face box, RIFE, camera, scorer). Camera 0.90 → **8.64**, face sharpness 102.6 → 96.4, yaw 20.5 → 19.9, pitch 8.4 → 10.2, gestures (no camera) 18.6 |
| Ran | shots 2–6 (keys `0bf8ceccc91e283a`, `410ef1add3a2039e`, `d618c85ee7bbd3b9`, `68bf230fcd156994`, `7d9c9d99fb20e099`); every shot missed a floor, so takes 1 and 2 of all six (12 renders); no-camera copies of all 18 scored; master from shot 1 take 2, shot 2 take 1, shot 3 take 0, shot 4 take 1, shot 5 take 0, shot 6 take 0 |
| Wall time / peaks | LongCat steps 1,421–1,444 s (two segments), 731–770 s (one); 08:23–16:41 in all. Guard logs ≤ **77.26 W**, ≤ **73 °C**, no glitch, no pair over 100 W, no gap over 60 s; watchdog one **92.79 W** sample (12:55:52, shot 3 take 2; neighbours 51–60 W), ≤ 71 °C, no alert; stall guard: no new lockup, newest sample ≤ 14 s old, loop ≤ 12 s; cgroup swap at its 1 GiB allowance on every two-segment render; host swap ≤ 1,736 MiB. A driver bug skipped the automatic power check on shot 5's two takes; both were checked by hand (67.79 W, 65.43 W) |
| Scores (master's takes; v2.1 E40 in brackets) | identity mean 0.682 / 0.674 / 0.657 / 0.697 / 0.685 / 0.689 (0.803 / 0.841 / 0.828 / 0.762 / 0.820 / 0.835); face sharpness 84.9 / **68.4** / 110.2 / 80.4 / 104.1 / **63.4**; mouth_detail 10.16 / 7.41, 18.40 / 12.65, 6.69 / 5.67, 8.80 / 6.66, 7.69 / 6.14, 18.86 / 15.14; yaw 24.2 / 26.0 / 25.8 / 25.8 / 22.1 / 23.6; pitch 15.1 / 13.2 / 12.7 / 16.8 / 12.2 / 10.0; gestures (no camera) 47.7 / 39.5 / 26.0 / 34.1 / 30.0 / 67.8; camera 9.25 / 2.87 / 7.58 / 8.05 / 6.82 / 2.05; SyncNet 1.000 / 0.737 / 1.000 / 0.833 / 0.889 / 0.783 at ≤ 40 ms; flicker 0.323–0.456; noise 0.472–0.556; mouth activity 0.0170–0.0308; face px on close shots 657 / 652. All 18 clips: identity 0.645–0.730 (only shot 1 take 0 over 0.70). **Cuts: scene 0.443 / 0.544 / 0.455 / 0.517 / 0.531** (v2.1 0.376 / 0.247 / 0.327 / 0.267 / 0.375); identity across 0.607 / 0.583 / 0.743 / 0.696 / 0.655 (v2.1 0.838–0.890; v3.1 measured on 480 copies because YuNet finds no face in close-2's clips at 1080). Whole master: SyncNet 0.879 / 0, **identity 0.681 / 0.556**, mouth 11.39 / 6.36 (rel 2.24), face sharpness 84.4, yaw / pitch 31.4 / 15.5, body p95 47.4, camera 5.41, flicker 0.344, noise 0.536, blinks 42.6 /min |
| Output | `data/reference/final-v5/master.mp4`; `data/reference/compare-stills.mp4` (v2.1 left, v3.1 right); `compare-stills-contact.png`; `compare-stills-framings.png` (reference reel, v2.1, v3.1); `final-v5/takes/ranking-shot<k>.md`; scores `data/reference/t95/scores/t96-v31*.json` |
| Comparison | **Not adopted.** Cut variety passes for the first time (all five cuts 0.443–0.544, every cut a new shot size), and the mouth is the best of any master. But identity misses on every shot (0.657–0.697), on the master (0.681) and across four of five cuts, and close-2 misses face sharpness in every take (63–68, with or without the camera). Seeds did not move identity: the stills, not the takes, set it. presenter-v2.1 stays the baseline; v3 and v3.1 stay uncommitted |

## Task 9.7 (2026-11-24): presenter-v3.2, phase 1: new wide and close stills (13-V32.md)

The operator approved a v3.2 plan: medium shots start from the canonical portrait, and wide and close start from
new stills that clear a stricter bar. Phase 1 makes and scores stills only, then stops for sign-off. Every GPU job
ran one at a time under `scripts/run_capped.sh` (17G cap, 300 s idle cooldown) through
`data/reference/stills-v32/gpu_job.sh`, with the revised power rule (`power_check.py`), the 10 s temperature
watchdog and the VM stall guard logging to `data/reference/stills-v32/`. The laptop was in Balanced mode.

## E46: New wide and close start stills for presenter-v3.2 (a proposal only)

Objective, written before the run. FLUX.2 klein 4B, conditioned on the canonical portrait (only read), makes wide
and close candidates. Pass for a proposal, per framing:
- at least one candidate with SFace ≥ **0.78** against the portrait;
- teeth just visible in a slight smile, the same wardrobe, room, light and "35mm lens" look, and nothing older,
  more freckled or otherwise different by eye;
- for close, a face of **400–450 px at 1080**; for wide, clearly wider than the portrait;
- predicted cut scene score ≥ 0.33 on the pairs the order medium / close / wide / medium / wide / close needs, with
  medium = the portrait.

If no candidate passes, report the best numbers; do not lower the bar. Nothing is rendered to video.

| Field | Value |
|---|---|
| Config | `data/reference/stills-v32/make_stills.py` (studio venv; `Flux2KleinImage`'s pipe and settings, 4 steps, guidance 1.0, 1280x720, references fitted to 768 px, an explicit seed per candidate). **Batch 1**, five routes: wide prompt-only (W-P, 3); wide zoom-out canvas (W-Z, 4: the portrait shrunk to 0.72–0.85 over a blurred cover, one with the portrait as a second reference); close prompt-only (C-P, 2); close crop-and-refine of the portrait (C-R, 3); close expression-only edit, then crop and refine (C-E, 3). **Batch 2**, only the two routes that reached 0.78: C-R with a 375 px crop and a gentler expression (8, some with the portrait as a second reference); W-Z with the portrait as a second reference at scale 0.78 and 0.80 (6 planned; cut short by the crash). Scored by `score_stills.py` (CPU): SFace (`identity_cosines`), YuNet face box, face sharpness (the scorer's measure on the still at 480), mouth crops, E41's predicted cut scene score, and SFace between each wide and close |
| Output | `data/reference/stills-v32/cand-{wide-p0..2,wide-z0..3,close-p0..1,close-r0..10,close-e0..2}.png`; `cand-wide-z4..z6.png` are 0 bytes (lost in the crash); `refs/`, `prompts-1.json`, `scores.json`, `teeth.json`, `mouths.png`, `selection.json`, **`contact.png`**, `contact-all.png`. Proposed stills copied beside the portrait: `still-wide-96adc667de08.png` (z3), `still-close-62a798cbefdb.png` (r5). Draft `renderers/presenter-v3.2.yaml` and `tests/test_presenter_v3_2.py` (both uncommitted) |
| Wall time / peaks | Batch 1: 169 s for 18 images; VRAM 7,544 MiB; **66.89 W**; 67 °C; host RAM 2,882 MiB used. Batch 2: 18:13:53 → crash ≈ 18:16; ≤ **63.37 W**, 66 °C, VRAM 7,546 MiB. Watchdog ≤ 67.42 W / 67 °C. No glitch, no pair over 100 W, no gap over 60 s, no stall alert |
| Crash | **Windows bugcheck 0x154** (dump `112426-15531-01.dmp`, 18:17) during batch 2, in Balanced mode. Last guard sample (18:15:53): 63.37 W, 66 °C, 7,546 MiB, 100 %. Last watchdog sample (18:15:47): 55.01 W, 66 °C. Files written in the last ~30 s are 0 bytes. The operator said resume. No further GPU job was run, because candidates already passed |
| Scores (SFace / face px @1080) | **Wide:** p0 0.636 / 216, p1 0.647 / 232, p2 0.761 / 230, z0 0.733 / 211, z1 0.754 / 206, z2 0.646 / 206, **z3 0.800 / 188**. **Close:** p0 0.686 / 548, p1 0.645 / 531, e0 0.655 / 504, e1 0.689 / 461, e2 0.728 / 486, r0 0.770 / 489, r1 0.783 / 504, r2 0.788 / 483, r3 0.807 / 512, r4 0.794 / 473, **r5 0.830 / 433**, r6 0.850 / 504, r7 0.823 / 510, r8 0.785 / 502, r9 0.798 / 559, r10 0.812 / 480. Face sharpness as stills: z3 141, r5 121 (portrait 140; close-2 120, which gave 63–68 in video, so the still's sharpness does not predict video). Predicted cuts: medium (portrait) → close-r5 **0.545**, close-r5 → wide-z3 **0.455**, wide-z3 → medium **0.420**. SFace wide-z3 ↔ close-r5 **0.700** |
| Comparison | **Proposal met.** wide-z3 (0.800) and close-r5 (0.830, 433 px) clear the 0.78 bar, close-r5 is the only close in 400–450 px, and all three predicted cuts clear 0.33. Crop-and-refine was the route that held identity for closes (8 of 11 C-R candidates ≥ 0.78; no other close route reached 0.73). The refined face comes out about 1.15x the crop's. For wides, only a zoom-out with the portrait as a second reference reached 0.78. **Concerns:** wide-z3's smile is broader than asked (the whole upper row, deeper smile lines, a slightly older look), and the close ↔ wide stills meet at exactly the 0.70 cross-cut floor. **Stopped here for sign-off: nothing rendered** |

## E47: The six-shot master under presenter-v3.2 (portrait medium, wide-z3, close-r5), every cut through the portrait

Objective, written before the run. The operator approved E46's wide-z3 and close-r5 and said "Render anyway". The
six master shots are made under `renderers/presenter-v3.2.yaml` in the framing order medium / close / medium / wide /
medium / close, so wide and close never meet at a cut (predicted cuts 0.545 / 0.545 / 0.420 / 0.420 / 0.545, all
≥ 0.33, so the render went ahead). Each shot runs one at a time with full guards and a resume status file. A shot
that misses a floor gets at most two more takes, ranked by `scripts/presenter_takes.py`. Pass, judged per metric:
- on every shot and the whole master: identity against the portrait ≥ 0.70, lip-sync, mouth_detail, face sharpness,
  yaw, pitch, gestures, camera, mouth activity, flicker and noise;
- on every cut: identity across the cut ≥ 0.70 and scene score ≥ 0.33.

Adopt v3.2 only if all pass.

| Field | Value |
|---|---|
| Config | `renderers/presenter-v3.2.yaml` (uncommitted, sha256 `65f8952106d2bcee…`). Drivers `data/reference/final-v6/{run_shots.sh,shot.sh,status.py,reuse.py,reuse_takes.py,after_shots.sh,takes_after.sh,choose.py,assemble.py,score_all.sh,compare.py,tables.py,floors.py,predict_cuts.py}`. Medium shots 1, 3 and 5, and shot 1's takes 1 and 2, use v2.1's / E42's raw LongCat frames, placed under v3.2's keys after checks: v2.1 key reproduced, medium still = portrait, same seed salt and LongCat settings, same graph bar the output prefix. They are finished by v3.2's post chain and camera. Shots 2, 4 and 6 were rendered |
| Output | `data/reference/final-v6/master.mp4`, `status.txt`, `tables.md`, `takes/ranking-shot0.md`, `logs/cut-*.json`, `cut-scenes.json`; `data/reference/compare-v32.mp4` (v2.1 left), `compare-v32-contact.png`, `compare-v32-framings.png`; scores `data/reference/t95/scores/t97-v32*.json` |
| Wall time / peaks | Renders: shot 2 1,452 s (80.86 W, 70 °C), shot 4 746 s (82.53 W, 69 °C), shot 6 1,451 s (68.56 W, 69 °C). Finishing and scoring jobs ≤ 56.5 W. Watchdog ≤ 94.07 W, one sample at a face-box job's start (0 %, 460 MiB; neighbours 16.8 / 26.9 W), ≤ 70 °C. No glitch, no pair over 100 W, no gap over 60 s, no lockup, no crash. cgroup swap at its 1 GiB allowance on the two-segment renders; host swap ≤ 1,663 MiB |
| Scores (master's takes) | Identity mean 0.826 / 0.726 / 0.830 / **0.642** / 0.824 / 0.761. Face sharpness 109.7 / **61.4** / 99.2 / 123.7 / 99.1 / **63.6**. Yaw 33.0 / 33.5 / 31.4 / 30.0 / **16.6** / 27.0. Pitch 19.3 / 16.3 / 18.4 / 19.3 / 11.9 / 10.3. Mouth 9.72 / 7.75, 12.13 / 9.48, 8.44 / 6.06, 7.65 / 5.74, 7.92 / 6.89, 12.33 / 10.67. Gestures (no camera) 35.5 / 55.9 / 66.0 / 31.2 / 35.1 / 58.4. SyncNet 0.900 / 0.842 / 0.952 / 1.000 / 1.000 / 0.783 at ≤ 40 ms. Camera 4.71–9.41 px/s. Face px 306 / 486 / 320 / 232 / 293 / 473. Shot 1 take 0 missed mouth mean (5.74) and pitch (9.7°); take 1 passes every floor and is used. **Cuts: scene 0.567 / 0.550 / 0.372 / 0.411 / 0.591; identity across 0.755 / 0.707 / 0.591 / 0.636 / 0.789.** Whole master: SyncNet 0.879 / 0, identity 0.774 / 0.589, mouth 9.92 / 6.76, face sharpness 90.5, yaw / pitch 35.2 / 17.1, body p95 / mean 61.2 / 22.8, camera 7.04, flicker 0.364, noise 0.553 |
| Comparison | **Not adopted.** The whole master and every cut's scene score pass. Misses: face sharpness on both close-r5 shots (61.4, 63.6, as close-2's 63–68 despite a 433 px face), identity on the wide (0.642, from a 0.800 still), identity across the two cuts around the wide (0.591, 0.636), and shot 5's yaw (16.6°). No take was rendered for shots 2, 4, 5 and 6: v3.1's 18 clips showed seeds do not move sharpness or identity, so no take could change the verdict (shot 5's yaw takes are left for the operator). v3.2 config and tests stay uncommitted; v2.1 stays the baseline |

## Task 9.8 (2026-11-24): the v2.1 master with shot 1 take 1 (no render)

The operator watched the v3.2 comparison, said "looks good", and approved swapping E42's take 1 into the v2.1 master.
No generation render was run. The only GPU jobs were the scorer and cut identity, one at a time under
`scripts/run_capped.sh` (17G cap, 300 s idle cooldown) through `data/reference/final-v7/gpu_job.sh`, with the power
rule (`power_check.py`), the 10 s temperature watchdog and the VM stall guard logging to `data/reference/final-v7/`.

## E48: presenter-v2.1's master with shot 1 take 1 in place of take 0

Objective, written before the run. Re-assemble the v2.1 master (E40, `final-v4`) with shot 1 (index 0, medium) take 1
(E42: seed 661252068, v2.1 key `88ffc0a5b44b184e`) in place of take 0, using the studio's `concat_with_transitions` /
`mix_audio` / `mux`, as final-v4 does. Take 1 must be v2.1's own post (RIFE, then the medium framing's camera as
v2.1 configures it); a generation render is not allowed. Score with final-v4's scorer and floors, each metric on its
own: every shot, the whole master, scene score ≥ 0.33 and identity across ≥ 0.70 at every cut. Shots 2–6 must score
identically to v2.1.

| Field | Value |
|---|---|
| Config | `renderers/presenter-v2.1.yaml` (committed, d6d9112, sha256 `3f28f5869dfd45d2…`, unchanged). Take 1's clip is E42's `data/reference/t95/seeds/take1/clips/88ffc0a5b44b184e.mp4`, made through `stages.media._present` under presenter-v2.1. `final-v7/setup.py` checks it before placing anything (`final-v7/take1-proof.json`, all true): its config and sha equal the v2.1 master's and the current yaml's; its work record is the take's record; the seed is 661252068, the framing medium, the length 2,700 ms (as take 0); the v2.1 take key was reproduced (`final-v6/reuse-takes.json`); its line audio is byte-identical to v2.1 shot 1's; its post steps are the same as take 0's (lipsync_delay 80 ms, hqdn3d, conform identical; RIFE 25 → 30 fps, 95 → 114 frames); **its camera step equals `camera_plan()` recomputed from presenter-v2.1's current camera settings**, its face box and seed (zoom 1.08, centre 0.5214 / 0.4657, drift −20 px/s, sway 3 px at 0.23 / 0.31 Hz, upscale 2; only the seed's sway phase and the measured face centre differ from take 0); and the clip probes the same as take 0's (1920x1080, 30/1, 81 frames). Drivers `data/reference/final-v7/{setup.py,assemble.py,score_all.sh,gpu_job.sh,power_check.py,tables.py,compare.py}` (copies of final-v4's and final-v6's, pointed at final-v7) |
| Output | `data/reference/final-v7/master.mp4` (1920x1080, 30/1, 634 frames, 21.135 s, AAC), `clips/`, `presenter.json`, `keys.txt`, `tables.md`, `logs/cut-{0..4}.json`, `cut-scenes.json`; `data/reference/compare-v21-take1.mp4` (v2.1 left, v2.1 + take 1 right), `compare-v21-take1-contact.png`; scores `final-v7/scores/t98-v21t1{,nocam}-shot{0..5}.json`, `t98-v21t1-master.json` |
| Wall time / peaks | No render. Master scoring 139 s (29.5 W, 56 °C, 1,164 MiB VRAM); cut identity 5–6 s each (≤ 16.9 W). Watchdog max 31.1 W, 57 °C; no glitch, no pair over 100 W, no gap over 60 s, no lockup |
| Identity of shots 2–6 | The five clips are byte-identical to final-v4's, and the decoded master frames 81–633 have the same per-frame md5 as v2.1's (`framemd5`; only frames 0–80, shot 1, differ). The narration, mix and the master's audio stream are identical. So shots 2–6 score identically by construction (the same pipeline score.json and no-camera score), and cut identity on cuts 2–5 reproduced v2.1's values exactly (0.873 / 0.845 / 0.846 / 0.890) |
| Scores (shot 1, take 0 → take 1; delivered, gestures without the camera) | mouth_detail mean / p10 **6.10 / 4.54 → 10.92 / 8.77**; pitch **9.3 → 15.8°**; yaw 27.7 → 25.6°; gestures p95 / mean (no camera) 36.0 / 13.6 → 35.6 / 14.0; SyncNet 1.000 → **0.800** at 0 ms (floor 0.60); identity 0.803 / 0.718 → 0.843 / 0.809; face sharpness 99.8 → 105.4; mouth activity 0.0223 → 0.0323; flicker 0.364 → 0.383; noise 0.599 → 0.548; camera 8.27 → 9.56 px/s; blinks 44.1 → 66.2 /min (2.7 s clip) |
| Scores (whole master, v2.1 → v2.1 + take 1) | SyncNet 0.903 → 0.879 at 0 ms; identity 0.818 / 0.590 → 0.824 / 0.571; mouth 8.04 / 5.35 → **8.76 / 6.06**; face sharpness 95.0 → 95.2; body p95 / mean 60.5 / 22.9 → 59.3 / 22.8; yaw / pitch 31.9 / 18.8 → 31.2 / 21.4°; mouth activity 0.0264 → 0.0279; flicker 0.376 → 0.381; noise 0.588 → 0.580; camera 9.20 → 9.49; blinks 48.3 → 45.5 /min. Every whole-master floor passes in both |
| Cuts (v2.1 → v2.1 + take 1) | Scene **0.376 → 0.365** / 0.247 / 0.327 / 0.267 / 0.375 (cuts 2–5 unchanged); identity across 0.838 → 0.854 / 0.873 / 0.845 / 0.846 / 0.890. Highest scene score away from a cut 0.023 |
| Comparison | **Objective met.** Shot 1 now passes every floor (take 0 missed mouth mean 6.10, mouth p10 4.54 and pitch 9.3°); its cost is SyncNet 1.000 → 0.800 (over the 0.60 floor, under the 0.90 target), which pulls the whole master's SyncNet to 0.879. Shots 2–6 are unchanged. **Misses that remain:** shot 5's yaw (15.9°, wide), and the scene score of three cuts: close → wide 0.247, wide → medium 0.327, medium → wide 0.267 (as in v2.1: every framing is a crop of one 832x480 render, which cannot change shot size enough). Every cut's identity across passes. By eye (`compare-v21-take1-contact.png`), take 1 holds the face and adds an open-palm gesture at chest height. The operator decides whether the final-v7 master replaces final-v4's as the delivered v2.1 master |

## Task 9.9 (2026-11-24): best-of-N takes for shot 5's yaw in the v2.1 baseline

The operator approved best-of-N for shot 5 (up to two extra takes) on the v2.1 baseline master (`final-v7`, E48).
Shot 5 is index 4, 64,770–67,400 ms, framing **wide** in v2.1 (`final-v4/shots.txt` and the record; the medium framing
was v3.2's storyboard). Take 0 missed only yaw (15.9°, floor 20°). The two LongCat renders and the two scorer jobs
ran one at a time under `scripts/run_capped.sh` (17G cap, 300 s idle cooldown before each), with the 10 s temperature
watchdog, the VM stall guard and a live two-samples-over-100-W power guard logging to `data/reference/t99/`.

## E49: shot 5 takes 1 and 2 under presenter-v2.1

Objective, written before the run. Render shot 5 again with takes 1 and 2 (seeds from `shot_seed(..., take)`) under
presenter-v2.1, unchanged, through the studio path, as E42 did for shot 1. Score each take with the same scorer, with and
without the camera, and rank with `scripts/presenter_takes.py`. A take qualifies only if it passes every floor, each
judged on its own. If one qualifies, swap it into a `final-v8` master built as final-v7 was; otherwise report the numbers
and build nothing.

| Field | Value |
|---|---|
| Config | `renderers/presenter-v2.1.yaml` (committed, d6d9112, sha256 `3f28f5869dfd45d2…`, unchanged). Before rendering, `t99/predict.py` computed the cache key exactly as `stages.media._present` does for this one-shot call (portrait, v2.1's line audio `final-v4/lips/004.wav`, 2,633 ms, wide, push_in, v2.1's shot-5 prompt, presenter-v2.1's VERSION, seed). With take 0 it reproduced v2.1's key `e21f530803f98ca1` and seed 1626570868 (`t99/predict.json`, all checks true). Predicted and rendered: take 1 seed 2121547017, key `ab85a4c922e8bf21`; take 2 seed 1231524868, key `c05779deecb6ca03` |
| Drivers | `data/reference/t99/{predict.py,run_takes.sh,status.py,after.sh,score.sh,gpu_job.sh,power_check.py,power_watch.sh}` (copies of t95/seeds' and final-v6/v7's, pointed at t99). No-camera copies by `t95/seeds/nocam.py` (presenter-v1's plain upscale). Take 0's scores are final-v7's (`t98-v21t1-shot4.json`, `t98-v21t1nocam-shot4.json`) |
| Output | `data/reference/t99/take{1,2}/` (clip, lips, records, `nocam.mp4`), `t99/scores/e49-take{1,2}{,-nocam}.json`, `t99/ranking.md`, `ranking.json`, `driver.log`, `peaks.log`, `status.txt` |
| Wall time / peaks | Take 1: 1,188 s in all, LongCat render 741 s, **68.84 W**, 68 °C, VRAM 6,862 MiB, cgroup swap 1,022 MiB. Take 2: 1,192 s, render 747 s, **80.37 W**, 69 °C, cgroup swap 522 MiB. No-camera scoring 59–63 s each, ≤ 28.2 W, ≤ 56 °C. Watchdog max 75.13 W, 68 °C. No glitch, no pair over 100 W, no sampling gap over 60 s, no temperature alert, no lockup or RCU line (stall guard: newest sample ≤ 12 s old, loop gap ≤ 11 s, host swap ≤ 1,567 MiB). No crash |
| Scores (delivered; take 0 → take 1 → take 2) | **Yaw 15.86 → 18.11 → 16.11° (floor 20: all miss)**; pitch 10.50 → 14.94 → 10.91; SyncNet 1.000 → 0.889 → 1.000 at 0 ms; identity mean / min 0.820 / 0.766 → 0.832 / 0.774 → 0.864 / 0.839; mouth mean / p10 7.76 / 6.77 → 8.77 / 7.61 → 8.11 / 7.72; face sharpness 94.6 → 101.4 → 99.6; mouth activity 0.0322 → 0.0267 → 0.0286; camera 7.17 → 3.43 → 10.85 px/s; flicker 0.472 → 0.376 → 0.418; noise 0.587 → 0.564 → 0.567; blinks 90.9 → 45.5 → 0.0 /min |
| Scores (no camera) | Gestures p95 34.96 → **24.64** → 25.25 (floor 25: take 1 misses); body mean 11.37 → 9.34 → 10.11. Yaw without the camera 19.59 → 19.97 → 14.37°, pitch 11.14 → 18.23 → 9.83 (for reference; the floor is judged on the delivered clip) |
| Ranking (`presenter_takes.py`) | 1. take 2: misses yaw. 2. take 0: misses yaw. 3. take 1: misses yaw and gestures p95. **No take passes every floor** |
| Comparison | **Objective not met; nothing swapped, no final-v8 built.** Three seeds give a delivered yaw of 15.9–18.1° on this shot. Without the camera they give 14.4–20.0°, and v3.2's medium take 0 gave 16.6° (E47). So the seed moves yaw by about 2°, not the 4° the floor needs. The likely cause is the shot's direction: the prompt asks for a raised palm, a chop with a head dip and a nod, all vertical, and no head turn. **[MEDIUM]** A prompt that adds a head turn would change the cache key, so it is a new take 0 that needs a new render and the operator's approval. `final-v7/master.mp4` stays the v2.1 baseline |

## Task 9.10 (2026-11-25): shot 5 re-prompted for a head turn in the v2.1 baseline

The operator approved re-prompting shot 5 (index 4, 64,770–67,400 ms, wide, push_in) of the v2.1 baseline master
(`final-v7`, E48) so that it asks for a head turn, then rendering take 0 again: at most two renders (a second prompt
variant only if the first misses a floor), no seed sweep. `renderers/presenter-v2.1.yaml` is unchanged; the prompt goes in
through `presenter_validate.py --prompts`. The harness is `data/reference/t910/`, copied from t99 (t99 is unchanged),
with the 10 s temperature watchdog (`final/gpu_watch.sh`), the VM stall guard (`final-v5/stall_watch.sh`) and the live
two-samples-over-100-W power guard (`t910/power_watch.sh`), every GPU step under `scripts/run_capped.sh` (17G, 300 s cooldown).

## E50: shot 5 take 0 with a head-turn prompt (variant a): two stopped attempts, then a take that passes every floor (`final-v8`)

Objective, written before the run. E49 left shot 5's delivered yaw at 15.9 / 18.1 / 16.1° (floor 20°) over three seeds, and
its prompt asks only for vertical moves. Variant `a` keeps E39's high open-palm chop and nod, and adds a head turn
off-camera at the start and a turn back to the lens on the stressed word. Render take 0 (seed unchanged); pass only if
every floor passes on its own (delivered clip; gestures p95 ≥ 25 on the no-camera copy). If it passes, swap it into a
`final-v8` built as final-v7 was; if it misses, one more variant is allowed.

| Field | Value |
|---|---|
| Prompt (variant a, `t910/prompt-a.json`) | "The host alone in a quiet room in front of a bare wall, speaking to the camera. Sequence of events: from 0 to 0.8 seconds she turns her head clearly to her right, glancing off-camera as if recalling something, while she raises her right hand up beside her shoulder, palm open and facing the camera, fingers spread, clearly in frame; from 0.8 to 1.6 seconds, on the stressed word, she turns her head back to the lens and brings that open hand down in a firm chop in front of her chest and stops it there, her head dipping with it; from 1.6 to 2.6 seconds she looks into the lens with her hand still raised in front of her chest and gives a clear nod, her chin dipping down and coming back up." (then presenter-v2.1's own acting template, unchanged) |
| Config / key | `renderers/presenter-v2.1.yaml` (committed, sha256 `3f28f5869dfd45d2…`, unchanged). `t910/predict.py a` (CPU) first reproduced v2.1's shot-5 key `e21f530803f98ca1` with v2.1's own prompt and take 0, then computed the new take 0: **seed 1626570868** (v2.1's take 0 seed), **key `dc27034de0685f53`** (differs from `e21f530803f98ca1`, `ab85a4c922e8bf21`, `c05779deecb6ca03`). All seven checks true (`t910/predict-a.json`) |
| Drivers | `data/reference/t910/{predict.py,run_variant.sh,status.py,after.sh,score.sh,gpu_job.sh,power_check.py,power_watch.sh}` (copies of t99's; `run_variant.sh` replaces `run_takes.sh` and renders take 0 of one prompt variant) |
| Attempt 1 (stopped before any GPU work) | The GPU was idle at the start (0 %, 0 MiB, 31 °C, 7.2 W). `run_variant.sh a` started at 08:00:51; the studio path wrote the encode graph and entered `run_capped.sh`'s 300 s idle cooldown before the umT5 encode. At 08:04:59 the stall guard wrote **STALL: "this loop slept 228 s for 10 s"**: the temperature watchdog's samples show the same 228 s gap (epoch 1795573871 → 1795574099). The job tree was killed by hand at 08:05:50, still inside the cooldown: no `*.gpu.csv` was written in the work folder, so **no GPU step ran** and no frame was made. Per the task's rule (a sampling gap over 60 s means STALL: stop; do not resume), nothing was re-run until the operator approved it. Attempt 1's logs were kept, renamed `t910/{gpu-watch,stall-watch}-attempt1.csv`, `alerts-attempt1.log`, `driver-attempt1.log`, `status-attempt1.txt` |
| Attempt 2 (the operator: "Yes, re-run"; STALL and STOP_WATCH cleared; the app asked to keep the machine awake) | GPU idle at the start (0 %, 0 MiB, 34 °C); three watchers started fresh. `run_variant.sh a` started at 08:08:18. The umT5 encode ran after its 300 s cooldown (21 s, 22.6 W, 43 °C, 3,514 MiB). The LongCat render started at 08:13:42 after its cooldown and ran normally: the first segment's 4 steps in 9 min 11 s, the second segment to step 3 of 4 (≈ 117 s per step), 30–39 W, 53–61 °C, 6,830 MiB. After the sample at **08:30:30** both watchers and run_capped's 5 s log go silent: one stray sample at 09:18:03, then nothing again until 09:25:30, when the stall guard wrote **STALL: "no nvidia-smi sample for 447 s; this loop slept 3,300 s for 10 s"** (swap 1,329 MiB, cgroup swap 730 MiB). When the VM came back, the render scope held 6,830 MiB at **0 % use** (46 °C, 14 W), so it had hung. It was killed by hand at 09:25:5x (`systemctl --user kill -s KILL studio-longcat-render-229022.scope`); run_capped reported exit 137, `run_variant.sh` logged FAILED after 4,660 s, and the GPU went back to 0 MiB. The coordinator's rule (if the stall guard trips again, stop and report; no second retry) was followed: no retry, variant b not written |
| Attempt 3 (the operator: "Yes, start now"; the laptop plugged in with the lid open, keep-awake renewed; STALL and STOP_WATCH cleared, attempt 2's logs kept as `*-attempt2*` and `t910/logs/attempt2/`) | GPU idle at 0 MiB; three watchers started fresh. `run_variant.sh a` started at 09:29:32 and finished in **1,202 s** at 09:49:34. The encode came from attempt 2's cache (its conditioning was complete); the LongCat render took 755 s, then face, RIFE (7 s), the camera and the pipeline scorer (64 s). The key was the predicted `dc27034de0685f53`, seed 1626570868. `after.sh a` made the no-camera copy and scored it (63 s), then ranked it against E49's three takes (`t910/ranking.md`). No sampling gap during the render or the scoring |
| Cause of the stops (confirmed by the operator) | The laptop slept. This is also what the guest showed: the VM was not running during the gaps, with Hyper-V time sync and WSL init lines at each resume, and no lockup, hung task or reboot |
| Cause, attempt 1 (**[LOW]**, not confirmed) | No soft-lockup or RCU-stall line in the kernel log (stall guard: 0 new), no load (GPU 0 %, 11.6 W peak), host swap flat at 592 MiB, no reboot (uptime 5 h 56 min). The processes' start times (`ps`) moved 228 s later, so the guest's wall clock stepped about 228 s ahead of its monotonic clock: the VM was paused, or its clock was re-synced by Hyper-V time sync (`hv_utils: TimeSync`, and a `WSL CheckConnection getaddrinfo` error, just before). Which one cannot be told from inside the guest |
| Cause, attempt 2 (**[LOW]**, not confirmed) | The guest's monotonic clock advanced only ≈ 1,512 s between 08:05:50 and 09:25:48, against 4,798 s of wall clock, so the VM was not running for most of the gap. Near the resume the kernel logged two `hv_utils: TimeSync` lines and the WSL init lines of both distributions (docker-desktop and Ubuntu-22.04), as on a host resume. The GPU read 30 °C on the stray 09:18 sample (61 °C before), so it had sat idle and cooled. No soft-lockup, RCU-stall or hung-task line; the VM did not reboot (uptime continuous), so there was no host bugcheck. This looks like the Windows host sleeping or pausing the VM in spite of the keep-awake request; it does not look like the 0x154 crashes. It cannot be confirmed from the guest |
| Safety peaks, attempt 3 | Render **79.57 W, 69 °C**, VRAM 6,862 MiB, cgroup peak 11,047 MiB, anon 1,963 MiB, swap 289 MiB, min MemAvailable 16,607 MiB; RIFE 37.85 W; pipeline scorer 24.87 W; no-camera scorer 24.48 W, 53 °C. Watchdog max 68.72 W, 69 °C. No glitch, no pair over 100 W, no temperature alert, no lockup line, **no sampling gap** from 09:29 to 10:20 (the render, both scorers, the master score and cuts 1–3). final-v8's scoring jobs (master 127 s, cuts 6 s each): at most **26.46 W, 59 °C**. Three single readings over 300 W at 0 % use (7,453.51 W in the master score, 74,870.73 W in cut 2, 1,563.91 W in cut 5) are sensor glitches under the rule, logged and ignored. **The laptop slept a third time** after cut 3's identity (10:20:32), while cut 4's job sat in its 300 s idle cooldown (gaps of 6,122 s and 12,614 s; STALL written at 12:02). No GPU work was running. With the operator's approval, that job was stopped by PID before it ran, the logs were kept as `t910/*-attempt3-sleep*`, STALL was removed, one fresh set of watchers was started (15:34), and `score_all.sh` was re-run; it skipped what was already scored, and cuts 4 and 5 ran at 15:40 and 15:45 (≤ 9.19 W; watchdog max 9.98 W, 58 °C, no gap). All three watchers stopped at the end (STOP_WATCH, each PID confirmed gone) |
| Safety peaks, attempt 2 | Render **45.51 W, 61 °C**, VRAM 6,872 MiB, cgroup peak 17,408 MiB (the cap), cgroup anon 1,754 MiB, swap 749 MiB, min MemAvailable 16,743 MiB; encode 22.56 W, 43 °C. Watchdog max 41.66 W, 61 °C. No glitch, no pair over 100 W, no temperature alert, no lockup line; **two sampling gaps (≈ 2,877 s and ≈ 450 s)**. All three watchers stopped (STOP_WATCH, each PID confirmed gone). No frames from attempt 2 |
| Safety peaks, attempt 1 | Watchdog max **11.59 W, 33 °C** (idle throughout); no glitch, no pair over 100 W; one sampling gap (228 s); no temperature alert; no lockup. All three watchers were stopped (STOP_WATCH, each PID confirmed gone) |
| Scores (delivered; E49 take 0 → take 1 → take 2 → **E50 a**) | **Yaw 15.86 → 18.11 → 16.11 → 20.33° (floor 20: passes, by 0.33°)**; pitch 10.50 → 14.94 → 10.91 → **14.20**; SyncNet 1.000 → 0.889 → 1.000 → **1.000** at 0 ms; identity mean / min 0.820 / 0.766 → 0.832 / 0.774 → 0.864 / 0.839 → **0.807 / 0.765**; mouth mean / p10 7.76 / 6.77 → 8.77 / 7.61 → 8.11 / 7.72 → **7.44 / 6.66**; face sharpness 94.6 → 101.4 → 99.6 → **93.8**; mouth activity 0.0322 → 0.0267 → 0.0286 → **0.0323**; camera 7.17 → 3.43 → 10.85 → **7.04** px/s; flicker 0.472 → 0.376 → 0.418 → **0.499**; noise 0.587 → 0.564 → 0.567 → **0.585**; blinks 90.9 → 45.5 → 0.0 → **68.2** /min |
| Scores (no camera) | **Gestures p95 34.96 → 24.64 → 25.25 → 42.84** (floor 25: passes); body mean 11.37 → 9.34 → 10.11 → 15.07. Yaw without the camera 19.59 → 19.97 → 14.37 → 17.80°, pitch 11.14 → 18.23 → 9.83 → 10.41 (for reference; the floor is judged on the delivered clip) |
| Ranking (`presenter_takes.py`, `t910/ranking.md`) | 1. **E50 a: passes every floor**; weakest floor yaw. 2. E49 take 2: misses yaw. 3. E49 take 0: misses yaw. 4. E49 take 1: misses yaw and gestures p95 |
| By eye (`final-v8/logs/e50-shot5-strip.png`, `compare-v21-take5-contact.png`) | A small head turn and glance early in the shot, then one hand on her chest and the other opening out to the side at waist height, both in frame. The prompted raised palm beside the shoulder and the chop in front of the chest were **not** followed on this take; the gesture floor is met by the side-opening hand |
| final-v8 (built as final-v7 was, no further render) | `data/reference/final-v8/{setup.py,assemble.py,score_all.sh,gpu_job.sh,power_check.py,tables.py,compare.py}` (copies of final-v7's; `gpu_job.sh` also stops on t910's HOT_KILL / STALL). `setup.py` checked the new clip before placing it (`final-v8/shot5-proof.json`, eleven checks all true): presenter-v2.1 and the same sha as the current yaml and final-v7's shot 5; the work record is the take's; key and seed are the predicted ones; seed 1626570868, wide, 2,633 ms, as final-v7's shot 5; line audio byte-identical to `final-v7/lips/004.wav`; the same post steps, with lipsync_delay, denoise and conform identical and the same RIFE settings; the camera equal to `camera_plan()` recomputed (zoom, drift, sway and upscale as final-v7's shot 5; only the measured face centre differs, by 0.0002); and the same probe (1920x1080, 30/1, 79 frames). Master `final-v8/master.mp4`: 1920x1080, 30/1, 634 frames, 21.134 s, AAC |
| Shots 1–4 and 6 identical to final-v7 | The five clips are byte-identical (md5). The decoded masters' per-frame md5 (`framemd5`) differ only on frames 410–488, which is shot 5; frames 0–409 and 489–633 are identical. The narration, the mix and the master's audio stream (md5 `7a6ce8fd…`) are identical. Shots 1–4 and 6 score identically, both delivered and without the camera (`final-v8/tables.md`) |
| Whole master (final-v7 → final-v8) | SyncNet 0.879 → **0.839** at 0 ms; identity 0.824 / 0.571 → 0.823 / 0.571; mouth 8.76 / 6.06 → 8.75 / 5.98; face sharpness 95.2 → 95.0; body p95 / mean 59.3 / 22.8 → 58.9 / 23.2; yaw / pitch 31.2 / 21.4 → 31.1 / 20.8°; mouth activity 0.0279 → 0.0280; flicker 0.381 → 0.387; noise 0.580 → 0.580; camera 9.49 → 9.54; blinks 45.5 → 36.9 /min. Every whole-master floor passes in both |
| Cuts (final-v7 → final-v8) | Identity across: 0.854 / 0.873 / 0.845 unchanged; **into shot 5 (medium → wide, 13.667 s) 0.846 → 0.851; out of shot 5 (wide → close, 16.3 s) 0.890 → 0.870**; both over 0.70. Scene scores 0.365 / 0.247 / 0.327 / 0.267 / 0.375 → 0.365 / 0.247 / 0.327 / 0.267 / **0.377**. As in final-v7, three cuts miss 0.33 (close → wide 0.247, wide → medium 0.327, medium → wide 0.267; every framing is a crop of one 832x480 render). Highest scene score away from a cut 0.023 |
| Output | `data/reference/t910/a/` (clip, lips, `nocam.mp4`), `t910/scores/e50-a{,-nocam}.json`, `t910/ranking.{md,json}`; `data/reference/final-v8/` (`master.mp4`, `clips/`, `presenter.json`, `keys.txt`, `shot5-proof.json`, `tables.md`, `scores/t910-v21t5*`, `logs/cut-{0..4}.json`, `cut-scenes.json`, `final-v8-master.framemd5`); `data/reference/compare-v21-take5.mp4` (final-v7 left, final-v8 right, 1920x540, final-v8's audio), `compare-v21-take5-contact.png` |
| Comparison | **Objective met on attempt 3; variant b was not needed.** Adding a head turn to the prompt lifts shot 5's delivered yaw from 15.9–18.1° (three seeds of the old prompt) to 20.33°, at the same seed as v2.1's take 0, so the prompt was the missing piece (**[MEDIUM]**: one take, and the margin is 0.33°). Pitch (14.2°) and gestures (42.8) also rise. The costs: identity mean 0.820 → 0.807 and flicker 0.472 → 0.499 on the shot, cut 5's identity across 0.890 → 0.870, and whole-master SyncNet 0.879 → 0.839, all within their floors. The prompted chop was not followed. **final-v8 is built but not adopted**: the operator decides whether `final-v8/master.mp4` replaces `final-v7/master.mp4` as the v2.1 baseline. final-v4 and final-v7 are unchanged |

## Architect proposals P-001 and P-002 (2026-12-03): Hindi TTS and music bake-offs

The operator approved both proposals from the first upgrade watch (`docs/architect/watch-2026-12-03.md`,
`docs/architect/PROPOSALS.md`). Each model lives in its own checkout and venv under `data/models/<name>/`, with a
`licenses.yaml` row whose `verified_on` is null. Each GPU step runs under `scripts/run_capped.sh`, one at a time.
Nothing in `studio/`, any format, or any channel changes. A winner becomes a proposal for a provider, never a switch.

## E51: Hindi voice, ZONOS3-Mini against Kokoro's Hindi voices (P-001)

Objective, written before the run. Kokoro-82M's open question is "does it ship usable Hindi voices?". It ships four:
`hf_alpha`, `hf_beta`, `hm_omega` and `hm_psi`. ZONOS3-Mini (Zyphra, 0.9B total, about 100M active) ships two Hindi
default voices, `Ananya_hi_F_1` and `Arjun_hi_M_1`. Both read the same 12 Hindi lines
(`data/models/bakeoff/e51/lines_hi.json`; numbers spelled out, with conjuncts, loanwords, a question and names).

| Field | Value |
|---|---|
| ZONOS3 | `github.com/Zyphra/ZONOS3-Mini@a50e141`, plain-PyTorch reference (`python -m zonos3.reference`), release LM `hf://Zyphra/ZONOS3-Mini/lm/zonos3_mini`, `language: hi`, speaker embedding of each default voice, seed 42, f32 |
| Kokoro | the studio's `kokoro-v1.0.onnx` through `kokoro_onnx`, `lang: hi`, speed 1.0, CPU |
| ASR | faster-whisper small (the studio's aligner, CPU int8, `language=hi`) and whisper-large-v3 (already on disk for LongCat) as a stronger listener, since small's own Hindi error would dominate |
| Metrics | per line: WER and CER against the written text after removing punctuation (`।`, `?`, `,`); seconds of audio, wall seconds, peak VRAM |
| Floor | the studio's own: WER ≤ 0.15 per line under the stronger listener. A voice passes if every line does |
| Decision | by the operator's ear on `e51/compare/`, with the numbers beside it. The machine score does not choose |
| Stop rule | an install that needs a CUDA op without sm_120 support stops E51 and is reported, not worked around |

## E52: instrumental music beds, ACE-Step 1.5 against the procedural bed (P-002)

Objective, written before the run. Music today is `procedural`. ACE-Step 1.5 (turbo DiT, 8 steps) on an 8 GB card is
"Tier 3": the 0.6B LM on the `pt` backend, CPU + DiT offload, INT8 (`docs/en/GPU_COMPATIBILITY.md` in its repo).
Six instrumental beds of 45 s, one for each mood the formats use under narration.

| Field | Value |
|---|---|
| ACE-Step | `github.com/ace-step/ACE-Step-1.5@ca1e85f`, `acestep-v15-turbo`, LM `acestep-5Hz-lm-0.6B` (pt), `instrumental=True`, seed 42 |
| Metrics | integrated loudness (LUFS) and true peak from ffmpeg `ebur128`; vocal bleed: words whisper-large-v3 hears in the bed; loop seam: level jump between the last and first 50 ms; wall seconds and peak VRAM |
| Floor | no words heard; true peak ≤ −1 dBTP after the studio's normalisation; the operator prefers it by ear over the procedural bed |
| Decision | by the operator's ear on `data/models/ace-step-1.5/e52/compare/` |

### E51 result (2026-12-03): Kokoro's Hindi voices are usable; ZONOS3-Mini is no clearer and about 20 times slower

| Field | Value |
|---|---|
| Deviation from the plan | whisper-large-v3 was not on disk (LongCat holds only its encoder). `Systran/faster-whisper-large-v3` (MIT, 2.9 GB) was downloaded to `data/models/faster-whisper-large-v3/` as the scoring listener |
| ZONOS3 run | `run_capped.sh` (60 s cooldown): 574 s wall, load 124.9 s, 441 s for 125 s of audio (3.54 x realtime, f32 reference path), peak VRAM 4,338 MiB, 37.69 W, 66 °C, cgroup peak 12,271 MiB. The Kokoro baseline and the large-v3 scoring ran on the CPU at the same time, so system RAM peaked at 15,428 MiB (min MemAvailable 4,574 MiB) |
| Kokoro run | CPU, 47 s for 273 s of audio (0.17 x realtime) |
| Listener artefact | Whisper writes the spelled-out numbers as digits ("1919", "4.5", "14"), which costs every voice the same on H02, H05 and H07. The fair table drops those three lines |

WER and CER heard by large-v3, on the 9 lines without numbers (`e51/scores-large-nonumbers.json`):

| Voice | WER mean | WER max | CER mean | Lines over 0.15 |
|---|---|---|---|---|
| kokoro hf_alpha | 0.085 | 0.200 | 0.054 | 2 / 9 |
| kokoro hf_beta | 0.064 | 0.200 | 0.050 | 1 / 9 |
| kokoro hm_omega | 0.074 | 0.133 | 0.035 | **0 / 9** |
| kokoro hm_psi | 0.082 | 0.200 | 0.037 | 1 / 9 |
| zonos3 Ananya_hi_F_1 | 0.121 | 0.200 | 0.044 | 3 / 9 |
| zonos3 Arjun_hi_M_1 | 0.093 | 0.200 | 0.053 | 2 / 9 |

On all 12 lines (`scores-large-*.json`), WER means are 0.107–0.134 for Kokoro and 0.136–0.152 for ZONOS3. The studio's
small listener scores every voice 0.30–0.42 (`scores-small.json`), so it is too weak to judge Hindi and must not gate a
Hindi dub. **Verdict on the numbers:** Kokoro already answers its own open question (four usable Hindi voices, hm_omega
the clearest), and ZONOS3-Mini does not beat it on intelligibility. ZONOS3 could still win on naturalness or voice
cloning, which only the operator's ear can judge: `data/models/bakeoff/e51/compare/<engine>-<voice>.wav`.

### E52 result (2026-12-03): ACE-Step 1.5 makes clean instrumental beds in seconds, but they do not loop

| Field | Value |
|---|---|
| Run | `run_capped.sh` (120 s cooldown): 362 s wall, of which load 291.9 s (first-run download of 9.4 GB into `src/checkpoints/`); 8.0–15.8 s per 45 s bed; peak VRAM 3,339 MiB (guard 3,620 MiB), 63 °C, cgroup peak 12,993 MiB, min MemAvailable 11,605 MiB |
| Deviation | the 0.6B LM was not downloaded by `initialize_service` ("5Hz LM model not found"), so every bed is DiT-only with no LM planning |
| Power | six samples read 149.65–156.71 W at **0 % GPU use and 52–54 °C**, all during the model load (16:39:42–16:41:05). Power that high at no load with no heat matches the bad readings seen in E44, not real draw. It is recorded here and not explained away; the guard did not stop the run |

| Bed | ACE LUFS | ACE true peak | ACE seam dB | Procedural LUFS | Procedural seam dB | Words heard (both) |
|---|---|---|---|---|---|---|
| calm | −21.0 | −1.0 | −36.0 | −28.3 | 3.2 | 0 |
| devotional | −14.8 | −1.0 | −22.4 | −29.2 | 4.1 | 0 |
| epic | −15.7 | −1.0 | −24.7 | −29.0 | 1.9 | 0 |
| tense | −17.6 | −1.0 | −11.2 | −28.9 | 2.1 | 0 |
| upbeat | −19.4 | −0.9 | −25.2 | −28.3 | −1.3 | 0 |

No vocal bleed in any bed. Each ACE bed ends in its own fade (seam −11 to −36 dB), so unlike the procedural loop it
cannot be stretched. Adopting it means asking ACE-Step for the episode's exact length (it takes 10–600 s) rather than
looping. **The decision is the operator's ear:** `data/models/ace-step-1.5/e52/compare/<mood>-procedural-then-ace.wav`
(procedural first, then ACE, both normalised to −16 LUFS).

### P-001 and P-002 decisions (2026-12-03)

The operator took the recommendation on both. **P-001:** Hindi stays on Kokoro, `hm_omega` first, and ZONOS3-Mini goes to
`ruled_out` in `ops/model-watch.yaml`. **P-002:** ACE-Step 1.5 is adopted as a channel opt-in, `music: ace-step-1.5` in
`channel.yaml`; every format keeps `procedural`. `AceStepMusic` (`studio/providers/music.py`) runs
`scripts/ace_music_run.py` in ACE-Step's venv under `run_capped.sh` with E52's settings. It asks for the episode's length
(10–600 s), trims to it and fades, and falls back to the procedural bed, saying why in `music.json`, when it has no venv,
the run fails, or the episode is over 600 s. Tests: `tests/test_music_acestep.py` (12 tests). Fast suite 495 passed,
2 skipped. One real bed through the provider: devotional, 37.4 s requested and delivered, 48 kHz stereo, 46 s wall
including a 10 s cooldown, 3,440 MiB VRAM, 14.8 W, 56 °C. The first attempt fell back to procedural because
relative paths broke under the guard's working directory; that was fixed and tested
(`test_paths_handed_to_the_guard_are_absolute`). No channel is opted in yet, and the licence row still has `verified_on: null`.

## E53: dialogue pace for the pilot cartoon voices (P-004)

**Why.** The operator found the pilot's voices "a bit robotic, not real human like" (2026-12-05). The faceless format
speaks at `tts_speed: 1.1` with pauses capped at 250 ms inside a beat and 400 ms after it, values tuned for a narrator
the operator found slow. At 1.1, REQ-020's pace band is 185 × 1.1 = 203.5 wpm, so lines at 191–201 wpm passed while
`check_durations` flagged them against 185. **Inputs:** the first 10 lines of each EP01 script, in the cast's voices.
**Variants (CPU only, Kokoro-82M):** A as rendered (1.1, 250/400 ms caps); B speed 1.0 with the authored pauses; C speed
0.95 with the authored pauses; D and E (English) speed 1.0 with other voices (character C `af_heart`, character B `am_michael` or
`am_fenrir`, character A `af_bella` or `af_nicole`); D (Hindi) speed 1.0 with character B on `hm_omega`. **Output:**
`data/models/bakeoff/p004/*.wav`. **Decision:** the operator's ear. **Code:** a channel may now set `tts_speed`,
`pause_cap_ms` and `beat_pause_cap_ms` in `channel.yaml` (`ChannelPolicy.apply`; test
`test_a_channel_sets_its_own_pace_and_the_format_default_stays`). No channel sets them until the operator picks.

## E54: lip-sync on a cartoon dialogue shot, MuseTalk 1.5 video-to-video (P-003)

**Why.** The faceless format has no lip-sync stage, so A14B mouths move independently of the dialogue. **Input:**
Hindi EP01 shot 1 (character A alone, `close`, speaking a short Hindi line), cut from `picture.mp4` at 3.236–5.150 s,
scaled to 720x1280 at 25 fps, with the same span of `vo_en.wav`. **Run:** `scripts/musetalk_run.py` under
`run_capped.sh`, as the presenter uses it. **Measured:** SyncNet confidence and offset from the wrapper, peak VRAM,
wall time; the operator's eye on whether the 3D cartoon mouth holds up. **Stop rule:** if MuseTalk finds no face or the
mouth region visibly breaks the cartoon look, MuseTalk is ruled out for cartoons and the storyboard rule in
`channels/cartoon-pilot/STYLE.md` (no speaking close-ups, listeners with closed mouths) is the fix.

### E54 result (2026-12-05): MuseTalk does not work on the pilot cartoon cast; the storyboard rule is the fix

Character A is a non-human 3D character (a blob with an antenna and a large mouth), and MuseTalk's face detector and mouth model
are built for human faces. **Run 1** (shot 1 from 3.236 s, 50 frames): no face in 3 frames, including the opening frames,
so MuseTalk's own frame writer left a gap at index 0–4 and wrote no video (exit 1, 100 s wall, peak 7,206 MiB VRAM,
MemAvailable never under 13,847 MiB). **Run 2** (from 3.476 s, 42 frames): exit 0 in 92 s, peak 3,858 MiB, but the
output has 28 frames, the mouth region is a blurred smear over the cartoon mouth, and SyncNet could not score it ("no
16-frame window with a face and audio in 3 frames"). Evidence: `data/models/bakeoff/p003/compare.png` (top row A14B,
bottom row MuseTalk) and `side-by-side.mp4`. The A14B frames also show the second half of the problem: character A's mouth is
held wide open through the whole shot, whatever the line says. **Verdict:** stop rule met; MuseTalk stays the
presenter's fallback but is not used for cartoon shots. The fix for cartoons is the rule in
`channels/cartoon-pilot/STYLE.md`. Real cartoon lip-sync needs a model that generates the clip from the audio
(speech-to-video) rather than repainting a human mouth; that is a new watch item, not tested here.

### E53 result (2026-12-05): the operator chose variant B; the English pilot is re-voiced

The operator picked **B, speed 1.0 with the script's own pauses**. Both pilot `channel.yaml` files now set
`tts_speed: 1.0`, `pause_cap_ms: 4000` and `beat_pause_cap_ms: 4000` (4000 ms is the schema's pause maximum, so nothing
is cut). **English EP01** was re-run from B5 (`studio redo --from B5`, which reset LOCK 2 and LOCK 3). The voice went
from 49.97 s to 59.48 s, the pace advisories from several lines at 191–201 wpm to one line (chunk 12) at 116 wpm, just
under the 120 floor, and no line needed a re-voice. The new picture is 58.03 s and waits at LOCK 2. The approved cut
is kept as `master.voice-v1.mp4` and `vo_en.voice-v1.wav`. B6 took about 2 h 10 min of wall time, and the log shows
"Loading pipeline components ... 1:44:59": a weight load of about 1 h 45 min, not rendering. That is probably the same
slowdown as the A14B clips' 700 s against 198–319 s, and it has not been investigated. **Hindi EP01** is not re-voiced.
A dry run of its 21 lines at speed 1.0 with the authored pauses lengthens the episode from 59.2 s to 69.6 s and changes
the frame count of 19 of the 21 A14B clips (none falls back to Ken Burns). At about 700 s per clip, that is about
3.7 h of B6, and it waits on the operator.

## E55: audio-driven cartoon lip-sync, Wan 2.2 S2V-14B against LongCat-Video-Avatar 1.6 (P-007)

**Why.** E54 showed MuseTalk cannot repaint a cartoon mouth, and A14B mouths ignore the dialogue. S2V and LongCat
generate the clip from the audio, so they have no human face detector to miss character A. S2V already runs on this card
(E1/E2: Q4_K_M GGUF, 7,006 MiB VRAM, 16,762 MiB RAM, 41.0 min for 77 frames at 20 steps), so the 8 GB fit is
measured, not open. The open questions are cartoon and Hindi. **Input:** Hindi EP01 shot 1 as now cut (character A alone,
`close`, a short Hindi line), still `stills/2c9df1395899eadf.png` (the text gate's kept take), audio
`vo_en.wav` 3.414–6.163 s (the shot's span; the line is 3.414–5.163 s). Vertical 480x832, the A14B clips' size.
**Arms:** (a) S2V Q4_K_M as in `renderers/presenter-v2.3.yaml` (20 steps, cfg 6, uni_pc, shift 8, 16 fps, 45
frames); (c) LongCat 1.6 as in the same file (8 steps, 25 fps, one 93-frame segment) as the control. Arm (b), S2V
with the T2V lightx2v 4-step LoRA, runs only if (a) gives a usable cartoon mouth, since the LoRA only buys speed and
ComfyUI's docs say it costs quality on S2V. Both use the renderer code the presenter uses (`ComfyRenderer`), each
under `run_capped.sh`, one at a time, with a cartoon prompt and a negative without LongCat's anti-"style" words.
Seed 20261206. **Measured:** wall time, peak VRAM and RAM from the guard, frames written, and the operator's eye on
a side-by-side with the current A14B clip; SyncNet only if it finds a face (E54: it could not). **Stop rule:** OOM, a
kill by the guard, over 90 min for the chunk, or a mouth that is frozen, smeared or human. If both arms fail, P-007
is ruled out and the P-003 storyboard rule stays. Evidence goes to `data/models/bakeoff/p007/`.

### E55 result (2026-12-06): both audio-driven models give character A a mouth that follows the line; A14B's does the opposite

Both arms finished with no stop rule hit, on the same shot, still, audio and seed (20261206).

| Arm | Wall | Peak VRAM | RAM (guard) | Mouth-vs-voice r (best lag) | Mouth area speaking / quiet | Mouth area range |
|---|---|---|---|---|---|---|
| A14B (the clip in the pilot) | (B6) | | | **−0.50** (+4 f) | 7.1% / 10.5% | 1.5–13.8% |
| LongCat 1.6, 8 steps, 25 fps, 93 frames (69 used) | 891.7 s (render 808 s) | 6,862 MiB | cgroup peak 17,408 MiB, of which anon 1,707 MiB and swap 1,022 MiB; MemAvailable never under 15,826 MiB | **+0.62** (−1 f) | 1.6% / 1.0% | 0.7–2.4% |
| S2V Q4_K_M, 20 steps, cfg 6, 16 fps, 45 frames | 1,817.3 s (render 1,666 s) | 6,129 MiB | cgroup peak 16,232 MiB, anon 12,781 MiB, swap 950 MiB; MemAvailable down to 4,479 MiB | **+0.62** (0 f) | 2.4% / 1.6% | 1.0–3.8% |

**Measure.** `data/models/bakeoff/p007/sync_proxy.py`: per 30 fps frame, the share of dark-red mouth-interior pixels
in a fixed box over character A's mouth (the mask is checked in `mask-check.png`), against the speech RMS of the same frame;
Pearson r at the best lag of −4..+4 frames, with each model's `lipsync_delay_ms` applied. It is a proxy on one
2.75 s shot (82 frames), not SyncNet, which cannot score a cartoon (E54). **Reading.** A14B's mouth is open widest
when character A is silent: the pilot's mismatch, now measured. Both audio-driven models open the mouth on the syllables and
close it between them, at near-zero lag, and keep the 3D cartoon look: no smear, no human mouth, same character
(`compare.png`: rows A14B, LongCat, S2V). S2V articulates larger; LongCat's mouth is smaller and subtler. LongCat
took half S2V's time for 1.35x the length, needs nothing new on disk, and uses Whisper's multilingual encoder rather
than S2V's English wav2vec2. LongCat's 17,408 MiB cgroup peak is its weights in page cache (anon 1,707 MiB), not a
memory risk; S2V's 12.8 GB of anonymous memory is the tighter one. **Arm (b) held:** the lightx2v LoRA only buys S2V
speed, and LongCat already matches S2V's sync at half the time, so it runs only if the operator prefers S2V's look.
**Next, the operator's call:** watch `side-by-side.mp4` (A14B, LongCat, S2V with the line). Adoption would be a code
change (route a cartoon speaking shot to an audio-driven renderer in the faceless format), done through
`/agent-spec-sdlc`, after which the P-003 "no speaking close-ups" rule could be relaxed.

## E56: a learned upscaler for the cartoon channel, Real-ESRGAN against lanczos (2026-12-06)

**Why.** A comparison with a hosted video service (AITuber) found that the visible gap is mostly model class and native
resolution: they render 720p–1080p on hosted frontier models, while every cartoon clip here is made at 480x832 and
stretched to 1080x1920 with `flags=lanczos` (`renderers/cartoon-v1.yaml` `post.upscale`, and the A14B conform). The
operator wants to stay local and free. E13 rejected Real-ESRGAN for the photographic presenter (plastic skin, identity
drift), but that objection is about skin; it had never been tried on the 3D cartoon cast, where a clean, flat surface is
the look. **Objective, written before the run:** on one cached LongCat clip and one cached A14B clip, compare four ways
to the master size: lanczos (today), lanczos plus a light unsharp mask, Real-ESRGAN `realesr-general-x4v3`, and
Real-ESRGAN `realesr-animevideov3`. Each model runs at 4x and is brought down to 1080x1920 with today's lanczos
fill-and-crop and x264 veryfast crf 18. Pass: clearly sharper by eye, no halos or redrawn shapes, and no added flicker
on static pixels.

| Field (E56) | Value |
|---|---|
| Inputs | LongCat Hindi EP01 shot 1, `data/cache/presenter/work/73638e70d6c01d2a/retimed.mp4` (480x832, 30 fps, 114 frames); A14B `data/cache/wan-a14b/work/f79a1b64be69464d/30fps.mp4` (480x832, 30 fps, 84 frames, character B at the shelves) |
| Models | `realesr-general-x4v3.pth` (already on disk) and `realesr-animevideov3.pth` (downloaded from the Real-ESRGAN v0.2.5.0 release, 2,504,012 B, sha256 `b8a83768…18b75d`). Both SRVGGNetCompact (32 and 16 convolutions); the repository is BSD-3-Clause (`data/models/realesrgan/LICENSE`), commercial use allowed. No `licenses.yaml` entry yet |
| Code | `data/reference/e56/{run.sh,sr_run.py,compare.py}`: fp16 in MuseTalk's venv, batches of 4 frames, under `scripts/run_capped.sh` with a temperature-gated cooldown. The first run stopped at import (`srvgg_arch.py` imports `basicsr`, not installed); `sr_run.py` now stubs that one registry decorator |
| Wall time / peaks | 14–19 s per clip for anime-v3, 12–16 s for general-x4v3 (about 6–8 fps of output); torch peak 1,184 MiB VRAM; card peak 64.9 W, 59 °C; cgroup ≤ 1,425 MiB. 4,696 MiB of the card was held before every job with no Linux process on it (the Windows host's, not measured) |
| Scores, LongCat (lanczos / unsharp / general / anime) | sharpness 11.1 / 14.4 / **74.9** / 24.9; edge sharpness 60.9 / 83.8 / **696.4** / 210.3; flicker on static pixels (79% of the frame) 0.072 / 0.106 / 0.089 / 0.088 luma levels |
| Scores, A14B | sharpness 43.6 / 60.9 / **380.6** / 155.3; edge sharpness 216.2 / 317.5 / **3,241.3** / 1,192.5; flicker on static pixels (39% of the frame) 0.140 / 0.251 / 0.256 / 0.263 |
| Output | `data/reference/e56/out/` (each variant, `*.scores.json`, `*.crop.png` 1:1 crops, `*.full.jpg`), `data/reference/e56/E56-side-by-side.mp4` (lanczos, general-x4v3 and anime-v3 side by side, both clips) |
| Reading | Both models pass. general-x4v3 is the clear gain: character A's eyes, brows, magnifier rim and teeth, and character B's hair, glasses and moustache get clean outlines with no halos, while the background bokeh stays soft (it sharpens edges, not blur). Shading on the faces goes slightly flatter, which suits the 3D cartoon look. anime-v3 sits about halfway. The unsharp mask adds almost nothing and the most flicker. The static-pixel flicker of every variant stays under 0.3 of one luma level, which cannot be seen. The scores are proxies; motion is judged by eye in the side-by-side |
| Decision | Adopted for the cartoon cast (operator, 2026-12-06): general-x4v3. `renderers/cartoon-v2.yaml` is cartoon-v1 with `post.sr` (`scripts/sr_run.py` under the guard, after RIFE) in place of the lanczos `upscale` filter; a channel's A14B clips opt in with `hero_upscale: realesr-general-x4v3` in channel.yaml (`WanA14B.upscale`, after the retime; the 16 fps render is reused). Licence row `realesr-general-x4v3` added with `verified_on: null`, so B9 blocks a real master until a human reads the LICENSE. Smoke run of the wired `Upscaler` on the LongCat clip: 114 frames in 19.2 s, 1,184 MiB, 55 C. No channel is switched yet. Not for the photographic presenter (E13) |
