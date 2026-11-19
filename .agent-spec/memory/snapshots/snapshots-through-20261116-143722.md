# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 (Phase 0 and Phase 1 agent work from IMPROVEMENT-PLAN)

## Session Summary
Built the agent-owned items of the improvement plan that need no licence read, GPU run or
operator decision. Full suite: 218 passed, 2 skipped before the last two small additions;
the later targeted suites (`test_voice_catalogue`, `test_slideshow_risk`, `test_transitions`,
`test_publish`, `test_timeline_tolerances`) pass.

## Current Pipeline Gate
Gate 8: VALIDATION (story-to-video-creator). Not re-run after this session's changes.

## Last Task Completed
Phase 1 CPU items and the Phase 0 agent items, per IMPROVEMENT-PLAN §3–4.

## Files Changed
- studio/providers/youtube.py — DEBT-008: session URI kept beside the video; `_resume` status query before a new session
- tests/test_publish.py — LossyYouTube fake; three DEBT-008 tests
- studio/pipeline.py — `_concat_with_silence` zero pause passes through (`anull`), was an endless `apad`; picture stage calls `concat_with_transitions`
- tests/test_timeline_tolerances.py — new; REQ-013 and REQ-014 measured on real ffmpeg
- studio/core/schemas.py — `StoryboardShot.transition` (`cut`, `dissolve`, `dip_black`)
- studio/render/shotplan.py — transition on the first split of a planned shot; `slideshow_risk`
- studio/render/assemble.py — `concat_with_transitions`: xfade dissolves; dips as two fades meeting at the cut
- tests/test_transitions.py — new; 7 tests on synthetic solid clips
- studio/providers/kokoro.py — `voice_label`, `write_voice_index` (A-1)
- studio/__main__.py — `studio audition --all`
- tests/test_voice_catalogue.py — new; 3 tests
- tests/test_slideshow_risk.py — new; 3 tests
- .agent-spec/IMPROVEMENT-PLAN.md — status notes for 0.4, A-1, V-1, E-2, F-5 (partly)
- .agent-spec/TECH-DEBT-REGISTER.md — DEBT-008 marked partly fixed

## Open Items
- Phase 0 operator steps 0.1–0.3 (licences, OAuth client, opening locks); 0.5 live check needs the GPU.
- F-3 `studio make` needs a decision: the studio-make skill is agent-driven, so the CLI cannot call it.
- A-2 music library (sourcing by hand), A-3 mood picker (depends on A-2), A-4 SFX (needs CC0 files).
- V-2 HyperFrames needs the Node 22 decision (plan §5 item 5); V-4 LUT needs the show bible (H-5).
- V-7 upscaler licence, V-8 LTX licence, A-6 ACE-Step licence: all need a human read.
- H-2 MuseTalk spike needs the GPU and an install attempt. H-3/H-4 need a licence-clear face model.
- F-1, F-2, F-5 threshold and promise check, D-*, E-1, E-4: not started.
- DEBT-008: streaming upload; expired-session edge case.
- A dip to black was first built as `xfade=fadeblack`, which measured off-centre; it was rebuilt as two fades. Keep the dissolve centring under review with a real render.
- The first `concat_with_transitions` dissolve centring was checked only at 0.05 s sample steps.

## Next Session: Load These Files
- .agent-spec/IMPROVEMENT-PLAN.md (§2, §3 W1–W6, §4 sequence)
- studio/render/assemble.py (`concat_with_transitions`), studio/providers/youtube.py (`publish`, `_resume`)

## Open Decisions Requiring Developer Input
- F-2 lock policy (manual, notify or auto); F-3 meaning of `studio make` without the agent; V-2 Node 22 dependency.
- Threshold for slideshow risk at LOCK 3 (F-5).

---

# Session Snapshot — 2026-11-16 (planning: improvements after the real-media studio)

## Session Summary
A question-and-planning session with no code changes. The operator asked which models make
the video, how big they are, and what it would take to get better VFX, a choice of audio,
speaking AI humans for a supplied story, and marketing videos for gst-buddy. Everything was
answered from the code and `08-VALIDATION.md`, then written up as
`.agent-spec/IMPROVEMENT-PLAN.md` (7 workstreams, about 45 items, 6 phases). The plan was
reviewed against the code and corrected before commit.

Models found in use, all local, sizes measured with `du -L` in `data/models/`:
- FLUX.2 [klein] 4B stills: HF cache 23 GB
- Wan 2.2 TI2V-5B hero clips: HF cache 32 GB, plus NF4 copies 8.5 GB
- Depth-Anything-V2-Small: 95 MB
- Kokoro-82M ONNX: 311 MB, plus voices 27 MB
- faster-whisper small: 464 MB

## Current Pipeline Gate
Gate 8: VALIDATION, complete for the real-media studio (verdict SHIP to the operator,
2026-11-16). No new feature has entered gate 0 yet; the improvement plan is input to one.

## Last Task Completed
Reviewed `IMPROVEMENT-PLAN.md` against the code and committed the working tree on
`feat/real-media-studio`.

## Files Changed
- .agent-spec/IMPROVEMENT-PLAN.md — new: gaps, improvements, sequence and decisions
- .agent-spec/SESSION-SNAPSHOT.md — this section
- Committed alongside, but changed before this session: the agent-spec tooling update under
  `.agent-spec/` and `.cursor/`, and the gstbuddy and Ramayana channel artefacts

## Corrections to this session's own earlier answers
- Said whether Wan was wired end to end into `ai-film` was unverified. `08-VALIDATION.md`
  shows it proven: `fablelab-EP01`, 22 Wan shots, master at LOCK 3.
- The plan first listed 6 stale rows in `01-REQUIREMENTS.md`; the real count is 18
  (gate 8 passed them, the table still says Missing, Partial or Specified).
- "Masters are 1080p from smaller sources" was made precise: stills 1280x720, Wan clips
  1280x704, Lanczos-scaled to 1920x1080 (`studio/providers/gpu.py`).
- V-1 transitions: `xfade` shortens the total, so clips must be rendered longer by the
  overlap; the first draft said only "length taken from the shot's pause".

## Open Items
- Phase 0: the operator verifies licences, creates the OAuth client, opens the locks;
  DEBT-008 (duplicate upload after a lost response) should be fixed before the first upload.
- Licences not yet read: ACE-Step 1.5, LTX-Video Open Weights License 0.X, any upscaler,
  MuseTalk's helper weights (sd-vae-ft-mse, DWPose, face-parsing, S3FD).
- MuseTalk VRAM fit on 8 GB is from a third-party report, not measured here.
- `01-REQUIREMENTS.md` status column and `TODO.md` H1, H3, H4, H8 are stale.

## Next Session: Load These Files
- .agent-spec/IMPROVEMENT-PLAN.md
- .agent-spec/CONSTITUTION.md (before the first code edit)
- studio/providers/youtube.py (if Phase 0 / DEBT-008)
- studio/render/assemble.py, studio/providers/music.py, music/manifest.json (if Phase 1)

## Open Decisions Requiring Developer Input
- Start with Phase 0 (upload fix and first real publish) or Phase 1 (audio and graphics).
- Lock policy per channel: manual, notify or auto (plan F-2).
- First channel to polish: gst-buddy or a story channel.
- Cloud spend stays at zero unless explicitly approved.

# Session Snapshot — 2026-11-16 (research: outside projects and Claude plugins)

## Session Summary
The operator asked whether any outside project or Claude plugin is worth adopting, naming
darkzOGx/youtube-automation-agent. Reviewed that repository, the Claude plugin directory,
GitHub topic lists (video-generation, video-automation, youtube-shorts, ai-video), three
2026 round-ups of video MCP servers, and the licence pages of the main candidates. The
sweep was broad, not exhaustive. Findings were folded into `IMPROVEMENT-PLAN.md`. No code
changed and nothing was installed.

## Current Pipeline Gate
Gate 8: VALIDATION — story-to-video-creator (unchanged; DO NOT SHIP until M1.5 completes).

## Last Task Completed
Updated `.agent-spec/IMPROVEMENT-PLAN.md` with the research verdicts.

## Decisions
- **Adopt HyperFrames** (heygen-com/hyperframes, Apache-2.0) as the graphics layer for V-2,
  V-3, P-2, P-4 and thumbnail text. Render transparent ProRes 4444 MOV (`--format mov`),
  never WebM: editors ignore WebM alpha and issue #2824 shows WebM losing alpha. Pillow
  stays the fallback for static cards. Pending operator decision #5 (Node 22 + headless
  Chrome in a Python project).
- **Remotion not chosen**: free only for individuals and companies of up to three people,
  paid above that; HyperFrames does the same job under Apache-2.0.
- **darkzOGx (MIT, JS, cloud models)**: ideas only, no code. Taken as 0.5 live readiness
  check, F-4 real-media gate, D-6 approval-gated lessons, D-7 comment sync, and D-3 growth
  experiments.
- **OpenMontage is AGPLv3**: ideas only, never copy code. Taken as F-5 automated picture
  QA (frame sampling, slideshow-risk score, title/hook promise check, pre-compose checks).
- **Plugins skipped**: Abracadabrax thumbnails (paid credits, breaks zero marginal cost),
  Hyper Marketing and AdvisorPPC (paid ad tools), Social Media Skills (cloud-tool prompting
  guides), YouTube Transcriber, Arcmira, ffmpeg MCP servers, hosted editors (invideo,
  Descript, Kapwing), MoneyPrinterTurbo.
- The operator chose to **leave shorts-kit and the TubeAlfred plugin unchecked for now**
  (shorts-kit licence and TubeAlfred pricing were not read).

## Files Changed
- `.agent-spec/IMPROVEMENT-PLAN.md` — revision note; new items 0.5, D-6, D-7, F-4, F-5;
  V-2 rewritten for HyperFrames; Phase 0 and Phase 5 updated; decision #5 (Node 22); new
  section 6 listing every project and plugin reviewed with licence and verdict.
- `.agent-spec/SESSION-SNAPSHOT.md` — this section.

## Open Items
- Nothing committed this session; the plan edit is in the working tree on
  `feat/real-media-studio`.
- F-4: audit whether existing checks already block placeholder media at the locks. Not
  checked this session.
- GSAP licence not read (needed before HyperFrames templates use its plugins).

## Next Session: Load These Files
- `.agent-spec/IMPROVEMENT-PLAN.md` (sections 2, 4, 5, 6)
- `.agent-spec/TECH-DEBT-REGISTER.md` (DEBT-008 before Phase 0)

## Open Decisions Requiring Developer Input
- Decision #5: accept Node 22 and headless Chrome for HyperFrames, or stay Pillow-only.
- The four existing decisions in IMPROVEMENT-PLAN.md section 5 (lock policy, licences,
  cloud spend, first channel).

