---
id: 20261116-apad-pad-dur-0-never-end-abdcd3
type: gotcha
subject: apad pad_dur=0 never ends
created: 2026-11-16
source: SESSION-SNAPSHOT 2026-11-16
---
ffmpeg apad with pad_dur=0 pads forever and the process never exits; a zero pause must use anull, as _concat_with_silence now does.
