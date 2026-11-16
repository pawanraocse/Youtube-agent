# Improvement Plan: what is missing and what to add

Written 2026-11-16 from the code, `08-VALIDATION.md` (2026-11-16), `TECH-DEBT-REGISTER.md`,
`TODO.md` and `licenses.yaml`. It answers four asks from the operator: better VFX and
graphics, better audio with a list to choose from, AI humans that tell a supplied story,
and marketing videos for a tool such as gst-buddy.

Effort: **S** is under half a day, **M** is a day or two, **L** is several days.
Every item stays inside the two hard limits: 8151 MiB of VRAM (RTX 5070 Laptop) and zero
marginal cost. Anything that breaks either limit is marked **DECISION**.

---

## 1. Where the studio stands today

| Area | State | Evidence |
|---|---|---|
| Topic to research, seasons and episodes | Built | `08-VALIDATION.md` mode 1 |
| Product feature to video (gst-buddy) | Built, but screens are missing | `product-story` format; DEBT-007 |
| AI film with AI characters | Built and proven end to end | `fablelab-EP01`: 22 Wan shots, master at LOCK 3 |
| Stills | FLUX.2 [klein] 4B, NF4 | `studio/providers/gpu.py` |
| Motion | Ken Burns, 2.5D parallax (Depth-Anything-V2-Small), Wan 2.2 TI2V-5B hero clips | `kenburns.py`, `parallax.py`, `gpu.py` |
| Voice | Kokoro-82M, per-character voices, `studio audition` | REQ-012, 016, 019, 021 PASS |
| Captions | Word-level, burned in | REQ-028 PASS |
| Music | Procedural ambient pad only; `music/manifest.json` has 0 tracks | `studio/providers/music.py` |
| Ambience and room tone | Built; spot foley is not | REQ-027 PASS, with that caveat |
| Mix and master | -14 LUFS, -1.5 dBTP, music ducked and high-passed at 200 Hz | `studio/render/assemble.py` |
| Publish | YouTube only, unlisted, never yet run for real | REQ-039 NOT-TESTED |

What the picture does **not** have today: video transitions (every cut is a hard cut;
the only fades in `studio/` are audio `afade`s), title cards, lower-thirds, an end card, a
logo or brand overlay, sound effects, lip-sync, thumbnails, upscaling, and colour grading
across shots. Stills are generated at 1280x720 and Wan clips at 1280x704, then scaled to
the 1920x1080 master with Lanczos (`gpu.py`).

Stale records to fix (S): the status column of `01-REQUIREMENTS.md` disagrees with gate 8
on 18 rows. Gate 8 passed REQ-008, 012, 015, 016, 017, 018, 019, 020, 021, 023, 024, 025,
027, 028, 033, 034, 036 and 049, but the table still marks them Missing, Partial or
Specified. In `TODO.md`, H1 (real media) and H8 (AI disclosure) are done, H4's `story-v1`
rubric exists, and H3's one-line start exists as the `studio-make` skill. Update both so
the next planning pass starts from the truth.

---

## 2. Before anything else: the first real publish

The studio blocks a real upload until the operator does these. Only the operator can do
the first three.

| # | Step | Owner | Effort |
|---|---|---|---|
| 0.1 | Read each model card and set `verified_on` in `licenses.yaml` (5 weights) | Operator | S |
| 0.2 | Create the Google OAuth client and run `studio youtube-auth` | Operator | S |
| 0.3 | Open the three locks with `studio approve` | Operator | S |
| 0.4 | Fix DEBT-008: resume an interrupted upload with an empty `PUT` and `Content-Range: bytes */<size>` instead of starting a new session, so a dropped response never makes a second copy. **Do this before 0.3.** | Agent | S |

**Done when:** one master is on YouTube as unlisted and its video id is recorded.

---

## 3. Workstreams

### W1. Audio: choice, music, sound effects

| ID | Missing today | Improvement | How | Runs on 8 GB | Licence | Effort |
|---|---|---|---|---|---|---|
| A-1 | No way to browse voices before picking one | **Voice catalogue**: one sample per Kokoro voice, same passage, with id, accent and gender, as an HTML page with players | Extend `studio audition` to render all voices and write an index page | CPU | Apache-2.0, already allowed | S |
| A-2 | Music library is empty | **Curated music library**: 30–50 tracks tagged by mood, tempo and length, each with licence and per-platform clearance in `music/manifest.json` | Source CC0 and CC-BY tracks (Openverse, ccMixter) by hand; refuse NC and ND tracks; CC-BY credit goes into the description automatically | CPU | Per track, recorded in the manifest | M |
| A-3 | Music cannot be picked per episode | **Music picker**: the storyboard names a mood per scene; `LibraryMusic` picks a matching track; the operator can override at LOCK 2 | `LibraryMusic` already exists; add mood tags and a `music:` field to the brief | CPU | — | S |
| A-4 | No sound effects | **SFX library and placement**: whooshes on transitions, clicks on UI shots, impacts on hero shots, stingers on title cards | A tagged CC0 SFX folder plus a placement rule in the shot plan, mixed under the voice like ambience | CPU | Per file, CC0 only | M |
| A-5 | No spot foley | Foley synced to on-screen action | Later. Needs action tags in the storyboard. A local generative SFX model needs a licence check first | — | Unverified | L |
| A-6 | Score is a generic pad | **Local music model** for custom scores | ACE-Step 1.5 is named in the plan (D-6) but has no `licenses.yaml` entry. Read its licence and measure VRAM before any code | Unmeasured | **Unverified** | M |
| A-7 | English only | **Hindi dub** as a second audio track (REQ-022) | Kokoro Hindi voices are an open question in `licenses.yaml`. Audition them first | CPU | Allowed, quality unknown | L |

**Done when:** an episode can be made with a voice and a music track picked from a list,
and its master carries sound effects on transitions.

### W2. AI humans: a supplied story, told by consistent, speaking characters

| ID | Missing today | Improvement | How | Runs on 8 GB | Licence | Effort |
|---|---|---|---|---|---|---|
| H-1 | A finished story cannot be supplied (REQ-002, deferred) | **`studio story <file>`**: take the operator's story, skip research and writing, and go straight to cast, storyboard and render | New entry stage that writes the script artefact B4 expects, then runs B4S onward | CPU | — | M |
| H-2 | Characters move but never speak on camera | **Lip-sync on speaking shots** (REQ-048) | MuseTalk: code MIT; the model card says the trained model is usable "for any purpose, even commercially". Runs as its own GPU stage after Wan unloads. Start with a one-day spike: one 5-second close-up. **Install risk:** the RTX 5070 is Blackwell (compute capability 12.0) and `.venv` runs torch 2.11.0+cu128; MuseTalk needs `mmcv`, `mmdet` and `mmpose`, which may have no prebuilt wheels for this pair. The spike's first hour is "does it install"; if it does not, use a separate venv or a lip-sync model without mmcv | Expected yes (about 4 GB fp16 per a third-party report; not measured here) | Model OK. Check its helper weights (sd-vae-ft-mse, DWPose, face-parsing, S3FD) one by one | Spike M, provider L |
| H-3 | Face drift is caught only by eye (DEBT-005) | **`check_identity`**: compare every shot's face with the character's reference portrait and fail below a threshold | Needs a face-embedding model with a commercial licence. InsightFace/ArcFace weights are non-commercial. Search first, then calibrate on real stills | CPU or GPU | **Unresolved** | L |
| H-4 | A look-alike of a real person is not refused (REQ-010) | Refuse at character registration | Same embedding problem as H-3, plus a policy rule in the director prompt | — | Same as H-3 | M |
| H-5 | No show bible (REQ-011) | **Show bible locked before episode one**: look, locations, audio palette | A `bible.json` beside `cast.json`, validated by a check, read by every prompt | CPU | — | M |
| H-6 | No talking presenter format | **Presenter format**: the host speaks to camera, lip-synced, between product or story shots | New format YAML once H-2 works | GPU | Follows H-2 | M |

**Done when:** a supplied 300-word story becomes an episode in which the host speaks one
line on camera, lip-synced, and every shot of that character passes the identity check.

### W3. VFX and graphics

| ID | Missing today | Improvement | How | Runs on 8 GB | Licence | Effort |
|---|---|---|---|---|---|---|
| V-1 | Every cut is a hard cut | **Transitions**: cross-dissolve, dip to black, whip-pan and match-cut. The storyboard names one per cut; the default stays a cut | ffmpeg `xfade` in `studio/render/assemble.py`. `xfade` overlaps two clips and shortens the total, so each clip is rendered longer by half the overlap on each side; the cut point and the voice timeline do not move. A test asserts the master length is unchanged | CPU | ffmpeg | M |
| V-2 | No titles or name straps | **Brand kit and graphics layer**: title card, lower-third (speaker name and role), chapter cards, end card with call to action and subscribe | Drawn by our own code (Pillow) as transparent overlays, then composited by ffmpeg. Logos are never asked of FLUX (`NO_TEXT` rule in `shotplan.py`) | CPU | Own code; fonts must be OFL | M |
| V-3 | Text appears only as captions | **Kinetic typography** for key numbers and quotes: word-by-word reveal, scale-in, highlight | Same overlay layer as V-2, timed from the word-level alignment that already exists | CPU | Own code | M |
| V-4 | Shots can differ in tone | **Colour grade per show**: one LUT per bible, applied to every clip before assembly | ffmpeg `lut3d`; the LUT is part of the show bible (H-5) | CPU | Own LUTs or CC0 | S |
| V-5 | Camera moves are repetitive | **More camera grammar**: orbit-style parallax, rack focus from the depth map, slow push on emotion beats, a handheld shake option | Extend `parallax.py` and `kenburns.py` motion kinds | CPU | — | M |
| V-6 | Overlays such as light leaks and particles are absent | **Overlay pack**: film grain, light leaks, dust, vignette, used per show bible | CC0 overlay clips composited with ffmpeg `blend` | CPU | Per file, CC0 only | S |
| V-7 | Stills (1280x720) and Wan clips (1280x704) are scaled to 1080p with Lanczos, which softens detail | **Upscaling** of stills and hero clips | Real-ESRGAN or similar. Check both code and weight licences first | GPU, light | **Unverified** | M |
| V-8 | Hero clips are about 2 s | **Longer, better hero clips** | Keep Wan 2.2. Run the planned LTX-Video spike (TODO G2) only after reading its "Open Weights License 0.X"; a third-party page lists it as a research licence | Wan yes; LTX 2B likely | LTX **unverified** | Spike M |
| V-9 | No thumbnails (REQ-030) | **Thumbnail generator**: host still from FLUX plus three words or fewer of text (TODO A1), 2–3 variants | FLUX still plus the V-2 overlay code | GPU (FLUX, already used) | Allowed | M |

**Done when:** a master carries transitions, a title card, lower-thirds, an end card and
one colour grade, and a thumbnail is written beside it.

### W4. Marketing videos for a product (gst-buddy and similar)

| ID | Missing today | Improvement | How | Effort |
|---|---|---|---|---|
| P-1 | No real screens, so product stories show no UI (DEBT-007) | **Screen capture stage**: run the product locally with synthetic data and capture the screens each `asset` shot names | Scripted browser capture (Playwright) into `channels/<slug>/assets/`; never a drawn UI | M |
| P-2 | Screens appear as flat stills | **UI callouts**: zoom into the region, highlight box, cursor path, click ripple, numbered steps | Overlay layer from V-2 on `flat` shots; the zoom box comes from the shot spec | M |
| P-3 | No screen recordings | **Screen-recorded flows**: a 5–10 s recording of the actual click path | Same Playwright script, recording video instead of stills | M |
| P-4 | No call to action or links (REQ-040) | **End card and description links**: product URL, trial offer, affiliate links from video one | Channel config field plus the V-2 end card | S |
| P-5 | No short clips (REQ-038) | **6–8 verticals per episode**, each with its own hook | `studio/render/verticals.py` exists. Wire it to real masters and a 9:16 reframe | M |
| P-6 | One format only | **More marketing formats**: 30 s feature teaser, 60 s problem/solution, 3 min walkthrough, customer-story reenactment | New `formats/*.yaml` reusing the product pack | S each |

**Done when:** a gst-buddy episode shows real screens with callouts, ends on a call to
action with the product link, and yields at least six verticals.

### W5. Distribution and learning

| ID | Missing | Improvement | Effort |
|---|---|---|---|
| D-1 | YouTube only (REQ-039) | Facebook, Instagram and TikTok publishing, by API where possible, or a drop folder | L |
| D-2 | No policy check before LOCK 1 (REQ-050) | Script checked against platform policy, with the reason when refused | M |
| D-3 | No A/B packaging (REQ-047) | Title and thumbnail variants recorded per post | M |
| D-4 | No feedback loop (REQ-045, REQ-007) | Views, click-through and retention read back into what is made next | L |
| D-5 | Packaging and hook rules (TODO A and B) | `thumbnail_text`, `check_packaging`, banned openings, length check | M total |

### W6. Workflow

| ID | Missing | Improvement | Effort |
|---|---|---|---|
| F-1 | Storyboard is reviewed as JSON | **Contact sheet before GPU time**: a page with one low-res still and one line per shot, to approve at LOCK 2 | M |
| F-2 | Locks are always manual (TODO H7) | Per-channel lock policy: `manual`, `notify` or `auto`; publishing stays manual. **DECISION** | M |
| F-3 | The CLI has no one-line start | `studio make "<idea>"` in the CLI, matching the `studio-make` skill | S |

### W7. Engineering debt

| ID | Item | Effort |
|---|---|---|
| E-1 | DEBT-006: split `studio/pipeline.py` (about 550 lines, ceiling 400) once `Context` moves to `studio/core` | M |
| E-2 | Tests for REQ-013 and REQ-014 tolerances (pause ±10 ms, timeline ±20 ms) | S |
| E-3 | Measure GPU hours for `character-narrative` and `data-explainer` (NFR-006) | S |
| E-4 | Bit-identical regeneration test (NFR-013) | S |
| E-5 | Prune duplicate weights in `data/models/hf` (the FLUX transformer appears both as a folder and as a single 7.3 GB file). Confirm by hash, and get the operator's explicit yes, before deleting anything | S |

---

## 4. Sequence

Each phase finishes with a real render that the operator watches before the next starts.

| Phase | Contents | Why this order | Rough size |
|---|---|---|---|
| 0 | 0.1–0.4 | Nothing is proven until one real upload exists | 1 day |
| 1 | A-1, A-2, A-3, V-1, V-2, V-4, A-4 | Largest visible gain, CPU only, no licence risk | 1–2 weeks |
| 2 | P-1, P-2, P-4, V-9, P-5 | Makes gst-buddy marketing real; reuses the Phase 1 graphics layer | 1–2 weeks |
| 3 | H-1, H-5, H-2 spike, then H-2 and H-6 | AI humans: supplied story first (no GPU), then lip-sync once the spike proves it fits | 2–3 weeks |
| 4 | V-3, V-5, V-6, V-8 spike, V-7 | Polish and hero quality, after licences are read | 1–2 weeks |
| 5 | H-3, H-4, D-1 to D-5, F-1, F-2 | Identity check, more platforms and learning | Ongoing |
| Any time | E-1 to E-5, stale-record fix | Small; fit between phases | — |

GPU rule for every new stage: one model resident at a time, the VRAM fraction cap stays
on, and quantised weights are saved once and loaded after that (see `gpu.py`).

---

## 5. Decisions only the operator can make

1. **Lock policy** (F-2): keep three manual locks, or allow `notify` for some channels.
2. **Licences to read before code**: ACE-Step 1.5 (A-6), LTX-Video Open Weights License
   0.X (V-8), the upscaler (V-7), and MuseTalk's helper weights (H-2).
3. **Cloud spend**: stays at zero. Cloud video or lip-sync would be a recurring cost and
   needs an explicit yes.
4. **First channel to polish**: gst-buddy (marketing) or a story channel. Phase 2 and
   Phase 3 can swap.
