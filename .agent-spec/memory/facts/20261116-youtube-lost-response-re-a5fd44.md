---
id: 20261116-youtube-lost-response-re-a5fd44
type: decision
subject: YouTube lost-response resume
created: 2026-11-16
source: SESSION-SNAPSHOT 2026-11-16
---
publish writes the resumable session URI to <video>.yt-session.json before the PUT, and a retry sends bytes */size before opening a new session; an expired session can still leave one duplicate.
