# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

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

