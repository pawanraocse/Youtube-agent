# 02: Audit of the presenter implementation, the spikes and the re-time run

Task 2 of 7, run on 2026-11-22. This is a read-only audit. No model was run, nothing was
downloaded or installed, and no studio code, `licenses.yaml`, `.env` or secret file was
edited. Every number comes from a file on disk, a command run today, or a page named in the
text. Benchmarks and floors refer to `01-REFERENCE.md` §7. Confidence tags follow
`CLAUDE.md`: **[HIGH]** means read or measured this session, **[MEDIUM]** means a known
pattern not verified here, and **[LOW]** means an inference to check before acting on it.

**Verdict: PASS, with three operator decisions open (§10).**

---

## 1. Architecture: how the studio makes a presenter shot today

A presenter shot is a **still with a Ken Burns camera move, whose mouth MuseTalk redraws
afterwards**. No model in the studio generates presenter motion: head, hands and body come
from the still. **[HIGH]**

### Call path

| Step | File:line | What happens |
|---|---|---|
| Stage table | `studio/pipeline.py:25`, `:307` | `Stage.B6_SHOTS` → `b6_shots`, `Stage.B8_POST` → `b8_post` |
| Provider set | `studio/providers/__init__.py:38` `build()` | `local`/`youtube`/`live` read `fmt.providers` |
| Video provider | `__init__.py:54` → `_video()` `:113` | `formats/presenter.yaml` says `video: kenburns`, so `HybridVideo(KenBurns(), None)`. `WanI2V` (Wan2.2-TI2V-5B) is used only when `hero_video: wan-2.2-5b-ti2v` and only for `aivideo` shots (`:116`) |
| Lip-sync provider | `__init__.py:60` → `_lipsync()` `:92`, `:99` | `lipsync: musetalk` → `MuseTalkLipSync(data/models/musetalk/command.json)` |
| Identity | `__init__.py:60` | `"identity": None` on every real set (DEBT-005) |
| Shot kind | `studio/core/schemas.py:330` | storyboard `motion: presenter` = "the host speaks this line on camera, lip-synced" |
| Pass 1, stills | `studio/stages/media.py:171` `b6_shots`, `:190–205` | Flux2-klein-4b still at 1920x1080, with the host's reference plate |
| Pass 2, motion | `media.py:210` | **`'presenter': 'kenburns'`**: a presenter shot's motion string is rewritten to a Ken Burns move |
| Render | `media.py:247` → `HybridVideo.animate` `gpu.py:308` → `KenBurns.animate` `kenburns.py:38–60` | ffmpeg `zoompan`, 1920x1080, `FPS = 30` (`kenburns.py:17`), libx264 crf 18 |
| Lip pass | `media.py:253` → `_lipsync` `:140–168` | cuts the shot's slice of `vo_en.wav` (`:158`), calls `lips.sync` (`:160`) → `lipsync.py:53–66` runs `scripts/musetalk_run.py` as a subprocess and returns SyncNet `confidence`/`offset_ms`; writes `lipsync.json`, `identity.json` |
| Picture | `media.py:260` → `assemble.concat_with_transitions` `assemble.py:26` | stream copy when every cut is hard and no LUT is set (`:44–45` → `concat_clips` `:119`); otherwise re-encode at `fps=30`, crf 17 (`:84`, `:104`) |
| Master | `media.py:266` `b8_post`, `:289`, `:294` → `assemble.mux` `:209` | video stream-copied, AAC 192 kb/s, `+faststart`; captions burned into `master.mp4`, clean copy in `master_clean.mp4` |
| Verticals | `studio/render/verticals.py:16–23` | centre crop of the 16:9 master to 9:16, then scale to 1080x1920 |
| LOCK 3 | `studio/checks/quality.py:17–18`, `:35–75` | `LIPSYNC_FLOOR = 0.6`, `IDENTITY_FLOOR = 0.75`; a missing lip-sync measurement on a real render is a finding |

### Output spec a presenter clip must meet

Measured on `channels/autotest/episodes/EP01/master.mp4` today: **H.264 High, yuv420p,
1920x1080, 30/1 fps**, AAC LC 48 kHz stereo at 192 kb/s, 393.2 s. The verticals are
1080x1920 at 30 fps. `platforms/youtube-long.yaml` and `vertical.yaml` give the same sizes.
**[HIGH]**

A per-shot clip must therefore be **1920x1080, 30 fps, yuv420p H.264, no audio, and exactly
`frame_ms(s)` long** (`media.py:215–218`, whole 1/30 s frames between the shot's edges).
`WanI2V.animate` (`gpu.py:271–283`) shows the conform the studio already uses for a
generated clip: retime up to 2x, lanczos scale-and-crop to 1920x1080, `fps=30`, pad the last
frame, trim.

### Where a presenter model plugs in

The cleanest seam is the **video provider**, not the lip-sync provider:

1. Add a presenter renderer to `HybridVideo` (`gpu.py:290–312`) and route
   `kind == "presenter"` to it at `gpu.py:310`, the way `aivideo` goes to `hero`.
2. Stop rewriting the motion at `media.py:210`, so `"presenter:<camera>"` reaches the
   provider.
3. The renderer needs the line's audio, which `VideoProvider.animate` (`base.py:26–27`)
   does not carry. The same sidecar trick `WanI2V._prompt` uses (`gpu.py:171–178`, a
   `.motion.txt` next to the still) can carry the audio slice. Alternatively, `_lipsync`
   (`media.py:140`) can become the presenter step, because it already cuts the audio per
   shot and runs one GPU job at a time.
4. Keep `_lipsync` as an optional mouth pass after it (MuseTalk on top of the model's
   motion; §4, experiment R4).

**[HIGH]** for the call path. **[MEDIUM]** for the design: it is a proposal for Task 6.

### Findings on the current path

- **No episode on disk has exercised the presenter path.** autotest-EP01's `shots.json`
  has 110 `kenburns` and 19 `chart` shots and no `presenter` shot, so `_lipsync` returned
  early. **[HIGH]**
- **Possible frame-rate mismatch in the lip pass (to verify in Task 6).** The presenter base
  clip is 30 fps (`kenburns.py:17`), but `musetalk_run.py:153` calls MuseTalk with
  `fps=25`. On an all-cut, ungraded episode `concat_with_transitions` stream-copies the
  clips (`assemble.py:44–45`, `:124`), so a 25 fps clip would sit inside a 30 fps
  concat, or a 30 fps input would be rewritten at 25 fps and run longer than its shot. It
  was not run, so this is **[MEDIUM]**. Any presenter renderer must conform to 30 fps
  before the concat.
- **The verticals halve the presenter's resolution.** A centre crop of a 1920x1080 frame is
  607x1080, scaled 1.78x to 1080x1920. A face that measures 400 px on the master is
  400 px tall on the vertical but upscaled from 225 px of source width. **[HIGH]** for the
  arithmetic.
- **S2V, EchoMimicV3, LongCat and LTX have no `licenses.yaml` rows.** `check_licences`
  would refuse them once wired (`OWN_CODE` exemptions are `__init__.py:26`). **[HIGH]**

---

## 2. Spike inventory

### Environments

| | ComfyUI (S2V) | EchoMimicV3 | MuseTalk |
|---|---|---|---|
| Code | `data/models/comfyui/ComfyUI` at **f99de88** (2026-11-21, v0.46.0); custom node `ComfyUI-GGUF` at **6ea2651** (2026-01-12); runner `data/models/comfyui/run_workflow.py` | `data/models/echomimicv3/src` at **7e89489**; runner `run_spike.py`, launcher `spike/render.sh` | `data/models/musetalk/src` at **2536eaf**; wrapper `scripts/musetalk_run.py`, argv in `data/models/musetalk/command.json` |
| venv | `comfyui/.venv` (8.1 GB) | `echomimicv3/.venv` | `musetalk/.venv` (1.2 GB) |
| Python | 3.12.2 (pyenv) | 3.12.2 | 3.12.2 |
| torch / CUDA wheels | 2.11.0+cu128, cuda-runtime 12.8.90, cuDNN 9.19.0.56, triton 3.6.0 | 2.11.0+cu128, same CUDA/cuDNN | 2.11.0+cu128, same CUDA/cuDNN |
| Other | transformers 5.24.0, gguf 0.19.0, numpy 2.5.4, torchaudio 2.11.0 | diffusers 0.35.2, transformers 4.57.6, accelerate 1.16.0, opencv-headless 5.1.0.95 | diffusers 0.30.2, transformers 4.39.2, accelerate 0.28.0, onnxruntime-gpu 1.32.0, opencv-headless 4.9.0.80, numpy 1.26.4 |
| Attention | PyTorch SDPA ("Using pytorch attention"); no SageAttention, no xformers | SDPA | SDPA |

The ComfyUI log warns that `comfy_kitchen`'s CUDA kernels need torch built for cu130 or
newer, so that backend is **disabled** and the eager fallback runs. The driver supports
CUDA 13.1. **[HIGH]** (from `spike/retime/render.log`)

### Checkpoints on disk (sizes from `find -printf %s`)

**ComfyUI** (`data/models/comfyui/ComfyUI/models/*` are symlinks into `comfyui/dl/`, so
each file is stored once; 21 GB in `dl/`):

| File | Bytes | Source and licence |
|---|---|---|
| `dl/unet/Wan2.2-S2V-14B-Q4_K_M.gguf` | 13,861,697,120 | QuantStack/Wan2.2-S2V-14B-GGUF, revision f3e3bb57, apache-2.0. Tensor types: F32 793, BF16 67, Q4_K 280, Q6_K 120 |
| `dl/text_encoders/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` | 6,735,906,897 | Comfy-Org repack, revision 5df3a4a3, apache-2.0 |
| `dl/audio_encoders/split_files/audio_encoders/wav2vec2_large_english_fp16.safetensors` | 630,997,322 | Comfy-Org repack, revision 5df3a4a3, apache-2.0 (S2V's config names `wav2vec2-large-xlsr-53-english`) |
| `dl/vae/split_files/vae/wan_2.1_vae.safetensors` | 253,815,318 | Comfy-Org repack, revision 5df3a4a3, apache-2.0 |
| `dl/unet/.cache/huggingface/download/F7aLEa…8f5790d9.incomplete` | 209,977,344 | **A leftover partial download** from 2026-11-21 15:01, the time of the bugcheck. It is not used and can be deleted once the operator confirms. |

**EchoMimicV3** (`data/models/echomimicv3/weights/`, 23 GB):

| File | Bytes | Licence |
|---|---|---|
| `EchoMimicV3/echomimicv3-flash-pro/diffusion_pytorch_model.safetensors` | 3,727,671,120 | apache-2.0 |
| `Wan2.1-Fun-V1.1-1.3B-InP/diffusion_pytorch_model.safetensors` | 3,128,957,992 | apache-2.0 |
| `Wan2.1-Fun-V1.1-1.3B-InP/models_t5_umt5-xxl-enc-bf16.pth` | 11,361,920,418 | apache-2.0 |
| `Wan2.1-Fun-V1.1-1.3B-InP/models_clip_open-clip-xlm-roberta-large-vit-huge-14.pth` | 4,772,359,047 | apache-2.0 |
| `Wan2.1-Fun-V1.1-1.3B-InP/Wan2.1_VAE.pth` | 507,609,880 | apache-2.0 |
| `Wan2.1-Fun-V1.1-1.3B-InP/google/umt5-xxl/spiece.model` | 4,548,313 | apache-2.0 (tokenizer) |
| `Wan2.1-Fun-V1.1-1.3B-InP/xlm-roberta-large/sentencepiece.bpe.model` | 5,069,051 | MIT (tokenizer) |
| `chinese-wav2vec2-base/pytorch_model.bin` | 380,261,837 | MIT, but **pretrained on WenetSpeech, which is non-commercial** |

The two `tokenizer.json` files are 16.1 MB and 16.3 MB.

**MuseTalk** (`data/models/musetalk/src/models/`; verdicts in `licenses.yaml`):

| File | Bytes | `licenses.yaml` row |
|---|---|---|
| `musetalkV15/unet.pth` | 3,400,074,924 | `musetalk` (MIT) |
| `syncnet/latentsync_syncnet.pt` | 1,488,019,828 | `musetalk-syncnet` (OpenRAIL++-M) |
| `sd-vae/diffusion_pytorch_model.safetensors` | 334,643,276 | `musetalk-sd-vae-ft-mse` (MIT) |
| `whisper/model.safetensors` | 151,061,672 | `musetalk-whisper-tiny` (Apache-2.0) |
| `dwpose/dw-ll_ucoco_384.onnx` | 134,399,116 | `musetalk-dwpose` (Apache-2.0) |
| `s3fd/s3fd-619a316812.pth` | 89,843,225 | `musetalk-s3fd` (operator-allowed) |

The forbidden `face-parse-bisenet` weights are not on disk.

### Generation configs, read from the workflow and scripts

**Wan2.2-S2V-14B** (`data/models/comfyui/spike/s2v-workflow.json`, 14 nodes, API format):

| Node | Class | Inputs |
|---|---|---|
| 1 | UnetLoaderGGUF | `Wan2.2-S2V-14B-Q4_K_M.gguf` |
| 2 | CLIPLoader | `umt5_xxl_fp8_e4m3fn_scaled.safetensors`, type `wan` |
| 3 | VAELoader | `wan_2.1_vae.safetensors` |
| 4 | AudioEncoderLoader | `wav2vec2_large_english_fp16.safetensors` |
| 5 | LoadAudio | `line.wav` |
| 6 | AudioEncoderEncode | 4, 5 |
| 7 | LoadImage | `host01_ref.png` (md5 `11b2e54b…`, byte-identical to `channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png`, 1280x720) |
| 8 | CLIPTextEncode (+) | "A woman with glasses and a teal sweater stands in a quiet room in front of a wall map and speaks to the camera, asking a question. Natural head movement, blinking, small hand gestures, steady camera, photographic, 35mm lens, soft window light." |
| 9 | CLIPTextEncode (−) | "blurry, distorted face, extra fingers, deformed hands, static, frozen, text, watermark, cartoon, painting, low quality" |
| 10 | WanSoundImageToVideo | width 832, height 480, length 77, batch 1, audio 6, ref_image 7; **no `control_video`, no `ref_motion`** |
| 11 | ModelSamplingSD3 | shift 8.0 |
| 12 | KSampler | seed 20261121, steps 20, cfg 6.0, `uni_pc`, `simple`, denoise 1.0 |
| 13 | VAEDecode | not tiled |
| 14 | SaveImage | prefix `s2v-retime/frame` (PNG) |

Runtime, from `run_workflow.py` and `render.log`: `--cache-none --reserve-vram 1.0`,
`CacheType.NONE`, DynamicVRAM on, async weight offload on 2 streams, pinned memory
13,794 MB. The diffusion model ran with **"0.00 MB loaded, 13514.72 MB offloaded"**, so its
weights stream from pinned RAM every step. Weight dtype fp16 with no manual cast; the VAE ran
in bf16. The model's own conditioning code fixes the output at **16 fps**
(`comfy_extras/nodes_wan.py:900`, `fps = 16`) and resamples the audio features from 50 Hz to
30 Hz. **[HIGH]**

The official Wan2.2 S2V config (`wan/configs/wan_s2v_14B.py`, read today) uses
**shift 3, 40 steps and guide scale 4.5**, and allows the sizes 832x480, 480x832,
1280x720, 720x1280, 1024x704, 704x1024, 1280x704 and 704x1280, with 80 frames per clip and
optional `--pose_video` (DWPose-driven). The spike ran ComfyUI-template values instead: shift
8, 20 steps, CFG 6.0. **[HIGH]**

**EchoMimicV3-Flash** (`run_spike.py`, `spike/render.sh`, `spike/host01/metrics.json`):
1024x576 (from `--sample_size 768 768` and the image's aspect via `get_sample_size`),
117 frames at 25 fps (audio length × 25, rounded down to 4k+1), 8 steps,
`FlowUniPCMultistepScheduler` built with shift 1 and called with `shift=5.0`, text CFG 6.0,
audio CFG 3.0, `cfg_skip_ratio` 0, no dynamic CFG, TeaCache threshold 0.1 with the first 5
steps never skipped, seed 43 on a CUDA generator, bf16. umt5 runs on the CPU, and its
prompt embedding is cached to disk. Diffusers model CPU offload uses the order
`clip_image_encoder → transformer → vae`. The negative prompt is a hand-quality list
(`run_spike.py:63`). **[HIGH]**

**MuseTalk 1.5** (`scripts/musetalk_run.py:149–155`): v15 UNet, sd-vae, whisper-tiny,
`use_float16=True`, batch 8, `bbox_shift=0`, `extra_margin=10`, `fps=25`, audio padding 2/2,
`parsing_mode="jaw"` (jaw ellipse in place of BiSeNet), cheek widths 90/90, VRAM fraction
0.9, `LEAD_FRAMES = 3` delay (`:39`), output libx264 crf 18. **[HIGH]**

---

## 3. Re-time root cause

**Cause: a deterministic re-run of an identical graph with an identical seed.** The re-time was
built as a timing benchmark. `retime.sh`'s header says it re-times "with the same workflow as
2026-11-21", and it changes only the output folder and the monitoring. By design it could not
change quality. It was not a caching artefact. **[HIGH]**

### Evidence

1. **The two graphs differ only in the output prefix.** ComfyUI writes the executed graph into
   each PNG's `tEXt prompt` chunk. Diffing the E1 graph (`ComfyUI/output/s2v/frame_00001_.png`,
   written 2026-11-21 19:25:52) against the E2 graph (`ComfyUI/output/s2v-retime/frame_00001_.png`,
   written 22:26:06):

   ```
   E1 vs E2 embedded:
   node 14: E1={'class_type': 'SaveImage', 'inputs': {'images': ['13', 0], 'filename_prefix': 's2v/frame'}}
           E2={'class_type': 'SaveImage', 'inputs': {'images': ['13', 0], 'filename_prefix': 's2v-retime/frame'}}
   E2 embedded vs workflow file:
   (no differences)
   ```

   The inputs are the same too: `ComfyUI/input/line.wav` md5 `49eea873…`, `host01_ref.png` md5
   `11b2e54b…`. Both files date from 18:29 on 2026-11-21, before either render. The weights
   were not swapped: there is only one GGUF on disk.

2. **The decoded pixels are bit-identical.** The PNG files differ by 7 bytes (364,454 against
   364,461), only in the metadata chunk, because the prefix string is longer. Their IDAT is
   362,382 bytes in both. Hashing decoded frames:

   ```
   ffmpeg -i ComfyUI/output/s2v/frame_%05d_.png -f framemd5       (77 frames)
   ffmpeg -i ComfyUI/output/s2v-retime/frame_%05d_.png -f framemd5 (77 frames)
   identical=77 different=0
   first hashes: ae59825d1539608f7a295ec78e19ccc0, e5a64b84a091aa311113912e11cdb8b5, 753d8c88063a4944899ecdbde8c4931b (both sets)

   psnr PNG E1 vs E2:  PSNR r:inf g:inf b:inf average:inf min:inf max:inf
   psnr spike/s2v-host01.mp4 vs spike/retime/frames.mp4:  PSNR y:inf u:inf v:inf average:inf min:inf max:inf
   decoded MP4 frames (framemd5): identical=77 different=0
   ```

   ffprobe on both MP4s: H.264, 832x480, yuv420p, 16/1 fps, 77 frames, 4.813 s.
   `s2v-host01.mp4` also carries an AAC 16 kHz mono track; `retime/frames.mp4` has no audio.

3. **Not a cache.** Each run was a fresh Python process. `run_workflow.py` passes
   `--cache-none` and `CacheType.NONE` (the log says "Disabling intermediate node cache"),
   and `retime.sh` deleted `ComfyUI/output/s2v-retime/*.png` before starting. The log shows
   the full sampling: `20/20 [39:18<00:00, 112.00s/it]` and `success=True seconds=2448`.
   The GPU drew a mean 78.9 W over 2,081 one-second samples above 60 W.

4. **The power limit did not change the result.** E1 ran at the 48.5 W cap and E2 at 80 W,
   and the frames are still identical. The CUDA kernels in this stack are deterministic for a
   fixed seed and shape on this card, whatever the clock. **[HIGH]** for this graph only.

### What would have had to change for a quality difference

Any sampled input: the seed; steps, CFG, shift, sampler or scheduler; the resolution or
`length`; the prompt; the reference image or its crop; the audio; a `control_video` or
`ref_motion`; the quantisation (another GGUF); a LoRA; or the post chain (interpolation,
upscale, lip pass). Power limit, clocks, cache settings and output paths cannot change the
frames. **Repeating the re-time is not worth doing.** Seed variance has never been measured,
so every S2V conclusion so far rests on one sample.

---

## 4. S2V quality levers

Baseline cost (E2, measured): 2,461 s wall, 112 s/step, 7,006 MiB VRAM peak, 16,762 MiB
system RAM peak, about 79 W. Cost estimates scale from that run. Token counts use the
latent grid: (frames−1)/4+1 latent frames × (H/16) × (W/16) after the 2x2 patch. At
832x480x77 that is 20 × 30 × 52 = 31,200 video tokens plus one reference frame.

The compute-bound reading: weights stream at PCIe 5.0 x8 (current link today), roughly
0.5 s per 13.5 GB pass, against 112 s per step. A rough FLOP count, 2 × 14B × tokens plus
40 layers of attention, with CFG doubling it, comes to about 3.6 PFLOP per step, or about
32 TFLOPS effective. That is plausible for this card at 80 W. **[MEDIUM]**

| # | Lever | Expected effect on the benchmark rows | VRAM / RAM / time cost | Confidence |
|---|---|---|---|---|
| L1 | **Tighter reference crop** (feed a crop of `host01_ref.png` with the face at about 0.40 of the short side; the node centre-crops and scales the ref to W×H, `nodes_wan.py:916`) | Face 0.263 → about 0.40 of the short side: about 126 → 190 px at 480, about 284 → 430 px at 1080 (target ≥ 400). Framing class medium → MCU, like the reference's dialogue | None. Same graph and time | [MEDIUM]: S2V follows the ref's composition, but it can reframe |
| L2 | **Prompt for acting and light.** Remove "steady camera" and "small hand gestures". Ask for head turns, raised brows, leaning in, two-handed gestures, low-key motivated light and shallow depth of field. Keep the negative prompt free of anti-motion terms (the official Chinese negative has "情绪激动剧烈" and "手快速抖动", which suppress emotion and fast hands) | Yaw 12.7° → toward the 20° floor; body p95 32 → 40; luma 156 → toward 83, contrast 70 → toward 46 | None | [MEDIUM] on direction, [LOW] on size |
| L3 | **Official sampling: CFG 4.5, shift 3, 40 steps** | Lower CFG usually cuts over-contrast and saturation (contrast 70 against 46) and grain (noise 0.90 against the 0.6 target). More steps add detail and fewer artefacts. Shift 3 against 8 moves steps toward low noise: finer detail, possibly less large motion | 40 steps: about 2x time, about 82 min. VRAM and RAM unchanged | [MEDIUM] for CFG and contrast; [LOW] for shift and steps |
| L4 | **Seed sweep** (2–3 seeds, same graph) | Measures variance; picks the best take. No metric moves on average | 41 min per seed | [HIGH] that it measures variance |
| L5 | **Pose-driven mode**: `control_video` = a DWPose skeleton sequence from a driving performance (DWPose ONNX is already on disk in MuseTalk) | The largest motion gap: yaw/pitch toward 35°/12°, body mean toward 15, p95 toward 40. Gestures land where the driver puts them | About +1 VAE encode; tokens unchanged, so about 41–45 min. Needs a licensed driving clip (operator-recorded is safest) | [MEDIUM] (official `--pose_video`; ComfyUI input at `nodes_wan.py:973`) |
| L6 | **16 → 30 fps interpolation** (RIFE/FILM/GIMM, or ffmpeg `minterpolate` with no download) | Required for the delivery-format row (≥ 24 fps). Smoother motion; risk of warping on fast hands | Seconds to a few minutes; under 2 GB VRAM. RIFE needs a custom node and weights (names only: ComfyUI-Frame-Interpolation, `rife49.pth`) | [HIGH] need; [MEDIUM] quality |
| L7 | **Upscale 480 → 1080** (lanczos, as `WanI2V` does today; or a GAN or diffusion upscaler such as Real-ESRGAN or SeedVR2) | Required for ≥ 720 short side. Lanczos keeps flicker and adds softness. A diffusion upscaler can restore skin detail but may change identity | Lanczos: seconds. Real-ESRGAN: minutes, about 2 GB. SeedVR2 3B/7B: heavy, offload needed, tens of minutes | [MEDIUM] |
| L8 | **MuseTalk mouth pass on S2V output** (after interpolating to 25 fps) | SyncNet 0.87 → about 1.0 (MuseTalk scored 1.0 at −40 ms after the lead fix). Risk: lower-face softening (MuseTalk face sharpness 56 against S2V 162) and mouth activity drop | 177.5 s per 5 s clip, 7.7 GB VRAM. Run alone | [MEDIUM] |
| L9 | **1280x720 (or 720x1280 portrait)** native | Face pixels and sharpness at source, so less upscaling. About 72,000 video tokens (2.3x): linear layers 2.3x, attention about 5x | About 3.5–4x per step: about 400 s/step, **about 2.3 h at 20 steps, about 4.6 h at 40**. Activations grow 2.3x, so the VRAM spill risk is real; use `VAEDecodeTiled`. RAM about the same | [LOW] on time and VRAM |
| L10 | **1024x704 or 960x544** (middle sizes; 1024x704 is official) | Half the gain of L9 | About 1.8x tokens, about 2.5x time, about 1.7 h at 20 steps | [LOW] |
| L11 | **Distill LoRA** (lightx2v / Wan2.2-Lightning, 4–8 steps at CFG 1) | Makes L9 affordable (CFG 1 halves the passes): about 8–15 min per 4.8 s at 480p, or about 40 min at 720p. Distill LoRAs are known to damp motion, which works against the largest gap | Download about 0.6–1.2 GB; no extra VRAM | [LOW]: S2V compatibility not verified here |
| L12 | **Q6_K / Q8_0 GGUF** (QuantStack sizes: Q5_K_M 15.00 GB, Q6_K 16.21 GB, Q8_0 19.62 GB, against Q4_K_M 13.86 GB) | Small fidelity gain (teeth, lips, texture); no motion change expected | Q6_K: RAM peak about 16.8 + 2.4 = **about 19.2 GB**, under the 20 GB row; time about the same. **Q8_0: about 22.6 GB, over the 20 GB row and at the 23 GB WSL cap. Not in WSL.** VRAM unchanged (weights stream) | [LOW] on effect; [MEDIUM] on RAM |
| L13 | **Longer clips** via `WanSoundImageToVideoExtend` (73-frame motion context, 19 latents) | Not needed: the reference's cadence is 2–4.5 s per shot, so one 77-frame chunk (4.8 s) covers a shot. Each extension adds about 29,600 tokens of motion context | About 2–3x time per extra chunk | [MEDIUM] |
| L14 | **SageAttention / torch cu130** (faster attention; `comfy_kitchen` CUDA ops) | Speed only; Sage can change outputs slightly | Needs pip installs (out of scope now). Perhaps 1.3–2x on attention | [LOW] |

Free levers L1 and L2 cost nothing, and L3 costs only time. All three move the critical
rows: face resolution, head and body motion, and look.

---

## 5. Hardware limits

Read today with `nvidia-smi`, `free -h` and `df -h`. **[HIGH]**

| Item | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 5070 Laptop GPU, 8,151 MiB, VBIOS 98.06.2a.80.75 |
| Driver / CUDA | 592.27 (Windows), nvidia-smi 590.70, CUDA 13.1 |
| Power | default limit 50 W, **enforced 80 W**, min 5 W, max 90 W; `power.limit` reads `[N/A]` under WSL. Idle draw 7.4 W, P8 |
| Clocks | SM max 3,090 MHz, memory max 12,001 MHz. Idle reads 180 / 405 MHz |
| PCIe | Gen 5 (max 5), width x8 (max x16) |
| CPU | Intel Core Ultra 9 285H, 8 logical CPUs visible to WSL |
| RAM | 23 GiB total, 21 GiB available at idle; swap 6.0 GiB (`/dev/sdc`, 533 MiB used) |
| Disk | `/` (ext4 VHD holding `data/models`): 1,007 G, **708 G free** (27% used). `/mnt/c`: 953 G, 242 G free |

**SM clock is not trustworthy under WSL.** During E2, `samples.tsv` logged 180–277 MHz while
the card drew about 80 W. Use power draw as the load signal, and add `utilization.gpu` to the
sampler next time. **[HIGH]**

| Run | Peak VRAM | Peak system RAM | Wall | Notes |
|---|---|---|---|---|
| S2V E2 | 7,006 MiB (mean 6,988) | 16,762 MiB | 2,461 s | peak power 94.7 W; model fully offloaded |
| EchoMimicV3 E3 | 7,875 MiB nvidia-smi; torch 7.72 GB alloc, **10.15 GB reserved, so it spilled to shared memory** | 13,765 MiB (RSS 12.25 GB) | 3,008 s | |
| MuseTalk E4 | 7,731 MiB nvidia-smi; torch 6,934 MiB | 4,936 MiB RSS | 177.5 s | |

Limits carried forward: one heavy step at a time (Windows bugchecked under parallel load on
2026-11-21, WHEA error, RAM or SSD suspect). Keep system RAM ≤ 20 GB. Any model whose weights
exceed about 17 GB will not fit pinned RAM alongside the text encoder in WSL.

---

## 6. Readiness for Tasks 3 and 4

Installed: ComfyUI **f99de88 / v0.46.0** (2026-11-21) and ComfyUI-GGUF **6ea2651**
(2026-01-12; image arches `flux sd1 sdxl sd3 aura hidream cosmos ltxv hyvid wan lumina2
qwen_image`, text arches `t5 t5encoder llama qwen2vl qwen3 qwen3vl gemma3`). Disk: 708 G
free, so space is not a constraint for either task.

### Task 3: LongCat-Video-Avatar

- **Not native in the installed ComfyUI.** `comfy/` and `comfy_extras/` contain no
  "avatar" or LongCat-Video code; only LongCat-*Image* is supported
  (`comfy/supported_models.py:2492`). Native support is **PR #17831 "feat: Support
  LongCatAvatar (CORE-720)"**, opened 2026-11-18 and **still open**. **[HIGH]**
- Two routes:
  1. **Native, after #17831 lands** (or by checking out that branch: a git change to
     ComfyUI, not a pip install). The weights would be the Comfy-Org repack
     `Comfy-Org/LongCat-Video-Avatar` (MIT, based on LongCat-Video-Avatar-1.6):
     `diffusion_models/longcat-avatar-1.6_int8_convrot.safetensors` 15.97 GB,
     `text_encoders/umt5_xxl_int8_convrot.safetensors` 5.69 GB (or `umt5_xxl_fp16` 11.37 GB),
     `audio_encoders/whisper_large_v3_encoder_fp16.safetensors` 1.27 GB,
     `loras/longcat-avatar-1.6_dmd_lora_rank128_bf16.safetensors` 1.26 GB and/or
     `…_opsd_lora…` 1.26 GB, and `vae/wan_2.1_vae.safetensors` (already on disk).
     **Minimum about 24.2 GB to download.** The int8 convrot weights need `comfy_kitchen`
     ops, whose CUDA backend is disabled on cu128, so the eager fallback runs (slower).
     **[LOW]** on speed.
  2. **kijai/ComfyUI-WanVideoWrapper** (a new custom node with its own requirements, so
     pip installs). It supports LongCat Avatar (GitHub issue #1780) with
     `Kijai/LongCat-Video_comfy` weights:
     `Avatar/LongCat-Avatar-single_fp8_e4m3fn_scaled_mixed_KJ.safetensors` 16.90 GB plus
     LongCat distill (1.26 GB) or refinement (2.47 GB) LoRAs. GGUF route:
     `vantagewithai/LongCat-Video-Avatar-1.5-GGUF-ComfyUI` Q4_K_M 12.07 GB, Q5_K_M 13.73 GB,
     Q6_K 15.49 GB, Q8_0 19.08 GB; WanVideoWrapper GGUF support for it is reported missing
     (issue #1841). This route serves 1.0/1.5; 1.6 support is unverified. **[LOW]**
- **RAM is the binding limit.** About 16–17 GB of diffusion weights plus a 5.7 GB text
  encoder is at the 23 GB WSL cap during load. Snapshot plan: run on the Windows host.
  **[MEDIUM]**
- Licence: model MIT. **The original LongCat-Video-Avatar (1.0) ships
  `chinese-wav2vec2-base` (380 MB), the same WenetSpeech non-commercial issue as
  EchoMimicV3. Version 1.6 uses whisper-large-v3 instead**, so 1.6 avoids it. **[HIGH]**
  from the HF file lists.

### Task 4: LTX-2 audio-video

- **Native in the installed ComfyUI.** The model classes `LTXV` and `LTXAV`
  (`comfy/supported_models.py:940`, `:972`; `comfy/ldm/lightricks/av_model.py`) are
  present, with the nodes `LTXAVTextEncoderLoader` ("ltxav: gemma 3 12B or matching gemma 4
  model"), `LTXVAudioVAELoader`, `LTXVAudioVAEEncode`/`Decode`, `LTXVEmptyLatentAudio`,
  `LTXVConcatAVLatent`/`SeparateAVLatent`, `LTXVImgToVideo(Inplace)`, `LTXVAddGuide`,
  `LTXVLatentUpsampler`, `LTXVReferenceAudio` (ID-LoRA voice identity), `LTXVDualCFGGuider`,
  `LTXVModalityGuidance` and `LTXVScheduler`. No new custom node is required. **[HIGH]**
- **Audio-driven lip-sync** (our case: audio given, video generated) would be: encode
  `line.wav` with `LTXVAudioVAEEncode`, join it with an image-conditioned video latent
  (`LTXVConcatAVLatent`), and mask the audio part so only video is denoised
  (`SetLatentNoiseMask`, `nodes.py:1567`). The pieces exist; the exact workflow is Task 4's
  job. **[MEDIUM]**
- Versions on HF today: `Lightricks/LTX-2` (19B), `LTX-2.3` (22B) and **`LTX-2.5` (22B,
  2026-10)**. LTX-2.5 files: dev or distilled transformer bf16 42.02 GB, comfy-int8-convrot
  21.50 GB, distilled nvfp4 18.72 GB; Gemma 4 12B text encoder bf16 26.26 GB or int8 15.37 GB;
  video VAE 1.45–1.47 GB; audio VAE 0.36 GB; spatial ×2 upscaler 1.00 GB; temporal ×2
  upscaler 0.26 GB; distilled LoRA 8.90 GB. GGUF (`unsloth/LTX-2.5-GGUF`): Q4_K_M 13.58 GB,
  Q5_K_M 15.63 GB, Q6_K 17.81 GB, Q8_0 22.78 GB. Gemma 4 GGUF (`elix3r/…ltx-2.5-GGUF`,
  third-party): Q4_K_M 8.41 GB, Q5_K_M 9.51 GB.
- **Minimum download about 24.8 GB**: distilled Q4_K_M GGUF 13.58 + Gemma 4 Q4_K_M GGUF 8.41
  + video VAE 1.45 + audio VAE 0.36 + spatial upscaler 1.00. With the int8 Gemma instead,
  about 31.8 GB.
- **GGUF readiness is unverified.** The installed ComfyUI-GGUF (January 2026) knows `ltxv`
  and `gemma3`, not `gemma4`, and predates LTX-2.5. It probably needs updating (a git pull;
  its requirements may need pip). **[LOW]**
- **Licence:** LTX-2.x Community License Agreement. Entities with annual revenue of at least
  $10,000,000 need a paid Commercial Use Agreement (`LICENSE-2_x`, line 114); below that,
  use is permitted under the agreement's terms. It needs a `licenses.yaml` row and an
  operator read of the full text. **[HIGH]** on the threshold clause, **[MEDIUM]** on the
  rest.
- On Blackwell, the nvfp4 checkpoint would use native FP4 tensor cores, but only with
  `comfy_kitchen`'s CUDA backend (torch cu130). **[LOW]**

---

## 7. Identity metric prerequisite (SFace + YuNet)

Read on 2026-11-22 from the opencv_zoo READMEs and the HF API (metadata only; nothing
downloaded).

| Model | File | Bytes | Licence | Training data |
|---|---|---|---|---|
| SFace (MobileFaceNet, SFace loss) | `face_recognition_sface_2021dec.onnx` | 38,696,353 | **Apache-2.0** ("All files in this directory are licensed under Apache 2.0 License") | The card does not say. The SFace paper trains on CASIA-WebFace, VGGFace2 and MS-Celeb-1M. All three have research-only or withdrawn terms **[MEDIUM]** |
| | `…_int8.onnx` / `…_int8bq.onnx` | 9,896,933 / 10,667,852 | Apache-2.0 | same |
| YuNet | `face_detection_yunet_2023mar.onnx` | 232,589 | **MIT** | WIDER FACE (terms not read) |
| | `…_2023mar_int8.onnx` / `face_detection_yunet_2026may.onnx` | 100,416 / not checked | MIT | The 2026may file is the dynamic-shape export for OpenCV 5.x's ORT engine; 2023mar is the one for OpenCV 4.x |

Together about 38.9 MB in fp32, close to the 37 MB estimated in Task 1.

**Availability [HIGH]:** in `data/models/musetalk/.venv`, OpenCV **4.9.0** has both
`cv2.FaceRecognizerSF` / `FaceRecognizerSF_create` and `cv2.FaceDetectorYN` /
`FaceDetectorYN_create`. The EchoMimicV3 venv (OpenCV 5.1.0) has them too. No pip install
is needed.

**Verdict: the licences are clear for commercial use; the training data needs an operator
decision.** This is the same pattern as `musetalk-resnet18` and `musetalk-s3fd`, which the
operator allowed with dataset caveats. Unlike DEBT-005's InsightFace, the weights' own
licence is permissive. SFace would be used only as an offline QC metric (the scorer and
LOCK 3), and nothing it produces ships in a video.

Proposed rows. **Not added to `licenses.yaml`**; this is a proposal only:

```yaml
  opencv-sface:      {licence: Apache-2.0,        commercial: true,  verified_on: <operator>, card_read: 2026-11-22,
                      card: "https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface",
                      note: "face_recognition_sface_2021dec.onnx, 38,696,353 bytes (HF opencv/face_recognition_sface, lfs oid 0ba9fbfa01b5270c…). MobileFaceNet trained with the SFace loss; the card does not name the training set, and the SFace paper trains on CASIA-WebFace, VGGFace2 and MS-Celeb-1M, whose terms are research-only or withdrawn. Used only as an offline identity metric (scripts/video_quality_score.py, LOCK 3), never in a published video."}
  opencv-yunet:      {licence: MIT,               commercial: true,  verified_on: <operator>, card_read: 2026-11-22,
                      card: "https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet",
                      note: "face_detection_yunet_2023mar.onnx, 232,589 bytes (lfs oid 8f2383e4dd3cfbb4…), the fixed-shape export that OpenCV 4.x DNN needs. Trained on WIDER FACE; its terms were not read."}
```

---

## 8. Uncommitted work

`git status --short`: 32 modified, 27 deleted, 45 untracked. `git diff --stat`: 59 files,
+725 / −928. Nothing was staged or committed. **[HIGH]**

| Class | Files | Notes |
|---|---|---|
| **(a) agent-spec harness** | `.agent-spec/`: 23 modified (including `bin/*.py`, `aspec_platform/*`, `schema.sql`, `SESSION-SNAPSHOT.md`), 27 deleted (old `ui/dist/assets/*` bundles), 41 untracked (rebuilt `ui/dist/assets/*` with new hashes, `aspec_platform/mission.py`, 8 `memory/facts/20261121-*.md`, `memory/forgotten/`, `memory/snapshots/snapshots-through-20261121-193351.md`); `.cursor/hooks/*` (4) and `.cursor/rules/*` (2) modified; `AGENTS.md` (+3 lines, an agent-spec pointer comment) | 56 files, +718 / −928. Harness tooling and its state; independent of the studio. The `memory/facts` files hold this project's spike facts (S2V result, one-heavy-step rule, photoreal over stylised, quality over render time) |
| **(b) video-quality project (Task 1)** | `scripts/video_quality_score.py`, `tests/test_video_quality_score.py`, `docs/video-quality/` (now including this file), `PENDING.md` (all untracked); `.gitignore` +1 line `data/reference/` | `data/reference/` is now ignored (`git check-ignore` matches `.gitignore:15`). So `01-REFERENCE.md` §1 and §13.3, which say it is not covered, are stale on that point |
| **(c) other studio change** | `channels/autotest/channel.yaml` (+3 lines) | Diff below. **Explained in the snapshot** (section "2026-11-21 (identity check off, presenter model spike)", first bullet), with `tests/test_autonomy.py` passing (30) at the time |

```diff
--- a/channels/autotest/channel.yaml
+++ b/channels/autotest/channel.yaml
@@ -4,3 +4,6 @@ lock_policy: auto
 platforms: [youtube-long, youtube_shorts, instagram_reels, facebook_reels, tiktok, linkedin]
 veto_hours: 0
 min_gap_minutes: 0
+# DEBT-005: no licensed face-embedding model is wired, so the identity check cannot run on a
+# real master. Off until one is; LOCK 3 then no longer catches drift from the reference face.
+require_identity_check: false
```

Nothing under `studio/` is modified. All spike work sits in gitignored `data/models/`.

---

## 9. Fast-suite baseline

Command, as documented in `pyproject.toml:39–42` (`-m "not slow"` for the quick loop; gate 7
runs everything):

```bash
.venv/bin/python -m pytest -m "not slow" -q -p no:cacheprovider
```

Result on 2026-11-22 (working tree as in §8): **342 passed, 2 skipped, 5 deselected, 0
failed**, 15 warnings (torch.jit and diffusers deprecations), 363.5 s. That is the 330 passed
and 2 skipped from the last snapshot, plus Task 1's 12 scorer tests. The 5 deselected are the
`slow` tests (including `tests/test_musetalk.py`). The fast suite is not GPU-free:
`tests/test_gpu_providers.py` renders a real Flux still when its weights exist, so run it only
when no heavy render is running. **[HIGH]**

Later tasks must not regress below this count.

---

## 10. Ranked recommendation

Each experiment is scored with `scripts/video_quality_score.py --audio line.wav` on the same
image and audio as E1–E4, and is logged as an E-entry. The objectives are rows of the §7
benchmark table in `01-REFERENCE.md`. Run one heavy step at a time.

### Worth running, in order

| Rank | Experiment | Measurable objective (benchmark row: from → to) | Estimated cost | Confidence |
|---|---|---|---|---|
| **R1** | **S2V post chain on the existing E2 frames**: 16 → 30 fps interpolation (ffmpeg `minterpolate` first, since it needs no download; RIFE if allowed) plus lanczos 1080p. No new generation | Delivery format: 832x480@16 → **1920x1080@30**. Keep flicker ≤ 0.45 (now 0.22) and face sharpness ≥ 100 at 1080 (162 at 480 now). It also settles whether lanczos is enough or a learned upscaler is needed | Minutes, CPU or small GPU | [HIGH] on cost |
| **R2** | **S2V free levers in one render**: L1 (MCU crop of the ref) + L2 (acting and low-key light prompt), with everything else as E2 (seed 20261121, Q4_K_M, 20 steps) | Face px at 1080: 284 → **≥ 400**. Framing medium → MCU. Head yaw 12.7° → **≥ 20°** (floor). Body p95 32 → **≥ 40**. Luma 156 → **50–120**, contrast 70 → **35–70**. SyncNet stays **≥ 0.87** | 41 min, 7.0 GB VRAM, 16.8 GB RAM | [MEDIUM] |
| **R3** | **S2V official sampling** on R2's graph: CFG 4.5, shift 3, 40 steps | Noise 0.90 → **≤ 0.6**. Contrast → **≤ 60**. SyncNet → **≥ 0.90**. No loss of yaw or body motion from R2 | about 82 min, same VRAM and RAM | [MEDIUM] on CFG; [LOW] on shift and steps |
| **R4** | **MuseTalk mouth pass on the best of R2/R3** (after R1's interpolation to 25 fps) | SyncNet → **≥ 0.90 at \|offset\| ≤ 40 ms**, while face sharpness stays **≥ 100** and mouth activity **≥ 0.015** | about 3 min, 7.7 GB VRAM | [MEDIUM] |
| **R5** | **Pose-driven S2V** (L5): `control_video` from a DWPose sequence of a driving performance | Head yaw/pitch → **≥ 35° / ≥ 12°** (target). Body mean → **≥ 15**, p95 → **≥ 40**. Rubric G ≥ 3 | about 45 min + a driving clip from the operator | [MEDIUM] |
| R6 | **S2V at 1280x720** (L9), only if R1 shows upscaling is the ceiling on face sharpness | Native short side 480 → **720**. Face sharpness at 1080 **≥ 100** without a learned upscaler | about 2.3 h at 20 steps; risk of VRAM spill. Abort if shared memory is used | [LOW] |
| R7 | Seed sweep (L4), two extra seeds on the final S2V graph | Spread of each metric across seeds, so Task 5 compares distributions, not single samples | 41–82 min per seed | [HIGH] |

R2 and R3 change several inputs at once, which is acceptable because each S2V render costs
41–82 minutes. If R3 loses motion against R2, split it into a CFG-only run and a
steps-plus-shift run.

### Not worth running

- **Repeating the re-time** at any power limit or clock. It is deterministic (§3) and
  cannot change quality.
- **Q8_0 S2V in WSL.** About 22.6 GB RAM, over the 20 GB row and at the 23 GB cap.
  Q6_K is possible but low priority (L12, [LOW] effect).
- **More EchoMimicV3 tuning.** It is behind S2V on every motion row (body p95 3.2, yaw 10°,
  no blinks), spilled VRAM, and its audio encoder has the WenetSpeech non-commercial issue.
- **MuseTalk alone** as the presenter. It cannot move the head or body (yaw 7.2° = noise
  floor).
- **S2V Extend chunking** for long takes. The reference's 2–4.5 s cadence needs one
  77-frame chunk per shot.
- **Distill LoRAs (L11) before R2/R3 have set a quality bar.** They trade motion, the
  largest gap, for speed.

### Needs the operator

1. **SFace/YuNet:** approve the two `licenses.yaml` rows in §7 (training-data caveat) and
   the about 39 MB download, or decline and keep identity null.
2. **Task 3 route for LongCat-Video-Avatar 1.6:** wait for ComfyUI PR #17831 (or check out
   its branch), or install WanVideoWrapper (new custom node and pip installs). Either way
   the download is about 17–24 GB, and the RAM fit means Windows-host execution is likely.
3. **A driving performance clip for R5** (operator-recorded, so its rights are clear).
4. Who starts the renders: auto mode refused the ComfyUI runner, so R2, R3, R5 and R6 need
   the operator's terminal or a permission change.
5. Optional cleanup: the 210 MB `.incomplete` file in
   `data/models/comfyui/dl/unet/.cache/huggingface/download/`, which needs confirmation
   before deletion.
