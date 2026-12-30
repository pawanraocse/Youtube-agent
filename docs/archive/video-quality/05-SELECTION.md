# 05: Model selection (the bake-off on three lines)

Task 5 of the video-quality project. Every candidate presenter model, and every multi-stage
combination worth testing, was run on the same portrait and the same three speech lines and
scored by the same scorer (`scripts/video_quality_score.py`, `--audio` = the line,
`--ref-image` = the host-01 portrait). Floors and targets are those of `01-REFERENCE.md` §7.
Every number below comes from a scorer JSON under `data/reference/scores/`, a run log under
`data/models/bakeoff/`, or a file on disk on 2026-11-22. **[HIGH]** unless marked otherwise.
Each metric is reported on its own; there is no combined score.

**Verdict (provisional until the operator's rubric scores):**

- **Primary: LongCat-Video-Avatar 1.6** (int8 convrot, ComfyUI PR #17831, 832x480, 25 fps,
  8 distilled steps) **+ a fixed 2-frame lip-sync correction**, finished by the Task 6 post
  chain (temporal denoise, 25→30 fps interpolation, upscale to 1080, grade) and fed a
  **wider presenter still** so the hands stay in frame.
- **Fallback: Wan2.2-S2V-14B Q4_K_M** (E2 config, 832x480, 16 fps) **+ a fixed 1-frame
  lip-sync correction**, with the same post chain (16→30 fps interpolation).
- **Rejected:** LTX-2.5 A2V (lip-sync, identity and face-sharpness floors fail on every line),
  MuseTalk as a pass over generated motion (identity floor fails), EchoMimicV3 (rejected
  2026-11-21).

The choice between the two finalists is a real trade, not a clear win (§7): LongCat leads on
head and face acting, identity, worst-case lip-sync, speed and memory headroom; S2V leads on
gestures, body movement and face sharpness. Both clear the lip-sync floor on all three lines
only after a fixed frame-delay correction (LongCat 2 frames, S2V 1 frame), and each fails one
Critical floor on every line: **LongCat gestures (body p95 11–18 < 25)**, **S2V head acting
(yaw 12–15° < 20°)**. If the operator's rubric weights gestures (G) above expressions (E) and
realism (R), swap primary and fallback; nothing else in this document would change.

## 0. Crashes during this task

| Time | Run in progress | What was happening | What was kept |
|---|---|---|---|
| **12:29:34** (bugcheck 0x154 + WHEA fatal hardware error, the fourth with this signature) | `longcat-L1b-C`, first attempt | It had started at 12:28:20, **3 s after line B's 22-minute LongCat render ended**, and was in its first sampling step ("0/4 Model Initializing"): GPU 100%, 84.6 W, cgroup 5.5 GB, disk reads 14–53 MB/s. Neither RAM pressure nor heavy disk IO | All earlier outputs re-checked after the restart: `longcat-L1b-B/frames.mp4` and `clip.mp4` decode with 0 errors (121 frames), its 173 PNGs load, both conditioning `.pt` files load, every score JSON parses, the three line WAVs hash as before. The partial run is kept in `bakeoff/out/longcat-L1b-C-crashed/` with its logs |

After the restart WSL's 20 GB cap took effect (MemTotal 20,002 MiB). From then on every heavy
run was preceded by a **300 s idle cooldown** (GPU temperature logged before and after) and
`temperature.gpu` was logged every 5 s. Observed after the restart: peak GPU temperature
68–71 °C, and the GPU drew less power under the same load (LongCat 74 W peak against 95–96 W
before, steps 81–94 s against 73–85 s) **[MEDIUM]**: the power limit reads `[N/A]` under WSL,
so the cause (a Windows power-mode or driver change after the bugcheck) is not known.

## 1. Test set

`data/models/bakeoff/lines/` (`lines.json` has the provenance). All 16 kHz mono, cut with the
studio's own `cut_audio` arguments from `channels/autotest/episodes/EP01/vo_en.wav` (Kokoro TTS);
B and C start and end in the silence between sentences (word timings from EP01's faster-whisper
`alignment.json`, sentence spans from `vo_timeline.json`).

| Line | Source span (s) | Length | Text | Prosody (librosa pyin) | sha256 |
|---|---|---|---|---|---|
| A | 6.472–11.285 | 4.8125 s | "So why was the canal turning ships away, with an ocean at each [end?]" (cut mid-sentence by the 2026-11-21 spike) | question; f0 median 191 Hz, range 8.8 st | `16f07d7f…` |
| B | 67.400–72.240 | 4.84 s | "At most, the canal can sustain 36 to 38 crossings a day." | emphatic declarative, numbers; f0 202 Hz, 9.3 st, strongly falling end (−3.1 st) | `a95f6fd2…` |
| C | 175.800–180.640 | 4.84 s | "In mid-January 2024, the cap edged back up, to 24." | staccato, two pauses, many bilabials; loudest peaks (p95 −12.2 dB), lowest voiced share (0.55); f0 206 Hz | `f685fb7e…` |

Line A is itself a question, so B and C were chosen for contrast: an emphatic falling
declarative and a paused, plosive-heavy line. The voice is the same TTS throughout, so the
prosodic spread is modest (f0 medians within 1.3 semitones).

## 2. Every run

Common safeguards: `bakeoff/scripts/run_capped.sh` (17 GB cgroup with 1 GB swap, MemAvailable
< 2,500 MiB kill, > 300 MB/s disk reads for 120 s kill, nvidia-smi and `free` every 5 s).
"Host RAM" is MemTotal − min MemAvailable; "cgroup" is the scope's `memory.peak`, which counts
reclaimable page cache, so the anonymous part is given as well. No watchdog fired in any run.

| Run (log entry) | Config | Wall | s per out s | VRAM | Host RAM | cgroup (anon) | Notes |
|---|---|---|---|---|---|---|---|
| MuseTalk on LTX X1, line A (E8) | studio argv, `LEAD_FRAMES` 3 | 75 s (+35 s scoring) | 15.5 | 4,576 MiB (torch 6,934) | 7,007 MiB | 9,119 (4,294) | |
| MuseTalk on S2V E2, line A (E8) | same; S2V frames repeated 16→25 fps | 61 s (+33 s) | 12.6 | 7,206 MiB | 6,563 MiB | 5,147 (4,642) | |
| LongCat L1b-A (E9) | E5 graph + `--disable-pinned-memory`, umT5 in its own process, `LongCatCache` off | 1,295 s + 11 s encode | 270 | 6,864 MiB | **3,826 MiB** | 17,408 (1,715) | **pixel-identical to E5**; E5 had 22,118 MiB host RAM |
| LongCat L1b-B (E10) | same, line B | 1,306 s | 270 | 6,864 MiB | 4,666 MiB | 11,796 (2,542) | ended 12:28:17 |
| LongCat L1b-C, 1st (E10) | same, line C | — | — | 6,818 MiB | — | 5,513 | **crash at 12:29:34** |
| LongCat L1b-C (E10) | same, after a 300 s cooldown | 1,451 s | 300 | 6,868 MiB | 3,932 MiB | 17,408 (1,718) | 69 °C peak |
| LTX encode B+C (E11) | Gemma 4 12B bf16, one process, two prompts | 31 s | — | 5,388 MiB | 3,061 MiB | 14,643 (1,399) | 26 GB read once, 21 s above 300 MB/s |
| LTX X1-B (E11) | E7 graph, line B, prompt quotes line B | 340 s | 70 | 7,856 MiB | 15,641 MiB | 17,142 (14,005) | min MemAvailable 4,361 |
| LTX X1-C (E11) | same, line C | 359 s | 74 | 7,856 MiB | 15,720 MiB | 17,408 (14,125) | min MemAvailable 4,282 |
| S2V E2-B (E12) | E2 graph, line B, prompt "making a point"; umT5 in its own process, `--disable-pinned-memory` | 2,671 s + 10 s encode | 557 (per 4.81 s) | 7,008 MiB | 16,030 MiB | 17,408 (14,517) | 130 s/step (E2: 112); 69 W, 70 °C; min MemAvailable 3,972 |
| S2V E2-C (E12) | same, line C | 2,660 s + 13 s encode | 553 | 7,008 MiB | 16,553 MiB | 17,408 (14,998) | min MemAvailable **3,449** (kill line 2,500) |
| Scoring and diagnostics | 23 scorer runs (`data/reference/scores/bakeoff-*.json`, `diag-bakeoff-*.json`), ~75 s each | | | ≤ 1,638 MiB | ≤ 6,241 MiB | | 60 s cooldown before each after the crash (10 s for back-to-back diagnostics) |

Baselines reused from earlier tasks (same scorer, line A): S2V E2 (2,461 s, 511 s/out s,
7,006 MiB, 16,762 MiB), LongCat L1 (E5), LTX X1 (E7, 380 s, 78.5 s/out s, 7,860 MiB,
16,840 MiB).

**Not run, and why.**

- *MuseTalk on LTX/S2V for lines B and C*: the line A probe (E8) failed its objective on both
  (§4), so the pass was not carried forward.
- *A wider framing for LongCat* (portrait padded or recropped so the hands stay in frame;
  objective body p95 ≥ 25). No wider image of host-01 exists: the portrait and its plate are
  both cut at the waist (`channels/autotest/characters/host-01/`). Recropping cannot add the
  missing hands, and padding puts a synthetic border into LongCat's reference frame, which the
  model reproduces as the first frame and keeps, so the run would measure the border rather
  than the gestures. A genuinely wider still has to come from the studio's still stage (FLUX.2
  klein), which is Task 6's code. It is the first Task 6 experiment (§8), not a measured
  result here. S2V shows that hands can stay in frame from this same portrait: it gestures at
  chest height on every line (body p95 32–38), so part of LongCat's deficit is how low it
  gestures, not only the crop (§7).
- *LTX with a higher-precision DiT*: Q8_0 and int8 do not fit resident under the 17 GB cap
  (04-LTX §4); not retried.

## 3. Lip-sync lead: what is constant and what is not

The scorer's offset is positive when the mouth moves before the sound. A "delay N" clip is the
video shifted N frames later (`bakeoff/scripts/delay.sh`: first frame held N times, length
kept). The audio is never moved, because in production it is the episode's master track.

| Candidate | Line A | Line B | Line C | Fixed correction adopted | Result with it |
|---|---|---|---|---|---|
| **LongCat 1.6** raw best shift | +80 ms (2 frames) | +40 ms (1 frame) | +80 ms (2 frames) | **delay 2 frames** | A 0.870 at 0 ms, B 0.870 at −40 ms, C 0.957 at 0 ms |
| LongCat, delay 1 (diag) | 0.913 at +40, sim 0.606 | 0.913 at 0, sim 0.677 | 0.913 at +40, sim 0.651 | — | mean similarity 0.645 vs 0.739 for delay 2 |
| LTX-2.5 X1 raw best shift | +40 ms | **+160 ms** | +40 ms | none possible | shifted best: 0.696 / 0.348 / 0.565 |
| MuseTalk over S2V | studio 3-frame correction lands at −40 ms (0.522); 2 frames gives 0.957 at 0 | not run | not run | — | identity floor fails either way |
| MuseTalk over LTX | 3 frames lands at 0 ms (0.739) | not run | not run | — | below 0.80 |
| **S2V E2** raw best shift (25 fps) | +40 ms (0.870); delay 1: **0.957 at 0** | +40 ms (0.478); delay 1: **0.913 at 0** | +80 ms (0.565); delay 1: 0.783 at +40; delay 2: 0.783 at 0 | **delay 1 frame** (after 16→25 fps) | A 0.957, B 0.913, C 0.783 at +40 |

**S2V has a lead too**, which the 2026-11-21 bake-off missed because line A's +40 ms sits
inside the scorer's ±1-frame window. Raw, S2V fails the 0.60 floor on lines B (0.478) and C
(0.565). A 1-frame delay (applied to the 25 fps resample; S2V renders at 16 fps, so in
production the correction belongs after interpolation) is **confirmed on A and B** (offset
0) and leaves C at +40 ms, 0.783. These are corrections applied to the existing renders and
scored the same way as LongCat's, so they count as the S2V pipeline's score (their JSONs keep the `diag-bakeoff-s2v-E2-*-delay1f` names they were run under).

**LongCat's lead is between one and two frames (40–80 ms), not exactly two.** Two lines (A,
C) peak at 2 frames and one (B) at 1 frame, so the true lead is probably near 60 ms
**[MEDIUM]**. A fixed **2-frame delay is confirmed on A and C** (offset 0) and keeps B inside
the ±40 ms target band; it also gives the higher similarity-in-sync on average (0.739 against
0.645 for 1 frame), so it is the correction adopted. Two better options for Task 6, both
untested: after interpolation to 30 fps a 2-frame delay is 66.7 ms, closer to the ~60 ms
lead; or feed the model its audio with ~60 ms of leading silence so the mouth is generated in
sync (no held frames). Which one to build needs one more LongCat render on a 4th line.

**Which way the correction goes.** The mouth is early, so the *video* must be delayed (hold
the first frame, drop the tail; LongCat generates 173 frames for a 121-frame shot, so in
production the tail frames exist and nothing is lost). Trimming the first N video frames
would make the lead worse, and trimming or delaying the audio would cut the master track.

**MuseTalk's `LEAD_FRAMES = 3` is input-dependent** (3 on the still portrait and on LTX, 2 on
S2V). That matters for the studio's existing presenter path, not only for the bake-off; it is
in Task 6's list.

## 4. Step 2: MuseTalk as a lip-sync pass (E8)

Objective: SyncNet ≥ 0.80 at ≤ 40 ms, with identity (≥ 0.70 / 0.50) and face sharpness (≥ 80)
above their floors. **Failed on both inputs.**

| | SyncNet | Identity mean / min | Face sharpness | Mouth activity | Head yaw / pitch |
|---|---|---|---|---|---|
| LTX X1 alone | 0.522 at +40 | 0.692 / 0.569 | 52.2 | 0.0237 | 60.5 / 39.8 |
| LTX X1 + MuseTalk | 0.739 at 0 | **0.662** / 0.549 | **46.3** (−11%) | **0.0147** | 61.9 / 29.2 |
| S2V E2 alone | 0.870 at +40 | 0.750 / 0.589 | 162.2 | 0.0284 | 12.7 / 15.5 |
| S2V + MuseTalk (studio, lead 3) | 0.522 at −40 | **0.670 / 0.493** | 135.6 (−16%) | 0.0160 | 12.9 / 8.7 |
| S2V + MuseTalk, lead 2 (diag) | **0.957 at 0** | **0.672 / 0.498** | 132.4 (−18%) | 0.0167 | 14.7 / 7.5 |

MuseTalk raises lip-sync when its lead is right, but on generated, moving faces it costs
0.03–0.08 of SFace identity, softens the lower face (the face crops in
`bakeoff/compare/probe/faces-A-musetalk.png` show smaller, blurrier lips and fewer visible
teeth than the source), cuts mouth activity by about 40% and damps the head pitch the source had. It is
a fix for a still image, not an improvement on a model that already lip-syncs.

## 5. Results

The full per-line table (every candidate, every line, 16 metrics, diagnostics marked) is
generated by `python3 data/models/bakeoff/scripts/matrix.py` and reproduced in Appendix A.
The rows that decide the selection:

### 5.1 Per line, the three finalists

Pipeline scores (each finalist with its fixed correction; LTX raw). Raw and diagnostic rows
for every candidate are in Appendix A. Bold = below the floor.

| Metric (floor → target) | S2V+1f A | S2V+1f B | S2V+1f C | LongCat+2f A | LongCat+2f B | LongCat+2f C | LTX A | LTX B | LTX C |
|---|---|---|---|---|---|---|---|---|---|
| SyncNet conf / offset ms (≥ 0.60, ≤ 80 → ≥ 0.90, ≤ 40) | 0.957 / 0 | 0.913 / 0 | 0.783 / +40 | 0.870 / 0 | 0.870 / −40 | 0.957 / 0 | **0.522** / +40 | **0.043 / +160** | **0.478** / +40 |
| Identity mean / min (0.70 / 0.50 → 0.80 / 0.65) | 0.739 / 0.588 | 0.747 / 0.530 | 0.777 / 0.617 | 0.771 / 0.568 | 0.849 / 0.755 | 0.828 / 0.700 | **0.692** / 0.569 | **0.665** / 0.570 | **0.689** / 0.593 |
| Yaw / pitch ° (20 / 10 → 35 / 12) | **12.7** / 15.7 | **11.8** / 16.5 | **15.2** / 12.4 | 26.1 / 10.7 | 22.7 / 10.4 | 23.0 / 12.8 | 60.5 / 39.8 | 31.3 / 19.6 | 39.9 / 14.7 |
| Mouth activity (≥ 0.015) | 0.028 | 0.025 | 0.029 | 0.031 | 0.024 | 0.026 | 0.024 | 0.024 | 0.028 |
| Blinks, raw clip (presence) | yes | yes | **no** | **no** | yes | yes | yes | yes | yes |
| Body mean / p95 px/s (8 / 25 → 15 / 40) | 8.3 / 32.0 | 10.2 / 37.3 | 10.1 / 35.1 | **6.3 / 13.8** | **6.7 / 17.9** | **5.6 / 11.1** | 8.6 / 30.0 | 9.4 / **23.9** | 9.0 / 30.0 |
| Face / frame sharpness (80 / 40 → 100 / 60) | 165.8 / 153.3 | 161.2 / 154.9 | 152.8 / 158.0 | 139.7 / 157.8 | 136.4 / 158.8 | 131.4 / 159.9 | **52.2** / 94.3 | **46.8** / 86.8 | **47.7** / 90.3 |
| Noise σ (≤ 1.0 → 0.6) | 0.938 | **1.015** | **1.017** | **1.064** | **1.072** | **1.089** | 0.511 | 0.488 | 0.498 |
| Flicker (≤ 0.6 → 0.45) | 0.226 | 0.207 | 0.219 | 0.245 | 0.266 | 0.272 | 0.129 | 0.125 | 0.129 |
| Face px native (at 1080; floor 300) | 126 (**284**) | 126 (**284**) | 126 (**284**) | 126 (**284**) | 122 (**275**) | 124 (**279**) | 204 (**287**) | 210 (**295**) | 204 (**287**) |

Grade (luma / contrast / saturation) is the same for every candidate, inherited from the
high-key portrait: LongCat 153 / 71 / 0.29, S2V 156 / 70 / 0.29, LTX 151 / 70 / 0.29 (the
luma window 50–120 fails for all). Camera speed is 0.01–0.03 px/s (static) for all.

### 5.2 Per-criterion matrix (mean / worst over the lines scored)

Floors → targets from `01-REFERENCE.md` §7. ✔ floor met on every line, ✘ floor failed on at
least one line, (T) target met on every line. Rubric rows are for the operator (§10).

| Priority | Criterion (metric) | S2V + 1-frame delay (A B C) | LongCat + 2-frame delay (A B C) | LTX-2.5 X1 (A B C) | S2V + MuseTalk (A) | LTX + MuseTalk (A) |
|---|---|---|---|---|---|---|
| Critical | **Lip-sync** (SyncNet, offset) | 0.884 / 0.783, ≤ 40 ms ✔ | **0.899 / 0.870**, ≤ 40 ms ✔ | 0.348 / 0.043 ✘ (best shift 0.536 / 0.348 ✘) | 0.522 at −40 with the studio's lead 3 ✘; 0.957 with lead 2 (diag) | 0.739 at 0 ✔ |
| Critical | **Facial realism** (face sharpness; face px at 1080) | **159.9 / 152.8** ✔(T); 284 ✘ | 135.8 / 131.4 ✔(T); 279 / 275 ✘ | 48.9 / 46.8 ✘; 290 / 287 ✘ | 135.6 ✔; ✘ | 46.3 ✘ |
| Critical | **Expressions** (yaw / pitch; mouth; blinks) | yaw **13.2 / 11.8 ✘**; pitch 14.9 / 12.4 ✔(T); mouth ✔; blinks 2 of 3 lines | yaw **24.0 / 22.7 ✔**; pitch 11.3 / 10.4 ✔; mouth ✔; blinks 2 of 3 lines | yaw 43.9 / 31.3 ✔; pitch 24.7 / 14.7 ✔(T); mouth ✔; blinks ✔ (but pained acting, §6) | yaw 12.9 ✘, pitch 8.7 ✘ | ✔ / ✔; mouth 0.0147 ✘ |
| Critical | **Gestures** (body p95) | **34.8 / 32.0** ✔ | 14.3 / 11.1 ✘ | 28.0 / 23.9 ✘ (B) | 31.5 ✔ | 24.9 ✘ |
| Critical | **Identity** (SFace mean; min) | 0.754 / 0.739 ✔; 0.578 / 0.530 ✔ | **0.816 / 0.771** ✔; 0.674 / 0.568 ✔ | 0.682 / 0.665 ✘; 0.577 / 0.569 | 0.670 ✘; 0.493 ✘ | 0.662 ✘ |
| Critical | **Reference similarity** (grade) | luma 156 ✘ | luma 153 ✘ | luma 151 ✘ | — | — |
| Critical | Rubric L, R, E, G, I, S | operator | operator | operator | operator | operator |
| High | **Body movement** (body mean) | 9.5 / 8.3 ✔ | 6.2 / 5.6 ✘ | 9.0 / 8.6 ✔ | 8.2 ✔ | 7.7 ✘ |
| High | **Temporal stability** (flicker; rubric T) | 0.217 / 0.226 ✔(T) | 0.261 / 0.272 ✔(T) | 0.128 / 0.129 ✔(T); scene drift seen | 0.172 ✔ | 0.118 ✔ |
| High | **Sharpness** (frame sharpness; noise) | 155.4 ✔(T); noise 0.990 / 1.017 ✘ marginal | 158.8 ✔(T); noise 1.075 / 1.089 ✘ marginal | 90.5 ✔(T); 0.499 ✔(T) | 134.2; 0.662 ✔ | 92.4; 0.476 ✔ |
| High | Delivery format | 832x480 @ 16: needs 16→30 fps, 2.25x up | 832x480 @ 25: needs 25→30 fps, 2.25x up | 1344x768 @ 25 | — | — |
| Secondary | **Performance** (s per out s; VRAM; host RAM) | 511–557 ✔ (barely); 7,008 MiB ✔; 16.0–16.6 GB, min MemAvailable 3.4 GB of 20 | **270–300** ✔; 6,868 MiB ✔; **3.8–4.7 GB** | 70–79 ✔; 7,860 MiB ✔; 15.7 GB | +61 s per shot | +75 s per shot |

Cells are mean / worst over the lines scored. ✔ floor met on every line, ✘ floor failed on at
least one line, ✔(T) target met on every line. Every candidate fails face px at 1080
(framing) and the luma window (the portrait is high-key); both are inputs Task 6 controls.

**Critical floors failed, per candidate:** LongCat: gestures on 3 of 3 lines. S2V: head yaw
on 3 of 3. LTX: lip-sync on 3 of 3 raw (2 of 3 even shifted), identity mean 3 of 3, face
sharpness 3 of 3. MuseTalk combinations: identity (both), mouth activity (LTX).

## 6. What the frames show

From `bakeoff/compare/compare-line{A,B,C}-contact.png` (one row per candidate, frames 10, 30,
50, 70, 90, 110), the face-crop sheets `bakeoff/compare/faces-line{A,B,C}.png` and
`bakeoff/compare/probe/`.

- **LongCat 1.6.** The closest to the portrait: freckles, cheek shape, earrings and glasses
  are kept in every frame, and the face reads as the same woman throughout (also the best
  SFace numbers). The most *facial* acting: brows lift and knit, the forehead creases, the
  head tilts and turns, and mouth shapes vary (rounded "o", spread vowels, closed lips on C's
  "mid" and "back up"). Two full blinks on C (frames 4 and 60) and one on B; none on A. Weak
  spots: **the body hardly moves**. Arms hang at the sides for most of B and C, and the few
  gestures (a palm-up hand at about frame 50 on A and B, frame 70 on C) happen at waist height
  at the very bottom of the frame, partly cut off. Teeth are soft. Grain is visible on the
  wall and skin (noise 1.06–1.09).
- **S2V.** The most physical presenter: on every line one hand rises to chest height and
  opens, turns or counts in an explaining gesture, in frame and on the speech (B's large
  right-hand gesture through frames 30–90). On line A it also reframed the shot slightly
  wider; on B and C it kept the portrait's framing and still gestured in frame. The face is
  sharp and stable but plays one register, an engaged smile, and the head stays almost
  frontal (yaw 12–15°). It renders 16 fps, so motion is steppier until interpolated. Frame 0
  of line B has a brief teal smear on the right hand, gone by frame 1.
- **LTX-2.5.** The most head motion, but on B and C the acting reads as **pained**: furrowed
  brows, deep forehead wrinkles, squinting and grimacing smiles that do not fit a neutral
  presenter line (B frames 50–110, C frames 30–110). The face looks older than the portrait
  in those frames, the lenses carry a green tint on every line, the face is soft (face
  sharpness 47–52), and the scene drifts (she moves toward the camera; a sheet of paper
  appears on the wall on A and C).
- **MuseTalk passes (line A).** The redrawn mouth is smaller and blurrier than the source's,
  with fewer visible teeth, and the jaw region is visibly smoother than the rest of the face
  on S2V (`faces-lineA.png`, rows 1–2). On LTX it closes LTX's wide mouth shapes but does not
  fix the soft face.

## 7. Selection

### Primary: LongCat-Video-Avatar 1.6 + 2-frame lip-sync correction

| | Measured (mean / worst over A, B, C) |
|---|---|
| Config | Comfy-Org repack @440839e1 int8 convrot DiT + DMD/OPSD LoRAs, whisper-large-v3 encoder, umT5 fp8, Wan 2.1 VAE; ComfyUI f99de88 + PR #17831 (e245f09); 832x480, 25 fps, 2 x 93-frame segments, seeds 42/43, 8 steps (4 DMD + 4 OPSD), cfg 1, shift 7; `--disable-pinned-memory`, text encode in its own process, `LongCatCache` off; video delayed 2 frames |
| Lip-sync | **0.899 / 0.870**, offsets 0 / −40 / 0 ms, similarity in sync 0.739 / 0.663 |
| Identity | 0.816 / 0.771 mean; 0.674 / 0.568 min |
| Head and mouth | yaw 24.0 / 22.7°, pitch 11.3 / 10.4°, mouth 0.027 / 0.024; blinks on 2 of 3 lines |
| Body | mean 6.2 / 5.6, p95 14.3 / 11.1 px/s (**fails both floors**) |
| Picture | face sharpness 135.8 / 131.4, frame 158.8 / 157.8, noise 1.075 / 1.089 (**fails, marginal**), flicker 0.261 / 0.272 |
| Cost | 270–300 s per output second, 6.9 GB VRAM, host RAM ≤ 4.7 GB, weights read from disk once per render |

### Fallback: Wan2.2-S2V-14B Q4_K_M (E2 config) + 1-frame lip-sync correction

| | Measured (mean / worst over A, B, C) |
|---|---|
| Config | QuantStack Q4_K_M GGUF, wav2vec2-large-english, umT5 fp8, Wan 2.1 VAE; seed 20261121, 20 steps, cfg 6, uni_pc / simple, shift 8, 832x480, 77 frames at 16 fps; video delayed 1 frame after resampling to 25 fps (B and C rendered with umT5 in its own process and `--disable-pinned-memory`; sampling unchanged) |
| Lip-sync | 0.884 / **0.783**, offsets 0 / 0 / +40 ms, similarity in sync 0.722 / 0.689 |
| Identity | 0.754 / 0.739 mean; 0.578 / 0.530 min |
| Head and mouth | yaw 13.2 / 11.8° (**fails**), pitch 14.9 / 12.4°, mouth 0.027 / 0.025; blinks on 2 of 3 lines (raw clips) |
| Body | mean 9.5 / 8.3, p95 34.8 / 32.0 px/s |
| Picture | face sharpness 159.9 / 152.8, frame 155.4 / 153.3, noise 0.990 / 1.017 (marginal), flicker 0.217 / 0.226 |
| Cost | 511–557 s per output second, 7.0 GB VRAM, host RAM 16.0–16.6 GB (min MemAvailable 3.4 GB under the 20 GB cap) |

### Why LongCat over S2V

1. **Head and face acting is the gap a model must close**; 01-REFERENCE §10 calls it the
   largest gap and notes that an edit cannot add it. LongCat passes the yaw floor on every
   line; S2V fails it on every line, and no post-stage changes that.
2. **Identity**: LongCat is better on the mean (0.816 against 0.754) and meets the 0.80
   target on two of three lines; S2V meets it on none.
3. **Lip-sync worst case**: LongCat 0.870 against S2V 0.783, both with a fixed correction.
4. **Cost and safety on this machine**: half S2V's time per output second (270–300 against
   511–557), so a 30 s segment is about 2.5 h instead of about 4.6 h of sustained GPU load
   on hardware that has crashed four times; host RAM under 5 GB against S2V's 16.5 GB, which
   left only 0.95 GB above the 2,500 MiB kill line on line C; native 25 fps (one
   interpolation step to 30, not 16→30).
5. **Its failing floor is the one most likely to move with an input change.** LongCat's
   hands do rise on the speech (A, B, C), but at the bottom edge of a waist-cut portrait,
   and the still is an input the studio controls. No lever for S2V's head yaw was measured
   (the prompt lever, 02-AUDIT R2, is untested).

**What would reverse it.** Point 5 is a prediction **[MEDIUM]**. S2V raises its hands to
chest height even from the same waist-cut portrait (B, C), so part of LongCat's deficit is
the model, not only the framing. If the first Task 6 render with a wider still does not lift
LongCat's body p95 to ≥ 25 on two lines, or if the operator scores LongCat's G ≤ 2 while
S2V's E ≥ 3, S2V becomes the primary.

### Rejected, each by a measured floor failure

- **LTX-2.5 A2V** (UD-Q4_K_XL): lip-sync 0.043–0.522 raw with no constant lead (1, 4 and 1
  frames); even its best shift reaches 0.60 only on A. Identity mean 0.665–0.692 < 0.70 and
  face sharpness 47–52 < 80 on every line. It remains the reference for how much head motion
  is possible.
- **MuseTalk over generated motion** (S2V or LTX): identity floor fails (0.670 / 0.493 on
  S2V, 0.662 on LTX); on LTX also sync < 0.80 and mouth activity < 0.015.
- **EchoMimicV3**: rejected 2026-11-21 (E3).

### Unresolved gaps against the targets (primary)

| Criterion | Now | Target (floor) | Who closes it |
|---|---|---|---|
| Gestures p95 / body mean | 14.3 / 6.2 | ≥ 40 / ≥ 15 (25 / 8) | Task 6 wider still (§8 #3); unproven |
| Lip-sync | 0.899 mean, 0.870 worst | ≥ 0.90 on every line | sub-frame correction (§3) |
| Head yaw / pitch | 24.0 / 11.3 | ≥ 35 / ≥ 12 | nothing measured; prompt levers untested |
| Face px at 1080 | 275–284 | ≥ 400 (300) | framing and upscale, planned together |
| Noise | 1.075 | ≤ 0.6 (1.0) | temporal denoise or the upscaler |
| Grade (luma) | 153 | within ±20% of 83 (50–120) | low-key presenter still, then a grade |
| Camera | static | 3–17 px/s (≥ 2) | edit (Ken Burns) |
| Delivery | 832x480 @ 25 | 1920x1080 @ 30 | interpolation and upscale |
| Blinks | 2 of 3 lines | present in every 5 s clip | nothing; check on longer clips |
| Rubric L R E G I T S | not scored | ≥ 4 (≥ 3; I ≥ 4) | **operator** |

## 8. What Task 6 must build

Ordered by how much each closes a measured gap. "Licence" is what the card or repository says
on 2026-11-22; none was downloaded, and each needs a `licenses.yaml` row with a human
`verified_on` before use (`check_licences`).

| # | Post-stage / change | Gap it closes (measured) | Candidate tools | Licence | Notes |
|---|---|---|---|---|---|
| 1 | **Presenter renderer wired into the studio**: LongCat 1.6 through ComfyUI (PR #17831 pinned at e245f09), `--disable-pinned-memory`, text encode in its own process, `LongCatCache` off, under the 17 GB cgroup with the watchdog and a cooldown between shots | the model itself; RAM (22.1 → 3.9 GB host) | LongCat-Video-Avatar 1.6 (Comfy-Org repack), whisper-large-v3 encoder, umT5 fp8, Wan 2.1 VAE | MIT; Apache-2.0; Apache-2.0; Apache-2.0 | rows proposed in 03-LONGCAT §2. The PR is unmerged: pin it |
| 2 | **Lip-sync lead correction** | raw SyncNet 0.087–0.435 → 0.870–0.957 | delay the video 2 frames (now), or after interpolation 2 frames at 30 fps (66.7 ms), or ~60 ms of leading silence on the model's input audio | none (FFmpeg) | measure on a 4th line which of the three to keep (§3). Also fix MuseTalk's input-dependent `LEAD_FRAMES` in the existing path |
| 3 | **Wider presenter still** (medium shot, hands and forearms in frame, face ≥ 0.25 of the short side) | gestures: body p95 11–18 → ≥ 25; body mean 5.6–6.3 → ≥ 8 | the studio's still stage (FLUX.2 klein 4B), same character canon | FLUX.2 klein 4B: Apache-2.0 (already in the studio) | **the main open risk** (§10). Objective for the first Task 6 render: LongCat body p95 ≥ 25 on two lines with identity ≥ 0.70 |
| 4 | **Temporal denoise** (light) | noise σ 1.05–1.09 → ≤ 1.0 floor (target 0.6) | FFmpeg `hqdn3d` or `nlmeans`; or the upscaler in #6 if it denoises | FFmpeg (LGPL build) | check face sharpness stays ≥ 100 after it |
| 5 | **Frame interpolation 25 → 30 fps** (S2V fallback: 16 → 30) | delivery format 30 fps (studio clips are 30 fps; 02-AUDIT §1) | RIFE (Practical-RIFE v4.x); FILM; FFmpeg `minterpolate` (no download) | RIFE code and weights: MIT; FILM: Apache-2.0; FFmpeg | watch hands for warping; apply the lip-sync delay after it |
| 6 | **Upscale 832x480 → 1920x1080** (2.25x) | face px at 1080: 274–284 → ≥ 300 floor needs ≥ 133 px native (now 122–126); short side 480 → 1080 | SeedVR2 3B/7B (one-step diffusion video restoration; Comfy-Org repack has int8/fp8 files); Real-ESRGAN (x2/x4); lanczos | SeedVR2: Apache-2.0 (card and repo); Real-ESRGAN: BSD-3-Clause; lanczos: none | a diffusion upscaler can change identity: re-score identity after it. Upscaling alone does not lift the face-px row, which is measured relative to the frame: framing (#3, a slightly tighter shot) and resolution must be planned together |
| 7 | **Grade toward the reference** | luma 153 → 50–120, contrast 71 → 35–70 (every candidate fails luma, inherited from the high-key portrait) | a low-key, motivated-light presenter still (#3, preferred: the models copy the still's light) plus FFmpeg `curves`/`eq`/`lut3d` | none | a grade on a high-key render flattens it; light the still instead |
| 8 | **Camera drift** | camera speed 0.03 → ≥ 2 px/s | the studio's existing Ken Burns / `zoompan` move on the finished clip | none | edit's job (01-REFERENCE §7) |
| 9 | **Shot length** | reference cadence 2–4.5 s | one LongCat segment is 93 frames (3.7 s); two segments 6.9 s | — | keep presenter shots ≤ 6 s; one segment where possible (half the render time) |

**Do not use** GFPGAN or CodeFormer for face restoration: CodeFormer's weights are under the
S-Lab licence (non-commercial), and GFPGAN's are trained on FFHQ (CC BY-NC-SA)
**[MEDIUM]**, which `licenses.yaml`'s rules would refuse.

**Performance budget for one 4.84 s shot on this machine** (measured parts only): LongCat
1,295–1,451 s + 300 s cooldown; post-stages unmeasured. That is 270–300 s per output second,
inside the 600 s/s row: a 30 s presenter segment (about six shots) is about 2.4 h of rendering plus
0.5 h of cooldowns.

## 9. Setups left untouched

Captured before the first run (`bakeoff/logs/state-before.txt`) and after the last
(`state-after.txt`) by `bakeoff/scripts/venv_state.sh`:

| Check | S2V (`data/models/comfyui`) | LongCat (`data/models/longcat`) | LTX (`data/models/ltx`) |
|---|---|---|---|
| venv file list (`find .venv -printf '%P %s %T@\n'`, sorted, sha256) | identical, `208eb5b4…` (= Task 4's after-value) | identical, `935e7972…` (= Task 4's) | uses LongCat's venv |
| `uv pip freeze` (106 lines) | identical | identical | — |
| ComfyUI HEAD, `git status --porcelain` count | f99de88, 0 | a0737b1, 0 | f99de88, 0 |
| `custom_nodes/` listing, file-list hash, node HEADs | identical (ComfyUI-GGUF 6ea2651) | identical | identical (ComfyUI-GGUF 6ea2651, `ltx_cond_cache.py`) |
| `input/` listing; the folder's own `*.py` / `*.sh` hashes | identical | identical | identical |
| Files newer than the start marker (outside `.git/`) | only the `ComfyUI/.git` directory entry (read-only `git status`) | same | same |

How the checkouts stayed clean: every ComfyUI run used Python's `-I -B` (no bytecode writes);
the copied runner points ComfyUI's `--input-directory`, `--output-directory`,
`--temp-directory` and `--user-directory` at `bakeoff/comfy/<model>/` and loads the extra node
(a copy of `ltx_cond_cache.py`) from `bakeoff/nodes/` through `--extra-model-paths-config`.

**MuseTalk venv** (not on the protected list, but used): `uv pip freeze` unchanged; its file
list changed only by 704 `__pycache__/*.pyc` files, all written at 12:39 by the first Python
start after the WSL restart (the integrity check). No package changed.

Not done: no download (the only network use was reading two licence pages), no deletion (the
44 GB of unused LTX Q8_0/int8 weights are untouched; the crashed run is kept), no `.env`,
`.wslconfig` or studio-code edits, no commit. **Memory:** no run exceeded the 17 GB cgroup
(its `memory.peak` reached the cap only by page cache; the largest anonymous peak was
14,998 MiB, S2V line C) and no watchdog fired.

## 10. Open risks and what needs the operator

**Risks**

1. **LongCat's gesture deficit may be the model, not only the framing** (§7). The first Task 6
   render must test a wider still before any wiring is built around LongCat.
2. **ComfyUI PR #17831 is unmerged.** The checkout pins e245f09; an upstream rewrite could
   change the node interface.
3. **The lip-sync leads are fractions of a frame** (LongCat ~60 ms, S2V ~40–60 ms), measured
   on three lines of one TTS voice. Another voice or speaking rate may move them; the studio
   should keep scoring every presenter shot at LOCK 3.
4. **Hardware.** Four bugchecks with the same signature, the last under sustained GPU load
   alone. Every rendering hour is exposure. After the restart the GPU drew less power on the
   same LongCat render (74 W against 96 W peak) for an unknown reason **[MEDIUM]**.
5. **S2V (the fallback) runs close to the RAM kill line** under the 20 GB cap (min
   MemAvailable 3.4 GB against the 2.5 GB kill).
6. **Scorer limits** (01-REFERENCE §12): blink counts on 5 s clips are presence-only and
   change with a one-frame shift (S2V A: 25/min raw, 0 delayed); head pose is a 6-point
   estimate (LTX's 60° is inflated); SFace is the only identity metric.
7. **Licences.** `licenses.yaml` has no row yet for LongCat, S2V or any post-stage tool;
   `check_licences` would refuse them until a human sets `verified_on`.

**What the operator must do**

1. **Watch the three comparison videos at full size, twice each (once muted), and score
   L R E G I T S (01-REFERENCE §8) for each tile:**
   - `data/models/bakeoff/compare/compare-lineA.mp4`: 6 tiles (S2V + 1-frame delay, S2V +
     MuseTalk lead 2, LongCat raw, LongCat + 2-frame delay, LTX raw, LTX + MuseTalk)
   - `data/models/bakeoff/compare/compare-lineB.mp4` and `compare-lineC.mp4`: 4 tiles (S2V +
     1-frame delay, LongCat raw, LongCat + 2-frame delay, LTX raw)

   Each tile is labelled and shows its frame number, and the audio is the line. Stills:
   `compare-line{A,B,C}-contact.png`, `faces-line{A,B,C}.png`.
2. **Look specifically at:** (a) whether LongCat + 2-frame delay reads in sync on B, where
   SyncNet puts it 40 ms late, and whether the raw tile beside it looks early; (b) LongCat's
   hands against S2V's: is S2V's chest-height gesture what the channel wants, and does
   LongCat's body read as stiff; (c) S2V's face: does its single smiling register look dead
   next to LongCat's brows; (d) LongCat's teeth and the grain on the wall; (e) LTX's
   expressions on B and C (pained?).
3. **Decide**: confirm LongCat as primary, or swap to S2V if gestures matter more than face
   acting for this channel.
4. **Delete or keep** the unused LTX Q8_0 (22.78 GB) and int8 (21.50 GB) weights.
5. **Hardware**: the crash pattern now includes sustained GPU load with no disk or RAM
   pressure. A hardware check (memory test, SSD SMART, GPU stress on Windows) is advisable
   before Task 6's long renders.

## 11. Reproduce

```bash
cd data/models/bakeoff
longcat/render.sh L1b-A lineA.wav                # B, C likewise; encode runs once, cached in out/longcat-cond
scripts/delay.sh out/longcat-L1b-A/frames.mp4 2 out/longcat-L1b-A/delay2f.mp4
scripts/score.sh $PWD/out/longcat-L1b-A/delay2f.mp4 A bakeoff-longcat-L1b-A
ltx/encode_lines.sh                               # Gemma, once, for lines B and C (ltx/lines.env)
AUDIO=lineB.wav QUOTE="…" CUE="…" COND_DIR=$PWD/out/ltx-cond-B ltx/render.sh X1-B B
PHRASE="making a point" s2v/render.sh E2-B B
scripts/compare.sh B compare-lineB "S2V (E2)=…" "LongCat raw=…" "LongCat + 2-frame delay=…" "LTX X1=…"
python3 scripts/matrix.py                         # Appendix A
```

## Appendix A: full per-line and aggregate tables

Generated by `data/models/bakeoff/scripts/matrix.py` from `data/reference/scores/` (`s2v.json`, `ltx-X1.json`, `bakeoff-*.json`, `diag-bakeoff-*.json`). The LTX line A best-shift row is Task 4's `ltx/out/X1/diag-delay1f-score.json`, which predates the identity metric. "diag" rows are diagnostics on existing renders.

### Per line

| Candidate | Line | SyncNet conf | SyncNet offset ms | Sim in sync | Identity mean | Identity min | Yaw range ° | Pitch range ° | Mouth activity | Blinks /min | Body mean px/s | Body p95 px/s | Face sharpness | Frame sharpness | Noise σ | Flicker | Face px (native) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S2V raw (E2 config) | A | 0.870 | 40 | 0.631 | 0.750 | 0.589 | 12.72 | 15.47 | 0.028 | 25 | 8.29 | 32 | 162.201 | 148.321 | 0.898 | 0.218 | 126 |
| S2V raw (E2 config) | B | 0.478 | 40 | 0.486 | 0.748 | 0.539 | 11.62 | 22.7 | 0.024 | 12.5 | 10.27 | 37.64 | 157.09 | 151.746 | 0.975 | 0.201 | 126 |
| S2V raw (E2 config) | C | 0.565 | 80 | 0.402 | 0.784 | 0.646 | 12.7 | 13.11 | 0.029 | 0.000 | 10.01 | 35.1 | 152.818 | 154.765 | 0.965 | 0.199 | 124 |
| S2V + 1-frame delay | A | 0.957 | 0 | 0.782 | 0.739 | 0.588 | 12.7 | 15.71 | 0.028 | 0.000 | 8.31 | 31.95 | 165.762 | 153.325 | 0.938 | 0.226 | 126 |
| S2V + 1-frame delay | B | 0.913 | 0 | 0.695 | 0.747 | 0.530 | 11.78 | 16.47 | 0.025 | 12.5 | 10.24 | 37.27 | 161.198 | 154.917 | 1.015 | 0.207 | 126 |
| S2V + 1-frame delay | C | 0.783 | 40 | 0.689 | 0.777 | 0.617 | 15.16 | 12.39 | 0.029 | 0.000 | 10.05 | 35.06 | 152.837 | 157.952 | 1.017 | 0.219 | 126 |
| S2V + 2-frame delay (diag, C only) | C | 0.783 | 0 | 0.707 | 0.775 | 0.645 | 18.59 | 12.78 | 0.029 | 0.000 | 10.06 | 34.97 | 153.628 | 158.118 | 1.010 | 0.218 | 126 |
| S2V + MuseTalk (studio lead 3) | A | 0.522 | -40 | 0.551 | 0.670 | 0.493 | 12.88 | 8.65 | 0.016 | 12.5 | 8.22 | 31.49 | 135.605 | 134.22 | 0.662 | 0.172 | 130 |
| S2V + MuseTalk, lead 2 (diag) | A | 0.957 | 0 | 0.699 | 0.672 | 0.498 | 14.71 | 7.49 | 0.017 | 12.5 | 8.21 | 31.5 | 132.4 | 134.341 | 0.678 | 0.168 | 130 |
| LongCat L1b raw | A | 0.087 | 80 | 0.338 | 0.775 | 0.533 | 25.88 | 9.9 | 0.031 | 0.000 | 6.37 | 13.79 | 140.776 | 158.484 | 1.050 | 0.252 | 126 |
| LongCat L1b raw | B | 0.435 | 40 | 0.476 | 0.851 | 0.749 | 20.47 | 11.1 | 0.024 | 12.4 | 6.77 | 17.82 | 137.695 | 158.521 | 1.049 | 0.256 | 122 |
| LongCat L1b raw | C | 0.304 | 80 | 0.351 | 0.820 | 0.716 | 19.99 | 12.79 | 0.026 | 74.4 | 5.65 | 11.49 | 129.612 | 158.19 | 1.055 | 0.260 | 124 |
| LongCat L1b + 1-frame delay (diag) | A | 0.913 | 40 | 0.606 | 0.777 | 0.641 | 24.54 | 10.79 | 0.031 | 0.000 | 6.33 | 13.72 | 140.902 | 157.05 | 1.064 | 0.264 | 126 |
| LongCat L1b + 1-frame delay (diag) | B | 0.913 | 0 | 0.677 | 0.850 | 0.764 | 23.59 | 10.7 | 0.024 | 12.4 | 6.74 | 17.84 | 136.678 | 156.781 | 1.051 | 0.267 | 122 |
| LongCat L1b + 1-frame delay (diag) | C | 0.913 | 40 | 0.651 | 0.821 | 0.727 | 20.63 | 12.36 | 0.026 | 49.6 | 5.65 | 11.34 | 123.304 | 151.979 | 1.032 | 0.263 | 124 |
| LongCat L1b + 2-frame delay | A | 0.870 | 0 | 0.768 | 0.771 | 0.568 | 26.14 | 10.68 | 0.031 | 0.000 | 6.25 | 13.83 | 139.651 | 157.798 | 1.064 | 0.245 | 126 |
| LongCat L1b + 2-frame delay | B | 0.870 | -40 | 0.663 | 0.849 | 0.755 | 22.7 | 10.42 | 0.024 | 12.4 | 6.7 | 17.9 | 136.372 | 158.815 | 1.072 | 0.266 | 122 |
| LongCat L1b + 2-frame delay | C | 0.957 | 0 | 0.785 | 0.828 | 0.700 | 23.04 | 12.76 | 0.026 | 49.6 | 5.59 | 11.06 | 131.409 | 159.855 | 1.089 | 0.272 | 124 |
| LTX X1 raw | A | 0.522 | 40 | 0.385 | 0.692 | 0.569 | 60.47 | 39.81 | 0.024 | 37.2 | 8.55 | 30 | 52.245 | 94.28 | 0.511 | 0.129 | 204 |
| LTX X1 raw | B | 0.043 | 160 | 0.160 | 0.665 | 0.570 | 31.32 | 19.55 | 0.024 | 62 | 9.4 | 23.93 | 46.784 | 86.761 | 0.488 | 0.125 | 210 |
| LTX X1 raw | C | 0.478 | 40 | 0.452 | 0.689 | 0.593 | 39.9 | 14.66 | 0.028 | 62 | 8.99 | 30.01 | 47.677 | 90.311 | 0.498 | 0.129 | 204 |
| LTX X1 best shift (diag) | A | 0.696 | 0 | 0.489 | — | — | 62.55 | 38.85 | 0.024 | 36.9 | 8.49 | 29.86 | 52.051 | 94.235 | 0.515 | 0.131 | 204 |
| LTX X1 best shift (diag) | B | 0.348 | -40 | 0.263 | 0.669 | 0.546 | 29.31 | 19.72 | 0.024 | 49.6 | 8.89 | 23.06 | 47.55 | 88.193 | 0.497 | 0.126 | 210 |
| LTX X1 best shift (diag) | C | 0.565 | -40 | 0.472 | 0.696 | 0.622 | 39.77 | 15.78 | 0.027 | 37.2 | 8.95 | 29.93 | 48.669 | 90.882 | 0.505 | 0.129 | 204 |
| LTX X1 + MuseTalk | A | 0.739 | 0 | 0.495 | 0.662 | 0.549 | 61.85 | 29.19 | 0.015 | 25 | 7.73 | 24.86 | 46.262 | 92.444 | 0.476 | 0.118 | 210 |

### Aggregate over the lines each candidate was scored on (mean / worst)

| Metric | S2V raw (E2 config) (ABC) | S2V + 1-frame delay (ABC) | S2V + 2-frame delay (diag, C only) (C) | S2V + MuseTalk (studio lead 3) (A) | S2V + MuseTalk, lead 2 (diag) (A) | LongCat L1b raw (ABC) | LongCat L1b + 1-frame delay (diag) (ABC) | LongCat L1b + 2-frame delay (ABC) | LTX X1 raw (ABC) | LTX X1 best shift (diag) (ABC) | LTX X1 + MuseTalk (A) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SyncNet conf | 0.638 / 0.478 | 0.884 / 0.783 | 0.783 / 0.783 | 0.522 / 0.522 | 0.957 / 0.957 | 0.275 / 0.087 | 0.913 / 0.913 | 0.899 / 0.870 | 0.348 / 0.043 | 0.536 / 0.348 | 0.739 / 0.739 |
| SyncNet offset ms | 53.333 / 80 | 13.333 / 40 | 0.000 / 0 | -40 / -40 | 0.000 / 0 | 66.667 / 80 | 26.667 / 40 | -13.333 / -40 | 80 / 160 | -26.667 / -40 | 0.000 / 0 |
| Sim in sync | 0.506 / 0.402 | 0.722 / 0.689 | 0.707 / 0.707 | 0.551 / 0.551 | 0.699 / 0.699 | 0.388 / 0.338 | 0.645 / 0.606 | 0.739 / 0.663 | 0.332 / 0.160 | 0.408 / 0.263 | 0.495 / 0.495 |
| Identity mean | 0.761 / 0.748 | 0.754 / 0.739 | 0.775 / 0.775 | 0.670 / 0.670 | 0.672 / 0.672 | 0.815 / 0.775 | 0.816 / 0.777 | 0.816 / 0.771 | 0.682 / 0.665 | 0.682 / 0.669 | 0.662 / 0.662 |
| Identity min | 0.591 / 0.539 | 0.578 / 0.530 | 0.645 / 0.645 | 0.493 / 0.493 | 0.498 / 0.498 | 0.666 / 0.533 | 0.711 / 0.641 | 0.674 / 0.568 | 0.577 / 0.569 | 0.584 / 0.546 | 0.549 / 0.549 |
| Yaw range ° | 12.347 / 11.62 | 13.213 / 11.78 | 18.59 / 18.59 | 12.88 / 12.88 | 14.71 / 14.71 | 22.113 / 19.99 | 22.92 / 20.63 | 23.96 / 22.7 | 43.897 / 31.32 | 43.877 / 29.31 | 61.85 / 61.85 |
| Pitch range ° | 17.093 / 13.11 | 14.857 / 12.39 | 12.78 / 12.78 | 8.65 / 8.65 | 7.49 / 7.49 | 11.263 / 9.9 | 11.283 / 10.7 | 11.287 / 10.42 | 24.673 / 14.66 | 24.783 / 15.78 | 29.19 / 29.19 |
| Mouth activity | 0.027 / 0.024 | 0.027 / 0.025 | 0.029 / 0.029 | 0.016 / 0.016 | 0.017 / 0.017 | 0.027 / 0.024 | 0.027 / 0.024 | 0.027 / 0.024 | 0.025 / 0.024 | 0.025 / 0.024 | 0.015 / 0.015 |
| Blinks /min | 12.5 / 0.000 | 4.167 / 0.000 | 0.000 / 0.000 | 12.5 / 12.5 | 12.5 / 12.5 | 28.933 / 0.000 | 20.667 / 0.000 | 20.667 / 0.000 | 53.733 / 37.2 | 41.233 / 36.9 | 25 / 25 |
| Body mean px/s | 9.523 / 8.29 | 9.533 / 8.31 | 10.06 / 10.06 | 8.22 / 8.22 | 8.21 / 8.21 | 6.263 / 5.65 | 6.24 / 5.65 | 6.18 / 5.59 | 8.98 / 8.55 | 8.777 / 8.49 | 7.73 / 7.73 |
| Body p95 px/s | 34.913 / 32 | 34.76 / 31.95 | 34.97 / 34.97 | 31.49 / 31.49 | 31.5 / 31.5 | 14.367 / 11.49 | 14.3 / 11.34 | 14.263 / 11.06 | 27.98 / 23.93 | 27.617 / 23.06 | 24.86 / 24.86 |
| Face sharpness | 157.37 / 152.818 | 159.932 / 152.837 | 153.628 / 153.628 | 135.605 / 135.605 | 132.4 / 132.4 | 136.028 / 129.612 | 133.628 / 123.304 | 135.811 / 131.409 | 48.902 / 46.784 | 49.423 / 47.55 | 46.262 / 46.262 |
| Frame sharpness | 151.611 / 148.321 | 155.398 / 153.325 | 158.118 / 158.118 | 134.22 / 134.22 | 134.341 / 134.341 | 158.398 / 158.19 | 155.27 / 151.979 | 158.823 / 157.798 | 90.451 / 86.761 | 91.103 / 88.193 | 92.444 / 92.444 |
| Noise σ | 0.946 / 0.975 | 0.990 / 1.017 | 1.010 / 1.010 | 0.662 / 0.662 | 0.678 / 0.678 | 1.051 / 1.055 | 1.049 / 1.064 | 1.075 / 1.089 | 0.499 / 0.511 | 0.506 / 0.515 | 0.476 / 0.476 |
| Flicker | 0.206 / 0.218 | 0.217 / 0.226 | 0.218 / 0.218 | 0.172 / 0.172 | 0.168 / 0.168 | 0.256 / 0.260 | 0.265 / 0.267 | 0.261 / 0.272 | 0.128 / 0.129 | 0.129 / 0.131 | 0.118 / 0.118 |
| Face px (native) | 125.333 / 124 | 126 / 126 | 126 / 126 | 130 / 130 | 130 / 130 | 124 / 122 | 124 / 122 | 124 / 122 | 206 / 204 | 206 / 204 | 210 / 210 |
