# 03 — Product requirements: story-to-video creator

| | |
|---|---|
| Gate | 2 — PRD |
| Feature | `story-to-video-creator` |
| Persona | @WRITER |
| Built from | `01-REQUIREMENTS.md` (gate 0), `02-TECH-SPEC.md` (gate 1), `.agent-spec/CONSTITUTION.md` |
| Date | 2026-09-18 |

---

## 1. What this product is

A multi-channel AI video studio, run from a single laptop at zero marginal cost, that
takes a topic (or an operator-written story), researches and writes it, produces a
finished video to the DramaBox quality bar, and — after the operator approves it — publishes
and monetises it across YouTube, Facebook, Instagram and TikTok. Reasoning is done by
Claude Code agents; the deterministic `studio` CLI does the arithmetic and the checks. The
two never mix.

The product is built one milestone at a time. **This PRD is written for the current
release, M1.5 — the first real episode — and places every remaining requirement in a
milestone roadmap so none is dropped.** The M1.5 slice is the data-explainer format
(`trade-atlas-EP01`, the Panama Canal episode): its picture is animated charts, its voice
is local TTS, and per the tech-spec it uses no GPU and installs no PyTorch. Characters,
story look and AI video are deferred to M2 and later, exactly where the gate-1 tech-spec
scoped them.

## 2. Users and their goals

There is one human, the **operator** (Pawan), and the **viewer** the product is made for.
The operator never appears on camera or narrates — the studio is fully AI (A-10). The
operator's week is 10–20 hours (A-8): reading scripts, auditioning voices, approving three
locks per video, and uploading. Everything between those three approvals runs unattended.

## 3. User stories

The requirements document defines ten stories (US-001–010). They are reproduced here with
release-facing acceptance criteria and MoSCoW priority **for the M1.5 release**. A story
whose requirements land in a later milestone is marked accordingly; its priority is for
when that milestone is built.

| Story | Priority (M1.5) | Requirements | Acceptance |
|---|---|---|---|
| **US-001** — operator gives a topic, gets an episode ready to approve | Must | REQ-001, 004–006, 031 | AC-001 |
| **US-010** — a crashed render resumes without redoing finished work | Must | REQ-046 | AC-009, AC-011 |
| **US-005** — operator approves script, picture and master; nothing publishes without them | Must | REQ-031, 032 | AC-001, AC-014 |
| **US-004** — viewer on a phone gets a sharp picture and a clear voice with depth | Must (audio + charts); picture depth deferred | REQ-015, 023, 027–029; parallax REQ-024 is M3 | AC-001 |
| **US-006** — each approved episode goes out as long-form and Shorts across four platforms | Must for YouTube long-form; verticals and the other three platforms are M5 (Won't this release) | REQ-039 (M1.5, YouTube); REQ-038, 039 (all four), 040 are M5 | AC-001 (YouTube), AC-004 (all four, M5) |
| **US-002** — operator gives a finished story, gets it back reviewed the same way | Won't (M7–M8) | REQ-002 | AC-006 |
| **US-003** — viewer recognises the same characters every episode | Won't (M2–M3) | REQ-008, 009, 021 | AC-002, AC-003 |
| **US-007** — operator asks what to make, what could harm, how to stay safe, what earns | Won't (M6) | REQ-007 | AC-005 |
| **US-008** — operator opens a channel in any genre without touching core code | Won't (M7–M8; the config-driven infrastructure is already built) | REQ-042 | AC-010 |
| **US-009** — operator knows within ninety days whether a channel is worth continuing | Won't (M6+) | REQ-043 | AC-014 |

Two pieces of work the tech-spec surfaced need their own stories, because no existing
requirement fully carries them:

| Story | Priority | Source | Acceptance |
|---|---|---|---|
| **US-011** — as the operator, spoken numbers, money and identifiers sound the way a listener expects, so "$3,000,000" is heard as "three million dollars", not read digit by digit | **Must** | REQ-018; tech-spec **T-8**, unbudgeted | A pure text-normalisation function converts the 14 digit-bearing chunks of `trade-atlas-EP01` and "Gatun" to spoken form; unit-tested against a known-bad and known-good fixture with no model present |
| **US-012** — as the operator, the first real production run installs no PyTorch and holds no VRAM, so M1.5 is provably GPU-free | **Must** | Tech-spec **T-1**; NFR-016 | AC-009; `nvidia-smi` shows no Python process during a full M1.5 run; the run installs none of the §6 M2 packages |

## 4. Release scope — M1.5 (MoSCoW)

The M1.5 milestone acceptance in the requirements maps to **REQ-012–020, 023, 025,
027–029, 034–036, 039 (YouTube only), 049**, plus the already-built spine and the two new
stories above. Prioritised:

### Must have
| REQ | What | Status today |
|---|---|---|
| REQ-012 | Local chunk-by-chunk TTS (Kokoro-82M), provider chosen by config, mock kept for tests | Missing |
| REQ-013 | Exactly the authored pause after each chunk, ±10 ms | Partial — mock only |
| REQ-014 | A timeline agreeing with delivered audio within ±20 ms by the last chunk | Partial — mock only |
| REQ-015 | 48 kHz mono narration, adjacent chunks within ±2 LU | Partial — level matching missing |
| REQ-016 | Voices set in config per character and channel; a channel may alternate 2–3 | Missing |
| REQ-017 | A chunk unchanged in text/voice/speed/model is never re-synthesised | Missing |
| REQ-018 | Spoken-form normalisation of numbers, money, identifiers, names (**US-011 / T-8**) | Missing |
| REQ-019 | Repeatable voice audition for every new character and channel | Missing |
| REQ-023 | Data shots render as animated charts cut to narration, sources credited in frame | Partial — renderer built, not called by the pipeline |
| REQ-025 | Cuts land on clause boundaries from word-level alignment | Specified |
| REQ-027 | Music ducked and high-passed under narration, room tone beneath every scene | Missing |
| REQ-028 | Word-level captions burned in: ≥56 px at 1080, ≤2 lines, inside the safe area | Partial — check built, rendering missing |
| REQ-029 | Every master meets the production-standard numeric targets before LOCK 3 | Built — as checks |
| REQ-034 | Every model weight commercially licensed and human-verified before real use | Partial — audit built, no weight verified |
| REQ-035 | Music cleared for every platform it is posted to | Built — as a check |
| REQ-036 | AI visuals and synthetic voices disclosed where required; master can't ship without it | Missing |
| REQ-049 | Music generated locally (commercially verified) or from a free, cleared library, with source/licence/credit recorded | Missing |
| REQ-039 (YouTube only) | Publish the finished episode to YouTube (unlisted for M1.5) | Partial — mock only |
| REQ-001, 004–006, 031, 032, 046 | The built spine: research→series, packaging, beats, script, the three locks, resume | Built — regression-tested |

### Should have
| REQ | What |
|---|---|
| REQ-020 | Flag a chunk whose spoken duration is implausible for its word count, before a human listens |
| REQ-022 | Hindi dub as a second audio track — *decision at gate 1: whether Kokoro has usable Hindi voices (Q-006)* |

### Could have
Nothing new is pulled into M1.5. AI video, lip-sync and song genres stay in later
milestones.

### Won't have (this release)
Everything scoped to M2+: reusable characters and story look (REQ-008–011, 026, 030),
story voices and parallax (REQ-021, 024, 033, 048), full four-platform distribution
(REQ-038 verticals, REQ-039 all four, REQ-040), the advisor (REQ-007), performance
learning (REQ-045, 047), the ninety-day review acting on real data (REQ-043, 044),
operator-supplied stories (REQ-002), song videos (REQ-041), and the channel-selection
process (REQ-051).

## 5. Milestone roadmap — a home for every requirement

Reproduced and reconciled from `01-REQUIREMENTS.md` §Milestone map. Every REQ-001–051 and
every NFR appears exactly once as owned, and elsewhere only as extended or regression-tested.

| Milestone | Owns | Notes |
|---|---|---|
| **Already built** (regression-tested each milestone) | REQ-001, 003–006, 031, 032, 046 | The deterministic spine and the three locks |
| **M1.5 — first real episode** | REQ-012–020, 023, 025, 027–029, 034–036, 039 (YouTube), 049 | This release. Adds US-011 (T-8) and US-012 (T-1) |
| **M2 — look and cast** | REQ-008–011, 026, 030 | `torch` on `sm_120` arrives here; `character-narrative.yaml` length edited to 6–8 |
| **M3 — voice and picture for story** | REQ-021, 024, 033, 048 | Story rubric `rubrics/story-v1.yaml` created; hero-shot VRAM measured (Q-007) |
| **M4 — post and master** | REQ-037 | REQ-027–029 extended from data to story episodes |
| **M5 — ship** | REQ-022, 038, 039 (all four), 040, 050 | First public video on all four platforms; Hindi dub; verticals |
| **M6 — advisor and learning** | REQ-007, 043, 044, 045, 047 | The ninety-day review acts on real data; `check_cohort`'s `kill` becomes a pause recommendation (A-13) |
| **M7–M8 — more channels** | REQ-002, 041, 042, 051 | Second and later channels after the first is monitored; supplied stories; song genre; channel-selection process |

Non-functional requirements NFR-001–017 are cross-cutting and hold every milestone. M1.5
gates them specifically through NFR-016 (no GPU compute) and NFR-017 (bounded dependency
footprint), both defined at gate 1.

## 6. Out of scope (product-wide)

Carried from the requirements: cloud rendering and any upload of scripts or work in
progress (NFR-002); required paid tools (NFR-001, A-9 — spend is allowed case by case, never
required); the operator on camera or narrating (A-10); closing or deleting any channel
(A-13); publishing from the operator's personal accounts (A-22).

## 7. Open questions

Only those a product decision, not a later measurement, depends on.

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q-006 | Does Kokoro-82M ship a usable, commercially licensed Hindi voice? Settle during the M1.5 voice-pack install. If not, REQ-022's Should is at risk and a second Hindi TTS must be found. | Operator + measurement | REQ-022 (Should) |
| Q-009 | Which `faster-whisper` size and quantisation give word timings good enough for clause-boundary cuts on 8 CPU cores? | Measurement during M1.5 | REQ-025, NFR-006 |
| — | **[NEEDS CLARIFICATION]** REQ-016 allows a channel to alternate 2–3 narrator voices (A-15). For `trade-atlas` M1.5: one voice or an alternating set? Chosen by audition (REQ-019, Q-001), but the count shapes the audition. | Operator | REQ-016, REQ-019 |

## 8. Validation checklist (14 points)

Run before this gate is recorded. Each is checked against the requirements and the
tech-spec, not against intent.

| # | Check | Verdict |
|---|---|---|
| 1 | Every upstream requirement (REQ-001–051) has a milestone home | Pass — §5, all 51 placed |
| 2 | Every NFR (001–017) is accounted for | Pass — §5, cross-cutting; NFR-016/017 gate M1.5 |
| 3 | Each user story has acceptance criteria | Pass — §3, tied to AC-001–015 |
| 4 | MoSCoW applied to the release, not vaguely to "the product" | Pass — §4, scoped to M1.5 |
| 5 | Release scope matches the gate-1 tech-spec's scope (M1.5, no GPU/torch) | Pass — §1, §4; US-012 enforces T-1 |
| 6 | Work the tech-spec flagged as unbudgeted is placed | Pass — T-8 → US-011 (Must); T-1 → US-012 (Must) |
| 7 | No requirement is silently dropped or duplicated across milestones | Pass — §5 owns each once |
| 8 | Nothing in scope contradicts a CONSTITUTION rule | Pass — free/local/8 GB/commercial-licence all held |
| 9 | Out-of-scope items are explicit, not implied | Pass — §6 |
| 10 | Open questions are product decisions, not restated measurements | Pass — §7; Q-006/Q-009 gate specific REQs |
| 11 | Status of each M1.5 requirement (built/partial/missing) is stated | Pass — §4 tables |
| 12 | No placeholder text without a `[NEEDS CLARIFICATION]` tag | Pass — one tag in §7 |
| 13 | Success is measurable (acceptance criteria are objective) | Pass — AC-001–015 are objective |
| 14 | The document is skimmable — tables over prose | Pass |

## 9. What gate 3 (HLD) inherits

- The M1.5 Must set of §4 is the surface the HLD must draw service boundaries around: a
  TTS provider behind the existing `Protocol`, an alignment provider, the chart renderer
  wired into `b6_shots` (it exists but the pipeline never calls it — REQ-023), a caption
  renderer, a music source, the AI-disclosure gate, and the T-8 normaliser.
- **US-011 / T-8** is net-new and has no component — the HLD must give it one (a pure
  function, per the tech-spec).
- The provider-`Protocol` boundary and the config-driven stage list (CONSTITUTION §3)
  constrain the HLD: new capability is a provider or a format YAML, not a new layer.
- Determinism (NFR-013) is unverified for the real TTS/alignment models — the HLD should
  assume the content-hash cache and note that the §3.2 determinism check must pass on the
  chosen models before REQ-017's cache is trusted.
