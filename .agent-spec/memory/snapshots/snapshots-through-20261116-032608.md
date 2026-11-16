# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 (later)

## Session Summary
The last three FAILs from the earlier section below are closed:
- **REQ-024, 2.5D parallax** (`providers/parallax.py`): a Depth-Anything-V2-Small depth map per still, cached, then a backward warp streamed to FFmpeg. Screenshots stay flat.
- **REQ-027, scene ambience** (`render/ambience.py`): 8 procedural beds, set per shot or per storyboard, mixed at about 14 LU under the voice.
- **REQ-023, chart shots from the storyboard:** an inline ChartSpec whose sources must be cited, drawn by `render_chart` and never split.

An independent review found 0 blockers, 3 minors and 3 nits, all fixed. One minor was a pre-existing mix bug: room tone with no music crashed the graph. The proof run (`smoke3`) reached LOCK 3 in 444.5 s with parallax, a chart and two ambience beds.

## Current Pipeline Gate
Gate 8 recorded with the verdict **SHIP to the operator**: no requirement is FAIL. AC-001's upload waits on the operator-only steps:
- set `verified_on` for all five licences (now including depth-anything-v2);
- run `studio youtube-auth`;
- open the locks with `studio approve`.

Tests: `STUDIO_SLOW=1 .venv/bin/python -m pytest -q` gives 201 passed. The default suite gives 199 passed and 2 skipped.

## Files Changed (this section)
- **New:** `studio/providers/parallax.py`, `studio/render/ambience.py`, `tests/test_parallax.py`.
- **Edited:**
  - `schemas.py`: chart and ambience fields.
  - `shotplan.py`: chart and ambience, the clamped snap.
  - `pipeline.py`: chart render, frame-aligned durations, renderer in the clip key, ambience in B8.
  - `assemble.py`: the ambience input; the `[key]` sink.
  - `gpu.py`: flat routing, `VERSION`.
  - `providers/__init__.py`: `parallax`.
  - `checks`: chart sources.
  - formats: character-narrative and product-story now use parallax; story formats gain the `depth` role.
  - `licenses.yaml`: depth card read 2026-11-16.
  - `studio-director.md`, `studio-make` SKILL.
  - 05/06/07/08 docs.
- **Not committed:** everything is still uncommitted on `feat/real-media-studio`.

## Open Items
- The fable's clips predate the new clip key. A `redo --from B6` would re-render all 22 Wan clips, about 2 h, so do it only if the picture changes.
- Spot foley synced to on-screen action is not generated; the scene bed covers REQ-027 as written.
- Unchanged from the section below: DEBT-005, 006, 007, 008, and the NOT-TESTED REQ-013/014 tolerances, NFR-006 for the other formats, and NFR-013.

---

