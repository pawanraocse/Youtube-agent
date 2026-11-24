# 12: The presenter master from the approved per-framing stills

Task 9.6 of the video-quality project, on 2026-11-24. The operator approved E41's three smile stills (wide-4,
medium-0, close-2; 11-STILLS-SEEDS-RESTORE.md §2) and asked for the six-shot master rendered from them under a new
config, presenter-v3, then scored floor by floor. The experiment is E44 in `EXPERIMENT-LOG.md`. Numbers come from
`scripts/video_quality_score.py` on the pipeline's 480 copy, a guard log or the watchdog's log. **[HIGH]** unless
marked otherwise.

**Summary.**

1. **The run stopped after shot 1 of 6, on the 100 W rule.** Shot 1's render log recorded one sample of
   **4,190.95 W**. It is not a real draw: it was taken while the GPU was idle (0 MiB, 0 % utilisation, 49 °C), before
   the model loaded; every other sample of that render was ≤ 45.06 W, and the independent 10 s watchdog peaked at
   43.53 W and 64 °C. But the same minutes show the VM in trouble: a 24 s soft lockup on six CPUs in the kernel log,
   gaps of 56–321 s in both power logs (nvidia-smi stalled), the render's 1 GiB swap allowance fully used, and the
   render taking 1,509 s against E42's 728–737 s for a shot of the same length. The brief's rule (a render over
   100 W: finish it, start no further render, report) was applied as written: **no further GPU job ran**, not even
   scoring. Shots 2–6, the best-of-N takes, the master and its comparisons were not made.
2. **presenter-v3 is not adopted.** Only one shot exists, and it already misses two floors: **camera 0.90 px/s**
   (floor 2; the 12 px/s drift at zoom 1.04 is too slow for the scorer to see on a flat wall) and **pitch 8.4°**
   (floor 10). It passes lip-sync, identity, mouth, face sharpness, yaw, flicker, noise and mouth activity, with
   identity the thinnest (0.723 against 0.70). Gestures without the camera were not scored.
3. **The code that lets a config start each framing from its own still is committed and tested** (`stills:` in a
   renderer config, `presenter.start_still`, `stages.media._present`). v2.1's file and clip keys are unchanged
   (tested). The config and its tests are left uncommitted.
4. **The approval is not attested.** `studio cast-attest` is the operator's own sign-off and was not run by an agent;
   the three commands are below (§1).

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

## 6. Needs the operator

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

## 7. Reproduce

Working files are under the gitignored `data/reference/final-v5/` and `data/reference/t95/scores/`.

```bash
bash data/reference/final/gpu_watch.sh data/reference/final-v5 &      # stop: touch data/reference/final-v5/STOP_WATCH
bash data/reference/final-v5/render_all.sh [first shot]               # one shot at a time, stops over 100 W
.venv/bin/python -B data/reference/final-v5/assemble.py
bash data/reference/final-v5/score_all.sh                             # shots, no camera, master, cuts
.venv/bin/python -B data/reference/final-v5/compare.py && python3 data/reference/final-v5/tables.py
# §4 (CPU): camera variants on shot 1's frames, read by the proxy
.venv/bin/python -B data/reference/final-v5/sweep.py c1930d121092c9c9 nocam=none a=1.04,0.01,12 c=1.06,0.01,20
data/models/musetalk/.venv/bin/python data/reference/lively/proxy.py data/reference/final-v5/sweep/*.mp4
```

## 8. Pre-Change Declarations

| File | Current behaviour | Change | Risk | Test | Confidence |
|---|---|---|---|---|---|
| `studio/core/config.py` `PresenterRender` | no start stills | `stills: dict` (default empty), read from the yaml's `stills:` | none for configs without it (v1, v1.1, v2, v2.1 load with `{}`) | `test_presenter_start_stills.py` | HIGH |
| `studio/providers/presenter.py` | — | `start_still(cfg, framing, reference)`: the named still beside the portrait, None if unnamed, an error if missing or no host | none unless a config names stills | same | HIGH |
| `studio/stages/media.py` `_present` | `still = stills[s["still_key"]]` | `start_still(...) or stills[...]`; `host` found before the key (same expression) | none without `stills`: same still, same key (tested against the hand formula) | same, `test_presenter_takes.py`, `test_presenter.py` | HIGH |
| `renderers/presenter-v3.yaml` (uncommitted) | — | new: v2.1 + `stills` + camera at 1.04 / 12 px/s | none until a channel names it | `test_presenter_v3.py` (uncommitted) | HIGH |
