# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-29. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-28 (night) — autotest-EP02 meets the publish bar on round 3; B7E still fails at 80

### Done
- Committed `ae3a170` on feat/presenter-video-quality (not pushed). It contains:
  - The voice at Kokoro speed 1.1, with authored pauses capped at 300 ms inside a beat and 500 ms after it (`formats/presenter.yaml`). The `_paced` band now scales with the chosen speed.
  - Still styles. `ChannelPolicy.host_style` draws every still that has a character in it. The new `cutaway_style` draws every other still as a photograph with no lettering (`_still_style` in `studio/stages/media.py`). When a style is not set, the still uses the episode's style.
  - `renderers/presenter-v2.2.yaml`, which starts each framing from an operator-approved still. `renderers/presenter-v2.3.yaml` is the same with each still's background blurred by depth (Depth-Anything-V2-Small for the depth, YuNet to find the face, and a masked blur). The host's pixels are untouched, and SFace is unchanged at 0.794, 0.773 and 0.834. The operator attested all three stills in `likeness.json`.
  - The retimed EP02 storyboard (B4S, made by studio-director):
    - Shot 0 is a ship under way.
    - A new medium host shot 3 follows "Why that one?".
    - The closing dial card is removed.
    - Shot 77 is re-prompted.
    - The treatment ending changed to `callback`; the operator agreed.
- Operator scores for the round-3 cut (picture plus voice only, `channels/autotest/episodes/EP02/drop/EP02-round3-review.mp4`): **L4 R4 E3 G3 I4 T4 S3, which meets the publish bar** (E, G and S at the minimum). The scores are recorded in `docs/video-quality/01-REFERENCE.md` §8 and in the Task 10 row of ROADMAP.
- B7E across the session: 70, then 80 (photographic cutaways), then 80 (blurred stills and retimed storyboard). Each round failed on pacing or variety being below 8.

### Corrections
- Last session's B7E score of 100 was an over-score. The strict reviews scored the same pipeline 70.
- The first background blur, an Otsu split of the depth map, kept part of the map sharp and blurred a hair strand. It was replaced with a near-region mask that grows out from the face.
- The operator's first `cast-attest` run recorded nothing, probably because it ran outside the repo root and the paths are relative. A re-run from the repo root worked.

### Open
- **B7E fails at 80 (pacing 7, variety 7).**
  - LongCat burned a made-up name caption into wide host shot 27 (86.9–89.3 s).
  - Shot 77's bow still has a ship name.
  - Shots 42–50 are near-identical distant-ship shots, and shot 44 lasts 0.66 s.
  - Proposed fix: change shot 27's framing from wide to medium, reuse the dry-dock still from shot 74 for shot 77, lengthen shot 44, and replace shots 48 and 50 with close-ups.
- **LongCat runs at `cfg: 1.0`, so its negative prompt does nothing.** Nothing yet rejects a clip or still that carries lettering. A check that reads text in the frames and rejects them is needed in code.
- **Also left on Task 10:** the cutaway-versus-presenter-only comparison, and the operator's approval of a mastered cut. Older uncommitted work: the presenter-v1.1, v2, v3, v3.1 and v3.2 yaml files, the v3 tests, and edits to `test_presenter.py` and `test_presenter_v2.py`. Wide shots stay the weakest for identity (0.663).

### Load next session
`channels/autotest/episodes/EP02/edit_review.json`, `channels/autotest/episodes/EP02/storyboard.json`, `renderers/presenter-v2.3.yaml`, `studio/stages/media.py`, `docs/video-quality/ROADMAP.md`

