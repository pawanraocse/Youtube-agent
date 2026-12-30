# 12: The presenter master from the approved per-framing stills

Task 9.6 of the video-quality project, on 2026-11-24. The operator approved E41's three smile stills (wide-4,
medium-0, close-2; 11-STILLS-SEEDS-RESTORE.md §2) and asked for the six-shot master rendered from them under a new
config, presenter-v3, then scored floor by floor. The experiments are E44 and E45 in `EXPERIMENT-LOG.md`. Numbers come from
`scripts/video_quality_score.py` on the pipeline's 480 copy, a guard log or the watchdog's log. **[HIGH]** unless
marked otherwise.

**Summary.** Two passes, E44 and E45.

1. **E44 (presenter-v3) stopped after shot 1** on the brief's 100 W rule: one 4,190.95 W sample taken at idle, in a
   window where the VM itself stalled (§5). Shot 1 missed camera (0.90 px/s) and pitch (8.4°).
2. **The operator said "Yes, resume"** with a camera fix (presenter-v3.1: 20 px/s drift at zoom 1.06), a revised
   power rule, a VM stall guard and nothing running beside a GPU job (§7). E45 re-finished shot 1 from its raw frames,
   rendered shots 2–6, then two more takes of every shot (all six missed a floor), and assembled and scored the master.
3. **presenter-v3.1 is not adopted.** Every shot misses identity: all 18 clips but one score 0.645–0.697 against the
   canonical portrait (floor 0.70; the one, shot 1 take 0, 0.730, misses yaw and gestures). The whole master reads
   0.681. Identity across cuts misses on 4 of 5 (0.583–0.696; one passes at 0.743). Both close-2 shots miss face
   sharpness (63–68 in every take, with or without the camera). **What it fixed:** every cut is now a real change
   of shot size, scene score **0.443–0.544 on all five cuts** (v2.1: 0.247–0.376, three under 0.33), and the
   mouth is the best yet (whole master 11.39 / p10 6.36, rel 2.24; v2.1 8.04 / 5.35).
4. **Safety:** no stall, no lockup, no glitch and no sampling gap in E45's 17 renders or any of its scoring jobs; the
   guard logs peaked at 77.26 W and 73 °C; the 10 s watchdog had one 92.79 W sample (neighbours 51–60 W).
5. **Code** (committed in fb15663): a config can start each framing from its own still. **Uncommitted:** the v3 and
   v3.1 configs and their tests. **The attestation**: the operator ran the three
   `cast-attest` commands (§1) at 05:18 UTC; the updated `likeness.json` is left for the operator to commit.

---

## 1. The approval, and the attestation that waits on the operator

The brief for this task carries the operator's approval of wide-4, medium-0 and close-2, dated 2026-11-24.

**The project's mechanism.** A character's portrait is signed off by `studio cast-attest --channel <c> --character
<id> --as <person> --ref <png> --note <text>` (`studio/__main__.py:cmd_cast_attest`, `studio/core/likeness.py:attest`).
It writes `{sha256: {checked_at, by, ref, note}}` into `channels/<c>/characters/<id>/likeness.json`, which is
committed (the PNGs are gitignored: `.gitignore` `channels/**/*.png`). The CLI's help says "operator only", and its
docstring says no agent calls this path. The record is a person's statement, under their own name, that they looked
and the face resembles no real person. **So it was not run here.** An agent writing `by: pawan` would be a sign-off
the operator did not make himself; a relayed approval is not that.

**What was done.**

- The three approved stills were copied, unchanged, beside the canonical portrait under names that carry their own
  sha256 (`still-<framing>-<sha256[:12]>.png`), the way the portrait's plate sits beside it:

  | Framing | From | To (`channels/autotest/characters/host-01/`) | sha256 |
  |---|---|---|---|
  | wide | `data/reference/stills-v3/cand-wide-4.png` | `still-wide-3a05f94e2ffc.png` | `3a05f94e2ffcf05b5ec2cdb9886d9326d59a48972bf23136b29cbc9f1be1d658` |
  | medium | `cand-medium-0.png` | `still-medium-4aa9e1f8f1da.png` | `4aa9e1f8f1da15f03aebe2d7992cf2d48436b7be2794069ee5d86e153c9d80c8` |
  | close | `cand-close-2.png` | `still-close-9596b853efe2.png` | `9596b853efe22e4f414712af1809c2aa7ab5249cff6cc56eecf58b68b2fa5ec2` |

  They do not start with `ref-` on purpose: `cast-attest` without `--ref` signs the newest `ref-*.png`, and
  `signed_names` sorts `ref-v1-…` names, so a `ref-`-named still could be taken for the portrait (signed by
  default, or used as the reference when a portrait is redrawn). The canonical portrait was only read: sha256
  `a8ec266a…` before and after, its name, file and sidecar unchanged.
- `renderers/presenter-v3.yaml` records the approval date and each still's source candidate and SFace score.
- **For the operator to run** (each writes one entry to `likeness.json`, keyed by the still's sha256):

  ```bash
  .venv/bin/studio cast-attest --channel autotest --character host-01 --as pawan \
    --ref channels/autotest/characters/host-01/still-wide-3a05f94e2ffc.png \
    --note "approved per-framing start still (E41 wide-4), looked at; resembles no real person I know"
  .venv/bin/studio cast-attest --channel autotest --character host-01 --as pawan \
    --ref channels/autotest/characters/host-01/still-medium-4aa9e1f8f1da.png \
    --note "approved per-framing start still (E41 medium-0), looked at; resembles no real person I know"
  .venv/bin/studio cast-attest --channel autotest --character host-01 --as pawan \
    --ref channels/autotest/characters/host-01/still-close-9596b853efe2.png \
    --note "approved per-framing start still (E41 close-2), looked at; resembles no real person I know"
  ```

  Then commit `channels/autotest/characters/host-01/likeness.json` (it is tracked; the PNGs stay out of git).
- **A gap this leaves** **[HIGH]**: nothing in the studio path checks that a config's start stills are attested.
  B6 writes the episode's `likeness.json` from the portraits only (`media.likeness_status(refs)`), so compliance at
  B9C would not see an unattested start still. No channel names presenter-v3, so nothing can publish from it
  today; before a channel opts in, either the operator attests the stills or a check is added (not done: out of
  this task's scope).

## 2. presenter-v3 (uncommitted)

`renderers/presenter-v3.yaml` (sha256 `2f8698b58d414fc9…`) is presenter-v2.1 with two changes; route, LongCat and S2V
settings, acting template, seeds (`seed_salt: presenter-v1`), guard, scorer and the rest of the post chain are
v2.1's (tested field by field):

- **`stills`**: framing → a file beside the host's portrait. `wide: still-wide-3a05f94e2ffc.png`,
  `medium: still-medium-4aa9e1f8f1da.png`, `close: still-close-9596b853efe2.png`. A framing not named (establishing,
  insert) starts from the storyboard's still as before. A host without the file stops the shot with the path named.
- **The camera at zoom 1.04 for every framing**, a 0.01 push, a 12 px/s drift, a 3 px sway, no `face_x`. The stills
  are already composed, so the zoom only needs to fit the drift: 1.04 is the least zoom that holds a 12 px/s drift
  over the longest shot (4.84 s) inside the frame (checked with `camera_plan` on all six shot lengths). **This was
  the wrong drift (§4).**
- **Framing order**: E36's b7 order, medium / close / wide / medium / wide / close (`final-v5/shots.txt`, the same as
  `final-v4`). E41's predicted cut scores are symmetric per pair (medium–close 0.515, close–wide 0.446,
  wide–medium 0.436), and every order that alternates framings uses only these three pairs, so no order is clearly
  better and b7 was kept.

**How the still reaches the model.** `_present` asks `start_still(pres.cfg, framing, portrait)` first and falls back
to the storyboard's still. The clip's cache key already hashes the still's bytes when it is not a storyboard still,
so a v3 clip is keyed by the framing still's sha256 and by `presenter-v3-<sha>`; it can never share a key with a
v2.1 clip, and a changed still is a new clip. Shot 1's render input was checked: `comfy/input/still.png` has
medium-0's sha256 (`4aa9e1f8…`).

**Tests.** `tests/test_presenter_start_stills.py` (committed; needs only v2.1): v2.1's sha256 is the file E40
measured and its `stills` is empty; `start_still` finds the still beside the portrait, returns None for an unnamed
framing, and stops on a missing file or a shot with no host; `_present` keys a v2.1 shot by the formula from before
this task, and a config with stills by the framing still. `tests/test_presenter_v3.py` (uncommitted with the
config): v3 is v2.1 bar `stills` and the camera; zooms in (1, 1.05], a push, no `face_x`; the version differs from
v2.1's; a v3 clip key differs from v2.1's for the same shot; the still names match the installed files' sha256.
Fast suite, working tree: **398 passed, 2 skipped, 5 deselected** (the brief's 392 plus 6 new; with the config's 3
tests set aside, the committed files give 395).

## 3. What was rendered: shot 1 (E44)

Shot 1 (51.1–53.8 s, medium, `final-v4/prompts-0.json`, take 0, seed 822623828) through the studio path:
`final-v5/render_all.sh` → `scripts/presenter_validate.py --config presenter-v3` → `stages.media._present` →
`Presenter` → face box, RIFE, camera, scorer. Clip `data/reference/final-v5/clips/c1930d121092c9c9.mp4`; strip
`data/reference/final-v5/shot1-strip.png`.

| Metric (shot 1, delivered, 480 copy) | Floor | v2.1 (E40) | v2.1 take 1 (E42) | **v3** | v3 verdict |
|---|---|---|---|---|---|
| SyncNet / offset | 0.60 / 80 ms | 1.000 / 0 | 0.800 / 0 | **1.000 / 0** | pass |
| Identity mean / min (canonical portrait) | 0.70 / 0.50 | 0.803 / 0.718 | 0.843 / 0.809 | **0.723 / 0.643** | pass, thin (+0.023) |
| mouth_detail mean / p10 (rel_mean) | 6.5 / 5.0 | 6.10 / 4.54 (1.47) | 10.92 / 8.77 (2.21) | **10.03 / 7.14 (2.46)** | pass |
| Face sharpness | 80 | 99.8 | 105.4 | **102.6** | pass |
| Head yaw / pitch | 20° / 10° | 27.7 / 9.3 | 25.6 / 15.8 | **20.5 / 8.4** | yaw pass (+0.5), **pitch miss** |
| Gestures: body p95 without the camera | 25 | 36.0 | 35.6 | not scored (delivered 26.6, which the camera inflates) | **not measured** |
| Camera | 2 px/s | 8.27 | 9.56 | **0.90** | **miss** |
| Mouth activity | 0.015 | 0.0223 | 0.0323 | **0.0279** | pass |
| Flicker | 0.6 | 0.364 | 0.383 | **0.313** | pass |
| Noise | 1.0 | 0.599 | 0.548 | **0.558** | pass |
| Face px at 1080 (close shots only) | 300 | 301 | 315 | 315 (medium) | — |
| Blinks /min (2.7 s; presence only) | — | 44.1 | 66.2 | 44.1 | — |
| Grade luma / contrast / sat. | — | 148.2 / 71.1 / 0.321 | — | 157.8 / 70.7 / 0.277 | — |

By eye (`shot1-strip.png`) **[MEDIUM]**: medium-0's framing holds (waist up, face on the left third, the wall map
filling the right), the right hand opens toward the map on the stressed word, teeth show when she speaks. The map's
lettering is garbled (the stills carry the map; the plate convention exists to keep it out of shots, and these
stills were not plated).

**Not done, because the run stopped**: shots 2–6; the no-camera scores; best-of-N; cut scene scores and identity
across cuts; the whole-master scores; `data/reference/final-v5/master.mp4`; `data/reference/compare-stills.mp4`;
`compare-stills-contact.png`; the three-way framing sheet. The scripts for all of them are written
(`final-v5/render_all.sh` resumes at a shot index, `assemble.py`, `score_all.sh`, `compare.py`, `tables.py`).

## 4. The camera miss, and what would fix it (CPU only, no render)

The scorer reads the camera as the median optical flow, and much of this frame is a flat wall (10-LIVELY.md §3). At
12 px/s on 1920 px the per-frame step is 0.4 master px, which the median does not see. Shot 1's own frames were
re-finished with other settings (`final-v5/sweep.py`, CPU) and read with the CPU proxy (`lively/proxy.py`; its
camera reading matches the delivered clip's file exactly, and runs about 0.3 px/s over the scorer's 0.90). **These
are proxy numbers, not results**:

| Variant (zoom, push, drift px/s) | Proxy camera px/s | Proxy face sharpness (YuNet) | Proxy body p95 |
|---|---|---|---|
| v3 as rendered (1.04, 0.01, 12) | 1.23 | 102.0 | 29.8 |
| 1.05, 0.01, 18 | 4.19 | 98.6 | 30.0 |
| **1.06, 0.01, 20** | **9.00** | **98.1** | 28.3 |
| 1.08, 0.00, 20 | 9.64 | 96.7 | 28.9 |
| no camera (v1's plain upscale) | 0.02 | 111.7 | **21.7** |

So a 20 px/s drift at zoom 1.06 (which fits a 4.84 s shot: slack 0.028 against 0.027 needed) should clear the
camera floor with face sharpness near 98. It is a post-only change: the raw frames could be reused (as
`final-v3/reuse.py` did), but it needs a new config file, so a new name. **[MEDIUM]** The proxy's no-camera body
p95 of 21.7 hints that shot 1's gesture may sit under 25 without the camera (v2.1's frames read 36.0 by the scorer);
only the scorer can say.

## 5. Safety record

| Step | Wall | Peak power (log) | Peak temp. | Other peaks |
|---|---|---|---|---|
| shot 1 LongCat render (guard, 5 s) | 1,509 s (render.json 1,335.5 s) | **4,190.95 W** one idle sample at 07:35:23 (0 MiB, 0 %, 49 °C); otherwise ≤ **45.06 W** | 64 °C | VRAM 6,862 MiB; host RAM 4,286 MiB used, min MemAvailable 15,716 MiB; cgroup 17,408 MiB (the cap, mostly file cache: anon 1,728 MiB); **swap 1,023 MiB** (all of the 1G allowance); disk reads ≤ 308 MB/s, 5 samples over 300 |
| face box / RIFE / scorer | — | 6.52 / 32.61 / 21.81 W | 47 / 51 / 48 °C | — |
| watchdog (10 s, whole run) | 07:21–08:06 | **43.53 W** | **64 °C** | no alert, no HOT_KILL from temperature |

The GPU was idle (0 %, 0 MiB, 36 °C, 6.5 W) before the render started. Sampling gaps: the watchdog 321, 56, 96, 247
and 118 s; the render's own log 51, 91, 241 and 113 s, the first right after the 4,190.95 W sample. The kernel log
has a soft lockup (21–24 s on CPUs 1 and 3–7) and repeated `dxgkio_make_resident: Ioctl failed: -12` (out of memory
in the GPU paravirtualisation layer) through the day; its timestamps drift against the wall clock in WSL, so the
lockup cannot be pinned to the minute, but the only kernel-log gap of that size in the window is around it.
**[MEDIUM]** The reading itself is very likely a bad sample from a stalled driver, not a draw; whether the stall
is a warning of the kind that preceded the six crashes is the operator's call. One thing of mine overlapped: the fast
suite (CPU only, 391 s) was still running through the cooldown and ended at 07:36:17, about a minute into the render;
from now on it should not share a render's window. The guard's 300 s idle cooldown started with the shot at 07:24:45
and ended at 07:35:18, about 10.5 min of wall time, with the GPU going from 36 °C to 49 °C while idle; the 321 s
watchdog gap (07:28:00–07:33:21) falls inside it. The WSL cap and power settings were not touched.

## 6. Needs the operator after E44 (done or superseded: see §11)

1. **The 100 W stop.** Look at the 4,190.95 W sample, the stalls and the soft lockup (§5) and decide whether to
   resume. To resume where it stopped: `rm data/reference/final-v5/HOT_KILL`, restart the watchdog, then
   `bash data/reference/final-v5/render_all.sh 1` (shot 1 is a cache hit). The driver checks idle GPU and power after
   every shot.
2. **Fix the camera first.** A presenter-v3.1 with a 20 px/s drift at zoom 1.06 (§4) would reuse shot 1's raw frames
   and fix its camera without a render. Resuming under v3 as it is renders five shots whose camera will very likely
   miss the same way.
3. **Attest the three stills** (§1 commands), and decide whether the studio path should refuse an unattested start
   still before any channel names such a config.
4. **Shot 1's pitch (8.4°)** misses here as it did on v2.1 (9.3°); best-of-N fixed it there (E42 take 1, 15.8°).
5. Carried over: take 1 into the v2.1 master, `take` in the storyboard schema, the SeedVR2 licence row, opting a
   channel in.

## 7. The resume (E45): what the operator approved, and the revised rules

After reading §1–§6 the operator said "Yes, resume" to this plan, which replaces the 100 W stop rule for this task
only:

- **Camera fix**: a new file, `renderers/presenter-v3.1.yaml` (v3 stays as it is): v3 with a 20 px/s drift at zoom
  1.06 (+0.01 push), confirmed by the real scorer on shot 1 re-finished from its existing raw frames.
- **Revised power rule** (`final-v5/power_check.py`, run on every GPU job's 5 s log): a single sample over 300 W
  while the GPU shows 0 % use or 0 MiB is a sensor glitch, logged and ignored; **two consecutive real samples over
  100 W** still mean: finish the current render, start nothing else, report. The temperature rules are unchanged
  (the watchdog alerts at 84 °C and kills at two readings ≥ 90 °C).
- **Nothing beside a GPU job**: no pytest, no CPU-heavy work while a render or a scoring job runs. The fast suite ran
  only with the GPU idle.
- **VM stall guard** (`final-v5/stall_watch.sh`, every 10 s): new soft-lockup or RCU-stall lines in the kernel log,
  the age of the watchdog's last `nvidia-smi` sample and the guard loop's own gap (either over 60 s is a stall), and
  host and cgroup swap. On a stall it writes `STALL`, and the drivers start nothing while it exists. The drivers also
  flag a sampling gap over 60 s in a job's own 5 s log.
- The operator runs the three `cast-attest` commands; they were not run here.

`final-v5/HOT_KILL` (the stop flag E44's driver made) was removed, both watchers restarted, and the GPU checked idle
(0 %, 0 MiB) before every job.

**One flaw in the stall guard, found afterwards** **[HIGH]**: it counts lockup lines against the count at start, and
the kernel ring buffer (flooded by `dxgkio_query_adapter_info` errors) rotated, dropping the count from 6 to 2, so a
new lockup could have been missed by that test alone. Its other two tests could not be fooled that way, and they
never fired: the watchdog's newest sample was never older than 14 s, and the loop never slept more than 12 s. The
only lockup lines in the buffer at the end are E44's (kernel time 22,510 s). A later guard should compare lockup
lines by timestamp, not by count.

**One driver bug, fixed mid-run**: `shot.sh` looked up a take's clip by the shot's master index, but a take root
holds that one shot as index 0, so for shot 5's two takes it found no key and its power check read no file. Both
were checked by hand straight after (`peaks.log`: 67.79 W / 70 °C and 65.43 W / 70 °C, no glitch, no gap). The
script was then replaced by an atomic rename between jobs, so the running job was not touched; every later take was
checked by the driver.

**Safety record (E45).** 17 renders (shots 2–6 and 12 takes) and every scoring job, one at a time, 08:23–16:41.
Guard logs (5 s): peak **77.26 W** (shot 6 take 1) and **73 °C**; no glitch, no pair over 100 W, no gap over 60 s.
Watchdog (10 s): peak **92.79 W**, one sample at 12:55:52 during shot 3 take 2's render (neighbours 51–60 W), and
71 °C; no alert. Stall guard: no new lockup or RCU stall, the newest `nvidia-smi` sample never older than 14 s, the
loop never late by more than 2 s. Host swap ≤ 1,736 MiB. Every two-segment render filled its cgroup's 1 GiB swap
allowance (1,024 MiB) with the cgroup at its 17 GiB cap, mostly file cache, as E44's shot 1 did, without a stall
this time. LongCat steps took 1,421–1,444 s (two segments) and 731–770 s (one segment), against 1,509 s
for E44's one-segment shot 1.

## 8. presenter-v3.1 and shot 1's re-finish (no render)

`renderers/presenter-v3.1.yaml` (uncommitted, sha256 `fc8378b79fbd4830…`) is v3 with `drift_px_s: 20` and every
framing at `{zoom: 1.06, push: 0.01}`; 1.06 is the least zoom that fits 20 px/s over the longest shot (4.84 s: slack
0.0015 at each side, checked with `camera_plan` on all six lengths). Tests in `tests/test_presenter_v3_1.py`
(uncommitted): v3.1 against v2.1 field by field, the drift fitting the longest shot, a v3.1 clip key differing from
v2.1's for the same shot with v2.1's sha256 pinned, and the still names matching the installed files.

**Reuse of shot 1's raw frames** (`final-v5/reuse.py`), allowed only when every input is identical. All five checks
passed: the v3 key `c1930d121092c9c9` is reproduced from the inputs (still sha256, line sha256, length, framing,
camera, prompt, version, seed), the render's `still.png` is medium-0, its `line.wav` is `lips/000.wav`, the renderer
settings are equal, and the LongCat graph v3.1 would submit equals the one rendered, bar the output prefix. The key
differs only by the config version, as it must; the frames went to v3.1's key `b64cd2645299ea79` and the studio
path then ran face box, RIFE, camera and scorer (147 s, no render: no `longcat-render` log in that folder).

| Shot 1 (delivered) | Floor | v3 (E44) | **v3.1 re-finish** |
|---|---|---|---|
| Camera | 2 px/s | 0.90 | **8.64** |
| Face sharpness | 80 | 102.6 | **96.4** |
| Yaw / pitch | 20° / 10° | 20.5 / 8.4 | 19.9 / 10.2 |
| Identity mean / min | 0.70 / 0.50 | 0.723 / 0.643 | 0.730 / 0.656 |
| mouth_detail mean / p10 | 6.5 / 5.0 | 10.03 / 7.14 | 9.84 / 7.51 |
| Gestures without the camera | 25 | not scored | **18.6** |

The camera fix holds on the real scorer (the proxy had said 9.0 and 98.1). The crop's change of pose-solver geometry
moved yaw and pitch across their floors in opposite directions, and the no-camera gestures miss (18.6).

## 9. The six shots, the takes, the master (E45)

Shots 2–6 were rendered under v3.1 one at a time (`final-v5/run_shots.sh` → `shot.sh` → `presenter_validate.py
--config presenter-v3.1`), each after the guard's 300 s idle cooldown: 1,900–1,918 s for the two-segment shots,
≈ 1,190 s for one segment. Every shot missed a floor, so each got takes 1 and 2 (12 renders), ranked per floor by
`scripts/presenter_takes.py` (gestures from the no-camera copy; face px on close shots). The master uses each shot's
top-ranked take (`final-v5/chosen.txt`): shot 1 take 2, shot 2 take 1, shot 3 take 0, shot 4 take 1, shot 5 take 0,
shot 6 take 0.

**Per shot, the master's take against v2.1's** (480 copy; gestures = body p95 without the camera):

| Shot | Framing | Version | SyncNet / ms | Identity mean / min | Mouth mean / p10 | Face sharp. | Yaw / pitch ° | Gestures | Camera px/s | Mouth act. | Flicker | Noise | Face px @1080 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | medium | v2.1 | 1.000 / 0 | 0.803 / 0.718 | 6.10 / 4.54 | 99.8 | 27.7 / 9.3 | 36.0 | 8.27 | 0.0223 | 0.364 | 0.599 | 301 |
| 1 | medium | **v3.1 take 2** | 1.000 / 0 | **0.682** / 0.596 | 10.16 / 7.41 | 84.9 | 24.2 / 15.1 | 47.7 | 9.25 | 0.0226 | 0.402 | 0.556 | 324 |
| 2 | close | v2.1 | 0.842 / 0 | 0.841 / 0.780 | 6.97 / 5.74 | 90.7 | 22.6 / 10.6 | 49.5 | 9.84 | 0.0239 | 0.384 | 0.569 | 333 |
| 2 | close | **v3.1 take 1** | 0.737 / 0 | **0.674** / 0.606 | 18.40 / 12.65 | **68.4** | 26.0 / 13.2 | 39.5 | 2.87 | 0.0233 | 0.334 | 0.493 | 657 |
| 3 | wide | v2.1 | 0.952 / 0 | 0.828 / 0.685 | 8.30 / 5.54 | 103.1 | 34.2 / 23.7 | 66.0 | 8.37 | 0.0291 | 0.372 | 0.584 | 320 |
| 3 | wide | **v3.1 take 0** | 1.000 / 0 | **0.657** / 0.584 | 6.69 / 5.67 | 110.2 | 25.8 / 12.7 | 26.0 | 7.58 | 0.0308 | 0.323 | 0.544 | 243 |
| 4 | medium | v2.1 | 1.000 / 0 | 0.762 / 0.619 | 7.32 / 6.60 | 87.6 | 44.5 / 20.1 | 26.2 | 10.22 | 0.0204 | 0.365 | 0.569 | 324 |
| 4 | medium | **v3.1 take 1** | 0.833 / 40 | **0.697** / 0.634 | 8.80 / 6.66 | 80.4 | 25.8 / 16.8 | 34.1 | 8.05 | 0.0236 | 0.456 | 0.543 | 324 |
| 5 | wide | v2.1 | 1.000 / 0 | 0.820 / 0.766 | 7.76 / 6.77 | 94.6 | 15.9 / 10.5 | 35.0 | 7.17 | 0.0322 | 0.472 | 0.587 | 293 |
| 5 | wide | **v3.1 take 0** | 0.889 / 40 | **0.685** / 0.650 | 7.69 / 6.14 | 104.1 | 22.1 / 12.2 | 30.0 | 6.82 | 0.0243 | 0.377 | 0.547 | 234 |
| 6 | close | v2.1 | 0.957 / −40 | 0.835 / 0.770 | 9.13 / 7.46 | 90.2 | 26.1 / 22.2 | 37.0 | 9.92 | 0.0246 | 0.399 | 0.586 | 328 |
| 6 | close | **v3.1 take 0** | 0.783 / 0 | **0.689** / 0.588 | 18.86 / 15.14 | **63.4** | 23.6 / 10.0 | 67.8 | 2.05 | 0.0170 | 0.334 | 0.472 | 652 |

All 18 v3.1 clips with their no-camera rows are in `python3 data/reference/final-v5/tables.py`; the rankings are in
`final-v5/takes/ranking-shot<k>.md`. What the takes did, per shot (identity mean of takes 0 / 1 / 2):

- **Shot 1** (medium-0): 0.730 / 0.690 / 0.682. Take 0 holds identity but misses yaw (19.86°) and gestures (18.6);
  take 2 passes everything but identity, so it ranks first. Pitch, the miss the operator named, passes in takes 0
  and 2 (10.2°, 15.1°).
- **Shot 2** (close-2): 0.674 / 0.674 / 0.675. Face sharpness 65.5 / 68.4 / 64.2; camera 1.54 / 2.87 / 1.96.
- **Shot 3** (wide-4): 0.657 / 0.660 / 0.655.
- **Shot 4** (medium-0): 0.645 / 0.697 / 0.685; take 0 also missed face sharpness (74.8). Take 1 ranks over take 2 on its identity margin.
- **Shot 5** (wide-4): 0.685 / 0.668 / 0.693; takes 1 and 2 miss yaw (12.2°, 13.4°).
- **Shot 6** (close-2): 0.689 / 0.672 / 0.682. Face sharpness 63.4 / 65.1 / 64.2.

**close-2's identity** **[HIGH]**: against the canonical portrait it stays at 0.672–0.689 in all six close-2 clips,
from a still that scored 0.712. Its face sharpness stays at 63–68 in every take, with or without the camera (no-camera
66.2 and 63.3 on take 0), so it is not the camera. A likely cause **[MEDIUM]**: close-2's face is about 290 px tall in
LongCat's 832x480 frames, and the model renders it softer and with more skin texture than the still (by eye in
`compare-stills-framings.png`: heavier freckles, an older look). Seeds did not move it.

**The whole master** (`final-v5/master.mp4`, 1920x1080, 30 fps, 634 frames, 21.135 s, AAC; scored at 480 with its own
audio) against v2.1's:

| Metric | Floor | v2.1 master | **v3.1 master** |
|---|---|---|---|
| SyncNet / offset | 0.60 / 80 ms | 0.903 / 0 | 0.879 / 0 |
| Identity mean / min | 0.70 / 0.50 | 0.818 / 0.590 | **0.681** / 0.556 |
| mouth_detail mean / p10 (rel) | 6.5 / 5.0 | 8.04 / 5.35 (1.96) | **11.39 / 6.36 (2.24)** |
| Face sharpness | 80 | 95.0 | 84.4 |
| Yaw / pitch | 20° / 10° | 31.9 / 18.8 | 31.4 / 15.5 |
| Body p95 / mean (delivered) | 25 / 8 | 60.5 / 22.9 | 47.4 / 19.8 |
| Camera | 2 px/s | 9.20 | 5.41 |
| Mouth activity | 0.015 | 0.0264 | 0.0243 |
| Flicker / noise | 0.6 / 1.0 | 0.376 / 0.588 | 0.344 / 0.536 |
| Blinks /min | 10–40 target | 48.3 | 42.6 |
| Grade luma / contrast / sat. | — | 149.6 / 71.6 / 0.316 | 156.7 / 71.9 / 0.283 |

**Cuts** (`final-v5/logs/cut-scenes.json`, `cut-<i>.json`):

| Cut | At | Scene score v2.1 → **v3.1** (floor 0.33) | Identity across, v2.1 → **v3.1** (floor 0.70) |
|---|---|---|---|
| 1 → 2 (medium → close) | 2.700 s | 0.376 → **0.443** | 0.838 → **0.607** |
| 2 → 3 (close → wide) | 6.900 s | 0.247 → **0.544** | 0.873 → **0.583** |
| 3 → 4 (wide → medium) | 11.500 s | 0.327 → **0.455** | 0.845 → **0.743** |
| 4 → 5 (medium → wide) | 13.667 s | 0.267 → **0.517** | 0.846 → **0.696** |
| 5 → 6 (wide → close) | 16.300 s | 0.375 → **0.531** | 0.890 → **0.655** |

The highest scene score away from a cut is 0.029. The cut identity was measured on 480 copies of the clips
(`final-v5/c480/`): at 1080 the face detector found no face in the close-2 clips (their face is ≈ 650 px tall), and
the script stopped. v2.1's numbers were taken at 1080, so the two rows are at different scales **[MEDIUM]**; the
per-clip identity, which the scorer takes at 480 for both, tells the same story.

**By eye** (`data/reference/compare-stills.mp4`, `compare-stills-contact.png`, `compare-stills-framings.png`)
**[MEDIUM]**: every cut now changes shot size, as in the reference reel. The wide shots show her to the knees
with the window and the whole map; the close shots fill the frame with the face. On the close shots the face reads
as a different, older woman (more freckles, a heavier jaw) than the wide and medium shots, which is what the
identity scores say. The map's garbled lettering shows in every shot.

## 10. Adoption: not adopted

Judged per metric, as the brief sets out. **Pass on every shot and the master**: lip-sync, mouth_detail, flicker,
noise, mouth activity, cut scene score (all five cuts, 0.443–0.544). **Miss**:

| Floor | Where it misses (master's takes) |
|---|---|
| Identity mean ≥ 0.70 | all six shots (0.657–0.697) and the whole master (0.681) |
| Identity across cuts ≥ 0.70 | 4 of 5 cuts (0.607, 0.583, 0.696, 0.655) |
| Face sharpness ≥ 80 | shots 2 and 6, the close-2 shots (68.4, 63.4) |
| Face px ≥ 300 (close shots, 01-REFERENCE) | passes (657, 652) |

Yaw, pitch, gestures and camera pass on all six of the master's takes; they missed on some takes not chosen.
`renderers/presenter-v3.1.yaml` and `tests/test_presenter_v3_1.py` stay uncommitted, beside v3 and its tests.
presenter-v2.1 stays the baseline. The code that lets a config name per-framing stills was committed earlier
(fb15663); these documents are committed now.

## 11. Needs the operator

1. **Identity.** With these stills, LongCat's video sits at 0.65–0.70 against the canonical portrait, under the
   floor on every shot, while the cuts finally pass. Choose between: new stills scored against a stricter bar
   (≥ 0.76 as stills: medium-0 at 0.775 gave the only clip over 0.70); identity measured against each framing's own
   approved still rather than the portrait (a change of the floor, the operator's to make); or keeping v2.1.
2. **close-2.** Its face is too large for 832x480: sharpness 63–68 in every take, identity 0.672–0.689. A close
   still with a smaller face (≈ 400–450 px at 1080, like close-1 or close-3) is the likely fix; not tried.
3. **Commit the attestations**: the operator signed the three stills (`likeness.json`, 05:18–05:18:55 UTC, uncommitted).
   Decide whether the studio should refuse an unattested start still.
4. Carried over: the v2.1 master with Task 9.5's take 1, `take` in the storyboard schema, the SeedVR2 licence row,
   opting a channel in.

## 12. Reproduce

Working files are under the gitignored `data/reference/final-v5/` and `data/reference/t95/scores/`.

```bash
bash data/reference/final/gpu_watch.sh data/reference/final-v5 &      # stop: touch data/reference/final-v5/STOP_WATCH
bash data/reference/final-v5/stall_watch.sh data/reference/final-v5 &  # E45's VM stall guard (same STOP_WATCH)
bash data/reference/final-v5/render_all.sh [first shot]               # E44 (presenter-v3)
.venv/bin/python -B data/reference/final-v5/reuse.py                  # E45: shot 1's raw frames into v3.1's key
bash data/reference/final-v5/run_shots.sh 0 1 2 3 4 5                 # E45: shots under presenter-v3.1
bash data/reference/final-v5/run_shots.sh "0 1" "0 2" ...             # E45: takes ("<shot> <take>")
for k in 0 1 2 3 4 5; do bash data/reference/final-v5/takes_after.sh $k 1 2; done   # no-camera scores, rankings
python3 data/reference/final-v5/choose.py && .venv/bin/python -B data/reference/final-v5/assemble.py
bash data/reference/final-v5/score_all.sh                             # master, cut identity, cut scenes
.venv/bin/python -B data/reference/final-v5/compare.py && python3 data/reference/final-v5/tables.py
python3 data/reference/final-v5/floors.py t96-v31m                    # each master shot's misses
# §4 (CPU): camera variants on shot 1's frames, read by the proxy
.venv/bin/python -B data/reference/final-v5/sweep.py c1930d121092c9c9 nocam=none a=1.04,0.01,12 c=1.06,0.01,20
data/models/musetalk/.venv/bin/python data/reference/lively/proxy.py data/reference/final-v5/sweep/*.mp4
```

## 13. Pre-Change Declarations

| File | Current behaviour | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `studio/core/config.py` `PresenterRender` | no start stills | `stills: dict` (default empty), read from the yaml's `stills:` | none for configs without it (v1, v1.1, v2, v2.1 load with `{}`) | `test_presenter_start_stills.py` | HIGH |
| `studio/providers/presenter.py` | — | `start_still(cfg, framing, reference)`: the named still beside the portrait, None if unnamed, an error if missing or no host | none unless a config names stills | same | HIGH |
| `studio/stages/media.py` `_present` | `still = stills[s["still_key"]]` | `start_still(...) or stills[...]`; `host` found before the key (same expression) | none without `stills`: same still, same key (tested against the hand formula) | same, `test_presenter_takes.py`, `test_presenter.py` | HIGH |
| `renderers/presenter-v3.yaml` (uncommitted) | — | new: v2.1 + `stills` + camera at 1.04 / 12 px/s | none until a channel names it | `test_presenter_v3.py` (uncommitted) | HIGH |
| `renderers/presenter-v3.1.yaml` (uncommitted) | — | new: v3 with a 20 px/s drift at zoom 1.06 | none until a channel names it | `test_presenter_v3_1.py` (uncommitted) | HIGH |
