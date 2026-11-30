# 03: LongCat-Video-Avatar 1.6 as a presenter model

Task 3 of the video-quality project. LongCat-Video-Avatar 1.6 was rendered from the same
portrait and the same `line.wav` as the S2V and EchoMimicV3 baselines, then scored with
`scripts/video_quality_score.py` exactly as `01-REFERENCE.md` ("How to score a new
candidate") prescribes. Every number here comes from a scorer JSON, a render log, the
Hugging Face API or a file on disk on 2026-11-22. **[HIGH]** unless marked otherwise.

## 1. Availability (Hugging Face API, `?blobs=true`, read 2026-11-22)

| Repo | Revision | What it holds | Licence |
|---|---|---|---|
| `meituan-longcat/LongCat-Video-Avatar-1.6` | acfc6282 (2026-11-13) | Official 1.6. `base_model/` bf16 DiT, 6 shards, 31.71 GB; `base_model_int8/` weight-only int8 DiT, 4 shards, 15.88 GB; `loraA/lora.safetensors` (DMD LoRA) 2.52 GB; `loraB/lora.safetensors` (OPSD LoRA) 2.52 GB; `whisper-large-v3/` (full model, 3.09 GB fp16 safetensors); `vocal_separator/Kim_Vocal_2.onnx` 66.8 MB. No text encoder or VAE: those come from `meituan-longcat/LongCat-Video`. | MIT (card + GitHub `LICENSE`, © 2025 Meituan) |
| `meituan-longcat/LongCat-Video` | 03b55529 | Base model. Needed by the official code for `text_encoder/` (umT5-XXL, 5 shards, 22.72 GB fp32), `tokenizer/` and `vae/` (507.6 MB). | MIT |
| **`Comfy-Org/LongCat-Video-Avatar`** (used) | **440839e1** (2026-11-18) | ComfyUI repack of 1.6: `diffusion_models/longcat-avatar-1.6_int8_convrot.safetensors` 15,973,977,752 B; `loras/longcat-avatar-1.6_dmd_lora_rank128_bf16.safetensors` 1,261,613,464 B; `loras/longcat-avatar-1.6_opsd_lora_rank128_bf16.safetensors` 1,261,613,464 B; `audio_encoders/whisper_large_v3_encoder_fp16.safetensors` 1,273,994,472 B; `text_encoders/umt5_xxl_fp16` 11.37 GB and `umt5_xxl_int8_convrot` 5.69 GB; `vae/wan_2.1_vae.safetensors` 253.8 MB | MIT, `base_model: meituan-longcat/LongCat-Video-Avatar-1.6` |
| `TeamAIQ/LongCat-Video-Avatar-1.6-INT8-ConvRot` | a0da3924 | Third-party single-file int8 convrot DiT, 16.87 GB, plus the official LoRAs | MIT (third party) |
| `Jacob121294/LongCat-Video-Avatar-1.6-fp8` | 6d78272c | Only a conversion script; **no fp8 weights published** | MIT |
| `Kijai/LongCat-Video_comfy` | 2546df46 (2025-12-22) | WanVideoWrapper weights for **1.0/1.5 only**: `Avatar/LongCat-Avatar-single_fp8_e4m3fn_scaled_mixed_KJ` 16.90 GB, bf16 31.75 GB, distill LoRA 1.26 GB, refinement LoRA 2.47 GB | MIT |
| `vantagewithai/LongCat-Video-Avatar-1.5-GGUF-ComfyUI` | — | GGUF of **1.5** (Q4_K_M 12.07 GB … Q8_0 19.08 GB). **No 1.6 GGUF exists** on the Hub (search for "LongCat-Video-Avatar"/"LongCat-Avatar", 40 repos) | — |

**Same files already on disk.** The Comfy-Org repack's `umt5_xxl_fp16` has the same sha256
(`7b8850f1…`) as `Comfy-Org/Wan_2.1_ComfyUI_repackaged`'s, so LongCat's text encoder *is*
Wan's umT5-XXL. The fp8 version of it that S2V uses
(`umt5_xxl_fp8_e4m3fn_scaled.safetensors`, local sha256 `c3355d30…`, matching the Wan
repack's LFS id) was therefore reused. The VAE is byte-identical too (local sha256
`2fc39d31…` = the LongCat repack's LFS id). Both were read in place through
`extra_model_paths.yaml`; nothing in `data/models/comfyui/` was written.

**Recommended inference settings for 1.6** (model card and
`run_demo_avatar_single_audio_to_video.py` on `main`, read 2026-11-22): 25 fps, 93-frame
segments with 13 condition frames for continuation, 480p = 832x480 (720p = 1280x768),
distilled 8 steps with text and audio guidance 1.0, `--mix_steps 4 --mix_alpha 1.0` (first
4 steps DMD LoRA, last 4 OPSD LoRA), seed 42, a fixed negative prompt, Kim_Vocal_2 vocal
separation of the input audio, no loudness normalisation for 1.6.

## 2. Licences and proposed `licenses.yaml` rows

Not added to `licenses.yaml`: the rows below are proposals for a human to verify.

| Weight | Licence | Training-data note |
|---|---|---|
| LongCat-Video-Avatar 1.6 DiT and its DMD/OPSD LoRAs | MIT (card, repo `LICENSE`). The card adds that the licence grants no rights to Meituan trademarks or patents. | The card and README name no training datasets. |
| whisper-large-v3 encoder | Apache-2.0 (`openai/whisper-large-v3` card) | "1 million hours of weakly labeled audio and 4 million hours of pseudo-labeled audio" — sources not named; no non-commercial term. |
| umT5-XXL (Wan repack, already on disk) | Apache-2.0 (`google/umt5-xxl`; Comfy-Org repack apache-2.0) | Already in use by S2V. |
| Wan 2.1 VAE (already on disk) | Apache-2.0 | Already in use by S2V. |
| Kim_Vocal_2 (official route only; not used here) | Not stated in the LongCat repo — would need checking before use | — |

**The WenetSpeech (non-commercial) problem of LongCat 1.0 and EchoMimicV3 does not apply:**
1.6 ships no `chinese-wav2vec2-base`; its audio encoder is whisper-large-v3 (file list
above). 1.0 (`meituan-longcat/LongCat-Video-Avatar`) still ships it.

```yaml
  # Proposed 2026-11-22 (Task 3). Card read by the agent; a human must set verified_on.
  longcat-video-avatar-1.6: {licence: MIT,        commercial: true,  verified_on: null, card_read: 2026-11-22,
                      card: "https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6",
                      checkpoint: "Comfy-Org/LongCat-Video-Avatar@440839e1 longcat-avatar-1.6_int8_convrot + dmd/opsd LoRAs",
                      note: "MIT; no trademark or patent grant. Training data not named. 1.6 uses whisper-large-v3, not chinese-wav2vec2-base (WenetSpeech, non-commercial), which only 1.0 ships."}
  longcat-whisper-large-v3: {licence: Apache-2.0, commercial: true,  verified_on: null, card_read: 2026-11-22,
                      card: "https://huggingface.co/openai/whisper-large-v3",
                      checkpoint: "Comfy-Org/LongCat-Video-Avatar@440839e1 whisper_large_v3_encoder_fp16"}
```

## 3. Route chosen and why

| Route | 1.6 support | Weights | RAM risk | Verdict |
|---|---|---|---|---|
| **ComfyUI PR #17831** (kijai, "Add LongCat-Video-Avatar 1.6 support", open, head `e245f09`, updated 2026-11-19) | **Yes, written for 1.6** (DMD/OPSD split samplers, Whisper large-v3, continuation, condition-frame cache) | Comfy-Org repack; int8 DiT 15.97 GB | ComfyUI caps pinned RAM at 13,794 MiB here (`MAX_PINNED_MEMORY = ram + swap − 16 GiB`), the rest streams from the mmapped file; the same mechanism held S2V at 16.8 GB | **Chosen** |
| WanVideoWrapper | 1.0/1.5 only (last LongCat commit "Initial LongCatAvatar 1.5 support", 2026-05-23; no 1.6 weights in `Kijai/LongCat-Video_comfy`) | fp8 16.90 GB (1.5) | similar, plus new pip requirements | Rejected: not 1.6 |
| Official `LongCat-Video` code | Yes | bf16 31.7 GB or int8 15.9 GB DiT + 22.7 GB fp32 umT5 + full whisper; flash-attn 2, torchrun | High: no layer streaming for 8 GB, torch 2.6/cu124 pins | Fallback only |

The PR was merged onto the installed ComfyUI commit in a **separate checkout**:
`data/models/longcat/ComfyUI`, branch `longcat-eval` = f99de88 (the S2V commit) + merge of
`pull/17831/head` (merge base e9afbcc, 2026-11-15; 5 PR commits; clean merge, 8 files,
+725/−7). No requirement changes in the PR.

**RAM estimate made before downloading.** Pinned weights ≤ 13,794 MiB (the cap, from
ComfyUI's formula and S2V's `render.log`) + about 3.0 GB of process overhead (S2V: 16,762 −
13,794) + decoded frames about 1 GB ≈ **18–19 GB**, under the 20 GB stop line. The
condition-frame cache is charged against the same pin budget
(`model_longcat.py:select_cond_cache`, `model_base.LongCatVideo.get_writable_model`). The
measured peak was higher; see §5.

## 4. Install

| Item | Value |
|---|---|
| Folder | `data/models/longcat/` (gitignored by `data/models/`) |
| Code | `ComfyUI/` at f99de88 + PR #17831 (`git log`: `a0737b1d8 Merge branch 'pr17831' into longcat-eval`) |
| venv | `data/models/longcat/.venv`, uv 0.12.1, Python 3.12.2, installed from the S2V venv's `uv pip freeze` (106 packages, torch 2.11.0+cu128, comfy-kitchen 0.2.41, transformers 5.24.0). `uv pip freeze` of the new venv is **identical** to the S2V one (`logs/longcat-venv-freeze.txt`). `torch.cuda.get_device_capability()` = (12, 0). |
| Runner | `run_workflow.py` (copy of the S2V runner, same flags `--cache-none --reserve-vram 1.0`, plus `--validate-only`); `build_workflow.py` writes `workflow.json` and `config.json`; `render.sh` runs it with the monitors |
| Model paths | `ComfyUI/extra_model_paths.yaml`: LongCat files from `data/models/longcat/dl/`, VAE and umT5 fp8 read in place from `data/models/comfyui/dl/` |
| Download | `download.sh`: 4 files, one at a time, each checked for size and LFS sha256 (`logs/download.log`). **19,771,199,152 B (19.77 GB)**, 11 min 20 s at about 29 MB/s. |
| Smoke test | `run_workflow.py --validate-only`: "VALID 25 nodes". `comfy_kitchen` CUDA and Triton backends are disabled (cu128 torch), so int8 matmuls run on the eager backend. |

## 5. Run L1 (like-for-like)

**Config.** Every node value is in `data/models/longcat/out/L1/config.json`, which embeds the
API graph (`workflow.json`, 25 nodes).

| Field | Value |
|---|---|
| Inputs | `host01_ref.png` = host-01 `ref-v1-3bd216cdee2a.png` (sha256 `a8ec266a…`, 1280x720, centre-cropped and scaled to 832x480 by the node) and `line.wav` (sha256 `16f07d7f…`, 4.8125 s, 16 kHz mono) |
| Model | `UNETLoader` longcat-avatar-1.6_int8_convrot, weight_dtype default; `CLIPLoader` umt5_xxl_fp8_e4m3fn_scaled, type wan; `VAELoader` wan_2.1_vae; `AudioEncoderLoader` whisper_large_v3_encoder_fp16 |
| Resolution / fps | 832x480 (upstream's 480p bucket), 25 fps |
| Segments | Upstream recipe: 93-frame segments, 13 overlap frames. Segment 1: frames 0–92, `video_frame_offset` 0, seed 42. Segment 2 (continuation from segment 1's decoded frames): offset 80, seed 43, its first 13 frames dropped (`trim_image`). 173 frames generated, **the first 121 (4.84 s) kept** to match the audio |
| Sampling | `KSamplerSelect` euler; `BasicScheduler` simple, 8 steps, denoise 1.0; `SplitSigmas` at 4. `SamplerCustom` #1: DMD LoRA 1.0, add_noise on, cfg 1.0, sigmas 0–4. `SamplerCustom` #2: OPSD LoRA 1.0, add_noise off, cfg 1.0, sigmas 4–8 (= upstream `--mix_steps 4 --mix_alpha 1.0`, as in the PR's example workflow). Shift 7.0 (the model's default in `supported_models.LongCatVideo`) |
| Guidance | text 1.0, audio 1.0 (`audio_strength` 1.0; distilled, so there is no guidance pass) |
| Other node values | `mode` single_speaker, `ref_frame_index` 10, `ref_mask_frame_range` 0, `overlap_frames` 13, no `LongCatCache` node (cache "auto") |
| Prompt | "A woman with dark shoulder-length hair, glasses, a white collar and a dark teal sweater stands in a quiet room in front of a large wall map and speaks to the camera. She talks naturally, with natural head movement, blinking, changing facial expressions and hand gestures. Static camera, photographic, 35mm lens, soft window light." |
| Negative | Upstream's fixed negative prompt (`run_demo_avatar_single_audio_to_video.py:77`) |
| Not replicated | Upstream's Kim_Vocal_2 vocal separation (the ComfyUI node has none; `line.wav` is clean speech) |
| Runner | `render.sh L1 832 480` → `run_workflow.py` in-process, `--cache-none --reserve-vram 1.0` |

**Runtime and resources** (`out/L1/peaks.txt`, `gpu.csv` from `nvidia-smi … -l 5`, `mem.log`
from `free -m` every 5 s, `watchdog.log` MemAvailable every 1 s):

| Item | Value |
|---|---|
| Result | `success=True`, exit 0, watchdog never fired |
| Wall time | **1,321 s** (22.0 min) for 173 frames. Sampling 1,141 s: segment 1 4:54 (DMD) + 5:00 (OPSD), segment 2 4:38 + 4:29; steady state 64–76 s per step, first step of each sampler 89–95 s (model initialisation). The other ~180 s: model loads, text and audio encoding, two VAE decodes, PNG writes |
| Per output second | **273 s** per kept second (1,321 / 4.84); 191 s per generated second (1,321 / 6.92). S2V 511, EchoMimicV3 643 |
| Peak VRAM | **6,868 MiB** (nvidia-smi), under the 8,151 MiB card |
| GPU power / utilisation | peak 92.4 W, mean 79.2 W over 231 samples above 60 W; mean utilisation 88.8% over all 265 samples (93% over busy samples) |
| Peak system RAM | **22,118 MiB** (MemTotal − minimum MemAvailable 1,916 MiB, during the first sampling step at about 130 s); `free` "used" peaked at 21,724 MiB. **Swap use grew from 702 to 2,181 MiB.** S2V peaked at 16,762 MiB by the same measure |
| Pinned budget | "Enabled pinned memory 13794"; DiT "15231MB Staged. 480 patches attached"; the umT5 (6,419 MB staged) was not unloaded ("0 models unloaded") before the DiT loaded |

**The RAM estimate was about 3 GB low.** I estimated 18–19 GB; the run peaked at
22.1 GB, which breaks the benchmark's "RAM ≤ 20 GB" render-performance floor and pushed
1.5 GB into swap. It never got within 400 MB of the 1,500 MB kill line. The extra comes
from the umT5 staying resident next to the DiT, and the condition-frame cache sharing the
pin budget. **[MEDIUM]** on that attribution: it is read from the log lines above, not
profiled.

**Outputs** (`data/models/longcat/out/L1/`): `png/` (173 frames), `frames.mp4` (first 121
frames, libx264 crf 12, the file scored), `frames-all173.mp4`, `clip.mp4` (frames + `line.wav`,
for review), `config.json`, `workflow.json`, logs, `contact-sheet.png`,
`face-crops-a.png`, `face-crops-b.png`, `hands.png`, `seam-89-96.png`.

## 6. Scores

```bash
data/models/musetalk/.venv/bin/python scripts/video_quality_score.py \
  --src data/models/musetalk/src --video data/models/longcat/out/L1/frames.mp4 \
  --audio data/models/echomimicv3/spike/line.wav \
  --ref-image channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png \
  --out data/reference/scores/longcat-L1.json
```

Comparison with the baselines. S2V and EchoMimicV3 come from `data/reference/scores/s2v.json`
and `emv3.json`, LongCat from `longcat-L1.json`, and the run rows from the render logs.
Each row is judged on its own; there is no aggregate.

| Metric | Floor → target | S2V (E2) | EchoMimicV3 (E3) | **LongCat L1** | LongCat vs floor |
|---|---|---|---|---|---|
| Resolution / fps (native) | 720 → 1080 short side after post | 832x480 @16 | 1024x576 @25 | 832x480 @25 | same as S2V; native 25 fps |
| SyncNet confidence / offset | ≥ 0.60, ≤ 80 ms → ≥ 0.90, ≤ 40 ms | 0.87 / 40 ms | 0.682 / 0 ms | **0.087 / +80 ms** | **fails** (see below) |
| SyncNet similarity in sync | — | 0.631 | 0.528 | 0.338 | — |
| *Diagnostic: video delayed 2 frames* | | | | *0.826 / 0 ms, similarity 0.756* | *would pass the floor* |
| Face px at 1080 short side | ≥ 300 → ≥ 400 | 284 | 274 (146 px at 576) | 284 (126 px, medium 0.263) | fails (like S2V) |
| Face sharpness | ≥ 80 → ≥ 100 | 162.2 | 113.1 | 140.8 | passes target |
| Frame sharpness | ≥ 40 → ≥ 60 | 148.3 | 96.3 | 158.5 | passes target |
| Noise σ | ≤ 1.0 → ≤ 0.6 | 0.90 | 0.47 | 1.05 | fails, marginally |
| Flicker | ≤ 0.6 → ≤ 0.45 | 0.218 | 0.229 | 0.252 | passes target |
| Luma / contrast / saturation | luma 50–120, contrast 35–70 | 156 / 70 / 0.29 | 155 / 71 / 0.28 | 153 / 71 / 0.29 | luma fails, as for all candidates (high-key input portrait) |
| Camera speed | ≥ 2 (edit) | 0.0 static | 0.0 static | 0.03 static | edit's job |
| Body motion mean / p95 (px/s) | 8 / 25 → 15 / 40 | 8.29 / 32.0 | 2.12 / 3.18 | 6.37 / 13.79 | fails both |
| Head yaw / pitch range (°) | 20 / 10 → 35 / 12 | 12.7 / 15.5 | 10.4 / 5.4 | **25.9** / 9.9 | yaw passes (first candidate to), pitch 0.1° short |
| Mouth activity | ≥ 0.015 (0.018–0.035) | 0.0284 | 0.0177 | 0.0309 | passes target |
| Blinks | ≥ 1 in a 5 s+ clip | present (25/min) | none | none (0/min) | absent; clip is 4.84 s |
| Identity cosine mean / min (SFace) | 0.70 / 0.50 → 0.80 / 0.65 | 0.750 / 0.589 | 0.845 / 0.803 | 0.775 / 0.533 (25 frames, 0 faceless) | passes floor, below target |
| Wall s per output second | ≤ 600 | 511 | 643 | **273** | passes |
| Peak VRAM | ≤ 8,151 MiB, no spill | 7,006 | 7,875, spilled | 6,868 | passes |
| Peak system RAM | ≤ 20 GB | 16,762 MiB | 13,765 MiB | **22,118 MiB**, 1.5 GB to swap | **fails** |

**Lip-sync: a constant 80 ms mouth lead, not bad sync.** The scorer counts a window as in
sync only when its best audio shift is within ±1 frame. The averaged similarity peaks at
+2 frames (audio late, i.e. the mouth moves 80 ms early), so almost no window counts.
Delaying the same frames by 2 frames (`tpad=start=2`, first frame cloned) and re-scoring
gives **0.826 at 0 ms** with similarity in sync 0.756, the highest similarity of any
candidate (`out/L1/diag-delay2f-score.json`, diagnostic only; the official score stays
0.087). This is the same failure MuseTalk had before its `LEAD_FRAMES = 3` fix. Whether the
lead comes from LongCat 1.6 itself or from the PR's audio windowing
(`LongCatAvatarToVideo`: whisper features resampled from 50 Hz to 25 fps, ±2-frame windows)
is **[UNKNOWN]**: it needs either the official pipeline on the same input or a second line.

## 7. What the frames show

From `contact-sheet.png` (frames 0, 17 … 119), `face-crops-a/b.png` (face at 2x, every 8th
frame), `hands.png`, `seam-89-96.png` and full-size `png/frame_00035_.png`:

- **Facial realism.** Photographic, and the closest of the three candidates to the input
  portrait's look. Freckles, skin texture, the earrings, the glasses rims and the hairline
  are kept. Skin is slightly warmer and smoother than the portrait. Teeth are the weak
  spot: soft, and in several frames (about 48, 104 and 112) they carry a **teal-green tint, as
  if she wore aligners**, probably the sweater colour bleeding into a low-detail region.
- **Expression.** The strongest of the three candidates. Brows rise and knit, the
  forehead wrinkles, the mouth is asymmetric, lips round on "o" sounds, and teeth show on
  open vowels. The gaze shifts. Frame 34 is a wide-open, brows-up "excited" face that may be
  more animated than a calm presenter line wants.
- **Head.** Clear tilts and turns, matching the 25.9° yaw range. It is the first candidate
  past the 20° floor.
- **Gestures and hands.** Real gestures: a palm-up right hand rises to the waist at about
  frame 51, and both hands open outward at frames 89–96. The hand at frame 51 has five
  plausible fingers, slightly soft. **The gestures happen at the bottom edge of a
  medium-wide frame**, partly cut off, which is why body-motion p95 is only 13.8 px/s.
  Tighter framing would not show them at all; a wider or taller framing, or a prompt that
  lifts the hands, is needed.
- **Identity.** The same woman throughout. Some pursed-lip and head-turned frames narrow the
  face (SFace min 0.533), and no frame looks like a different person.
- **Temporal.** No flicker or boiling was seen in the sampled frames. No jump at the
  segment seam (frames 89–96 run continuously through the continuation at frame 93).
  Background (map lettering, window) is stable. No blink anywhere in 4.84 s: the eyes stay
  open in every sampled frame.
- **Artefacts.** The teeth tint above; the map's fake lettering is inherited from the
  portrait. No warped hands or extra fingers were seen.

The human rubric (L R E G I T S) needs an operator review of `out/L1/clip.mp4`. My
frame-only reading is about R3 (teeth), E4, G3, I4, T4; L cannot be judged from stills.

## 8. Why no L2

L2 required L1 to finish within the memory limits **and** to pass the lip-sync and identity
floors. Identity passed (0.775 / 0.533), but the raw lip-sync failed (0.087), and peak RAM
(22.1 GB, with swap) broke the 20 GB limit. A 720p run (1280x768, about 2.4x the tokens of
832x480) would add activation and condition-cache memory to a run that already swapped,
so it was not attempted.

## 9. Verdict: PROMISING, with three blockers

LongCat-Video-Avatar 1.6 is the most expressive candidate measured so far. It has the
largest head motion (yaw 25.9° against S2V's 12.7°), the most mouth activity, and visible
brow and forehead acting. It renders a usable 832x480 clip at 25 fps in 273 s per output
second, about half S2V's 511, within 6.9 GB VRAM. Its sharpness and flicker beat the
targets, and identity passes the floor. Lip-sync is strong once a constant 2-frame lead is
removed (0.826).

It does not pass as rendered:

1. **Lip-sync lead.** It scores 0.087 raw because of a constant 80 ms mouth lead. A
   2-frame delay in post (as MuseTalk's `LEAD_FRAMES`) fixes it on this clip. Before relying
   on it, confirm on at least two more lines that the lead is constant, and find whether it
   is the PR or the model.
2. **RAM.** It peaks at 22.1 GB with 1.5 GB in swap, above the 20 GB limit. Next try
   `--disable-pinned-memory` (weights then stream from the page cache, which can be
   reclaimed) or unload the text encoder before sampling. If neither brings the peak under
   20 GB, run it on the Windows host (31.4 GB).
3. **Body motion.** p95 is 13.8 against the floor of 25, because the gestures are cut off
   at the frame's bottom edge. Framing and prompt levers to test: wider or 9:16 framing,
   "gestures at chest height".

Also open: noise 1.05 (marginal; check after the post chain), no blinks in 4.84 s, the
teal tint on the teeth, and ComfyUI PR #17831 not yet merged upstream. The checkout pins
`e245f09`.

**Next step.** Run L1b: the same config with `--disable-pinned-memory` and a 2-frame delay
in post, on two more lines. Measure peak RAM and the raw SyncNet offset per line, then
decide whether LongCat goes into Task 5's final comparison against S2V.

## 10. S2V setup left untouched (how it was verified)

These were captured before the first change and again after the render
(`data/models/longcat/logs/`):

| Check | Before vs after |
|---|---|
| `uv pip freeze` of `data/models/comfyui/.venv` (106 lines) | identical (`s2v-venv-freeze-before.txt` / `-after.txt`) |
| sha256 of the sorted path + size + mtime list of every file in that venv | identical, `c3922888…` |
| `data/models/comfyui/ComfyUI` HEAD, `git status --porcelain` count, `custom_nodes/` listing, ComfyUI-GGUF HEAD | identical (f99de88, 0 changes, 6ea2651) |
| Files under `data/models/comfyui/` newer than the "before" snapshot | none. Only the `.git` directory entry's own mtime moved, consistent with git's transient `index.lock` from the read-only `git status` checks |

The shared VAE and umT5 were only read (`extra_model_paths.yaml`). `licenses.yaml` was not
edited.

## 11. Reproduce

```bash
cd data/models/longcat
./download.sh                 # 4 files, size + sha256 checked (skips files already present)
./render.sh L1 832 480        # builds workflow.json + config.json, renders, logs, peaks.txt
# then mux/trim: first 121 PNGs -> out/L1/frames.mp4 (25 fps, libx264 crf 12), and score as in §6
```
