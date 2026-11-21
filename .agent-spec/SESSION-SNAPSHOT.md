# Session Snapshot — 2026-11-21 (later: SyncNet lip-sync score)
## Session Summary
The previous work was committed on the feature branch as 27133e4. The operator asked for it on main, which was refused under the hard stop; main merges are the operator's. The lip-sync score was then built. `scripts/syncnet_score.py` runs LatentSync's SyncNet through MuseTalk's own `musetalk.models.syncnet`, with weights at revision 405eda8. It compares each 16-frame mouth window with the audio shifted ±8 frames. `confidence` is the share of windows whose best audio is the real one, within one frame. SyncNet showed that MuseTalk 1.5's mouth leads its audio by 3 frames (120 ms): delays of 0 to 4 frames scored 0.0, 0.5, 0.96, 1.0 and 0.54, and a still mouth scored 0.125. `musetalk_run.py` now delays its video by 3 frames and scores the result. On a 5 s clip it scored confidence 1.0, offset −40 ms, against the 0.6 floor. `MuseTalkLipSync.sync` returns that score in place of None. Both GPU tests pass: in-sync at or above the floor, and a still mouth below it.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
Lip-sync score for MuseTalk presenter shots.
## Files Changed
- scripts/syncnet_score.py — new: SyncScorer and a CLI to score any video
- scripts/musetalk_run.py — `prepare()` shared with the scorer, face boxes recorded, 3-frame lead corrected, score written to `<out>.json`
- studio/providers/lipsync.py — returns the wrapper's confidence and offset_ms
- tests/test_musetalk.py — 3 s clip; asserts confidence >= LIPSYNC_FLOOR and |offset| <= 40 ms; new known-bad still-mouth test
- licenses.yaml, IMPROVEMENT-PLAN.md, AUTONOMY-PLAN.md — the score recorded
- Untracked by design: data/models/musetalk/src/models/syncnet/latentsync_syncnet.pt (1.49 GB)
## Open Items
- The lip-sync score is not committed.
- The 3-frame lead was measured on one host and one clip. A different face or framing that leads by a different amount fails the floor and stops at LOCK 3, rather than passing.
- Scoring adds about 60 s per clip, mostly loading the SyncNet weights.
## Next Session: Load These Files
- scripts/musetalk_run.py, scripts/syncnet_score.py, studio/checks/quality.py
## Open Decisions Requiring Developer Input
- Identity check (DEBT-005): now the only LOCK 3 blocker for real presenter masters.
- Whether the MuseTalk skin softening is acceptable.

# Session Snapshot — 2026-11-21 (MuseTalk licences and the H-2 spike)
## Session Summary
The operator read and confirmed licence verdicts for every MuseTalk helper weight. All are allowed except face-parse-bisenet, which is forbidden because of its CelebAMask-HQ training data. The H-2 spike then ran MuseTalk 1.5 end to end on the RTX 5070: a separate venv (`data/models/musetalk/.venv`, torch 2.11.0+cu128) and a new wrapper, `scripts/musetalk_run.py`, that replaces mmpose with DWPose ONNX on the CPU and the forbidden parser with a jaw-ellipse mask, so mmcv is never needed. A 5 s close-up took 177.5 s and peaked at 7,731 MiB on nvidia-smi. `data/models/musetalk/command.json` is written and `studio doctor --format presenter` passes its musetalk check. Fast suite: 327 passed, 2 skipped. `tests/test_musetalk.py` passed.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
H-2 MuseTalk install spike.
## Files Changed
- scripts/musetalk_run.py — new: MuseTalk runner with the DWPose ONNX and jaw-mask substitutions; writes `<out>.json` with wall time and peak VRAM
- tests/test_musetalk.py — new slow test, skipped without the install: only the lower face changes
- studio/providers/lipsync.py — docstring now describes the verified install
- licenses.yaml — musetalk-* helper rows (operator-verified 2026-11-21), face-parse-bisenet forbidden, HDTF note from MuseTalk's NOTICE
- .agent-spec/IMPROVEMENT-PLAN.md, AUTONOMY-PLAN.md — spike results
- Untracked by design: data/models/musetalk/ (clone at 2536eaf, venv, weights, command.json, spike-out.mp4, spike-before-after.jpg)
## Open Items
- Nothing from this or the previous session is committed.
- The lower face loses fine skin texture (freckles) at MuseTalk's 256 px face resolution; the operator should watch data/models/musetalk/spike-out.mp4.
- A lip-sync score: MuseTalk reports none, so a real presenter master gets a `lipsync` finding at LOCK 3. LatentSync's SyncNet (OpenRAIL++, allowed) is the candidate scorer.
- onnxruntime-gpu 1.32 needs CUDA 13; DWPose runs on the CPU (40 s for 125 frames).
- MuseTalk's NOTICE asks users to contact the HDTF owner about commercial use; HDTF is CC BY 4.0. Recorded in licenses.yaml for the operator.
## Next Session: Load These Files
- scripts/musetalk_run.py, studio/providers/lipsync.py, studio/checks/quality.py
## Open Decisions Requiring Developer Input
- Identity check (DEBT-005): wait for a licensed face-embedding model, or set `require_identity_check: false` on presenter channels.
- Whether the MuseTalk skin softening is acceptable for presenter shots.

# Session Snapshot — 2026-11-20 (closing the agent-doable gaps)
## Session Summary
The operator asked for every gap the agent could close to be fixed. Done: DEBT-002 (no raw SQL outside `studio/core/` any more), DEBT-009 (the dead `ref_image_shas` and `likeness_checked_at` fields are dropped; `likeness.json` is the only sign-off), TODO A4 (hype words now warn without blocking, through a new `Finding.warn`), and the gitignore now covers `data/autopilot/`, `data/reports/`, `data/metrics/` and `.idea/`. F-5 turned out to be built already by the autonomy work, so only IMPROVEMENT-PLAN was corrected. Full suite: 330 passed, 2 skipped, in 764.65s.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
Closing the agent-doable gaps from the debt register, TODO and IMPROVEMENT-PLAN.
## Files Changed
- studio/core/state.py — new Store methods list_episodes, latest_gate, episode_posts, live_posts, set_post_views; the characters insert no longer writes the two likeness columns
- studio/autopilot.py, studio/__main__.py — use those methods; ingest returns `warnings` and records a stage that has warnings only
- studio/core/schemas.py, studio/pipeline.py — Character loses ref_image_shas and likeness_checked_at
- studio/checks/__init__.py, studio/checks/packaging.py — Finding.warn, HYPE list, hype warnings in check_packaging
- tests/test_packaging_checks.py — hype warning test
- .gitignore; .agent-spec/TECH-DEBT-REGISTER.md, CONSTITUTION.md, IMPROVEMENT-PLAN.md, TODO.md
## Open Items
- Not committed yet.
- Only the operator can do these: merge to main, YouTube/TikTok/LinkedIn/Meta credentials, AUTONOMY phase 0 setup, the licence reads (ACE-Step, LTX-Video, the upscaler, MuseTalk).
- DEBT-005 needs a face-embedding model with a commercial licence. DEBT-007 needs product screens captured by the operator.
- QC −1 on autotest-EP01 shot 123 (the tanker drawn as a lone gas dome) needs a GPU re-render.
## Next Session: Load These Files
- .agent-spec/TECH-DEBT-REGISTER.md
## Open Decisions Requiring Developer Input
- Cloud spend, the first channel to polish, Node 22/HyperFrames versus Pillow-only graphics (IMPROVEMENT-PLAN §5).

# Session Snapshot — 2026-11-19 (later still: second re-cut, appended)
## Session Summary
On the operator's instruction: swapped the local drop to the final cut, deleted the two unused
portraits, committed 684da27. Then re-cut once more for QC's remaining flaws. The director
rewrote storyboard entry 74 (shots 102-103: figures on water, photoreal) and only its still
re-rendered. Compliance found every vertical hook was a stub ("Hook for tiktok: ..."); QC found
falling bars without a zero line. Both fixed in code with tests. Final: editor 100, QC 99,
compliance pass on all six platforms; master 2e275dd8, 6:33, -14.2 LUFS. The drop was swapped
again (operator confirmed) and holds this master byte-for-byte.
## Current Pipeline Gate
Gate 8: VALIDATION (autonomy cycle).
## Last Task Completed
Full suite: 329 passed, 2 skipped, 663.91 s, exit 0.
## Files Changed
- studio/stages/media.py — `_hook()`: a vertical's hook is its own opening line, cut at a word; chart clip cache key carries charts.VERSION
- studio/render/charts.py — bar charts with a negative value draw a zero line; `VERSION = "2"`
- tests/test_story_units.py, tests/test_charts.py — one test each
- channels/autotest/episodes/EP01/storyboard.json — entry 74 prompt and framing
## What broke, and corrections to earlier work
- `studio ingest --stage B4S` records the storyboard but does not rewind; `studio redo --from B6` is needed to re-render.
- Chart clips were cached by spec only, so a renderer change never reached a cached episode.
## Open Items
- QC −1: shot 123's tanker drawn as a lone gas dome without its hull (not flagged by earlier reviewers).
- DEBT-009. Real uploads need operator credentials (`studio doctor`: data/youtube/client_secret.json, `studio youtube-auth`; TikTok/LinkedIn/Meta token files).
## Next Session: Load These Files
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
## Open Decisions Requiring Developer Input
- Push the feature branch / open a PR.

# Session Snapshot — 2026-11-20 (session end: merge prep, credentials pending, appended)
## Session Summary
After the second re-cut (6482d25), the remaining agent-spec harness tooling was committed on
the feature branch as b7e3e1a (85 files: platform/digest/doctor/memory/run/token scripts,
Cursor hooks and rule, rebuilt dashboard UI bundle, regenerated graph). The operator asked
twice to merge everything to main and delete other branches; that was refused under the
CLAUDE.md hard stop "Commit or push to main/master" and the commands were handed over
instead. The operator will merge and push. Real YouTube publishing was not done: the operator
has not yet created the OAuth client and will test later.
## Current Pipeline Gate
Gate 8: VALIDATION (autonomy cycle) — outcome in `.agent-spec/sdlc/08-VALIDATION-AUTONOMY.md`.
## Last Task Completed
Verified `main` is an ancestor of `feat/real-media-studio` (7 ahead, 0 behind), so
`git merge --ff-only` is clean. Local `main` is already 9 commits ahead of `origin/main`.
## Files Changed
- .agent-spec/bin/**, .agent-spec/graph/**, .cursor/hooks/*, .cursor/rules/agent-spec.mdc — committed as b7e3e1a (tooling update, not authored this session)
## What broke, and corrections to earlier work
- `/goal clear` followed by more text on new lines sets a NEW goal with that text instead of clearing; the stop hook then loops on an unsatisfiable condition. Only `/goal clear` on its own clears it.
- The earlier stop-hook goal ("monetisable, end to end") could not be met by the agent: real publishing needs operator credentials, which the agent must never create. Answering every hook prompt with the same status was the correct response; no work was invented to satisfy it.
## Open Items
- Operator to run: `git checkout main`, `git merge --ff-only feat/real-media-studio`, `git branch -d feat/real-media-studio`, `git push origin main`.
- Real uploads: `data/youtube/client_secret.json` (Desktop-app OAuth client, YouTube Data API v3) and `studio youtube-auth`; TikTok/LinkedIn/Meta token files. `studio doctor` fails on the YouTube two only.
- Uncommitted on purpose: `data/` (autopilot logs, HTML reports) and `.idea/`. Consider gitignoring both.
- QC −1 on shot 123 (tanker drawn as a lone gas dome). DEBT-009.
## Next Session: Load These Files
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
- studio/stages/publish.py, studio/providers/youtube.py (first real upload)
## Open Decisions Requiring Developer Input
- When credentials exist: publish autotest-EP01 to YouTube for real (needs `--providers` without `local`, and every lock opened by a person or the channel's gates).

## Archived sections
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260912-183938.md`. Nothing is deleted.
- **2026-09-12T14:49:08** — agent-spec installed.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260916-142336.md`. Nothing is deleted.
- **2026-09-12 (M0 build + onboarding)** — Planned and built M0 of a multi-channel AI video studio, then onboarded the project.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260927-181025.md`. Nothing is deleted.
- **2026-09-12 (evening)** — M1 is complete and its acceptance test passes on a real topic. The milestone added the two commands that carry
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261025-195831.md`. Nothing is deleted.
- **2026-09-16T14:23:19** — Committed gate-0 SDLC work and connected the project to its GitHub remote.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-025137.md`. Nothing is deleted.
- **2026-11-16 03:30** — The studio now makes real videos end to end on this machine, in the three modes the operator asked for: 1. **A
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-032608.md`. Nothing is deleted.
- **2026-11-16 (later)** — The last three FAILs from the earlier section below are closed: - **REQ-024, 2.5D parallax** (`providers/paral
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-065644.md`. Nothing is deleted.
- **2026-11-16 (close)** — The operator asked for a commit, and the work is committed as `92e0852` on `feat/real-media-studio`. It is not
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-135333.md`. Nothing is deleted.
- **2026-09-27** — Ran the SDLC from gate 0 through gate 4 for the story-to-video-creator feature, fixed three defects found revi
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-140120.md`. Nothing is deleted.
- **2026-10-25** — Built, reviewed, tested and validated the first M1.5 unit (the T-8 normaliser), turned four reference products
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-143722.md`. Nothing is deleted.
- **2026-11-16 (Phase 0 and Phase 1 agent work from IMPROVEMENT-PLAN)** — Built the agent-owned items of the improvement plan that need no licence read, GPU run or operator decision. F
- **2026-11-16 (planning: improvements after the real-media studio)** — A question-and-planning session with no code changes. The operator asked which models make the video, how big 
- **2026-11-16 (research: outside projects and Claude plugins)** — The operator asked whether any outside project or Claude plugin is worth adopting, naming darkzOGx/youtube-aut
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-151200.md`. Nothing is deleted.
- **2026-11-16** — Implemented the plan-review items that are Phase 0 agent work in IMPROVEMENT-PLAN.md: F-4 (real-media gate) an
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261119-170053.md`. Nothing is deleted.
- **2026-11-19 17:05 (real run to publish: autotest-EP01)** — The real run of "How the Panama Canal drought reshaped world shipping" (channel `autotest`, real local models)
- **2026-11-18 22:10 (first real autonomous run)** — Ran the first real, unattended episode on a new test channel `channels/autotest` (`lock_policy: auto`, `STUDIO
- **2026-11-18 (autonomous channels: topic in, result out)** — Wrote `AUTONOMY-PLAN.md` and built everything in it that needs no operator action: `lock_policy: auto` channel
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261119-180304.md`. Nothing is deleted.
- **2026-11-16 (later: Phase 0 and Phase 1 agent items, appended)** — Worked the agent-owned items of IMPROVEMENT-PLAN.md that need no licence read, GPU run or operator decision. F
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261119-223837.md`. Nothing is deleted.
- **2026-11-16 (later still: review, cleanup, remaining agent items, appended)** — Reviewed every uncommitted change, cleaned up duplication, and built every remaining IMPROVEMENT-PLAN item tha
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261120-055839.md`. Nothing is deleted.
- **2026-11-19 (later: re-cut to final master, appended)** — After the 17:05 publish run, the operator rejected a painterly host portrait; the 35mm photographic portrait `
