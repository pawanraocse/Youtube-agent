---
id: 20261121-musetalk-1-5-mouth-leads-479434
type: gotcha
subject: MuseTalk 1.5 mouth leads audio
created: 2026-11-21
source: SESSION-SNAPSHOT 2026-11-21
---
MuseTalk 1.5's mouth leads its audio by 3 frames (120 ms) per LatentSync SyncNet: delaying the video 0/1/2/3/4 frames scored 0.0/0.5/0.96/1.0/0.54, so scripts/musetalk_run.py delays its output by LEAD_FRAMES=3 before scoring; read a lead off a frame-shift sweep, never off the mean-curve peak, which said 80 ms.
