# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-25. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-24 — Video quality: Task 9.5 done; the stills await sign-off

### Done
- `d6d9112` adopts presenter-v2.1 as the baseline. No channel is opted in.
- `0c9984e` adds best-of-N `take` per shot; take 0 keeps every existing seed and cache key. `scripts/presenter_takes.py` ranks takes floor by floor. On shot 1, take 1 passes every floor: mouth 10.92 / 8.77, pitch 15.8°, yaw 25.6°, gestures 35.6, lip-sync 0.800.
- `102fd33` adds the write-up: `11-STILLS-SEEDS-RESTORE.md`, E41–E43, and the SeedVR2 3B row in `licenses.yaml` (Apache-2.0, `verified_on: null`). SeedVR2 fits in 8 GB, but identity drifted (0.803 → 0.777) and noise rose (0.599 → 0.950), so it was not adopted.
- Smile stills per framing are in `data/reference/stills-v3/contact.png`: wide-4 0.767, medium-0 0.775, close-2 0.712, with predicted cuts 0.436–0.515. They wait for the operator's sign-off; nothing has been rendered from them.
- All GPU work stayed between 22.8 and 75.2 W and at or below 70 °C in Balanced mode, with no crash. The fast suite gives 392 passed, 2 skipped.

### Open
- The operator signs off or rejects the stills. If they sign off: a new config using the stills, with the camera zoom near 1.0, then a six-shot re-render (about 3 h, Balanced mode).
- Swap shot 1 take 1 into the v2.1 master; it is a re-assembly, with no render.
- Operator decisions: put `take` into the storyboard schema; set `verified_on` for SeedVR2 or delete its 3.9 GB; opt the autotest channel into v2.1; run the hardware diagnostics.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/11-STILLS-SEEDS-RESTORE.md`, `PENDING.md`

## 2026-11-24 (evening) — Video quality: v3.2 not adopted, final-v7 is the v2.1 baseline, shot 5 takes running

### Done
- Task 9.7 phase 2 (E47, `2e67e60`): presenter-v3.2 rendered six shots with no crash, and was not adopted. Every cut passes its scene score (0.37–0.59), and the close shots have the best mouth detail so far (12.1–12.3). But the close shots miss sharpness (61.4 and 63.6, floor 80), the wide misses identity (0.642), and the cuts into and out of the wide miss identity across the cut (0.591 and 0.636).
- Cause of the v3.2 misses: LongCat renders at 832x480. A close face upscales soft, and a wide face of about 100 px loses likeness, so an identity bar on the still does not predict the video. wide-z3 scored 0.800 as a still and 0.642 in video.
- Task 9.8 (E48, `adb400d`): shot 1's take 1 (Task 9.5 clip `t95/seeds/take1/clips/88ffc0a5b44b184e.mp4`) was swapped into the v2.1 master as `data/reference/final-v7/master.mp4`, with no render. Shot 1 now passes every floor: mouth p10 4.54 → 8.77, pitch 9.3° → 15.8°. SyncNet cost: 1.000 → 0.800. Shots 2–6 are byte-identical to v2.1.
- The operator watched the comparison and adopted final-v7 as the v2.1 baseline master (`a7248f6`). final-v4's master is unchanged on disk.
- Lemo-Opuscar (github.com/lemomo-ai/lemo-opuscar) was reviewed. It draws films in code with no video model, so it cannot help with lip-sync, identity or acting, but it fits Task 10's cutaways. Items 13–15 were added to `09-LANDSCAPE.md`: cutaways drawn in code, re-voicing lines that fail the ASR check, and a fresh treatment per episode. The Task 10 row was updated (`435bd09`). Use its MIT code; write our own style docs, because its docs are CC BY-NC.
- `ROADMAP.md` and `09-LANDSCAPE.md` are now tracked in git (`435bd09`).

### Corrections
- I described v2.1's failing cuts as same-framing jump cuts. They do change framing; they miss because every framing is cropped from one 832x480 render, so the shot size cannot change enough. Cutaways in Task 10 remain the fix.
- When the operator asked whether Lemo-Opuscar does full video generation, the answer was no: it makes complete films, but every frame is drawn by code (canvas/WebGL, captured by headless Chrome), with no generative video model.

### Open
- Task 9.9 is running in a background sub-agent: takes 1 and 2 of shot 5 (index 4) under presenter-v2.1, in `data/reference/t99/`, to fix its 15.9° yaw. A take is swapped in only if it passes every floor, building `final-v8/` and `compare-v21-take5.mp4`. Resume from `t99/status.txt` after a crash.
- After 9.9: stop and check with the operator before Task 10. It needs the publish bar, which the operator has not set. Its first step is a cutaway prototype drawn in code, scored per metric against the presenter-only version of the same segment.
- Operator items still open: commit `likeness.json` (five attested stills); the storyboard `take` schema; SeedVR2 `verified_on`, or deleting its 3.9 GB; hardware diagnostics (7 crashes; Memory Diagnostic Extended, CrystalDiskInfo, SSD firmware). The renderer yamls (presenter-v1.1 through v3.2) and their tests are still untracked.
- The ROADMAP "Standing items" still says four host crashes; it is seven. The memory store holds 44+ facts against a cap of 40 and needs consolidating.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/13-V32.md`, `docs/video-quality/EXPERIMENT-LOG.md`, `data/reference/final-v7/tables.md`, `docs/video-quality/09-LANDSCAPE.md`

