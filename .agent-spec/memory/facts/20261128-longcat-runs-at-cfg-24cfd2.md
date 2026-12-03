---
id: 20261128-longcat-runs-at-cfg-24cfd2
type: gotcha
subject: LongCat runs at `cfg
created: 2026-11-28
source: SESSION-SNAPSHOT 2026-11-28 (night) — autotest-EP02 meets the publish bar on round 3; B7E still fails at 80
---
LongCat runs at `cfg: 1.0`, so its negative prompt does nothing. Nothing yet rejects a clip or still that carries lettering. A check that reads text in the frames and rejects them is needed in code.
