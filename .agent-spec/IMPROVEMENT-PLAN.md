# Improvement Plan: what is missing and what to add

Written 2026-11-16 from the code, `08-VALIDATION.md` (2026-11-16), `TECH-DEBT-REGISTER.md`,
`TODO.md` and `licenses.yaml`. It answers four asks from the operator: better VFX and
graphics, better audio with a list to choose from, AI humans that tell a supplied story,
and marketing videos for a tool such as gst-buddy.

Revised the same day after a review of outside projects and Claude plugins (section 6):
the graphics layer now uses HyperFrames, and items 0.5, D-6, D-7, F-4 and F-5 are new.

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
| Publish | YouTube, Instagram, Facebook, TikTok and LinkedIn providers, tested against fakes; none yet run for real. Autonomous channels (`lock_policy: auto`) per `AUTONOMY-PLAN.md` | REQ-039 NOT-TESTED; `08-VALIDATION-AUTONOMY.md` |

What the picture does **not** have today: video transitions (every cut is a hard cut;
the only fades in `studio/` are audio `afade`s), title cards, lower-thirds, an end card, a
logo or brand overlay, sound effects, lip-sync (a MuseTalk slot exists; the model is not installed), thumbnails, upscaling, and colour grading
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
| 0.5 | **Live readiness check** (`studio doctor --live`): load each model once, synthesise one line of voice, build and decode a 3-second test MP4, and confirm the OAuth token can read the channel, all without uploading anything. Idea taken from darkzOGx's "Run verified check" | Agent | S |

0.5 **done 2026-11-16:** `studio/doctor.py`. `studio doctor` runs the static checks; `--live` adds the model, clip and channel steps. Not yet run with `--live` on this machine, because it loads FLUX and Wan. The static run today fails on the OAuth client and token (0.2) and on unverified licences for `flux2-klein-4b`, `kokoro-82m` and `faster-whisper` (0.1).

0.4 **done 2026-11-16:** DEBT-008 resolved. `publish` keeps the session URI in `<video>.yt-session.json` before any byte is sent. A retry asks the open session (`bytes */size`): a finished upload returns its id, an open one receives only its missing bytes, and an expired one (404/410) stops for a person instead of risking a second copy. The file is streamed from disk. Tests in `tests/test_publish.py`.

0.2 **note 2026-11-16:** the OAuth consent now asks for `youtube.readonly` as well as `youtube.upload`, because `channels.list` (the `--live` channel check) refuses an upload-only token. Do 0.2 after this change, or run `studio youtube-auth` again.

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

A-1 **done 2026-11-16:** `studio audition --all` renders every Kokoro voice and writes `index.html` with a player, id, language and gender per voice (`studio/providers/kokoro.py` `write_voice_index`). Not yet rendered with the real weights on this machine.

A-2 **code done 2026-11-16, tracks not sourced:** `validate_manifest` in `studio/providers/music.py` refuses any track whose licence is not on the allow-list (CC0-1.0, PDM-1.0, CC-BY-3.0, CC-BY-4.0, Pixabay, own work; never NC, ND or SA), a CC-BY track with no credit, a track with no source URL, unknown moods or platforms, a missing file or a duplicate id. `studio music-check` runs it; `studio doctor` runs it for a format whose music is `library`. A library with one bad entry is refused, not skipped. **Operator:** source the 30–50 tracks by hand into `music/`.

A-3 **done 2026-11-16:** `LibraryMusic.pick` takes tracks of the storyboard's `music_mood` that are cleared for YouTube, and rotates among them by episode id so a series does not repeat one track. No match is narration only, never a track of the wrong mood. A storyboard `music: <track id>` pins one track (the operator's choice at LOCK 2) and is used whatever the format's default provider. Tests: `tests/test_music_library.py`.

A-4 **code done 2026-11-16, effects not sourced:** `studio/render/sfx.py`. With `"sfx": true` in the storyboard, a whoosh starts 250 ms before each dissolve or dip, a click lands as each product screen comes up and an impact on each hero clip, at each effect's `gain_db`, layered with the ambience under the voice. Only CC0, PDM or own-work effects; `studio music-check --sfx` validates `sfx/manifest.json`. Tests: `tests/test_sfx.py`. **Operator:** add CC0 effects to `sfx/`.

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
| V-2 | No titles or name straps | **Brand kit and graphics layer**: title card, lower-third (speaker name and role), chapter cards, end card with call to action and subscribe | Authored as HTML/CSS templates and rendered by **HyperFrames** to transparent ProRes 4444 MOV (`--format mov`; not WebM, whose alpha editors ignore and which loses alpha in open issue #2824), then composited by ffmpeg `overlay`. Adds Node 22+ and headless Chrome as dependencies. Pillow stays the fallback for static cards. Logos are never asked of FLUX (`NO_TEXT` rule in `shotplan.py`) | CPU | HyperFrames Apache-2.0; read the GSAP licence before using its plugins; fonts must be OFL | M |
| V-3 | Text appears only as captions | **Kinetic typography** for key numbers and quotes: word-by-word reveal, scale-in, highlight | Same overlay layer as V-2, timed from the word-level alignment that already exists | CPU | Own code | M |
| V-4 | Shots can differ in tone | **Colour grade per show**: one LUT per bible, applied to every clip before assembly | ffmpeg `lut3d`; the LUT is part of the show bible (H-5) | CPU | Own LUTs or CC0 | S |
| V-5 | Camera moves are repetitive | **More camera grammar**: orbit-style parallax, rack focus from the depth map, slow push on emotion beats, a handheld shake option | Extend `parallax.py` and `kenburns.py` motion kinds | CPU | — | M |
| V-6 | Overlays such as light leaks and particles are absent | **Overlay pack**: film grain, light leaks, dust, vignette, used per show bible | CC0 overlay clips composited with ffmpeg `blend` | CPU | Per file, CC0 only | S |
| V-7 | Stills (1280x720) and Wan clips (1280x704) are scaled to 1080p with Lanczos, which softens detail | **Upscaling** of stills and hero clips | Real-ESRGAN or similar. Check both code and weight licences first | GPU, light | **Unverified** | M |
| V-8 | Hero clips are about 2 s | **Longer, better hero clips** | Keep Wan 2.2. Run the planned LTX-Video spike (TODO G2) only after reading its "Open Weights License 0.X"; a third-party page lists it as a research licence | Wan yes; LTX 2B likely | LTX **unverified** | Spike M |
| V-9 | No thumbnails (REQ-030) | **Thumbnail generator**: host still from FLUX plus three words or fewer of text (TODO A1), 2–3 variants | FLUX still plus the V-2 overlay code | GPU (FLUX, already used) | Allowed | M |

V-4 **done 2026-11-16, ahead of the show bible:** a channel's `channels/<slug>/grade.cube` grades every shot at assembly (`lut3d` in `concat_with_transitions`), except charts and product screens, whose colours carry data or must match the product. No file, no grade. The LUT is not in the step hash, so after changing it run `studio redo --from B6`. When H-5 lands, the bible names this file. Tests in `tests/test_transitions.py`.

H-2 **spike done 2026-11-21:** MuseTalk 1.5 (commit 2536eaf) runs in its own venv, `data/models/musetalk/.venv` (torch 2.11.0+cu128), through `scripts/musetalk_run.py`. mmcv is never installed: the wrapper runs DWPose from its Apache-2.0 ONNX export on the CPU in place of mmpose, and draws a jaw ellipse in place of face-parse-bisenet, so neither the forbidden parser nor resnet18 is loaded. On a 5 s 1280x720 close-up of the autotest host it took 177.5 s wall (landmarks 40 s, UNet 49 s, the rest model load and blending), peaked at 7,731 MiB on nvidia-smi (6,934 MiB in torch) and 4.9 GB of host RAM, so it must run alone on the card, after FLUX and Wan unload. There was no visible seam at the jaw, but the lower face loses fine skin texture (freckles) at MuseTalk's 256 px face resolution. `tests/test_musetalk.py` (slow, skipped without the install) checks that only the lower face changes. **Lip-sync score built 2026-11-21:** `scripts/syncnet_score.py` scores every clip with LatentSync's SyncNet (OpenRAIL++, through MuseTalk's own `musetalk.models.syncnet`). Each 16-frame mouth window is compared with the audio shifted up to ±8 frames. `confidence` is the share of windows whose best-matching audio is the audio actually playing, within one frame; `offset_ms` is where the mean curve peaks. SyncNet found that MuseTalk 1.5's mouth leads its audio by 3 frames (120 ms): with the video delayed 0, 1, 2, 3 and 4 frames the clip scored 0.0, 0.5, 0.96, 1.0 and 0.54, and a still mouth scored 0.125. The wrapper therefore delays its video by 3 frames, then scores the result. On the 5 s close-up that gave confidence 1.0 and offset −40 ms, against the 0.6 floor at LOCK 3. Scoring adds about 60 s per clip. Still open: the identity check (DEBT-005).

V-1 **done 2026-11-16 (dissolve and dip only):** `shots[].transition` in the storyboard (`cut` default, `dissolve`, `dip_black`). `concat_with_transitions` in `studio/render/assemble.py`: a dissolve is an xfade centred on its cut, a dip is two fades meeting at the cut, and an all-cut picture is still a stream copy. Whip-pan and match-cut are not built. A dip was first tried as an `xfade` to black and measured off-centre, so it was rebuilt as fades. Tests in `tests/test_transitions.py`.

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
| D-3 | No A/B packaging (REQ-047) | Title and thumbnail variants recorded per post. Growth experiments from darkzOGx belong here | M |
| D-4 | No feedback loop (REQ-045, REQ-007) | Views, click-through and retention read back into what is made next | L |
| D-5 | Packaging and hook rules (TODO A and B) | `thumbnail_text`, `check_packaging`, banned openings, length check | M total |
| D-6 | Lessons are not gated | **Approval-gated lessons**: collect 24-hour and 7-day evidence per video against one KPI the operator picks; turn it into proposed lessons; a lesson changes future prompts only after the operator approves it. Pattern from darkzOGx; implements D-4 inside the lock model | M |
| D-7 | Comments are never read | **Comment sync**: pull comments on a schedule, cluster questions and objections, and offer them as topic or FAQ ideas at A1. Nothing is ever posted automatically | M |

### W6. Workflow

| ID | Missing | Improvement | Effort |
|---|---|---|---|
| F-1 | Storyboard is reviewed as JSON | **Contact sheet before GPU time**: a page with one low-res still and one line per shot, to approve at LOCK 2 | M |
| F-2 | Locks are always manual (TODO H7) | Per-channel lock policy: `manual`, `notify` or `auto`; publishing stays manual. **DECISION** | M |
| F-3 | The CLI has no one-line start | `studio make "<idea>"` in the CLI, matching the `studio-make` skill | S |
| F-4 | Not yet confirmed that a placeholder can never pass a lock | **Real-media gate**: any asset marked simulated, procedural-fallback or placeholder fails LOCK 3 and blocks publish. Audit the existing checks first; add only what is missing | S |

F-3 **done 2026-11-16:** `studio make "<idea>" --kind epic|product|film|data` picks the format and pack from the studio-make skill's table and runs. Decision taken: the CLI does not think. Without the agent skill it walks as far as determinism goes and stops with exit 4, naming the agent and the `brief` to hand it (or exit 2 at a lock); running the same line again resumes. Test in `tests/test_agent_mode.py`.

F-4 **done 2026-11-16.** Audit: a LOCK 3 opened by a person on a mock master reached B11 on a real publish, because B11 checked only who opened the locks. Added `check_real_media`, which reads `disclosure.json`. It runs at B9 on real publish sets and before every B11 upload. No silent procedural fallback exists: `providers/__init__.py` returns the music the format configures, so `procedural` is not blocked (see §5, decision 6).
| F-5 | Picture review relies on the operator watching | **Automated picture QA** before LOCK 3: sample frames per shot, score "slideshow risk" (share of runtime that is still images with no motion), confirm every promise made in the title or hook appears in the video, and validate inputs before compositing. Ideas from OpenMontage's review list | M |

E-2 **done 2026-11-16:** `tests/test_timeline_tolerances.py` measures the pause (±10 ms) and timeline (±20 ms) on the real ffmpeg concat. The same work found a hang: a zero pause made `apad` pad forever, so `_concat_with_silence` now passes a zero pause through (`anull`).

D-5 **done 2026-11-16 (TODO A1, A2, B3, B4):** `studio/checks/packaging.py`. B1 ingest refuses a title over 100 characters, a set with none within 60, a title with more than two all-caps words, and a missing `thumbnail_text`, one over three words, or one that repeats a content word of the lead title. B3 ingest refuses a filler opening in the first two chunks ("welcome back", "subscribe", "in this video"…) and a script outside the format's length band at 150 wpm with 15 % slack. `thumbnail_text` is optional in the schema so stored packaging still loads. Tests: `tests/test_packaging_checks.py`. The hype-word warning (TODO A4) was built 2026-11-20: `Finding.warn` marks a warning, `check_packaging` warns on 17 hype words in a title or the thumbnail text, and `studio ingest` records the stage and returns the warnings under `warnings`.

E-1 **done 2026-11-16:** DEBT-006 resolved; see the debt register.

E-4 **done 2026-11-16:** `tests/test_regeneration.py` walks the same topic twice on the mock providers, in two studio roots, and requires every one of 182 artefacts (JSON, WAV, PNG, MP4) to be byte-identical. Marked `slow` (about two minutes); `pytest -m "not slow"` skips it in a quick loop. Model output stays out of scope, as T-4 decided.

F-5 **partly done 2026-11-16, completed 2026-11-18 by the autonomy work:** `slideshow_risk` in `studio/render/shotplan.py` reports the share of runtime that is a flat asset shot. On a `lock_policy: auto` channel, `check_picture_quality` blocks LOCK 2 above `max_slideshow_risk` (default 0.6, set per channel in `channel.yaml`), and `policy.check_promise` blocks LOCK 3 when fewer than half the promise's words are said in the script. On a manual channel the operator's own review at each lock is that check.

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
| 0 | 0.1–0.5, F-4 | Nothing is proven until one real upload exists | 1–2 days |
| 1 | A-1, A-2, A-3, V-1, V-2 (HyperFrames), V-4, A-4 | Largest visible gain, CPU only; one new dependency (Node 22) | 1–2 weeks |
| 2 | P-1, P-2, P-4, V-9, P-5 | Makes gst-buddy marketing real; reuses the Phase 1 graphics layer | 1–2 weeks |
| 3 | H-1, H-5, H-2 spike, then H-2 and H-6 | AI humans: supplied story first (no GPU), then lip-sync once the spike proves it fits | 2–3 weeks |
| 4 | V-3, V-5, V-6, V-8 spike, V-7 | Polish and hero quality, after licences are read | 1–2 weeks |
| 5 | H-3, H-4, D-1 to D-7, F-1, F-2, F-5 | Identity check, more platforms, learning and automated picture QA | Ongoing |
| Any time | E-1 to E-5, stale-record fix | Small; fit between phases | — |

GPU rule for every new stage: one model resident at a time, the VRAM fraction cap stays
on, and quantised weights are saved once and loaded after that (see `gpu.py`).

---

## 5. Decisions only the operator can make

1. **Lock policy** (F-2): keep three manual locks, or allow `notify` for some channels.
2. **Licences to read before code**: ACE-Step 1.5 (A-6), LTX-Video Open Weights License
   0.X (V-8) and the upscaler (V-7). MuseTalk's helper weights (H-2) were read on 2026-11-21: all are allowed except face-parse-bisenet, which is forbidden (CelebAMask-HQ), so the spike must replace it (`licenses.yaml`).
3. **Cloud spend**: stays at zero. Cloud video or lip-sync would be a recurring cost and
   needs an explicit yes.
4. **First channel to polish**: gst-buddy (marketing) or a story channel. Phase 2 and
   Phase 3 can swap.
5. **Node 22 in the studio**: HyperFrames (V-2) brings Node 22+ and headless Chrome into a
   Python project. The alternative is Pillow-only graphics, which are static.
6. **Procedural music at LOCK 3** (F-4): **Resolved 2026-11-16: not blocked.** `ProceduralMusic`
   is the format default, not a fallback, so the real-media gate lets it through.

---

## 6. Outside projects and plugins reviewed (2026-11-16)

Sources: the darkzOGx repository, the Claude plugin directory (searched for youtube, video
generation, content creation, text to speech, video editing, social publishing), GitHub
topic lists (video-generation, video-automation, youtube-shorts, ai-video), three 2026
round-ups of video MCP servers, and the licence pages of the main candidates. This is a
broad sweep, not an exhaustive one.

| Project | Licence | Verdict | What we take |
|---|---|---|---|
| HyperFrames (heygen-com/hyperframes) | Apache-2.0 | **Adopt** | Graphics layer for V-2, V-3, P-2, P-4 and thumbnail text |
| Remotion | Source-available; free for individuals and companies of up to three people, paid above that | Not chosen | Same job as HyperFrames; the licence changes if the team grows |
| darkzOGx/youtube-automation-agent | MIT (JavaScript, cloud models) | Ideas only | 0.5 live readiness check, F-4 real-media gate, D-6 approval-gated lessons, D-3 growth experiments, D-7 comment sync |
| OpenMontage | AGPLv3 | Ideas only, no code | F-5 picture QA; its pipeline list confirms the missing formats: screen demo (P-1, P-3), presenter (H-6), clip factory (P-5), dubbing (A-7) |
| shorts-kit | Not read | Look at for A-4 | Fact ledger and CC0 sound-effects library; read its licence first |
| TubeAlfred YouTube plugin | Remote service, cost not checked | Maybe later | Read-only competitor and keyword research for A1 |
| Abracadabrax thumbnail plugin | Paid credits | Skip | Breaks zero marginal cost; V-9 covers thumbnails |
| Hyper Marketing, AdvisorPPC plugins | Paid services | Skip | Ad-account management, not production |
| Social Media Skills plugin | — | Skip | Mostly prompting guides for cloud generators |
| ffmpeg MCP servers (mcp-video, ffmpeg-mcp-lite) | Various | Skip | The pipeline already drives ffmpeg in code |
| Hosted editors (invideo, Descript, Kapwing MCP) | Subscriptions | Skip | Recurring cost and cloud processing |
| MoneyPrinterTurbo and similar | MIT | Skip | Stock-footage assembly, an older approach than generated shots |
