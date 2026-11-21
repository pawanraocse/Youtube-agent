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

# Session Snapshot — 2026-11-21 (session end: merged to main, single branch)
## Session Summary
The lip-sync work was committed on the feature branch as 5ed9469, after 27133e4. The operator asked twice for a commit to main. The agent refused both times under the CLAUDE.md hard stop and handed over the commands. The operator then fast-forwarded main, deleted feat/real-media-studio and pushed. main and origin/main are both at 5ed9469, and main is the only branch, locally and on the remote. Full suite before the merge: 332 passed, 2 skipped, including both MuseTalk GPU tests.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
Merge to main (by the operator) and branch cleanup.
## Files Changed
- No source changes since 5ed9469. Only the regenerated `.agent-spec/graph/*` files are uncommitted, and they belong with the next commit.
## Corrections to earlier work
- The SyncNet scorer's first run said MuseTalk was 80 ms late, which zeroed confidence. That reading came from the peak of the mean similarity curve. Shifting the video frame by frame showed the real lead is 3 frames (120 ms), so `LEAD_FRAMES = 3` comes from the sweep, not from the curve.
## Open Items
- Re-render autotest-EP01 shot 123 (`studio redo --from B6`): it scored QC −1 because the tanker came out as a lone gas dome.
- The 3-frame MuseTalk lead was measured on one host and one framing only.
- YouTube OAuth client and token, plus the TikTok, LinkedIn and Meta token files, are still missing.
- Commit 58fc072 on main says "DO NOT SHIP (M1.5 incomplete)". It's an older gate-8 note, and gate 8 has not been re-run for the current state.
## Next Session: Load These Files
- scripts/musetalk_run.py, scripts/syncnet_score.py, studio/checks/quality.py, studio/providers/lipsync.py
## Open Decisions Requiring Developer Input
- Identity check (DEBT-005) is the last LOCK 3 blocker for real presenter masters: wait for a licensed face-embedding model, or set `require_identity_check: false` on presenter channels.
- Whether MuseTalk's lower-face skin softening is acceptable.
- The HDTF commercial-use note on the `musetalk` row of `licenses.yaml`.

# Session Snapshot — 2026-11-21 (autotest-EP01 shot 123 re-render)
## Session Summary
Shot 123 of autotest-EP01 had a QC -1: the "LPG tanker" still came out as a lone sphere in a box. `studio redo --from B6` alone would not have fixed it, because stills are content-addressed by their prompt hash and the cached still would have been reused. The episode was therefore superseded from B4S, which resets only LOCK 2 and LOCK 3. studio-director rewrote the prompt of storyboard chunk 71 (one line changed, verified by diff), and B5 and B6 re-rendered only that still and its clips. The new still (stills/f8c41ccc29b03cca.png) shows a whole hull with five domes and a tug. B7E editor scored 100, B9Q QC scored 99 and B9C compliance passed on all six platforms. LOCK 3 opened at 99 with no findings. The new master is sha f287625784ea6da3, and 23 posts are recorded, all to `mock://` (no real platform credentials exist).
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
autotest-EP01 re-rendered through LOCK 3 and mock-published.
## Files Changed
- channels/autotest/episodes/EP01/storyboard.json — chunk 71 prompt rewritten (whole gas tanker, three-quarter view at water level)
- channels/autotest/episodes/EP01/* — regenerated shots, stills, clips, picture, mix, master, edit_review, qc_review, compliance_master, lock3_master, posted
- data/autopilot/make-redo123.json, make-redo123.err — make output
## Open Items
- Run `studio` with `.venv/bin/python`. The pyenv `python` has no `faster_whisper` and fails at B5 alignment.
- make exits 2 "scheduled": the remaining vertical posts wait for the daily cap and spacing (next slot 2026-11-22T10:46:38). A later make or autopilot tick posts them, still to mock.
- Shots 95-96 were then fixed the same way. The chunk 59 prompt's words "an empty shipping lane" had made the model paint a road across the sea. The new prompt names open water, a container ship and a grey frigate (stills/9b0fe5eeb60b6ce0.png). B7E scored 100, B9Q 100 and B9C passed. LOCK 3 opened at 100, and the master is now sha 32dade7f33424d30. Compliance notes the frigate is acceptable; dropping military imagery entirely is an operator preference.
- The new shot-123 still carries small garbled lettering on the bow. QC did not deduct for it.
- Commit 58fc072's "DO NOT SHIP" gate-8 note has still not been re-run against the current state.
## Next Session: Load These Files
- channels/autotest/episodes/EP01/qc_review.json, storyboard.json
## Open Decisions Requiring Developer Input
- Identity check (DEBT-005): wait for a licensed face-embedding model, or set `require_identity_check: false` on presenter channels.
- Platform credentials: YouTube OAuth client and token, and the TikTok, LinkedIn and Meta token files.
- Whether MuseTalk's lower-face skin softening (data/models/musetalk/spike-out.mp4) is acceptable.

# Session Snapshot — 2026-11-21 (word-highlighted captions)
## Session Summary
Five Instagram posts the operator shared were read; only their captions were reachable, not the video. They pointed to four ideas: word-highlighted captions, Buffer as a single publisher, a style profile measured from a reference reel, and HyperFrames (Apache-2.0) for title cards. The first was built. Burned-in captions now draw the word being spoken in gold (#FFD700). Each cue is written as one ASS event per word, carrying the whole cue text, so the line break and cue geometry never change and `check_captions` reads the same cues as before. A cue whose words do not rebuild its lines exactly falls back to the old static event. `write_ass(..., highlight=None)` restores the old output.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
Word-highlighted captions, applied to both the long-form master and the verticals.
## Files Changed
- studio/render/captions.py — cues carry their words; `HIGHLIGHT` and `_events()`; `write_ass` takes `highlight`
- tests/test_m15_media.py — three tests: one event per word with exactly one highlight, a two-line cue keeps its break, `highlight=None` is static
## Verification
Fast suite: 330 passed, 2 skipped. Slow suite: 5 passed. An 8 s sample burned on autotest-EP01's picture shows the gold word following the voice with no reflow.
## Open Items
- autotest-EP01 was re-burned with `redo --from B8`. QC scored 100 and compliance passed on all six platforms, so LOCK 3 opened at 100. The master is now sha 8898acb6442588ce, and the verticals were re-cut with the highlight. QC noted that 8 of 889 highlights last under 2 frames (the shortest is 50 ms), so those words flash too fast to see. A minimum hold is a possible refinement.
- captions.json now also stores each cue's words and start times.
- Buffer conflicts with the zero-marginal-cost rule in CONSTITUTION §1 (about $5 per channel per month), and its TikTok path needs a verified hosting domain. It needs an explicit operator decision before any work.
## Open Decisions Requiring Developer Input
- Whether to keep the highlight on the long-form master or only on the verticals.
- Identity check (DEBT-005), platform credentials, and MuseTalk skin softening (unchanged).
