---
id: 20261025-gate-trace-reports-false-8ad257
type: gotcha
subject: gate trace reports false DROPPED
created: 2026-10-25
source: SESSION-SNAPSHOT 2026-10-25; .agent-spec/sdlc/08-VALIDATION.md
---
agent-spec-gate.py trace lists a requirement as DROPPED when it is only absent from the gate 02-08 documents: it does not parse range citations such as REQ-008-011 (so 009 and 010 look dropped) and it does not count a requirement that is already built and tested, so the M1 spine looks dropped too. Check the PRD section 5 milestone roadmap and the test files before treating a DROPPED entry as lost.
