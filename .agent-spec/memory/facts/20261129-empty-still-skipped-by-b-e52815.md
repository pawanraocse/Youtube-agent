---
id: 20261129-empty-still-skipped-by-b-e52815
type: gotcha
subject: empty still skipped by B6
created: 2026-11-29
source: conversation
version: 2
supersedes: 20261129-the-ep02-storyboard-edit-94e337
---
An interrupted B6 can leave a 0-byte still in stills/. b6_shots in studio/stages/media.py skips any still that already exists, so the next run animates an empty file. Look for 0-byte stills after a crash and move them aside before re-running.
