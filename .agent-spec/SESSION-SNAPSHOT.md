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
