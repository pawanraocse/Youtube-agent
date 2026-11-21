# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-20. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-19 (later: re-cut to final master, appended)
## Session Summary
After the 17:05 publish run, the operator rejected a painterly host portrait; the 35mm
photographic portrait `ref-v1-3bd216cdee2a.png` was restored and signed (cast-attest).
The episode was then re-cut for pace and re-reviewed. Final: LOCK1 85.1, LOCK2 editor 100,
LOCK3 QC 96 (two independent reviews) with compliance passing on all six platforms.
Master 6:33, 1920x1080, rebuilds byte-identical.
## Current Pipeline Gate
Gate 8: VALIDATION (autonomy cycle) — outcome recorded in `.agent-spec/sdlc/08-VALIDATION-AUTONOMY.md`.
## Last Task Completed
Full suite on the final tree: 327 passed, 2 skipped, 680.13 s, exit 0 (an earlier run that started before the last test was added: 326 passed).
## Files Changed
- studio/core/likeness.py — portrait_prompt/portrait_path, clean plate (PLATE_PROMPT, plate_path), record_style/style_of, signed_names
- studio/render/shotplan.py — appearance(): canon without `setting`, used by compose()
- studio/stages/media.py — portraits keyed by prompt and redrawn from the signed one; shots conditioned on the clean plate; per-line re-voicing `_paced` (target 170 wpm, max 185, slowest 0.7); disclosure flags every platform
- studio/checks/__init__.py — GEOGRAPHY refusal in check_storyboard; check_series_look; check_durations counts spoken words
- studio/core/briefs.py — B4S series-look check; B9C needs likeness.json; B10P inputs widened
- studio/providers/__init__.py, studio/providers/kokoro.py, formats/data-explainer.yaml — per-format tts_speed (0.9), per-call speed
- studio/render/ambience.py, studio/render/assemble.py — every anoisesrc seeded (seed=7): master is reproducible
- studio/stages/publish.py, studio/core/state.py — source list in the YouTube description; posts.variant holds the slot, slot_post() stops a re-cut double-posting
- studio/pipeline.py — check_disclosure covers every policy platform
- tests: test_likeness.py (new), test_story_units.py, test_m15_checks.py, test_autonomy.py
- .claude/agents/studio-director.md — lens term, series style lock, no setting in canon, no proper nouns, no globes, hull and host-pose rules
## What broke, and corrections to earlier work
- A painterly "style" drew a face the operator called obviously AI; "35mm lens" is the approved look.
- A portrait prompt without `setting` came out illustrated; reverted to the full canon and painted the background out instead (clean plate).
- The first series lock compared file names and broke when the prompt changed; it now compares recorded styles.
- Two unseeded noise sources made rebuilds differ and voided reviews; both seeded and tested.
- I ran a B6 render while the suite ran, against the GPU rule; the suite still passed.
## Open Items
- Shots 102-103: small figures on water, photographic among painted shots (QC −4).
- DEBT-009: cast.json likeness_checked_at and ref_image_shas are dead fields.
- The local drop holds the earlier 5:47 cut (slot guard kept it); final 6:33 master is channels/autotest/episodes/EP01/master.mp4. Swapping needs the 12 local post records cleared — operator's call.
- Unused portraits ref-v1-6cf71c1865d3.png and ref-v1-26ab56349522.png(+.json) — delete only on confirmation.
- Real posting needs platform tokens and app reviews. Nothing is committed.
## Next Session: Load These Files
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
- studio/stages/media.py, studio/stages/publish.py, studio/core/likeness.py
## Open Decisions Requiring Developer Input
- Swap the local drop to the 6:33 cut? Commit? Delete the unused portraits?

