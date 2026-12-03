---
id: 20261121-lip-sync-spikes-predatin-1fe953
type: gotcha
subject: Lip-sync spikes predating the lead fix
created: 2026-11-21
source: SESSION-SNAPSHOT 2026-11-21
---
data/models/musetalk/spike-out.mp4 was rendered before the LEAD_FRAMES=3 fix, so it still carries the 120 ms lead; judge MuseTalk lip-sync only on clips made after commit 5ed9469.
