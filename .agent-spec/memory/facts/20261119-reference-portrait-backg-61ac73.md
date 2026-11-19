---
id: 20261119-reference-portrait-backg-61ac73
type: gotcha
subject: Reference portrait background leaks into shots
created: 2026-11-19
source: SESSION-SNAPSHOT 2026-11-19
---
FLUX.2-klein copies a reference portrait's background (and sometimes the whole person) into conditioned shots, so shots are conditioned on a clean plate (likeness.plate_path) and canon 'setting' is never put in a shot prompt.
