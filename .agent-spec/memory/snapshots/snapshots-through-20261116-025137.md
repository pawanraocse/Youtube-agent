# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 03:30

## Session Summary
The studio now makes real videos end to end on this machine, in the three modes the operator asked for:
1. **A topic becomes seasons and episodes** (Ramayana as the example).
2. **A product feature becomes a story** (gst-buddy as the example).
3. **A fully AI-animated film.**

Both content runs were stopped at the operator's request ("they were just examples"). The operator then asked for sample tests of durability, accuracy and quality.

**Sample 1, the media chain on canned text** (product-story, real models): reached LOCK 3 in 861 s.

**Sample 2, the AI film "The Lion and the Mouse"** (`fablelab-EP01`, ai-film/mythology): every agent stage ran through the CLI.
- **A1:** refused as kids content and below the revenue floor. Reframed for adults, then commissioned by `dev-sample`.
- **A2:** 9 sources.
- **A3:** one film.
- **A4:** lion, mouse, hunters and narrator.
- **B1–B3:** written by the writer.
- **B4:** scored by the critic at 71.3, then 77.8, then 79.3, then escalated at the cap.
- **B4S:** 22 Wan shots.
- **Render:** 22 Wan 2.2 clips at 5.1 min each. The master is 67.3 s at 1920x1080 and 30 fps, -14.1 LUFS, -1.4 dBTP, and only the narrator's voice is rendered.
- **Where it stops:** LOCK 3, blocked only by the unverified licences, which is by design.

The samples found 10 real defects that no unit test had caught. All are fixed, each with a regression test:
- Whisper vs PyAV 19;
- a stale critique opening LOCK 1;
- the B4 escalation deadlock;
- season ≥2 resolving to the season-1 folder;
- short films unable to pass A1;
- FLUX drawing names and lettering into frames;
- a host-RAM OOM loading Wan;
- the WSL `expandable_segments` allocator failure;
- VRAM silently spilling into system RAM (5 min to 84 min per clip);
- caption orphans from whole-file alignment drift.

The gate 6 independent review found 1 BLOCKER (a dev `--auto-approve` lock could satisfy a later real publish) and 8 MINORs; all are fixed.

At gate 8, REQ-017 (voice chunk cache), REQ-019 (`studio audition`) and REQ-025 (clause cuts) were built, along with pre-1900 year reading (REQ-018) and the `media` extra (NFR-008).

## Current Pipeline Gate
Gate 8 VALIDATION, recorded: pipeline complete. Verdict: **DO NOT SHIP as "M1.5 complete"**.
- **Still FAIL:** REQ-023 (charts from a storyboard), REQ-024 (depth parallax) and REQ-027 (foley).
- **Operator-only steps for AC-001:** licences, OAuth and the human locks.

Tests: `STUDIO_SLOW=1 .venv/bin/python -m pytest -q` gives 193 passed. The default suite gives 191 passed and 2 skipped.

## Corrections to My Own Earlier Work (this session)
- **The OOM diagnosis was wrong twice.** I first blamed a concurrent reviewer process (it had not used the GPU), then FLUX not being evicted (the eviction worked). The real causes were host RAM while quantising on load, then `expandable_segments` on WSL, then WDDM's silent VRAM spill.
- **The `_escalate` first cut trusted the critic's own `iteration` field and counted malformed critiques.** The review caught both.
- **Critique `script_sha` was first stamped at ingest.** That blessed an old-draft critique; the critique now has to echo the hash from its brief.
- **Two things I told the agents were wrong, and they flagged it correctly:**
  - I told the writer to give the Mouse its own speaker, which broke the adult framing.
  - I told the producer to make a 45–60 s film, below the format's 1-minute minimum.
- **One rewrite truncated a file:** my `shotplan.py` rewrite cut off `compose` and `NO_TEXT`. Both were restored and tests caught it.

## Decisions Locked
- **A1 commission:** an operator can overrule the revenue floor for a piece they want made. Rights are never overruled.
- **Escalation at the cap:** a failing critique becomes `escalated`, and LOCK 1 is still human.
- **Dev decisions are stored as `auto:<name>`,** and a real publish accepts only human locks.
- **NF4 weights are quantised once** into `data/models/nf4/`. `expandable_segments` is off, and VRAM is capped at 93%.
- **ai-film `gpu_budget_hours` is 2.0,** measured.

## Files Changed
- **studio:**
  - `__main__.py`: commission, escalate, redo, audition, season resolve.
  - `pipeline.py`: voice cache, per-chunk alignment, content-addressed clips, references by hash, real-publish lock check, B11 hash.
  - `core/state.py`: `human_only`, `supersede`.
  - `core/briefs.py`: script_sha.
  - `checks`: chart refused.
  - `providers/gpu.py`: NF4 saved once, embed cache, VRAM cap, crop then scale.
  - `providers/whisper.py`: ffmpeg decode.
  - `providers/kenburns.py`: temp file, then rename.
  - `render/captions.py`: balanced cues.
  - `render/shotplan.py`: no names or text in prompts, clause cuts.
  - `text/normalise.py`: early years and decades.
- **tests:**
  - new `test_cli_lanes.py`;
  - additions to `test_story_units.py`, `test_agent_mode.py`, `test_publish.py`, `test_voice_providers.py`, `test_gpu_providers.py`, `test_m15_media.py` and `test_normalise.py`.
- **config and docs:**
  - `pyproject.toml` (`media` extra), CONSTITUTION §2, `.gitignore` (`data/cache/`);
  - `formats/ai-film.yaml`;
  - `.claude/agents/studio-critic.md`;
  - 05-LLD addendum, 06-REVIEW, 07-TEST-REPORT, 08-VALIDATION;
  - TECH-DEBT-REGISTER DEBT-008.
- **Not committed:** everything is still uncommitted on `feat/real-media-studio`.

## Open Items
- **Operator-only:**
  - set `verified_on` in `licenses.yaml`;
  - put the Google OAuth client at `data/youtube/client_secret.json`, then run `studio youtube-auth`;
  - open the locks with `studio approve`;
  - capture gst-buddy screens (DEBT-007).
- **Still FAIL:** REQ-023, REQ-024 (parallax) and REQ-027 (foley).
- **NOT-TESTED:** REQ-013 and REQ-014 tolerances, NFR-006 for the other formats, NFR-013.
- **Fable artefacts at LOCK 2:** a merged mouse and lion face in the cold open, and a duplicate lion in the last shot.
- **Debt:** DEBT-005 (identity check), DEBT-006 (`pipeline.py` over 400 lines), DEBT-008 (YouTube retry).
- **Left on disk:** `channels/gstbuddy/` (A1–A4 plus 4 expanded episodes) and `channels/ramayana/` (A1–A2), both stopped by the operator.

## Next Session: Load These Files
`.agent-spec/sdlc/08-VALIDATION.md`, `.agent-spec/sdlc/06-REVIEW.md`, `studio/pipeline.py`, `studio/providers/gpu.py`, `.claude/skills/studio-make/SKILL.md`

## Open Decisions Requiring Developer Input
- Commit and open a PR for `feat/real-media-studio`?
- Build the remaining FAILs (depth parallax with Depth-Anything-V2-Small, which is Apache; chart shots; foley), or accept them as M3/M4 scope?
- Fable LOCK 2: accept the two generation artefacts, or regenerate those shots?

---

