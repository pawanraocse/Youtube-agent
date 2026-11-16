# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-09-27

## Session Summary
Ran the SDLC from gate 0 through gate 4 for the story-to-video-creator feature, fixed
three defects found reviewing M1, and resolved the product-direction question.

- **Connected to GitHub** (`origin` = https://github.com/pawanraocse/Youtube-agent.git),
  renamed `master` → `main`, pushed.
- **M1 review + fixes** (`08ca9fb`): a standalone review surfaced three defects, all
  fixed with regression tests (89 pass):
  1. The critic could round a sub-threshold script into a pass — `briefs._check_critique`
     thresholded the agent's *claimed* total against a 0.5 tolerance. Now thresholds the
     recomputed weighted sum.
  2. DEBT-001 resolved — the three FFmpeg analysis probes swallowed failure; they now
     raise a clear error naming the file (`_loudnorm_measurement`, `_freeze_spans`
     returncode guard). Register + CONSTITUTION updated.
  3. Mock `a1_validate` computed `niche_score` by a formula that divided by
     competition_density (backwards); now matches `_score_demand`.
- **Intent update** (`90c1a32`): captured invideo.io as a reference-to-learn-from and the
  four-step story workflow (generate story → per-character input → decide timeline →
  generate) into `00-INTENT.md`.
- **Gates 1–4 produced/accepted:**
  - Gate 1 (`20bc87a`): accepted `02-TECH-SPEC.md`, authored by an earlier session on
    2026-09-16; verified accurate and scoped to the M1.5 data-explainer path (T-1: no
    PyTorch). Flags REQ-018 (the T-8 number normaliser) as the one M1.5 MUST with no
    component.
  - Gate 2 (`63e30d0`): wrote `03-PRD.md` — M1.5 release MoSCoW, all 51 REQ homed to
    milestones, T-8 and T-1 placed as stories US-011/US-012.
  - Gate 3 (`386bde9`): wrote `04-HLD.md` — one deployable, module boundaries not
    services, no new DB table, net-new components named (real TTS/align/publish providers,
    a new `MusicProvider` protocol, caption renderer, `check_disclosure`, T-8, the
    `b6_shots` chart-routing wire).
  - Gate 4 (uncommitted): wrote `05-LLD.md` — signature-level design of the nine M1.5
    units, each with YAML-sourced parameters and a named test oracle.

## Current Pipeline Gate
Gate 4 LLD complete → **gate 5 `/agent-spec-implement`** is due. First unit to build:
§2.1, the T-8 spoken-form normaliser (`studio/text/normalise.py`) — smallest, pure, and a
dependency of the voice path. Needs no GPU.

## Corrections to My Own Earlier Work (this session)
- **LLD §6 invented an episode state machine** (`NEW → SCRIPTED → VOICED → …`). The code
  sets `episodes.state = stage.value` (`state.py:196`); there is no named lifecycle.
  Rewritten to mirror the stage list before reporting done.
- **HLD** had an undefined Mermaid node (`MUSNEW`) and omitted REQ-020 — both fixed in the
  self-review pass.
- **PRD** US-006 mislabelled the other three platforms as "Should" (they are M5), and
  US-008 as "already built Should" (it is M7–M8 infra) — both fixed.

## Decisions Locked
- **Product identity: a general AI video generator**, not a single-genre channel. Videos
  can be anything; topic/characters/story/content are chosen per channel via config; the
  data-explainer is only the first format. Resolves the data-explainer-vs-Reels question.
  Promoted to memory (`20260919-product-identity-general`).
- The 8 GB / zero-cost ceiling still bounds the *renderer* regardless of genre: stills +
  parallax default, AI video for hero shots. "Anything" is about content, not hardware.

## Files Changed
- Code: `studio/core/briefs.py`, `studio/checks/__init__.py`, `studio/pipeline.py`,
  `tests/test_briefs.py`, `tests/test_checks.py`
- SDLC: `00-INTENT.md`, `02-TECH-SPEC.md` (accepted), `03-PRD.md`, `04-HLD.md`,
  `05-LLD.md`, `STATE.json`; `TECH-DEBT-REGISTER.md`, `CONSTITUTION.md`; graph regen
- Memory: `20260919-product-identity-general`

## Open Items
- **Uncommitted:** `05-LLD.md` + `STATE.json` (gate 3→4). Six commits are local and unpushed.
- Housekeeping still pending: the committed 91 MB of mock renders + throwaway channels;
  DEBT-002 (4 SQL leaks outside `core/`); `studio prune` does not exist.

## Next Session: Load These Files
- `.agent-spec/sdlc/05-LLD.md` — the implementation spec (start at §2.1)
- `.agent-spec/sdlc/STATE.json` — pipeline at gate 4
- `.agent-spec/CONSTITUTION.md` — before the first code edit

## Open Decisions Requiring Developer Input — the "grill-me" list (to answer 2026-09-28)
Strategy: (1) shorts-first vs long-form-first for cold start; (2) is `trade-atlas` Panama
still the actual first real topic, or another; (3) build M1.5 as the demand probe or test
demand first; (4) the per-show visual style to commit to.
First episode: (5) one narrator voice or an alternating 2–3 set (REQ-016/019); (6) music
source — free library vs local ACE-Step, plus mood direction; (7) confirm Hindi dub stays
out of M1.5.
Ops: (8) YouTube brand account + OAuth credentials for a real unlisted upload; (9) any
spend ceiling if a local model disappoints (A-9), or strictly zero; (10) two long
videos/week from day one or ramp.
Housekeeping: (11) OK to widen `.gitignore`, delete throwaway channels, rewrite history
for the 91 MB; (12) push the six local commits to `origin/main`.
Measured, not grilled: Q-006 Kokoro Hindi, Q-009 whisper size on 8 cores, Wan 2.2 5B fit,
TTS/align determinism (§3.2).


