# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-12-03. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-30 (evening) — faceless shorts built (F1, F2), first real episode, gate 8 re-run

### Session Summary
Built the faceless-shorts side product from `docs/video-quality/14-FACELESS.md` (ROADMAP F1
and F2) and ran one real episode through every agent stage.
- Format: `formats/faceless.yaml` with a 9:16 master, one-word captions and one Wan hook clip.
- Series channel: `channels/faceless-stories/channel.yaml`, with niche, voice, art style,
  caption style and backlog refill.
- How to run it, and the UI question, are answered in `docs/HOW-TO-RUN.md`: there is no
  interactive UI. The surfaces are the CLI, the Claude Code skills and the static HTML report.

The episode is faceless-stories-EP01, the 1919 Molasses Flood:
- 1080x1920, 52.1 s, 20 shots; B5+B6 took 10 min 57 s.
- LOCK1 and LOCK3 opened on the gates' own decisions (critic 89.1, QC 86, compliance passed).
- LOCK2 was opened by the operator after three B7E rounds.
- The operator also decided A1_COMMISSION and attested Enzo's portrait.
- It waits in the 12 h veto window until 2026-12-01 09:29.

### Current Pipeline Gate
Gate 8: VALIDATION, recorded (`agent-spec-gate.py set 8`: pipeline complete).

### Last Task Completed
Gate 8 re-run: a new top section in `.agent-spec/sdlc/08-VALIDATION.md`.

### Files Changed
- `formats/faceless.yaml`, `styles/art.yaml`, `channels/faceless-stories/channel.yaml` — new.
- `studio/core/config.py` — Format gains `master`, `caption_style`, `opening_motion` and
  `notes`; ChannelPolicy gains `voice`, `caption_style`, `niche`, `art_style` and `kind`.
- `studio/render/captions.py` — the one-word styles `bold-stroke`, `red-highlight` and `sleek`.
- `studio/providers/__init__.py` — camera and hero are sized from the master; the hero
  renders portrait for 9:16.
- `studio/stages/media.py` — stills, B8 and B10 use the format's master; B10 posts a vertical
  master whole.
- `studio/pipeline.py` — B9 checks the master's spec and clearance; the mock storyboard
  applies the opening motion.
- `studio/stages/publish.py` — a vertical master is never posted to youtube-long.
- `studio/checks/__init__.py` — the opening-motion check and the vertical duration check.
- `studio/core/briefs.py` — format fields in every brief.
- `studio/autopilot.py`, `scripts/autopilot.sh`, `.claude/skills/studio-autopilot/SKILL.md` —
  niche refill.
- `studio/__main__.py` — the `faceless` kind.
- `tests/test_faceless.py` — new, 12 tests.
- `tests/test_wan_a14b.py` — stale licence expectation updated after `f56ceae`.
- `docs/HOW-TO-RUN.md` — new; `docs/video-quality/ROADMAP.md` (F1 and F2 status);
  `14-FACELESS.md` (a "Built" section).

### Open Items
- A separate session ("Add prop references for faceless continuity") is editing this same
  working tree. It added `props=` at `studio/core/briefs.py:382`, which fails
  `test_storyboard_ingest_refuses_a_style_that_recasts_a_signed_face` with `KeyError: 'role'`.
  This session changed it to `c.get("role")`; full suite now 484 passed, 2 skipped. Once the
  prop session had finished, both were committed together as `4f728fb` on feat/presenter-v3.
  The harness changes stay uncommitted.
- EP01 finished B11 on 2026-12-03 after the operator set `veto_hours: 0`. It was a local folder
  drop to 4 vertical platforms (`drop/master.mp4`, `posted.json`), not a real post. Backlog item
  001 is done. Posting for real needs `STUDIO_PROVIDERS=live` and the platform tokens.
- Every faceless topic scores about $3.4 per GPU hour, under `general`'s $5 floor, so each one
  stops for an A1_COMMISSION.
- Procedural music's `ALL_PLATFORMS` lacks linkedin.

### Next Session: Load These Files
- `docs/HOW-TO-RUN.md`
- `.agent-spec/sdlc/08-VALIDATION.md` (top section)
- `channels/faceless-stories/episodes/EP01/` (`edit_review.json`, `qc_review.json`)

### Open Decisions Requiring Developer Input
- Commit this work, together with the prop session's once it is green, or separately.
- A shorts demand floor, or a measured `gpu_budget_hours` for `faceless`.
- Whether `faceless-stories` should post live, and its `veto_hours`.

## 2026-11-30 (close) — merge follow-ups closed; everything left is the operator's

### Done
- `7e62373`: `cmd_ingest` now resets later stages and locks only when the ingested artefact differs from the file the ledger recorded for that stage; an identical re-ingest keeps B5–B8 and LOCK2/LOCK3.
- `9b73c1d`: WanI2V builds its NF4 umT5 encoder with the same device map as the reload (embedding table on the CPU, shared constant `WanI2V.ENCODER_DEVICES`), and the docstring now gives the measured encode peak of 3996 MiB allocated / 4086 MiB reserved, 11 s. The build path is unit-tested only; no real build was run.
- Fast suite on feat/presenter-video-quality: 458 passed, 2 skipped, 5 deselected. Nothing is pushed.
- Opting a channel into Wan2.2-I2V-A14B: `hero_video: wan-2.2-i2v-a14b` in channel.yaml, optionally `hero_shot_budget: N`; about 69 frames at 832x480 is this box's ceiling, and longer shots fall back to Ken Burns.

### Corrections
- I first described EP02's cutaways as Wan 5B clips; the channel's video provider is `kenburns`, so every EP02 cutaway is a Ken Burns move.
- I first treated the OCR gate's miss on A14B shot 0 as a gap; by eye the hull marking is an illegible smudge about 12 px tall, under the B7E rule that illegible marks of 20 px or less cost nothing.

### Open
- Three licenses.yaml rows need a human to read the source and set `verified_on`: pp-ocrv6-det-small, the A14B Q4_K_M experts and the Lightning LoRA. B9 fails any master made with A14B until its two rows are set.
- feat/presenter-video-quality is 41+ commits ahead of main and unpushed, waiting on the operator's approval. The operator cleared the session goal without deciding.
- The real EP02 upload needs the operator with the `youtube` or `live` providers; the B10P publish plan (`8ce9746`) is current for the final master.
- Declined: a fallback so git worktrees find the main checkout's `data/`. About 20 places build `ROOT / "data"` directly and a fallback would point worktree runs at the live `studio.db`.
- The main working tree still holds about 150 uncommitted changes from before this session (tests/test_presenter*.py, three untracked test_presenter_v3* files, renderers/*.yaml, AGENTS.md, .cursor/); none were touched.

### Load next session
`licenses.yaml`, `studio/providers/gpu.py`, `studio/checks/text_gate.py`, `studio/__main__.py`

