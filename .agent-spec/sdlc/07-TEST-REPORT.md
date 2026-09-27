# Test Report — story-to-video-creator — 2026-09-27

Gate 7 for the current build state: M1.5 unit T-8 (the spoken-form normaliser) is
implemented; the remaining M1.5 units are designed (LLD §2.2–2.9) but not yet built, so
their absence is scheduled work, not an untested regression.

## Command
`python3 -m pytest`
(configured in `pyproject.toml [tool.pytest.ini_options]`; the project's only test runner.)

## Result
`112 passed in 48.78s` — verbatim from the runner's summary line. Zero failures, zero
skips, zero xfails.

## Failures
None.

## Coverage
Not measured — the project has no coverage tooling (`pyproject.toml` declares only
`pytest>=8.0`; no `pytest-cov`/`coverage`). This gate does not add one as a side effect.

## Gaps closed this gate
- `test_empty_string_is_unchanged` — LLD §2.1 boundary: empty input returns `""`.
- `test_non_english_passes_through_untouched` — LLD §2.1 error path: `lang != "en"` is
  returned unmodified rather than run through English number rules.

(The two MINOR defects found at gate 6 — the ≥10¹⁵ `IndexError` and the comma-grouped
decimal — already carry regression tests added that gate.)

## Gaps remaining
Deliberately, not defects — these units are not built yet; each is closed by its own
`/agent-spec-implement` cycle with a G2 test-first:

- **REQ-012 KokoroTTS**, **REQ-025 WhisperAlign**, **REQ-039 YouTubePublish** — real
  providers (LLD §2.2, §2.3, §2.9). Only the mocks are tested today.
- **REQ-023 chart routing** in `b6_shots`, **REQ-028 caption renderer**, **REQ-049 /
  REQ-027 MusicProvider + mix**, **REQ-036 `check_disclosure`**, **REQ-020
  `check_durations`**, **REQ-015 chunk level-matching** (LLD §2.4–2.8).
- **PRD acceptance AC-001** (a real uploaded episode) and **AC-009/011/012** (no-GPU run,
  loud-failure, cost recording) cannot be exercised until the above land.

The already-built spine (research→script, gates, resume, checks) remains covered by
`test_briefs`, `test_gates`, `test_checks`, `test_state`, `test_agent_mode`,
`test_production_standard`, `test_charts`, `test_schemas`.

## Next gate
`/agent-spec-validation` — acceptance against the original requirements.
