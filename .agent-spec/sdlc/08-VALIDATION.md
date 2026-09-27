# Validation — story-to-video-creator — 2026-09-27

## Verdict
**DO NOT SHIP** — the feature is one unit into M1.5. Only T-8 (REQ-018) of the M1.5 build
units is implemented; every other M1.5 MUST is unbuilt or mock-only, so no episode can be
produced or uploaded (AC-001 unmet). This is the expected state mid-build, not a defect.

**The one thing this gate exists to catch — a silently dropped requirement — did not
happen.** The mechanical trace flagged 13 with no downstream mention; on inspection every
one is either the already-built M1 spine or a conscious PRD §5 deferral (see below). Zero
requirements are dropped-unnoticed.

## Traceability

Verdicts grouped; every REQ/NFR/US/AC appears once. Evidence is a test name
(`07-TEST-REPORT.md`), a `file:line`, or the decision record for a deferral.

### PASS — implemented and a test proves it
| Requirements | Evidence |
|---|---|
| REQ-018 (spoken-form normalisation, T-8) | `test_normalise.py` — the (written, spoken) table plus the no-glyph, empty-input, non-English-passthrough and large-number oracles |
| REQ-001 (topic → demand/sources/series) | `test_agent_mode.py`, `test_briefs.py` |
| REQ-003 (rights refusal) | `test_checks.py` (check_demand rights) |
| REQ-004 (packaging), REQ-005 (beats), REQ-006 (script/citations) | `test_briefs.py`, `test_checks.py` |
| REQ-031 (human locks), REQ-032 (checks-before-critic, rubric-immutable, 3-round cap) | `test_gates.py`, `test_briefs.py` |
| REQ-046 (resumable run) | `test_state.py`, `test_agent_mode.py` |
| REQ-029 / REQ-035 (production-standard + music-clearance **checks**) | `test_production_standard.py`, `test_checks.py` — logic proven; end-to-end on a real master is NOT-TESTED (AC-001) |
| NFR-010 (suite runs with no weights) | full suite green, 112 passed |
| NFR-014 (loud failure, no misleading output) | `test_checks.py::test_a_failed_loudnorm_probe_names_the_file...` |
| NFR-008 (no framework) | `graphify services` = 1 service, 0 deps beyond `pyproject.toml` |

### FAIL — in M1.5 scope, not yet implemented (scheduled, not broken)
Per the gate's rule "not at all = FAIL". These are the M1.5 units LLD §2.2–2.8 has designed
but no `/agent-spec-implement` cycle has built; several have mock-only coverage
(no partial credit):

REQ-012 (real TTS), REQ-013/014 (real pause/timeline — mock only), REQ-015 (chunk level
match), REQ-016 (config voices), REQ-017 (chunk cache), REQ-019 (voice audition), REQ-020
(duration check), REQ-023 (chart routing — renderer built, unwired), REQ-025 (real align),
REQ-027 (music mix), REQ-028 (caption burn-in — check built, render missing), REQ-034 (a
verified weight), REQ-036 (disclosure gate), REQ-039 (real YouTube publish — mock only),
REQ-049 (music source). NFR-004 (DramaBox quality on a real master).

### NOT-TESTED — no measurement taken yet
NFR-001/002 (free/local — provable only by a real run, AC-009), NFR-003/016 (VRAM / no-GPU
— unmeasured), NFR-006 (per-format GPU hours — unmeasured), NFR-009 (no reference code —
checked at each review gate, no automated oracle), NFR-013 (determinism — §3.2 run
outstanding), NFR-017 (dependency count — not asserted).

### DEFERRED — consciously out of M1.5, homed in PRD §5 milestone roadmap
| Milestone | Requirements |
|---|---|
| M2 | REQ-008, 009, 010, 011, 026, 030 |
| M3 | REQ-021, 024, 033, 048 |
| M4 | REQ-037 |
| M5 | REQ-022, 038, 040, 050; NFR-012 |
| M6 | REQ-007, 043, 044, 045, 047 |
| M7–M8 | REQ-002, 041, 042 (infra built), 051 |
| Post-launch measurement | NFR-005 (month 12/18 goals), NFR-007, NFR-011, NFR-015 |

### User stories & acceptance criteria
- **PASS:** AC-008 (`test_...no weights`), and the process check AC-010 is verified by the
  gate-6 review (no framework / no copied code) — recorded, not automated.
- **FAIL (M1.5, unbuilt end-to-end):** US-001 (topic→episode — research/script done, voice/
  picture/upload not), US-004/005/006 partial; AC-001 (real unlisted upload), AC-009/011/012
  (no-GPU run, loud-failure end-to-end, cost recording) — cannot run until the M1.5 units land.
- **DEFERRED:** US-002/003/007/008/009 and AC-002–007, AC-013–015 — later milestones per PRD §5.

## Design conformance
- **Service map:** HLD §2 specifies one deployable; `graphify services` reports exactly
  **1 service, 0 integration edges, 0 endpoints**. Conforms.
- **No new table:** HLD §3 / LLD §3 said M1.5 adds no DDL; the schema is unchanged (10
  tables). Conforms.
- **Leaf placement:** T-8 (`studio/text/normalise.py`) imports only stdlib — the import
  direction the LLD required, enforced by `test_pure_no_studio_imports`.

## Open risks
- **The whole M1.5 picture/voice/publish path is unproven** — 16 MUST items FAIL as unbuilt.
  Cost if wrong: the determinism assumption (NFR-013) behind the REQ-017 cache, and the
  8 GB/no-torch assumption (NFR-016), are both untested; if either breaks at build time the
  M1.5 effort estimate moves. Both are cheap to check early (the §3.2 run; a torch-free install).
- **Kokoro Hindi (Q-006) and whisper size (Q-009)** remain measurements, not decisions.
- No genuinely dropped requirement, so no hidden scope loss to recover.

## Note
Verdict DO-NOT-SHIP reflects an interim M1.5 build, not a broken feature. The pipeline
returns to gate 5 (`/agent-spec-implement`) for the next unit — LLD §2.2, KokoroTTS.
