---
id: 20261128-the-b6-render-failed-onc-da76b3
type: constraint
subject: The B6 render failed once because
created: 2026-11-28
source: SESSION-SNAPSHOT 2026-11-28 — autotest-EP02 picture passes B7E on the third cut
---
The B6 render failed once because the memory guard killed the scorer at MemAvailable 1756 MB, below its 2500 MB floor. The operator's project-x Java/IntelliJ debug sessions held 6 to 11 GB. Ask the operator to close them before any render.
