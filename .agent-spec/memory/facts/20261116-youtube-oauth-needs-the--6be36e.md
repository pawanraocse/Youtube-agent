---
id: 20261116-youtube-oauth-needs-the--6be36e
type: gotcha
subject: YouTube OAuth needs the readonly scope
created: 2026-11-16
source: studio/providers/youtube.py
---
channels.list (the studio doctor --live channel check) refuses a token that has only youtube.upload, so SCOPE asks for youtube.upload and youtube.readonly. A token consented before 2026-11-16 must be re-made with studio youtube-auth.
