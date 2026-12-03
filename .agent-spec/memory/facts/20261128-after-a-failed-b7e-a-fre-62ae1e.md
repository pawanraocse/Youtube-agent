---
id: 20261128-after-a-failed-b7e-a-fre-62ae1e
type: gotcha
subject: After a failed B7E, a fresh
created: 2026-11-28
source: SESSION-SNAPSHOT 2026-11-28 — autotest-EP02 picture passes B7E on the third cut
---
After a failed B7E, a fresh storyboard ingest does not make `make` re-render. The run stays parked on the old review at LOCK2_PICTURE. Run `studio redo --episode <id> --from B6` first; it keeps every file, and content addressing reuses unchanged stills and clips.
