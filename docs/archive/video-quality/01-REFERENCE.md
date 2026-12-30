# 01: The reference reel and the benchmarks every presenter model is scored against

The operator set the quality target with a sample reel. This document measures it and turns
it into thresholds. A candidate presenter model (S2V, EchoMimicV3, LongCat, LTX-2 and any
others) passes only when its output meets them. Every number here comes from
`scripts/video_quality_score.py` or from ffprobe/ffmpeg on 2026-11-22. Rows that need a
person's eye say so.

## 1. The file

| | |
|---|---|
| Source | `/mnt/c/Users/pawan/Videos/Screen Recordings/SampleVideo.mp4` |
| sha256 | `f068e6f856efbb76af879f10c007d1af2b9fd437bc8e55416ab505b0be13ee11` |
| Size | 5,447,641 bytes |
| Copy in the repo | **Not made during Task 1.** `data/reference/` was added to `.gitignore` after Task 1; at the time it was not covered by `.gitignore`: only `data/models/`, `data/assets/`, `data/cache/`, `data/youtube/`, `data/autopilot/`, `data/reports/` and `data/metrics/` are. A 5.4 MB video of third-party content would be picked up by `git add -A`. The analysis read the source in place. Adding `data/reference/` to `.gitignore` would let it be copied; the frames and scores this task wrote are already in that folder, and are untracked rather than ignored. |

**What the file actually is.** It is a Windows screen recording of a Facebook reel playing in
a browser, not the reel file itself. That has four consequences, and every measurement below
allows for them:

1. The page frame is 596x972. The reel sits inside it at x 19–552 and y 8–956, so about
   **534x949** pixels of it are visible. It is 9:16, almost certainly a 1080x1920 original
   shown at half size.
2. The player UI is burned into the picture: a mute icon, a search icon, the account bar
   ("Anything Goes · AI content"), the caption line and a progress bar. Picture metrics were
   therefore taken on a clean band, `--crop 532:610:20:80` (x 20–552, y 80–690). That band
   keeps every face and stays clear of the captions and the UI.
3. **The audio track is digital silence:** −91 dB mean and max, silent from 0 to 22.93 s.
   The recorder did not capture system audio, so the reel's lip-sync cannot be scored (§5).
4. The reel is AI-generated. The account labels it "AI content", "#AIStory #AIAction". The
   target is therefore a kind of output that current generators can already produce, not
   live-action footage.

## 2. Technical profile (ffprobe)

| Property | Value |
|---|---|
| Container | MP4 (`mp42`, compatible `mp41isom`), created 2026-11-21T14:14:26Z |
| Duration | 22.967 s (video), 22.933 s (audio) |
| Overall bitrate | 1.90 Mb/s |
| Video codec | H.264 High, level 3.1, yuv420p, encoder "AVC Coding" |
| Resolution | 596x972 captured. About 534x949 of that is the reel. |
| SAR / DAR | 1:1 / 149:243 |
| Frame rate | r 30/1, avg 30/1 (constant), time base 1/30000 |
| Frames | 689 (counted) |
| Video bitrate | 1.70 Mb/s |
| Audio | AAC LC, 48 kHz, stereo, fltp, 192 kb/s. **All silence.** |

## 3. Shot structure

Cuts were found with ffmpeg's scene score (`select='gte(scene,0)',metadata=print`). Six
frames score between 0.33 and 0.48, and no other frame scores above 0.08, so the cuts are
clean hard cuts. The recording ends 1.2 s into shot 7.

Framing comes from the face-box height over the frame's **short side**. The short side is
used, not the height, so that a 9:16 reel and a 16:9 candidate of the same shot size fall
into the same class. The classes are close-up ≥ 0.45, medium close-up ≥ 0.28,
medium ≥ 0.12, and wide below that. Camera motion is the median optical-flow vector of each
frame pair. A median speed under 4 px/s counts as static; a speed above that with a
consistent direction counts as a pan or push; otherwise handheld. The speaker column comes
from the burned captions and the visible mouth, because the audio is silent.

| Shot | Start–end (s) | Length | Frames @30 | Cut score | Content (seen) | People | Framing (face/short side) | Face px | Camera (px/s, kind) | Speaking on screen |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.000–3.167 | 3.17 s | 95 | — | Man driving, rain on the windscreen; turns his head toward the passenger at about 2.2 s | 1 | medium close-up (0.40) | 212 | 6.0, slow drift (classed pan) | Yes, man: "Sylvia took our spot / should we just wait" |
| 2 | 3.167–7.533 | 4.37 s | 131 | 0.38 | Woman in the passenger seat, man's profile soft in the foreground | 2 | medium close-up (0.40) | 212 | 6.4, handheld | Yes, woman: "it's our spot to begin with / she takes it and we still…" |
| 3 | 7.533–11.200 | 3.67 s | 110 | 0.33 | Through the driver's window: the man leans out and opens the door, the woman behind him | 2 | medium (0.27) | 144 | 3.6, static | Yes, woman in the background: "how did I end up with such a useless man" |
| 4 | 11.200–14.867 | 3.67 s | 110 | 0.48 | Man walks across the car park and bends to a white car (full body) | 1 | medium (0.21), profile | 112 | 16.9, tracking pan | Yes, man in profile: "Sylvia this spot belongs to my family" |
| 5 | 14.867–17.233 | 2.37 s | 71 | 0.38 | Man leans down to the car window | 1 | medium close-up (0.39) | 208 | 4.2, slow drift (classed pan) | Yes, man: "could you maybe park somewhere else" |
| 6 | 17.233–21.767 | 4.53 s | 136 | 0.40 | Woman in the white car behind glass with reflections. The window lowers, then she speaks. | 1 | medium close-up (0.43) | 226 | 2.9, static | Second half, woman: "get your hands off my car" |
| 7 | 21.767–22.967+ | ≥1.20 s | 36 | 0.47 | Wide shot, three men by the car, two with their backs to camera | 3 | wide (0.10) | 54 | 3.2, static | No |

**Cadence.** The six complete shots last 2.37–4.53 s, mean 3.63 s and median 3.67 s. That
is 15.7 cuts per minute, and every cut changes the angle. Four of the seven shots are
single-subject medium close-ups on a speaking face; the others are a medium, a walking
medium and a wide. No shot is locked off. Every one drifts at between 2.9 and 16.9 px/s.

`data/reference/frames/contact-sheet.png` has one frame per shot. Full-resolution frames are
`shotN-mid.png`, and face crops of the four speaking close shots are `shot{1,2,5,6}-face.png`.

## 4. Measured values per shot

All values are from `video_quality_score.py --crop 532:610:20:80` on each shot cut from the
recording. The JSON for each shot is in `data/reference/scores/ref-shotN.json`.

| Shot | Face sharp. | Frame sharp. | Noise σ | Flicker | Luma | Contrast | Saturation | Body motion mean / p95 (px/s) | Head yaw / pitch range (°) | Mouth activity | Blinks/min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 15.1 | 28.7 | 0.42 | 0.35 | 80 | 36.7 | 0.24 | 8.7 / 27.5 | 79 / 14 | 0.0176 | 57 |
| 2 | 13.8 | 37.2 | 0.45 | 0.48 | 78 | 46.0 | 0.30 | 31.0 / 94.8 | 58 / 36 | 0.0257 | 28 |
| 3 | 18.8 | 57.9 | 0.48 | 0.45 | 83 | 45.5 | 0.21 | 57.4 / 201.2 | *(two faces)* | 0.0197 | *(n/a)* |
| 4 | 23.5 | 48.1 | 0.41 | 0.46 | 106 | 63.7 | 0.23 | 46.6 / 97.5 | *(profile)* | 0.0173 | *(n/a)* |
| 5 | 18.9 | 27.4 | 0.41 | 0.37 | 90 | 48.0 | 0.25 | 16.3 / 37.4 | 39 / 28 | 0.0201 | 0 |
| 6 | 11.6 | 20.4 | 0.38 | 0.47 | 53 | 43.2 | 0.32 | 23.4 / 52.8 | 42 / 13 | 0.0289 | 27 |
| 7 | 46.9 | 117.1 | 0.51 | 0.70 | 84 | 62.0 | 0.19 | 47.6 / 122.7 | *(faces too small)* | *(n/a)* | *(n/a)* |
| **Reference value** | **14.5** (1, 2, 5, 6) | **37.2** (all) | **0.42** | **0.46** | **83** | **46.0** | **0.24** | **19.9 / 45.1** (1, 2, 5, 6); 31.0 / 94.8 (all) | **50 / 21** (1, 2, 5, 6) | **0.023** | **27** (1, 2, 5, 6) |

Head pose, mouth and blinks are only valid where one face is tracked steadily and seen
roughly from the front. In shot 3 the face box jumps between the man and the woman. Shot 4
is a profile, and shot 7's faces are 54 px or less. Those cells hold the scorer's raw output
in the JSON but are left out of the reference values. The scorer computes one blink rate
per clip; in shots 3 and 4 it came out at 65 and 212 per minute, both artefacts of the bad
tracking. Shot 1's 57/min was checked frame by frame. There is one clear blink at
frames 10–12, a second during the head turn at frames 61–62, and a partial one at frame 53.
That is about 2.5 blinks in 3.2 s, so the count is real.

**Why the reference's sharpness is not a target.** The reel was compressed by Facebook,
downscaled for display, captured, and encoded again at 1.7 Mb/s. Its faces measure 12–19 on
face sharpness. Every generated clip measures higher: S2V 162, EchoMimicV3 113, MuseTalk 56.
Looking at the face crops confirms it: the reference's fine detail (eyelashes, stubble,
hair) is smeared by compression. Its sharpness, noise and flicker numbers are therefore
**floors** for the original reel, not its real values. The thresholds below come from the
production target and the candidates' own visual verdicts instead.

## 5. Lip-sync

The reference cannot be scored. Its audio track is silent, and the scorer returns
`"reason": "the audio track is silent"` rather than a number. Looking at the frames,
mouths open on the captioned words with visible teeth and lip shapes. The reel reads as
in sync, but that is a human verdict, not a measurement.

The scorer's SyncNet path is identical to the one used in the bake-off, and its numbers
match exactly:

| Clip | 2026-11-21 bake-off | `video_quality_score.py` | Δ |
|---|---|---|---|
| S2V (`retime/frames.mp4` + `line.wav`) | 0.87, 40 ms | 0.87, 40 ms (23 windows) | 0.000 |
| EchoMimicV3 (`host01/frames.mp4` + `line.wav`) | 0.682, 0 ms | 0.682, 0 ms (22 windows) | 0.000 |

The path is: mux with `line.wav` (libx264 crf 16, AAC), re-encode with `fps=25` (crf 16),
take MuseTalk's face boxes, then run LatentSync SyncNet. S2V's own file,
`s2v-host01.mp4`, carries ComfyUI's audio track and scores 0.913. That is the "0.913" on
record. The same frames score 0.87 with `line.wav`, so the audio path alone moves the score
by about 0.04. **Always score with `--audio` pointing at the source line.**

## 6. What makes it read as real (from the frames)

These notes come from looking at `contact-sheet.png`, `shot*-mid.png` and `shot*-face.png`.

- **Faces.** Adult faces with stubble, laugh lines, under-eye texture and stray hair. The
  skin is smooth but not waxy. No glasses, so there are no rim artefacts. The detail is
  softened by compression, not by the generator.
- **Light.** Motivated, directional light. Overcast daylight through a car window, with a
  cooler rim on hair. Exteriors are in soft sun. The grade is low-key (mean luma 83 of 255)
  with moderate contrast (46) and saturation (0.24). Every close shot has a shallow depth of
  field: soft backgrounds, and in shot 2 a soft foreground shoulder.
- **Expressions.** The range is strong and readable: contempt and anger in shots 2 and 6,
  exasperation in 5, a deadpan stare that turns to snapping in 6, worry in 1. Brows move,
  the mouth is asymmetric, teeth show. Faces act between words, not only on them.
- **Body acting.** In shot 1 the man drives with his hand on the wheel. In shot 3 he leans
  out of the door, in shot 4 he walks and bends over, in shot 5 he leans in, and in shot 6 a
  hand lowers the window. Movement carries the story, not just the mouth.
- **Environment physics.** Raindrops on the windscreen, a window glass that reflects the
  man and then lowers, parallax through car windows.
- **Camera.** Never locked off. Slow drift, handheld float, one tracking move. The angle
  changes at every cut (reverse shots, through-window shots, over-the-shoulder).
- **Weak spots.** It is still AI. Shot 7 has stiff, mannequin-like posture, and faces are
  slightly over-smoothed. The bar is "good current AI drama", not live action.

## 7. Benchmark table

Each criterion has a numeric target, a human-rubric target (§8), or both. **Auto** means
the scorer measures it. **Human** means a person scores it with the rubric. "Reference" is
the measured reference value; "floor" is the minimum to pass and "target" the value to
match it.

| Priority | Criterion | Metric (scorer key) | How | Reference | Pass floor | Target |
|---|---|---|---|---|---|---|
| Critical | Lip-sync | `lipsync.confidence`, `lipsync.offset_ms` (with `--audio`) | Auto | Not measurable (silent track); reads as in sync | ≥ 0.60 (studio `LIPSYNC_FLOOR`) and \|offset\| ≤ 80 ms (two frames; this task's choice, as the studio checks no offset) | **≥ 0.90 and \|offset\| ≤ 40 ms** |
| Critical | Lip-sync, by eye | rubric L | Human | 4 (judged from the frames against the captions) | ≥ 3 | ≥ 4 |
| Critical | Facial realism | rubric R | Human | 4 | ≥ 3 | ≥ 4 |
| Critical | Facial realism, resolution | `face_height_px` ÷ short side × 1080 | Auto | 212 px in a 532 px wide band, about 430 px at the source's 1080 | ≥ 300 px at 1080 short side on close shots | **≥ 400 px** |
| Critical | Facial realism, mouth interior | `mouth_detail.mean` / `.p10` (open-mouth frames, inner-lip gap ≥ 0.05 face heights; 08-MOUTH.md §2); a gain counts only if `rel_mean` rises with it | Auto | 9.5 (7.0–14.0; p10 5.7–13.3) on shots 1, 2, 5, 6 | mean ≥ 6.5 and p10 ≥ 5.0 | **mean ≥ 7.0 and p10 ≥ 5.6** (the reference's lowest shot) |
| Critical | Expressions | rubric E | Human | 4–5 | ≥ 3 | ≥ 4 |
| Critical | Expressions, head | `head_motion.yaw_range_deg` / `pitch_range_deg` per 4–5 s shot | Auto | 50° / 21° (lowest single-subject shot 39° / 13°) | ≥ 20° / ≥ 10° | **≥ 35° / ≥ 12°** |
| Critical | Expressions, mouth | `mouth_activity` while speaking | Auto | 0.023 (0.018–0.029) | ≥ 0.015 | 0.018–0.035 |
| Critical | Expressions, blinks | `blinks_per_min` | Auto, presence only on short clips | 27 (0–57) | ≥ 1 blink in any 5 s+ clip | 10–40 /min on clips ≥ 10 s |
| Critical | Gestures | `body_motion.p95_px_s` | Auto | 45 (27–95) on single-subject shots | ≥ 25 | **≥ 40** |
| Critical | Gestures, by eye | rubric G | Human | 4 | ≥ 3 | ≥ 4 |
| Critical | Identity | `identity.cosine_mean` / `cosine_min` vs the reference portrait | Auto (SFace, every 5th frame) | n/a (different cast) | mean ≥ 0.70, min ≥ 0.50 | mean ≥ 0.80, min ≥ 0.65 |
| Critical | Identity, by eye | rubric I | Human | n/a | ≥ 4 | 5 |
| Critical | Reference similarity | rubric S | Human | 5 by definition | ≥ 3 | ≥ 4 |
| Critical | Reference similarity, grade | `luma_mean`, `contrast`, `saturation` | Auto | 83 / 46 / 0.24 | luma 50–120, contrast 35–70 | within ±20% of the reference |
| Critical | Reference similarity, cadence | shot length; angle change per cut | Auto (scene cut on the edit) | median 3.67 s (2.37–4.53) | every shot ≤ 6 s | 2–4.5 s, a new angle at each cut |
| High | Body movement | `body_motion.mean_px_s` | Auto | 19.9 (single-subject), 31.0 (all) | ≥ 8 | **≥ 15** |
| High | Camera movement | `camera_motion.speed_px_s` | Auto | 4.2 (2.9–16.9), never locked off | ≥ 2 (may be added in the edit) | 3–17 |
| High | Temporal stability | `flicker` | Auto | 0.46 (0.35–0.70); compression floor | ≤ 0.6 | ≤ 0.45 |
| High | Temporal stability, by eye | rubric T | Human | 4 | ≥ 3 | ≥ 4 |
| High | Sharpness, face | `face_sharpness` (face at 256 px) | Auto | 14.5 (capture-degraded, not a target) | ≥ 80 | **≥ 100** |
| High | Sharpness, frame | `frame_sharpness` (short side 480) | Auto | 37.2 (capture-degraded) | ≥ 40 | ≥ 60 |
| High | Grain | `noise_sigma` | Auto | 0.42 | ≤ 1.0 | ≤ 0.6 |
| High | Delivery format | `resolution`, `fps` | Auto | 1080x1920 at 30 (inferred; 534x949 seen) | ≥ 720 short side, ≥ 24 fps after upscaling and interpolation | 1080 short side, 25 or 30 fps |
| Secondary | Render performance | wall s per output s; peak VRAM; peak RAM | Auto (render log) | n/a | finishes; VRAM ≤ 8,151 MiB with no shared-memory spill; RAM ≤ 20 GB | ≤ 600 s per output second |

How the floors and targets were set:

- **Face sharpness.** The floor of 80 and target of 100 sit between EchoMimicV3 (113),
  which the operator called "sharp face", and MuseTalk (56), which showed visible
  lower-face softening.
- **Head motion.** The MuseTalk clip is a still head with a moving mouth. It reads 7°/3°,
  which is this scorer's noise floor, so the 20°/10° floor sits well above noise.
- **Gestures.** The gesture floor of 25 is just under the seated, hands-on-wheel driver in
  shot 1 (27).
- **Lip-sync.** The 0.90 target comes from MuseTalk after the lead fix (1.0) and S2V (0.87
  to 0.91). No real-footage calibration exists yet (§10).
- **Mouth interior** (added 2026-11-23, Task 8, E24). The operator saw an "empty" mouth on
  the Task 7 master: a flat white, grey or cyan blob with no teeth, tongue or dark gap. The
  metric is the horizontal fine structure inside the inner lips, over the skin's luma, with the
  face scaled to 256 px. On 34 frames labelled by eye it ranks a frame with separate teeth above
  an empty one 93% of the time (AUC 0.93). The reference's four speaking shots read 7.0–14.0;
  the frames labelled empty average 5.4 (4.4–6.9) and those labelled good 8.1. The floor of 6.5
  sits between them, and the target is the reference's lowest shot. A mostly dark interior (an
  open oral gap) is counted, not scored. Sharpening the whole picture also raises it, so a gain
  only counts when `rel_mean` (the same structure over the skin's own) rises too.
- **Render performance.** The operator dropped the 30-minute kill rule. 600 s per output
  second (S2V ran at 511) keeps a 30 s presenter segment overnight, at 5 h.

**The cadence and camera rows are judged on the edit, not on the model.** A
single-shot generator cannot cut; the studio's edit does. A model only has to deliver clean
2–5 s takes at several framings for one line.

## 8. Human rubric (1–5)

A reviewer scores each criterion against the reference frames in `data/reference/frames/`.
They watch at full size and at least twice, once with sound and once muted. Half points are
not allowed. The score is the lowest level whose description fully holds.

| Score | L: Lip-sync | R: Facial realism | E: Expressions | G: Gestures and body | I: Identity (vs portrait) | T: Temporal stability | S: Reference similarity |
|---|---|---|---|---|---|---|---|
| 1 | Mouth unrelated to the words, or still | Plainly synthetic: waxy, warped or doll-like | Frozen face | No movement below the chin | A different person | Boiling textures, morphing features | Nothing in common with the reel |
| 2 | Opens and closes on speech, but the shapes are wrong or visibly late | Plausible at a glance; fails on a second look (eyes, teeth, hairline) | One expression held throughout | Body sways or breathes only | Same type, wrong person | Visible shimmer or drift on a normal watch | One element matches (subject or light) |
| 3 | Shapes broadly right; one or two slips a viewer would notice | Real at a glance; small tells (over-smooth skin, odd teeth) | Expression changes once or twice, but generically | One gesture or lean, mechanical or ill-timed | Recognisable, with drift in some frames | Stable apart from small artefacts on a second look | Same genre and framing, but a flat or stock look |
| 4 | Plosives and vowels land; no slip seen at normal speed | Passes a normal watch; tells only on pause | Expressions fit the line and change within a shot (brows, eyes, mouth) | Purposeful gestures or body acting that fit the line | Same person in every frame; small changes only on pause | No artefact at normal speed | Matches the reel's light, depth of field, framing and acting; a viewer would accept it in the same feed |
| 5 | Indistinguishable from recorded speech, even on frame-stepping | Indistinguishable from the reference's best shots (2, 5) | As expressive as shots 2 and 6: acting between words, asymmetry, micro-expressions | As physical as shots 3–5 (leaning, walking, reaching) with correct hands | Indistinguishable from the portrait | Clean on frame-stepping | Could be cut into the reel unnoticed |

The reference scores itself 5 on S by definition. Its other reference values in the
benchmark table are judgements from the frames: L4, R4, E4–5, G4, T4.

### Publish bar (operator decision, 2026-11-25)

A master is published only when the operator's rubric scores meet every minimum below, and
every automatic floor in §7 also holds.

| Rubric | Minimum to publish | Why |
|---|---|---|
| L lip-sync, R facial realism, I identity, T temporal stability | ≥ 4 | These are the faults a viewer reads as "AI"; at 4 none is seen at normal speed |
| E expressions, G gestures and body, S reference similarity | ≥ 3 | A 4 here is sample-level acting, which is Task 11's goal; requiring it now would block every presenter episode |

The bar is Task 10's pass criterion. Raising E, G or S to 4 is reconsidered after Task 11.

### Operator scores on record

| Master | Date | L | R | E | G | I | T | S | Meets the bar |
|---|---|---|---|---|---|---|---|---|---|
| autotest-EP02 `master.mp4` (306.067 s, sha256 prefix 972004e0428febd0) | 2026-11-28 | 4 | 3 | 3 | **2** | 3 | 4 | **1** | No: R, I, G and S are below their minimums |
| autotest-EP02 round 3, `drop/EP02-round3-review.mp4` (picture plus voice only, 270.8 s, sha256 prefix e75b3893457f7663) | 2026-11-28 | 4 | 4 | 3 | 3 | 4 | 4 | 3 | Yes, at the minimum on E, G and S |

The operator's note on EP02: the character "seems slow and looks far away from realistic".
Asked what "slow" meant, they said the host's speech and lip-sync are slow, and that she is
easy to tell apart as AI while she speaks. The voice half was measured: 145 wpm overall, with
65.1 s of silence (21%) from authored pauses and Kokoro at speed 1.0. From three samples the
operator chose speed 1.1 with pauses capped at 300 / 500 ms (`formats/presenter.yaml`). The
"looks AI" half is not addressed by that change.
The score was given as "F3"; it is recorded as R (facial realism), the only criterion the
rubric has for the face. EP02 passed every LOCK, and B9Q scored it 90/100, so the automatic
gates and the agent reviewers both missed what the operator saw.

Round 3 is the same episode after four changes:
- The voice is at speed 1.1, with pauses capped.
- Cutaways are drawn in a photographic `cutaway_style` instead of the painted episode style.
- The host starts from the approved per-framing stills, with their backgrounds blurred (presenter-v2.3).
- The storyboard is retimed: the opening is a ship under way, the host stays on screen 3.6 s at the question and 3.1 s at the close, and the closing dial card is gone.

It was scored as a picture-plus-voice cut (no music, mix or captions), because B7E had not passed. B7E scored the same cut 80 and failed it on pacing 7 and variety 7, with two faults: a made-up name caption that LongCat burned into wide host shot 27, and a made-up ship name on shot 77's bow. LongCat runs at `cfg: 1.0`, so its negative prompt (which lists "subtitles") has no effect. Nothing yet rejects a clip or still that carries lettering.

## 9. Calibration: the existing outputs against the reference

Every clip was scored by the same command. Candidates were scored on the bake-off path
(`--audio line.wav`); the reference values come from §4. The rubric columns are filled in
only for clips whose rubric scores are on record from an operator review. Otherwise they
say "needs review".

| Metric | Reference | S2V (E2) | EchoMimicV3 (E3) | MuseTalk (E4, pre-fix) | Floor → target |
|---|---|---|---|---|---|
| Source resolution / fps | 1080x1920 at 30 (534x949 seen) | 832x480 at 16 | 1024x576 at 25 | 1280x720 at 25 (2x upscale) | 720 → 1080 short side |
| SyncNet confidence / offset | not measurable | **0.87 / 40 ms** | 0.682 / 0 ms | 0.0 / +80 ms | 0.60 → 0.90, ≤ 40 ms |
| Framing (face / short side) | MCU 0.40 | medium 0.26 | medium 0.25 | close-up 0.51 | — |
| Face px at 1080 short side | ~430 | 284 | 274 | 552 (a 184 px face upscaled 2x) | 300 → 400 |
| Face sharpness | 14.5 (degraded) | 162.2 | 113.1 | 55.7 | 80 → 100 |
| Frame sharpness | 37.2 (degraded) | 148.3 | 96.3 | 53.7 | 40 → 60 |
| Noise σ | 0.42 | 0.90 | 0.47 | 0.56 | ≤ 1.0 → ≤ 0.6 |
| Flicker | 0.46 | 0.22 | 0.23 | 0.36 | ≤ 0.6 → ≤ 0.45 |
| Luma / contrast / saturation | 83 / 46 / 0.24 | 156 / 70 / 0.29 | 155 / 71 / 0.28 | 151 / 72 / 0.29 | within ±20% |
| Camera speed (px/s) | 4.2 (never static) | 0.0 static | 0.0 static | 2.2 static | ≥ 2 (edit) |
| Body motion mean / p95 (px/s) | 19.9 / 45.1 | 8.3 / 32.0 | 2.1 / 3.2 | 3.8 / 7.5 | 8 / 25 → 15 / 40 |
| Head yaw / pitch range (°) | 50 / 21 | 12.7 / 15.5 | 10.4 / 5.4 | 7.2 / 2.6 (still head = noise floor) | 20 / 10 → 35 / 12 |
| Mouth activity | 0.023 | 0.028 | 0.018 | 0.012 | ≥ 0.015 |
| Blinks (5 s clip) | present (27/min) | present (25/min) | **none** | none (still image) | present |
| Identity cosine mean / min (SFace) | n/a | 0.750 / 0.589 (1 of 24 sampled frames had no face) | 0.845 / 0.803 | 0.876 / 0.838 | 0.70 / 0.50 → 0.80 / 0.65 |
| Rubric L / R / E / G / I / T / S | 4 / 4 / 4–5 / 4 / – / 4 / 5 | needs review | needs review | operator: lip-sync "out", static, "unreal" (about L1 E1 G1) | ≥ 3 → ≥ 4 |
| Wall time per output second | n/a | 511 s | 643 s | 35.5 s | ≤ 600 s |
| Peak VRAM | n/a | 7,006 MiB | 7,875 MiB, **spilled** (10.15 GB reserved) | 7,731 MiB | ≤ 8,151, no spill |

Face pixels at 1080 are the face height in the clip, scaled to a 1080 short side.

## 10. Gap analysis: what generated output must achieve

S2V leads the bake-off. Here is what it still lacks against the reference, largest first.

1. **Head and face acting.** Yaw range is 12.7° against the reference's 50°, with a 35°
   target, and the face carries one mild expression. The reference turns heads, reacts
   between words and shows anger and contempt. This is the largest gap, and the one a
   model must close. An edit cannot add it.
2. **Gestures and body.** Mean body motion is 8.3 px/s against 19.9 (target 15), and p95 is
   32 against 45 (target 40). S2V shows one hand gesture, while the reference leans,
   reaches and walks. It sits just above the floor, not at the target.
3. **Face resolution.** The face is 126 px in a 480 px frame, about 284 px at 1080, against
   about 430 px in the reference. Its framing is medium where the reference's dialogue is
   in medium close-up. It needs tighter framing (face about 0.4 of the short side) or a
   larger render, and then upscaling and 16→25/30 fps interpolation. S2V renders 16 fps
   natively.
4. **Look.** S2V is high-key and flat: luma 156 and contrast 70 against 83 and 46. It has
   even front light, the background in focus, and a static camera. The reference is a
   low-key, motivated-light, shallow-focus image with a drifting camera. Prompting and
   grading can close most of this. Camera drift can be added in the edit.
5. **Lip-sync.** 0.87 against the 0.90 target. It passes the floor but is not yet at the
   target. MuseTalk after the lead fix scored 1.0, so MuseTalk on top of S2V's motion is
   one way to close it.
6. **Grain.** Noise is 0.90 against 0.42. It passes the 1.0 floor but is above the 0.6
   target; S2V adds visible grain to skin.
7. **Already at or past the reference:** flicker (0.22) and sharpness. The reference's own
   values here are capture-degraded.

EchoMimicV3 is behind S2V on every critical motion metric: body p95 3.2, yaw 10°, pitch 5°,
no blinks. Its lip-sync (0.682) is also below target, and its peak VRAM spilled. MuseTalk
alone cannot meet the motion criteria at all, because it only redraws the mouth on the
frames it is given. Its value is as a lip-sync pass on top of another model's motion.

## 11. Automatic and human-judged criteria

| Measured automatically | Needs a human verdict |
|---|---|
| SyncNet confidence and offset; resolution, fps, duration; face size and framing class; face and frame sharpness; noise; flicker; luma, contrast and saturation; camera speed and kind; body-motion mean and p95; head yaw and pitch range; mouth activity; blink presence; shot length (on the edit); render time, VRAM and RAM | Lip-sync by eye (L); facial realism (R); expression quality and fit to the line (E); gesture quality, purpose and hands (G); identity (I) until a face-embedding model is installed; temporal artefacts such as morphing and boiling (T); overall similarity to the reel (S) |

The automatic numbers are proxies, and each can be gamed alone. Random jitter raises body
motion, and an over-sharpened face raises sharpness. **A clip passes a criterion only when
both its automatic floor and its rubric floor hold.**

## 12. Limits of the measurements

- **Head pose** uses six DWPose landmarks and a generic 3D head (`solvePnP`), so absolute
  angles are biased. Its noise floor is about 7° yaw and 3° pitch, measured on MuseTalk's
  still head. Use ranges, not absolute angles, and only on single-subject, near-frontal
  shots. Two-person framing (shot 3) and profiles (shot 4) give nonsense.
- **Blinks** count dips in the eye aspect ratio. On a 5 s clip one blink changes the rate by
  12/min, and re-encoding the same S2V frames moved the count from 25 to 12.5/min. Read it
  as present or absent until clips are longer than 10 s.
- **Face tracking** comes from MuseTalk's `get_landmark_and_bbox`: DWPose run on the whole
  frame for one person, with s3fd for presence. On multi-person frames it can jump between
  people. Candidates are single-presenter, so this matters only for the reference.
- **Body motion** is the optical flow outside the face box after the median (camera) flow is
  removed. Parallax in moving-camera shots (shot 4) counts as body motion, so the
  reference's "all shots" value is an upper bound. Hence the single-subject value, 19.9,
  is the one used.
- **Every candidate is re-encoded** (crf 16, `fps=25`) before scoring, exactly as in the
  bake-off. Sharpness and noise therefore measure what survives one H.264 generation.
- **Identity is measured with OpenCV's SFace** (added 2026-11-22, after Task 2's licence
  check: weights Apache-2.0, YuNet detector MIT; training data unnamed on the card, used only
  as an offline metric). SFace cosines run lower than ArcFace's: opencv_zoo gives 0.363 as
  its same-person threshold. To calibrate, four different-person faces from the reel scored
  0.03, 0.12, 0.18 and 0.34 against the host-01 portrait. The thresholds above are set from
  that spread and from the three candidates. S2V's low minimum comes from its head turns,
  because a turned face embeds further from a frontal portrait. Rubric I decides whether the
  drop is a real identity change.
- **There is no Python coding standard in `.agent-spec/coding-standards/languages/`**
  (only ANGULAR.md and JAVA.md). The scorer follows `CONSTITUTION.md` and the style of
  `syncnet_score.py`.

## 13. Needs the operator

1. **A copy of the reel with its audio**, either the original file or a screen recording
   with system audio. That would let the reference's own SyncNet confidence calibrate the
   0.90 target against real dialogue, and it would give a full-resolution picture for the
   sharpness and noise targets.
2. ~~Approval to add SFace and YuNet.~~ Done 2026-11-22: both are in `data/models/face-id/`.
3. ~~Whether `data/reference/` should be gitignored.~~ Done: it is now ignored, and the reel is copied to
   `data/reference/SampleVideo.mp4`.
4. **The rubric scores (L R E G I T)** for S2V and EchoMimicV3, from watching
   `data/models/comfyui/spike/retime/clip25.mp4` and
   `data/models/echomimicv3/spike/host01/clip25.mp4` against the reference frames.

## How to score a new candidate

```bash
data/models/musetalk/.venv/bin/python scripts/video_quality_score.py \
  --src data/models/musetalk/src --video <frames.mp4> --audio <the line it was driven by> \
  --ref-image channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png \
  --out data/reference/scores/<candidate>.json
```

It takes about one minute for a 5 s clip and uses very little GPU memory (s3fd and
SyncNet in fp16). Run it only when nothing heavy is running. For a screen recording, add
`--crop w:h:x:y` to drop the player UI.
