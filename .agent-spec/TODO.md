# TODO — good ideas found in reference material

Captured 2026-10-19 from four references: invideo.io, two local-ComfyUI posts, the
claudecowork.im "Youtube Strategy" listing, and `Jakeschincariol/youtube-agent-skill` (MIT).

**Rules for using this list**
- **Reference, never copy** (NFR-009, CONSTITUTION §4). We take rules, thresholds and
  method — facts about YouTube and craft — and write our own code and prompts. Credit the
  source in the file that uses an idea.
- **Judgement vs determinism** (CONSTITUTION §3): a numeric limit becomes a `checks/`
  function; a craft method goes in the agent prompt. Never the other way round.
- Nothing here is scheduled work until it has a REQ. Items marked **REQ-004 amendment**
  change an approved requirement and go through the pipeline, not around it.

Effort: S under half a day · M a day or two · L several days. All **[LOW]** confidence.

---

## A. Packaging (B1) — highest value, cheapest, no GPU

Source: `yt-package` and `title.py`. Our B1 already has a promise of 8 words or fewer, 3–5
title variants and a thumbnail concept. What is missing is the title/thumbnail *pairing*
and hard limits.

- [ ] **A1 · `thumbnail_text` field** — 3 words or fewer, the words printed on the thumbnail,
  separate from `thumbnail_concept`. Why: today the thumbnail is one sentence of prose, so
  nothing stops it repeating the title. **REQ-004 amendment.** M
  Touches: `Packaging` in `studio/core/schemas.py:290`; fixtures at `tests/test_briefs.py:138`,
  `tests/test_schemas.py:11`, `tests/test_checks.py:14`; mock at `studio/pipeline.py:139`;
  stored `channels/trade-atlas/episodes/EP01/packaging.json` (re-ingest or hand-add).
- [ ] **A2 · `check_packaging`** in `studio/checks/__init__.py`, wired into `briefs._checks`
  for B1 (which returns `[]` today). Blocking, objective rules only:
  - every title 100 characters or fewer (YouTube's hard limit)
  - at least one title 60 characters or fewer (desktop search truncates after 60), so
    variants may differ
  - no title with more than 2 all-caps words of 3+ letters
  - `thumbnail_text` shares no content word with the lead title (`titles[0]`) after
    filler words are removed — "different words, same promise"
  - Known-bad and known-good fixtures per CONSTITUTION §3. M
- [ ] **A3 · Craft in `studio-writer.md` B1** (advisory, not checks): generate ten titles,
  keep the best three; prefer a number, name or date over an adjective; front-load the
  subject in the first 40 characters (mobile feed cut); write a thumbnail brief covering
  expression, framing, the three words, and contrast at feed size. S
- [x] **A4 · Hype-word list** (about 17 words such as "amazing", "insane", "ultimate",
  "secret") as a **warning**, not a blocker. Needs a severity on `Finding`, which does not
  exist — decide whether to add one or leave it to the critic. S

## B. Hooks and script (B2/B3)

Source: `yt-script`, `hooks.json` (21 formulas, each with a `fails_when` condition).

- [ ] **B1 · Hook craft in `studio-writer.md`**: draft five hooks from five *different*
  formulas, keep two, name the formula used. A hook must, inside 15 seconds, confirm the
  title's click, open a question the viewer cannot close, and show the payoff exists. S
- [ ] **B2 · The 21 formulas as a checklist with their failure conditions**, in our own
  words (e.g. "the statistic fails when the source is not stated"). Fits our citation
  rule — REQ-006 already forbids unsourced numbers. S
- [ ] **B3 · Banned-opening check** in `check_script`: reject filler in the first chunks
  ("before we get started", "welcome back", a subscribe pitch at the top, a channel intro).
  Deterministic, cheap; `cold_open` in B2 already forbids it in prose. S
- [ ] **B4 · Script length check at 150 words per minute**: compare script word count with the
  beat sheet's total and the format's `length_minutes` (NFR-011, 6–8 minutes). Tie to the
  measured Kokoro rate once it exists — `MockTTS` runs at 2.6 words/s (156 wpm). Overlaps
  REQ-020 (`check_durations`, LLD §2.8). S
- [ ] **B5 · One ask in the close** — exactly one call to action. Craft note only. S

## C. Planning (A3 and cadence)

Source: `yt-plan`.

- [ ] **C1 · Weekly shape: one anchor, one cheap upload, Shorts cut from the anchor** — never
  written separately. Matches our B10 multiply design. Do **not** copy its "three uploads,
  not seven" number; our target is two long videos a week (A-20, NFR-015). S
- [ ] **C2 · Hours-first planning question** — the plan starts from the operator's real hours
  (A-8, 10–20 a week) before the schedule. Fits the advisor (REQ-007, M6). S
- [ ] **C3 · Publish day from analytics, never assumed.** Until real data exists, ask. Needs
  M6 analytics. M
- [ ] **C4 · Closing line: hours the plan costs and what to drop first if the week goes
  wrong.** Good habit for the advisor's output. S

## D. Analysis and learning (M6 — later)

Source: `yt-retention`, `yt-viral`, `yt-audit`.

- [ ] **D1 · Outlier ranking against each channel's own median** (a video's views as a
  multiple of that channel's median) — the honest way to find what works, and exactly the
  signal REQ-045 and REQ-047 need. Read the method, write our own. M
- [ ] **D2 · Retention-curve drop-off finder** from an export. REQ-045. M
- [ ] **D3 · Record the title/thumbnail variant on every post** (`posts.variant` already
  exists) — REQ-047. S
- [ ] **D4 · Channel audit that ends in one fix**, not a list. Advisor output style. S

## E. Process and voice

- [ ] **E1 · Per-channel voice file** (how the narrator talks, words never used, claims never
  made). Maps to our per-channel pack/narrative config and the voice audition (REQ-019,
  A-15). S
- [ ] **E2 · End every agent deliverable with "ship it, or change it?"** and never publish —
  already our LOCK model (REQ-031); keep the phrasing for the operator prompts. S
- [ ] **E3 · "Never invent a number, result or source; ask or write the line without it"** —
  already enforced by REQ-006 and the critic; add the same sentence to the producer and
  researcher prompts if absent. S

## F. Story and character workflow (M2/M3)

Source: invideo.io. Already captured in `00-INTENT.md` (2026-09-16).

- [ ] **F1 · Storyboard before generation**: the operator sees and edits the shot-by-shot plan
  before any rendering spends GPU time. Fold into the story format's first lock. L
- [ ] **F2 · Per-character input step** at the start of a story episode (A-15, REQ-008). L
- [ ] **F3 · A timeline the operator can take over at any frame** — likely out of scope for a
  CLI-driven studio; record, do not build. —

## G. Video generation (hero shots, M2/M3)

Source: the two local-model posts.

- [ ] **G1 · Image-to-video, not text-to-video**, for hero shots: generate a consistent still
  first, then animate five seconds. Better character consistency (REQ-008/009). L
- [ ] **G2 · One-day ComfyUI + LTX-Video spike**: one 5-second clip, to learn what the 5070
  actually produces. Informs the `VideoProvider` slot. M
- [ ] **G3 · Clips of 5–10 seconds assembled, never one long generation.** Matches the
  8 GB ceiling and our shot model. —

## H. One-prompt idea to published video (gap analysis vs eromify.com)

Captured 2026-10-25. Source: eromify.com public landing, pricing and FAQ. The `/onboarding`
URL redirects to `/login`, so the signed-in onboarding flow was not observed; everything
below is read from public pages. The product is an AI-influencer studio, not a long-form
story pipeline: take its architecture, not its niche or monetisation model.

Onboarding, read from its public `StudioTour` chunk (static JS, not signed in): a 60-second
tour with a 3-minute video. Steps: the character roster; add a name and one reference photo,
then `@handle` in any prompt; every account starts with a ready-made character so the first
generation works before any setup; one canvas that goes face, base shots, premium shots,
vertical clip; "just ask the assistant" in plain English; connect Claude over MCP. Lesson:
a working default cast member before the operator builds one.

What it does that we do not (yet):
- A character is saved once and `@mention`ed in any prompt; the face is locked for images and
  video. A marketplace offers ready-made characters.
- An agent turns one sentence into a node graph and runs it, including multi-scene video.
- Stills are animated into clips (image-to-video) with motion control and upscale.
- Posts are scheduled to every platform; the whole studio is also drivable from Claude/MCP.

Gaps in our approach, most important first. All **[LOW]** confidence until the code is read.

- [ ] **H1 · No real media yet.** R7, R8 and R12 are "built against mock providers"; gate 8
  said DO NOT SHIP (M1.5 incomplete). Nothing else matters until one real episode renders and
  uploads unlisted. Same as the closing note of this file. L
- [ ] **H2 · Character lock is specified, not built** (R23, R24, M2). Needs a reference sheet per
  character, a face-conditioning method that runs in 8151 MiB, and a deterministic
  `check_identity` (embedding similarity of every shot against the reference, with a
  threshold) so drift is caught by `checks/`, not by eye. L
- [ ] **H3 · No single entry point.** The pipeline starts from a topic at A1. Add
  `studio make "<idea>"`: expand the one-liner into a brief (format, cast, length, tone), then
  run A to B11. Supersedes picking a format by hand. M
- [ ] **H4 · Story craft is missing from `character-narrative`.** Our checks guard cited
  claims (REQ-006) and the only rubric is `explainer-v1`. A story needs logline, show bible
  (R25), scene outline, dialogue with per-character voices, continuity notes, and a
  `story-v1` rubric (arc, stakes, payoff). Prompts and rubric are judgement; continuity
  facts (who is where, what they know) can be a check. L
- [ ] **H5 · Storyboard before render** (F1): shot-by-shot visual prompts the operator can edit
  before GPU time is spent. L
- [ ] **H6 · Polish layer.** Parallax over stills reads as a slideshow unless there is camera
  motion variety, transitions, captions, sound effects, ambience and music ducking. Verify
  what `studio/render/assemble.py` already does before scheduling. M
- [ ] **H7 · Locks versus "agent takes care of everything".** Three human locks (R13) are the
  opposite of hands-off. Proposal: per-channel lock policy — `manual` (today), `notify`
  (auto-advance when deterministic checks and the critic pass, tell the operator, allow a
  hold), `auto`. Publishing stays `manual` until R21 exists. **Needs a decision.** M
- [ ] **H8 · R21 AI disclosure is not built** and blocks any real publish. Check at LOCK 3,
  field written at B11. M
- [ ] **H9 · Drive the studio from chat.** Expose `studio make`, `status`, `approve <lock>` as
  an MCP server or plain CLI the agent calls; the operator talks, the agent runs stages. S
- [ ] **H10 · Hero-shot video.** Local ceiling is 8151 MiB; eromify uses cloud Seedance/Kling.
  Keep local image-to-video (G1, G2); any cloud video spend is a recurring cost and needs an
  explicit decision. —

Order: H1, H2, H3 + H9, H4 + H5, H8, H7, H6, then H10.

---

## Deliberately not adopting

| Idea | Why not |
|---|---|
| Installing these skills into the pipeline | Free-form prompts with no schema bypass `briefs.validate` (judgement/determinism rule) |
| XTTS-v2, HunyuanVideo, FLUX.1-dev | Non-commercial licences, forbidden in `licenses.yaml` — "local" is not "monetisable" |
| `hookscore.py` as a gate | Its own README says it barely separates a creator's hits from misses; calibrated on 74 hooks from five channels. A lint at best |
| "Three uploads a week" | Conflicts with A-20 (two long videos a week, Shorts cut from each) |
| Travel-style AI Reels (fake drone shots of real places) | Inauthentic-content and AI-disclosure risk; our licence and disclosure gates exist for exactly this |
| Screen-demo / "demo prep" formats | Different format from ours; not on the roadmap |
| Eromify's fan-subscription and adult-content monetisation | Different business; clashes with platform policy and our licence and disclosure gates |
| Credit-metered cloud models as the default renderer | Recurring per-unit cost; violates the zero-marginal-cost constraint |

## Suggested order

1. **A1 + A2 + A3** together (one change: schema, check, prompt) — the clearest win and the
   only item that is a REQ-004 amendment.
2. **B1–B3** with the next writer-prompt edit.
3. **B4** when REQ-020 (`check_durations`) is built.
4. **G2** as a standalone spike, any day.
5. **C, D, E** at M6; **F, G1** at M2/M3.

None of this should displace the unbuilt M1.5 units (KokoroTTS onward), which are the only
route to a real uploaded video.
