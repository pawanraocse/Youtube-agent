---
id: 20261129-presenter-seed-ignores-f-993271
type: gotcha
subject: presenter seed ignores framing
created: 2026-11-29
source: conversation
---
A presenter shot seed comes only from start_ms, end_ms and take (shot_seed in studio/stages/media.py _present). Changing framing or prompt does not change the seed; set take in the storyboard (StoryboardShot.take) to re-roll.
