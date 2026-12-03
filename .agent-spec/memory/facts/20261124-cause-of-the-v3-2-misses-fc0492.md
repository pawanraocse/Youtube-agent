---
id: 20261124-cause-of-the-v3-2-misses-fc0492
type: gotcha
subject: Cause of the v3.2 misses: LongCat
created: 2026-11-24
source: SESSION-SNAPSHOT 2026-11-24 (evening) — Video quality: v3.2 not adopted, final-v7 is the v2.1 baseline, shot 5 takes running
---
Cause of the v3.2 misses: LongCat renders at 832x480. A close face upscales soft, and a wide face of about 100 px loses likeness, so an identity bar on the still does not predict the video. wide-z3 scored 0.800 as a still and 0.642 in video.
