---
id: 20261128-the-figures-standing-in--d897cf
type: gotcha
subject: The figures standing in open water
created: 2026-11-28
source: SESSION-SNAPSHOT 2026-11-28 — autotest-EP02 picture passes B7E on the third cut
---
The figures standing in open water come from NO_FACES in `studio/render/shotplan.py:18` ("any people are small distant figures or seen from behind"), which is appended to every prompt without a character. Rewriting a shot's prompt as empty sea and reframing it from a clifftop, the air or a deck fixed four stills. Two others (shots 14 and 82) still came out with swimmers.
