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


# Session Snapshot — 2026-10-25

## Session Summary
Built, reviewed, tested and validated the first M1.5 unit (the T-8 normaliser), turned four
reference products into a TODO list, assessed a fifth, and installed REA under a
manual-use-only guard.

- **T-8 normaliser, gates 5–8** (`b62c2dc` feat, `ea7539e` review, `6d9598e` test,
  `58fc072` validation). `studio/text/normalise.py` is a pure `to_spoken(text, *, lang)`:
  money, percent, decimals, ordinals, years and comma-grouped integers become words; names
  and ids pass through. Suite 89 → 108 (build) → 110 (review) → **112 passed** (testing).
  - Gate 6 found two MINOR defects by executing edge cases: `IndexError` on numbers ≥ 10¹⁵,
    and `1,234.5` read as "onetwo hundred…". Both fixed with regression tests.
  - Gate 8 verdict **DO NOT SHIP**, as an interim state: 16 M1.5 MUST units are unbuilt or
    mock-only, so no episode can be produced (AC-001 unmet). No requirement was silently
    dropped: the trace's 13 "DROPPED" were the built M1 spine plus PRD §5 deferrals.
- **References, read-only.** claudecowork.im "Youtube Strategy" (only a plugin listing) and
  `Jakeschincariol/youtube-agent-skill` (MIT; I read `yt-package`, `yt-script`, `yt-plan`,
  `hooks.json`, `title.py`). Everything useful is in `.agent-spec/TODO.md` (**uncommitted**),
  groups A–G, with a "not adopting" table. The strongest item is A1–A3: a `thumbnail_text`
  field of 3 words or fewer, a blocking `check_packaging` wired into B1, and craft notes in
  `studio-writer.md`. It amends REQ-004 and is **not started**.
- **Eromify** (eromify.com): a cloud "AI influencer studio" with face-locked photoreal
  models, paid third-party generators, and fan subscriptions. Its workflow shape matches our
  design (character registry, config-driven stages, agents, MCP); it conflicts with NFR-001/
  002, REQ-026 (stylised look), REQ-036 (disclosure) and constitution §6 (own tooling).
  Possibly an adult product (unconfirmed); I said I would not build explicit-content
  generation or real-person face cloning. **The operator has not chosen** among: studio
  shape for our own channels / a SaaS for other creators / the fans business.
- **REA installed** (outside this repo). `rea-agents` 6.8.0 as user-scope MCP server `rea`
  plus the `reverse-engineer-anything` skill; Node upgraded to 22.23.4 via nvm (default
  alias 22) because REA's engine check refused 22.23.0. Hopper declined. `claude mcp list`
  → `✓ Connected`. `rea doctor` says `healthy: False` only because no analysis engine
  (Ghidra, IDA, JADX, Kuna) is configured. Its 229 tools appeared in this session and
  were not used.

## Current Pipeline Gate
Gate 8 recorded for the T-8 cycle ("pipeline complete"). The next cycle returns to gate 5
with **LLD §2.2, KokoroTTS**. That needs a torch-free `kokoro-onnx` install (an M0
prerequisite) and touches Q-006 (Kokoro Hindi).

## Corrections to My Own Earlier Work
- **Gate 5 self-review said "no fixes needed" and was wrong.** Reading the code missed two
  defects that executing adversarial inputs found at gate 6. For pure functions, run
  edge-case inputs at G6 rather than tracing by eye.
- **Gate 8:** I first cited "23 cases" for the T-8 table without seeing the runner print
  that number; I replaced it with a description of what the tests cover before recording.
- **Unpushed count:** I told the operator "~11" and "about 12" local commits. The real
  number is **9** (`git log origin/main..HEAD`).
- **REA plan:** I asked for approval without querying the package's `engines` field. The
  first dry run then refused on Node 22.23.0 (needs ≥ 22.23.4). One
  `npm view rea-agents engines` would have caught it before the approval request. Nothing
  was written when it refused.
- **Stale-PATH worry:** I flagged that the MCP server might start on the old Node. Tested:
  it connects on 22.23.0 too. Whether its native tools run correctly on the old Node is
  untested.

## Decisions Locked
- **REA is manual-use only** (operator, 2026-10-25): "it should use it when required and I
  say so". Enforced in config, not by discipline: `permissions.ask: ["mcp__rea"]` in
  `~/.claude/settings.json`, and `disable-model-invocation: true` in the skill's `SKILL.md`
  (a later `rea setup`/`update` may overwrite that line; `rea doctor` shows it as "stale").
  Recorded in auto-memory as `rea-use-only-on-request`.
- Nothing else locked this session.

## Files Changed
- Repo, committed: `studio/text/__init__.py`, `studio/text/normalise.py`,
  `tests/test_normalise.py`, `.agent-spec/sdlc/{06-REVIEW,07-TEST-REPORT,08-VALIDATION}.md`,
  `STATE.json`
- Repo, **uncommitted**: `.agent-spec/TODO.md` (new)
- Outside the repo: `~/.claude.json` (adds `mcpServers.rea`; backup
  `~/.claude.json.rea.backup`), `~/.claude/settings.json` (`permissions.ask`),
  `~/.claude/skills/reverse-engineer-anything/`, nvm Node 22.23.4 and default alias, and the
  auto-memory files under `~/.claude/projects/-home-pawan-personal-content-creation-ai/memory/`

## Open Items
- `.agent-spec/TODO.md` is uncommitted. **9 commits** are unpushed on `main`.
- **The REA guard is unproven:** the `mcp__rea` rule syntax is [MEDIUM] confidence. The
  first time the operator asks for an REA tool, confirm a permission prompt appears. If a
  tool runs without one, fix the rule.
- Carried over: 91 MB of committed mock renders and throwaway channels; DEBT-002 (four SQL
  leaks outside `core/`); `studio prune` does not exist; M0 environment tasks (Kokoro and
  faster-whisper installs, a verified weight in `licenses.yaml`, torch `sm_120`).

## Next Session: Load These Files
- `.agent-spec/sdlc/05-LLD.md` §2.2 — KokoroTTS, the next build unit
- `.agent-spec/sdlc/08-VALIDATION.md` — its FAIL list is the M1.5 build queue
- `.agent-spec/TODO.md` — group A if the packaging change is approved
- `.agent-spec/CONSTITUTION.md` — before the first code edit

## Open Decisions Requiring Developer Input
- **Eromify direction:** studio shape for our own channels (recommended), a SaaS for other
  creators (needs a new decision against §6), or the fans business (conflicts with REQ-026).
- **Build TODO A1–A3 now or park it.** It amends REQ-004, so it goes through the pipeline.
- Commit `TODO.md`, and push the 9 commits.
- Still unanswered from the 2026-09-27 grill-me list: shorts-first vs long-form-first,
  whether `trade-atlas` is still the first real topic, the visual style, narrator voice
  count, music source, the YouTube brand account and OAuth credentials, the spend ceiling,
  publishing rhythm, and the 91 MB history rewrite.

## Archived sections
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260912-183938.md`. Nothing is deleted.
- **2026-09-12T14:49:08** — agent-spec installed.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260916-142336.md`. Nothing is deleted.
- **2026-09-12 (M0 build + onboarding)** — Planned and built M0 of a multi-channel AI video studio, then onboarded the project.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20260927-181025.md`. Nothing is deleted.
- **2026-09-12 (evening)** — M1 is complete and its acceptance test passes on a real topic. The milestone added the two commands that carry
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261025-195831.md`. Nothing is deleted.
- **2026-09-16T14:23:19** — Committed gate-0 SDLC work and connected the project to its GitHub remote.
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-025137.md`. Nothing is deleted.
- **2026-11-16 03:30** — The studio now makes real videos end to end on this machine, in the three modes the operator asked for: 1. **A
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261116-032608.md`. Nothing is deleted.
- **2026-11-16 (later)** — The last three FAILs from the earlier section below are closed: - **REQ-024, 2.5D parallax** (`providers/paral
