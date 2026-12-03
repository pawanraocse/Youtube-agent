---
id: 20261126-at-a4-the-director-inven-831557
type: decision
subject: At A4 the director invented an
created: 2026-11-26
source: SESSION-SNAPSHOT 2026-11-25 (night) — Task 10 episode autotest-EP02 at LOCK 1
---
At A4 the director invented an off-screen "chief-engineer" to get past `cast_required: true`. That was a workaround, so the flag was set to false in `formats/presenter.yaml` and A4 was re-ingested with host-01 alone. An assertion in the first rewrite failed on the dropped `ref_image_shas` field, so one ingest recorded the two-character cast before the fix.
