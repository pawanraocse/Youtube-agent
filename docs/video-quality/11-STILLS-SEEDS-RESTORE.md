# 11: Per-framing stills, best-of-N seeds, SeedVR2 restoration

Task 9.5 of the video-quality project, on 2026-11-23. The operator adopted presenter-v2.1 as the baseline with
its known misses: shot 1's mouth p10 4.54 and pitch 9.3°, shot 5's yaw 15.9°, and three of five cuts under the
reference's scene score (10-LIVELY.md §10). They approved four steps, all local and free: adopt v2.1;
propose per-framing smile stills for sign-off, with nothing rendered from them; best-of-N seeds per shot;
and a SeedVR2 3B detail-restoration test (the ~3.9 GB download). Experiments are E41–E43 in
`EXPERIMENT-LOG.md`. Each metric is judged on its own, with no aggregate. Numbers come from
`scripts/video_quality_score.py` on the pipeline's 480 copy, from ffmpeg's scene score, or from a guard log.
**[HIGH]** unless marked otherwise.

**Summary.** Four results:

1. **v2.1 is the committed baseline** (d6d9112); no channel was opted in.
2. **The per-framing stills** clear identity and teeth with predicted cuts of 0.436–0.515, but they wait for the
   operator's sign-off, and **nothing was rendered from them**.
3. **Best-of-N works.** A second seed for shot 1 (take 1) passes every floor: mouth p10 4.54 → 8.77 with rel_mean
   1.47 → 2.21, and pitch 9.3 → 15.8°.
4. **SeedVR2 3B fits 8 GB** (7,536 MiB) and restores mouth detail (p10 4.54 → 5.76, rel_mean 1.47 → 1.77), but it
   **fails its guard**: identity drifts 0.803 / 0.718 → 0.777 / 0.678 and noise rises 0.599 → 0.950. So there
   is no presenter-v2.2.

Every GPU job peaked at **≤ 75.2 W** and ≤ 70 °C, and no watchdog alert fired.

**Update (Task 9.6, 12-STILLS-RENDER.md):** the operator approved wide-4 / medium-0 / close-2 on 2026-11-24; the
six-shot master from them (presenter-v3.1, E45) passes every cut's scene score but misses identity on every shot
(0.657–0.697), so it is not adopted; the stills await `studio cast-attest` by the operator.

---

## 1. presenter-v2.1 adopted (commit d6d9112)

`renderers/presenter-v2.1.yaml` is committed unchanged (sha256 `3f28f5869dfd45d2…`, the file E40 measured). Its two
tests in `tests/test_presenter_v2.py` check it against presenter-v1 directly. They cover: routes (wide, medium and
close go to LongCat), every LongCat setting except the prompt, S2V, the guard, the scorer, the seeds and the
post chain, zooms 1 < wide < medium < close ≤ 1.15, licences, and the shot's direction reaching the prompt once.
Neither test needs `presenter-v2.yaml`, so that file stays uncommitted, as do v2's two tests, which now sit below
v2.1's in the working-tree copy of the file (the commit holds only the v2.1 half). No channel is opted in:
`channels/autotest/channel.yaml` holds the operator's own edit and was not touched. The fast suite in the
working tree before the commit: **386 passed, 2 skipped, 5 deselected** (384 + the 2 new tests).

## 2. Per-framing smile stills (E41): a proposal awaiting sign-off

FLUX.2 klein 4B (Apache-2.0, installed, the studio's `Flux2KleinImage`, 4 steps, 1280x720) was conditioned on the
canonical portrait, which was only read (sha256 `a8ec266a44302892…` before and after). Every prompt keeps the
same person, glasses, hair, teal sweater over a white collar, the same room, wall map and window light, and
"photographic, 35mm lens, natural skin texture". Each framing has its own composition (head size and where the
face sits) and the expression "a slight smile with her mouth slightly open, her upper front teeth just visible".
Round 1 made 3 candidates per framing. After scoring it, round 2 added 3 more wides and 2 gentler closes,
because the only round-1 wide that held identity had the portrait's own face size (below).
`data/reference/stills-v3/make_stills.py`, under the guard: round 1 took 105 s (7,839 MiB VRAM, **61.5 W**,
69 °C); round 2 took 62 s (7,542 MiB, **62.7 W**, 63 °C).

Scored by `data/reference/stills-v3/score_stills.py` (CPU):

- **identity**: SFace against the portrait (the scorer's `identity_cosines`), floor 0.70;
- **face px**: YuNet box height ÷ image height × 1080, and the face centre across the frame;
- **teeth**: judged by eye from mouth crops (`mouths.png`) and the full stills;
- **predicted cut scene score**: ffmpeg's scene score at the cut of a 1920x1080 30 fps clip that holds one still
  and then the other. This is the measure `lively/cut_scenes.py` takes on a master. Calibrated on the v2.1
  master's last-frame/first-frame pairs at its five cuts, it reads 0.387 / 0.260 / 0.341 / 0.277 / 0.385 against
  the measured 0.376 / 0.247 / 0.327 / 0.267 / 0.375, so it runs **0.010–0.014 high**.

| Candidate | SFace (floor 0.70) | Face px @1080 (portrait 262) | Face centre x (portrait 0.36) | Teeth, by eye |
|---|---|---|---|---|
| wide-0 | 0.695 | 190 | 0.62 | upper and lower, broad smile |
| wide-1 | 0.657 | 200 | 0.51 | upper, edge of the lower |
| wide-2 | **0.728** | 250 | 0.43 | upper and lower, broad smile |
| wide-3 | 0.617 | 212 | 0.64 | upper, smile (small face) |
| **wide-4** | **0.767** | 207 | 0.50 | upper and lower, smile |
| wide-5 | 0.680 | 223 | 0.65 | upper, smile (small face) |
| **medium-0** | **0.775** | 278 | 0.34 | upper teeth between parted lips: the closest to "just visible" |
| medium-1 | 0.699 | 286 | 0.33 | upper and lower, broad smile |
| medium-2 | 0.651 | 318 | 0.39 | upper, edge of the lower, broad smile |
| close-0 | 0.663 | 532 | 0.39 | upper, moderate smile |
| close-1 | 0.656 | 475 | 0.42 | upper, edge of the lower |
| **close-2** | **0.712** | 560 | 0.44 | upper and lower, a broad open smile (more than "just visible") |
| close-3 | **0.716** | 503 | 0.32 | edges of the upper teeth, slight smile: matches the brief |
| close-4 | 0.677 | 504 | 0.47 | edges of the upper teeth, slight smile |

Selection: identity ≥ 0.70 first, then a real change of size and the predicted cuts. **wide-4 / medium-0 /
close-2**. Predicted cuts: medium → close **0.515**, close → wide **0.446**, wide → medium **0.436**. All three
are at or over the reference's 0.33–0.48, against the v2.1 master's 0.247–0.376. Two near misses:

- **wide-2** was round 1's only wide over 0.70, but it is not a wide shot (face 250 px against the portrait's
  262; wide → medium 0.330).
- **close-3** has the gentlest expression and 0.716, but it sits on the same side of frame as medium-0, so
  medium → close falls to **0.319**.

Contact sheet (portrait, then the three, labelled): **`data/reference/stills-v3/contact.png`**; all fourteen:
`contact-all.png`; scores `scores.json`, `selection.json`, `teeth.json`, prompts `prompts.json`.

What the operator should weigh **[MEDIUM]**:

- **Identity margins are thin.** close-2 is 0.012 over the floor. Video from a still has scored 0.76–0.85 mean
  against the portrait when the still *is* the portrait (E40), so a shot started from a 0.71 still could fall
  under 0.70. That is not measured: nothing was rendered.
- **The expression is broader than asked** on wide-4 and close-2 (both rows of teeth). Only medium-0 and close-3
  match "teeth just visible".
- **close-2 is framed from the chest up.** A chest-height gesture (E37, E39) would sit at the bottom edge, so
  the gesture floor on close shots is at risk.
- **The post camera would need re-setting.** v2.1 crops 1.05 / 1.08 / 1.15 around the face and moves the face
  across the window (`face_x`). On stills that are already composed, the predicted cuts above assume the full
  frame. A config using them would want zoom ≈ 1.0–1.05 for every framing and no `face_x`.
- Using any of them is a change of look: a new face sign-off and re-attestation (memory: style change = new
  face + re-attest), and a new config. **Stopped here; nothing was rendered from these stills.**

## 3. Best-of-N seeds (E42; commit 0c9984e)

**The option.** A presenter shot can carry a `take`. `shot_seed(salt, episode, start, end, take)` hashes
`"<salt>:<episode>:<start>:<end>"` for take 0, exactly as before. Take k > 0 appends `":take<k>"`, which gives a
new seed and so a new clip and cache key (the key already includes the seed). `_present` reads `s.get("take", 0)`
and puts `take` in the clip's record only when it is non-zero. `presenter_validate.py --takes 0,2,...` sets one
take per `--shot`. The yaml configs are unchanged, so their sha256 and every existing clip's key are unchanged.
This is tested against the old formula by hand (`tests/test_presenter_takes.py`) and checked on the real inputs:
v2.1 shot 1 with no take or take 0 still keys to E40's `64cd3b3505d29ec6`, seed 822623828. The storyboard schema
does not carry `take` yet; best-of-N runs through the validation driver, and the operator decides whether the
storyboard should.

**The selection** (`scripts/presenter_takes.py take0=<score.json>[,<no-camera score.json>] ...`). Each floor of
01-REFERENCE §7 is judged on its own: the Critical auto floors, plus body mean, camera, face sharpness, flicker
and noise, and face px on close shots. Gestures are read from the no-camera copy when one is given. The grade is
left out because every take of a shot shares it. Order: the takes that pass every floor first, then by the number
of floors missed. Within a group, the margins (each relative to its own floor) are sorted weakest first and
compared in that order (leximin). There is never a sum or a weighted score.

**The experiment.** Shot 1 of v2.1 rendered with takes 1 and 2, everything else identical (`t95/seeds/run_takes.sh`):

| Floor | Floor value | take 0 (E40, seed 822623828) | **take 1** (seed 661252068) | take 2 (seed 663574476) |
|---|---|---|---|---|
| mouth_detail mean / p10 | 6.5 / 5.0 | **6.10 / 4.54** | **10.92 / 8.77** | 8.25 / 6.94 |
| mouth_detail rel_mean (frames scored) | rises with it | 1.47 (9) | **2.21** (30) | 2.56 (16) |
| pitch | 10° | **9.3** | **15.8** | 23.9 |
| yaw | 20° | 27.7 | 25.6 | **16.4** (25.4 without the camera) |
| gestures p95 / mean (no camera) | 25 / 8 | 36.0 / 13.6 | 35.6 / 14.0 | 44.1 / 16.2 |
| SyncNet / offset | 0.60 / 80 ms | 1.000 / 0 | 0.800 / 0 | 0.700 / 40 |
| identity mean / min | 0.70 / 0.50 | 0.803 / 0.718 | 0.843 / 0.809 | 0.799 / 0.728 |
| mouth activity | 0.015 | 0.0223 | 0.0323 | 0.0229 |
| face sharpness | 80 | 99.8 | 105.4 | 97.2 |
| camera / flicker / noise | 2 / 0.6 / 1.0 | 8.27 / 0.364 / 0.599 | 9.56 / 0.383 / 0.548 | 9.75 / 0.379 / 0.576 |
| face px at 1080 (close only) | 300 | 301 | 315 | 310 |
| blinks /min (2.7 s clip; presence only) | — | 44.1 | 66.2 | 22.1 |
| **Ranking** | | 3rd: misses mouth mean, p10, pitch | **1st: passes every floor** | 2nd: misses yaw |

The renders took 737 s and 728 s (1,217 s and 1,200 s per take with face box, RIFE and scoring), peaking at
**69.4 W and 67.5 W**, 69–70 °C, and 6,862 MiB VRAM. By eye (`t95/seeds/take1-strip.png`), take 1 shows
open-palm gestures at chest height, a head turn, visible teeth and no lettering. **Objective met: take 1 clears
the mouth (p10 4.54 → 8.77, with rel_mean rising 1.47 → 2.21, so it is not just sharpening) and pitch (9.3 →
15.8°) while gestures, yaw and every other floor hold.** It costs lip-sync confidence (1.000 → 0.800: over the
0.60 floor, under the 0.90 target), and it blinks 66 times a minute on a 2.7 s clip. The seed decided shot 1's
mouth where neither the camera nor the direction did (E38).

Take 1's clip is `data/reference/t95/seeds/take1/clips/88ffc0a5b44b184e.mp4`. Putting it into the v2.1 master
(a re-assembly, no render) was not asked for and was not done.

## 4. SeedVR2 3B detail restoration (E43): fits, restores, fails its guard

**Licence.** Each was read from its primary source on 2026-11-23. All allow commercial use.

| Part | Source | Licence |
|---|---|---|
| SeedVR2-3B weights (ByteDance Seed) | huggingface.co/ByteDance-Seed/SeedVR2-3B card: `license: apache-2.0`, "SeedVR and SeedVR2 are licensed under the Apache 2.0"; github.com/ByteDance-Seed/SeedVR `LICENSE` | Apache-2.0 |
| The fp8 / fp16 safetensors used | huggingface.co/numz/SeedVR2_comfyUI @09ced710, card `license: apache-2.0`, `base_model: SeedVR2-3B`; Hub LFS sha256 = the runner's registry hash | Apache-2.0 |
| Runner | github.com/numz/ComfyUI-SeedVR2_VideoUpscaler v2.5.23 (5a4bf42), `LICENSE` file (the README notes it was "reverted from MIT to Apache 2.0"; the Hub card's body still says MIT, but its front matter and the repository's LICENSE say Apache-2.0) | Apache-2.0 |

`licenses.yaml` has a new `seedvr2-3b` row with `verified_on: null`, which the operator must set. The training
data is not named on the card and was not checked.

**Download and setup.** The download ran alone, with nothing else heavy running: 3,892,869,510 bytes in 116 s
into `data/models/seedvr2/models/`. Sizes were checked against the Hub's LFS records and nothing was re-hashed;
the Hub's sha256 went into the runner's validation cache, so the runner does not hash 3.4 GB on its first load.
The runner is the node's own standalone CLI, so no ComfyUI checkout was touched. Its venv takes torch and
diffusers from the studio venv through a `.pth`, and eight small pure-Python or wheel packages were added with
`--no-deps`.

**Test.** E40's shot 1 retimed frames (114 frames, 832x480, 30 fps: the camera step's input) were restored to
1664x960 at the 8 GB settings: 3B fp8, BlockSwap of all 32 blocks plus I/O, everything offloaded to the CPU,
VAE tiled at 512 px, batch 21 with a 4-frame overlap. Then the same v2.1 camera plan as the delivered clip was
applied, and the result was scored at 480. The first run failed on an allocator assert I caused by overriding
the runner's allocator (no OOM). The second, with the runner's own allocator, took 632 s.

Peaks: **VRAM 7,536 MiB, host RAM 11,434 MiB used (min MemAvailable 8,568), cgroup anon 9,504 MiB, 73.8 W,
69 °C.**

| Metric (shot 1, delivered; no camera in brackets) | Floor | v2.1 (E40) | + SeedVR2 | Objective |
|---|---|---|---|---|
| mouth_detail mean / p10 | 6.5 / 5.0 | 6.10 / 4.54 (6.92 / 4.81) | **9.61 / 5.76** (11.05 / 7.64) | up: **met** |
| mouth_detail rel_mean | rises with it | 1.47 (1.81) | **1.77** (2.19) | up, not just sharpening: **met** |
| face sharpness | 80 | 99.8 (108.0) | **205.3** (210.9) | up: met (doubled) |
| identity mean / min | 0.70 / 0.50 | 0.803 / 0.718 (0.817 / 0.739) | **0.777 / 0.678** (0.793 / 0.715) | over the floor with no drift: **fails (drift −0.026 / −0.040)** |
| flicker | 0.6 | 0.364 (0.157) | 0.416 (0.217) | ≤ 0.6: met |
| noise | 1.0 (target 0.6) | 0.599 | **0.950** | holds, 0.05 from the ceiling |
| SyncNet / offset | 0.60 / 80 ms | 1.000 / 0 | 1.000 / 0 | holds |
| pitch / yaw | 10° / 20° | 9.3 / 27.7 | 9.0 / 28.8 | unchanged (motion is the take's) |
| gestures p95 (no camera) | 25 | 36.0 | 37.4 | holds |
| grade luma / contrast / sat | — | 148.2 / 71.1 / 0.321 | 146.7 / 71.4 / 0.320 | unchanged |

By eye (`data/reference/t95/seedvr2/v2/face-compare-f30.png`, `-f60.png`) **[MEDIUM]**: the teeth resolve into
separate teeth and the eyes and hair are crisper. The freckles come out darker and more numerous, which is the
likely source of the identity drift: a change of skin, not just of detail. **Verdict: not adopted, and no
presenter-v2.2 was written.** SeedVR2 restores the mouth and fits the card, but it moves identity and nearly
doubles noise. By the task's rule (stop on a failed guard) no second setting was tried. Options a later task
could measure: restoration at the native 480 (no 2x), a lower-strength input-noise or colour setting, or
running it on a take that already passes (take 1), only where identity holds.

## 5. Needs the operator

1. **Sign off the stills, or not** (`data/reference/stills-v3/contact.png`; all 14 in `contact-all.png`).
   wide-4 / medium-0 / close-2 is the proposed set. close-3 (gentler smile, 0.716) is the alternative close if
   the expression matters more than the medium → close cut (0.319). Any of them is a new face to re-attest, and
   then a new config with the camera zooms near 1.0.
2. **Take 1 for shot 1**: re-assemble the v2.1 master with `88ffc0a5b44b184e.mp4` in place of shot 1 (no render).
   Its SyncNet is 0.800, not 1.000.
3. **Whether `take` belongs in the storyboard schema** (today it is set through the validation driver only).
4. **`licenses.yaml` `seedvr2-3b`**: read the card and set `verified_on`, or remove the weights
   (`data/models/seedvr2/`, 3.9 GB).
5. **Opting a channel into presenter-v2.1** (`channels/autotest/channel.yaml`, the operator's file).
6. Carried over: shot 5's yaw (15.9°), cut variety on the current master, the rubric, the grade.

## 6. Reproduce

All working files are under the gitignored `data/reference/t95/`, `data/reference/stills-v3/` and
`data/models/seedvr2/`. Every GPU step goes through `data/reference/t95/gpu_job.sh` (run_capped.sh,
idle-GPU check, peaks to `t95/peaks.log`, stop over 100 W).

```bash
bash data/reference/final/gpu_watch.sh data/reference/t95 &          # stop: touch data/reference/t95/STOP_WATCH
# E41 stills
bash data/reference/t95/gpu_job.sh stills-v3 env HF_HUB_OFFLINE=1 .venv/bin/python -B data/reference/stills-v3/make_stills.py
data/models/musetalk/.venv/bin/python -B data/reference/stills-v3/score_stills.py
.venv/bin/python -B data/reference/stills-v3/contact.py cand-wide-4.png cand-medium-0.png cand-close-2.png
# E42 takes
bash data/reference/t95/seeds/run_takes.sh 1 2 && bash data/reference/t95/seeds/after.sh 1 2
# E43 SeedVR2
bash data/models/seedvr2/download.sh
bash data/reference/t95/seedvr2/restore.sh v2 960 21 4
.venv/bin/python -B data/reference/t95/seedvr2/finish.py data/reference/t95/seedvr2/v2
bash data/reference/t95/score.sh data/reference/t95/seedvr2/v2/clip.mp4:data/reference/final-v4/lips/000.wav:e43-seedvr2-v2 \
  data/reference/t95/seedvr2/v2/nocam.mp4:data/reference/final-v4/lips/000.wav:e43-seedvr2-v2-nocam
```

## 7. Pre-Change Declarations

| File | Current behaviour | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `tests/test_presenter_v2.py` (was uncommitted) | two tests of presenter-v2 | two v2.1 tests against v1 come first and are committed; v2's two stay below them in the working tree | none to code | the file | HIGH |
| `studio/providers/presenter.py` `shot_seed` | sha256 of `salt:episode:start:end` | optional `take`; 0 hashes the same string, k > 0 appends `:take<k>`; negative raises | none at take 0 (tested against the old formula and the real E40 key) | `tests/test_presenter_takes.py` | HIGH |
| `studio/stages/media.py` `_present` | seed from `shot_seed` | passes `s.get("take", 0)`; `take` in the record only when non-zero | none for shots without a take | `test_presenter_takes.py`, `test_presenter.py` | HIGH |
| `scripts/presenter_validate.py` | — | `--takes`, one per `--shot` | none without the flag | `shot_takes` test | HIGH |
| `scripts/presenter_takes.py` | — | new: per-floor ranking of takes | none (read-only) | two ranking tests | HIGH |
| `licenses.yaml` | no SeedVR2 row | `seedvr2-3b`, `verified_on: null` | none: no config names it | `test_checks.py` (licence audit) | HIGH |
