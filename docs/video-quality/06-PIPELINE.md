# 06: The presenter pipeline in the studio

Task 6 of the video-quality project. The operator's decision (final): **route presenter shots by
shot type**. A close-up goes to **LongCat-Video-Avatar 1.6** (face acting, lip-sync, identity);
a medium or wider shot goes to **Wan2.2-S2V-14B Q4_K_M** (hand gestures). Each gets its measured
lip-sync correction, and the original Ken Burns + MuseTalk path stays as the fallback. This
document describes what was built, what each post step measurably does, and the end-to-end
validation through the studio's own code. Every number comes from a scorer JSON
(`data/reference/scores/t6-*.json` or a clip's `score.json` under `data/cache/presenter/work/`),
a guard log, or a file on disk on 2026-11-22. **[HIGH]** unless marked otherwise.

**Verdict: PASS WITH DOCUMENTED MISSES** (§7). Both routes produce a 1920x1080, 30 fps,
exact-length clip through `stages/media.py`, scored, with lip-sync (LongCat 0.957, S2V 0.913, both at 0 ms), identity
(0.850 / 0.796 and 0.787 / 0.672), face sharpness, flicker, format and exact length meeting their
objectives. The misses, each measured and explained: head yaw on both routes (12°, 13° < 20°),
LongCat's gestures on the portrait still (body p95 20.9 < 25), noise 0.64–0.65 against the 0.6
objective (floor 1.0 met), the high-key grade, and identity across a LongCat → S2V cut (0.672 <
0.70). The wider, low-key still fixes LongCat's gestures and the grade but fails identity on both
models, so it is a proposal for the operator, not adopted.

---

## 1. Architecture

```
storyboard.json ── framing, camera, motion: presenter ──┐
channels/<slug>/channel.yaml: presenter_render: presenter-v1 ──> PresenterRender.load()  (core/config.py)
                                                         │        renderers/presenter-v1.yaml, sha256 = config hash
                                                         v
providers.build(..., presenter=<name>)  ──> providers["presenter"] = Presenter(cfg, camera=KenBurns, lips=MuseTalk)
                                                         │
stages/media.py  b6_shots
  pass 1  stills (FLUX.2 klein, unchanged)
  pass 2  camera clips for every non-presenter shot (thread pool, unchanged)
          presenter shots ──> _present()  one at a time
                                │  cut_audio(vo_en.wav, shot) -> lips/NNN.wav (16 kHz mono)
                                │  seed = sha256("presenter-v1:<episode>:<start_ms>:<end_ms>")[:31 bits]
                                │  key  = hash(still, audio sha, frame_ms, framing, camera, prompt, VERSION, seed)
                                v
                     Presenter.render()                                 (providers/presenter.py)
                       route: close -> longcat, else -> s2v
                       ComfyRenderer.render()   ── each step under scripts/run_capped.sh ──┐
                         missing venv / checkout / commit / weight?  -> RendererUnavailable │
                           -> fallback "kenburns-musetalk" if the config allows, recorded   │
                         umT5 encode (own process, cached by prompt)  data/cache/presenter/cond/
                         render  (scripts/comfy_run.py in the model's venv + checkout,     │
                                  dirs redirected to data/cache/presenter/work/<key>/comfy) │
                         PNG frames -> frames.mp4 at the model's rate                      │
                       finish()                                         (render/presenter_post.py)
                         1 lip-sync delay (hold frame 0)  2 hqdn3d  3 RIFE 4.25 to 30 fps ──┤ (scripts/rife_run.py)
                         4 lanczos fill+crop 1920x1080   5 exact frames, H.264 yuv420p, no audio
                       Scorer: video_quality_score.py on a 480-short-side copy ────────────┘
                     record.json  (work dir)  ->  presenter.json, lipsync.json, identity.json
          picture.mp4  (concat, unchanged)
b9  check_licences(format providers + Presenter.licences())             (pipeline.py)
```

Without `presenter_render` in `channel.yaml`, `build()` adds no `presenter` provider and
`b6_shots` runs exactly the original path: the `presenter`→`kenburns` rewrite, the camera pass,
then `_lipsync` (MuseTalk). Proved by
`tests/test_presenter.py::test_without_a_presenter_config_a_presenter_shot_is_ken_burns_with_a_redrawn_mouth`.

### Why the seam is `_present` beside `_lipsync`, not `HybridVideo.animate`

02-AUDIT §1 proposed the video provider as the plug-in point. Two facts moved it one step later
**[HIGH]**: `VideoProvider.animate` carries a still and a motion name but no audio, and a
presenter model needs the shot's audio slice; and several shots share one still (`still_key` per
storyboard entry), so the `.motion.txt`-style sidecar would hand every shot of a long line the same
audio. `_lipsync` already cuts the audio per shot and runs one GPU job at a time, so the presenter
pass sits where it does and replaces it when configured. `HybridVideo` is unchanged.

## 2. Configuration reference (`renderers/presenter-v1.yaml`)

One versioned file holds everything; its sha256 (`5aee13619280fb3b…` for the file every end-to-end clip
was made with) is in every clip's cache key (`Presenter.VERSION`) and record.

| Key | Value | Meaning |
|---|---|---|
| `route` / `default` | `{close: longcat}` / `s2v` | storyboard framing → renderer (schema framings: establishing, wide, medium, close, insert; there is no medium close-up) |
| `fallback` | `kenburns-musetalk` | used only for `RendererUnavailable`; `null` stops B6 naming every missing path |
| `seed_salt` | `presenter-v1` | seed = first 31 bits of sha256(`salt:episode:start_ms:end_ms`); LongCat segment *i* uses seed + *i* |
| `guard` | 17G / 1G swap / kill < 2,500 MiB / 300 s cooldown | `scripts/run_capped.sh` for every model, RIFE and scorer subprocess |
| `score` | MuseTalk venv, `video_quality_score.py`, `short_side: 480`, 60 s cooldown | SyncNet for LOCK 3 and the picture metrics, from a 480-short-side copy (§4.4) |
| `renderers.longcat` | int8 convrot DiT + DMD/OPSD LoRAs, whisper-large-v3, umT5 fp8, Wan 2.1 VAE; ComfyUI `a0737b1` (f99de88 + PR #17831); 832x480, 25 fps, 93-frame segments, 13 overlap, 8 steps split 4/4, euler/simple, cfg 1.0, audio_cfg 1.0, shift 7.0 (model default; the graph refuses any other value), ref_frame_index 10, **lipsync_delay_ms 80** | the Task 5 L1b graph; generated graph is node-for-node identical to `bakeoff/out/longcat-L1b-B/workflow.json` given the same seed and inputs |
| `renderers.s2v` | Q4_K_M GGUF, wav2vec2-large-english, umT5 fp8, Wan 2.1 VAE; ComfyUI `f99de88` + ComfyUI-GGUF; 832x480, 16 fps, 4k+1 frames, 20 steps, uni_pc/simple, cfg 6.0, shift 8.0, **lipsync_delay_ms 40** | the E2 graph; identical to `bakeoff/out/s2v-E2-B/workflow.json` given the same seed and inputs. S2V has one guidance scale; there is no separate audio CFG |
| `renderers.*.prompt` | `{shot}. The presenter speaks to the camera. …` | the shot's storyboard prompt plus the bake-off's action and lens words. Appearance prose is gone (CONSTITUTION §4): the still carries the face |
| `renderers.*.licences` | rows in `licenses.yaml` | added to `check_licences` at B9 |
| `post.denoise` | `hqdn3d=4:3:6:6` | §4.2 |
| `post.interpolate` | `rife` (RIFE 4.25 via `scripts/rife_run.py`, MuseTalk venv) | §4.3; any FFmpeg filter string also works |
| `post.upscale` | `scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080` | §4.4 |
| `post.width/height/fps/preset/crf` | 1920 / 1080 / 30 / veryfast / 18 | the Ken Burns clips' encoder settings, so the stream-copy concat joins alike clips |

A channel opts in with one line in `channels/<slug>/channel.yaml`: `presenter_render: presenter-v1`.
**No channel has it yet**: turning it on for `autotest` is the operator's call (§9).

## 3. Routing table

| Storyboard framing | Renderer | Native | Lip-sync delay | Frames rendered for a 4.83 s shot |
|---|---|---|---|---|
| close | LongCat-Video-Avatar 1.6 | 832x480 @ 25 | 80 ms = 2 frames held | 173 (2 segments; ≤ 6.92 s per shot, longer is refused with "split the shot") |
| medium, wide, establishing, insert, anything else | Wan2.2-S2V-14B Q4_K_M | 832x480 @ 16 | 40 ms → round(0.64) = 1 frame held = 62.5 ms | 81 (4k+1 ≥ ceil(4.833 x 16)) |
| (renderer not installed, fallback allowed) | Ken Burns + MuseTalk | 1920x1080 @ 30 → 25 for MuseTalk → 30 | MuseTalk's own 3 frames at 25 fps | — |

## 4. Post chain, step by step, measured

Measured on the bake-off's raw line-B frames (`bakeoff/out/longcat-L1b-B/frames.mp4`,
`s2v-E2-B/frames.mp4`), each step made by the studio's own `finish()` and scored with the shared
scorer against line B and the canonical portrait (`data/reference/scores/t6-post-*.json`).

### 4.1 Lip-sync correction (hold the first frame)

| | LongCat (delay 2 frames at 25 fps = 80 ms) | S2V (delay 1 frame at 16 fps = 62.5 ms) |
|---|---|---|
| Raw | 0.435 at +40 ms | 0.478 at +40 ms |
| Delayed | **0.870 at −40 ms** (as Task 5) | **0.870 at 0 ms** |

S2V's measured lead is 40 ms at the scorer's 25 fps; at its native 16 fps the nearest whole hold
is 1 frame (62.5 ms). It lands at 0 ms on line B, and stays at 0 ms through the whole chain.

### 4.2 Denoise

A sweep on the LongCat frames (Immerkær noise at 480, Laplacian of a YuNet face box at 256;
scratch metric, relative only): none 1.274 / 139.1; `hqdn3d=1.5:1.5:6:6` 0.946 / 137.3;
`hqdn3d=4:3:6:6` 0.702 / 135.9; `hqdn3d=6:4:9:7` 0.630 / 133.1; `nlmeans=s=1.5` 0.567 / 135.2
(spatial only, 9 s). `hqdn3d=4:3:6:6` (the filter's default strengths) was chosen: temporal, light,
and the face loses 2%.

| Scorer | LongCat before → after | S2V before → after |
|---|---|---|
| Noise σ (floor 1.0, target 0.6) | 1.045 → **0.694** | 0.971 → **0.685** |
| Face sharpness (≥ 80 → 100) | 133.4 → 128.7 | 156.3 → 153.6 |
| Flicker (≤ 0.6 → 0.45) | 0.266 → 0.141 | 0.194 → 0.125 |
| SyncNet | 0.870 → 0.913 | 0.870 → 0.913 |
| Identity mean / min | 0.851 / 0.782 → 0.832 / 0.729 | 0.745 / 0.520 → 0.729 / **0.469** |

### 4.3 Frame rate to 30: RIFE 4.25 against `minterpolate`

RIFE: Practical-RIFE 4.25 (MIT; code and the README's linked weights), 24.6 MB `flownet.pkl`,
run by `scripts/rife_run.py` in the MuseTalk venv (nothing installed), 6.1 M parameters, 0.4 GB
VRAM, 3–5 s per clip. **Hold-out test with ground truth** (keep the even frames, re-make the odd
ones, compare with the real odd frames; `post/holdout/`):

| PSNR dB (frame / body below the chin / worst body frame) | LongCat 12.5 → 25 | S2V 8 → 16 |
|---|---|---|
| frame duplication (`fps=`) | 33.33 / 33.73 / 24.38 | 28.67 / 27.82 / 20.47 |
| `minterpolate` blend | 35.83 / 36.06 / 26.85 | 30.24 / 29.20 / 21.72 |
| `minterpolate` mci (aobmc, bidir, vsbmc) | 37.47 / 37.39 / 26.80 | 31.01 / 30.00 / 20.90 |
| **RIFE 4.25** | **38.48 / 38.48 / 27.12** | **31.95 / 31.02 / 22.73** |

By eye (`post/holdout/s2v/hands-compare.png`, S2V frames 47 and 49, the fastest hand motion):
`minterpolate` tears the moving hand into blocks with ghost fragments; RIFE draws one coherent,
motion-blurred hand. **RIFE adopted.** Scorer on the 30 fps result (832x480):

| | LongCat mci → RIFE | S2V mci → RIFE |
|---|---|---|
| SyncNet / offset | 0.783 → 0.826, −40 ms | 0.957 → **1.000**, 0 ms |
| Flicker | 0.152 → 0.165 | 0.160 → 0.169 |
| Face sharpness | 115.8 → 118.4 | 132.4 → 142.4 |
| Body p95 | 15.5 → 16.0 | 29.0 → 32.8 |

The scorer resamples every clip to 25 fps, so it cannot see 30 fps judder; the hold-out test is
the artefact measurement.

### 4.4 Upscale to 1920x1080, and what the scorer does at 1080

| LongCat line B, 30 fps | SyncNet | Face sharp. | Frame sharp. | Noise | Identity mean / min |
|---|---|---|---|---|---|
| RIFE result at 832x480 | 0.826 | 118.4 | 129.3 | 0.729 | 0.830 / 0.726 |
| lanczos 1080, crf 18 veryfast (the chain) | **0.652** | **25.9** | 81.4 | 0.446 | 0.865 / 0.800 |
| lanczos 1080, crf 10 medium | 0.609 | 24.4 | 82.8 | 0.507 | 0.863 / 0.802 |
| the chain's 1080 clip, lanczos back to 832 wide | **0.870 at 0** | **115.0** | 64.9 | 0.418 | 0.844 / 0.754 |
| Real-ESRGAN general-x4v3 → 1080 | 0.652 | 129.0 | 447.1 | 0.858 | 0.814 / 0.748 |

S2V line B: chain at 1080 0.870 / 28.3; same clip back at 832 **0.957** / 140.3; Real-ESRGAN
0.826 / 162.3 with identity **0.697 / 0.344** (fails the floor).

**The scorer is scale-dependent, and the 1080 numbers are its artefact, not the picture's.**
The same 1080 clip scored at 832 wide recovers SyncNet 0.870 (LongCat) and 0.957 (S2V) and face
sharpness 115 / 140; a better encode (crf 10) does not. Two mechanisms in
`scripts/video_quality_score.py` / `syncnet_score.py` **[MEDIUM]**: face crops get a fixed 10 px
margin, which frames a 280 px face differently from a 122 px one; and `face_sharpness` resizes the
face box to 256 with `INTER_AREA`, which enlarges a small face nearest-neighbour style (blocky,
high Laplacian) but shrinks a large one smoothly. The floors (face sharpness 80, lip-sync 0.6) were
calibrated on clips with faces of about 110–200 px (01-REFERENCE §7). So the studio scores each
presenter clip from a lanczos copy at a 480 short side (`score.short_side`), and §6 reports the
1080 figure beside it.

**Real-ESRGAN rejected**: it restores the 1080 face-sharpness number (129) by inventing edges
(frame sharpness 447, halos round the hair, plastic skin, freckles gone:
`post/longcat-B/face-lanczos-vs-esrgan.png`), raises noise back to 0.86, and costs S2V the identity
floor. The weights are BSD-3 but trained on DF2K/OST, whose terms were not read; nothing was added
to `licenses.yaml` for it. SeedVR2 was not tried (05-SELECTION §8: it does not fit 8 GB at 1080).
CodeFormer and GFPGAN were not considered (non-commercial).

### 4.5 Conform

`fps=30, scale, setsar=1, tpad=stop=-1:stop_mode=clone, trim=end_frame=N, format=yuv420p`,
`-frames:v N`, libx264, `-an`. Every clip in this task came out at exactly
`round(frame_ms x 30 / 1000)` frames (145 for a 4,833 ms shot), 1920x1080, `30/1`, yuv420p, no
audio stream (`ffprobe -count_frames`).

## 5. The wider, low-key presenter still

**How they were made.** Exactly what `b6_shots` draws for a medium presenter shot: `compose()`
with EP01's storyboard style, host-01's canon from `cast.json`, and the signed portrait's plate as
the FLUX.2 klein 4B reference (`Flux2KleinImage`, 1920x1080 requested, 1280x720 drawn). Only the
shot prompt varies: two motivated low-key lights x three hands-in-frame poses
(`data/models/presenter-t6/wider_stills.py`, `wider/prompts.json`). 6 stills in 71 s under the
guard (VRAM 7,542 MiB, host RAM 2,910 MiB). The canonical portrait, its plate and
`likeness.json` were not touched; the candidates are **proposals** in
`data/models/presenter-t6/wider/` (contact sheet `wider/contact.png`).

| Candidate | Light / pose | SFace vs portrait | Face height / frame | Luma (window 50–120) | Contrast (35–70) |
|---|---|---|---|---|---|
| `cand-L0P0.png` | window, hips-up, palm open | 0.648 | 0.242 | 108.4 | 60.7 |
| `cand-L0P1.png` | window, mid-thigh, counting | 0.646 | 0.239 | 111.3 | 52.7 |
| **`cand-L0P2.png`** | **window, waist-up, open hand toward camera** | **0.721** | 0.235 | **108.0** | **54.3** |
| `cand-L1P0.png` | desk lamp, hips-up | 0.611 | 0.261 | 109.7 | 44.4 |
| `cand-L1P1.png` | desk lamp, counting | 0.652 | 0.259 | 94.3 | 39.7 |
| `cand-L1P2.png` | desk lamp, open hands | 0.659 | 0.250 | 101.7 | 45.6 |
| (the current plate, for scale) | high-key | 0.769 | 0.235 | 153.0 | 62.4 |

Every candidate puts both hands and forearms in frame at chest height and lands inside the grade
windows the high-key portrait misses (luma 153). Only `cand-L0P2` clears 0.70 as a still. By eye
they read more **illustrated** than the portrait (the series style says "editorial illustration
with a painted, lightly textured finish"; the portrait came out photographic, these less so), which
the operator has rejected before as "looks more like AI".

**LongCat with `cand-L0P2`** (line C, through the studio path, E15):

| Line C | Body p95 (≥ 25) | Body mean (≥ 8) | Yaw (≥ 20) | SyncNet | Identity mean / min (0.70 / 0.50) | Noise | Luma |
|---|---|---|---|---|---|---|---|
| Bake-off LongCat, portrait (Task 5, delay 2, 832x480) | 11.1 | 5.6 | 23.0 | 0.957 at 0 | 0.828 / 0.700 | 1.089 | 153 |
| **This run, `cand-L0P2`** (final 1080p30, scored at 480) | **30.65** | **12.71** | 23.2 | 0.826 at −40 | **0.617** / 0.562 | 0.575 | 106.6 |

The wider still does what 05-SELECTION §7 predicted for gestures: LongCat's hands rise into frame
and body p95 passes the floor (11 → 31) with yaw kept. But **identity fails the floor (0.617 <
0.70)**: the still starts at 0.721 and LongCat drifts further from it (`e2e/longcat-wider-C/contact.png`:
the face is fuller and more painted than the portrait). Per the task rule, **the current portrait
stays the still for LongCat close-ups**, and no candidate is promoted. `cand-L0P2` is used below for
the S2V medium shot, where it is the shot's own still (as any FLUX still would be). Seed and prompt
differ from the bake-off's (seed from the shot, prompt from the storyboard), so the SyncNet change
is not attributable to the still alone **[MEDIUM]**.

For the operator: a wider still that keeps identity probably needs the reference itself to be
redrawn wider (a new portrait version, which is a new face and a new attestation), or a LongCat
render conditioned on the portrait with an outpainted, not regenerated, body. Neither was done.

## 6. End-to-end validation through the studio code path

Driver: `scripts/presenter_validate.py` builds the shots `b6_shots` would hand `_present` (autotest-EP01
timings, `frame_ms` by b6's own rule) and calls it with the provider `build()` makes for
`presenter_render: presenter-v1` (config sha256 `5aee1361…` for every run). Each final clip is
1920x1080 / 30 fps / yuv420p H.264 / no audio / exactly 145 frames (4,833 ms shot), checked with
`ffprobe -count_frames`. Scores: the studio's own score (480-short-side copy, `score.json` in the
work dir), plus the delivered 1080 clip scored as is (`t6-e2e-*-at1080.json`). `--audio` is the
shot's own slice (`lips/000.wav`), `--ref-image` the canonical portrait.

| Metric (floor → Task 6 objective) | **LongCat close-up, line B** (E15, portrait) | **S2V medium, line C** (E19, portrait) | S2V medium, line C, wider still (E17) | LongCat, line C, wider still (E16) |
|---|---|---|---|---|
| SyncNet / offset (≥ 0.87 LongCat, ≥ 0.85 S2V; ≤ 40 ms) | **0.957 / 0 ms** ✔ | **0.913 / 0 ms** ✔ | 0.913 / 0 ✔ | 0.826 / −40 ✘ (objective; floor 0.6 ✔) |
| same, delivered 1080 clip scored as is | 0.783 / 0 | — | 0.826 / 0 | — |
| Identity mean / min (≥ 0.70 / 0.50) | **0.850 / 0.796** ✔ (target ✔) | **0.787 / 0.672** ✔ (target ✔ min) | 0.596 / 0.475 ✘ | 0.617 ✘ / 0.562 |
| Face sharpness (≥ 100) | **116.3** ✔ (1080 as is: 27.7) | **120.4** ✔ | 152.8 ✔ | 132.0 ✔ |
| Noise σ (≤ 0.6; floor 1.0) | 0.641 ✘ (floor ✔) | 0.648 ✘ (floor ✔) | 0.515 ✔ | 0.575 ✔ |
| Flicker (≤ 0.45) | 0.167 ✔ | 0.148 ✔ | 0.152 ✔ | 0.132 ✔ |
| Yaw / pitch ° (Critical floor 20 / 10) | 12.0 ✘ / 11.0 ✔ | 13.2 ✘ / 11.3 ✔ | 17.8 ✘ / 7.3 ✘ | 23.2 ✔ / 10.5 ✔ |
| Mouth activity (≥ 0.015) | 0.026 ✔ | 0.028 ✔ | 0.028 ✔ | 0.028 ✔ |
| Body mean / p95 px/s (≥ 8 / 25) | 5.7 ✘ / 20.9 ✘ | 10.4 ✔ / **34.2** ✔ | 9.0 ✔ / 24.96 ✘ | 12.7 ✔ / **30.7** ✔ |
| Luma (50–120) | 152 ✘ | 155 ✘ | 105 ✔ | 107 ✔ |
| Format, length | 1920x1080, 30, 145 fr ✔ | ✔ | ✔ | ✔ |
| Wall (s), s per output s | 1,885, 390 | 3,262, 675 | 3,362, 696 | 1,965, 407 |
| Peak VRAM / host RAM / min MemAvailable (MiB) | 6,864 / 3,251 / 16,751 | 7,358 / 16,170 / 3,832 | 7,358 / 16,054 / 3,948 | 6,864 / 3,468 / 16,534 |
| Peak GPU °C | 69 | 70 | 70 | **85** |

**Identity across the cut** (`render.assemble.concat_with_transitions`, hard cut, stream copy,
290 frames, 9.668 s): LongCat close-up → S2V medium on the portrait **0.672** (E20): above the 0.50
minimum floor and SFace's 0.363 same-person threshold, 0.03 under the 0.70 mean floor. S2V's
opening frames are its least portrait-like (0.68–0.77, then 0.84–0.90 from frame 30 on). With the
wider still the cut falls to **0.408** (E18).

Contact sheets: `data/models/presenter-t6/e2e/close-B/contact.png` (the portrait still carries the
bake-off's wall map, whose lettering is garbled: in production a close-up's still is a FLUX shot
still on the clean plate, not the portrait itself), `e2e/longcat-wider-C/contact.png`.

## 7. Verdict against the validation criteria

| Criterion | Result |
|---|---|
| Fast suite green at baseline + new tests | **362 passed, 2 skipped, 5 deselected, 0 failed** (baseline 342 / 2 / 5; +19 in `tests/test_presenter.py`; +1 because `tests/test_video_quality_score.py`, not Task 6's, now has 13 tests against the 12 the baseline counted), 274.6 s, run with no render running |
| Both routes produce a final 1080p30 clip through the studio path, scored | ✔ E15 (LongCat) and E19 (S2V); also E16, E17 |
| Every Critical metric at or above its floor, or the miss documented | Lip-sync ✔ both; identity ✔ both (on the portrait); mouth ✔; **misses**: head yaw 12.0° (LongCat) and 13.2° (S2V) under the 20° floor; LongCat gestures (body p95 20.9 < 25) on the portrait still; grade luma 152–155 outside 50–120 (the high-key portrait); identity across the cut 0.672 against 0.70. Causes in §5, §6, §11 |
| Task 6 objectives | lip-sync, offset, identity, face sharpness ≥ 100, flicker, format, exact duration ✔ on both routes; **noise 0.641 / 0.648 against ≤ 0.6** (floor 1.0 ✔) |
| Legacy path unchanged when the config is off | ✔ `test_without_a_presenter_config_a_presenter_shot_is_ken_burns_with_a_redrawn_mouth`; no channel enables it |
| Venvs and checkouts unchanged; memory under the cap | ✔ `bakeoff/logs/state-task6-before.txt` = `state-task6-after.txt` (S2V, LongCat, MuseTalk venv file lists and freezes; LongCat `a0737b1`, S2V/LTX `f99de88`, porcelain 0, custom-node hashes); nothing in either checkout newer than the start marker except the `.git` directory entry. Largest cgroup anon 14,456 MiB (S2V, under 17 GiB), min MemAvailable 3,832 MiB (kill line 2,500); no watchdog fired |

## 8. MuseTalk and the 25-vs-30 fps question

MuseTalk keeps a video input's own rate (`get_video_fps` in its `scripts/inference.py`), so the
original path's lips clip is 30 fps and its length is `floor(audio_s x 30)` frames. The real issue
is that its 3-frame lead correction was measured on a **25 fps** clip (commit 5ed9469): at 30 fps
it delays 100 ms instead of 120 ms, and its Whisper windows are cut at a rate it was not trained
at. The path Task 6 touches, the **fallback**, is fixed and tested: Ken Burns at 30 → resampled to
25 for MuseTalk (its `LEAD_FRAMES = 3` unchanged) → conformed to 30 fps and the exact shot length
(`test_an_uninstalled_renderer_falls_back_only_when_the_config_allows_and_says_so` asserts MuseTalk
receives `25/1` and the clip is 30 frames for 1 s). The original path is left alone, because a
channel without `presenter_render` must behave exactly as before; it is logged as **DEBT-010** in
`.agent-spec/TECH-DEBT-REGISTER.md`.

## 9. Failure modes and fallbacks

| Failure | What happens | Recorded where |
|---|---|---|
| venv, ComfyUI checkout, pinned commit or a weight missing | `RendererUnavailable` naming every missing path; with `fallback: kenburns-musetalk` the shot is rendered the original way; with `null`, B6 stops | `presenter.json`: `renderer: kenburns-musetalk`, `fallback: {from, reason}` |
| ComfyUI rejects the graph, a node errors, too few frames written | `RuntimeError` with the guard's peaks and the log tail; B6 fails, the step ledger records it; never a fallback | `data/cache/presenter/work/<key>/<renderer>-render.log` |
| MemAvailable < 2,500 MiB, or > 300 MB/s disk reads for 120 s | the guard kills the scope; `RuntimeError` | `<name>.watch.log`, `.peaks.txt` (`killed=1/2`) |
| ComfyUI's input/output/temp/user dir missing | was the first real-run failure (ComfyUI refuses a missing `--user-directory`); fixed: all four are created | `failed/close-B-attempt1-missing-user-dir/` |
| RIFE weights or MuseTalk venv missing | `RuntimeError` naming the path (the post chain and scorer have no fallback) | — |
| crash or kill mid-shot | resumable: a finished clip with its `record.json` is reused; a finished raw `frames.mp4` + `render.json` skips the render; cached conditioning skips the encode; every write is to a temp name then renamed | work dir |
| shot longer than 6.92 s on the LongCat route | `ValueError`: split the shot (two segments were measured; three were not) | — |
| unverified licences | `check_licences` reports every presenter weight with `verified_on: null` at LOCK 3 until the operator verifies them | `licenses.yaml` |

**Memory in production.** B6's still pass leaves the studio process holding torch and the CUDA
context after `_free_gpu()` evicts FLUX. The end-to-end runs here used a driver that never imports
torch, so they do not measure that overhead; S2V ran with 3.4 GB of headroom over the kill line in
Task 5. Running the presenter pass inside a B6 that drew stills in the same process is untested
**[LOW]**.

## 10. How to reproduce

```bash
# unit tests (no GPU, no model)
.venv/bin/python -m pytest tests/test_presenter.py -q -p no:cacheprovider
# one close-up (LongCat) and one medium shot (S2V) from autotest-EP01 through stages.media._present
.venv/bin/python -B scripts/presenter_validate.py --root data/models/presenter-t6/e2e/close-B \
  --shot 67400:72240:close:push_in:$PWD/channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png
.venv/bin/python -B scripts/presenter_validate.py --root data/models/presenter-t6/e2e/s2v-medium-C-portrait \
  --shot 175800:180640:medium:push_in:$PWD/channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png
# the wider-still runs (E16, E17): the same with framing close / medium and wider/cand-L0P2.png
# identity across the cut
data/models/musetalk/.venv/bin/python -I data/models/presenter-t6/cut_identity.py <clip A> <clip B> <joined>
# post-chain steps on the bake-off frames, and their scores
data/models/presenter-t6/score_post.sh
# wider stills: generate (studio venv, under the guard), then identity (MuseTalk venv)
bash scripts/run_capped.sh data/models/presenter-t6/wider flux .venv/bin/python -B data/models/presenter-t6/wider_stills.py
data/models/musetalk/.venv/bin/python -I data/models/presenter-t6/still_identity.py data/models/presenter-t6/wider
```

Installing on another machine: the two ComfyUI checkouts and venvs of Tasks 2–3
(`data/models/comfyui/`, `data/models/longcat/`, LongCat at `a0737b1`), the weights listed in the
config, and RIFE 4.25 under `data/models/rife/` (`train_log/{IFNet_HDv3.py,flownet.pkl}` from the
Practical-RIFE README's 4.25 link, `model/warplayer.py` from the repo at `bbfd2ea`).

## 11. Open gaps

| Gap | Measured now | Floor → target | Next step |
|---|---|---|---|
| Gestures on the LongCat route | body p95 20.9 (portrait still) | 25 → 40 | the wider still lifts it to 30.7 but drops identity to 0.617 (§5); needs a wider *reference* (operator: new portrait version and attestation) or outpainting |
| Head yaw | LongCat 12.0° (E15), S2V 17.8° (E17) | 20 → 35 | bake-off LongCat had 20–26° on the same lines with other seeds and prompts: yaw varies by seed **[MEDIUM]**; no prompt lever tested |
| Noise on LongCat | 0.641 (E15) | 1.0 → 0.6 | `hqdn3d=5:4:8:6` measured 6% lower than the chosen filter in the sweep with the face 1% softer; adopting it is a `presenter-v2.yaml` (it changes every clip's key) |
| Lip-sync worst case | LongCat 0.826 at −40 ms on line C with the wider still | 0.6 → 0.9 | LongCat's lead is ~60 ms (05 §3); a 30 fps-rate hold (66.7 ms) or ~60 ms of leading silence on the model's audio are untested |
| Scorer scale | SyncNet −0.17, face sharpness −90 at 1080 vs 480 for the same picture (§4.4) | — | make `video_quality_score.py` resize every clip to a fixed short side first (Task 1's tool; changes every historical number) |
| Face pixels at 1080 | face height ratio 0.25 (≈ 270 px) | 300 → 400 | a tighter close-up still; upscaling cannot add it |
| Grade | luma 152 on the portrait still; 105–107 with a low-key still | 50–120 | a low-key still that also holds identity (§5) |
| Production memory | not measured with torch already loaded in the B6 process | kill line 2,500 MiB | S2V left 3,948 MiB of headroom here; run one real B6 with a presenter shot under the guard before enabling a channel |
| Cost | LongCat ≈ 390 s, S2V ≈ 700 s per output second including cooldowns, scoring and post | ≤ 600 s/s | S2V medium shots exceed the budget; consider routing more framings to LongCat |
| Licences | 7 rows `verified_on: null` | human verification | operator |
| MuseTalk on the original path | 30 fps input to a 25 fps-calibrated lead | — | DEBT-010 |
| Hardware | GPU at 78–85 °C for most of E16 at the same 71 W that ran at 69 °C in E15 | — | operator: the fifth crash risk factor; a temperature kill (≥ 90 °C twice) was watched by the agent during the S2V runs but is not in `run_capped.sh` |

## 12. Pre-Change Declarations

Made before each edit, in `CLAUDE.md`'s format; condensed here.

| File | Current behaviour (before) | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `studio/core/config.py` | `ChannelPolicy.load` reads no presenter key; no renderer config type | `presenter_render: str \| None` from `channel.yaml`; `PresenterRender.load(name)` reads `renderers/<name>.yaml`, validates routes and fallback, keeps the file's sha256 | a typo'd route silently unused (refused instead) | `test_the_config_is_versioned_by_its_bytes…`, `test_a_channel_opts_in…` | HIGH |
| `studio/providers/__init__.py` | `build(set, fmt, drop, platforms)` | optional `presenter=` adds `Presenter` on real sets only; refuses a Ken Burns + MuseTalk fallback when the format names no lip-sync | other callers (doctor, voice) unchanged: default `None` | `test_with_a_presenter_config…` | HIGH |
| `studio/__main__.py` | `_providers(kind, fmt, drop, platforms)` | passes `policy.presenter_render` | none without the key | fast suite | HIGH |
| `studio/stages/media.py:b6_shots` (~line 262–293) | `motion` rewrites `presenter`→`kenburns`; every shot goes to the camera pool; `_lipsync` re-draws presenter mouths | with a `presenter` provider, presenter shots skip the pool and go to the new `_present`; without one, identical; the rewrite line is untouched | legacy drift | `test_without_a_presenter_config_a_presenter_shot_is_ken_burns_with_a_redrawn_mouth` | HIGH |
| `studio/stages/media.py:_write_disclosure` | models = image, video, hero, tts | adds the presenter models that rendered (not fallbacks), only when a presenter provider is active | a stale `presenter.json` (guarded) | fast suite | HIGH |
| `studio/pipeline.py:b9_master_qc` | `check_licences` over the format's providers | plus `Presenter.licences()` | LOCK 3 finds unverified rows until the operator verifies (intended) | `test_every_presenter_weight_reaches_the_licence_check` | HIGH |
| `studio/providers/presenter.py` (new) | — | routing, seeds, ComfyUI graphs, guard, renderer, RIFE retimer, scorer, fallback | none to existing paths | `tests/test_presenter.py` | HIGH |
| `studio/render/presenter_post.py` (new) | — | the post chain | — | delay, spec, RIFE split tests | HIGH |
| `renderers/presenter-v1.yaml`, `licenses.yaml` | no rows for LongCat, S2V, their encoders, RIFE | config file; 7 rows, `verified_on: null` | none until a channel opts in | licence test | HIGH |
| `scripts/run_capped.sh`, `comfy_run.py`, `comfy_nodes/cond_file.py`, `rife_run.py`, `presenter_validate.py` (new, tracked) | copies under gitignored `data/models/bakeoff/` | tracked copies the studio calls; `run_capped.sh` takes `MEM_MAX`, `SWAP_MAX`, `UNIT_PREFIX` and a unique unit name | — | used by every real run here | HIGH |
| `.agent-spec/TECH-DEBT-REGISTER.md` | DEBT-005, -007 open | DEBT-010 | — | — | HIGH |

## 13. Files changed or added

For Task 7, which commits only validated changes. "Pre-existing" files were already uncommitted
before Task 6 started and are not Task 6's.

| Class | File | Status |
|---|---|---|
| studio code | `studio/providers/presenter.py` | added |
| studio code | `studio/render/presenter_post.py` | added |
| studio code | `studio/stages/media.py` (`_present`, the presenter split in `b6_shots`, disclosure) | modified |
| studio code | `studio/core/config.py` (`PresenterRender`, `ChannelPolicy.presenter_render`) | modified |
| studio code | `studio/providers/__init__.py` (`build(presenter=)`, `_presenter`) | modified |
| studio code | `studio/pipeline.py` (presenter licences at B9) | modified |
| studio code | `studio/__main__.py` (passes `presenter_render`) | modified |
| studio code (scripts the studio runs) | `scripts/run_capped.sh`, `scripts/comfy_run.py`, `scripts/comfy_nodes/cond_file.py`, `scripts/rife_run.py` | added |
| tooling | `scripts/presenter_validate.py` (the end-to-end driver) | added |
| tests | `tests/test_presenter.py` (19 tests) | added |
| config | `renderers/presenter-v1.yaml` | added |
| config | `licenses.yaml` (7 rows, `verified_on: null`) | modified (on top of Task 1's uncommitted SFace/YuNet rows) |
| docs | `docs/video-quality/06-PIPELINE.md`, `EXPERIMENT-LOG.md` (E13–E20), `PENDING.md` (Task 6 row), `.agent-spec/TECH-DEBT-REGISTER.md` (DEBT-010) | added / modified |
| gitignored data | `data/models/presenter-t6/` (experiment scripts, post-step clips, hold-out test, wider stills, end-to-end clips, logs, `failed/`), `data/models/rife/` (RIFE 4.25, 24.6 MB + 22.9 MB zip), `data/models/realesrgan/` (rejected, 4.9 MB), `data/cache/presenter/` (conditioning, work dirs, records), `data/reference/scores/t6-*.json` | added |
| pre-existing, not Task 6 | `scripts/video_quality_score.py`, `tests/test_video_quality_score.py`, `docs/video-quality/0[1-5]*.md`, `PENDING.md` itself, `channels/autotest/channel.yaml`, `.gitignore`, `.agent-spec/**` other than the debt register, `.cursor/**`, `AGENTS.md` | untouched by Task 6 |

`channels/autotest/channel.yaml` was **not** given `presenter_render`.

## 14. What needs the operator

1. **Licences**: read and set `verified_on` for `longcat-video-avatar-1.6`, `longcat-whisper-large-v3`,
   `wan2.2-s2v-14b-q4km`, `wan-wav2vec2-large-english`, `wan-umt5-xxl-fp8`, `wan-2.1-vae`, `rife-4.25`
   (RIFE's training data is not named for 4.25). Until then LOCK 3 reports them on any master that
   used a presenter renderer.
2. **Enable a channel**: add `presenter_render: presenter-v1` to `channels/<slug>/channel.yaml`
   (not done for `autotest`). Expect ~390 s (LongCat) and ~690 s (S2V) of wall time per output
   second, and S2V's host RAM at 16 GB of the 20 GB.
3. **Watch the clips** (muted and with sound): `data/models/presenter-t6/e2e/close-B/clips/4beafccc4b4086bb.mp4`
   (LongCat), `s2v-medium-C-portrait/clips/11ffb4971f65e5df.mp4` (S2V), the cut
   `e2e/cut-portrait/picture.mp4`, and the wider-still renders `e2e/longcat-wider-C/…`,
   `e2e/s2v-medium-C/…`. Score L R E G I T S (01-REFERENCE §8).
4. **Wider still**: the six proposals in `data/models/presenter-t6/wider/` (best `cand-L0P2.png`,
   SFace 0.721) raise LongCat's gestures to the floor and fix the grade, but both models drift to
   identity 0.60–0.62 from it, and the stills read illustrated. Decide whether to draw a wider,
   low-key reference portrait (a new version: new face, new attestation).
5. **Hardware**: the GPU ran at 78–85 °C for most of E16 at the same power that ran at 69 °C an hour
   earlier.
