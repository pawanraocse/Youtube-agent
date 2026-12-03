---
id: 20261125-two-task-9-10-runs-were--cb6040
type: gotcha
subject: Two Task 9.10 runs were stopped
created: 2026-11-25
source: SESSION-SNAPSHOT 2026-11-25 — Video quality: shot 5 fixed by a head-turn prompt, final-v8 adopted as the v2.1 baseline
---
Two Task 9.10 runs were stopped by the stall guard: a 228 s gap during the cooldown, then about 55 min mid-render, which hung LongCat holding 6,830 MiB. A third stop came during scoring. All three were the laptop sleeping (the operator confirmed it), not 0x154 crashes. The app's keep-awake hold stops idle sleep only.
