# 08: The empty mouth

Task 8 of the video-quality project. The operator watched the Task 7 master
(`data/reference/final/master.mp4`) and said: "when the lady is talking, the inside of the face
shows empty". This document covers the metric written to measure that, where the detail is lost,
the candidates tried, and what was decided. Every number comes from `scripts/video_quality_score.py`
(or its own functions run on landmark dumps of exactly the scorer's input), a guard log under
`data/reference/mouth/`, or ffprobe, all on 2026-11-23. Experiments are E24 onwards in
`EXPERIMENT-LOG.md`. **[HIGH]** unless marked otherwise.

**Verdict: THE MOUTH IS MEASURED AND A FIX EXISTS, BUT IT IS NOT ADOPTED: it costs the gesture floor
on two shots.** A new metric, `mouth_detail`, separates the empty mouths from the ones with teeth
(AUC 0.93 on 34 frames labelled by eye) and puts the reference's speaking shots at 7.0–14.0 against
the master's S2V shots at 5.5–5.9. The detail is mostly lost inside S2V itself (its raw frames
already hold the blobs); the post chain costs a further 15–20%, and no post-chain setting gets it
back without just sharpening the picture. S2V at 720p does not fit the card, and no restorer has a
clean licence under 2 GB. Routing medium shots to LongCat fixes the mouth: whole master 6.52 → 7.64
(target 7.0), every medium shot over the floor, teeth visible at every instant the operator
flagged, and identity across the cuts 0.85–0.89 where two cuts were 0.53–0.58. But on the two short
medium shots LongCat's hands stay down, and their gesture p95 drops from 38.6 and 26.1 to 13.1 and
14.1, under the Critical floor of 25. By the task's rule that is not adoptable. **The pipeline stays
on presenter-v1**; presenter-v1.1 (one route line) is left uncommitted for the operator, who can
weigh mouth against hands (§8).

---

## 1. The problem

Sampled every 0.5 s, many open-mouth frames of the master show a flat white, grey or cyan blob
where the teeth, tongue and oral gap should be. It is worst in the S2V medium shots (shot 1 at
1.5–2.0 s, shot 3 at 10–10.5 s); the LongCat close-ups keep more detail. S2V renders at 832x480,
so the mouth is about 6–8 px tall on the model's own canvas. No metric measured it.

## 2. The metric: `mouth_detail`

**Definition** (`mouth_crop_interior`, `mouth_interior`, `mouth_detail_summary`):

1. Frames: those with a face whose inner-lip gap (DWPose points 61–67, 62–66, 63–65) is at least
   **0.05 face heights** (`MOUTH_OPEN`). That is about 13 px at the 256 px face scale and 6 px on a
   480 copy. Below it, DWPose's landmark error (about 2 px at 480, from its 288x384 whole-frame
   input) leaves no interior to measure. The threshold barely matters: the per-shot means move
   by ≤ 0.4 between 0.05, 0.06 and 0.07.
2. The lower face (jaw points 3–13, nose base 31–35, lips 48–67) is cut out and resized so the face
   box is **256 px** tall (INTER_AREA, as `face_sharpness` does): face size is normalised.
3. Inside the inner-lip polygon (points 60–67): the mean absolute **horizontal second difference**
   at a 2 px step, ×100 over the median luma of the lower-face skin (the jaw-and-nose polygon
   minus the outer lips). Separate teeth, the gaps between them and a tongue's edge are vertical
   structure; a flat blob and the lips' own mostly horizontal edges give little. Dividing by the
   skin's luma removes exposure.
4. An interior more than half darker than 0.45 × the skin luma is an **open oral gap** (an "o"): a
   real mouth with nothing in it to resolve. It is counted (`dark_gap_frames`), not scored.
5. Report: `open_frames`, `dark_gap_frames`, `frames` (scored), `mean`, `p10`, and `rel_mean`.

`rel_mean` is the same interior measure divided by the same measure on the skin instead of by its
luma: whether the mouth holds as much fine structure as the face it sits in. It is nearly blind to
sharpening or blurring the whole picture, which `mean` is not (§5). It is the check on any gain,
not the metric, because it misses the cyan blob (§2.2).

### 2.1 How it was found

Labels first: a tile of every 4th open-mouth frame of the six master shots (65 frames) was
labelled by eye before any score was computed: 18 empty (a flat band or blob), 16 good (separate
teeth or a tongue), 5 dark gaps (`data/reference/mouth/labels.py`). Then candidates were scored
on those frames and on the reference's open-mouth frames:

| Candidate (inside the inner lips) | AUC good > empty | AUC reference > empty |
|---|---|---|
| luma std / skin | 0.51 | 0.39 |
| p95–p5 range / skin | 0.47 | 0.34 |
| dark-gap fraction | 0.43 | 0.60 |
| Laplacian variance / skin² | 0.55 | 0.74 |
| vertical second difference | 0.43 | 0.50 |
| horizontal first difference | 0.83 | 0.62 |
| **horizontal second difference / skin luma (`mean`)** | **0.93** | **0.93** |
| horizontal second difference / skin's own (`rel_mean`) | 0.90 | 0.91 |

The luminance statistics fail because the inner-lip polygon always holds some lip edge, and a
flat white band against dark lips has as much contrast as teeth do. What differs is structure
across the mouth: teeth repeat horizontally. Shrinking the polygon (to 60–90% of its width or
height), a median or a 75th percentile instead of the mean, and other resampling kernels changed
the AUC by ≤ 0.05; the plain polygon and the mean were kept.

### 2.2 Calibration

Reference: shots 1, 2, 5 and 6 of `SampleVideo.mp4` (the single-subject speaking shots, cut 0.1 s
inside each boundary and cropped `532:610:20:80` as in 01-REFERENCE §4). Master: the six shots'
480 copies, exactly as the pipeline scored them (`work/<key>/scored.mp4`).

| Clip | Open frames | Dark gaps | Scored | **mean** | **p10** | rel_mean |
|---|---|---|---|---|---|---|
| Reference shot 1 | 18 | 0 | 18 | 9.19 | 7.73 | 1.77 |
| Reference shot 2 | 79 | 8 | 71 | 7.96 | 5.92 | 2.10 |
| Reference shot 5 | 15 | 0 | 15 | 13.97 | 13.25 | 2.12 |
| Reference shot 6 | 36 | 10 | 26 | 7.03 | 5.67 | 2.88 |
| Master shot 1 (S2V) | 37 | 5 | 32 | **5.95** | 4.38 | 1.21 |
| Master shot 2 (LongCat) | 42 | 9 | 33 | 6.54 | **4.58** | 1.54 |
| Master shot 3 (S2V) | 71 | 5 | 66 | **5.67** | 4.86 | 1.52 |
| Master shot 4 (LongCat) | 12 | 4 | 8 | 8.79 | 6.83 | 2.55 |
| Master shot 5 (S2V) | 22 | 3 | 19 | **5.58** | 4.53 | 1.60 |
| Master shot 6 (LongCat, E15) | 65 | 2 | 63 | 8.15 | 6.53 | 2.23 |

Labelled frames: empty 5.43 (4.40–6.91), good 8.12 (5.43–11.09). **Floor: mean ≥ 6.5 and
p10 ≥ 5.0** (between the empty and good frames). **Target: mean ≥ 7.0 and p10 ≥ 5.6**, the
reference's lowest shot. Written into 01-REFERENCE §7 as a Critical row (facial realism).

**Does it separate what the operator saw?** The five lowest-scoring frames of the master (3.1–4.3)
are flat white or grey bands and one smooth tongue; the five highest (10.7–12.9) show separate
teeth (`data/reference/mouth/calib-worst-best.png`, the last tile of each row is a reference
frame). The 10–10.5 s window (shot 3 frames 77–90, the cyan blob) scores 4.6–7.0, mostly under the
floor. The 1.5–2.0 s window is shot 1's dark "o" (frames 37–41, counted as dark gaps) followed by a
blob whose inner-lip gap is 0.044, under the open-mouth threshold, so those frames are not
scored; the shot is caught by its mean (5.95) and p10 (4.38). The route split matches the
operator's: all three S2V shots fail the floor, two of three LongCat shots reach the target.

The master numbers above are the scorer's own functions on landmark dumps of exactly the
scorer's input; the full scorer, run later on the same 480 copies (`t8-before-shot*.json`), reads
5.90 / 6.58 / 5.62 / 8.46 / 5.54 / 7.66, within 0.12 (the dump crops the lower face slightly
differently). §6 uses the full scorer's numbers throughout.

**Limits.** `rel_mean` scores the cyan blob at 1.7–2.1, inside the reference's band (S2V's skin
is smooth on those frames). DWPose's landmarks are coarse at 480 (±2 px), so a single frame can
include lip edge; the measure is meant for shot means, where re-running the post chain and the score
on the same raw frames moves the mean by up to 0.2 and the p10 by up to 0.4 (shot 2, §6). It does not see colour: the blob's cyan tint is caught only because the
blob is flat.

## 3. Where the detail goes (E25)

Every stage of the post chain for the three S2V shots and one LongCat control, from the cached
work folders (no render), each trimmed to the shot and scored through the scorer's own input path.
The delivered clips were reproduced frame for frame from `retimed.mp4` (framemd5), so the split of
the last stage is exact. Cells are `mean / p10 (frames scored)`.

| Shot | Model PNGs (lossless) | `frames.mp4` (crf 12) | + delay | + `hqdn3d` | + RIFE 30 fps | 1080 clip, 480 copy (what the studio scores) | 1080 clip as is |
|---|---|---|---|---|---|---|---|
| 1 (S2V) | 6.97 / 5.61 (32) | 7.04 / 5.58 (33) | 7.28 / 5.27 (32) | 7.02 / 5.04 (36) | 6.35 / 4.69 (33) | **5.95** / 4.38 (32) | 6.28 / 4.79 (35) |
| 3 (S2V) | 7.19 / 5.46 (69) | 7.13 / 5.61 (68) | 7.01 / 5.85 (68) | 7.07 / 5.50 (68) | 6.21 / 5.07 (71) | **5.67** / 4.86 (66) | 6.18 / 4.92 (66) |
| 5 (S2V) | 6.92 / 6.02 (15) | 7.03 / 6.18 (17) | 7.06 / 6.26 (18) | 7.00 / 6.23 (19) | 6.14 / 5.07 (18) | **5.58** / 4.53 (19) | 6.19 / 5.28 (18) |
| 2 (LongCat) | 9.38 / 6.80 (28) | 9.32 / 6.46 (31) | 8.77 / 6.18 (29) | 8.91 / 6.30 (34) | 8.25 / 6.18 (33) | **6.54** / 4.58 (33) | 7.69 / 5.42 (32) |

The last stage split (`final_variants.sh`, 480 copies): lanczos 1080 at crf 0 gives 6.04 / 6.06 /
5.76 / 7.17, at crf 12 6.01 / 5.77 / 5.66 / 6.81, at the delivered crf 18 5.95 / 5.67 / 5.58 / 6.54.

**Where it is lost.**
- **Nothing before RIFE.** The crf 12 intermediate, the delay and `hqdn3d` each move the mean by
  ≤ 0.3, in no consistent direction: that is the measure's run-to-run noise on these clip lengths.
  The denoise is not the cause.
- **RIFE: −7 to −12%** (S2V −0.7 to −0.9, LongCat −0.7). From 16 fps, 135 of S2V's 146 output
  frames are interpolated, and an interpolated mouth is a blend of two mouth shapes.
- **Lanczos to 1080 and the 480 copy: a further −6 to −9% on S2V, −21% on LongCat**, of which the
  crf 18 encode is at most 0.6. Resampling up and back down attenuates detail near the 480 canvas's
  Nyquist limit, where tooth gaps are, and LongCat has more of it to lose. Scored at 1080 as
  delivered, the loss is about half that.
- **But S2V's own frames are already thin.** At 7.0 its raw mouths sit exactly on the reference's
  lowest shot, and the blobs and flat white bands are in the model's PNGs
  (`data/reference/mouth/raw-vs-final.png`: the cyan blob of shot 3 is there before any post step).
  A post-chain fix can at most give back the raw number, which is the target, not the reference
  band's middle (9.5).

## 4. Candidates

Order: cheapest first, as §3 set it. mouth_detail mean (`rel_mean`) per shot; the delivered
master is shot 1 5.95 (1.21), shot 3 5.67 (1.52), shot 5 5.58 (1.60), shot 2 6.54 (1.54).

### 4.1 (a) Post-chain changes (E26): none adopted

| Candidate | Shot 1 | Shot 3 | Shot 5 | Shot 2 (LongCat) | Verdict |
|---|---|---|---|---|---|
| Denoise off / gentler / masked | – | – | – | – | not run: `hqdn3d` costs nothing measurable (§3) |
| RIFE with upstream's flow `scale` 2 | 5.28 (1.13) | 5.25 (1.47) | 5.09 (1.49) | 6.01 (1.49) | worse on every shot |
| Final encode at crf 12 (crf 0 as the bound) | 6.01 (1.19) | 5.77 (1.53) | 5.66 (1.59) | 6.81 (1.62) | ±0.1 on S2V: noise; even lossless gives ≤ +0.4 |
| Luma unsharp mask after RIFE (`unsharp=5:5:0.6`) | 7.53 (1.21) | 7.66 (1.62) | 7.41 (1.69) | 9.51 (1.71) | the number passes, the mouth does not (below) |

The unsharp mask is the reason `rel_mean` exists. It lifts `mean` over the floor on every S2V
shot, but `rel_mean` moves by +0.00 to +0.17, and by eye the blobs are still blobs, with crisper
edges (`data/reference/mouth/usm-check.png`, before on top). It sharpens the picture; it does not
put teeth in the mouth. It would also raise grain (noise is already 0.56–0.64 against a 0.6 target).
Rejected without a full scoring run, as were the other two: none met its own objective first.

### 4.2 (b) S2V at 1280x720 (E27): rejected by the probe

A two-step probe of shot 3's own graph at 1280x720 (same seed, line, still and conditioning;
77 frames, one chunk) ran 1,690 s of sampling without finishing step 1 of 2 (the 480 render's
step 1 took 243 s). VRAM sat at 7,830 MiB from the first step and the GPU drew 32 W at 94–100%
busy, against 65–87 W at 480: the activations no longer fit beside the reserve, WDDM spills them
to shared system memory, and the GPU waits on it. Host RAM peaked at 16,697 MiB used, with
MemAvailable 3,305 MiB (0.8 GB above the guard's kill line) and the cgroup's 1 GB of swap full.
Disk reads were under 446 MB/s for less than 75 s while loading, then none, so this is not disk
weight streaming. But ≥ 28 min per step makes 20 steps ≥ 9.3 h for a 4.6 s shot (≥ 7,300 s per
output second, against the 600 budget and S2V's 723), on a host with ≤ 1 GB of headroom. Not
forced; stopped by hand.

After the stop, `nvidia-smi` kept reporting the GPU 100% busy at 32–34 W with 0 MiB used and no
process for about 11 minutes (SM clock 180 MHz, 64 °C). A 0.8 s CUDA matmul from the MuseTalk
venv cleared it (0%, 14.7 W, all 8 GB free), and nothing ran on the GPU in that time (§8).

### 4.3 (c) A restoration pass (E28): no candidate clears the licence bar

| Model | Code | Weights | Verdict |
|---|---|---|---|
| CodeFormer | S-Lab License 1.0 (non-commercial) | same | forbidden by the task |
| GPEN | no commercial grant | withdrawn by the author "due to commercial issues" | rejected |
| GFPGAN v1.4 | Apache-2.0, but its LICENSE carries NVIDIA Source Code License-NC (StyleGAN2) and CC BY-NC-SA 4.0 (DFDNet) parts | trained on FFHQ (CC BY-NC-SA 4.0); the default paste-back uses a CelebAMask-HQ face parser, the dataset `licenses.yaml` already forbids | rejected (and ruled out in 05-SELECTION) |
| RestoreFormer++ | Apache-2.0 | a Google Drive link with no licence, trained on FFHQ (CC BY-NC-SA 4.0) | rejected: no grant for the weights |
| SeedVR2 3B (video) | Apache-2.0 | Apache-2.0; smallest file 3.39 GB (fp8) + 0.50 GB VAE | over the 2 GB limit: **needs the operator** |

Nothing was downloaded or run. A per-frame face restorer would also redraw the teeth
independently on every frame, the flicker the task warned about; SeedVR2 is a video model and
would not, which is why it is the one worth the operator's decision. Because nothing is used,
no `licenses.yaml` row was added.

### 4.4 (d) Route medium shots to LongCat (E29)

**Why, written in the log before the render (E29).** After §3 and §4.1–4.3 the mouth is lost
inside S2V, and the two generation-side fixes the task named are out. LongCat is already
installed, licensed (MIT) and in the pipeline as Task 5's primary model, and its own frames carry
more mouth (raw 9.32 against S2V's 7.0; master shots 4 and 6 already at the target). It is
cheaper (Task 7: 457–508 s per output second against S2V's 723; host RAM ≤ 4.7 GB against
15.6 GB, the lighter load on a host that has crashed under sustained pressure) and it is a
one-line route change in a new config, with no download and no venv. The known risk is the reason
S2V got medium shots in Task 6: gestures (LongCat body p95 11–21 in Task 5 and E15, though 32 and
29 on Task 7's new shots).

**The experiment.** Shot 3 of the master (the worst S2V shot by the operator's eye) rendered by the
studio's own `Presenter` with presenter-v1 and only `route.medium` changed: same still, line,
prompt, seed (1776051030), post chain, guard and 480 scoring.

| Metric (480 copy) | Floor → target | S2V (master) | **LongCat (E29)** |
|---|---|---|---|
| mouth_detail mean / p10 | 6.5 / 5.0 → 7.0 / 5.6 | 5.67 / 4.86 | **8.44 / 6.51** |
| mouth_detail rel_mean (check) | rises with the mean | 1.52 | **2.12** |
| open / dark-gap / scored frames | – | 71 / 5 / 66 | 59 / 15 / 44 |
| SyncNet confidence / offset | ≥ 0.60, ≤ 80 ms | 1.000 / 0 | 1.000 / 0 |
| Identity mean / min | 0.70 / 0.50 | 0.799 / 0.687 | **0.841 / 0.727** |
| Face sharpness | ≥ 80 → ≥ 100 | 125.3 | 115.4 |
| Flicker | ≤ 0.6 → ≤ 0.45 | 0.180 | 0.144 |
| Noise σ | ≤ 1.0 → ≤ 0.6 | 0.563 | 0.616 |
| Body p95 / mean (px/s) | ≥ 25 / ≥ 8 | 26.1 / 9.5 | **49.7 / 13.9** |
| Head yaw / pitch (°) | ≥ 20 / ≥ 10 | 13.8 / 11.2 | **28.2** / 10.6 |
| Mouth activity | ≥ 0.015 | 0.0287 | 0.0296 |
| Render (s) / host RAM used (MiB) | – | 2,937 / 15,638 | **1,604 / 4,035** |

By eye (`data/reference/mouth/e29-shot3-tile.png`, S2V on top, LongCat below, the same seven
instants): separate teeth and a tongue where S2V had a flat white band, and teeth at 3.35–3.6 s,
the operator's 10–10.5 s, where S2V had the cyan blob. `rel_mean` rises by the same 40% as the
mean, so it is the mouth that changed, not the sharpness. It costs 10 points of face sharpness
(still above the target) and 0.05 of noise (over the 0.6 objective, under the floor). The GPU
peaked at 84 °C (one watchdog alert, 09:55:32) with a 72.8 °C mean, so no 10-minute cooldown was
due.

## 5. Decision

Three steps, each measured before the next.

1. **(a) post chain: rejected.** Nothing in it is the main cause, and nothing tried gives back the
   loss honestly (§4.1).
2. **(b) 720p and (c) restoration: rejected** before any render: the first does not fit the card
   and memory (§4.2), the second has no candidate with a commercial grant under 2 GB (§4.3).
3. **(d) LongCat for medium shots** passed on shot 3 (E29) and was taken to the whole master as
   `renderers/presenter-v1.1.yaml`: a new file beside v1, one route line plus its header, the
   same `seed_salt` so every shot keeps its seed. Its sha256 (`3e008471…`) gives all six shots new
   cache keys (checked: `data/reference/final-v2/keys.py` reproduces v1's six keys exactly and
   gives v1.1 six new ones; `tests/test_presenter.py` asserts the VERSION differs). On the master
   (§6) it held every Critical floor except gestures, which failed on shots 1 and 5.

**Not adopted.** The task's rule is that a candidate may not take a Critical metric under its
floor, and gestures are Critical. Nothing was changed in `renderers/presenter-v1.yaml`,
`studio/render/presenter_post.py` or the provider. What is committed is the metric (scorer and
tests), its row in 01-REFERENCE §7 and these documents. `renderers/presenter-v1.1.yaml` and its
test in `tests/test_presenter.py` are in the working tree, uncommitted, ready if the operator
accepts the trade (§8). No channel uses either config (`channels/autotest/channel.yaml` untouched
by this task).

Fast suite (`.venv/bin/python -m pytest -m "not slow" -q -p no:cacheprovider`, nothing rendering):
**368 passed, 2 skipped, 5 deselected** in 279 s in the working tree: Task 7's 362, the 5 new
mouth tests and the uncommitted v1.1 test (367 in the commit).

## 6. Before and after

The six-shot master re-made under presenter-v1.1 (`data/reference/final-v2/master.mp4`, 1920x1080,
30/1, 634 frames, 21.135 s, AAC 48 kHz). Only shots 1 and 5 were rendered: the raw frames of
shots 2, 4, 6 (v1's LongCat renders) and 3 (E29) were reused, after checking that v1.1 submits
the identical LongCat graph for each (bar the output prefix); the post chain and the 480 score
re-ran on all six. "Before" is the Task 7 master's own 480 copies through the same scorer version.

| Shot | Route | mouth mean / p10 (rel) | SyncNet / ms | Identity mean / min | Face sharp. | Flicker | Noise | Body p95 / mean | Yaw / pitch ° | Mouth act. |
|---|---|---|---|---|---|---|---|---|---|---|
| Floor | | 6.5 / 5.0 | 0.60 / 80 | 0.70 / 0.50 | 80 | 0.6 | 1.0 | 25 / 8 | 20 / 10 | 0.015 |
| 1 before | S2V | 5.90 / 4.51 (1.23) | 0.800 / 0 | 0.754 / 0.572 | 142.3 | 0.203 | 0.591 | 38.6 / 11.3 | 12.8 / 10.7 | 0.0266 |
| 1 **after** | LongCat | **6.92 / 5.73** (2.08) | 1.000 / 0 | 0.859 / 0.805 | 118.3 | 0.170 | 0.635 | **13.1 / 5.5** | 13.4 / 10.5 | 0.0232 |
| 2 before | LongCat | 6.58 / 5.01 (1.57) | 0.947 / 0 | 0.826 / 0.724 | 114.5 | 0.146 | 0.615 | 32.2 / 9.5 | 22.2 / 9.6 | 0.0231 |
| 2 after | LongCat (same frames) | 6.40 / 4.58 (1.50) | 0.947 / 0 | 0.826 / 0.717 | 114.1 | 0.150 | 0.611 | 32.2 / 9.5 | 22.8 / 10.5 | 0.0230 |
| 3 before | S2V | 5.62 / 4.83 (1.51) | 1.000 / 0 | 0.799 / 0.687 | 125.3 | 0.180 | 0.563 | 26.1 / 9.5 | 13.8 / 11.2 | 0.0287 |
| 3 **after** | LongCat | **8.68 / 6.69** (2.15) | 1.000 / 0 | 0.838 / 0.722 | 115.3 | 0.145 | 0.615 | 50.6 / 13.9 | **26.1** / 9.9 | 0.0295 |
| 4 before | LongCat | 8.46 / 6.52 (2.46) | 1.000 / 0 | 0.793 / 0.729 | 116.8 | 0.136 | 0.616 | 29.0 / 11.9 | 23.4 / 11.7 | 0.0176 |
| 4 after | LongCat (same frames) | 8.39 / 6.22 (2.47) | 1.000 / 0 | 0.796 / 0.728 | 115.2 | 0.132 | 0.608 | 28.8 / 11.9 | 25.8 / 12.5 | 0.0190 |
| 5 before | S2V | 5.54 / 4.61 (1.55) | 0.889 / +40 | 0.818 / 0.605 | 127.3 | 0.188 | 0.576 | 26.1 / 8.3 | 15.0 / 13.0 | 0.0236 |
| 5 **after** | LongCat | **7.29 / 6.29** (1.94) | 0.889 / 0 | 0.826 / 0.768 | 102.4 | 0.145 | 0.607 | **14.1 / 5.9** | 15.3 / 12.7 | 0.0270 |
| 6 before | LongCat (E15) | 7.66 / 5.78 (2.10) | 0.957 / 0 | 0.850 / 0.796 | 116.3 | 0.167 | 0.641 | 20.9 / 5.7 | 12.0 / 11.0 | 0.0258 |
| 6 after | LongCat (same frames) | 7.88 / 5.99 (2.18) | 0.957 / 0 | 0.848 / 0.796 | 116.9 | 0.168 | 0.643 | 21.0 / 5.7 | 12.9 / 11.9 | 0.0243 |
| whole before | – | 6.52 / 4.75 (1.71) | 0.903 / 0 | 0.814 / 0.566 | 124.0 | 0.164 | 0.610 | 27.4 / 9.3 | 20.3 / 12.0 | 0.0258 |
| whole **after** | – | **7.64 / 5.77** (2.03) | 0.903 / 0 | 0.837 / 0.720 | 116.5 | 0.154 | 0.628 | 28.7 / 9.2 | 21.6 / 11.6 | 0.0264 |

Identity across the cuts (Task 6's `cut_identity.py`, on the delivered 1080 clips):

| Cut | Before (v1) | After (v1.1) |
|---|---|---|
| 1 → 2 | 0.922 (S2V → LongCat) | 0.888 |
| 2 → 3 | **0.582** (LongCat → S2V) | **0.851** |
| 3 → 4 | 0.821 | 0.846 |
| 4 → 5 | **0.534** (LongCat → S2V) | **0.847** |
| 5 → 6 | 0.946 | 0.893 |

Also on the whole master: blinks 8.5 → 22.7 per minute (now inside the 10–40 target), luma 153.1
→ 152.6 (the high-key miss is unchanged), camera locked off as before.

**What got better:** the mouth (whole master to the target; the three changed shots +1.0, +3.1 and
+1.8, and `rel_mean` with them, so it is the mouth and not the sharpness); identity at every
changed shot and across both LongCat → S2V cuts, which was a Task 7 miss; shot 3's yaw (26°, a
pass); SyncNet on shot 1 (0.80 → 1.00) and shot 5's offset (+40 → 0 ms); flicker.
**What got worse:** gestures on shots 1 and 5 (body p95 13.1 and 14.1 against the 25 floor; body
mean 5.5 and 5.9 against the High floor of 8), visible in the frames: her hands stay low; face
sharpness on shot 5 (127 → 102, still over the 100 target); noise by up to 0.06 (all under the
1.0 floor, all over the 0.6 objective as LongCat already was).
**Unchanged:** shot 2's mouth sits on the floor (6.58 / 5.01 before, 6.40 / 4.58 after, from the
same raw frames: run-to-run noise of the post chain and the measure). It is a close-up the route
change does not touch; LongCat's raw frames for it read 9.3, so its loss is the post chain's (§3).

**Artefacts.**
- Master: `data/reference/final-v2/master.mp4` (sha256 `8d297e436813a85a…`, 8.5 MB; clips `final-v2/clips/`).
- Before/after mouth tile: `data/reference/final-v2/mouth-before-after.png` (the same ten instants
  of both masters, cut around YuNet's mouth corners: 0.7, 1.75, 4.0, 8.9, 10.0, 10.25, 10.5, 14.0,
  15.0, 18.5 s; old on top).
- Side by side: `data/reference/compare-mouth.mp4` (1920x1080, 30 fps, 634 frames, the new master's
  audio): both masters full-frame on top, each one's face at 2x below.

## 7. Reproduce

All Task 8 working files are under the gitignored `data/reference/mouth/` and
`data/reference/final-v2/`; every heavy step runs under `scripts/run_capped.sh`.

```bash
# metric unit tests (studio venv, numpy only)
.venv/bin/python -m pytest tests/test_video_quality_score.py -q -p no:cacheprovider
# E24: landmark dumps of the reference shots and the master's 480 copies, then the scorer's own measure
bash data/reference/mouth/run_dump.sh
data/models/musetalk/.venv/bin/python data/reference/mouth/calib.py data/reference/mouth/calib-480.json ref1 ref2 ref5 ref6 m0 m1 m2 m3 m4 m5
.venv/bin/python data/reference/mouth/rank.py data/reference/mouth/calib-480.json m0,m1,m2,m3,m4,m5
# E25: every post-chain stage, and the last stage split
bash data/reference/mouth/run_ablation.sh && bash data/reference/mouth/final_variants.sh
# E26: RIFE scale 2, crf, unsharp (run_rife2.sh; run_dump2.sh on the variants; calib.py; ablation_table.py)
# E27: the 720p probe (stopped by hand after 1,690 s of sampling)
bash data/reference/mouth/s2v720/run.sh probe
# E29: one master shot through LongCat (index 2 = shot 3)
.venv/bin/python -B data/reference/mouth/route_exp.py 2
# §6: v1.1 master (keys, reuse check and seeding are in 08-MOUTH §6 and E30), then scoring and artefacts
.venv/bin/python -B data/reference/final-v2/keys.py presenter-v1.1 data/reference/final/lips
bash data/reference/final/gpu_watch.sh data/reference/final-v2 &     # stop: touch data/reference/final-v2/STOP_WATCH
bash data/reference/final-v2/render_all.sh
.venv/bin/python -B data/reference/final-v2/assemble.py
bash data/reference/final-v2/score_all.sh && .venv/bin/python data/reference/final-v2/tables.py
data/models/musetalk/.venv/bin/python data/reference/mouth/tile_compare.py data/reference/final/master.mp4 data/reference/final-v2/master.mp4 data/reference/final-v2/mouth-before-after.png 0.7 1.75 4.0 8.9 10.0 10.25 10.5 14.0 15.0 18.5
data/models/musetalk/.venv/bin/python data/reference/mouth/compare_mouth.py data/reference/final/master.mp4 data/reference/final-v2/master.mp4 data/reference/compare-mouth.mp4
```

## 8. Needs the operator

1. **Mouth or hands.** Watch `data/reference/compare-mouth.mp4` and `final-v2/mouth-before-after.png`.
   If the fuller mouth is worth stiller hands on short medium shots, commit
   `renderers/presenter-v1.1.yaml` with its test (both in the working tree) and point a channel at
   it. If not, presenter-v1 stays. A middle way not tried here (a new objective, so a new
   experiment): LongCat for medium shots longer than one 93-frame segment (shot 3, 4.6 s, had
   gesture p95 50.6) and S2V for shorter ones; or a LongCat prompt or audio-guidance setting aimed
   at gestures.
2. **SeedVR2 3B** (Apache-2.0, a temporally consistent video restorer) is the only licence-clean
   restoration candidate; its smallest checkpoint is 3.39 GB + 0.50 GB, over the 2 GB download limit.
3. **Hardware.** After the 720p probe was stopped, `nvidia-smi` showed the GPU 100% busy at 32–34 W
   with no process and 0 MiB for about 11 minutes, until a small CUDA job cleared it. The power cap
   now reads 59 W and WSL sees 20 GB (the memory note says 24 GB). LongCat renders peaked at 84–85 °C
   (two watchdog alerts, no kill), warmer than Task 7's 72 °C at similar power.
4. Carried over: the rubric on both masters, the presenter licence rows, the coverage, the grade.

## 9. Pre-Change Declarations

| File | Current behaviour | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `scripts/video_quality_score.py` | `picture_metrics` reports mouth opening (`mouth_activity`) but nothing inside the mouth | adds `polygon_mask`, `mouth_interior`, `mouth_crop_interior`, `mouth_detail_summary`, `MOUTH_OPEN`, `SKIN_TEXTURE_MIN`, and a `mouth_detail` key to the report; no existing key changes | a new key in every score JSON; nothing reads it but the docs (the provider copies a fixed key list into records) | `tests/test_video_quality_score.py` (5 new tests: polygon fill, teeth vs blob and exposure, sharpening vs `rel`, dark gap, summary) | HIGH |
| `renderers/presenter-v1.1.yaml` (uncommitted) | – | new file: v1 plus `route.medium: longcat` | none until a channel names it; new cache keys by construction | `tests/test_presenter.py::test_v1_1_sends_medium_shots_to_longcat_and_changes_nothing_else` (uncommitted) | HIGH |
