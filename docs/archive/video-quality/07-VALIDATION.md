# 07: Final validation: one full video against the reference

Task 7 of the video-quality project. One complete presenter video was made with the Task 6
pipeline (`renderers/presenter-v1.yaml`, sha256 `5aee13619280fb3b830375cae1bf48f1527326d10afe0d04b39be498b494714f`)
through the studio's own path (`scripts/presenter_validate.py` → `stages.media._present` → `Presenter`
→ `render/presenter_post.finish` → scorer). It was cut with the narration by the studio's edit and mix
code and compared with the reference reel `data/reference/SampleVideo.mp4`, one criterion at a time.
Every number comes from a scorer JSON under `data/reference/scores/t7-*.json`, a clip's
`score.json`/`record.json` under `data/cache/presenter/work/<key>/`, a guard log under
`data/reference/final/logs/`, or ffprobe, all on 2026-11-22/23. Each metric is judged on its own;
there is no aggregate score. **[HIGH]** unless marked otherwise.

**Verdict: PASS ON THE PIPELINE, NOT YET AT THE REFERENCE.** The master is the right shape (21.13 s,
6 shots, 2.17–4.84 s each, 1920x1080, 30 fps, H.264 + AAC). Lip-sync holds on every shot after the
cut (SyncNet 0.80–1.00, 0 or 40 ms), and so do identity (mean 0.754–0.850 per shot, min ≥ 0.572),
mouth activity, gestures on 5 of 6 shots, flicker, sharpness, noise floor and format. It does not
read like the reel. Every shot shows the same waist-up framing of the same high-key portrait (luma
153 against 83). Three of the five cuts are near-invisible jump cuts. The camera is locked off. Head
yaw passes on only 2 of 6 shots. Identity across a LongCat → S2V cut drops to 0.534–0.582. The one
grade experiment (E23) brought luma, contrast and saturation onto the reference but pushed one
shot's identity under its Critical floor, so it was **not adopted**. The rubric (L R E G I T S)
needs the operator.

---

## 1. What was rendered

**Content.** autotest-EP01's narration from 51.100 s to 72.240 s (`vo_en.wav`, Kokoro TTS), five
sentences about the Panama Canal's lakes, cut at the silences between sentences and at one comma
pause (word timings from EP01's `alignment.json`). Host-01 on the canonical portrait
`channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png` for every shot. The wider FLUX
stills were not used. The prompt is `presenter_validate.py`'s, as in Task 6. `channels/autotest/channel.yaml`
was not touched: the driver builds the presenter provider from `presenter-v1` itself and only reads
the channel policy.

**Shape.** 6 shots alternating S2V medium and LongCat close (3 + 3), 634 frames = 21.133 s.
Reference: 22.97 s, 6 complete shots + 1 partial, median 3.67 s. Final: median 3.45 s, mean 3.52 s.

| # | Span (ms) | Frames @30 | Words | Framing → route | Seed | Clip key | Native frames | Wall s (shot) | s per output s |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 51,100–53,800 | 81 (2.700 s) | "Gatun is the larger of the two." | medium → S2V | 822623828 | `63dd3bac4c69ec16` | 45 @ 16 | 1,922.8 | 712 |
| 2 | 53,800–58,000 | 126 (4.200 s) | "The canal authority calls those lakes crucial to its operation." | close → LongCat | 923321565 | `b5b87b42979ace2c` | 173 @ 25 (2 segments) | 2,067.9 | 492 |
| 3 | 58,000–62,600 | 138 (4.600 s) | "That water supplies the locks and the channels the ships sail through." | medium → S2V | 1776051030 | `a863592c106ec68f` | 77 @ 16 | 3,341.3 | 726 |
| 4 | 62,600–64,770 | 65 (2.167 s) | "When the rain falls short," | close → LongCat | 1200030401 | `bfdad17478308cb0` | 93 @ 25 (1 segment) | 1,168.8 | 539 |
| 5 | 64,770–67,400 | 79 (2.633 s) | "the lake levels fall too." | medium → S2V | 1626570868 | `d6efb23529deddfb` | 45 @ 16 | 1,914.9 | 727 |
| 6 | 67,400–72,240 | 145 (4.833 s) | "At most, the canal can sustain 36 to 38 crossings a day." | close → LongCat | 1656694827 | `4beafccc4b4086bb` | 173 @ 25 | (E15: 1,884.6) | (390) |

Shot 6 is exactly Task 6's validated E15 clip: same span, still, prompt, camera, config and seed,
so the same cache key. It was reused byte for byte, not re-rendered. Shot wall time includes the
guard's 300 s cooldown, the render, RIFE and the 480 score. LongCat renders whole 93-frame segments,
so a 2.2 s shot costs one segment and a 4.2 s shot costs two (6.92 s of frames).

**Wall time.** The five new shots took 10,603 s (2 h 57 min, 22:27:58 → 01:24:41) under the driver,
or 10,416 s summed over shots: 639 s per output second, or 582 s/s with E15 included. By route:
S2V 723 s/s (7,179 s for 9.93 s), LongCat 508 s/s on these shots (3,237 s for 6.37 s; 457 with E15).
Scoring afterwards took about 28 min for the main scores plus 15 min for E23.

**Peaks** (`scripts/run_capped.sh`, 17G cap, 1G swap, kill < 2,500 MiB, 300 s cooldown; nothing ran
beside a render):

| Shot | Route | VRAM MiB | Host RAM used MiB | Min MemAvailable MiB | cgroup anon MiB | Swap MiB | Peak W | Peak °C | Mean °C (render) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | S2V | 5,596 | 14,745 | 5,257 | 13,223 | 265 | 69.1 | 71 | 65.7 |
| 2 | LongCat | 6,864 | 3,499 | 16,503 | 2,037 | 1,024 | 71.5 | 71 | 64.1 |
| 3 | S2V | **7,006** | **15,638** | **4,364** | **14,075** | 1,024 | 87.5 | **72** | 65.3 |
| 4 | LongCat | 6,862 | 3,206 | 16,796 | 1,721 | 951 | 79.1 | 69 | 65.1 |
| 5 | S2V | 5,596 | 14,224 | 5,778 | 12,711 | 736 | 65.6 | 70 | 65.3 |

LongCat's cgroup `memory.peak` reads 17,408 MiB (the cap) on shots 2 and 4. That is page cache
from reading the weights, not anon memory, which peaked at 2.0 GB. Every scorer run stayed at
≤ 2,816 MiB VRAM and ≥ 13,317 MiB MemAvailable.

**Temperature watchdog** (`data/reference/final/gpu_watch.sh`). It logged utilisation, memory,
temperature and power every 10 s from 22:27 to the end of scoring: 1,208 samples
(`gpu-watch.csv`). The maximum was 71 °C and no sample reached 80 °C. No ≥ 84 °C alert fired, there
was no ≥ 90 °C kill, and no render averaged above 82 °C, so no 10-minute cooldown was needed. The
guard also logged `nvidia-smi` every 5 s per step (`<work>/*-render.gpu.csv`). No memory or disk
watchdog fired, and the host did not crash (uptime continuous from before the run). The S2V,
LongCat and MuseTalk venvs and the ComfyUI checkouts were unchanged
(`data/models/bakeoff/logs/state-task7-before.txt` = `state-task7-after.txt` = `state-task6-after.txt`).

## 2. Assembly

`data/reference/final/assemble.py`, using the studio's own functions as `b6_shots`/`b8_post` do:
`render.assemble.concat_with_transitions` (all cuts, no grade, so a stream copy of the six clips),
the narration span cut at its own 48 kHz, `mix_audio(narration, None, room_tone_db=-60)` (b8's
real-set mix with no music bed), and `mux`.

| Master | `data/reference/final/master.mp4` (sha256 `ad4640af87b27e06…`, 8.6 MB) |
|---|---|
| Video | H.264, 1920x1080, 30/1, 634 frames (21.134 s) |
| Audio | AAC 48 kHz stereo, 21.056 s by the container (the mix is 21.140 s), integrated −13.9 LUFS |
| Cuts (scene score, ffmpeg) | 2.700 s **0.016**, 6.900 s 0.213, 11.500 s **0.039**, 13.667 s 0.230, 16.300 s **0.016**. The reference's six cuts score 0.33–0.48 and nothing else in it scores above 0.08 |

## 3. Per-metric verdict against 01-REFERENCE §7

Per-shot numbers are the 480 copy (Task 6's decision, 06-PIPELINE §4.4). The master was scored
whole and also cut back into its shots with its own AAC audio. **The cut-back scores are identical
to the clips' own on every picture metric and on SyncNet confidence and offset**: the picture is a
stream copy, and the confidence is a whole-window fraction. `similarity_in_sync` moves by ≤ 0.004
(e.g. shot 1: 0.706 → 0.702), confirming the audio path did change. So the A/V sync rows below hold
after the cut.

| Priority | Criterion (metric) | Floor → target | Final video | Verdict |
|---|---|---|---|---|
| Critical | Lip-sync (`lipsync` conf / offset), per shot after the cut | ≥ 0.60, ≤ 80 ms → ≥ 0.90, ≤ 40 ms | 0.800 / 0 · 0.947 / 0 · 1.000 / 0 · 1.000 / 0 · 0.889 / +40 · 0.957 / 0; whole master 0.903 / 0 | **PASS** floor on 6/6; target on 4/6 (shots 1 and 5 under 0.90) |
| | same, delivered 1080 clip scored as is | (diagnostic, scale-dependent) | 0.500 · 0.842 · 0.905 · 1.000 · 0.778 · 0.783, all at 0 ms | shot 1 under 0.60 at 1080 (scorer scale, §4.4 of 06) |
| Critical | Lip-sync by eye (L) | ≥ 3 → ≥ 4 | not scored | **needs the operator** |
| Critical | Facial realism (R) | ≥ 3 → ≥ 4 | not scored | **needs the operator** |
| Critical | Face px at 1080 short side (`face_height_px` at 1080) | ≥ 300 → ≥ 400 | 276–296 (ratio 0.254–0.275) on every shot, both routes | **MISS** (every shot) |
| Critical | Expressions (E) | ≥ 3 → ≥ 4 | not scored | **needs the operator** |
| Critical | Head yaw / pitch range (°) | ≥ 20 / ≥ 10 → 35 / 12 | yaw 12.8 · **22.2** · 13.8 · **23.4** · 15.0 · 12.0; pitch 10.7 · 9.6 · 11.2 · 11.7 · 13.0 · 11.0 | **MISS** yaw on 4/6 (all S2V and shot 6); pitch 9.6 on shot 2 |
| Critical | Mouth activity | ≥ 0.015 → 0.018–0.035 | 0.0266 · 0.0231 · 0.0287 · 0.0176 · 0.0236 · 0.0258 | **PASS** (target on 5/6; shot 4 0.0176) |
| Critical | Blinks | ≥ 1 in a 5 s+ clip → 10–40 /min on ≥ 10 s | whole master 8.5 /min (≈ 3 blinks in 21 s); per shot 0–57 (too short to read) | **PASS** floor, **MISS** target (8.5 < 10) |
| Critical | Gestures (`body_motion.p95`) | ≥ 25 → ≥ 40 | 38.6 · 32.2 · 26.1 · 29.0 · 26.1 · **20.9**; whole 27.4 | **PASS** 5/6, **MISS** shot 6 (E15's LongCat clip); target on none |
| Critical | Gestures by eye (G) | ≥ 3 → ≥ 4 | not scored | **needs the operator** |
| Critical | Identity (`identity` mean / min vs portrait) | 0.70 / 0.50 → 0.80 / 0.65 | 0.754/0.572 · 0.826/0.724 · 0.799/0.687 · 0.793/0.729 · 0.818/0.605 · 0.850/0.796; whole 0.814 / 0.566 | **PASS** floor on 6/6; target mean on 3/6, min on 4/6 |
| Critical | Identity across each cut (SFace, last face → first face) | (Task 6 used 0.70) | 0.922 · **0.582** · 0.821 · **0.534** · 0.946 (§5) | **MISS** on both LongCat → S2V cuts; ≥ 0.50 and ≥ SFace's 0.363 on all |
| Critical | Identity by eye (I) | ≥ 4 → 5 | not scored | **needs the operator** |
| Critical | Reference similarity (S) | ≥ 3 → ≥ 4 | not scored; by the agent's eye on `compare-final.mp4`, one element in common at most (a speaking adult in daylight) **[LOW]** | **needs the operator** |
| Critical | Grade: luma / contrast (saturation) | luma 50–120, contrast 35–70 → ±20% of 83 / 46 / 0.24 | luma 152.1–154.4, contrast 70.1–72.2, saturation 0.294–0.303; whole 153.1 / 71.0 / 0.299 | **MISS** luma (all), contrast (all, just over 70), saturation target (all) |
| Critical | Cadence: shot length; angle per cut | every shot ≤ 6 s → 2–4.5 s, a new angle at each cut | 2.70 · 4.20 · 4.60 · 2.17 · 2.63 · 4.83 s; same framing in all six shots, cut scene scores 0.016–0.230 | **PASS** length floor (4/6 in 2–4.5 s); **MISS** angle change (3 of 5 cuts are jump cuts) |
| High | Body movement (`body_motion.mean`) | ≥ 8 → ≥ 15 | 11.3 · 9.5 · 9.5 · 11.9 · 8.3 · **5.7**; whole 9.3 | **PASS** 5/6, **MISS** shot 6; target on none |
| High | Camera movement (`camera_motion.speed`) | ≥ 2 px/s → 3–17 | 0.006–0.030 on every shot; whole 0.011 | **MISS** (locked off; the presenter route does not apply the shot's `camera` move) |
| High | Flicker | ≤ 0.6 → ≤ 0.45 | 0.136–0.203; whole 0.164 | **PASS** target |
| High | Temporal stability by eye (T) | ≥ 3 → ≥ 4 | not scored | **needs the operator** |
| High | Face sharpness (480 copy) | ≥ 80 → ≥ 100 | 142.3 · 114.5 · 125.3 · 116.8 · 127.3 · 116.3; whole 124.0 (1080 as is: 26.5–32.7, scorer scale) | **PASS** target |
| High | Frame sharpness | ≥ 40 → ≥ 60 | 104.3–118.5 (1080 as is: 81.9–92.9) | **PASS** target |
| High | Grain (`noise_sigma`) | ≤ 1.0 → ≤ 0.6 | 0.591 · 0.615 · 0.563 · 0.616 · 0.576 · 0.641; whole 0.610 | **PASS** floor; target on 3/6 (the S2V shots); LongCat 0.615–0.641 |
| High | Delivery format | ≥ 720, ≥ 24 fps → 1080, 25/30 | 1920x1080, 30/1, yuv420p H.264, AAC; exact frame counts per shot | **PASS** target |
| Secondary | Render performance | finishes; VRAM ≤ 8,151, no spill; RAM ≤ 20 GB → ≤ 600 s/s | all finished; VRAM ≤ 7,006 MiB; host RAM ≤ 15,638 MiB; 639 s/s overall (S2V 723, LongCat 508) | **PASS** floor, **MISS** target (S2V) |
| — | Duration | 20–25 s of speech | 21.133 s picture, 21.14 s narration | **PASS** |

Re-measured known misses, as the task asked: **head yaw** (still a miss on S2V and on E15; LongCat
shots 2 and 4 pass at 22–23°); **LongCat body motion** (the new LongCat shots pass at body p95 32.2
and 29.0, so only E15 misses with 20.9); **luma** (152–154, unchanged); **cut identity** (worse
than E20's 0.672 on two cuts, 0.582 and 0.534, and better on the other three); **S2V's s/s budget**
(723 against 600).

## 4. Per-shot table (480 copy, the pipeline's own `score.json`)

| Shot | Route | SyncNet / offset | Identity mean / min | Face sharp. | Frame sharp. | Noise | Flicker | Yaw / pitch ° | Mouth | Body mean / p95 | Camera px/s | Luma / contrast / sat. | Face px (ratio) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | S2V | 0.800 / 0 | 0.754 / 0.572 | 142.3 | 118.5 | 0.591 | 0.203 | 12.8 / 10.7 | 0.0266 | 11.3 / 38.6 | 0.030 | 153.3 / 72.2 / 0.302 | 130 (0.271) |
| 2 | LongCat | 0.947 / 0 | 0.826 / 0.724 | 114.5 | 109.7 | 0.615 | 0.146 | 22.2 / 9.6 | 0.0231 | 9.5 / 32.2 | 0.013 | 154.0 / 71.1 / 0.297 | 130 (0.271) |
| 3 | S2V | 1.000 / 0 | 0.799 / 0.687 | 125.3 | 104.3 | 0.563 | 0.180 | 13.8 / 11.2 | 0.0287 | 9.5 / 26.1 | 0.009 | 154.4 / 70.3 / 0.297 | 128 (0.267) |
| 4 | LongCat | 1.000 / 0 | 0.793 / 0.729 | 116.8 | 110.2 | 0.616 | 0.136 | 23.4 / 11.7 | 0.0176 | 11.9 / 29.0 | 0.010 | 153.7 / 70.1 / 0.294 | 132 (0.275) |
| 5 | S2V | 0.889 / +40 | 0.818 / 0.605 | 127.3 | 108.0 | 0.576 | 0.188 | 15.0 / 13.0 | 0.0236 | 8.3 / 26.1 | 0.006 | 153.2 / 71.1 / 0.300 | 122 (0.254) |
| 6 | LongCat (E15) | 0.957 / 0 | 0.850 / 0.796 | 116.3 | 115.2 | 0.641 | 0.167 | 12.0 / 11.0 | 0.0258 | 5.7 / 20.9 | 0.008 | 152.1 / 70.8 / 0.298 | 126 (0.263) |
| whole master | — | 0.903 / 0 | 0.814 / 0.566 | 124.0 | 111.8 | 0.610 | 0.164 | 20.3 / 12.0 (across shots) | 0.0258 | 9.3 / 27.4 | 0.011 | 153.1 / 71.0 / 0.299 | 127 (0.265) |

The delivered 1080 clips scored as is (`t7-shot{0..5}-at1080.json`): SyncNet 0.500, 0.842, 0.905,
1.000, 0.778, 0.783 (all 0 ms); identity 0.770/0.527, 0.848/0.767, 0.819/0.663, 0.837/0.773,
0.830/0.653, 0.876/0.809; face sharpness 26.5–32.7; frame sharpness 81.9–92.9; noise 0.405–0.466;
face height 276–296 px. These are the same scale effect Task 6 measured: the 480 copy of the same
picture scores higher on SyncNet and face sharpness. Shot 1 is the one case where the 1080 SyncNet
falls under the 0.60 floor. Its 480 score is 0.80 (8 of 10 windows).

## 5. Identity across the cuts

`data/models/presenter-t6/cut_identity.py` (Task 6's E18/E20 method) on the delivered 1080 clips:

| Cut | At | From → to | Across the cut | Last face of A vs portrait | First face of B vs portrait | Scene score |
|---|---|---|---|---|---|---|
| 1 → 2 | 2.700 s | S2V → LongCat | **0.922** | 0.897 | 0.947 | 0.016 |
| 2 → 3 | 6.900 s | LongCat → S2V | **0.582** | 0.840 | 0.661 | 0.213 |
| 3 → 4 | 11.500 s | S2V → LongCat | **0.821** | 0.792 | 0.935 | 0.039 |
| 4 → 5 | 13.667 s | LongCat → S2V | **0.534** | 0.842 | 0.648 | 0.230 |
| 5 → 6 | 16.300 s | S2V → LongCat | **0.946** | 0.921 | 0.926 | 0.016 |

The pattern is the one E20 found, now on two more cuts. LongCat starts on the portrait (first face
0.93–0.95). **S2V's first frames are its least portrait-like** (0.648–0.661), so every
LongCat → S2V cut falls under 0.70 (0.534 and 0.582; E20 was 0.672), and every S2V → LongCat cut is
at 0.82–0.95. The scene scores mirror it: the cuts where identity holds are the ones a viewer
barely sees, because the framing is identical. The cuts with a visible change are the ones where
the face visibly changes.

## 6. Side-by-side comparison

- **Comparison video:** `data/reference/compare-final.mp4`. 1920x540, 30 fps, 22.967 s; the reference
  reel (cropped from the screen recording, pillarboxed) on the left, the final on the right, each
  960x540, with the final's audio. The final's last frame is held for the reference's extra 1.83 s.
- **Contact sheet:** `data/reference/compare-final-contact.png`, the middle frame of each of the
  reference's 7 shots above each of the final's 6.
- **Master:** `data/reference/final/master.mp4`. Built by `data/reference/final/compare.py`.

What the frames show (the agent's reading; the rubric is the operator's) **[MEDIUM]**: the
reference changes subject, angle, distance and setting at every cut (driver, passenger, through the
window, walking wide, leaning in, the woman behind glass, a group wide). The final is one waist-up
shot of one presenter in one bright room, repeated six times. The `close` route does not frame any
closer, because both models render the portrait's own framing. The presenter's hands and lips move
convincingly and the face stays hers, but the light is flat and high-key against the reel's
low-key daylight. The background is in focus against the reel's shallow depth of field. The wall
map's lettering is garbled (the portrait's own map, 06-PIPELINE §6).

## 7. The one grade experiment (E23)

The luma miss has an existing, cheap fix inside the studio: the V-4 edit grade, a `.cube` LUT that
`concat_with_transitions(lut=)` applies to every shot (`channels/<slug>/grade.cube` in production).
One LUT was fitted to the master's own frames (`data/reference/final/grade_fit.py`). It is one
linear luma map and a chroma scale: Y′ = 0.70·Y − 12.7 (8-bit), Cb/Cr × 0.58, fitted for the
scorer's luma 95, contrast 48, saturation 0.25. 10% of channel values clip at zero (hair, sweater).
The same clips were then cut with it (`master_graded.mp4`) and scored exactly as the master was.

| Metric (floor) | Ungraded master | Graded (E23) | Effect |
|---|---|---|---|
| Luma / contrast / saturation (50–120 / 35–70; ±20% of 83 / 46 / 0.24) | 153.1 / 71.0 / 0.299 | **93.6 / 47.9 / 0.258** | all inside floor and target |
| Identity mean / min, whole (0.70 / 0.50) | 0.814 / 0.566 | 0.752 / 0.543 | down |
| Identity mean per shot | 0.754 · 0.826 · 0.799 · 0.793 · 0.818 · 0.850 | **0.691** · 0.774 · 0.740 · 0.724 · 0.745 · 0.784 | **shot 1 under the 0.70 Critical floor** |
| SyncNet per shot (0.60) | 0.800 · 0.947 · 1.000 · 1.000 · 0.889 · 0.957 | 0.700 · 0.895 · 0.952 · 1.000 · 0.889 · 0.913 | down, still ≥ 0.60 |
| Face sharpness (80) | 114–142 | **51–64** | under the High floor (Laplacian variance scales with contrast²) |
| Noise / flicker | 0.610 / 0.164 | 0.461 / 0.114 | better (darker, flatter) |
| Body p95, yaw, mouth | 27.4, 20.3°, 0.026 | 25.5, 20.3°, 0.027 | about the same |

**Not adopted.** It fixes its own metric but takes shot 1's identity under the 0.70 Critical floor
and face sharpness under its floor. By eye it reads as an under-exposed copy of the same flat
light, not as the reel's motivated low-key light. Lowering exposure after the fact cannot add
directional light or depth of field. The master stays ungraded. The graded master and LUT are kept
in `data/reference/final/` for the operator.

## 8. How close it is, honestly

**Where it meets the reference's bar.** Lip-sync, numerically: every shot clears the floor after
the cut, and four clear the 0.90 target, while the reel can only be judged by eye. Identity on
every shot. Mouth activity. Hand gestures on five of six shots (body p95 26–39 against the reel's
27–95), which was LongCat's open gap in Task 6 and is now closed on the two new LongCat shots.
Temporal stability (flicker 0.14–0.20 against the reel's 0.35–0.70). Picture sharpness and noise
(the reel's own are capture-degraded). Format, length and shot cadence in seconds.

**Where it falls short, largest first.**
1. **It is one shot repeated.** Same framing, same room, same light, no camera move. The reel's
   look comes from coverage: a new angle and distance at every cut, a moving camera, two people and
   a story in a place. The pipeline renders only the still it is given, and all six shots got the
   same still (the task's rule: only the canonical portrait). That is an input and edit limit, not
   a model limit. It accounts for the cadence, camera and reference-similarity misses and for the
   three invisible cuts.
2. **The look.** High-key (luma 153 against 83), flat front light, everything in focus. A
   post-grade fixes the numbers and breaks identity and sharpness (E23). It needs a low-key still
   that keeps identity, which Task 6 could not draw (wider stills, identity 0.60–0.62).
3. **Head and face acting.** Yaw reaches the floor only on the two new LongCat shots (22–23°).
   S2V stays at 13–15° and E15 at 12°, against the reel's 39–79°. The rubric E score will decide how
   much the reel's anger and contempt are missed. The script itself is neutral narration.
4. **Identity at LongCat → S2V cuts** (0.534, 0.582): S2V's opening frames drift from the
   portrait for about half a second.
5. **Face size** at 1080: 276–296 px against ≥ 300 (reel ≈ 430). A medium framing of the portrait
   cannot get there, and the `close` route does not change the framing.
6. **Cost**: S2V at 723 s per output second is over the 600 budget. LongCat at 457–508 is under it.

## 9. Open gaps (added to 06-PIPELINE §11's list)

| Gap | Measured now | Floor → target | Next step |
|---|---|---|---|
| Angle change per cut / coverage | identical framing on every shot; cut scene scores 0.016–0.230 (reel 0.33–0.48) | a new angle at each cut | a still per shot (the storyboard's `still_key` already allows it): wider and closer versions of the portrait that hold identity, or a crop step for `close` (a `presenter-v2` post-chain change; framing to face/short side ≈ 0.40 also lifts face px) |
| Camera move on presenter shots | 0.006–0.030 px/s | ≥ 2 → 3–17 | apply the shot's `camera` (Ken Burns drift) to the finished presenter clip in the post chain; needs a `presenter-v2` and a measurement that it does not hurt SyncNet or identity |
| LongCat → S2V cut identity | 0.534, 0.582 | 0.70 | S2V's opening frames drift (first face 0.65–0.66 here; in E20 0.68 at frame 0, 0.84 at frame 30, 0.90 at frame 60): render S2V with ~0.5 s of lead-in and drop it, or prefer S2V → LongCat order in the edit; both untested |
| Grade | luma 153; a post-grade breaks identity (E23) | 50–120 | a low-key still that holds identity |
| Head yaw on S2V | 12.8–15.0° | 20 → 35 | none measured; route more shots to LongCat |
| S2V cost | 723 s/s | ≤ 600 | route more framings to LongCat |
| Blinks over 21 s | 8.5 /min | 10–40 | none; read on longer masters |

## 10. Reproduce

```bash
# shots (one new render per invocation, earlier shots cached), under the guard, with the watchdog
bash data/reference/final/gpu_watch.sh data/reference/final &   # stop: touch data/reference/final/STOP_WATCH
bash data/reference/final/render_all.sh                          # shots.txt, keys.txt; drives scripts/presenter_validate.py
.venv/bin/python -B data/reference/final/assemble.py             # picture.mp4, mix.wav, master.mp4
bash data/reference/final/score_all.sh                           # t7-shot*-at1080, t7-master-shot*, t7-master, cuts
.venv/bin/python -B data/reference/final/compare.py              # compare-final.mp4, compare-final-contact.png
.venv/bin/python -B data/reference/final/tables.py               # the tables above
# E23
data/models/musetalk/.venv/bin/python -I data/reference/final/grade_fit.py data/reference/final/picture.mp4 data/reference/final/t7-lowkey.cube
.venv/bin/python -B data/reference/final/assemble_graded.py && bash data/reference/final/score_graded.sh
```

All Task 7 artefacts are under the gitignored `data/reference/` and `data/cache/presenter/`. No
pipeline code or config was changed in Task 7, so every number above was made by the code that is
committed with it.

Fast suite before the commit (`.venv/bin/python -m pytest -m "not slow" -q -p no:cacheprovider`,
nothing rendering): **362 passed, 2 skipped, 5 deselected, 0 failed** in 297 s, the same counts as
Task 6.

## 11. Needs the operator

1. **Watch** `data/reference/compare-final.mp4` (and `master.mp4` at full size) muted and with
   sound, and score L R E G I T S (01-REFERENCE §8). Every Critical rubric row is open, so
   no criterion can be called passed in full (01-REFERENCE §11: a clip passes only when both its
   automatic floor and its rubric floor hold).
2. **Coverage**: decide how presenter shots get different framings. Options: per-shot stills
   (a wider and a closer approved portrait: new versions, new attestation) or a `presenter-v2`
   with a crop for `close` and a camera drift. Both re-render every clip.
3. **Look**: the grade cannot be fixed after the fact (E23). A low-key portrait version that keeps
   identity is the open input.
4. Carried over from 06-PIPELINE §14: verify the 7 presenter licence rows (`verified_on: null`),
   decide whether to enable `presenter_render` on a channel (`channels/autotest/channel.yaml`
   untouched), and the hardware check. This run peaked at 72 °C, with no alerts.
