# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-19. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 (later: Phase 0 and Phase 1 agent items, appended)
## Session Summary
Worked the agent-owned items of IMPROVEMENT-PLAN.md that need no licence read, GPU run or operator decision. Final full suite: 224 passed, 2 skipped, exit 0 (run on the working tree after all changes below).
## Current Pipeline Gate
Gate 8: VALIDATION, not re-run after these changes. Real publish still blocked by plan steps 0.1–0.3.
## Last Task Completed
Phase 1 items A-1 and V-1, F-5 (metric only), and Phase 0 item 0.4, plus E-2 tolerance tests.
## Built
- 0.4 DEBT-008, lost response: `studio/providers/youtube.py` `publish` writes `<video>.yt-session.json` before the PUT; `_resume` sends `Content-Range: bytes */<size>` before any new session. 3 tests in `tests/test_publish.py`.
- E-2: `tests/test_timeline_tolerances.py` measures pause ±10 ms and timeline ±20 ms on the real ffmpeg concat.
- V-1: `StoryboardShot.transition` (`cut` default, `dissolve`, `dip_black`); `concat_with_transitions` in `studio/render/assemble.py`; `shotplan.py` sets the transition on the first split of a planned shot; `pipeline.py` picture stage calls it. 7 tests in `tests/test_transitions.py`.
- A-1: `studio audition --all`, `write_voice_index` and `voice_label` in `studio/providers/kokoro.py`. 3 tests in `tests/test_voice_catalogue.py`.
- F-5 (metric only): `slideshow_risk` in `studio/render/shotplan.py`. 3 tests in `tests/test_slideshow_risk.py`.
## What broke, and corrections to earlier work
- `_concat_with_silence` (`studio/pipeline.py`) hung on a zero pause: `apad=pad_dur=0` pads forever and ffmpeg never exits (a 5 GB WAV in 10 s during the probe). Fixed: zero pause uses `anull`. This was a latent bug in code already on the main path, found by the E-2 test.
- The first dip was built as `xfade=fadeblack`. Sampling showed the black point off-centre (red dropped by ~0.85 s, blue faded in from ~0.92 s). Replaced with two explicit fades that meet at the cut. The dissolve centring was checked only at 0.05 s steps.
- A stray `scratchpad_suite2.txt` was written into the project root by a background command; removed.
- An orphaned ffmpeg from the first hung test kept writing after its parent was killed; stopped by PID and its output deleted.
- Two `pkill -f` calls matched their own shell and killed the command (exit 144). No project effect.
- The 2026-11-16 section above this one said "Full suite: 218 passed". The final run is 224 passed. Corrected here.
- This session's first snapshot section was written at the top of the file rather than appended. Left in place; this section is appended per the rule.
## Decisions locked this session
- A dip to black is two fades meeting at the cut, not `xfade`. The cut must be at black, measured.
- A dissolve is `xfade` with its held frames centred on the cut; total length is unchanged.
- All-cut picture stays a stream copy, so existing films render as before.
## Open Items
- Phase 0 operator steps 0.1–0.3; 0.5 live check (needs the GPU).
- F-3 `studio make` needs a decision: the studio-make skill is agent-driven, so the CLI cannot call it.
- A-2 music library (sourcing by hand); A-3 depends on A-2; A-4 needs CC0 SFX files.
- V-2 HyperFrames needs the Node 22 decision (plan §5 item 5); V-4 LUT needs the show bible (H-5).
- Licence reads: V-7 upscaler, V-8 LTX-Video, A-6 ACE-Step. H-2 MuseTalk spike needs the GPU and an install attempt.
- F-5 threshold and promise check; F-1, F-2, D-*, E-1, E-4 not started.
- DEBT-008: streaming upload; a session that expires before retry can still leave one duplicate.
- Nothing committed. Working-tree changes from before this session (`studio/doctor.py`, `studio/checks/__init__.py`, `tests/test_doctor.py`, `.agent-spec/graph/*`) were already present at session start.
## Next Session: Load These Files
- .agent-spec/IMPROVEMENT-PLAN.md (§2, §3 W1–W6, §4 sequence, §5 decisions)
- studio/render/assemble.py (`concat_with_transitions`), studio/render/shotplan.py (`slideshow_risk`, transition field)
- studio/providers/youtube.py (`publish`, `_resume`), studio/pipeline.py (`_concat_with_silence`, picture stage)
## Open Decisions Requiring Developer Input
- F-2 lock policy (manual, notify or auto).
- F-3: what `studio make` does without the agent skill.
- V-2: accept the Node 22 + headless Chrome dependency, or stay with Pillow.
- F-5: the slideshow-risk threshold that blocks LOCK 3.

