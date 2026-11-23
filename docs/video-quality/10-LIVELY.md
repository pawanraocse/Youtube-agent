# 10: A livelier presenter

Task 9 of the video-quality project. The operator watched the Task 7 master and said the presenter
"just stood and talked": little body movement and expression, a locked-off camera and the same framing
in every shot. This document covers what was tried, in the roadmap's order (B prompt, A camera in
post, E a smile still, C a phone-clip pose, D the S2V lead-in), the measurements, and what was decided.
Every number comes from `scripts/video_quality_score.py` on the pipeline's 480 copy (a clip's
`score.json` under `data/cache/presenter/work/<key>/`, or a JSON under `data/reference/scores/` and
`data/reference/lively/scores/`), a guard log, ffprobe or ffmpeg's scene score, all on 2026-11-23.
Experiments are E31–E35 in `EXPERIMENT-LOG.md`. Each metric is judged on its own; there is no
aggregate. **[HIGH]** unless marked otherwise.

**Verdict: LIVELIER, NOT ADOPTED.** Timed acting direction in LongCat's prompt plus a camera move in
post make her move: on the six-shot master head yaw clears 20° on every shot for the first time (v1: two
of six), gestures clear 25 on five of six (v1.1: three; v1: five), the camera is never locked off (7.4–11.4 px/s,
v1 0.01–0.03), blinks reach 34 per minute, and the mouth holds on five of six. But four floors still
fail somewhere: **gestures on shot 5** (16.2, the short medium shot), **the mouth on shot 1** (p10 4.91),
**face sharpness on shot 4** at the 1.15 close-up (74.3; 86.8 at 1.08), and **cut variety** (four of five
cuts under the reference's scene score, because 832x480 frames cannot be cropped into a new shot size
without failing sharpness). By the task's rule nothing is adopted: **presenter-v1 stays the pipeline**.
`renderers/presenter-v2.yaml` (route, prompt, camera) and its tests are left uncommitted for the
operator. The tested camera code, the face locator and the per-shot prompt option are committed;
none of it is active without a config that names it.

**Follow-up (§10, E36–E40): presenter-v2.1, also not adopted.** Three framing sizes and a re-directed shot 5
fixed two of the four misses (shot 4's face sharpness 74.3 → 87.6; shot 5's gestures 16.2 → 35.0, so all six
shots now gesture) and lifted the cuts (minimum scene score 0.118 → 0.247). Shot 1's mouth p10 (4.54) and
pitch (9.3°), shot 5's yaw (15.9°) and three of five cuts (under 0.33) still miss.

**Update (Task 9.5, 11-STILLS-SEEDS-RESTORE.md):** the operator adopted presenter-v2.1 as the baseline despite its misses (commit d6d9112), and a second seed for shot 1 (E42, take 1) clears its mouth and pitch.

**Hardware flag.** The last render (shot 6) drew up to **91.6 W** (the guard's 5 s log; the watchdog's 10 s
log peaked at 94.2 W), though the brief gives the cap as 59 W (`nvidia-smi` showed 50 W at the start of this task, and reports the limit itself as `[N/A]`) and every other render this task peaked at
50–52 W. The temperature stayed ≤ 76 °C and no alert fired. Nothing was changed (§7).

**The v1.1 trade-off is half resolved.** Acting direction fixes the gestures on the 2.7 s medium shot
(shot 1: 13.1 → 35.6) but not the 2.6 s one (shot 5: 14.1 → 16.2, its hand moves low, below the frame),
and shot 1's mouth p10 falls 0.09–0.43 under its floor (4.91 with the camera, 4.57 without).

---

## 1. Method

- **Baselines.** Task 7's master (presenter-v1: S2V medium, LongCat close) and Task 8's v1.1 master
  (all LongCat), both re-scored with the current scorer (`t8-before-*`, `t8-after-*`).
- **Cheap first.** Prompt variants were compared on single shots of the master, rendered by the
  studio's own `Presenter` with only the prompt (and for the route test, the route) changed. Same still,
  line, seed, post chain, guard and scoring, so a difference is the prompt plus seed-path noise (n = 1
  per variant; nothing here is averaged over seeds). The camera was tested on finished frames with no
  new render, and its settings were swept on the CPU with a proxy of four scorer formulas
  (`data/reference/lively/proxy.py`, within ±3 of the scorer's face sharpness on five known clips) while
  the GPU rendered.
- **One heavy GPU job at a time**, every one under `scripts/run_capped.sh` (17G cap, kill at
  MemAvailable < 2,500 MiB, 300 s cooldown) with the temperature watchdog
  (`data/reference/final/gpu_watch.sh`, log `data/reference/lively/gpu-watch.csv`). Each driver refuses to
  start a render when the GPU shows utilisation or memory with nothing of ours running.
- **Raw renders reused** when the graph is identical: E33's shots 1 and 4 went into the v2 master after
  `final-v3/reuse.py` checked that presenter-v2 submits the same LongCat graph (bar the output prefix).

## 2. (B) Acting direction in the prompt (E31, E33)

Both presenter prompts said "Static camera" and listed "natural head movement, blinking, changing
facial expressions and hand gestures". LongCat runs at cfg 1.0, so its negative prompt does nothing and
only the positive prompt can steer it. The rewrite follows `09-LANDSCAPE.md` §6 item 4 (the Kling prompt
skill's grammar): a **sequence of events with end points**, timed in seconds from EP01's word alignment
(`alignment.json`), the stressed word getting the gesture; a **CHARACTER ACTING** line (gaze, breath,
irregular blinks, shoulders moving with the words); a positive constraint ("Exactly one woman
throughout"); "Steady framing" so the generation camera stays locked (camera life is added in post).

Shot 1's direction (p2):

> The host alone in a quiet room in front of a bare wall, speaking to the camera. Sequence of events:
> from 0 to 1 second she turns her head a little to her left and lifts her chin, then turns back to the
> lens; from 1 to 2 seconds, on the stressed word, she raises her right hand to chest height with the
> palm open toward the camera, and her eyebrows lift; from 2 to 2.7 seconds she gives a short nod and
> lowers the hand, settling back. Character acting: she articulates every word clearly, and whenever her
> mouth opens her upper and lower teeth and her tongue are clearly visible; she keeps eye contact with the
> lens with one quick glance aside, takes a visible breath before speaking, blinks irregularly, and her
> shoulders and torso move with the words. Exactly one woman throughout. Steady framing, photographic,
> 35mm lens, soft window light.

All six are in `data/reference/final-v3/prompts.json` (the shot part) and `renderers/presenter-v2.yaml`
(the template).

| Metric (480 copy, no camera) | Floor | Shot 1 LongCat: v1.1 → p1 → **p2** | Shot 4 LongCat close: v1 → p1 → **p2** | Shot 1 S2V: v1 → p1 |
|---|---|---|---|---|
| Body p95 / mean (px/s) | 25 / 8 | 13.1 / 5.5 → 38.8 / 13.8 → **35.7 / 13.6** | 28.8 / 11.9 → 28.6 / 12.5 → **26.3 / 11.2** | 38.6 / 11.3 → 40.1 / 14.9 |
| Head yaw / pitch (°) | 20 / 10 | 13.3 / 10.5 → 28.1 / 9.5 → **25.3 / 8.5** | 25.8 / 12.5 → 24.7 / 24.9 → **28.2 / 22.2** | 12.8 / 10.7 → **28.7** / 11.6 |
| mouth_detail mean / p10 (rel) | 6.5 / 5.0 | 6.92 / 5.73 (2.08) → 5.54 / 3.97 (1.48) → **6.82 / 4.83** (1.77) | 8.39 / 6.22 (2.47) → 6.67 / 5.64 → **7.25 / 6.45** (2.35) | 5.90 / 4.51 → 4.59 / 3.69 |
| SyncNet / offset | 0.60 / 80 ms | 1.000 / 0 throughout | 1.000 → 0.833 → **1.000** / 0 | 0.800 → 0.900 / 0 |
| Identity mean / min | 0.70 / 0.50 | 0.859 / 0.805 → 0.821 / 0.750 → **0.808 / 0.713** | 0.796 / 0.728 → 0.796 / 0.688 → **0.754 / 0.646** | 0.754 / 0.572 → 0.797 / 0.561 |
| Mouth activity | 0.015 | 0.0232 → 0.0236 → 0.0264 | 0.0190 → 0.0165 → **0.0149** | 0.0266 → 0.0300 |
| Face sharpness | 80 | 118.3 → 111.3 → 108.7 | 115.2 → 106.6 → 103.6 | 142.3 → 122.8 |
| Flicker / noise | 0.6 / 1.0 | 0.170 / 0.635 → 0.160 / 0.634 → 0.158 / 0.632 | 0.132 / 0.608 → 0.151 / 0.667 → 0.142 / 0.607 | 0.203 / 0.591 → 0.235 / 0.603 |
| Blinks (/min, short clip) | ≥ 1 in 5 s | 22 → 66 → 22 | 28 → 28 → 28 | 44 → 0 |
| On-screen lettering | none | none / none / none | none / **caption box** / none | none / none |

What it showed:

1. **Timed direction moves LongCat.** On the v1.1 medium shot that failed gestures (13.1), it lifts
   body p95 to 35.7–38.8 and yaw to 25–28°, with open-palm gestures and a head turn visible
   (`data/reference/lively/e31-shot0-strip.png`, `e33-shot0-strip.png`). On the close shot it adds nods
   (pitch 12.5 → 22–25°).
2. **It costs some mouth.** With more head and body movement the open-mouth frames are fewer and
   softer: p1 took shot 1 under the mouth floor (5.54). p2 (no mouth-closing actions, an articulation
   line) brought it back to 6.82 mean, with p10 at 4.83, 0.17 under its floor.
3. **Never quote dialogue in a LongCat prompt.** p1 quoted the stressed words; on shot 4 the model drew
   a caption box with garbled letters across the lower frame from 0.5 s on
   (`e31-shot3-strip.png`). The negative's "subtitles" cannot stop it at cfg 1.0. p2 says "on the
   stressed word" and times it in seconds; no lettering appeared.
4. **S2V stays out.** Its yaw passes for the first time (28.7°), but its mouth falls further (4.59;
   Task 8 had already shown S2V's mouths are empty), and its gesture reads as a raised, waving hand
   (`e31-s2v-shot0-strip.png`). So (D), the S2V lead-in trim, has nothing to fix: no S2V shot is left
   in the route that was taken forward.

## 3. (A) Camera move and reframing in post (E32)

`studio/render/presenter_post.py` gains `camera_plan` and `camera_filter`, used in place of the plain
upscale when the config has `post.camera`:

- **Framing by the storyboard's framing**, around the face: `scripts/face_box.py` (YuNet on the CPU, in
  the scorer's venv) finds the face in the raw clip's first frame; the window is centred across the face
  with the face centre 40% of the way down it.
- **A slow move**: a push (zoom rising by `push` over the shot), a sideways drift (`drift_px_s` master
  pixels per second, direction from the seed, so consecutive shots differ) and a small two-axis sway.
  The window is placed so the whole move fits inside the frame at the starting zoom; the move never stops
  against an edge.
- **No judder**: the frame is filled at 2x with lanczos and `zoompan` crops whole pixels of that, so a
  step is half an output pixel (the Ken Burns stills' rule, `providers/kenburns.py`).

The first variant (a1: close 1.40, medium 1.08, 12 px/s) on the v1.1 master's own frames:

| Metric (480 copy) | Floor / reference | v1.1 frames, no camera | a1 |
|---|---|---|---|
| Cut scene score (5 cuts) | reference 0.33–0.48 | 0.043 / 0.055 / 0.027 / 0.048 / 0.030 | **0.492 / 0.464 / 0.434 / 0.477 / 0.511** |
| Face px at 1080, close shots | 300 → 400 | 281 | 400–413 |
| Face sharpness, close / medium | 80 | 114–117 / 102–118 | **55–57** / 93–103 |
| Body p95, close shots | 25 | 32.2 / 28.8 / 21.0 | 13.7 / 17.4 / 12.3 (hands leave the window) |
| Camera (px/s) | 2 → 3–17 | 0.01 | 1.62–6.09 (three of six under 2) |
| mouth_detail | 6.5 / 5.0 | 6.40–8.68 | 7.29–11.18 (a larger face in the 480 copy) |
| Flicker | 0.6 | 0.13–0.17 | 0.31–0.44 |
| Identity across the cuts | 0.70 | 0.85–0.89 | 0.80–0.91 |

The cuts become real framing changes, at the reference's scene scores, but **the close-ups fail face
sharpness**: the native frames are 832x480, and a 1.4x crop leaves the face too soft at the scorer's
scale. The CPU sweep found face sharpness falling with zoom (1.15 → 88–93, 1.22 → 80–82, 1.25 → 75,
1.40 → 57–63; zoompan and a lanczos crop within 3 of each other). The tightest close-up with margin is
1.15, and at 1.15 against a 1.06 medium the cuts read 0.12–0.34: a partial framing change, not the
reel's new angle. That trade is the resolution's, not the code's.

Two measurement effects showed up and are reported with every camera number:

- **The scorer's camera metric reads a textureless wall as still.** It takes the median of the optical
  flow over the frame, and much of this frame is a flat beige wall. The same move (13–19 px/s by phase
  correlation on the map) read 7.86 at zoom 1.05 and 1.07 at 1.08. At 20 px/s (a2) it read 9.0–11.7 on all
  six shots, inside the reference's 3–17.
- **The camera inflates `body_motion`**, which is the flow left after subtracting that median: where the
  median is the move, the still wall reads as motion. So gestures are judged on the same frames without
  the camera (`final-v3/nocam.py`). Head yaw and pitch also shift with the crop, because the scorer's
  pose solver assumes the full frame's focal length.

Taken forward: **a2** (close 1.15 → 1.165, medium 1.06 → 1.07, drift 20 px/s, sway 3 px at
0.23 / 0.31 Hz), in `renderers/presenter-v2.yaml`.

## 4. The six-shot master under presenter-v2 (E34)

`renderers/presenter-v2.yaml` = v1.1's route + the p2 prompt template + the a2 camera, `seed_salt` kept at
v1's. The same six shots, lines, still and seeds as Tasks 7 and 8, through the studio path
(`presenter_validate.py --config presenter-v2 --prompts final-v3/prompts.json`). Shots 1 and 4 reused
E33's raw frames (identical graph); four shots were rendered: 1,453–1,600 s for the two-segment shots,
842 s for the one-segment shot. VRAM ≤ 6,864 MiB, host RAM ≤ 3,950 MiB, GPU ≤ 76 °C, no watchdog alert.

**Per shot and whole master** (480 copy). "v2" is the delivered clip; "v2 no camera" is the same frames
finished with v1's plain upscale (the camera inflates body motion and shifts the pose solver, §3);
"v2, close 1.08" is the close shots re-finished at a sharper zoom (no render). Floors: SyncNet 0.60 /
80 ms, identity 0.70 / 0.50, mouth 6.5 / 5.0, face sharpness 80, body p95 25, yaw 20 / pitch 10, mouth
activity 0.015, flicker 0.6, noise 1.0, camera 2, face px 300.

| Shot | Version | SyncNet / ms | Identity mean / min | Mouth mean / p10 | Face sharp. | Body p95 / mean | Yaw / pitch ° | Mouth act. | Flicker | Noise | Camera px/s | Face px @1080 | Blinks /min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | v1 | 0.800 / 0 | 0.754 / 0.572 | 5.90 / 4.51 | 142.3 | 38.6 / 11.3 | 12.8 / 10.7 | 0.0266 | 0.203 | 0.591 | 0.03 | 293 | 44.1 |
| 1 | v1.1 | 1.000 / 0 | 0.859 / 0.805 | 6.92 / 5.73 | 118.3 | 13.1 / 5.5 | 13.3 / 10.5 | 0.0232 | 0.170 | 0.635 | 0.01 | 284 | 22.1 |
| 1 | **v2** | 1.000 / 0 | 0.808 / 0.731 | 5.57 / 4.91 | 101.4 | 45.8 / 19.6 | 23.2 / 10.0 | 0.0197 | 0.368 | 0.584 | 8.99 | 301 | 44.1 |
| 1 | v2 no camera | 1.000 / 0 | 0.814 / 0.709 | 6.56 / 4.57 | 109.5 | 35.6 / 13.6 | 25.4 / 9.7 | 0.0266 | 0.153 | 0.632 | 0.01 | 284 | 22.1 |
| 2 | v1 | 0.947 / 0 | 0.826 / 0.724 | 6.58 / 5.01 | 114.5 | 32.2 / 9.5 | 22.1 / 9.6 | 0.0231 | 0.146 | 0.615 | 0.01 | 293 | 57.1 |
| 2 | v1.1 | 0.947 / 0 | 0.826 / 0.717 | 6.40 / 4.58 | 114.1 | 32.2 / 9.5 | 22.8 / 10.5 | 0.0230 | 0.150 | 0.611 | 0.01 | 293 | 28.6 |
| 2 | **v2** | 0.947 / 0 | 0.848 / 0.795 | 7.52 / 5.58 | 89.9 | 52.9 / 15.8 | 18.8 / 10.5 | 0.0235 | 0.412 | 0.556 | 8.35 | 333 | 42.9 |
| 2 | v2 no camera | 0.947 / 0 | 0.835 / 0.756 | 6.29 / 5.16 | 113.8 | 49.9 / 13.5 | 21.2 / 10.7 | 0.0227 | 0.142 | 0.611 | 0.02 | 293 | 14.3 |
| 2 | v2, close 1.08 | 1.000 / 0 | 0.836 / 0.753 | 7.09 / 6.04 | 100.5 | 54.1 / 17.2 | 17.7 / 8.1 | 0.0228 | 0.386 | 0.556 | 8.91 | 310 | 28.6 |
| 3 | v1 | 1.000 / 0 | 0.799 / 0.687 | 5.62 / 4.83 | 125.3 | 26.1 / 9.5 | 13.8 / 11.2 | 0.0287 | 0.180 | 0.563 | 0.01 | 288 | 0.0 |
| 3 | v1.1 | 1.000 / 0 | 0.838 / 0.722 | 8.68 / 6.69 | 115.3 | 50.6 / 13.9 | 26.1 / 9.9 | 0.0295 | 0.145 | 0.615 | 0.01 | 293 | 26.1 |
| 3 | **v2** | 1.000 / 0 | 0.830 / 0.671 | 8.49 / 6.28 | 100.3 | 79.4 / 28.4 | 28.4 / 15.2 | 0.0298 | 0.365 | 0.588 | 9.46 | 315 | 52.2 |
| 3 | v2 no camera | 0.952 / 0 | 0.826 / 0.657 | 8.21 / 5.51 | 112.9 | 66.0 / 22.3 | 29.7 / 14.6 | 0.0263 | 0.150 | 0.638 | 0.01 | 301 | 26.1 |
| 4 | v1 | 1.000 / 0 | 0.793 / 0.729 | 8.46 / 6.52 | 116.8 | 29.0 / 11.9 | 23.4 / 11.7 | 0.0176 | 0.136 | 0.616 | 0.01 | 297 | 0.0 |
| 4 | v1.1 | 1.000 / 0 | 0.796 / 0.728 | 8.39 / 6.22 | 115.2 | 28.8 / 11.9 | 25.8 / 12.5 | 0.0190 | 0.132 | 0.608 | 0.01 | 293 | 27.8 |
| 4 | **v2** | 1.000 / 0 | 0.763 / 0.598 | 7.86 / 7.74 | 74.3 | 33.8 / 15.5 | 50.7 / 24.1 | 0.0180 | 0.418 | 0.534 | 11.37 | 347 | 0.0 |
| 4 | v2 no camera | 1.000 / 0 | 0.755 / 0.643 | 7.68 / 6.96 | 107.0 | 26.2 / 11.2 | 22.9 / 21.9 | 0.0158 | 0.138 | 0.617 | 0.00 | 293 | 27.8 |
| 4 | v2, close 1.08 | 1.000 / 0 | 0.757 / 0.670 | 8.44 / 7.24 | 86.8 | 34.3 / 16.3 | 25.9 / 21.1 | 0.0210 | 0.423 | 0.552 | 9.43 | 324 | 55.6 |
| 5 | v1 | 0.889 / 40 | 0.818 / 0.605 | 5.54 / 4.61 | 127.3 | 26.1 / 8.3 | 14.9 / 13.0 | 0.0236 | 0.188 | 0.576 | 0.01 | 274 | 0.0 |
| 5 | v1.1 | 0.889 / 0 | 0.826 / 0.768 | 7.29 / 6.29 | 102.4 | 14.1 / 5.9 | 15.3 / 12.7 | 0.0270 | 0.145 | 0.607 | 0.00 | 274 | 22.7 |
| 5 | **v2** | 0.889 / 0 | 0.819 / 0.742 | 7.73 / 6.51 | 97.8 | 18.6 / 11.0 | 19.0 / 12.2 | 0.0317 | 0.420 | 0.553 | 7.41 | 293 | 45.5 |
| 5 | v2 no camera | 0.889 / 0 | 0.817 / 0.749 | 6.92 / 6.10 | 99.9 | 16.2 / 7.5 | 20.1 / 13.5 | 0.0306 | 0.142 | 0.605 | 0.00 | 274 | 45.5 |
| 6 | v1 | 0.957 / 0 | 0.850 / 0.796 | 7.66 / 5.78 | 116.3 | 20.9 / 5.7 | 12.0 / 11.0 | 0.0258 | 0.167 | 0.641 | 0.01 | 284 | 0.0 |
| 6 | v1.1 | 0.957 / 0 | 0.848 / 0.796 | 7.88 / 5.99 | 116.9 | 21.0 / 5.7 | 12.8 / 11.9 | 0.0243 | 0.168 | 0.643 | 0.01 | 284 | 12.4 |
| 6 | **v2** | 0.913 / -40 | 0.839 / 0.750 | 9.34 / 7.15 | 89.0 | 56.0 / 19.1 | 25.6 / 24.1 | 0.0229 | 0.459 | 0.569 | 9.14 | 328 | 24.8 |
| 6 | v2 no camera | 1.000 / 0 | 0.835 / 0.728 | 8.21 / 6.69 | 113.3 | 37.0 / 13.8 | 26.7 / 13.6 | 0.0245 | 0.191 | 0.622 | 0.06 | 284 | 12.4 |
| 6 | v2, close 1.08 | 1.000 / -40 | 0.825 / 0.740 | 8.01 / 6.96 | 99.7 | 50.6 / 19.1 | 24.7 / 13.8 | 0.0227 | 0.432 | 0.570 | 8.86 | 310 | 12.4 |
| whole | v1 | 0.903 / 0 | 0.814 / 0.566 | 6.52 / 4.75 | 124.0 | 27.4 / 9.3 | 20.3 / 12.0 | 0.0258 | 0.164 | 0.610 | 0.01 | 286 | 8.5 |
| whole | v1.1 | 0.903 / 0 | 0.837 / 0.720 | 7.64 / 5.77 | 116.5 | 28.7 / 9.2 | 21.6 / 11.6 | 0.0264 | 0.154 | 0.628 | 0.01 | 284 | 22.7 |
| whole | **v2** | 0.887 / 0 | 0.822 / 0.601 | 8.20 / 5.79 | 94.2 | 56.9 / 22.1 | 31.2 / 20.3 | 0.0261 | 0.404 | 0.571 | 9.22 | 324 | 34.1 |

**Cuts** (`final-v3/logs/`):

| Cut | At | Scene score v1 → v1.1 → **v2** (reference 0.33–0.48) | Identity across, v1 → v1.1 → **v2** (0.70) |
|---|---|---|---|
| 1 → 2 | 2.700 s | 0.016 → 0.043 → **0.247** | 0.922 → 0.888 → **0.823** |
| 2 → 3 | 6.900 s | 0.213 → 0.055 → **0.253** | 0.582 → 0.851 → **0.844** |
| 3 → 4 | 11.500 s | 0.039 → 0.027 → **0.118** | 0.821 → 0.846 → **0.832** |
| 4 → 5 | 13.667 s | 0.230 → 0.048 → **0.226** | 0.534 → 0.847 → **0.792** |
| 5 → 6 | 16.300 s | 0.016 → 0.030 → **0.341** | 0.946 → 0.893 → **0.856** |

**Per metric, v1 → v2** (each judged on its own; gestures and head angles on the no-camera frames):

| Criterion | Floor | v1 (Task 7) | v2 | Verdict |
|---|---|---|---|---|
| Head yaw | ≥ 20° every shot | 2 / 6 (12.0–23.4) | **6 / 6** (20.1–29.7); delivered 4 / 6 (18.8, 19.0 under, from the crop) | **PASS** without the camera |
| Head pitch | ≥ 10° | 5 / 6 | 5 / 6 (shot 1 9.7; 10.0 delivered) | MISS on shot 1 |
| Gestures (body p95) | ≥ 25 every shot | 5 / 6 | **5 / 6**; shot 5 16.2 | **MISS** on shot 5 |
| Camera movement | ≥ 2 px/s | 0.006–0.03 | **7.41–11.37** | **PASS** |
| Cut variety | a new framing at each cut | 3 of 5 jump cuts (0.016–0.039) | 0.118–0.341; one at the reference, four under | **MISS** (partial) |
| Identity across cuts | ≥ 0.70 | 0.534 / 0.582 on two cuts | **0.792–0.856** | **PASS** |
| Lip-sync | ≥ 0.60, ≤ 80 ms | 0.800–1.000, 0–40 ms | 0.889–1.000, 0–40 ms | PASS |
| Identity | 0.70 / 0.50 | 0.754–0.850 / ≥ 0.572 | 0.763–0.848 / ≥ 0.598 | PASS |
| Mouth detail | 6.5 / p10 5.0 | 3 / 6 fail (the S2V shots, 5.5–5.9) | 5 / 6; shot 1 5.57 / 4.91 | **MISS** on shot 1 |
| Face sharpness | ≥ 80 | 114–142 | 89.0–101.4; **shot 4 74.3** (86.8 at zoom 1.08) | **MISS** on shot 4 at 1.15 |
| Face px at 1080 | ≥ 300 | 274–297 (all miss) | 293–347; shot 5 293 | 5 / 6 (was 0 / 6) |
| Flicker | ≤ 0.6 | 0.136–0.203 | 0.365–0.459 | PASS (over the 0.45 target on shot 6) |
| Noise | ≤ 1.0 | 0.563–0.641 | 0.534–0.588 | PASS (all under the 0.6 target now) |
| Mouth activity | ≥ 0.015 | 0.0176–0.0287 | 0.0180–0.0317 | PASS |
| Blinks, whole master | 10–40 /min target | 8.5 | **34.1** | PASS |

By eye (`data/reference/compare-lively.mp4`, `compare-lively-contact.png`) **[MEDIUM]**: in v1 she stands
with her hands low and turns little; in v2 she opens a palm toward the lens on the stressed words, turns
her head and comes back, nods, and the frame drifts. The look is unchanged (high-key, one room, one
still). Shot 4's face reads a little older and less like the portrait in its middle frames (identity min
0.598 delivered, 0.643 without the camera; over the 0.50 floor). Shot 5's gestures happen at waist height,
mostly below the frame edge.


## 5. (E) A smile still, (C) a phone-clip pose, (D) the S2V lead-in

**(E) A "slight smile, mouth slightly open" still (E35): a proposal.** FLUX.2 klein 4B (Apache-2.0,
already installed and in `licenses.yaml`) is a reference-conditioned image model, so it was used rather
than proposing a download. Conditioned on the canonical portrait and told to change only the expression,
in 120 s it made three candidates (`data/reference/lively/smile/`, faces side by side in `faces.png`):

| Candidate | SFace vs the portrait | By eye |
|---|---|---|
| cand-0 | **0.763** | slight smile, edges of the upper teeth |
| cand-1 | **0.769** | open smile, both rows of teeth |
| cand-2 | 0.694 | broad smile (under the 0.70 floor) |

Nothing was replaced or attested and nothing was rendered from them. To test one, it would be LongCat's
start image for the close shots, which is a change of look: a new face sign-off (memory: re-attest) and a
new E-number, for the operator to approve.

**(C) Phone-clip pose: waiting on the operator.** No phone clip has been recorded, so nothing was run.
It stays open (`09-LANDSCAPE.md` §6 item 3: Wan-Animate-2 performance transfer, Apache-2.0, not
installed).

**(D) S2V lead-in trim: not needed.** It was meant to lift identity at LongCat → S2V cuts (Task 7: 0.534
and 0.582). presenter-v2 routes medium shots to LongCat, so there is no S2V shot left, and identity
across every cut of the v2 master is already 0.792–0.856. It would matter again only if a channel routes
medium shots back to S2V.

## 5a. The remaining v2 misses: proposed fixes (not run)

Proposals only; the operator asked for no more renders this task. Render costs come from this task's
own LongCat runs: one segment (≤ 3.72 s) renders in ≈ 820–840 s, two segments in ≈ 1,450–1,600 s; with
the guard's 300 s cooldown, RIFE and scoring that is ≈ 22 min and ≈ 35 min a shot. One render per
proposal gives n = 1, like everything here.

| Miss | Measured | Likely cause | Proposed fix | Cost |
|---|---|---|---|---|
| Shot 5 gestures | body p95 16.2 without the camera (floor 25; v1.1 14.1) | its direction asks for a hand "lowered in a slow downward motion": the gesture happens at waist height, mostly below a waist-up frame (`lively/e34-shot5-strip.png`) | rewrite shot 5's direction so the gesture peaks at chest height ("raises her open right hand to chest height on the stressed word, then lowers it") and re-render that shot only | 1 render, 1 segment: ≈ 22 min |
| Shot 1 mouth p10 and pitch | mouth 5.57 / **4.91** delivered (6.56 / 4.57 without the camera); pitch 9.7° (floor 10) | p10 rests on 20 open-mouth frames, so a few soft frames decide it; the direction has a chin lift but no nod in the first second | add "a small nod as she finishes the first phrase" for pitch, and render two more seeds of the same shot (a seed offset in the experiment driver, not the config), keeping the one that clears both | 2 renders, 1 segment: ≈ 45 min |
| Shot 4 face sharpness | 74.3 at close zoom 1.15 (floor 80) | that clip's raw face is softer (103.6 unzoomed against 115 on v1.1's) and the crop costs ≈ 28% | set `close.zoom: 1.08`: measured on the same frames 86.8, and 100.5 / 99.7 on the other close shots (`t9-a4-shot*.json`). Better: cap each shot's zoom by its own measured sharpness (a code change, no render) | post and scoring only, no render: ≈ 10 min |
| Cut variety | scene scores 0.118–0.341; four of five cuts under the reference's 0.33 | crops of one 832x480 framing cannot change shot size enough without failing face sharpness (§3) | real coverage: one still per framing, a closer and a wider version of the portrait made with FLUX.2 klein from the portrait (E35 kept identity at 0.76–0.77 for an expression edit; E14's wider stills 0.61–0.72), each re-attested, then the master re-rendered on them | stills ≈ 2 min each; a full six-shot re-render ≈ 2 h 50 min (three two-segment and three one-segment shots); plus the operator's face sign-off |

The first three together cost about 1 h 20 min of rendering and would test whether v2 can clear every
floor except cut variety. Cut variety needs the stills and the operator's sign-off.

## 6. Decision

- **Not adopted.** presenter-v2 fails four floors on at least one shot each (gestures shot 5, mouth shot
  1, face sharpness shot 4 at the committed zoom, cut variety). presenter-v1 stays the pipeline;
  `channels/autotest/channel.yaml` is untouched.
- **Left uncommitted for the operator:** `renderers/presenter-v2.yaml` and `tests/test_presenter_v2.py`
  (beside Task 8's uncommitted `presenter-v1.1.yaml` and its test, which were not touched).
- **Committed** (each tested, none active without a config naming it): `post.camera` in
  `studio/render/presenter_post.py` (`camera_plan`, `camera_filter`), `FaceLocator` in
  `studio/providers/presenter.py`, `scripts/face_box.py`, `--prompts` in `scripts/presenter_validate.py`,
  `tests/test_presenter_lively.py`, these documents.
- **Fast suite** (`.venv/bin/python -m pytest -m "not slow" -q -p no:cacheprovider`, nothing rendering):
  **383 passed, 2 skipped, 5 deselected** in 293 s in the working tree before §10; after §10 **384 passed, 2 skipped,
  5 deselected** in 272 s (381 in the committed files): Task 8's 368, the 13 new tests in
  `test_presenter_lively.py` and the 2 uncommitted v2 tests (380 in the commit's files).
- **Lessons** (cause → effect, for the next prompt): quoting the spoken words in a LongCat prompt draws
  a caption; timed acting direction moves LongCat's head and hands far more than "natural head movement";
  mouth-closing actions ("presses her lips", "smiles") cost open-mouth frames; a gesture timed to a
  low hand happens below a waist-up frame; cropping 832x480 past about 1.15–1.2 fails face sharpness.

## 7. Needs the operator

1. **Watch** `data/reference/compare-lively.mp4` (v1 left, v2 right) and `final-v3/master.mp4`. Is the
   livelier v2 worth its four misses? If yes, commit `presenter-v2.yaml` with `tests/test_presenter_v2.py`
   and point a channel at it; a cheaper middle way is v2 with `close.zoom: 1.08` (shot 4 face sharpness
   86.8; costs cut variety, which already misses).
2. **Mouth or hands on short medium shots** (v1.1's question) is now narrower: shot 1 gets both hands
   and most of the mouth; shot 5 still loses its hands. Not tried: a direction for shot 5 that raises the
   hand to chest height (one render), or several seeds per shot with the best kept (n = 1 here).
3. **Cut variety** needs real coverage, not crops: a still per shot (Task 10's per-shot stills, or a
   tighter portrait), or LongCat at a higher native resolution (not measured; RAM and VRAM unknown).
4. **The smile still** (§5 E): pick cand-0 or cand-1 for a test, which means a new face sign-off.
5. **(C) phone clip**: record one if the performance-transfer route (Task 11) is wanted.
6. **Hardware:** the power cap the brief gives as 59 W (50 W shown by `nvidia-smi` at the start of this task) did not hold on the last render: up to 91.6 W
   (guard) and 94.2 W (watchdog) on shot 6, where every earlier render peaked at 50–52 W; temperature
   stayed ≤ 76 °C. `nvidia-smi` reports the limit as `[N/A]`. Nothing was changed. The GPU never stuck
   this task.
7. Carried over: the rubric (L R E G I T S) on this master too, the grade (luma 153), the licence rows.

## 8. Reproduce

All working files are under the gitignored `data/reference/lively/` and `data/reference/final-v3/`; every
GPU step runs under `scripts/run_capped.sh`, with `data/reference/final/gpu_watch.sh` logging to
`data/reference/lively/gpu-watch.csv`.

```bash
bash data/reference/final/gpu_watch.sh data/reference/lively &      # stop: touch data/reference/lively/STOP_WATCH
# E31 / E33: prompt variants on single shots (prompts.json; <shot index>:<renderer>:<variant>)
bash data/reference/lively/run_exp.sh 0:longcat:p1 3:longcat:p1 0:s2v:p1
bash data/reference/lively/run_exp.sh 0:longcat:p2 3:longcat:p2
# E32: the camera on v1.1's frames, the CPU sweep, scoring
.venv/bin/python -B data/reference/lively/camera_exp.py a1 data/reference/final-v2/keys.txt data/reference/lively/a/a1
.venv/bin/python -B data/reference/lively/sweep.py e6d694b915b217f5 close 24 crop 1.15 1.25 1.4
data/models/musetalk/.venv/bin/python data/reference/lively/proxy.py data/reference/lively/a/sweep/*.mp4
bash data/reference/lively/after_b.sh
# E34: the v2 master (reuse.py places E33's identical renders), assembly, scoring, comparison
.venv/bin/python -B data/reference/final-v3/keys.py presenter-v2 data/reference/final/lips
.venv/bin/python -B data/reference/final-v3/reuse.py && bash data/reference/final-v3/render_all.sh
bash data/reference/final-v3/after_master.sh          # assemble, score_all.sh, a4 re-finish, E35 stills
.venv/bin/python -B data/reference/final-v3/compare.py && python3 data/reference/final-v3/tables.py
data/models/musetalk/.venv/bin/python data/reference/lively/smile_identity.py
```

## 9. Pre-Change Declarations

| File | Current behaviour | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `studio/render/presenter_post.py` | step 4 is `post.upscale`, one fixed full-frame framing | `camera_plan`, `camera_filter`; `_tail`, `post_filter`, `finish` take an optional `camera` plan that replaces the upscale | none without `post.camera` (v1, v1.1 unchanged: their tests pass); with it, softer faces on tight crops (measured, §3) | `tests/test_presenter_lively.py` (fit, framing, seed, clip spec, real motion, unchanged chain) | HIGH |
| `studio/providers/presenter.py` | `finish` without a camera | `FaceLocator` (YuNet via `scripts/face_box.py` under the guard); `Presenter` locates the face and plans the camera only when `post.camera` is set | an extra guarded CPU step per shot under v2 only | presenter camera and locator tests | HIGH |
| `scripts/face_box.py` | — | new: the largest face of a picture or a clip's first frame | none (read-only) | `largest` test | HIGH |
| `scripts/presenter_validate.py` | every shot gets PROMPT | `--prompts` JSON list, one per shot; default unchanged | none without the flag | `shot_prompts` test | HIGH |
| `renderers/presenter-v2.yaml` (uncommitted) | — | new: v1.1 route, acting template, camera | none until a channel names it | `tests/test_presenter_v2.py` (uncommitted) | HIGH |


## 10. Follow-up: fixing v2's four misses (E36–E40)

The operator watched `compare-lively.mp4`, called it "much better", and asked for the four misses to be
fixed: post-only fixes first, re-renders only for what still failed. Each change has an E-entry. Two
Windows crashes interrupted this: an unclean shutdown with no dump at 18:47, and a **0x154 bugcheck during
E38's shot-1 render** (peak 92.1 W, 77 °C). The day's renders had peaked at 91.6 W (E34) and 118.2 W (E37),
all at or under 77 °C. The operator then moved the laptop from Performance to Balanced; the two renders
after that peaked at **43.6 W and 64.9 W (63 °C and 69 °C)** and sampled about 1.5x slower.

What changed:

- **`camera_plan` takes per-framing `face_x`, `drift_px_s` and `sway_px`** (committed, tested): a framing can
  sit the face off-centre and move at its own speed.
- **Three framing sizes** (E36): wide 1.05 (18 px/s, 5 px sway), medium 1.08 (face toward the frame edge),
  close 1.15 (face nearer the middle), on a storyboard that alternates medium / close / wide / medium / wide /
  close. Shot 4 becomes a medium at 1.08, which is what fixes its sharpness.
- **Shot 5 re-directed** (E37 failed, E39 passed): "a hand raised beside the shoulder, brought down in a
  chop that stops in front of the chest" kept the hands in frame where "chest height" alone did not.
- **Shot 1**: neither a gentler camera (E38 part 1) nor a nod (E38 part 2, which fixed pitch but lost the
  gesture and the head turn) cleared its mouth p10. Per the operator, not retried.

**The four misses, before (v2, E34) and after (v2.1, E40)**, each against its own floor:

| Miss | Floor | v2 | v2.1 | Result |
|---|---|---|---|---|
| Shot 5 gestures (body p95, no camera) | 25 | 16.2 | **35.0** (E39's frames) | **fixed** |
| Shot 1 mouth_detail mean / p10 (delivered) | 6.5 / 5.0 | 5.57 / 4.91 | 6.10 / **4.54** (no camera 6.92 / 4.81) | **not reached** |
| Shot 1 pitch (delivered / no camera) | 10° | 10.0 / 9.7 | **9.3** / 9.5 | **not reached** (the nod render reached 11.0 but lost gestures and yaw, E38) |
| Shot 4 face sharpness | 80 | 74.3 | **87.6** | **fixed** |
| Cut scene score, five cuts | ≥ 0.33 each (the reference's lowest) | 0.247 / 0.253 / 0.118 / 0.226 / 0.341 | **0.376** / 0.247 / 0.327 / 0.267 / **0.375** | **improved, not reached** (2 of 5; min 0.118 → 0.247) |

**Everything else that moved (v2 → v2.1):** gestures pass on all six shots for the first time (no
camera 36.0 / 49.5 / 66.0 / 26.2 / 35.0 / 37.0); face sharpness 87.6–103.1 on all six; **shot 5's yaw now fails**
(20.1° → 19.6° without the camera, 19.0 → 15.9° delivered: the chop gesture replaced a head movement); shot
5's SyncNet 0.889 → 1.000; shot 2's SyncNet 0.947 → 0.842 (same frames, re-framed; over the floor); identity
across cuts 0.792–0.856 → 0.838–0.890; whole-master blinks 34.1 → 48.3 /min (over the 40 target); whole-master
mouth 8.20 / 5.79 → 8.04 / 5.35. Camera, flicker, noise, identity and mouth activity hold on every shot.

Per-shot rows (480 copy; "no camera" = the same frames with v1's plain upscale):

| Shot | Framing | SyncNet / ms | Identity mean / min | Mouth mean / p10 | Face sharp. | Body p95 (no cam.) | Yaw ° (no cam.) | Pitch ° | Camera px/s | Flicker | Noise |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | medium | 1.000 / 0 | 0.803 / 0.718 | 6.10 / 4.54 | 99.8 | 36.0 | 27.7 (26.3) | 9.3 | 8.27 | 0.364 | 0.599 |
| 2 | close | 0.842 / 0 | 0.841 / 0.780 | 6.97 / 5.74 | 90.7 | 49.5 | 22.6 (20.6) | 10.6 | 9.84 | 0.384 | 0.569 |
| 3 | wide | 0.952 / 0 | 0.828 / 0.685 | 8.30 / 5.54 | 103.1 | 66.0 | 34.2 (33.7) | 23.7 | 8.37 | 0.372 | 0.584 |
| 4 | medium | 1.000 / 0 | 0.762 / 0.619 | 7.32 / 6.60 | 87.6 | 26.2 | 44.5 (26.7) | 20.1 | 10.22 | 0.365 | 0.569 |
| 5 | wide | 1.000 / 0 | 0.820 / 0.766 | 7.76 / 6.77 | 94.6 | 35.0 | 15.9 (19.6) | 10.5 | 7.17 | 0.472 | 0.587 |
| 6 | close | 0.957 / −40 | 0.835 / 0.770 | 9.13 / 7.46 | 90.2 | 37.0 | 26.1 (26.2) | 22.2 | 9.92 | 0.399 | 0.586 |
| whole | — | 0.903 / 0 | 0.818 / 0.590 | 8.04 / 5.35 | 95.0 | — | 31.9 | 18.8 | 9.20 | 0.376 | 0.588 |

**Decision: not adopted.** Three Critical floors still miss on one shot each (shot 1's mouth p10 and pitch,
shot 5's yaw), and cut variety misses on three of five cuts. `renderers/presenter-v2.1.yaml` (sha256
`3f28f5869dfd45d2…`) is left uncommitted beside v2 for the operator; presenter-v1 stays the pipeline.
Committed: the per-framing camera options and their test, and these documents.

**Artefacts:** `data/reference/final-v4/master.mp4`; side by side `data/reference/compare-lively-v2.mp4` (v1 |
v2.1); contact sheet `data/reference/compare-lively-v2-contact.png`; strips `data/reference/lively/e37-shot5-strip.png`,
`e39-shot5-strip.png`.

**What would close the rest (proposals, not run):** shot 1's mouth p10 rests on about 20 open-mouth frames and
moved with neither camera nor direction, so the next lever is the seed (several seeds of the same shot, keeping
the best), which needs a per-shot seed option the config does not have; shot 5's yaw needs a head turn back in
its direction, at the risk E38 showed (one action gained, another lost); cut variety needs coverage (§5a).
Each LongCat retry costs ≈ 25–35 min in Balanced mode.
