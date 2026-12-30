# F3: reference-style motion videos (plan, 2026-12-30)

Status: **plan approved 2026-12-30; P0 to P5 done and the framework complete; P6 (a pilot) waits for a topic.** The approved plan, with the
operator's decisions, is summarised in "Operator decisions" below.

## What the operator asked for

> can we also use this free set up? just by giveing ref -- making cool videos -- lets plan for it
> in our tool too -- Keep it as one way of making videos -- full feature --

The setup in the reel the operator shared (Facebook reel 2088613115180351, 29 December 2026) is
Hyperframes for animation, FFmpeg for cutting, Whisper for captions, a TTS model for the voice,
and two or three reference reels from which a style sheet is written. The studio already has
FFmpeg, Whisper and a TTS model. This plan adds the other two parts: a style taken from
reference videos, and Hyperframes motion graphics. Together they become a new format next to
`faceless`, `presenter`, `ai-film` and the others.

## The idea in one paragraph

The operator gives a topic and two or three reference videos they like. The studio measures
how those videos are made (pacing, cuts, captions, colour, type, motion, sound) and writes that
down as the channel's style. The script is written as usual and goes through LOCK 1. The
director then storyboards the episode as motion-graphics scenes (kinetic text, numbers,
icon lists, charts, split screens, stills with overlays), each styled from the measured
reference. Hyperframes renders the scenes on the CPU in headless Chrome. The voice, captions,
music, mix and Shorts are made as they are today. No GPU is needed, so a video renders in
minutes, not hours, and costs no GPU hours against the revenue floor.

## What was checked

| Item | Finding | Confidence |
|---|---|---|
| Hyperframes | HeyGen's open-source framework: HTML, CSS and JavaScript compositions rendered to a deterministic MP4 through Puppeteer and FFmpeg. Licence Apache-2.0 (github.com/heygen-com/hyperframes, LICENSE; release v0.8.193 on 24 October 2026). Needs Node.js 22 or later and FFmpeg. Runs locally; the paid "Pro" plan only adds hosted models, which this plan does not use. | HIGH for the README's claims, read 2026-12-30; not yet installed or run here |
| Node.js on this machine | v22.23.4 | HIGH |
| GSAP | Some Hyperframes blocks vendor GSAP under the "GSAP Standard License", which is not an OSI open-source licence (CREDITS.md). It must be read before any GSAP block is used in a published video. Until then, only blocks without GSAP, or our own CSS and Web Animations code, are allowed. | HIGH that the licence differs; its terms are not yet read |
| Existing drawn shots | `studio/render/drawn.py` already captures an HTML page's `render(t)` frame by frame in headless Chrome with the network off. It is the fallback renderer if Hyperframes is rejected. | HIGH |
| Hyperframes skills | Hyperframes ships Claude Code skills, among them `/hyperframes` (authoring) and `/reverse-any-video` (rebuilding a video as an editable project). They are a reference for the template library, not a dependency. | MEDIUM, from the README |

## Rights: what a reference may and may not be used for

A reference is studied, never reused.

- The studio measures a reference and writes numbers and words about it. No frame, clip,
  sound, music, font file, logo or text from a reference ever enters a render.
- The operator gives the references as links or files. The agent downloads a linked reference
  only to analyse it, keeps it in `data/references/<channel>/` (never committed, never
  published), and deletes it when the operator asks.
- A style is a combination of measurements (cut rate, caption size, palette). Copying one
  creator's signature look exactly (their mascot, their layout, their intro) is out of scope;
  the style check below warns when a scene matches a reference too closely.
- Fonts come only from families whose licence allows embedding in video (Google Fonts under
  OFL, for example). The licence is recorded beside each font in the template library.

## The new stage: R1, reference study

R1 runs once per channel, in Lane A after A4, and again whenever the operator gives new
references. Its owner is `studio-director`, and code does the measuring.

**Measured in code (FFmpeg, Whisper, Python):**

| Measure | How |
|---|---|
| Cuts per minute and shot-length spread | FFmpeg scene detection (`scdet`) |
| Words per minute of the voice, and the length of pauses | Whisper word timings, the same as the WER gate |
| Caption cues: words per cue, cue duration | Whisper timings against on-screen text changes |
| Palette | Colour clustering on frames sampled every half second |
| Loudness, music share, sound effects per minute | FFmpeg `ebur128` and onset detection on the audio |
| Text on screen per minute | Change in text regions across sampled frames |

**Judged by the director from contact sheets:** caption placement, case and weight; type
style (serif, sans, condensed, hand-drawn); transitions (cut, slide, zoom, whip, mask); motion
feel (snappy, floating, bouncy); the hook in the first two seconds; how the video ends.

**Output:** `channels/<slug>/style_ref.json` (the numbers and choices, with which reference
each came from) and a new section in `channels/<slug>/STYLE.md` the operator can read and edit.
The operator approves the style before any episode uses it. It is a new lock, **LOCK 0:
style**, opened only with `studio approve <slug> LOCK0_STYLE --as <name>`.

## The format: `motion`

A new `formats/motion.yaml`, made with `studio make "<topic>" --kind motion --ref <link> --ref <link>`.

| Setting | Value |
|---|---|
| Stages | A1 to A4, R1, B1 to B4 (LOCK 1), B4S, B5, B6, B7 (LOCK 2), B8, B9 (LOCK 3), B10, B11 |
| Masters | 16:9 long video and 9:16 Short, or 9:16 only, chosen per channel |
| Picture | Every shot is a motion-graphics scene rendered by Hyperframes; stills (FLUX) only where a scene asks for a picture, inside a frame or behind text |
| Shot vocabulary | `kinetic_text`, `number`, `list`, `chart`, `compare`, `quote`, `still_overlay`, `map`, `title` |
| GPU budget | 0 for motion scenes; about 15 s per FLUX still where one is used |
| Voice, captions, music | As today: Kokoro or the channel's voice, Whisper word timings, procedural music; the caption style comes from `style_ref.json` |

## The renderer: `hyperframes` provider

- **Template library**, `studio/render/motion/`: one HTML template per shot type. Each one
  reads its text, numbers and timings from params, and its fonts, colours, easing and
  transitions from `style_ref.json`. They start from Hyperframes blocks that carry no GSAP, plus
  our own CSS and Web Animations code.
- **Composition:** B6 writes one Hyperframes composition per episode from the storyboard and
  the voice timeline, then runs `hyperframes lint` and `render` through `studio.style.hyperframes` (never `npx`) in a
  sandboxed working folder under `data/cache/motion/<hash>/`. The cache is keyed by
  composition hash, so unchanged scenes are never redrawn, the same as stills and clips today.
- **Isolation:** Hyperframes is installed in its own folder (`data/tools/hyperframes/`, with
  a pinned version in a lockfile), not in the repository's dependencies. Rendering runs with
  the network off, the way `drawn.py` does, so a composition cannot fetch anything.
- **Fallback:** if Hyperframes fails or is rejected at the licence check, the same templates
  render through `studio/render/drawn.py`.

## Checks before LOCK 2

| Check | Pass mark |
|---|---|
| Style match | Cuts per minute, mean shot length and words per caption cue within 25% of the reference average; palette and type choices as in `style_ref.json` |
| Not a copy | No scene's layout and palette both match one reference's frame closely (a perceptual-hash distance check on sampled frames) |
| Text fits | Hyperframes lint passes; no text box overflows; text contrast at least 4.5:1 |
| Timing | Every on-screen word appears within 150 ms of its spoken word |
| Rights | No reference media in the render inputs; every font has a recorded licence |

## Build order

| Phase | Work | Done when |
|---|---|---|
| P0 | Read the GSAP Standard License. Install Hyperframes in `data/tools/hyperframes/`, render its sample composition offline, time it. The scout records the result in `licenses.yaml`. | A 30 s sample renders here with the network off; the licence decision is written down |
| P1 | R1 reference study: the measuring code, the director's brief, `style_ref.json`, the STYLE.md section and LOCK 0 | Three references give a style the operator can read; tests cover each measure |
| P2 | Template library (the nine shot types) and the `hyperframes` provider, with the `drawn.py` fallback | Each template renders in both 16:9 and 9:16 from params alone |
| P3 | `formats/motion.yaml`, `make --kind motion --ref`, the director's storyboard rules for the new shot types, the style checks | A mock walk runs end to end in tests |
| P4 | One pilot episode, **only when the operator asks for one** | The operator watches it at LOCK 2 |

P0 to P3 render nothing but test clips. Each phase ends with the operator's review before the
next one starts.

## Operator decisions (2026-12-30)

| Topic | Decision |
|---|---|
| References | Links or files, whichever the operator has. The agent may also search YouTube, Instagram Reels, Facebook Reels and TikTok and propose references for the operator to pick. YouTube references are studied from storyboard frames and the transcript, never downloaded. |
| Style | LOCK 0: the operator approves each channel's style once, after a 10 s sample. |
| Output | A 16:9 long video and 3 to 5 vertical Shorts or Reels per episode. |
| Visuals | Motion graphics plus FLUX stills. |
| Voice | An AI narrator chosen from audition samples, or made from a voice sample, but only the operator's own voice or one with written consent. No cloning model is installed; the scout must find one with a commercial licence first. |
| Languages | Hindi and English from the start. |
| GSAP | Allowed. The licence was read on 2026-12-30: our use is a Permitted Use (see `licenses.yaml`). |

## P0 result (2026-12-30)

- Hyperframes 0.10.82 (npm, Apache-2.0) and GSAP 3.15.0 are installed in `data/tools/hyperframes/`,
  pinned by its lockfile and outside the repository's dependencies. `hyperframes doctor` passed
  every required check. Telemetry is off with `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1`.
- A 30 s 1920x1080 test composition (Hindi and English kinetic text, a counting number, a list)
  rendered in 41.0 s of wall time on the CPU, with 408 MB peak RSS. That run also downloaded
  chrome-headless-shell 158.0.8127.107 once. Devanagari conjuncts and the nukta render correctly
  with a vendored Noto Sans Devanagari.
- The composition loads only local files (GSAP and the font are vendored, not fetched from a CDN).
- **Not done: a render with the network cut off.** In a network namespace Hyperframes needs its
  localhost server, and the nested user namespace that keeps file ownership readable stalled at
  "Measuring capture speed" until it was stopped. A user systemd scope with `IPAddressDeny=any`
  did not block traffic. P4 must solve this (Hyperframes' `--docker` mode with no network, or a
  lint that refuses any non-local URL in a composition) before a real master.
- Lint wants each scene as its own sub-composition (`data-composition-src`). P4's templates follow
  that.
- Hyperframes ships `measure` (cuts, events, motion, look of a video file) and `audio` (onsets,
  loudness, silence). P2 should try them as the R1 measures before writing its own.

## P1 result (2026-12-30)

`studio refs` (`studio/refs.py`, models `RefCandidate` and `RefCandidates` in `studio/core/schemas.py`,
tests in `tests/test_refs.py`):

| Command | What it does |
|---|---|
| `refs add --channel <slug> --file <video>` | Copies the file to `data/references/<slug>/R<nn>.<ext>`, checks with ffprobe that it is a readable video and records its length |
| `refs add --channel <slug> --url <post>` | Records a YouTube, Instagram, Facebook or TikTok post. A YouTube post is never downloaded (`analysis: frames+transcript`) |
| `refs add ... --url <post> --media-url <mp4>` | For Instagram, Facebook and TikTok only: fetches the post's public MP4 once for analysis, https only, video content types only, capped at 300 MB |
| `refs find --channel <slug> --theme "<words>" [--platforms ...]` | Prints the studio-researcher brief: platforms, rules, the candidates schema, where to write and the ingest command |
| `refs ingest --channel <slug> --input <file>` | Validates the candidates, checks each URL is on its stated platform, ranks by views per follower (unknown followings last, by views) and writes `channels/<slug>/ref_candidates.json` |
| `refs add --channel <slug> --pick <rank>` | Adds a ranked candidate, with its `why` as the note |
| `refs list` / `refs remove --id R<nn>` | Lists the registry, or drops one entry and deletes its media file |

The CLI does no searching and reads no page: the agent finds posts and their MP4 addresses with
its own tools (constitution §3, judgement and determinism never mix). The researcher's brief rules
are in `.claude/agents/studio-researcher.md`, "Reference videos for a motion channel".

## P2 result (2026-12-30)

R1 and LOCK 0 are in `studio/style.py`, run through `studio refs`. The models (`StyleRef`,
`contrast_ratio`, `MOTION_FONTS`, `MOTION_EASES`) are in `studio/core/schemas.py`, the sample
template is `studio/render/motion/sample.html`, and the tests are in `tests/test_style.py`.

| Command | What it does |
|---|---|
| `refs measure --channel <slug> [--id R<nn>]` | Measures each reference video and writes its contact sheet (6x4, whole video) and hook strip (4x2, first 2 s) beside its media |
| `refs measure --id R<nn> --transcript <txt> --seconds <n> --sheet <image>` | A YouTube reference, which is never downloaded: words per minute from its transcript, and its storyboard frames as the sheet |
| `refs study --channel <slug>` | The studio-director R1 brief: every reference with its measures and images, the averaged measures, the StyleRef schema |
| `refs style --channel <slug> --input <file>` | Validates the director's StyleRef, writes `style_ref.json` (measured + judged, with the reference ids each value came from) and the marked section of `STYLE.md`, and records LOCK 0 as waiting |
| `refs sample --channel <slug> [--hi ... --en ...]` | Renders the 10 s sample (hook line, a number, a caption cue) in the style, with Hyperframes, to `channels/<slug>/style/sample.mp4`, plus its sheet |
| `approve <slug> LOCK0_STYLE --as <name>` | The operator's decision, after watching the sample |
| `refs list` | Also reports the style's status: missing, changed since ingest, waiting, or approved by whom and when |

**Measures** (one reference, about 60 s on the CPU; most of that is Whisper):

| Measure | Source |
|---|---|
| Cuts per minute, mean, median and 90th-percentile shot length | `hyperframes measure cuts` |
| Screen changes per minute (things appearing, disappearing, changing) | `hyperframes measure events` |
| Brightness, contrast, saturation, warmth | `hyperframes measure look` |
| Integrated loudness, sound kind (voice, music) | `hyperframes audio --quality fast` (signal only, never HeyGen's hosted services) |
| Onsets per minute at strength 0.6 or more | the same; voice syllables count too, so it compares pace between videos and does not isolate sound effects |
| Words per minute over the stretch someone speaks | the studio's Whisper (small, CPU) |
| Palette, 5 colours with their share | NumPy k-means on one frame a second |

Hyperframes found 21 cuts in an 84.5 s Short where FFmpeg `scdet` at threshold 10 found 14,
so the measures use Hyperframes rather than the `scdet` named in the plan.

**LOCK 0 is bound to one exact style.** `style_ref.json` carries the hash of its content.
Ingesting a different style supersedes any earlier decision, ingesting the same one keeps it,
and a hand edit of the file makes `style_status` report it changed and unapproved.

**Checks in place:** text and accent contrast of at least 4.5:1 on the background; fonts only
from `MOTION_FONTS` (licensed families); every judgement cites existing reference ids; the
sample composition refuses any remote `src`, `href` or `url()`; Hyperframes lint shows no errors.

**Trial** (scratch root, on our own S4E4 Short as the reference): measuring took 58 s and the
sample rendered in 21.3 s. Measured 16.3 cuts/min, mean shot 3.52 s, 93.8 words/min and
-14.1 LUFS. No real reference has been added to any channel yet.

`.gitignore` now covers `data/references/` and `data/tools/`, which were not ignored before
this phase (nothing in them had been committed).

## Hyperframes and the Windows display (2026-12-30)

Two forced restarts that day followed Hyperframes renders. The P0 render at 11:41 and the offline
attempts at 11:50 to 12:03 ended in a restart at 12:04, and the LOCK 0 sample render at 13:00 hung
the Windows display until a restart at 13:22. Each render came with a burst of `misc dxg` errors in
the kernel log (85, 88, 28, 14 and 127 lines), and Linux itself kept running. `npx` on this machine
was also the Windows one (`/mnt/c/nvm4w/nodejs/npx`).

`studio.style.hyperframes()` is now the only way the studio runs Hyperframes:

- It uses Linux Node 22 or later (`~/.nvm`), and never a Node under `/mnt/`.
- It hides `/dev/dxg` in a private mount namespace (`unshare -rm`, bind-mounting `/dev/null`), so
  Chrome draws on the CPU. `tests/test_style.py` checks that the device inside reads as 1:3 (null).
- It names Chrome by path (`HYPERFRAMES_BROWSER_PATH`), because inside the namespace Hyperframes'
  own lookup refuses the home folder.

After the fix, the measure and lint tests ran with no new `dxg` lines (43 before, 43 after). With
the operator's agreement, the 10 s LOCK 0 sample was then rendered under the fix at 14:16: 7.4 s
of render time (21.3 s before the fix, through Windows Node), peak memory in use 2.2 GB, no new
`dxg` lines (44 before, 44 after), the display stayed up, and the frames match the earlier render.
Keep counting `journalctl -b -k | grep -c dxg` around the first renders of P4.

## P3 result (2026-12-30): voice from a voice sample

Scouted from the model cards; nothing was downloaded or installed.

| Model | Licence (card) | Hindi + English | Size on this 8 GB card | Verdict |
|---|---|---|---|---|
| **Chatterbox Multilingual V3** (Resemble AI), with the Hindi pack `Chatterbox-Multilingual-hi` | MIT | Both; 23 languages | 0.5B: fits | **First choice.** Clones from a reference clip. Every output carries Resemble's Perth watermark, which helps with disclosure |
| Maya 2 Native (Maya Research) | Apache-2.0 for weights and code; the Mimi codec and ECAPA encoder have their own licences, not yet read | Both; 11 Indian languages + English | 2.5B, documented peak about 9.2 GB plus CUDA context: does not fit without offload | Second choice, only if Chatterbox's Hindi fails. No watermark |
| IndicF5 (AI4Bharat) | Not stated on the GitHub repo; the Hugging Face card is gated | Hindi only, no English | 0.4B | Out until its licence is read; it would also need a second model for English |
| OmniVoice (k2-fsa) | Weights **CC-BY-NC** | 600+ languages | about 3 GB | **Forbidden** (added to `licenses.yaml`) |

**Proposed bake-off (not run; it needs your OK).** Install Chatterbox in its own venv under
`data/tools/` and clone from a 10 to 20 s clip of **your own voice**, recorded by you. Read the
same E51 Hindi lines and some English lines. Pass marks: Hindi WER with large-v3 no worse than
`hm_omega`'s 0.074, English no worse than Kokoro, and your own ear A/B against the audition
voices. GPU time about 15 minutes, one step at a time under `scripts/run_capped.sh`.

**Consent rule.** Only your own voice, or a voice whose owner has given written consent kept in
`channels/<slug>/consent/`. Never a public figure's or a reference video's voice. The model cards
of both candidates require the same.

## P4 result (2026-12-30): the shot templates and the renderer

| Piece | Where |
|---|---|
| `MotionShot` (and `MapPin`, `MOTION_TYPES`, `MOTION_NEEDS`): what each shot type must be given | `studio/core/schemas.py` |
| The page every shot runs in: style colours, weight, ease, enter time and transition; case for Latin text; shrink-to-fit text; `window.__timelines` for Hyperframes and `window.render(t)` for drawn.py | `studio/render/motion/base.html` |
| One script per shot type: `title`, `kinetic_text`, `number`, `list`, `chart`, `compare`, `quote`, `still_overlay`, `map` | `studio/render/motion/shots/*.js` |
| Page builder and cache key (page, still bytes, font, `VERSION`) | `studio/render/motion/compose.py` |
| `HyperframesMotion` (cache, then Hyperframes, then the drawn.py fallback, with a length check) and `MockMotion` | `studio/providers/hyperframes.py` |
| `MotionProvider` Protocol; `build()` returns `motion` (the mock on mock sets; `hyperframes` when a format names it) | `studio/providers/base.py`, `studio/providers/__init__.py` |
| Tests | `tests/test_motion.py` |

**Rules the code keeps.** Shot text reaches the page as JSON with `<` and `>` escaped, and is set
with `textContent`, so a line can never become markup or close the script. A page that names a
remote `src`, `href` or `url()`, or calls `fetch`, `import()` or `XMLHttpRequest`, is refused. A
still must be a local image file; the brief's rule that it is ours, never a reference frame, is
P5's check. A clip whose length is more than 0.1 s off the shot's is refused and not cached.

**Trial renders**, every type in Hindi at 16:9 and English at 9:16, with the P2 trial style:
18 clips of 4 s in 89 s (4.4 to 6.6 s each), all by Hyperframes, peak memory in use 2.1 GB, and
no new `dxg` lines (44 before, 44 after). Looking at the frames found two faults, now fixed:
words of a title ran together (a trailing space in an inline-block collapses; words now get a
margin), and the map overflowed its frame (its flex box needed `min-height: 0`). Type in 9:16 is
now 15% larger than in 16:9. The drawn.py fallback was rendered for real on a Hindi chart and
draws the same page.

**Not done yet:** voice-timed words come from `word_times`, which P5 fills from `vo_timeline.json`;
stitching shots into an episode, captions and the mix are B6 to B8's existing paths, wired in P5.
One `dxg` line appeared during the broad test run at 14:27:48 (not during any Hyperframes test);
single lines like it appeared all day with no freeze, and the freezes came with bursts of 85 to 127.

## P5 result (2026-12-30): the format, `make --kind motion` and the checks

| Piece | Where |
|---|---|
| The format: every shot a `graphic`, `motion: hyperframes`, at most 12 FLUX stills, 3 to 6 minutes | `formats/motion.yaml` |
| `studio make "<topic>" --kind motion --ref <link or file>` (each reference is registered once) | `studio/__main__.py` (`_add_refs`) |
| Storyboard shot `motion: graphic` with a `graphic` spec; B6 sets `duration_ms`, `aspect` and `word_times` | `StoryboardShot`, `graphic_spec` in `studio/core/schemas.py` |
| B4S rules: every shot a graphic, a reference's media never shown, prompts of drawn stills free of lettering, the still budget | `check_storyboard` in `studio/checks/__init__.py` |
| B6: refuses to render until LOCK0_STYLE is approved for this exact style; fills in each drawn still; times kinetic words to the alignment; one Hyperframes render at a time; writes `graphic_style.json` | `_graphic_style`, `_resolve_graphic` in `studio/stages/media.py` |
| LOCK 2: cuts per minute and mean shot length within 25% of the references; no frame within 20 of 256 dHash bits of a reference frame | `studio/checks/motion.py`, `_motion_checks` in `studio/pipeline.py` |
| Shorts: each graphic drawn again at 9:16 in the episode's style, not cropped | `portrait_picture` in `studio/render/shorts.py` |
| Director's rules for choosing a graphic | `.claude/agents/studio-director.md` |
| Tests, including a mock walk that stops at LOCK 0 and then reaches B11 | `tests/test_motion_format.py` |

**Kinetic words** take their times from `alignment.json` only when the alignment heard exactly the
words of the shot. Otherwise they are spaced evenly over the shot, which is still in sync line by
line but not word by word. Hindi alignment with `faster-whisper small` often fails to hear the words
exactly, so a Hindi kinetic shot may fall back to even spacing.

**The copy check** compares one frame a second. YouTube references are never downloaded, so they
are not compared. Plain frames, such as backgrounds and fades, are skipped. [MEDIUM] The 20-bit
threshold is the usual perceptual-hash behaviour, checked here only on the test fixtures: a
re-encoded, rescaled copy is caught, and a different picture passes.

**Built after P5 (2026-12-30), to complete the framework:**
- **Captions follow the style.** A motion episode's B8 captions and its Shorts' captions take
  `words_per_cue`, `caption_case`, `caption_place` and `highlight_word` from the approved style, in its
  text, background and accent colours (`build_style_cues` in `studio/render/captions.py`). There is
  no caption over the words a kinetic-text graphic already shows.
- **The narrator speaks the channel's language.** B5 refuses a narrator voice in another language
  from the channel's `language:`: the format's default narrator is English, so a Hindi motion channel
  sets `voice:` in channel.yaml after `studio audition`, or casts a host.
- The mock graphic is a moving test pattern, because a flat colour tripped LOCK 3's held-frame check.

**P6, the pilot, has not run.** The operator chose on 2026-12-30: no topic yet; when there is one,
the pilot is in Hindi, with the Facebook reel 2088613115180351 as its first reference, and a search
for one or two more.

