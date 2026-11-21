---
id: 20261120-b4s-ingest-does-not-rewi-14bf83
type: gotcha
subject: B4S ingest does not rewind
created: 2026-11-20
source: SESSION-SNAPSHOT 2026-11-19
---
studio ingest --stage B4S records a revised storyboard but does not rewind the episode, so make resumes at B11 and re-renders nothing; run studio redo --from B6 to re-render stills and reset LOCK 2 and LOCK 3.
