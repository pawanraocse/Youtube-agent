# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-21. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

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
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261121-102521.md`. Nothing is deleted.
- **2026-11-21 (session end: merged to main, single branch)** — The lip-sync work was committed on the feature branch as 5ed9469, after 27133e4. The operator asked twice for 
- **2026-11-21 (later: SyncNet lip-sync score)** — The previous work was committed on the feature branch as 27133e4. The operator asked for it on main, which was
- **2026-11-21 (MuseTalk licences and the H-2 spike)** — The operator read and confirmed licence verdicts for every MuseTalk helper weight. All are allowed except face
- **2026-11-20 (closing the agent-doable gaps)** — The operator asked for every gap the agent could close to be fixed. Done: DEBT-002 (no raw SQL outside `studio
