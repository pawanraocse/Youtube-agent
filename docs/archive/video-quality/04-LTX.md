# 04: LTX-2.5 as a presenter model (audio-to-video)

Task 4 of the video-quality project. The operator asked for "LTX-2.5"; it is the newest
Lightricks release (`Lightricks/LTX-2.5`, 22B, 2026-10-11). This document answers whether it
can lip-sync to a given audio file, renders it from the same portrait and `line.wav` as the
other candidates, and scores it with `scripts/video_quality_score.py` exactly as
`01-REFERENCE.md` prescribes. Every number comes from a scorer JSON, a render log, the Hugging
Face or GitHub API, or a file on disk on 2026-11-22. **[HIGH]** unless marked otherwise.

**Verdict: PIPELINE COMPONENT.** LTX-2.5 officially supports image + given audio → video
(class (a) on paper), and run X1 produced the most animated performance of any candidate
(head, brows, blinks, gestures), fast and within the memory limits. But as rendered on this
machine it fails three floors: raw lip-sync 0.522 (0.696 with a 1-frame delay, diagnostic),
identity mean 0.692 (floor 0.70) and face sharpness 52 (floor 80). It is a motion/performance
stage, not yet a finished presenter shot. §9 has the reasoning and the next step.

## 0. Crash during this task, and the safeguards that followed

At **10:47 the Windows host bugchecked (0x154 plus a WHEA fatal hardware error)**, the third
crash with this signature. At that moment `download.sh` (second pass) had just verified the
int8 DiT (10:44:36) and was re-hashing the 26 GB Gemma file it had already verified at
10:23:35, i.e. a long sequential read. RAM was not the trigger: the only render before it (X0)
had been killed by the watchdog at 19,966 MiB. The suspect is sustained heavy disk/memory IO on
a possibly faulty SSD or RAM **[MEDIUM]** (coordinator's diagnosis; not independently tested).

From the resume onward these were binding, and X1 ran under all of them:

1. No re-run of `download.sh`, no re-hash of verified files. Only one new file (UD-Q4_K_XL GGUF)
   was downloaded and hashed once, inside `systemd-run --user --scope -p MemoryMax=2G ionice -c3 nice`.
2. Every heavy process ran in `systemd-run --user --scope -p MemoryMax=17G -p MemorySwapMax=1G`,
   plus the MemAvailable watchdog (kill below 4,100 MiB, which also covers the 2,500 MB rule).
3. Weights must stay resident: no per-step streaming from the SSD. The render logged disk reads
   from `/proc/diskstats` every 5 s and would have killed itself on > 300 MB/s for > 120 s.
4. The cached text conditioning from X0 (same prompt, verified identical) was reused; Gemma was
   not loaded again.
5. One render, then score. No X2 (§8).

`.wslconfig` was lowered to 20 GB by the coordinator (effective only after a WSL restart, which
was not done). WSL was not restarted and `.wslconfig` was not touched by this task.

## 1. Availability (HF API `?blobs=true`, GitHub API; read 2026-11-22)

| Repo / source | Revision | What it holds | Gated | Licence |
|---|---|---|---|---|
| **`Lightricks/LTX-2.5`** | 49b093a3 (2026-10-11) | Split, Comfy-aligned pack. DiT: `ltx-2.5-22b-{distilled,dev}-transformer-bf16` 42,018,190,584 B each; `…-comfy-int8-convrot` 21,504,034,224 B each (ComfyUI only); `distilled-transformer-nvfp4` 18,721,548,408 B. Text encoder: `gemma4-12b-with-proj-ltx-2.5-bf16` 26,263,858,182 B, `…-comfy-int8-convrot` 15,372,969,374 B. `vae/ltx-2.5-video-vae-bf16` (DiffVAE, diffusion decoder) 1,472,223,346 B; `video-vae-conv-bf16` 1,452,269,922 B; `audio-vae-bf16` (audio VAE + vocoder) 364,866,540 B. Spatial ×2 upscaler 995,778,752 B; temporal ×2 261,944,000 B; distilled LoRA (for dev) 8,899,889,568 B; duration head 3,843,690 B. Card tags include `audio-to-video`. | **Yes** (auto-approval click-through; files return 401 without login) | LTX-2.x Community License |
| `Lightricks/LTX-2.5-Diffusers` | 4791a110 | Diffusers pack (transformer, connectors, text encoder, prompt enhancer, diffusion decoder…) | Yes | LTX-2.x |
| `Lightricks/LTX-2.3`, `LTX-2` | c1521179, 64f65d09 | Previous 22B and 19B releases (fp8/fp4 variants for 2.x) | No | LTX-2 Community |
| `unsloth/LTX-2.5-GGUF` | ac3c540c (2026-10-16) | GGUF of distilled and dev: Q2_K 8.46 GB … **UD-Q4_K_XL 14.00 GB** … Q5_K_M 15.63 … Q6_K 17.81 … **Q8_0 22.78 GB**, BF16 42.03 GB; plus byte-identical copies of the official TE bf16, audio VAE, conv VAE and upscaler. Card: "tested … in ComfyUI through ComfyUI-GGUF"; LPIPS vs bf16 (distilled): UD-Q4_K_XL 0.320, Q5_K_M 0.316, Q6_K 0.274, Q8_0 0.242 | No | LTX-2.x (quantised derivative, not an official release) |
| `unsloth/LTX-2.5-FP8` | 9001a61f | FP8 19.06 GB, INT8-ConvRot 25.11 GB, text encoder INT8-ConvRot 13.03 GB (Unsloth Studio layout) | No | LTX-2.x |
| `comfyicu/LTX-2.5` | 1026e00f | Third-party mirror. DiffVAE and int8-convrot distilled DiT are **byte-identical** to Lightricks' LFS ids; its int8 TE (09a89e08…, 15,372,971,786 B) is **not** identical to the current official one | No | LTX-2 Community |
| `Comfy-Org/gemma-4` | 63d0f7c4 | Plain Gemma 4 (12B, E2B, E4B) for ComfyUI; no LTX projection | No | Apache-2.0 |
| `Lightricks/LTX-2.3-22b-IC-LoRA-DubIt` | — | Dub-It IC-LoRA (2.3 only): re-generates speech in an existing video with matched lips | No | LTX-2.x |
| `Lightricks/LTX-2` GitHub (`ltx-pipelines`) | daa6b16 (2026-11-19) | `a2vid_two_stage.py` (audio-to-video), `dubit.py`, `ti2vid_*`, `dfr_pipeline.py`, `distilled.py` | — | code Apache-2.0, weights LTX-2.x |
| `Lightricks/ComfyUI-LTXVideo` GitHub | ced6bad (2026-11-12) | `example_workflows/2.5/LTX-2.5_A2V_Two_Stage_Distilled.json` | — | — |

No lip-sync or talking-head LoRA exists for 2.5 (Lightricks' 2.5 LoRAs are Layout-To-Render,
SDR-To-HDR, Ingredients, Refine-Details, Alpha-Gen, Pixel-Spatial-Upscaler, Restore,
Clean-Plate, Deblur, Decompression, Day-To-Night, Colorization, Water-Simulation, Cinemagraph,
Slow-Motion-Control). None is needed: audio conditioning is native (§3).

**ComfyUI readiness.** The installed ComfyUI f99de88 (v0.46.0) supports LTX-2.5 natively:
Gemma 4 12B "with proj" detection (`comfy/sd.py:1995`), the DiffVAE
(`comfy/ldm/lightricks/vae/na_diffusion_decoder.py`, `sd.py:641`), the AV model and all nodes
used here, and its template package ships `video_ltx2_5_i2v.json` and `video_ltx2_3_ia2v.json`
(image+audio→video for 2.3). ComfyUI-GGUF 6ea2651 (still upstream HEAD) loads the LTX-2.5
GGUFs as arch `ltxv`. No new custom node or pip install was needed.

## 2. Licences and proposed `licenses.yaml` rows

Not added to `licenses.yaml`; proposals for a human to verify.

| Weight | Licence | Notes |
|---|---|---|
| LTX-2.5 DiT, VAEs, upscaler, the `gemma4-12b-with-proj-ltx-2.5` text encoder | LTX-2.x Community License Agreement (`LICENSE-2_x` at LTX-2 daa6b16, copy in `data/models/ltx/logs/`) | §2.1: free for any purpose for entities with annual revenue **< $10,000,000**; at or above that a paid Commercial Use Agreement is needed (revenue counts the whole group). §3.5: transferring derivatives (fine-tunes, LoRAs) needs Licensor notice. §5: Licensor claims no rights in Output. §6: comply with AI regulations (EU AI Act, California AI Transparency Act) and **do not remove or circumvent watermarking, metadata or disclosure features**; the opt-in VideoSeal/AudioSeal marking in `ltx-pipelines` is not part of ComfyUI, so nothing was removed. Attachment A item 7 bans impersonating others without consent (our host is a synthetic character). |
| unsloth UD-Q4_K_XL GGUF | Same agreement (quantised derivative; unsloth ships the LICENSE) | Not an official Lightricks release |
| Gemma 4 base | Apache-2.0 per `Comfy-Org/gemma-4`'s card (base `google/gemma-4-12B-it`) **[MEDIUM]**; the LTX-modified encoder file itself ships under the LTX-2.x licence | |

**Training data.** The LTX-2.5 card names no training datasets. **[UNKNOWN]** beyond that.

**The gate.** `Lightricks/LTX-2.5` is gated behind a click-through acceptance; no HF token is
configured on this machine, and accepting a licence is the operator's decision. Every file used
was fetched from an ungated redistribution and, where it is an official file, checked against
**Lightricks' own LFS sha256** (which the public API lists): audio VAE `c52733d3…`, upscaler
`eb5a71fe…`, DiffVAE `847e14ca…`, TE bf16 `ef724361…`, int8 DiT `c4279eef…` — all identical.
The GGUFs are unsloth's own files (Q8_0 `110f262a…`, UD-Q4_K_XL `55442750…`). **Before any
production use the operator should accept the agreement on the official repo** and record it.

```yaml
  # Proposed 2026-11-22 (Task 4). Card and LICENSE read by the agent; a human must set verified_on.
  ltx-2.5:          {licence: LTX-2.x Community License, commercial: true, verified_on: null, card_read: 2026-11-22,
                     card: "https://huggingface.co/Lightricks/LTX-2.5",
                     checkpoint: "unsloth/LTX-2.5-GGUF@ac3c540c distilled UD-Q4_K_XL + Lightricks DiffVAE, audio VAE, x2 upscaler, gemma4-12b-with-proj (bf16)",
                     note: "Free only while annual revenue < $10M (whole group); paid agreement above. Do not strip watermark/disclosure features (s.6). No impersonation without consent (Att. A 7). Official repo is gated: accept the agreement there. Training data not named."}
```

## 3. Does LTX-2.5 lip-sync to a given audio file? Yes, natively (class (a) on paper)

Primary sources:

1. **`Lightricks/LTX-2` → `packages/ltx-pipelines/src/ltx_pipelines/a2vid_two_stage.py`**
   (`A2VidPipelineTwoStage`, commit daa6b16): "Two-stage audio to video generation pipeline.
   Stage 1 generates video at half the target resolution with audio conditioning (video-only
   denoising, audio frozen), then Stage 2 upsamples by 2x and refines…". `stream_chunks`:
   "Audio is the frozen source latent both stages; decoded output is the original waveform."
   It takes `--audio-path` and image conditioning (`--image`). The pipeline doc
   (`docs/pipelines.md` §7) adds that "the original audio waveform is passed through and
   returned in the output".
   https://github.com/Lightricks/LTX-2/blob/main/packages/ltx-pipelines/src/ltx_pipelines/a2vid_two_stage.py
2. **Official LTX docs, "Audio-to-Video"** (docs.ltx.io/open-source-model/usage-guides/audio-to-video):
   an LTX-2.5 ComfyUI workflow; "You supply an audio clip — music, speech, or ambience — and
   the workflow holds it fixed while generating video…"; audio tokens are "held frozen through
   both stages, so the model generates video to match fixed audio rather than generating new
   audio"; optional first-frame image; CFG 1 in both stages. Workflow file:
   `Lightricks/ComfyUI-LTXVideo/example_workflows/2.5/LTX-2.5_A2V_Two_Stage_Distilled.json`.
3. **ComfyUI's own template** `video_ltx2_3_ia2v.json` (image + audio → video, LTX-2.3), same
   mechanism: `LTXVAudioVAEEncode` → `SetLatentNoiseMask(SolidMask 0)` → `LTXVConcatAVLatent`.
4. The model card's pipeline tags include `audio-to-video`.

So the mechanism is native to the joint audio-video DiT, with no adapter: the given waveform
is encoded to audio latents, frozen (noise mask 0), and the video stream denoises against it
through the model's audio↔video cross-attention. Whether that yields broadcast-grade
lip-sync for TTS speech is an empirical question; Lightricks' docs describe the use as
"music, speech, or ambience" and "motion and pacing follow the sound", and do not claim
talking-head lip accuracy. The answer from X1 is in §6.

Not used: **Dub-It** (2.3 only; it replaces dialogue in an existing clip, generating the new
speech itself) and the PyTorch pipeline (needs the bf16 42 GB DiT plus offload; no RAM headroom).

## 4. Setup

| Item | Value |
|---|---|
| Folder | `data/models/ltx/` (gitignored by `data/models/`) |
| Code | `ComfyUI/` cloned via `file://` from the S2V checkout, detached at **f99de88** (same commit as S2V); `custom_nodes/ComfyUI-GGUF` cloned from GitHub at **6ea2651** (same as S2V); `custom_nodes/ltx_cond_cache.py` (this task's two nodes: save/load CONDITIONING to `.pt`, so Gemma runs in its own process) |
| Python | **LongCat's venv, run unchanged** (`../longcat/.venv/bin/python -I -B`: isolated mode, no bytecode writes, nothing installed) |
| Model paths | `ComfyUI/extra_model_paths.yaml` → `data/models/ltx/dl/` |
| Runner | `run_workflow.py` (copy of LongCat's) with `--cache-none --reserve-vram 1.0 --disable-auto-launch --disable-pinned-memory`; `build_workflow.py` writes `encode.json`, `workflow.json`, `config.json`; `render.sh` runs encode then render, each in the 17 GB cgroup with GPU/RAM/disk logging and watchdogs; `post.sh` makes `frames.mp4`, `clip.mp4`, contact sheet |
| Inputs | `host01_ref.png` = host-01 portrait (sha256 `a8ec266a…`, 1280x720); `line_pad.wav` = `line.wav` (sha256 `16f07d7f…`, 4.8125 s, 16 kHz mono) + 27.5 ms of trailing silence = 4.84 s, so the audio latent covers 121 frames at 25 fps exactly (sha256 `6848ad81…`; first 4.8125 s bit-identical to `line.wav`) |
| Downloads | `download.sh` (5 files, 09:52–10:23, 51,876,393,636 B), its second pass (int8 DiT, 21,504,034,224 B, then the crash), `logs/download3.log` (UD-Q4_K_XL, 14,000,234,880 B, 11:00–11:08). **Total 87.38 GB downloaded; X1 used 43.10 GB of it** (TE 26.26 for X0's encode, UD-Q4_K_XL 14.00, DiffVAE 1.47, upscaler 1.00, audio VAE 0.36). The Q8_0 GGUF (22.78 GB) and the int8 DiT (21.50 GB) are on disk but unused; they can be deleted on the operator's word. |

### Configuration history (why UD-Q4_K_XL)

| Attempt | DiT | Outcome |
|---|---|---|
| X0 smoke test (640x384, 25 frames) | unsloth **Q8_0** GGUF, 22.78 GB | Text encode in its own process: **26 s, 3,310 MiB peak RAM** (the 25 GB bf16 Gemma streamed file-backed with pinned memory off). Render: stage 1 sampled, then the **watchdog killed it at 19,966 MiB** (min MemAvailable 4,068) as the upsampler loaded. Cause, read from the code: ComfyUI-GGUF copies every offloaded weight out of its mmap into anonymous RAM after the first load (`nodes.py`, "Attempting to release mmap"), here 17,090 MB. Logs: `out/X0-gguf-killed/`. |
| (not run) | official **int8-convrot**, 21.50 GB | Loaded through the core `UNETLoader` it stays file-backed (as Gemma did), but under the post-crash 17 GB cgroup it could not stay in page cache and would have been re-read from the SSD at every step, the IO pattern implicated in the crash. Rejected under safeguard 3. |
| **X1** | unsloth **UD-Q4_K_XL**, 14.00 GB (Unsloth Dynamic 2.0 mixed precision; LPIPS 0.320 vs bf16, card) | 4,994 MB on the GPU + 8,625 MB anonymous RAM, resident for the whole run; read from disk once |

## 5. Run X1

**Config.** Every node value is in `data/models/ltx/out/X1/config.json` (embeds both graphs).
The graph is the official LTX-2.5 A2V two-stage distilled workflow, flattened into core nodes.

| Field | Value |
|---|---|
| Resolution / fps | **Final 1344x768, stage 1 672x384; 121 frames at 25 fps = 4.84 s.** Why: ≥ 720 short side as asked; final size must divide by 64; 1.75:1 is the closest such size to the portrait's 16:9; 1920x1088 (the official default) would add decode memory (a 3 GB float frame tensor) inside a 17 GB cap that the GGUF copies already half fill. 25 fps because LTX's audio latents run at 25/s, it matches the other candidates, and the scorer re-encodes at 25 anyway (30 fps would be resampled away). |
| Models | `UnetLoaderGGUF` ltx-2.5-22b-distilled-UD-Q4_K_XL; `VAELoader` ltx-2.5-video-vae-bf16 (DiffVAE); `VAELoader` ltx-2.5-audio-vae-bf16; `LatentUpscaleModelLoader` spatial ×2 |
| Text | `CLIPLoader` gemma4-12b-with-proj-ltx-2.5-bf16 (type ltxv) in a separate process (X0's encode, reused; prompt verified identical); `LTXVConditioning` frame_rate 25 |
| Prompt | "A medium shot of a woman with dark shoulder-length hair, glasses, a white collar and a dark teal sweater, standing in a quiet room in front of a large wall map. She looks into the camera and speaks to the viewer in a clear, engaged presenter voice, saying: "So why was the canal turning ships away, with an ocean at each end?" Her lips, jaw and teeth move precisely with every syllable. She tilts her head slightly, raises her eyebrows on the question, blinks naturally, and lifts one hand to chest height in an open, explaining gesture. Static camera at eye level, photographic, 35mm lens, soft window light, natural skin texture." The quoted line is `line.wav`'s transcript (faster-whisper small: "So why was the canal turning ships away with an ocean at each"), following the LTX prompting guide's advice to quote dialogue. |
| Negative | "pc game, console game, video game, cartoon, childish, ugly" (LTX-2.5 template default) |
| Image | `ImageScale` lanczos 1536x864 (= the template's "longer side 1536"), `LTXVPreprocess` img_compression 18; `LTXVImgToVideoInplace` strength 0.7 (stage 1) and 1.0 (stage 2) |
| Audio | `TrimAudioDuration` 0–4.84 s → `LTXVAudioVAEEncode` → `SetLatentNoiseMask` with `SolidMask` 0 (frozen); the same frozen latent re-attached in stage 2 |
| Stage 1 | `SamplerCustomAdvanced`, euler_ancestral, `CFGGuider` cfg 1.0, `ManualSigmas` 1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0 (8 steps), `RandomNoise` 42 |
| Stage 2 | `LTXVLatentUpsampler` ×2; euler, cfg 1.0, sigmas 0.909375, 0.725, 0.421875, 0.0 (3 steps), seed 42 |
| Decode | `VAEDecodeTiled` 512 / 64 / 128 / 32 (official A2V setting), video only; `SaveImage` PNGs. `frames.mp4` = PNGs at 25 fps, libx264 crf 12; `clip.mp4` adds `line.wav` |

**Runtime and resources** (`out/X1/peaks.txt`, `render-gpu.csv`, `render-mem.log`,
`render-watchdog.log`):

| Item | Value |
|---|---|
| Result | `success=True`, exit 0, no watchdog fired |
| Wall time | **380 s** for the render process (encode reused; X0's encode took 26 s). Stage 1: 8 steps in 59 s (7.4 s/step). Stage 2: 3 steps in 69 s (23 s/step). The other ~240 s: process start, reading the 14 GB GGUF, the mmap-release copy, image/audio encode, latent upsampling, DiffVAE tiled decode, 121 PNG writes (not broken down further) |
| Per output second | **78.5 s** (380 / 4.84); with the 26 s encode, 83.9 s. S2V 511, EchoMimicV3 643, LongCat 273 |
| Peak VRAM | **7,860 MiB** (nvidia-smi), under 8,151; ComfyUI ran the DiT partially loaded (no shared-memory spill reported) |
| GPU power / utilisation | peak 125.3 W; mean 77.8 W over 49 samples above 60 W; mean busy utilisation 70% |
| Peak system RAM | **16,840 MiB** (MemTotal − minimum MemAvailable 7,194 MiB, at about 147 s); `free` "used" peak 16,264 MiB; swap peak 1 MiB. System baseline before the run was about 2,360 MiB by the same measure |
| Disk reads | peak 644 MB/s (5-s samples); above 300 MB/s for 15 s in total, all while the model loaded; about 15 GB read over the run, i.e. the weights once. The 300 MB/s × 120 s abort never came close |

**Outputs** (`data/models/ltx/out/X1/`): `png/` (121), `frames.mp4` (scored), `clip.mp4`
(with `line.wav`, for review), `config.json`, `workflow.json`, `encode.json`, logs,
`contact-sheet.png`, `face-crops.png` (every 10th frame), `face-native.png` (frames 28, 75,
110 at native pixels), `hands.png` (frames 96–120), `diag-delay1f.mp4`, `diag-delay1f-score.json`.

## 6. Scores

```bash
data/models/musetalk/.venv/bin/python scripts/video_quality_score.py \
  --src data/models/musetalk/src --video data/models/ltx/out/X1/frames.mp4 \
  --audio data/models/echomimicv3/spike/line.wav \
  --ref-image channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png \
  --out data/reference/scores/ltx-X1.json
```

(run inside an 8 GB `systemd-run` scope). Baselines from `s2v.json`, `emv3.json`,
`longcat-L1.json`; run rows from the render logs. Each row stands alone; no aggregate.

| Metric | Floor → target | S2V (E2) | EchoMimicV3 (E3) | LongCat L1 (E5) | **LTX-2.5 X1** | X1 vs floor |
|---|---|---|---|---|---|---|
| Resolution / fps (native) | 720 → 1080 short side after post | 832x480 @16 | 1024x576 @25 | 832x480 @25 | **1344x768 @25** | passes 720 natively |
| SyncNet confidence / offset | ≥ 0.60, ≤ 80 ms → ≥ 0.90, ≤ 40 ms | 0.87 / 40 ms | 0.682 / 0 ms | 0.087 / +80 ms | **0.522 / +40 ms** | **fails** confidence; offset passes |
| SyncNet similarity in sync | — | 0.631 | 0.528 | 0.338 | 0.385 | — |
| *Diagnostic: video delayed 1 frame* | | | | *(delay 2: 0.826 / 0)* | *0.696 / 0 ms, sim 0.489* | *would pass the floor* |
| Face px at 1080 short side | ≥ 300 → ≥ 400 | 284 | 274 | 284 | 287 (204 px at 768, medium 0.266) | fails (framing, like all) |
| Face sharpness | ≥ 80 → ≥ 100 | 162.2 | 113.1 | 140.8 | **52.2** | **fails** |
| Frame sharpness | ≥ 40 → ≥ 60 | 148.3 | 96.3 | 158.5 | 94.3 | passes target |
| Noise σ | ≤ 1.0 → ≤ 0.6 | 0.90 | 0.47 | 1.05 | 0.511 | passes target |
| Flicker | ≤ 0.6 → ≤ 0.45 | 0.218 | 0.229 | 0.252 | **0.129** | passes target (lowest) |
| Luma / contrast / saturation | luma 50–120, contrast 35–70 | 156 / 70 / 0.29 | 155 / 71 / 0.28 | 153 / 71 / 0.29 | 151 / 70 / 0.29 | luma fails, as for all (high-key portrait) |
| Camera speed | ≥ 2 (edit) | 0.0 static | 0.0 static | 0.03 static | 0.02 static | edit's job |
| Body motion mean / p95 (px/s) | 8 / 25 → 15 / 40 | 8.29 / 32.0 | 2.12 / 3.18 | 6.37 / 13.79 | **8.55 / 30.0** | passes both floors |
| Head yaw / pitch range (°) | 20 / 10 → 35 / 12 | 12.7 / 15.5 | 10.4 / 5.4 | 25.9 / 9.9 | **60.5 / 39.8** | passes target (see note) |
| Mouth activity | ≥ 0.015 (0.018–0.035) | 0.0284 | 0.0177 | 0.0309 | 0.0237 | passes target |
| Blinks | ≥ 1 in a 5 s+ clip | present (25/min) | none | none | **present (37.2/min)** | passes |
| Identity cosine mean / min (SFace) | 0.70 / 0.50 → 0.80 / 0.65 | 0.750 / 0.589 | 0.845 / 0.803 | 0.775 / 0.533 | **0.692** / 0.569 (25 frames, 0 faceless) | mean **fails by 0.008**; min passes |
| Wall s per output second | ≤ 600 | 511 | 643 | 273 | **78.5** | passes (fastest) |
| Peak VRAM | ≤ 8,151 MiB, no spill | 7,006 | 7,875, spilled | 6,868 | 7,860 | passes |
| Peak system RAM | ≤ 20 GB | 16,762 MiB | 13,765 MiB | 22,118 MiB | **16,840 MiB** (17 GB cgroup) | passes |

**Lip-sync.** The raw score fails (0.522 at +40 ms). The best offset is one frame (40 ms, mouth
early), and delaying the frames by one frame (`tpad=start=1:start_mode=clone`) gives 0.696 at
0 ms (`out/X1/diag-delay1f-score.json`, **diagnostic only**; the official score stays 0.522).
Even shifted, similarity in sync (0.489) is below S2V's 0.631 and LongCat's shifted 0.756, so
the shapes are weaker, not just early. One clip cannot say whether the 1-frame lead is
constant **[LOW]**.

**Head pose note.** 60.5°/39.8° is the largest of any candidate and above the reference reel
(50°/21°). The frames show clear turns, tilts and nods, but not 60° of yaw; the six-point
`solvePnP` estimate is probably inflated by wide-open mouths and the tilted glasses
**[MEDIUM]**. It is still clearly the most head motion measured.

## 7. What the frames show

From `contact-sheet.png`, `face-crops.png`, `face-native.png` and `hands.png`:

- **Expression and head — the strongest so far.** Brows rise on the question, the forehead
  wrinkles, eyes widen, the mouth takes rounded "o" shapes and open vowels with teeth, the head
  tilts, turns and nods, and she blinks. It reads as a person performing the line.
- **Body and gestures.** In the last second both hands come up to the waist and open outward
  in an explaining gesture (prompted). Hands are motion-blurred in movement; in the final
  frame the fingers are plausible but slightly elongated. A wristwatch appears that the
  portrait does not show. Gestures sit at waist height, low in frame, but visible.
- **Facial realism — the weak spot.** At native size the face is soft and slightly waxy:
  pores and fine hair are smeared, teeth are simplified white blocks, and the glasses' lenses
  carry a green tint/reflection. This matches face sharpness 52 (S2V 162). Likely causes: the
  4-bit-class quant, the 3-step refine and a 204 px face **[LOW]** (not isolated).
- **Identity.** The same woman, but she drifts: in the second half the face is rounder and
  younger-looking in some frames (e.g. frame 110), matching SFace mean 0.692.
- **Temporal / scene.** No flicker or boiling (flicker 0.129, the lowest). Two scene changes:
  she moves toward the camera in the second half so the framing tightens, and a white sheet of
  paper appears on the wall behind her mid-clip. The map's fake lettering is inherited.

Frame-only rubric reading (the operator should score `out/X1/clip.mp4`): about R2–3, E4, G3,
I3, T3, S3. L needs sound.

## 8. Why no X2

X2 required X1 to stay within limits **and** meet the lip-sync and identity floors (raw or
with an explainable constant shift). Limits held, and a 1-frame shift lifts lip-sync to 0.696,
but identity mean (0.692) is under 0.70 and face sharpness (52) is far under 80. The
coordinator's safeguard 5 says the same. X2 was not run.

## 9. Verdict: PIPELINE COMPONENT (performance/motion stage)

**What LTX-2.5 does better than every candidate so far:** head and face acting (yaw/pitch
ranges far above the others, brows, blinks), body motion that passes both floors, the lowest
flicker, clean noise, native 1344x768 at 25 fps, and speed: 78.5 s per output second against
S2V's 511. It also stays inside every resource limit (7.9 GB VRAM, 16.8 GB RAM) under the
17 GB cgroup, with the weights read from disk once.

**Why it is not a complete solution as rendered here:** raw lip-sync 0.522 (< 0.60), face
sharpness 52 (< 80), identity mean 0.692 (< 0.70). Officially it is a class (a) model (image +
given audio → video, the audio frozen and returned unchanged), but the lip accuracy it delivers
on TTS speech, on this quant, is below what S2V already gives.

**Role:** a performance generator whose output is finished by other stages: a lip-sync pass
(MuseTalk via `scripts/musetalk_run.py`, which redraws only the mouth over LTX's motion) and a
face restore/sharpen step, or the source of motion/gesture takes cut around close-ups from
another model. Its native audio-driven timing (gestures and head moves on the speech rhythm)
is the reason to keep it over plain image-to-video.

**Next step (for Task 5 or an operator decision):**
1. X1 + MuseTalk: run `scripts/musetalk_run.py` on `out/X1/frames.mp4` with `line.wav` and
   score it; it tests the (b) role directly and needs no LTX render.
2. If the operator wants LTX as a single-stage model: a higher-precision DiT (Q8_0 or int8,
   both already on disk) does not fit resident under the 17 GB cap; it needs the Windows host
   (31.4 GB) or a fixed WSL memory setup, after the hardware fault is cleared.
3. Accept the LTX-2.5 agreement on the official repo before any production use (§2).

## 10. S2V and LongCat setups left untouched

Captured before the first change (`logs/*-before.txt`, 09:5x) and after X1 (`logs/*-after.txt`):

| Check | S2V (`data/models/comfyui`) | LongCat (`data/models/longcat`) |
|---|---|---|
| `uv pip freeze` of `.venv` (106 lines) | identical | identical |
| sha256 of the sorted path + size + mtime list of every file in `.venv` | identical, `208eb5b4…` | identical, `935e7972…` (this venv was *run*, with `-I -B`) |
| ComfyUI HEAD, `git status --porcelain` count, `custom_nodes/` listing and their HEADs | identical (f99de88, 0, ComfyUI-GGUF 6ea2651) | identical (a0737b1, 0) |
| Files newer than the "before" snapshot | only the `.git` directory entry (both) and LongCat's `.git/index`, refreshed by the read-only `git status` checks themselves | |

`licenses.yaml`, `.env` and `.wslconfig` were not edited. Nothing was committed.

## 11. Reproduce

```bash
cd data/models/ltx
# weights: see download.sh (do not re-run on this machine; see §0) and logs/download3.log
COND_FROM=out/X0-gguf-killed/cond ./render.sh X1 1344 768 121 25 42   # omit COND_FROM to encode the prompt
./post.sh X1 25                                                      # png/, frames.mp4, clip.mp4, contact sheet
# then score as in §6
```
