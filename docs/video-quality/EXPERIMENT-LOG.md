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
