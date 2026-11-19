# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-19. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 (later still: review, cleanup, remaining agent items, appended)
## Session Summary
Reviewed every uncommitted change, cleaned up duplication, and built every remaining IMPROVEMENT-PLAN item that needs no licence read, GPU run, sourced media or operator decision. Full suite on the final tree: 261 passed, 2 skipped, exit 0 (282 s).

Review findings fixed:
- OAuth scope bug: the consent asked only for `youtube.upload`, but `studio doctor --live` reads the channel with `channels.list`, which refuses an upload-only token. SCOPE now adds `youtube.readonly`; a 403 on the channel read says to re-run `studio youtube-auth`.
- DEBT-008 `_resume` opened a fresh session on any non-200 status query, including a 5xx, which could duplicate an upload that had in fact finished. Replaced by `_query`: 200/201 takes the id, 308 resumes the same session from the reported byte, 404/410 stops for a person, anything else raises and keeps the sidecar.
- `concat_with_transitions`: removed the raise-inside-a-comprehension helper and a variable shadowing the frame height.
- b11 read `disclosure.json` twice; `_music_meta` duplicated the read-if-exists pattern.

## Current Pipeline Gate
Gate 8: VALIDATION (story-to-video-creator), unchanged. A real publish is still blocked by plan steps 0.1 and 0.2.

## Last Task Completed
DEBT-008 closed (streaming upload, partial resume, expired-session stop), DEBT-006 closed (pipeline split), E-4, F-3, A-3, D-5, V-4, and the code halves of A-2 and A-4.

## Files Changed
- studio/providers/youtube.py — `publish` streams the file; `_open_session`, `_query`; read scope added
- studio/core/context.py (new) — `Context` with `read_json(name, default)` and `register_cast()`
- studio/core/errors.py — `GateBlocked`, `AwaitingAgent` moved here
- studio/stages/media.py (new) — B5, B6, B8, disclosure, B10; B8 pinned music track and opt-in sfx; B6 channel grade
- studio/stages/publish.py (new) — B11
- studio/pipeline.py — runner, text stages and gates only (about 260 lines)
- studio/render/assemble.py — `concat_with_silence` moved in; LUT grading in `concat_with_transitions`
- studio/render/sfx.py (new) — A-4 manifest validation, cue placement, track, layering
- studio/providers/music.py — A-2 `validate_manifest`, A-3 `LibraryMusic.pick`
- studio/checks/packaging.py (new) — D-5 `check_packaging`, `check_opening`, `check_script_length`
- studio/core/briefs.py — B1 and B3 ingest run the D-5 checks; B1 brief names `thumbnail_text`
- studio/core/schemas.py — Storyboard `music`, `sfx`; Packaging `thumbnail_text` (optional)
- studio/core/config.py — the one `FFMPEG` prefix; ten modules now import it
- studio/__main__.py — `studio make`, `studio music-check [--sfx]`
- studio/doctor.py — music library check for library formats
- music/manifest.json, sfx/manifest.json — field rules in `_note`
- pyproject.toml — `slow` marker
- tests: test_publish.py (6 new), test_agent_mode.py (make), test_transitions.py (grade), new test_music_library.py, test_sfx.py, test_packaging_checks.py, test_regeneration.py
- .agent-spec: IMPROVEMENT-PLAN.md, TECH-DEBT-REGISTER.md (DEBT-006, DEBT-008 resolved), CONSTITUTION.md (SQL-leak debt now one site); .claude/skills/studio-make/SKILL.md

## Open Items
- Operator: 0.1 licences, 0.2 OAuth (do it after the scope change), 0.3 locks; then 0.5 `studio doctor --live` on the GPU.
- Operator: source 30–50 music tracks (A-2) and CC0 effects (A-4); `studio music-check [--sfx]` validates them.
- Licence reads: upscaler (V-7), LTX (V-8), ACE-Step (A-6), MuseTalk helper weights (H-2).
- Not built: V-2 (Node 22 decision), F-1 contact sheet (needs low-res stills, a GPU stage), F-2 (decision), D-1/2/3/4/6/7, E-3 (GPU), E-5 (operator yes), TODO A4 hype-word warning (needs a Finding severity).
- Dissolves hold a cloned frame for 0.25 s either side of the cut (tpad clone) rather than rendering clips longer; visible only on moving shots. Not changed.
- The grade LUT and a pinned music track are not in the step hash: changing either needs `studio redo --from B6` / `--from B8`.

## Next Session: Load These Files
- .agent-spec/IMPROVEMENT-PLAN.md
- studio/stages/media.py
- studio/providers/youtube.py

## Open Decisions Requiring Developer Input
- Node 22 for HyperFrames (V-2), lock policy (F-2), slideshow-risk threshold (F-5), first channel to polish.

