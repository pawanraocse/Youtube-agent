# Technical Debt Register

> **Location**: `.agent-spec/TECH-DEBT-REGISTER.md`
> Technical debt is normal, but it must be documented. The `@REFACTOR` persona and the `/agent-spec-debt` skill interact with this file.

---

## Active Technical Debt

| ID | Date Logged | Component | Description | Severity | Fix Effort | Status |
|----|-------------|-----------|-------------|----------|------------|--------|
| — | — | — | No open table entries. DEBT-005, DEBT-007 and DEBT-010 are open below. | — | — | — |

## Resolved Debt

| ID | Date Resolved | Component | Resolution |
|----|---------------|-----------|------------|
| `DEBT-000` | YYYY-MM-DD | `AuthFilter` | Replaced custom JWT validation with standard Spring Security OAuth2 resource server library. |
| `DEBT-002` | 2026-11-20 | `studio/autopilot.py`, `studio/__main__.py` | The last seven raw `store.conn.execute` calls outside `studio/core/` (veto, report, metrics, status) now go through named `Store` methods: `list_episodes`, `latest_gate`, `episode_posts`, `live_posts`, `set_post_views`. `rg 'conn\.(execute|commit)' studio --glob '!studio/core/*'` finds nothing. |
| `DEBT-009` | 2026-11-20 | `studio/core/schemas.py`, `studio/core/state.py` | Dropped the dead `ref_image_shas` and `likeness_checked_at` fields from `Character` and from the `characters` table insert. The sign-off lives only in `likeness.json`. Old `cast.json` files still load, because Pydantic ignores the extra keys, and existing databases keep the unused columns. |
| `DEBT-001` | 2026-09-16 | `studio/checks/__init__.py` | The three FFmpeg analysis probes no longer swallow failure. `_loudness` and `_mono_loudness` route stderr through a shared `_loudnorm_measurement`, which raises a `RuntimeError` naming the file when the JSON block is absent or the encode exited non-zero; `_freeze_spans` raises on a non-zero exit rather than reporting a broken master as freeze-free. They still parse stderr rather than using `check=True`, because loudnorm exits 0 and writes its measurement there — the swallowing, not the stderr-parsing, was the defect. Covered by `tests/test_checks.py::test_a_failed_loudnorm_probe_names_the_file_not_a_json_error`. |

---

## How to Log Debt
When the agent discovers a violation of SOLID or Clean Code principles but is not currently tasked with fixing it (e.g., during a feature implementation), it must:
1. Log a new entry in the "Active Technical Debt" table.
2. Alert the human developer that debt was logged.

## Debt Severity Definitions
- **CRITICAL**: Security vulnerability, data loss risk, or massive performance bottleneck. Must fix before next release.
- **HIGH**: Major architectural violation (God object, circular dependency) that slows down development.
- **MEDIUM**: Code smell, missing test coverage, or minor inefficiency.
- **LOW**: Style violation or minor cleanup needed.

## DEBT-003 — RESOLVED 2026-09-12: the mono fold-down check could never pass

`studio/checks/__init__.py` compared a master's integrated loudness against the loudness
of its own mono downmix and flagged a drop above 3.0 LU as phase cancellation. Measured
on real files: a dual-mono master drops exactly 3.00 LU with nothing wrong with it,
because BS.1770 sums channel power and two identical channels carry twice the power of
one. Every narration-led mix is close to dual mono, so the finding fired on correct
masters and LOCK 3 could not open.

Fixed by subtracting the 10*log10(2) channel-sum offset and thresholding the remainder
at 1.5 LU. The threshold is placed on measurement, not taste: dual mono leaves 0.0 LU
after the offset, fully uncorrelated L/R leaves 2.99, and a phase-inverted pair folds to
silence. A narration mix with a wide music bed lands near 0.7. A mono master is now
skipped entirely rather than downmixed against a channel it has not got.

The check had a phase-inversion fixture all along; what was missing was the assertion
that the *conforming* fixture produces no fold-down finding. That assertion is now in
`test_conforming_vertical_master_passes`, alongside two new tests covering the dual-mono
artefact and the single-channel case.

## DEBT-004 — RESOLVED 2026-09-12: mock video was static, so B10 and B11 had no coverage

`MockVideo` rendered a held colour frame and `MockImage` rendered a flat colour field.
The freeze check was right and the mock was wrong. Together with DEBT-003 this stopped
every mock walk at B9, so `b10_multiply` and `b11_distribute` were exercised by no
end-to-end run: M0's stated acceptance had not held since commit ff509e7 added the
production standard, and was not re-run afterwards.

Fixed in both providers, because either alone was insufficient — a pan across a flat
colour field still produces identical frames. `MockImage` now draws a grid over its
deterministic colour, and `MockVideo` does a slow crop-and-pan at 30 fps, which is what
`parallax2d` will actually do. Cost is nil: a crop-and-pan measured 0.35 s against 0.36 s
for the still encode it replaced, and the full mock walk runs in 44.4 s against a 60 s
budget, against 43.9 s recorded before the regression.

M0's acceptance now passes end to end again: all fifteen stages, a master and eight
verticals. `tests/test_agent_mode.py` asserts it, so it cannot silently lapse a second
time.

## DEBT-005 — OPEN 2026-11-15: no deterministic identity check (TODO H2)

Character consistency is enforced by construction, not measured: every shot that names a
character is conditioned on that character's reference portrait (FLUX.2 klein multi-reference),
and the portrait is generated once per character version. A visual check of the first
Ramayana stills showed the face, crown and wardrobe held across shots, but nothing in
`checks/` would catch a drifted face. The planned `check_identity` needs an embedding model
with a commercial licence (InsightFace/ArcFace weights are non-commercial; DINOv2 is
Apache-2.0 but is not a face model) and a threshold calibrated on real stills. Until then
LOCK 2 is the identity check, by eye.

## DEBT-006 — RESOLVED 2026-11-16: pipeline.py exceeds the 400-line ceiling

Resolved: `Context` moved to `studio/core/context.py` (with `read_json(name, default)` and
`register_cast()`, which replaced eight copies of read-if-exists and the `_cast` helpers),
`GateBlocked` and `AwaitingAgent` to `studio/core/errors.py`, B5–B10 to
`studio/stages/media.py`, B11 to `studio/stages/publish.py`, and the voice concat to
`studio/render/assemble.py:concat_with_silence`. `pipeline.py` is now the runner, the text
stages and the gates, about 260 lines. `studio.pipeline` still exports `Context`,
`GateBlocked`, `AwaitingAgent` and every stage function.

Original record:

`studio/pipeline.py` grew to about 550 lines with the real B5/B6/B8/B10/B11 stages. Shot
planning moved to `studio/render/shotplan.py`; the media stages should follow into their
own module once `Context` and the halt exceptions move to `studio/core`, which is what
blocks the split today (a circular import).

## DEBT-007 — OPEN 2026-11-15: product-story asset shots need captured screens

The product pack bans drawn user interfaces, and `motion: asset` shots need real
screenshots of the product. Capturing them needs the product running locally (backend,
auth, seeded synthetic data). Until an operator captures them into
`channels/<slug>/assets/`, product stories show people and context, never a screen.

## DEBT-008 — RESOLVED 2026-11-16: YouTube upload can duplicate after a lost response

`publish` writes the session URI (with size, title and opening time) to
`<video>.yt-session.json` before any byte is sent. A retry asks that session how far it got
(`Content-Range: bytes */<size>`):

- 200/201: the upload finished; its id is returned and nothing is sent again.
- 308: the session is still open; only the missing bytes are sent (`Content-Range:
  bytes <next>-<last>/<size>`), on the same session.
- 404/410: the session expired, and whether it finished can no longer be asked. `publish`
  stops with a `PublishError` naming the title and the sidecar, so a person checks YouTube
  Studio before anything is uploaded again. No automatic second session.
- Anything else (5xx, 401): raises and keeps the sidecar, so the next retry asks again.

The file is streamed from disk (an open file handle with `Content-Length`), never read into
memory. A re-rendered master (different size) never resumes the old session. Tests:
`tests/test_publish.py` (lost response, partial resume, expired 404/410, 503, streaming,
changed file).

Original record:

`studio/providers/youtube.py` PUTs the whole file to the resumable session and records
the video id only from that response. If the connection drops after Google has the bytes,
no id is recorded and a retry starts a new session — a second, unlisted copy. Fix: keep the
session URI, and on retry send an empty PUT with `Content-Range: bytes */<size>` (the
documented status query) to learn whether it completed. Also stream the file instead of
`read_bytes()`. Severity low while uploads are manual and unlisted.

## DEBT-009 — RESOLVED 2026-11-20: cast.json likeness fields are dead and read as unchecked

Resolved by dropping both fields (see the Resolved table). Original record:

`Character.likeness_checked_at` and `ref_image_shas` (studio/core/schemas.py:158-162) are
stored in the `characters` table, and nothing reads them. The real sign-off is
`channels/<slug>/characters/<id>/likeness.json`, written by `studio cast-attest`. Two
compliance reviews of autotest-EP01 reported the null field as drift. Nothing is
mis-gated; the cost is a reviewer's confusion. Fix: drop the two fields, or fill them from
`likeness.status()` at B6. Either is a schema change, so it waits for a calm tree.

## DEBT-010 — OPEN 2026-11-22: the original presenter path feeds MuseTalk 30 fps

Logged by video-quality Task 6 (`docs/video-quality/06-PIPELINE.md` §8). On a channel without
`presenter_render`, `stages/media.py:_lipsync` hands MuseTalk the 30 fps Ken Burns clip. MuseTalk
keeps a video input's own rate (`get_video_fps` in its `scripts/inference.py`), so its output is
30 fps and the clip rate is not the defect. Two things are: its 3-frame lead correction
(`scripts/musetalk_run.py`, `LEAD_FRAMES = 3`, commit 5ed9469) was measured on a **25 fps** clip, so
at 30 fps it delays 100 ms, not the measured 120 ms; and its audio windows are cut at 50/30 Whisper
frames per video frame, a rate the model was not trained at. Its clip length is
`floor(audio_s x 30)` frames, which can differ from the shot's `frame_ms` by a frame. Nothing has
measured the effect: no episode on disk has a presenter shot (02-AUDIT §1).

The Task 6 fallback (`providers/presenter.py:Presenter._fallback`) already does it right: Ken Burns
at 30, resampled to 25 for MuseTalk, conformed back to 30 fps and the exact shot length
(`tests/test_presenter.py::test_an_uninstalled_renderer_falls_back_only_when_the_config_allows_and_says_so`).
Fix: give `_lipsync` the same 25 fps input and conform, then score one Ken Burns presenter shot with
`scripts/video_quality_score.py` before and after. It was left alone because Task 6 must keep the
path without `presenter_render` exactly as it was.

