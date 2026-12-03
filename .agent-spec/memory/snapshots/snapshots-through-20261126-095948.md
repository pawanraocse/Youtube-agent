# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-26. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-25 — Video quality: shot 5 fixed by a head-turn prompt, final-v8 adopted as the v2.1 baseline

### Done
- Task 9.9 (E49, `10fb4cc`): two more seeds of shot 5 under presenter-v2.1 gave a delivered yaw of 18.11° and 16.11°, both short of the 20° floor (take 0 had 15.86°). Nothing was swapped.
- Committed the operator's decision to finish the roadmap through Task 11 before publishing, and corrected the ROADMAP crash count to seven (`01f926f`).
- Task 9.10 (E50; `71aad20`, `f4bc53a`, `06bb23c`): a shot 5 prompt that adds a head turn off-camera and back to the lens on the stressed word (`data/reference/t910/prompt-a.json`), with v2.1's own seed and key `dc27034de0685f53`. Results:
  - yaw 20.33°, pitch 14.2°;
  - gestures p95 without the camera 42.84;
  - SyncNet 1.000;
  - identity 0.807 / 0.765;
  - mouth 7.44 / 6.66;
  - sharpness 93.8.
  It passes every floor.
- final-v8 (`data/reference/final-v8/`) is final-v7 with shot 5 swapped. Shots 1–4 and 6 and the audio are byte-identical to final-v7. Identity across the cuts either side of shot 5 is 0.851 / 0.870. Whole-master SyncNet went from 0.879 to 0.839. The comparison is `compare-v21-take5.mp4`.
- The operator watched it and adopted final-v8 as the presenter-v2.1 baseline, recorded in the ROADMAP 9.10 row (`08e0140`). Every shot now passes every floor.

### Corrections
- Two Task 9.10 runs were stopped by the stall guard: a 228 s gap during the cooldown, then about 55 min mid-render, which hung LongCat holding 6,830 MiB. A third stop came during scoring. All three were the laptop sleeping (the operator confirmed it), not 0x154 crashes. The app's keep-awake hold stops idle sleep only.
- The Task 9.9 brief called shot 5 medium. In v2.1 it is wide (`final-v4/shots.txt`); the agent rendered it as v2.1 has it.

### Open
- Task 10 is next: one full presenter episode with cutaways drawn in code, the critique loop, and re-voicing of lines that fail the ASR check. The remaining v2.1 misses are three cut scene scores (0.247, 0.327, 0.267, against a 0.33 floor) for the cutaways to cover. Ask the operator before starting.
- The publish bar (operator scores L R E G I T S) is still unset; Task 10 needs it as its pass criterion.
- Operator items:
  - commit `likeness.json`;
  - the storyboard `take` schema;
  - SeedVR2 `verified_on` or deletion;
  - hardware diagnostics (7 crashes);
  - consolidate memory (47 facts against a cap of 40).
- In final-v8's shot 5 the hands did not follow the prompt's raised palm and chop. One hand rests on the chest and the other opens to the side. The operator accepted it by eye.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/EXPERIMENT-LOG.md`, `data/reference/final-v8/tables.md`, `docs/video-quality/09-LANDSCAPE.md`

## 2026-11-25 (later) — Task 10 started: publish bar set; re-voicing, drawn cutaways and the critique loop built

### Done
- Publish bar adopted by the operator and written into `docs/video-quality/01-REFERENCE.md` §8 ("Publish bar") and the ROADMAP (`126fcbc`): L, R, I and T ≥ 4; E, G and S ≥ 3; every automatic floor in §7 still holds. It is Task 10's pass criterion. final-v8 has not been scored against it; the operator chose "build first, score later".
- Task 10's CPU-side pieces (`7856ac3`), fast suite 412 passed, 2 skipped:
  - Re-voicing: `b5_voice` aligns each line straight after voicing it; a line whose WER is over `WER_LIMIT` (0.15) is voiced again at 0.94x, then 0.88x of its speed, and the take heard closest to the script is kept. `voice_report.json` gains `revoiced`. `_paced` now returns `(wav, speed)`. Before this, the studio only flagged WER at LOCK 3 and never re-voiced.
  - Cutaways drawn in code: `motion: "drawn"` with `drawn: {page, params}` (`DrawnSpec`). `studio/render/drawn.py` drives headless Chrome over `--remote-debugging-pipe` (standard library only, network emulated offline) and captures `window.render(t, params)` at 30 fps into H.264. Chrome is resolved from `STUDIO_CHROME`, then PATH, then Playwright's headless shell (`~/.cache/ms-playwright/chromium_headless_shell-1254`, Chrome 158). A drawn shot is never split, like a chart (`DRAWN_IN_CODE`), is not graded, and is exempt from the lettering and geography prompt checks (`CODE_OR_SUPPLIED`). The storyboard check names a missing page. `formats/presenter.yaml` lists `drawn`.
  - Critique loop: `PictureReview` (B7E, B9Q) requires `dimensions` (fixed per stage, 1-10; B7E pacing, continuity, line_match, variety; B9Q promise, host, artefacts, voice) and exactly three `worst` problems with `where`, `problem` and `fix`. It passes only if every dimension is ≥ 8 and the score is ≥ `min_quality`. Ingest records the three problems in `channels/<slug>/lessons.json` (`studio/core/lessons.py`, one entry per episode and stage), and the B3 and B4S briefs carry the latest 12 as `lessons`.
  - The agent prompts (director, writer, editor, qc) carry the drawn-page rules, the cutaway rule, the lessons and the critique loop.
- ROADMAP Task 10 row marked in progress (`02691e5`).

### Corrections
- The full suite was run with `timeout 900` and killed (exit 143); it takes longer than 15 minutes. Use `-m "not slow"` for the loop (about 5 min) and run the slow tests separately.
- `git stash` / `git stash pop` was run once over the operator's uncommitted tree to compare a test result. It restored cleanly, but it should not be used on this dirty tree again.
- The `dash` shell cannot redirect an fd above 9 (`Bad fd number`), so the Chrome pipe redirect runs under `bash`.
- Tests must run under `.venv/bin/python`; the system python3 lacks `soundfile`.

### Open
- Task 10 next: the fresh treatment per episode (the channel's look rules in a STYLE file, kept apart from one DEMO example; the director writes its treatment before reading the demo and must differ from it in at least 4 of 6 aspects), then one full presenter episode through the studio with drawn cutaways covering final-v8's three cut misses (0.247, 0.327, 0.267 against 0.33).
- Task 10 acceptance: the cutaway episode compared on every metric against a presenter-only version of the same segment, saving render time without losing any metric; every LOCK passes; the publish bar is met; the operator approves. The operator still owes L R E G I T S scores for `data/reference/final-v8/master.mp4`.
- The slow test suite has not been run on these changes. Picture reviews in the old format (without `dimensions` and `worst`) no longer ingest.

### Load next session
`docs/video-quality/ROADMAP.md`, `docs/video-quality/09-LANDSCAPE.md`, `studio/render/drawn.py`, `studio/core/briefs.py`, `.claude/agents/studio-director.md`

